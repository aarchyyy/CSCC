"""Local prefix-layout checks. GPU capture must still be tested on DCU."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import torch
from transformers.cache_utils import StaticCache
from test_submission import runner
from test_static_graph_probe import IncrementModule

path = Path(__file__).resolve().parents[1] / 'submission/probe_prefix_graph.py'
spec = importlib.util.spec_from_file_location('prefix_probe', path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class PrefixProbeTests(unittest.TestCase):
    def test_memory_query_resolves_indexless_device_under_torch_241_contract(self):
        # Exercise the real argument validator without loading a GPU driver.
        def memory_info(device):
            index = torch.cuda._utils._get_device_index(device)
            return (index, 100)

        with patch.object(module.torch.cuda, 'current_device', return_value=3) as current, \
             patch.object(module.torch.cuda, 'mem_get_info', side_effect=memory_info):
            self.assertEqual(module.cuda_memory_info(torch.device('cuda')), (3, 100))
            current.assert_called_once()
            current.reset_mock()
            self.assertEqual(module.cuda_memory_info(torch.device('cuda:1')), (1, 100))
            current.assert_not_called()

    def test_cache_returns_exact_length_contiguous_values_and_stable_storage(self):
        r = runner()
        c = module.PrefixCache(StaticCache(r.model.config, batch_size=1, max_cache_len=16,
                                           device='cpu', dtype=torch.float32))
        before = c.storage.key_cache[0].data_ptr()
        keys = torch.randn(1, 2, 3, 8)
        c.prepare(0, 3)
        k, v = c.update(keys, keys + 1, 0, {'cache_position': torch.arange(3)})
        self.assertTrue(k.is_contiguous() and v.is_contiguous())
        self.assertTrue(torch.equal(k, keys))
        self.assertTrue(torch.equal(v, keys + 1))
        tail = torch.randn(1, 2, 1, 8)
        c.prepare(3, 4)
        k, _ = c.update(tail, tail, 0, {'cache_position': torch.tensor([3])})
        self.assertTrue(torch.equal(k, torch.cat((keys, tail), 2)))
        c.reset()
        self.assertEqual(before, c.storage.key_cache[0].data_ptr())
        self.assertEqual(c.storage.key_cache[0].count_nonzero(), 0)

    def test_prefix_logits_and_tokens_match_dynamic_across_request_resets(self):
        for mode in ('standard', 'legacy_baseline'):
            r = runner(mode)
            p = module.PrefixProbe(r, 32)
            for prompt in ('1 2 3 4', '7', '8 9', '1 2 3 4'):
                observed = []
                handle = r.model.register_forward_hook(
                    lambda model, args, output: observed.append(output.logits.detach().clone()))
                try:
                    expected = r.generate(prompt, 8)
                    dynamic_logits = observed[:]
                    observed.clear()
                    actual = p.generate(prompt, 8)
                    self.assertEqual(actual['tokens'], expected['tokens'])
                    self.assertEqual(len(dynamic_logits), len(observed))
                    for a, b in zip(dynamic_logits, observed):
                        self.assertTrue(torch.equal(a, b))
                finally:
                    handle.remove()

    def test_graph_dispatch_uses_each_exact_prefix_and_preserves_eos(self):
        r = runner('legacy_baseline', model=IncrementModule())
        p = module.PrefixProbe(r, 16)
        calls = []

        def replay(pos):
            calls.append(pos)
            p._step(pos)

        p.graphs = {i: SimpleNamespace(replay=lambda i=i: replay(i)) for i in range(1, 5)}
        self.assertEqual(p.generate('28', 4, use_graph=True)['tokens'], [30, 31])
        self.assertEqual(calls, [1, 2])
        self.assertEqual(p.generate('2', 4, use_graph=True)['tokens'], [4, 5, 6, 7])
        self.assertEqual(calls[2:], [1, 2, 3, 4])

    def test_uncaptured_shapes_and_capacity_are_rejected(self):
        r = runner('legacy_baseline')
        p = module.PrefixProbe(r, 8)
        with self.assertRaises(ValueError):
            p.generate('1', 4, use_graph=True)
        with self.assertRaises(ValueError):
            p.generate('1 2 3', 6)
        with self.assertRaises(RuntimeError):
            p.capture_range(1, 4)

    def test_full_shape_plan_covers_all_lengths_without_duplicates(self):
        r = runner('legacy_baseline')
        positions = module.required_positions(r, ['1', '1 2 3', '1'], 4, 8)
        self.assertEqual(positions, list(range(1, 7)))
        with self.assertRaises(ValueError):
            module.required_positions(r, ['1 2 3'], 6, 8)
        r.semantics = 'standard'
        self.assertEqual(module.required_positions(r, ['1'], 4, 8), [1, 2, 3])

    def test_full_correctness_failure_stops_before_timing(self):
        # CPU orchestration stub: tests the stop gate, not actual HIP capture.
        for failed_prompt in ('1', '5'):
            calls = []
            r = runner('legacy_baseline')

            def dynamic(prompt, count=128):
                calls.append(('dynamic', prompt, count))
                return dict(tokens=[1] * count, ttft_s=.01, total_s=.02)

            r.generate = dynamic

            class FakeProbe:
                capacity = 256

                def __init__(self, runner):
                    pass

                def capture_positions(self, positions):
                    return .1

                def generate(self, prompt, count=128, use_graph=False):
                    calls.append(('graph' if use_graph else 'prefix', prompt, count))
                    value = 2 if use_graph and prompt == failed_prompt else 1
                    return dict(tokens=[value] * count, ttft_s=.01, total_s=.02)

            report = {}
            with patch.object(module, 'PrefixProbe', FakeProbe), \
                 patch.object(module.torch.cuda, 'memory_allocated', return_value=0), \
                 patch.object(module.torch.cuda, 'memory_reserved', return_value=0), \
                 patch.object(module, 'cuda_memory_info', return_value=(2 ** 32, 2 ** 33)), \
                 patch.object(module, 'measure') as timing:
                with self.assertRaises(ValueError):
                    module.full_experiment(r, ['1', '2'], [[1] * 128] * 2, ['4', '5'], report)
                timing.assert_not_called()
            self.assertEqual(report['stage'], 'A_full_graph_correctness' if failed_prompt == '1'
                             else 'B_full_graph_correctness')
            if failed_prompt == '1':
                self.assertNotIn(('dynamic', '4', 128), calls)

    def test_reset_ablation_failure_skips_timing_and_restores_graph_mode(self):
        for failed_prompt in ('1', '5'):
            graph = SimpleNamespace(clear_kv=True, setup={}, supports=lambda ids, count: True)
            r = SimpleNamespace(prefix_graph=graph, tokenizer=lambda p: {'input_ids': [1]})

            def generate(prompt, count):
                failed = r.prefix_graph is graph and not graph.clear_kv and prompt == failed_prompt
                return dict(tokens=[2 if failed else 1] * count)

            r.generate = generate
            r.generate_batch = lambda prompts, count: [generate(p, count) for p in prompts]
            report = {}
            with patch.object(module, 'measure') as timing:
                with self.assertRaises(ValueError):
                    module.reset_experiment(r, ['1', '2'], [[1] * 128] * 2, ['4', '5'], report)
                timing.assert_not_called()
            self.assertIs(r.prefix_graph, graph)
            self.assertTrue(graph.clear_kv)
            self.assertNotIn('prefill_measurements', report)


if __name__ == '__main__':
    torch.set_num_threads(1)
    unittest.main(verbosity=2)
