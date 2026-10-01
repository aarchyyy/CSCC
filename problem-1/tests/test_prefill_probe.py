"""Prefill diagnosis tests with tiny Qwen, retained CPU workers, no downloads.

CPU cache equality and worker ownership checks do not prove HIP behavior. The
probe's strict valid-KV comparison is an additional diagnosis gate, not a change
to the submission's public correctness criterion.
"""
import importlib.util
import json
from pathlib import Path
import statistics
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import torch

from test_submission import module, runner
from test_prefix_graph_submission import attach_cpu_pool


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / '第一小题' / 'submission' / 'probe_prefill.py'
spec = importlib.util.spec_from_file_location('prefill_probe_under_test', SOURCE)
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)
metrics_spec = importlib.util.spec_from_file_location(
    'prefill_probe_official_metrics',
    ROOT / '第二次测试' / '补充' / '(小)第一题' / 'code' / 'eval' / 'metrics.py')
metrics = importlib.util.module_from_spec(metrics_spec)
metrics_spec.loader.exec_module(metrics)


def copied_rows(rows):
    copied = []
    for row in rows:
        result = dict(row)
        if 'valid_kv' in row:
            result['valid_kv'] = [(key.clone(), value.clone())
                                  for key, value in row['valid_kv']]
        copied.append(result)
    return copied


class PrefillProbeTests(unittest.TestCase):
    def setUp(self):
        self.runner = runner('legacy_baseline')
        self.pool = attach_cpu_pool(self.runner, 64, clear_kv=False)
        self.encoded = [[1, 2, 3], [4], list(range(1, 17)), [1, 2, 3], [4]]

    def tearDown(self):
        self.runner.close()

    def test_short_long_repeated_prefills_match_prediction_and_every_valid_kv(self):
        expected = probe.run_lane(module, self.pool, self.encoded,
                                  'dynamic_native', include_cache=True)
        report = {'checks': []}
        for mode in probe.MODES:
            actual = probe.run_lane(module, self.pool, self.encoded, mode,
                                    include_cache=True)
            probe.compare_rows(expected, actual, mode, report)
            self.assertEqual(len(actual), len(self.encoded))
            for ids, reference, row in zip(self.encoded, expected, actual):
                self.assertEqual(row['mode'], mode)
                self.assertEqual(row['prompt_len'], len(ids))
                self.assertEqual(row['prefill_prediction'], reference['prefill_prediction'])
                self.assertGreaterEqual(row['ttft_s'], 0.0)
                if mode != 'dynamic_native':
                    self.assertEqual(row['fixed_token'], row['prefill_prediction'])
                    self.assertEqual(row['fixed_position'], len(ids))
                self.assertEqual(len(row['valid_kv']), self.runner.model.config.num_hidden_layers)
                for (ref_key, ref_value), (key, value) in zip(reference['valid_kv'], row['valid_kv']):
                    self.assertEqual(key.shape[-2], len(ids))
                    self.assertEqual(value.shape[-2], len(ids))
                    self.assertEqual(key.device.type, 'cpu')
                    self.assertTrue(torch.equal(key, ref_key))
                    self.assertTrue(torch.equal(value, ref_value))
        # Later calls must not mutate earlier snapshots of a repeated request.
        for first, repeated in [(0, 3), (1, 4)]:
            for (first_key, first_value), (key, value) in zip(
                    expected[first]['valid_kv'], expected[repeated]['valid_kv']):
                self.assertTrue(torch.equal(first_key, key))
                self.assertTrue(torch.equal(first_value, value))

    def test_exact_prefix_overwrites_visible_poison_and_keeps_storage_and_graph_addresses(self):
        graph = self.pool.lanes[0].graph
        cache = graph.cache.storage
        before = [tensor.data_ptr() for tensor in cache.key_cache + cache.value_cache]
        fixed_addresses = (graph.token.data_ptr(), graph.position.data_ptr())
        graphs = {position: id(value) for position, value in graph.graphs.items()}
        expected = probe.run_lane(module, self.pool, self.encoded,
                                  'dynamic_native', include_cache=True)
        with torch.inference_mode():
            for tensor in cache.key_cache + cache.value_cache:
                tensor.fill_(float('nan'))
        with patch.object(module.ExactPrefixGraph, 'capture',
                          side_effect=AssertionError('No capture during prefill diagnosis')):
            actual = probe.run_lane(module, self.pool, self.encoded,
                                    'exact_prefix', include_cache=True)
        probe.compare_rows(expected, actual, 'poisoned prefix storage', {'checks': []})
        self.assertEqual(before, [tensor.data_ptr() for tensor in cache.key_cache + cache.value_cache])
        self.assertEqual(fixed_addresses, (graph.token.data_ptr(), graph.position.data_ptr()))
        self.assertEqual(graphs, {position: id(value) for position, value in graph.graphs.items()})
        for row in actual:
            for key, value in row['valid_kv']:
                self.assertTrue(torch.isfinite(key).all())
                self.assertTrue(torch.isfinite(value).all())

    def test_every_mode_runs_on_the_retained_lane_zero_worker(self):
        threads = []
        hook = self.runner.model.register_forward_pre_hook(
            lambda _model, _args: threads.append(threading.get_ident()))
        try:
            for mode in probe.MODES:
                probe.run_lane(module, self.pool, self.encoded, mode)
        finally:
            hook.remove()
        self.assertEqual(len(threads), len(self.encoded) * len(probe.MODES))
        self.assertEqual(set(threads), {self.pool.lanes[0].capture_thread_id})
        self.assertNotEqual(self.pool.lanes[0].capture_thread_id, threading.get_ident())
        self.assertNotEqual(self.pool.lanes[0].capture_thread_id,
                            self.pool.lanes[1].capture_thread_id)

    def test_prediction_and_valid_kv_differences_fail_the_extra_diagnostic_gate(self):
        expected = probe.run_lane(module, self.pool, self.encoded[:2],
                                  'dynamic_native', include_cache=True)
        for field in ('prediction', 'key', 'value'):
            actual = copied_rows(expected)
            if field == 'prediction':
                actual[0]['prefill_prediction'] = (actual[0]['prefill_prediction'] + 1) % 32
            else:
                key, value = actual[0]['valid_kv'][0]
                if field == 'key':
                    key[0, 0, 0, 0] += 1
                else:
                    value[0, 0, 0, 0] += 1
            report = {'checks': []}
            with self.assertRaises(ValueError):
                probe.compare_rows(expected, actual, field, report)

    def test_three_rotating_rounds_use_unchanged_metrics_and_report_only_prefill_fields(self):
        encoded = [[1], [2, 3, 4]]
        report = {}
        timed_order, trial_counts = [], dict.fromkeys(probe.MODES, 0)
        mode_time = dict(zip(probe.MODES, (0.001, 0.002, 0.003)))

        def controlled_lane(_module, _pool, prompts, mode, include_cache=False):
            factor = 1
            if report.get('stage') == 'same_lane_three_round_rotating_prefill_timings':
                timed_order.append(mode)
                factor = (3, 1, 2)[trial_counts[mode]]
                trial_counts[mode] += 1
            rows = []
            for ids in prompts:
                row = dict(mode=mode, prompt_len=len(ids), ttft_s=mode_time[mode] * factor * len(ids),
                           prefill_prediction=17, worker_thread_id=self.pool.lanes[0].capture_thread_id)
                if include_cache:
                    row['valid_kv'] = [(torch.zeros(1, 1, len(ids), 1),
                                        torch.ones(1, 1, len(ids), 1))]
                rows.append(row)
            return rows

        with patch.object(probe, 'run_lane', side_effect=controlled_lane), \
             patch.object(probe, 'snapshot') as snapshots, \
             patch.object(metrics, 'compute_sequential_metrics',
                          wraps=metrics.compute_sequential_metrics) as formula:
            probe.experiment(module, self.runner, encoded, report, metrics)
        expected_order = list(probe.MODES) + list(probe.MODES[1:] + probe.MODES[:1]) + \
                         list(probe.MODES[2:] + probe.MODES[:2])
        self.assertEqual(timed_order, expected_order)
        self.assertEqual([row['mode'] for row in report['measurements']], expected_order)
        self.assertEqual([row['trial'] for row in report['measurements']], [1] * 3 + [2] * 3 + [3] * 3)
        self.assertEqual(len(report['checks']), 12)
        self.assertTrue(all(row['status'] == 'PASS' for row in report['checks']))
        self.assertEqual(report['status'], 'PREFILL_DIAGNOSTIC_PASS_NOT_CANDIDATE_OR_OFFICIAL_SCORE')
        self.assertEqual([call.args[0] for call in snapshots.call_args_list],
                         ['after_validation_and_warmup', 'after_round_1', 'after_round_2', 'after_round_3'])
        self.assertEqual(formula.call_count, 9)
        for measurement, call in zip(report['measurements'], formula.call_args_list):
            rows = call.args[0]
            self.assertTrue(all(row['tokens'] == [] and row['total_s'] == row['ttft_s'] for row in rows))
            total_ttft = sum(row['ttft_s'] for row in rows)
            self.assertAlmostEqual(measurement['ttft_ms'], total_ttft / len(rows) * 1000)
            self.assertAlmostEqual(measurement['prefill_tokens_per_sec'],
                                   sum(len(ids) for ids in encoded) / total_ttft)
            self.assertNotIn('tpot_ms', measurement)
            self.assertNotIn('decode_tokens_per_sec', measurement)
            self.assertEqual(measurement['requests'], len(encoded))
            self.assertEqual([row['prompt_len'] for row in measurement['per_request']], [1, 3])
            self.assertTrue(all(row['worker_thread_id'] == self.pool.lanes[0].capture_thread_id
                                for row in measurement['per_request']))
        for mode, stats in report['medians'].items():
            self.assertEqual(set(stats), {'ttft_ms', 'prefill_tokens_per_sec'})
            rows = [row for row in report['measurements'] if row['mode'] == mode]
            for field in stats:
                self.assertEqual(stats[field], statistics.median(row[field] for row in rows))
            self.assertAlmostEqual(stats['ttft_ms'], mode_time[mode] * 4 * 1000)
            self.assertAlmostEqual(stats['prefill_tokens_per_sec'], 1 / (mode_time[mode] * 2))
        self.assertAlmostEqual(report['grouped_path_differences_ms']['prefix_minus_aligned_dynamic'], 4)
        self.assertAlmostEqual(report['grouped_path_differences_ms']['aligned_minus_native_dynamic'], 4)

    def test_prediction_or_kv_failure_stops_before_any_timing_measurement(self):
        original = probe.run_lane
        for field in ('prediction', 'key', 'value'):
            report, timed_calls = {}, []

            def defective_lane(_module, _pool, prompts, mode, include_cache=False):
                if not include_cache:
                    timed_calls.append(mode)
                rows = original(_module, _pool, prompts, mode, include_cache)
                if mode == 'dynamic_aligned' and include_cache:
                    rows = copied_rows(rows)
                    if field == 'prediction':
                        rows[0]['prefill_prediction'] = (rows[0]['prefill_prediction'] + 1) % 32
                    else:
                        key, value = rows[0]['valid_kv'][0]
                        (key if field == 'key' else value)[0, 0, 0, 0] += 1
                return rows

            with patch.object(probe, 'run_lane', side_effect=defective_lane), \
                 patch.object(probe, 'snapshot') as snapshots, \
                 patch.object(metrics, 'compute_sequential_metrics') as formula:
                with self.assertRaises(ValueError):
                    probe.experiment(module, self.runner, self.encoded[:2], report, metrics)
            self.assertEqual(report.get('measurements', []), [])
            self.assertNotIn('medians', report)
            self.assertEqual(timed_calls, [])
            self.assertEqual(report['checks'][-1]['status'], 'FAIL')
            snapshots.assert_not_called()
            formula.assert_not_called()

    def test_main_saves_parseable_evidence_when_worker_cleanup_fails(self):
        for failure in (RuntimeError('injected cleanup error'),
                        KeyboardInterrupt('injected cleanup interruption')):
            with self.subTest(failure=type(failure).__name__), \
                 tempfile.TemporaryDirectory(prefix='prefill-main-test-') as directory:
                root = Path(directory)
                for relative, text in {
                    'submission/submission.py': '# local test fixture; not executed\n',
                    'eval/metrics.py': '# local test fixture; not executed\n',
                    'data/dataset_B_throughput.jsonl':
                        '{"prompt": "1 2"}\n{"prompt": "7 8 9"}\n',
                }.items():
                    path = root / relative
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(text, encoding='utf-8')
                environment = {key: str(root / key.lower()) for key in
                               ('HF_HOME', 'XDG_CACHE_HOME', 'XDG_CONFIG_HOME', 'MIOPEN_USER_DB_PATH')}

                def completed_diagnosis(_module, _runner, encoded, report, _metrics):
                    self.assertEqual(encoded, [[1, 2], [7, 8, 9]])
                    report.update(status='PREFILL_DIAGNOSTIC_PASS_NOT_CANDIDATE_OR_OFFICIAL_SCORE',
                                  stage='test_diagnostic_complete', preserved_evidence='before cleanup')

                fake_submission = SimpleNamespace(create_runner=lambda _path: self.runner)
                with patch.dict(probe.os.environ, environment), \
                     patch.object(sys, 'argv', ['probe_prefill.py', '--code-root', str(root)]), \
                     patch.object(probe, 'load_module', side_effect=[fake_submission, metrics]), \
                     patch.object(probe, 'idle_check'), \
                     patch.object(probe, 'snapshot'), \
                     patch.object(probe, 'experiment', side_effect=completed_diagnosis), \
                     patch.object(torch.cuda, 'get_device_name', return_value='CPU fixture'), \
                     patch.object(self.pool, 'close', side_effect=failure) as cleanup:
                    code = probe.main()
                cleanup.assert_called_once_with()
                self.assertEqual(code, 2)
                summaries = list((root / 'logs').glob('prefill-probe-*/summary.json'))
                self.assertEqual(len(summaries), 1)
                report = json.loads(summaries[0].read_text(encoding='utf-8'))
                self.assertEqual(report['status'], 'FAIL')
                self.assertEqual(report['cleanup_error'], f'{type(failure).__name__}: {failure}')
                self.assertEqual(report['stage'], 'test_diagnostic_complete')
                self.assertEqual(report['preserved_evidence'], 'before cleanup')
                self.assertEqual(report['actual_requests'], 2)
                self.assertEqual(len(report['sha256']), 4)


if __name__ == '__main__':
    torch.set_num_threads(1)
    unittest.main(verbosity=2)
