"""Submission routing/state tests; CPU replay stubs do not prove HIP capture."""
from types import SimpleNamespace
import threading
import unittest
from unittest.mock import patch

import torch
from test_submission import runner, module
from test_static_graph_probe import IncrementModule


def attach_cpu_replay_stub(r, capacity):
    graph = module.ExactPrefixGraph(r, capacity)
    graph.graphs = {pos: SimpleNamespace(replay=lambda pos=pos: graph._step(pos))
                    for pos in range(1, capacity)}
    r.prefix_graph = graph
    return graph


def attach_cpu_pool(r, capacity, clear_kv=False):
    proxy = SimpleNamespace(model=r.model, device=torch.device('cuda'), _sync=lambda: None)

    def initialize(runner_proxy, size, clear, index):
        graph = module.ExactPrefixGraph(r, size, clear)
        graph.graphs = {pos: SimpleNamespace(replay=lambda pos=pos: graph._step(pos))
                        for pos in range(1, size)}
        graph.setup = dict(cpu_stub=True)
        return SimpleNamespace(graph=graph, stream=None, capture_thread_id=threading.get_ident())

    with patch.object(module.ExactPrefixGraphPool, '_initialize_lane', side_effect=initialize):
        pool = module.ExactPrefixGraphPool(proxy, capacity, clear_kv)
    pool.runner = r
    r.prefix_graph_pool = pool
    return pool


class PrefixGraphSubmissionTests(unittest.TestCase):
    def test_two_lane_integrated_interfaces_order_repeat_and_dynamic_fallback(self):
        prompts = ['1', '1 2 3 4 5', '7 8', '1', '2 3 4 5 6', '7 8']
        for semantics in ('standard', 'legacy_baseline'):
            r = runner(semantics)
            expected = [r.generate(p, 8) for p in prompts]
            pool = attach_cpu_pool(r, 10)
            r.batch_replay = True
            originals = [lane.graph.generate_encoded for lane in pool.lanes]
            threads, active, dynamic_shapes = [[], []], set(), []
            guard = threading.Lock()

            def track(i):
                def generate(ids, count):
                    with guard:
                        active.add(i)
                    threads[i].append(threading.get_ident())
                    try:
                        return originals[i](ids, count)
                    finally:
                        with guard:
                            active.remove(i)
                return generate

            original_dynamic = r._generate_chunk

            def dynamic(ids, count):
                with guard:
                    self.assertFalse(active, 'Dynamic fallback must wait for both graph lanes')
                dynamic_shapes.append(len(ids))
                return original_dynamic(ids, count)

            try:
                with patch.object(pool.lanes[0].graph, 'generate_encoded', side_effect=track(0)), \
                     patch.object(pool.lanes[1].graph, 'generate_encoded', side_effect=track(1)), \
                     patch.object(r, '_generate_chunk', side_effect=dynamic):
                    for _ in range(2):
                        rows = r.generate_batch(prompts, 8)
                        self.assertEqual([x['tokens'] for x in rows], [x['tokens'] for x in expected])
                        self.assertEqual(r.last_batch_stats['graph_requests'], 4)
                        self.assertEqual(r.last_batch_stats['dynamic_single_requests'], 2)
                        self.assertEqual(r.last_batch_stats['graph_lanes'], 2)
                        self.assertEqual(r.last_batch_stats['replayed'], 0)
                        for row, ref in zip(rows, expected):
                            self.assertEqual(row['prompt_len'], ref['prompt_len'])
                            self.assertEqual(row['text'], ref['text'])
                            self.assertGreaterEqual(row['total_s'], row['ttft_s'])
                    self.assertEqual(r.generate('1', 8)['tokens'], expected[0]['tokens'])
                    self.assertEqual(r.last_batch_stats['graph_lanes'], 1)
                self.assertEqual(set(dynamic_shapes), {1})
                for i in range(2):
                    self.assertEqual(set(threads[i]), {pool.lanes[i].capture_thread_id})
                self.assertNotEqual(pool.lanes[0].graph.token.data_ptr(), pool.lanes[1].graph.token.data_ptr())
            finally:
                r.close()

    def test_two_lane_integrated_zero_eos_all_dynamic_and_closed_pool(self):
        for semantics in ('standard', 'legacy_baseline'):
            r = runner(semantics, model=IncrementModule())
            prompts = ['30', '28', '1 2 3 4 5 6 7']
            expected = [r.generate(p, 4)['tokens'] for p in prompts]
            pool = attach_cpu_pool(r, 8, clear_kv=True)
            try:
                self.assertEqual([x['tokens'] for x in r.generate_batch(prompts, 4)], expected)
                self.assertEqual(r.generate('1', 0)['tokens'], [])
                self.assertEqual(r.last_batch_stats['graph_lanes'], 0)
                self.assertEqual(r.last_batch_stats['dynamic_single_requests'], 1)
                long = prompts[2]
                self.assertEqual(r.generate_batch([long, long], 4)[0]['tokens'], expected[2])
                self.assertEqual(r.last_batch_stats['graph_lanes'], 0)
                self.assertEqual(r.generate_batch([]), [])
                with self.assertRaises(TypeError):
                    r.generate_batch(['1', None])
                with self.assertRaises(ValueError):
                    r.generate('1', -1)
            finally:
                r.close()
            r.close()
            self.assertTrue(pool._closed)
            with self.assertRaisesRegex(RuntimeError, 'closed'):
                r.generate('1', 4)

    def test_two_lane_failure_waits_for_other_lane_and_does_not_run_dynamic(self):
        r = runner('legacy_baseline')
        pool = attach_cpu_pool(r, 8)
        seen = []
        original = pool.lanes[1].graph.generate_encoded

        def other(ids, count):
            seen.append(threading.get_ident())
            return original(ids, count)

        before = (torch.backends.cuda.math_sdp_enabled(), torch.backends.cuda.flash_sdp_enabled(),
                  torch.backends.cuda.mem_efficient_sdp_enabled())
        try:
            with patch.object(pool.lanes[0].graph, 'generate_encoded', side_effect=RuntimeError('test failure')), \
                 patch.object(pool.lanes[1].graph, 'generate_encoded', side_effect=other), \
                 patch.object(r, '_generate_chunk', side_effect=AssertionError('No fallback after failure')):
                with self.assertRaisesRegex(RuntimeError, 'test failure'):
                    r.generate_batch(['1', '2', '1 2 3 4 5 6 7'], 4)
            self.assertEqual(seen, [pool.lanes[1].capture_thread_id])
            after = (torch.backends.cuda.math_sdp_enabled(), torch.backends.cuda.flash_sdp_enabled(),
                     torch.backends.cuda.mem_efficient_sdp_enabled())
            self.assertEqual(after, before)
            self.assertTrue(r.generate('1', 4)['tokens'])
        finally:
            r.close()

    def test_two_lane_rejects_wrong_thread_and_capture_error_closes_workers(self):
        r = runner('legacy_baseline')
        pool = attach_cpu_pool(r, 8)
        try:
            with self.assertRaisesRegex(RuntimeError, 'retained capture thread'):
                pool._worker(0, [(0, [1])], 4)
        finally:
            r.close()
        executors = []
        factory = module.ThreadPoolExecutor

        def tracked(**kwargs):
            executor = factory(**kwargs)
            executors.append(executor)
            return executor

        proxy = SimpleNamespace(model=r.model, device=torch.device('cuda'), _sync=lambda: None)
        with patch.object(module, 'ThreadPoolExecutor', side_effect=tracked), \
             patch.object(module.ExactPrefixGraphPool, '_initialize_lane', side_effect=RuntimeError('capture error')):
            with self.assertRaisesRegex(RuntimeError, 'capture error'):
                module.ExactPrefixGraphPool(proxy, 8, False)
        self.assertEqual(len(executors), 2)
        for executor in executors:
            with self.assertRaises(RuntimeError):
                executor.submit(lambda: None)

    @torch.inference_mode()
    def test_metadata_only_reset_matches_logits_with_poisoned_stale_slots(self):
        prompts = ['1 2 3 4 5 6 7 8', '7', '8 9 10', '7']
        for semantics in ('standard', 'legacy_baseline'):
            r = runner(semantics)
            graph = attach_cpu_replay_stub(r, 16)
            for prompt in prompts:
                observed = []
                handle = r.model.register_forward_hook(
                    lambda model, args, out: observed.append(out.logits.detach().clone()))
                try:
                    r.prefix_graph = None
                    expected = r.generate(prompt, 8)
                    baseline_logits = observed[:]
                    observed.clear()
                    r.prefix_graph = graph
                    graph.clear_kv = False
                    for cache in graph.cache.storage.key_cache + graph.cache.storage.value_cache:
                        cache.fill_(float('nan'))
                    actual = r.generate(prompt, 8)
                    self.assertEqual(expected['tokens'], actual['tokens'])
                    self.assertEqual(len(baseline_logits), len(observed))
                    for expected_logits, actual_logits in zip(baseline_logits, observed):
                        self.assertTrue(torch.equal(expected_logits, actual_logits))
                finally:
                    handle.remove()

    def test_both_interfaces_preserve_order_resets_and_dynamic_fallback(self):
        prompts = ['1 2', '7', '1 2 3 4 5', '1 2', '8 9 10']
        for semantics in ('standard', 'legacy_baseline'):
            r = runner(semantics)
            expected = [r.generate(p, 8) for p in prompts]
            graph = attach_cpu_replay_stub(r, 10)
            r.batch_replay = True
            pointers = [x.data_ptr() for x in graph.cache.storage.key_cache]
            results = r.generate_batch(prompts, 8)
            self.assertEqual([x['tokens'] for x in results], [x['tokens'] for x in expected])
            supported = sum(graph.supports(r.tokenizer(p)['input_ids'], 8) for p in prompts)
            self.assertEqual(r.last_batch_stats['graph_requests'], supported)
            self.assertEqual(r.last_batch_stats['dynamic_single_requests'], len(prompts) - supported)
            self.assertEqual(r.last_batch_stats['replayed'], 0)
            for p, row, ref in zip(prompts, results, expected):
                self.assertEqual(row['prompt_len'], len(p.split()))
                self.assertEqual(row['text'], ref['text'])
                self.assertGreater(row['ttft_s'], 0)
                self.assertGreaterEqual(row['total_s'], row['ttft_s'])
                self.assertEqual(r.generate(p, 8)['tokens'], ref['tokens'])
            self.assertEqual(pointers, [x.data_ptr() for x in graph.cache.storage.key_cache])

    def test_eos_first_token_semantics_zero_output_and_invalid_requests(self):
        for semantics, expected in [('standard', [31]), ('legacy_baseline', [0, 1, 2])]:
            r = runner(semantics, model=IncrementModule())
            attach_cpu_replay_stub(r, 8)
            self.assertEqual(r.generate('30', 3)['tokens'], expected)
            self.assertEqual(r.generate('28', 4)['tokens'], [29, 30, 31] if semantics == 'standard' else [30, 31])
            self.assertEqual(r.generate('2', 0)['tokens'], [])
            self.assertEqual(r.last_batch_stats['dynamic_single_requests'], 1)
            self.assertEqual(r.generate_batch([]), [])
            with self.assertRaises(ValueError):
                r.generate('2', -1)
            with self.assertRaises(TypeError):
                r.generate_batch(['2', None])

    def test_missing_graph_fails_before_forward_and_does_not_silently_fallback(self):
        r = runner('legacy_baseline')
        graph = attach_cpu_replay_stub(r, 8)
        del graph.graphs[3]
        with patch.object(r.model, 'forward', side_effect=AssertionError('Must fail before forward')):
            with self.assertRaisesRegex(RuntimeError, 'initialization is incomplete'):
                r.generate('1', 4)
        with self.assertRaises(ValueError):
            module.ExactPrefixGraph(r, 1)
        with self.assertRaises(RuntimeError):
            graph.capture()

    def test_memory_query_uses_explicit_device_index(self):
        graph = module.ExactPrefixGraph.__new__(module.ExactPrefixGraph)
        def memory_info(device):
            return (torch.cuda._utils._get_device_index(device), 100)
        with patch.object(torch.cuda, 'current_device', return_value=2), \
             patch.object(torch.cuda, 'mem_get_info', side_effect=memory_info):
            graph.device = torch.device('cuda')
            self.assertEqual(graph.memory_info(), (2, 100))
            graph.device = torch.device('cuda:1')
            self.assertEqual(graph.memory_info(), (1, 100))


if __name__ == '__main__':
    torch.set_num_threads(1)
    unittest.main(verbosity=2)
