"""Integrated prefill state/routing checks; CPU replays do not prove HIP.

Use a real tiny Qwen, retained CPU workers and eager replay equivalents to
compare the integrated implementation with the already accelerator-verified
probe. CUDA capture ordering is checked separately with mocked CUDA surfaces.
"""
from contextlib import contextmanager, nullcontext, redirect_stdout
import importlib.util
import io
import os
from pathlib import Path
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import torch

from test_submission import module, runner, Tokenizer
from test_prefix_graph_submission import attach_cpu_pool
from test_static_graph_probe import IncrementModule


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / '第一小题/submission/submission.py'
PROBE = SOURCE.with_name('probe_prefill_graph.py')
spec = importlib.util.spec_from_file_location('verified_prefill_for_integration_test', PROBE)
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)


def replay_bank(bank):
    bank.inputs = {width: torch.zeros((1, width), dtype=torch.long) for width in range(1, 65)}
    bank.positions = {width: torch.arange(width) for width in range(1, 65)}
    bank.graphs = {width: SimpleNamespace(replay=lambda width=width: bank._step(width))
                   for width in range(1, 65)}
    bank.setup = dict(cpu_replay_stub=True, shapes=64, generic_width_min=1,
                      generic_width_max=64, capture_thread_id=bank.owner_thread_id)
    return bank


def attach_integrated_pool(r):
    pool = attach_cpu_pool(r, 192, clear_kv=False)
    for index, lane in enumerate(pool.lanes):
        def build(lane=lane):
            with pool._lane_context(lane), torch.inference_mode():
                return replay_bank(module.PrefillGraphBank(lane.graph, owner_thread_id=lane.capture_thread_id))
        lane.prefill_bank = pool.executors[index].submit(build).result()
    pool.prefill_graph = True
    return pool


def identity(pool):
    return [(tuple(t.data_ptr() for t in lane.graph.cache.storage.key_cache
                   + lane.graph.cache.storage.value_cache + [lane.graph.token, lane.graph.position]),
             tuple((pos, id(graph)) for pos, graph in lane.graph.graphs.items()),
             tuple((width, tensor.data_ptr()) for width, tensor in lane.prefill_bank.inputs.items()),
             tuple((width, tensor.data_ptr()) for width, tensor in lane.prefill_bank.positions.items()),
             tuple((width, id(graph)) for width, graph in lane.prefill_bank.graphs.items()),
             lane.capture_thread_id) for lane in pool.lanes]


class PrefillGraphSubmissionTests(unittest.TestCase):
    def test_real_single_batch_outputs_order_owner_and_fixed_addresses(self):
        r = runner('legacy_baseline')
        r.tokenizer.eos_token_id = 1000
        prompts = ['1 2', '4', '1 2 3 4 5', '1 2']
        expected = [r.generate(prompt, 128) for prompt in prompts]
        pool = attach_integrated_pool(r)
        before, owner_threads = identity(pool), []
        hook = r.model.register_forward_pre_hook(lambda _model, _args: owner_threads.append(threading.get_ident()))
        try:
            with patch.object(module.PrefillGraphBank, 'capture', side_effect=AssertionError('No request recapture')):
                for batch in (False, True):
                    for _repeat in range(2):
                        with torch.inference_mode():
                            for lane in pool.lanes:
                                for tensor in lane.graph.cache.storage.key_cache + lane.graph.cache.storage.value_cache:
                                    tensor.fill_(float('nan'))
                        rows = r.generate_batch(prompts, 128) if batch else [r.generate(p, 128) for p in prompts]
                        self.assertEqual([row['tokens'] for row in rows], [row['tokens'] for row in expected])
                        self.assertEqual([row['text'] for row in rows], [row['text'] for row in expected])
                        self.assertEqual([row['prompt_len'] for row in rows], [2, 1, 5, 2])
                        self.assertTrue(all(row['total_s'] >= row['ttft_s'] > 0 for row in rows))
                        if batch:
                            self.assertEqual(r.last_batch_stats['prefill_graph_requests'], 4)
                            self.assertEqual(r.last_batch_stats['prefill_eager_requests'], 0)
                            self.assertEqual(r.last_batch_stats['prefill_dynamic_requests'], 0)
            self.assertEqual(identity(pool), before)
            self.assertEqual(set(owner_threads), {lane.capture_thread_id for lane in pool.lanes})
            self.assertTrue(all('generate_encoded' not in lane.graph.__dict__ for lane in pool.lanes))
        finally:
            hook.remove()
            r.close()

    def test_real_prefill_matches_verified_probe_prediction_and_all_valid_kv_after_nan(self):
        r = runner('legacy_baseline')
        pool = attach_integrated_pool(r)
        encoded = [[1], [i % 30 + 1 for i in range(64)], [2, 3, 4], [1], [2, 3, 4]]
        before = identity(pool)
        try:
            for lane_index, lane in enumerate(pool.lanes):
                def compare(lane=lane):
                    with pool._lane_context(lane), torch.inference_mode():
                        control = replay_bank(probe.PrefillGraphBank(lane.graph, owner_thread_id=lane.capture_thread_id))
                        observed = []
                        for ids in encoded:
                            for tensor in lane.graph.cache.storage.key_cache + lane.graph.cache.storage.value_cache:
                                tensor.fill_(float('nan'))
                            expected = control.prefill_only(ids)
                            for tensor in lane.graph.cache.storage.key_cache + lane.graph.cache.storage.value_cache:
                                tensor.fill_(float('nan'))
                            lane.prefill_bank._prefill(ids)
                            actual = dict(mode='integrated_prefill', prompt_len=len(ids),
                                prefill_prediction=int(lane.graph.token.item()), fixed_token=int(lane.graph.token.item()),
                                fixed_position=int(lane.graph.position.item()),
                                valid_kv=probe.common.cache_snapshot(lane.graph.cache, len(ids)),
                                worker_thread_id=threading.get_ident())
                            probe.common.compare_rows([expected], [actual], 'integrated vs verified prefill body', {'checks': []})
                            observed.append(actual)
                        return observed
                rows = pool.executors[lane_index].submit(compare).result()
                self.assertEqual({row['worker_thread_id'] for row in rows}, {lane.capture_thread_id})
                for row in rows:
                    for key, value in row['valid_kv']:
                        self.assertEqual(key.shape[-2], row['prompt_len'])
                        self.assertTrue(torch.isfinite(key).all())
                        self.assertTrue(torch.isfinite(value).all())
            self.assertEqual(identity(pool), before)
            with self.assertRaisesRegex(RuntimeError, 'retained capture thread'):
                pool.lanes[0].prefill_bank._prefill([1])
        finally:
            r.close()

    def test_lengths_one_sixtyfour_sixtyfive_and_capacity_fallback_do_not_overlap(self):
        r = runner('legacy_baseline')
        r.tokenizer.eos_token_id = 1000
        prompts = ['1', ' '.join(str(i % 30 + 1) for i in range(64)),
                   ' '.join(str(i % 30 + 1) for i in range(65))]
        references = {count: [r.generate(p, count) for p in prompts] for count in (16, 128)}
        pool = attach_integrated_pool(r)
        active, seen, guard = set(), [], threading.Lock()
        original_dynamic = r._generate_chunk
        def track(index):
            original = pool.lanes[index].prefill_bank.generate_encoded
            def generate(ids, count):
                with guard:
                    active.add(index)
                try:
                    seen.append((len(ids), threading.get_ident()))
                    return original(ids, count)
                finally:
                    with guard:
                        active.remove(index)
            return generate
        def dynamic(ids, count):
            with guard:
                self.assertFalse(active, 'Dynamic fallback overlaps retained graph work')
            return original_dynamic(ids, count)
        try:
            with patch.object(pool.lanes[0].prefill_bank, 'generate_encoded', side_effect=track(0)), \
                 patch.object(pool.lanes[1].prefill_bank, 'generate_encoded', side_effect=track(1)), \
                 patch.object(r, '_generate_chunk', side_effect=dynamic):
                for count in (16, 128):
                    rows = r.generate_batch(prompts, count)
                    self.assertEqual([row['tokens'] for row in rows], [row['tokens'] for row in references[count]])
                    self.assertEqual(r.last_batch_stats['prefill_graph_requests'], 2)
                    self.assertEqual(r.last_batch_stats['prefill_eager_requests'], int(count == 16))
                    self.assertEqual(r.last_batch_stats['prefill_dynamic_requests'], int(count == 128))
                self.assertIn(65, [width for width, _owner in seen])
                self.assertTrue({owner for _width, owner in seen} <= {lane.capture_thread_id for lane in pool.lanes})
        finally:
            r.close()

    def test_legacy_first_eos_staggered_eos_zero_and_empty_requests(self):
        r = runner('legacy_baseline', model=IncrementModule())
        prompts = ['30', '28', '1', '30']
        expected = [r.generate(p, 4) for p in prompts]
        pool = attach_integrated_pool(r)
        try:
            rows = r.generate_batch(prompts, 4)
            self.assertEqual([row['tokens'] for row in rows], [row['tokens'] for row in expected])
            self.assertEqual(rows[0]['tokens'], [0, 1, 2, 3])
            self.assertEqual(rows[1]['tokens'], [30, 31])
            self.assertEqual(r.generate('1', 0)['tokens'], [])
            self.assertEqual(r.last_batch_stats['prefill_graph_requests'], 0)
            self.assertEqual(r.last_batch_stats['prefill_dynamic_requests'], 1)
            self.assertEqual(r.generate_batch([]), [])
            r.close()
            with self.assertRaisesRegex(RuntimeError, 'closed'):
                r.generate('1', 4)
        finally:
            r.close()

    def test_prefill_capture_uses_generic_shapes_and_old_decode_buffers(self):
        r = runner('legacy_baseline')
        pool = attach_integrated_pool(r)
        bank, events = pool.lanes[0].prefill_bank, []
        before = probe.helpers.buffer_identity(pool)
        original_zeros, original_arange = torch.zeros, torch.arange
        def cpu_zeros(*args, **kwargs):
            kwargs['device'] = 'cpu'
            return original_zeros(*args, **kwargs)
        def cpu_arange(*args, **kwargs):
            kwargs['device'] = 'cpu'
            return original_arange(*args, **kwargs)
        stream = SimpleNamespace(wait_stream=lambda _other: events.append('wait'),
                                 synchronize=lambda: events.append('sync'))
        @contextmanager
        def capture_context(_graph, stream=None, **_kwargs):
            events.append('capture_enter')
            yield
            events.append('capture_exit')
        try:
            with patch.object(bank, 'owner_thread_id', threading.get_ident()), \
                 patch.object(bank.graph, 'device', torch.device('cuda')), \
                 patch.object(bank, '_step', side_effect=lambda width: events.append(('step', width))), \
                 patch.object(torch.cuda, 'Stream', return_value=stream), \
                 patch.object(torch.cuda, 'current_stream', return_value=object()), \
                 patch.object(torch.cuda, 'current_device', return_value=0), \
                 patch.object(torch.cuda, 'stream', side_effect=lambda _stream: nullcontext()), \
                 patch.object(torch.cuda, 'CUDAGraph', side_effect=lambda **_kwargs: SimpleNamespace()), \
                 patch.object(torch.cuda, 'graph', side_effect=capture_context), \
                 patch.object(torch.cuda, 'memory_reserved', return_value=1024), \
                 patch.object(torch.cuda, 'mem_get_info', return_value=(8 * 1024 ** 3, 16 * 1024 ** 3)), \
                 patch.object(torch, 'zeros', side_effect=cpu_zeros), \
                 patch.object(torch, 'arange', side_effect=cpu_arange), redirect_stdout(io.StringIO()):
                bank.capture()
            expected_events = ['wait']
            for width in range(1, 65):
                expected_events.extend([('step', width)] * 3 + ['sync', 'capture_enter', ('step', width), 'capture_exit', 'sync'])
            self.assertEqual(events, expected_events)
            self.assertEqual(set(bank.graphs), set(range(1, 65)))
            self.assertEqual(probe.helpers.buffer_identity(pool), before)
        finally:
            r.close()

    def test_bad_prefill_configuration_stops_before_model_or_tokenizer_loading(self):
        enabled = dict(TOKEN_SEMANTICS='legacy_baseline', PREFIX_GRAPH='1', PREFIX_GRAPH_LANES='2',
                       PREFIX_GRAPH_CAPACITY='192', PREFIX_CLEAR_KV='0', PREFIX_PREFILL_GRAPH='1')
        invalid = [dict(PREFIX_PREFILL_GRAPH='invalid'), dict(TOKEN_SEMANTICS='standard'),
                   dict(PREFIX_GRAPH='0'), dict(PREFIX_GRAPH_LANES='1'), dict(PREFIX_GRAPH_CAPACITY='191'),
                   dict(PREFIX_CLEAR_KV='1')]
        for changed in invalid:
            with self.subTest(changed=changed), patch.dict(os.environ, enabled | changed, clear=True), \
                 patch.object(module.AutoTokenizer, 'from_pretrained') as tokenizer, \
                 patch.object(module.AutoModelForCausalLM, 'from_pretrained') as model:
                with self.assertRaises(ValueError):
                    module.create_runner('unused')
                tokenizer.assert_not_called()
                model.assert_not_called()

    def test_default_off_uses_original_pool_and_does_not_add_prefill_counters(self):
        r = runner('legacy_baseline')
        pool = attach_cpu_pool(r, 192, clear_kv=False)
        try:
            self.assertFalse(pool.prefill_graph)
            self.assertTrue(all(getattr(lane, 'prefill_bank', None) is None for lane in pool.lanes))
            r.generate_batch(['1', '2 3'], 4)
            self.assertFalse(any(key.startswith('prefill_graph_') or key.startswith('prefill_eager_')
                                 or key.startswith('prefill_dynamic_') for key in r.last_batch_stats))
        finally:
            r.close()
        tiny = runner('legacy_baseline').model
        loaded = SimpleNamespace(to=lambda _device: tiny)
        off_config = dict(TOKEN_SEMANTICS='legacy_baseline', PREFIX_GRAPH='1', PREFIX_GRAPH_LANES='2',
                          PREFIX_GRAPH_CAPACITY='192', PREFIX_CLEAR_KV='0', PREFIX_PREFILL_GRAPH='0')
        with patch.dict(os.environ, off_config, clear=True), \
             patch.object(torch.cuda, 'is_available', return_value=True), \
             patch.object(torch.version, 'hip', 'cpu-config-test'), \
             patch.object(module.AutoTokenizer, 'from_pretrained', return_value=Tokenizer()), \
             patch.object(module.AutoModelForCausalLM, 'from_pretrained', return_value=loaded), \
             patch.object(module, 'ExactPrefixGraphPool', return_value=SimpleNamespace(clear_kv=False)) as construct, \
             patch.object(module.PrefillGraphBank, 'capture', side_effect=AssertionError('Default off must not capture')), \
             redirect_stdout(io.StringIO()):
            created = module.create_runner('unused')
        self.assertIsNotNone(created.prefix_graph_pool)
        self.assertFalse(construct.call_args.kwargs.get('prefill_graph', False))

    def test_pool_captures_decode_then_prefill_on_retained_owners_and_closes_after_capture_error(self):
        r = runner('legacy_baseline')
        proxy = SimpleNamespace(model=r.model, device=torch.device('cuda'), semantics=r.semantics, _sync=lambda: None)
        events, executors = [], []
        actual_executor = module.ThreadPoolExecutor
        def track_executor(**kwargs):
            executor = actual_executor(**kwargs)
            executors.append(executor)
            return executor
        def initialize(_runner, capacity, clear, index):
            events.append(('decode', index, threading.get_ident()))
            graph = module.ExactPrefixGraph(r, capacity, clear)
            graph.graphs = {pos: SimpleNamespace(replay=lambda pos=pos: graph._step(pos))
                            for pos in range(1, capacity)}
            graph.setup = dict(cpu_stub=True)
            return SimpleNamespace(graph=graph, stream=None, prefill_bank=None,
                                   capture_thread_id=threading.get_ident())
        def capture(bank):
            events.append(('prefill', bank.owner_thread_id, threading.get_ident()))
            self.assertEqual(bank.owner_thread_id, threading.get_ident())
            replay_bank(bank)
        with patch.object(module, 'ThreadPoolExecutor', side_effect=track_executor), \
             patch.object(module.ExactPrefixGraphPool, '_initialize_lane', side_effect=initialize), \
             patch.object(module.PrefillGraphBank, 'capture', autospec=True, side_effect=capture), \
             redirect_stdout(io.StringIO()):
            pool = module.ExactPrefixGraphPool(proxy, 192, False, prefill_graph=True)
        try:
            self.assertEqual([event[0] for event in events], ['decode', 'decode', 'prefill', 'prefill'])
            owners = [lane.capture_thread_id for lane in pool.lanes]
            self.assertEqual([event[1] for event in events if event[0] == 'prefill'], owners)
            self.assertEqual([event[2] for event in events[:2]], owners)
            self.assertEqual(pool.prefill_setup['lanes'], 2)
            self.assertEqual(pool.prefill_setup['shapes_per_lane'], 64)
            self.assertEqual(pool.prefill_setup['capture_thread_ids'], owners)
            self.assertNotIn('prefill_setup', pool.setup)
            self.assertEqual(pool.setup['shapes_per_lane'], 191)
        finally:
            pool.close()
        executors.clear()
        with patch.object(module, 'ThreadPoolExecutor', side_effect=track_executor), \
             patch.object(module.ExactPrefixGraphPool, '_initialize_lane', side_effect=initialize), \
             patch.object(module.PrefillGraphBank, 'capture', side_effect=RuntimeError('injected prefill capture error')), \
             redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(RuntimeError, 'prefill capture error'):
                module.ExactPrefixGraphPool(proxy, 192, False, prefill_graph=True)
        self.assertEqual(len(executors), 2)
        for executor in executors:
            with self.assertRaises(RuntimeError):
                executor.submit(lambda: None)

    def test_prefill_worker_error_waits_other_lane_and_prevents_dynamic_fallback(self):
        r = runner('legacy_baseline')
        pool = attach_integrated_pool(r)
        seen = []
        original = pool.lanes[1].prefill_bank.generate_encoded
        def other(ids, count):
            seen.append(threading.get_ident())
            return original(ids, count)
        try:
            with patch.object(pool.lanes[0].prefill_bank, 'generate_encoded', side_effect=RuntimeError('prefill worker error')), \
                 patch.object(pool.lanes[1].prefill_bank, 'generate_encoded', side_effect=other), \
                 patch.object(r, '_generate_chunk', side_effect=AssertionError('No dynamic fallback after worker failure')):
                with self.assertRaisesRegex(RuntimeError, 'prefill worker error'):
                    r.generate_batch(['1', '2', ' '.join(['3'] * 65)], 128)
            self.assertEqual(seen, [pool.lanes[1].capture_thread_id])
            self.assertTrue(r.generate('1', 4)['tokens'])
        finally:
            r.close()


if __name__ == '__main__':
    torch.set_num_threads(1)
    unittest.main(verbosity=2)
