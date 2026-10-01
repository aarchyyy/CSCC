"""Direct-prefill diagnosis tests; tiny Qwen and retained CPU worker stubs.

The stubs retain real Python cache updates during decode, whereas a captured HIP
graph replays native work. CPU results therefore test routing/state invariants,
not device performance or captured-kernel correctness.
"""
import importlib.util
from pathlib import Path
import statistics
import threading
import unittest
from unittest.mock import patch

import torch

from test_submission import module, runner
from test_prefix_graph_submission import attach_cpu_pool


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / '第一小题' / 'submission' / 'probe_prefill_direct.py'
spec = importlib.util.spec_from_file_location('direct_prefill_probe_under_test', SOURCE)
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)
metrics_spec = importlib.util.spec_from_file_location(
    'direct_prefill_official_metrics',
    ROOT / '第二次测试' / '补充' / '(小)第一题' / 'code' / 'eval' / 'metrics.py')
metrics = importlib.util.module_from_spec(metrics_spec)
metrics_spec.loader.exec_module(metrics)


class DirectPrefillProbeTests(unittest.TestCase):
    def setUp(self):
        self.runner = runner('legacy_baseline')
        self.pool = attach_cpu_pool(self.runner, 192, clear_kv=False)

    def tearDown(self):
        self.runner.close()

    @torch.inference_mode()
    def test_direct_update_returns_current_kv_and_writes_fixed_storage_then_decode_falls_back(self):
        graph = self.pool.lanes[0].graph
        cache = graph.cache
        self.assertNotIn('update', cache.__dict__)
        pointers = [tensor.data_ptr() for tensor in cache.storage.key_cache + cache.storage.value_cache]
        key = torch.arange(32, dtype=torch.float32).view(1, 2, 2, 8).transpose(1, 2)
        value = key + 100
        self.assertFalse(key.is_contiguous())
        self.assertFalse(value.is_contiguous())
        kwargs = {'cache_position': torch.tensor([0, 1])}
        stats = dict(direct_calls=0, fallback_calls=0)
        with probe.temporary_prefill(cache, True, stats):
            cache.reset(clear=False)
            cache.prepare(0, 2)
            returned_key, returned_value = cache.update(key, value, 0, kwargs)
            self.assertIs(returned_key, key)
            self.assertIs(returned_value, value)
            self.assertTrue(torch.equal(cache.storage.key_cache[0][:, :, :2], key))
            self.assertTrue(torch.equal(cache.storage.value_cache[0][:, :, :2], value))
            cache.prepare(2, 3)
            next_key = torch.full((1, 2, 1, 8), 50.0)
            next_value = next_key + 100
            returned_key, returned_value = cache.update(
                next_key, next_value, 0, {'cache_position': torch.tensor([2])})
            self.assertEqual(returned_key.shape[-2], 3)
            self.assertEqual(returned_value.shape[-2], 3)
            self.assertTrue(torch.equal(returned_key[:, :, :2], key))
            self.assertTrue(torch.equal(returned_value[:, :, :2], value))
            self.assertTrue(torch.equal(returned_key[:, :, 2:], next_key))
            self.assertTrue(torch.equal(returned_value[:, :, 2:], next_value))
        self.assertEqual(stats, {'direct_calls': 1, 'fallback_calls': 1})
        self.assertNotIn('update', cache.__dict__)
        self.assertEqual(pointers, [tensor.data_ptr() for tensor in
                                    cache.storage.key_cache + cache.storage.value_cache])

    @torch.inference_mode()
    def test_fast_guard_and_exception_restore_a_preexisting_instance_update(self):
        cache = self.pool.lanes[0].graph.cache
        original = cache.update
        calls = []

        def existing_update(key, value, layer, cache_kwargs=None):
            calls.append((cache.past_length, cache.visible_length))
            return original(key, value, layer, cache_kwargs)

        cache.update = existing_update
        stats = dict(direct_calls=0, fallback_calls=0)
        key = torch.zeros(1, 2, 2, 8)
        kwargs = {'cache_position': torch.tensor([0, 1])}
        with self.assertRaisesRegex(RuntimeError, 'injected failure'):
            with probe.temporary_prefill(cache, True, stats):
                # An incomplete first-prefix update must retain the old path.
                cache.prepare(0, 3)
                result, _ = cache.update(key, key, 0, kwargs)
                self.assertEqual(result.shape[-2], 3)
                # A nonzero past length must never enter direct prefill, even
                # if the incoming K/V happen to cover the full visible width.
                cache.prepare(1, 2)
                cache.update(key, key, 0, kwargs)
                raise RuntimeError('injected failure')
        self.assertEqual(stats, {'direct_calls': 0, 'fallback_calls': 2})
        self.assertEqual(calls, [(0, 3), (1, 2)])
        self.assertIs(cache.__dict__['update'], existing_update)

    def test_prefill_valid_kv_predictions_and_buffer_addresses_match_existing_route(self):
        encoded = [[1, 2], [4], list(range(1, 17)), [1, 2], [4]]
        graph = self.pool.lanes[0].graph
        buffers = graph.cache.storage.key_cache + graph.cache.storage.value_cache + [graph.token, graph.position]
        pointers = [tensor.data_ptr() for tensor in buffers]
        graphs = {pos: id(value) for pos, value in graph.graphs.items()}
        with patch.object(module.ExactPrefixGraph, 'capture',
                          side_effect=AssertionError('No new capture during diagnosis')):
            expected = probe.prefill_rows(module, self.runner, encoded, 'existing')
            with torch.inference_mode():
                for tensor in graph.cache.storage.key_cache + graph.cache.storage.value_cache:
                    tensor.fill_(float('nan'))
            actual = probe.prefill_rows(module, self.runner, encoded, 'direct_prefill')
        for ids, left, right in zip(encoded, expected, actual):
            self.assertEqual(left['prefill_prediction'], right['prefill_prediction'])
            self.assertEqual(right['prompt_len'], len(ids))
            self.assertEqual(right['worker_thread_id'], self.pool.lanes[0].capture_thread_id)
            self.assertEqual(len(right['valid_kv']), self.runner.model.config.num_hidden_layers)
            for (key, value), (actual_key, actual_value) in zip(left['valid_kv'], right['valid_kv']):
                self.assertTrue(torch.equal(key, actual_key))
                self.assertTrue(torch.equal(value, actual_value))
                self.assertEqual(actual_key.shape[-2], len(ids))
        current_buffers = graph.cache.storage.key_cache + graph.cache.storage.value_cache + [graph.token, graph.position]
        self.assertEqual(pointers, [tensor.data_ptr() for tensor in current_buffers])
        self.assertEqual(graphs, {pos: id(value) for pos, value in graph.graphs.items()})
        self.assertNotIn('update', graph.cache.__dict__)

    def test_real_single_and_batch_generation_retain_threads_order_and_decode_semantics(self):
        prompts = ['1 2', '4', '1 2 3 4 5', '1 2']
        threads = []
        hook = self.runner.model.register_forward_pre_hook(
            lambda _model, _args: threads.append(threading.get_ident()))
        before_worker = self.pool.__dict__.get('_worker')
        try:
            for batch in (False, True):
                expected, old_direct = probe.generate(self.runner, 'existing', prompts, count=8, batch=batch)
                actual, direct = probe.generate(self.runner, 'direct_prefill', prompts, count=8, batch=batch)
                self.assertEqual(old_direct, 0)
                self.assertEqual(direct, len(prompts) * self.runner.model.config.num_hidden_layers)
                self.assertEqual([row['tokens'] for row in actual], [row['tokens'] for row in expected])
                self.assertEqual([row['prompt_len'] for row in actual], [2, 1, 5, 2])
                self.assertTrue(all(row['total_s'] >= row['ttft_s'] > 0 for row in actual))
                for lane in self.pool.lanes:
                    self.assertNotIn('update', lane.graph.cache.__dict__)
        finally:
            hook.remove()
        self.assertEqual(set(threads), {lane.capture_thread_id for lane in self.pool.lanes})
        self.assertIs(self.pool.__dict__.get('_worker'), before_worker)

    def test_worker_failure_restores_cache_updates_and_pool_dispatch(self):
        before_worker = self.pool.__dict__.get('_worker')
        with patch.object(self.pool.lanes[0].graph, 'generate_encoded',
                          side_effect=RuntimeError('injected worker failure')):
            with self.assertRaisesRegex(RuntimeError, 'injected worker failure'):
                probe.generate(self.runner, 'direct_prefill', ['1'], count=3)
        self.assertIs(self.pool.__dict__.get('_worker'), before_worker)
        for lane in self.pool.lanes:
            self.assertNotIn('update', lane.graph.cache.__dict__)
        self.assertTrue(probe.generate(self.runner, 'existing', ['1'], count=3)[0][0]['tokens'])

    def test_three_paired_rounds_use_full_generation_metrics_and_medians(self):
        prompts = ['1', '2 3 4']
        refs = [[1] * 128, [4] * 128]
        report, timed_order = {}, []
        trials = dict.fromkeys(probe.MODES, 0)
        prefill_time = {'existing': 0.001, 'direct_prefill': 0.002}
        decode_time = {'existing': 0.008, 'direct_prefill': 0.004}

        def controlled_generate(_runner, mode, inputs, count=128, batch=False):
            factor = 1
            if report.get('stage') == 'same_runner_three_paired_full_128_token_sequential_timings':
                timed_order.append(mode)
                factor = (3, 1, 2)[trials[mode]]
                trials[mode] += 1
                self.assertFalse(batch)
                self.assertEqual(count, 128)
                self.assertEqual(inputs, prompts)
            rows = []
            for prompt in inputs:
                encoded = self.runner.tokenizer(prompt)['input_ids']
                tokens = [encoded[-1]] * count
                ttft = prefill_time[mode] * factor * len(encoded)
                rows.append(dict(tokens=tokens, text=self.runner.tokenizer.decode(tokens),
                                 prompt_len=len(encoded), ttft_s=ttft,
                                 total_s=ttft + decode_time[mode] * factor * len(tokens)))
            calls = len(inputs) * self.runner.model.config.num_hidden_layers if mode == 'direct_prefill' else 0
            return rows, calls

        with patch.object(probe, 'generate', side_effect=controlled_generate), \
             patch.object(probe.common, 'snapshot') as snapshots, \
             patch.object(metrics, 'compute_sequential_metrics',
                          wraps=metrics.compute_sequential_metrics) as formula:
            probe.experiment(module, self.runner, prompts, refs, prompts, report, metrics)
        expected_order = ['existing', 'direct_prefill', 'direct_prefill', 'existing',
                          'existing', 'direct_prefill']
        self.assertEqual(timed_order, expected_order)
        self.assertEqual([row['mode'] for row in report['measurements']], expected_order)
        self.assertEqual([row['trial'] for row in report['measurements']], [1, 1, 2, 2, 3, 3])
        self.assertEqual(formula.call_count, 6)
        self.assertEqual(len(report['checks']), 15)
        self.assertTrue(all(row['status'] == 'PASS' for row in report['checks']))
        self.assertEqual(report['status'], 'DIRECT_PREFILL_PROBE_PASS_NOT_OFFICIAL_SCORE')
        self.assertTrue(report['buffer_identity_unchanged'])
        self.assertEqual(len(report['coverage']), 7)
        self.assertEqual(snapshots.call_args_list[0].args[0], 'after_output_gates_and_warmup')
        self.assertEqual([call.args[0] for call in snapshots.call_args_list[1:]],
                         [f'after_trial_{row["trial"]}_{row["mode"]}' for row in report['measurements']])
        for measurement, call in zip(report['measurements'], formula.call_args_list):
            rows = call.args[0]
            total_ttft = sum(row['ttft_s'] for row in rows)
            total_tokens = sum(len(row['tokens']) for row in rows)
            total_decode = sum(row['total_s'] - row['ttft_s'] for row in rows)
            self.assertAlmostEqual(measurement['ttft_ms'], total_ttft / len(rows) * 1000)
            self.assertAlmostEqual(measurement['tpot_ms'], total_decode / total_tokens * 1000)
            self.assertAlmostEqual(measurement['prefill_tokens_per_sec'], 4 / total_ttft)
            self.assertEqual(measurement['output_tokens'], 256)
            self.assertEqual(measurement['requests'], 2)
            self.assertEqual([row['prompt_len'] for row in measurement['per_request']], [1, 3])
            self.assertTrue(all(row['output_tokens'] == 128 for row in measurement['per_request']))
            self.assertNotIn('decode_tokens_per_sec', measurement)
            self.assertNotIn('kv_cache_oom', measurement)
            self.assertEqual(measurement['direct_calls'], 4 if measurement['mode'] == 'direct_prefill' else 0)
        for mode, values in report['medians'].items():
            self.assertEqual(set(values), {'ttft_ms', 'tpot_ms', 'prefill_tokens_per_sec'})
            matching = [row for row in report['measurements'] if row['mode'] == mode]
            for field, value in values.items():
                self.assertEqual(value, statistics.median(row[field] for row in matching))
            self.assertAlmostEqual(values['ttft_ms'], prefill_time[mode] * 4 * 1000)
            self.assertAlmostEqual(values['tpot_ms'], decode_time[mode] * 2 * 1000)
            self.assertAlmostEqual(values['prefill_tokens_per_sec'], 1 / (prefill_time[mode] * 2))
        for pair in report['paired_differences']:
            rows = {row['mode']: row for row in report['measurements'] if row['trial'] == pair['trial']}
            for field in probe.KEYS:
                self.assertEqual(pair[field], rows['direct_prefill'][field] - rows['existing'][field])

    def test_cache_or_full_output_mismatch_stops_before_any_timing_measurement(self):
        prompts, refs = ['1'], [[1] * 128]
        original_prefill = probe.prefill_rows
        for failure in ('valid_kv', 'tokens'):
            report = {}

            def defective_prefill(_module, _runner, encoded, mode):
                rows = original_prefill(_module, _runner, encoded, mode)
                if failure == 'valid_kv' and mode == 'direct_prefill':
                    key, value = rows[0]['valid_kv'][0]
                    rows[0]['valid_kv'][0] = (key + 1, value)
                return rows

            def defective_generate(_runner, mode, inputs, count=128, batch=False):
                rows = []
                for prompt in inputs:
                    ids = self.runner.tokenizer(prompt)['input_ids']
                    tokens = [ids[-1]] * count
                    if failure == 'tokens' and mode == 'direct_prefill':
                        tokens[0] = (tokens[0] + 1) % 32
                    rows.append(dict(tokens=tokens, text=self.runner.tokenizer.decode(tokens),
                                     prompt_len=len(ids), ttft_s=0.001, total_s=1.0))
                calls = len(inputs) * self.runner.model.config.num_hidden_layers if mode == 'direct_prefill' else 0
                return rows, calls

            with patch.object(probe, 'prefill_rows', side_effect=defective_prefill), \
                 patch.object(probe, 'generate', side_effect=defective_generate), \
                 patch.object(probe.common, 'snapshot') as snapshots, \
                 patch.object(metrics, 'compute_sequential_metrics') as formula:
                with self.assertRaises(ValueError):
                    probe.experiment(module, self.runner, prompts, refs, prompts, report, metrics)
            self.assertEqual(report.get('measurements', []), [])
            self.assertNotIn('medians', report)
            self.assertEqual(report['checks'][-1]['status'], 'FAIL')
            snapshots.assert_not_called()
            formula.assert_not_called()


if __name__ == '__main__':
    torch.set_num_threads(1)
    unittest.main(verbosity=2)
