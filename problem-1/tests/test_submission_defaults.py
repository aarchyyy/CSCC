"""Construction-only checks for verified defaults; no device/model loading.

Mock tokenizer/model and graph factories to inspect selected routes. Existing
tiny-Qwen regression suites separately verify unchanged inference algorithms.
"""
from contextlib import redirect_stdout
import io
import os
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import torch

from test_submission import module, Tokenizer


VERIFIED = dict(TOKEN_SEMANTICS='legacy_baseline', PREFIX_GRAPH='1', PREFIX_GRAPH_LANES='2',
                PREFIX_GRAPH_CAPACITY='192', PREFIX_CLEAR_KV='0', PREFIX_PREFILL_GRAPH='1')


class SubmissionDefaultsTests(unittest.TestCase):
    def construct(self, config):
        routes = []
        loaded = SimpleNamespace()
        loaded.to = Mock(return_value=loaded)
        loaded.eval = Mock(return_value=loaded)
        def pool_factory(runner, capacity, clear_kv, prefill_graph=False):
            routes.append(dict(kind='pool', semantics=runner.semantics, capacity=capacity,
                               clear_kv=clear_kv, prefill_graph=prefill_graph, lanes=2))
            return SimpleNamespace(clear_kv=clear_kv, close=Mock())
        def graph_factory(runner, capacity, clear_kv=True):
            graph = SimpleNamespace(clear_kv=clear_kv, capture=Mock())
            routes.append(dict(kind='single_graph', semantics=runner.semantics, capacity=capacity,
                               clear_kv=clear_kv, prefill_graph=False, lanes=1, object=graph))
            return graph
        output = io.StringIO()
        with patch.dict(os.environ, config, clear=True), \
             patch.object(torch.cuda, 'is_available', return_value=True), \
             patch.object(torch.version, 'hip', 'construction-test'), \
             patch.object(module.AutoTokenizer, 'from_pretrained', return_value=Tokenizer()) as tokenizer_factory, \
             patch.object(module.AutoModelForCausalLM, 'from_pretrained', return_value=loaded) as model_factory, \
             patch.object(module, 'ExactPrefixGraphPool', side_effect=pool_factory), \
             patch.object(module, 'ExactPrefixGraph', side_effect=graph_factory), \
             redirect_stdout(output):
            environment_before = dict(os.environ)
            created = module.create_runner('fake-model')
            self.assertEqual(dict(os.environ), environment_before, 'Construction must not write its defaults into the environment')
            self.assertEqual(tokenizer_factory.call_count, 1)
            self.assertEqual(model_factory.call_count, 1)
            self.assertEqual(model_factory.call_args.kwargs['torch_dtype'], torch.float16)
            self.assertEqual(model_factory.call_args.kwargs['attn_implementation'], 'sdpa')
            self.assertEqual(created.tokenizer.padding_side, 'left')
        return created, routes, output.getvalue()

    def test_bare_legacy_defaults_equal_fully_explicit_verified_route(self):
        bare, bare_routes, output = self.construct({})
        explicit, explicit_routes, _output = self.construct(VERIFIED)
        self.assertEqual(bare.semantics, 'legacy_baseline')
        self.assertTrue(bare.prefix_prefill_graph)
        self.assertEqual(bare_routes, explicit_routes)
        self.assertEqual(bare_routes, [dict(kind='pool', semantics='legacy_baseline', capacity=192,
                                           clear_kv=False, prefill_graph=True, lanes=2)])
        self.assertIsNone(bare.prefix_graph)
        self.assertIsNotNone(bare.prefix_graph_pool)
        self.assertTrue(explicit.prefix_prefill_graph)
        self.assertIn('prefix_prefill_graph=True', output)

    def test_explicit_graph_zero_selects_dynamic_and_disables_implicit_prefill(self):
        r, routes, output = self.construct({'PREFIX_GRAPH': '0'})
        self.assertEqual(routes, [])
        self.assertFalse(r.prefix_prefill_graph)
        self.assertIsNone(r.prefix_graph)
        self.assertIsNone(r.prefix_graph_pool)
        self.assertIn('prefix_graph=False', output)

    def test_explicit_prefill_zero_keeps_verified_two_decode_lanes(self):
        r, routes, _output = self.construct({'PREFIX_PREFILL_GRAPH': '0'})
        self.assertFalse(r.prefix_prefill_graph)
        self.assertEqual(routes, [dict(kind='pool', semantics='legacy_baseline', capacity=192,
                                      clear_kv=False, prefill_graph=False, lanes=2)])

    def test_other_explicit_graph_combinations_do_not_implicitly_enable_prefill(self):
        cases = [({'PREFIX_GRAPH_LANES': '1'}, 'single_graph', 192, False),
                 ({'PREFIX_CLEAR_KV': '1'}, 'pool', 192, True),
                 ({'PREFIX_GRAPH_CAPACITY': '256'}, 'pool', 256, False)]
        for config, kind, capacity, clear in cases:
            with self.subTest(config=config):
                r, routes, _output = self.construct(config)
                self.assertFalse(r.prefix_prefill_graph)
                self.assertEqual(len(routes), 1)
                self.assertEqual(routes[0]['kind'], kind)
                self.assertEqual(routes[0]['capacity'], capacity)
                self.assertEqual(routes[0]['clear_kv'], clear)
                self.assertFalse(routes[0]['prefill_graph'])
                if kind == 'single_graph':
                    routes[0]['object'].capture.assert_called_once_with()

    def test_standard_defaults_keep_dynamic_and_explicit_graph_keeps_old_single_lane(self):
        r, routes, _output = self.construct({'TOKEN_SEMANTICS': 'standard'})
        self.assertEqual(r.semantics, 'standard')
        self.assertFalse(r.prefix_prefill_graph)
        self.assertEqual(routes, [])
        self.assertIsNone(r.prefix_graph)
        self.assertIsNone(r.prefix_graph_pool)
        r, routes, _output = self.construct({'TOKEN_SEMANTICS': 'standard', 'PREFIX_GRAPH': '1'})
        self.assertFalse(r.prefix_prefill_graph)
        self.assertEqual(routes[0]['kind'], 'single_graph')
        self.assertTrue(routes[0]['clear_kv'])
        self.assertEqual(routes[0]['capacity'], 192)
        routes[0]['object'].capture.assert_called_once_with()

    def test_construction_keeps_ambient_environment_identical_across_overrides(self):
        original = dict(os.environ)
        for config in ({}, VERIFIED, {'PREFIX_GRAPH': '0'}, {'PREFIX_CLEAR_KV': '1'}, {'TOKEN_SEMANTICS': 'standard'}):
            with self.subTest(config=config):
                self.construct(config)
                self.assertEqual(dict(os.environ), original)

    def test_explicit_prefill_one_conflicts_fail_before_model_tokenizer_or_graph(self):
        cases = [dict(PREFIX_GRAPH='0'), dict(PREFIX_GRAPH_LANES='1'),
                 dict(PREFIX_CLEAR_KV='1'), dict(PREFIX_GRAPH_CAPACITY='191'),
                 dict(TOKEN_SEMANTICS='standard'), dict(PREFIX_PREFILL_GRAPH='invalid')]
        for changed in cases:
            config = {'PREFIX_PREFILL_GRAPH': '1'} | changed
            with self.subTest(changed=changed), patch.dict(os.environ, config, clear=True), \
                 patch.object(module.AutoTokenizer, 'from_pretrained') as tokenizer, \
                 patch.object(module.AutoModelForCausalLM, 'from_pretrained') as model, \
                 patch.object(module, 'ExactPrefixGraphPool') as pool, \
                 patch.object(module, 'ExactPrefixGraph') as graph:
                with self.assertRaises(ValueError):
                    module.create_runner('unused')
                tokenizer.assert_not_called()
                model.assert_not_called()
                pool.assert_not_called()
                graph.assert_not_called()


if __name__ == '__main__':
    torch.set_num_threads(1)
    unittest.main(verbosity=2)
