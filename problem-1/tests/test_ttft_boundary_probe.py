"""Boundary observation invariants on tiny Qwen and real retained CPU workers.

CPU graph replay stubs do not establish HIP performance or GPU kernel cost.
Controlled timing rows below exercise report arithmetic, not actual speed.
"""
import gc
import importlib.util
from pathlib import Path
import statistics
import threading
import unittest
from unittest.mock import patch

import torch

from test_submission import runner
from test_prefix_graph_submission import attach_cpu_pool


SOURCE = Path(__file__).resolve().parents[1] / 'submission' / 'probe_ttft_boundary.py'
spec = importlib.util.spec_from_file_location('ttft_boundary_probe_under_test', SOURCE)
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)


class TtftBoundaryProbeTests(unittest.TestCase):
    def setUp(self):
        self.runner = runner('legacy_baseline')
        self.pool = attach_cpu_pool(self.runner, 192, clear_kv=False)
        self.encoded = [1, 2, 3, 4]

    def tearDown(self):
        self.runner.close()

    def test_full_and_prefill_paths_preserve_output_owner_addresses_and_existing_graphs(self):
        graph = self.pool.lanes[0].graph
        before = probe.identity(self.pool)
        threads = []
        hook = self.runner.model.register_forward_pre_hook(
            lambda _model, _args: threads.append(threading.get_ident()))
        try:
            control = probe.common.run_lane(None, self.pool, [self.encoded],
                                             'exact_prefix', include_cache=True)[0]
            with patch.object(type(graph), 'capture', side_effect=AssertionError('No new graph capture')):
                native = probe.run_lane(self.runner, self.encoded, 'native_full')
                with torch.inference_mode():
                    for tensor in graph.cache.storage.key_cache + graph.cache.storage.value_cache:
                        tensor.fill_(float('nan'))
                observed = probe.run_lane(self.runner, self.encoded, 'observed_full')
                prefill = probe.run_lane(self.runner, self.encoded, 'observed_prefill')
        finally:
            hook.remove()
        self.assertEqual(observed['generation']['tokens'], native['generation']['tokens'])
        self.assertEqual(observed['generation']['text'], native['generation']['text'])
        self.assertEqual(prefill['generation']['tokens'], [])
        self.assertEqual(prefill['generation']['prompt_len'], len(self.encoded))
        for row in (observed, prefill):
            self.assertEqual(row['prefill_prediction'], control['prefill_prediction'])
            self.assertEqual(row['worker_thread_id'], self.pool.lanes[0].capture_thread_id)
            self.assertEqual([p['name'] for p in row['phases']], list(probe.PHASES))
            self.assertTrue(all(p['wall_ms'] >= 0 and p['thread_cpu_ms'] >= 0 for p in row['phases']))
            self.assertGreater(row['generation']['ttft_s'], 0)
            self.assertGreaterEqual(row['generation']['total_s'], row['generation']['ttft_s'])
            self.assertAlmostEqual(row['generation']['ttft_s'] * 1000,
                                   sum(p['wall_ms'] for p in row['phases']) + row['residual_wall_ms'])
        self.assertEqual(set(threads), {self.pool.lanes[0].capture_thread_id})
        self.assertEqual(native['worker_thread_id'], self.pool.lanes[0].capture_thread_id)
        self.assertNotEqual(self.pool.lanes[0].capture_thread_id, threading.get_ident())
        self.assertEqual(before, probe.identity(self.pool))
        current = probe.common.cache_snapshot(graph.cache, len(self.encoded))
        for (key, value), (actual_key, actual_value) in zip(control['valid_kv'], current):
            self.assertTrue(torch.equal(key, actual_key))
            self.assertTrue(torch.equal(value, actual_value))

    def test_gc_callbacks_and_policy_survive_normal_observation_and_record_owner_collection(self):
        before, enabled = list(gc.callbacks), gc.isenabled()
        sentinel_calls, collected = [], []

        def sentinel(action, info):
            sentinel_calls.append((action, threading.get_ident()))

        def collect_once(_model, _args):
            if not collected:
                collected.append(True)
                gc.collect()

        gc.callbacks.append(sentinel)
        expected_callbacks = list(gc.callbacks)
        hook = self.runner.model.register_forward_pre_hook(collect_once)
        try:
            observed = probe.run_lane(self.runner, self.encoded, 'observed_prefill')
            self.assertEqual(gc.callbacks, expected_callbacks)
            self.assertEqual(gc.isenabled(), enabled)
            self.assertEqual(observed['gc_before']['enabled'], enabled)
            self.assertEqual(observed['gc_enabled_after'], enabled)
            self.assertTrue(observed['gc_events'])
            self.assertTrue(any(event['phase_start'] == 'model_forward_host'
                                and event['phase_end'] == 'model_forward_host'
                                for event in observed['gc_events']))
            for event in observed['gc_events']:
                self.assertEqual(event['worker_thread_id'], self.pool.lanes[0].capture_thread_id)
                self.assertGreaterEqual(event['wall_ms'], 0)
                self.assertGreaterEqual(event['thread_cpu_ms'], 0)
            self.assertTrue(any(action == 'stop' and owner == self.pool.lanes[0].capture_thread_id
                                for action, owner in sentinel_calls))
        finally:
            hook.remove()
            gc.callbacks[:] = before
            if gc.isenabled() != enabled:
                gc.enable() if enabled else gc.disable()

    def test_gc_callback_restoration_and_pool_reuse_after_model_failure(self):
        before, enabled = list(gc.callbacks), gc.isenabled()
        sentinel = lambda _action, _info: None
        gc.callbacks.append(sentinel)
        expected_callbacks = list(gc.callbacks)
        try:
            with patch.object(self.runner.model, 'forward', side_effect=RuntimeError('injected forward error')):
                with self.assertRaisesRegex(RuntimeError, 'injected forward error'):
                    probe.run_lane(self.runner, self.encoded, 'observed_full')
            self.assertEqual(gc.callbacks, expected_callbacks)
            self.assertEqual(gc.isenabled(), enabled)
            self.assertEqual(probe.run_lane(self.runner, self.encoded, 'observed_prefill')['generation']['tokens'], [])
            self.assertEqual(gc.callbacks, expected_callbacks)
        finally:
            gc.callbacks[:] = before
            if gc.isenabled() != enabled:
                gc.enable() if enabled else gc.disable()

    def test_fifteen_rotating_measurements_and_phase_medians_use_observed_values(self):
        report, order = {}, []
        counts = dict.fromkeys(probe.MODES, 0)
        bases = dict(zip(probe.MODES, (0.010, 0.020, 0.005)))
        factors = {'native_full': (3, 1, 2), 'observed_full': (3, 1, 2),
                   'observed_prefill': (3, 1, 2, 30, 4, 5, 8, 7, 6)}
        phase_wall = dict(zip(probe.PHASES, (0.1, 1.0, 0.2, 0.3, 0.4)))

        def controlled_lane(_runner, _encoded, mode):
            factor = 1
            if report.get('stage') == 'rotating_full_generation_and_prefill_bursts':
                order.append(mode)
                factor = factors[mode][counts[mode]]
                counts[mode] += 1
            ttft = bases[mode] * factor
            result = dict(generation=dict(tokens=[] if mode == 'observed_prefill' else [6] * 128,
                                           text='', prompt_len=len(self.encoded),
                                           ttft_s=ttft, total_s=ttft + (0 if mode == 'observed_prefill' else 1)),
                          worker_thread_id=self.pool.lanes[0].capture_thread_id)
            if mode != 'native_full':
                phases = [dict(name=name, wall_ms=phase_wall[name] * factor,
                               thread_cpu_ms=phase_wall[name] * factor / 2) for name in probe.PHASES]
                result.update(prefill_prediction=6, phases=phases, gc_events=[],
                              gc_before=dict(enabled=gc.isenabled(), counts=[0, 0, 0]),
                              gc_enabled_after=gc.isenabled(),
                              residual_wall_ms=ttft * 1000 - sum(p['wall_ms'] for p in phases))
            return result

        with patch.object(probe, 'run_lane', side_effect=controlled_lane), \
             patch.object(probe.common, 'run_lane', return_value=[{'prefill_prediction': 6}]), \
             patch.object(probe.common, 'snapshot') as snapshots:
            probe.experiment(self.runner, self.encoded, report)
        expected_order = []
        for trial in range(3):
            for mode in probe.MODES[trial:] + probe.MODES[:trial]:
                expected_order.extend([mode] * (3 if mode == 'observed_prefill' else 1))
        self.assertEqual(order, expected_order)
        self.assertEqual(len(report['measurements']), 15)
        self.assertEqual([row['mode'] for row in report['measurements']], expected_order)
        self.assertEqual([row['trial'] for row in report['measurements']], [1] * 5 + [2] * 5 + [3] * 5)
        self.assertEqual([row['previous_mode'] for row in report['measurements']],
                         ['observed_prefill_warmup'] + expected_order[:-1])
        self.assertTrue(all(row['driver_gap_ms'] >= 0 for row in report['measurements']))
        self.assertEqual(report['controls'], {'native_tokens': [6] * 128, 'prefill_prediction': 6})
        self.assertTrue(report['buffer_identity_unchanged'])
        self.assertEqual(report['status'], 'TTFT_BOUNDARY_DIAGNOSTIC_COMPLETE_NOT_CANDIDATE_OR_OFFICIAL_SCORE')
        self.assertEqual([call.args[0] for call in snapshots.call_args_list],
                         ['after_controls_and_warmup', 'after_round_1', 'after_round_2', 'after_round_3'])
        for row in report['measurements']:
            self.assertEqual(row['ttft_ms'], row['generation']['ttft_s'] * 1000)
            self.assertNotIn('prefill_tokens_per_sec', row)
            self.assertNotIn('decode_tokens_per_sec', row)
        for mode in probe.MODES:
            rows = [row for row in report['measurements'] if row['mode'] == mode]
            self.assertEqual(len(rows), 9 if mode == 'observed_prefill' else 3)
            self.assertEqual(report['medians'][mode]['ttft_ms'], statistics.median(row['ttft_ms'] for row in rows))
            for trial in range(1, 4):
                trial_rows = [row for row in rows if row['trial'] == trial]
                self.assertEqual([row['burst_index'] for row in trial_rows],
                                 [1, 2, 3] if mode == 'observed_prefill' else [1])
        for mode in probe.MODES[1:]:
            median_factor = statistics.median(factors[mode])
            for phase in probe.PHASES:
                values = report['observed_phase_medians'][mode][phase]
                self.assertAlmostEqual(values['wall_ms'], phase_wall[phase] * median_factor)
                self.assertAlmostEqual(values['thread_cpu_ms'], phase_wall[phase] * median_factor / 2)
        self.assertEqual(set(report['prefill_burst_medians']), {1, 2, 3})
        for burst, expected_median in ((1, 40), (2, 20), (3, 25)):
            values = [row['ttft_ms'] for row in report['measurements']
                      if row['mode'] == 'observed_prefill' and row['burst_index'] == burst]
            self.assertEqual(report['prefill_burst_medians'][burst]['ttft_ms'], statistics.median(values))
            self.assertAlmostEqual(report['prefill_burst_medians'][burst]['ttft_ms'], expected_median)

    def test_wrong_full_output_or_prefill_prediction_stops_before_measurements(self):
        for failure in ('tokens', 'prediction'):
            report = {}

            def wrong_lane(_runner, _encoded, mode):
                result = dict(generation=dict(tokens=[] if mode == 'observed_prefill' else [6] * 128,
                                               text='', prompt_len=len(self.encoded), ttft_s=0.001, total_s=1.0),
                              prefill_prediction=6, worker_thread_id=self.pool.lanes[0].capture_thread_id)
                if failure == 'tokens' and mode == 'observed_full':
                    result['generation']['tokens'][0] = 7
                if failure == 'prediction' and mode == 'observed_prefill':
                    result['prefill_prediction'] = 7
                return result

            with patch.object(probe, 'run_lane', side_effect=wrong_lane), \
                 patch.object(probe.common, 'run_lane', return_value=[{'prefill_prediction': 6}]), \
                 patch.object(probe.common, 'snapshot') as snapshots:
                with self.assertRaises(ValueError):
                    probe.experiment(self.runner, self.encoded, report)
            self.assertEqual(report.get('measurements', []), [])
            self.assertNotIn('medians', report)
            self.assertNotIn('observed_phase_medians', report)
            snapshots.assert_not_called()


if __name__ == '__main__':
    torch.set_num_threads(1)
    unittest.main(verbosity=2)
