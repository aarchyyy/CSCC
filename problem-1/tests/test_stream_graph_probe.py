"""CPU lane isolation/routing tests; not actual HIP stream/capture validation."""
from concurrent.futures import ThreadPoolExecutor
import importlib.util
from pathlib import Path
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import torch
from test_submission import runner, module as submission
from test_static_graph_probe import IncrementModule
from test_prefix_graph_submission import attach_cpu_pool

source = Path(__file__).resolve().parents[1] / 'submission/probe_stream_graph.py'
spec = importlib.util.spec_from_file_location('stream_probe', source)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
metric_path = Path(__file__).resolve().parents[2] / '第二次测试/补充/(小)第一题/code/eval/metrics.py'
metric_spec = importlib.util.spec_from_file_location('stream_compare_metrics', metric_path)
metrics = importlib.util.module_from_spec(metric_spec)
metric_spec.loader.exec_module(metrics)


def cpu_pool(r, capacity=16):
    pool = module.StreamGraphPool.__new__(module.StreamGraphPool)
    pool.runner, pool.lanes = r, []
    for _ in range(2):
        graph = submission.ExactPrefixGraph(r, capacity, clear_kv=False)
        graph.graphs = {pos: SimpleNamespace(replay=lambda pos=pos, graph=graph: graph._step(pos))
                        for pos in range(1, capacity)}
        pool.lanes.append(module.Lane(graph))
    pool.executor = ThreadPoolExecutor(max_workers=2)
    return pool


class StreamGraphProbeTests(unittest.TestCase):
    def test_integrated_compare_reuses_pool_and_rotates_modes_with_official_formula(self):
        r = runner('legacy_baseline')
        pool = attach_cpu_pool(r, 32)
        report = {}
        graph_ids = [id(lane.graph) for lane in pool.lanes]
        snapshots = []
        try:
            with patch.object(module, 'resource_snapshot', side_effect=lambda r, label, report: snapshots.append(label)), \
                 patch.object(submission.ExactPrefixGraph, 'capture', side_effect=AssertionError('No recapture')):
                module.integrated_compare(r, ['1', '2 3'], report, metrics, count=16)
            self.assertEqual(report['status'], 'INTEGRATED_COMPARISON_PASS_NOT_OFFICIAL_SCORE')
            self.assertEqual(len(report['checks']), 15)
            self.assertEqual(len(report['measurements']), 9)
            expected_order = ['dynamic_single', 'serial_graph', 'two_lane',
                              'serial_graph', 'two_lane', 'dynamic_single',
                              'two_lane', 'dynamic_single', 'serial_graph']
            self.assertEqual([m['mode'] for m in report['measurements']], expected_order)
            self.assertEqual([id(lane.graph) for lane in pool.lanes], graph_ids)
            self.assertEqual(len(snapshots), 4)
            for row in report['measurements']:
                self.assertEqual(row['requests'], 2)
                self.assertEqual(row['tokens_per_sec'], row['output_tokens'] / row['wall_s'])
                self.assertEqual('sequential_metrics' in row, row['mode'] != 'two_lane')
        finally:
            r.close()

    def test_integrated_compare_stops_at_mismatch_without_timings(self):
        r = runner('legacy_baseline')
        pool = attach_cpu_pool(r, 32)
        report = {}
        try:
            with patch.object(pool.lanes[0].graph, 'generate_encoded',
                              return_value=dict(tokens=[-1] * 16)), \
                 patch.object(module, 'resource_snapshot', side_effect=AssertionError('No timing snapshot')):
                with self.assertRaisesRegex(ValueError, 'Mismatch'):
                    module.integrated_compare(r, ['1', '2 3'], report, metrics, count=16)
            self.assertNotIn('measurements', report)
            self.assertEqual(report['stage'], 'integrated_comparison_correctness')
        finally:
            r.close()

    def test_resource_telemetry_is_optional_and_read_command_has_no_setters(self):
        help_output = '--showuse --showpids --showclocks --showmeminfo vram --setsclk'
        with patch.object(module.shutil, 'which', return_value='/test/rocm-smi'), \
             patch.object(module.subprocess, 'run', return_value=SimpleNamespace(stdout=help_output)):
            self.assertEqual(module.rocm_read_command(),
                             ['/test/rocm-smi', '--showuse', '--showpids', '--showclocks', '--showmeminfo', 'vram'])
        report = {'rocm_smi_read_command': ['/test/rocm-smi', '--showpids']}
        with patch.object(torch.cuda, 'is_available', return_value=False), \
             patch.object(module.subprocess, 'run', side_effect=module.subprocess.TimeoutExpired('tool', 5)):
            module.resource_snapshot(None, 'test_optional_telemetry', report)
        self.assertTrue(report['resource_snapshots'][0]['device_memory_unavailable'])
        self.assertIn('error', report['resource_snapshots'][0]['rocm_smi'])

    def test_isolated_cache_state_order_and_repeated_requests(self):
        prompts = ['1 2 3 4', '7', '8 9', '7', '1 2 3 4']
        for semantics in ('standard', 'legacy_baseline'):
            r = runner(semantics)
            expected = [r.generate(p, 8)['tokens'] for p in prompts]
            pool = cpu_pool(r)
            try:
                first, second = [lane.graph for lane in pool.lanes]
                self.assertNotEqual(first.token.data_ptr(), second.token.data_ptr())
                self.assertNotEqual(first.position.data_ptr(), second.position.data_ptr())
                self.assertNotEqual(first.cache.storage.key_cache[0].data_ptr(),
                                    second.cache.storage.key_cache[0].data_ptr())
                for parallel in (False, True, True, False):
                    rows = pool.generate_batch(prompts, 8, parallel)
                    self.assertEqual([row['tokens'] for row in rows], expected)
                    self.assertEqual([row['prompt_len'] for row in rows], [4, 1, 2, 1, 4])
                    self.assertTrue(all(row['total_s'] >= row['ttft_s'] > 0 for row in rows))
            finally:
                pool.close()

    def test_eos_and_single_request_dispatch(self):
        for semantics in ('standard', 'legacy_baseline'):
            r = runner(semantics, model=IncrementModule())
            prompts = ['30', '28', '2', '30']
            expected = [r.generate(p, 4)['tokens'] for p in prompts]
            pool = cpu_pool(r)
            try:
                self.assertEqual([x['tokens'] for x in pool.generate_batch(prompts, 4)], expected)
                self.assertEqual(pool.generate_batch(['30'], 4)[0]['tokens'], expected[0])
                self.assertEqual(pool.generate_batch([]), [])
            finally:
                pool.close()

    def test_unsupported_requests_fail_before_worker_dispatch(self):
        r = runner('legacy_baseline')
        pool = cpu_pool(r, 8)
        try:
            with patch.object(pool.executor, 'submit', side_effect=AssertionError('Must fail before dispatch')):
                with self.assertRaises(ValueError):
                    pool.generate_batch(['1 2 3'], 6)
                with self.assertRaises(TypeError):
                    pool.generate_batch(['1', None], 4)
                with self.assertRaises(ValueError):
                    pool.generate_batch(['1'], 0)
            with self.assertRaises(RuntimeError):
                module.StreamGraphPool(r, submission)
        finally:
            pool.close()

    def test_worker_failure_waits_for_other_lane_and_restores_backend_flags(self):
        r = runner('legacy_baseline')
        pool = cpu_pool(r)
        flags = lambda: (torch.backends.cuda.math_sdp_enabled(),
                         torch.backends.cuda.flash_sdp_enabled(),
                         torch.backends.cuda.mem_efficient_sdp_enabled())
        before, observed = flags(), []

        def other(ids, count):
            observed.append(flags())
            return dict(tokens=[1] * count)

        try:
            with patch.object(pool.lanes[0].graph, 'generate_encoded', side_effect=RuntimeError('test failure')), \
                 patch.object(pool.lanes[1].graph, 'generate_encoded', side_effect=other):
                with self.assertRaisesRegex(RuntimeError, 'test failure'):
                    pool.generate_batch(['1', '2'], 3)
            self.assertEqual(observed, [(True, False, False)])
            self.assertEqual(flags(), before)
            report = {}
            with self.assertRaises(ValueError):
                module.check(report, 'bad tokens', [[1]], [dict(tokens=[2])])
            self.assertEqual(report['checks'][0]['failures'][0]['first_difference'], 0)
        finally:
            pool.close()

    def test_diagnosis_isolates_paths_and_restores_graphs_without_timings(self):
        r = runner('legacy_baseline')
        prompts = ['1', '2 3']
        refs = [r.generate(p, 16)['tokens'] for p in prompts]
        pool = cpu_pool(r, 32)
        saved = [lane.graph.graphs for lane in pool.lanes]
        report = {}
        try:
            module.diagnose(r, pool, prompts, refs, 16, report)
            self.assertTrue(report['buffers_disjoint'])
            self.assertEqual(len(report['checks']), 12)
            self.assertEqual(set(report['diagnostic_summary'].values()), {'PASS'})
            self.assertEqual(report['status'], 'DIAGNOSTIC_COMPLETE_NOT_CANDIDATE_PASS')
            self.assertNotIn('measurements', report)
            for lane, graphs in zip(pool.lanes, saved):
                self.assertIs(lane.graph.graphs, graphs)
        finally:
            pool.close()

    def test_diagnosis_collects_token_failures_and_continues_isolation(self):
        r = runner('legacy_baseline')
        prompts = ['1', '2 3']
        refs = [r.generate(p, 16)['tokens'] for p in prompts]
        pool = cpu_pool(r, 32)
        worker = pool._worker

        def corrupted(lane_index, rows, count):
            results = worker(lane_index, rows, count)
            if lane_index == 1:
                for _, row in results:
                    row['tokens'] = [-1] * count
            return results

        report = {}
        try:
            with patch.object(pool, '_worker', side_effect=corrupted):
                module.diagnose(r, pool, prompts, refs, 16, report)
            self.assertEqual(len(report['checks']), 12)
            self.assertEqual(report['diagnostic_summary']['diagnostic main-thread lane 1'], 'FAIL')
            self.assertEqual(report['diagnostic_summary']['diagnostic SERIAL prefill/PARALLEL decode trial 1'], 'PASS')
            self.assertEqual(report['status'], 'DIAGNOSTIC_COMPLETE_NOT_CANDIDATE_PASS')
            self.assertNotIn('medians', report)
        finally:
            pool.close()

    def test_worker_capture_retains_distinct_threads_and_routes_all_requests(self):
        r = runner('legacy_baseline')
        template = cpu_pool(r, 32)
        lanes = template.lanes
        template.close()
        proxy = SimpleNamespace(model=r.model, tokenizer=r.tokenizer, prefix_graph=None,
                                device=torch.device('cuda'), _sync=lambda: None)
        capture_threads, active_capture, calls = [], [], [[], []]

        def initialize(runner_proxy, candidate, capacity, lane_index):
            self.assertFalse(active_capture, 'Captures must not overlap')
            active_capture.append(lane_index)
            lane = lanes[lane_index]
            lane.capture_thread_id = threading.get_ident()
            capture_threads.append(lane.capture_thread_id)
            active_capture.pop()
            return lane

        with patch.object(module.StreamGraphPool, '_initialize_lane', side_effect=initialize):
            pool = module.StreamGraphPool(proxy, submission, 32, capture_workers=True)
        originals = [lane.graph.generate_encoded for lane in lanes]

        def track(i):
            def generate(ids, count):
                calls[i].append(threading.get_ident())
                return originals[i](ids, count)
            return generate

        prompts = ['1', '2 3', '4', '5 6']
        expected = [r.generate(p, 16)['tokens'] for p in prompts]
        try:
            self.assertEqual(len(set(capture_threads)), 2)
            self.assertNotIn(threading.get_ident(), capture_threads)
            with patch.object(lanes[0].graph, 'generate_encoded', side_effect=track(0)), \
                 patch.object(lanes[1].graph, 'generate_encoded', side_effect=track(1)):
                for parallel in (False, True, True):
                    self.assertEqual([x['tokens'] for x in pool.generate_batch(prompts, 16, parallel)], expected)
                self.assertEqual(pool.generate_batch(['1'], 16)[0]['tokens'], expected[0])
            for i in range(2):
                self.assertTrue(calls[i])
                self.assertEqual(set(calls[i]), {capture_threads[i]})
        finally:
            pool.close()

    def test_worker_capture_failure_closes_both_executors(self):
        r = runner('legacy_baseline')
        proxy = SimpleNamespace(model=r.model, prefix_graph=None,
                                device=torch.device('cuda'), _sync=lambda: None)
        executors = []

        def executor_factory(**kwargs):
            executor = ThreadPoolExecutor(**kwargs)
            executors.append(executor)
            return executor

        def initialize(runner_proxy, candidate, capacity, lane_index):
            if lane_index == 1:
                raise RuntimeError('capture failure')
            return SimpleNamespace(capture_thread_id=threading.get_ident())

        with patch.object(module, 'ThreadPoolExecutor', side_effect=executor_factory), \
             patch.object(module.StreamGraphPool, '_initialize_lane', side_effect=initialize):
            with self.assertRaisesRegex(RuntimeError, 'capture failure'):
                module.StreamGraphPool(proxy, submission, capture_workers=True)
        self.assertEqual(len(executors), 2)
        for executor in executors:
            with self.assertRaises(RuntimeError):
                executor.submit(lambda: None)


if __name__ == '__main__':
    torch.set_num_threads(1)
    unittest.main(verbosity=2)
