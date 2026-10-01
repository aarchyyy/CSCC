"""CPU retained-owner/routing and pure protocol checks; not HIP evidence."""
from contextlib import redirect_stdout
from concurrent.futures import ThreadPoolExecutor
import copy
import importlib.util
import inspect
import io
from pathlib import Path
import sys
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import torch

from test_submission import runner, module as submission
from test_prefill_graph_submission import replay_bank


SOURCE = Path(__file__).resolve().parents[1] / 'submission/probe_three_lane.py'
spec = importlib.util.spec_from_file_location('three_lane_probe_for_test', SOURCE)
module = importlib.util.module_from_spec(spec)
with patch.object(sys, 'path', [str(SOURCE.parent), *sys.path]):
    spec.loader.exec_module(module)


def attach_cpu_three_pool(r, events=None):
    """Exercise the real retained executor constructor; replace capture only."""
    events = [] if events is None else events
    proxy = SimpleNamespace(model=r.model, tokenizer=r.tokenizer,
                            semantics=r.semantics, device=torch.device('cuda'), _sync=lambda: None)
    bank_type = inspect.unwrap(module.ThreeLaneProbePool._initialize_prefill_bank).__globals__['PrefillGraphBank']

    def initialize(_runner, capacity, clear, index):
        events.append(('decode', index, threading.get_ident()))
        graph = submission.ExactPrefixGraph(r, capacity, clear)
        graph.graphs = {pos: SimpleNamespace(replay=lambda pos=pos: graph._step(pos))
                        for pos in range(1, capacity)}
        graph.setup = dict(cpu_replay_stub=True, shapes=capacity - 1)
        return SimpleNamespace(graph=graph, stream=None, prefill_bank=None,
                               capture_thread_id=threading.get_ident())

    def capture(bank):
        events.append(('prefill', bank.owner_thread_id, threading.get_ident()))
        if bank.owner_thread_id != threading.get_ident():
            raise AssertionError('Prefill captured away from its retained owner')
        replay_bank(bank)

    with patch.object(module.ThreeLaneProbePool, '_initialize_lane', side_effect=initialize), \
         patch.object(bank_type, 'capture', autospec=True, side_effect=capture), \
         redirect_stdout(io.StringIO()):
        pool = module.ThreeLaneProbePool(proxy, capacity=192, clear_kv=False,
                                         prefill_graph=True, captured_lanes=3)
    pool.runner = r
    r.prefix_graph_pool = pool
    return pool


def lane_addresses(pool):
    return [set(t.data_ptr() for t in lane.graph.cache.storage.key_cache
                + lane.graph.cache.storage.value_cache + [lane.graph.token, lane.graph.position]
                + list(lane.prefill_bank.inputs.values()) + list(lane.prefill_bank.positions.values()))
            for lane in pool.lanes]


class ThreeLanePoolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prior_threads = torch.get_num_threads()
        torch.set_num_threads(1)

    @classmethod
    def tearDownClass(cls):
        torch.set_num_threads(cls.prior_threads)

    def test_three_retained_owners_capture_decode_before_prefill_with_disjoint_state(self):
        r, events = runner('legacy_baseline'), []
        pool = attach_cpu_three_pool(r, events)
        try:
            owners = [lane.capture_thread_id for lane in pool.lanes]
            self.assertEqual(len(pool.executors), 3)
            self.assertEqual(len(set(owners)), 3)
            self.assertEqual([event[0] for event in events], ['decode'] * 3 + ['prefill'] * 3)
            self.assertEqual([event[2] for event in events[:3]], owners)
            self.assertEqual([event[1] for event in events[3:]], owners)
            self.assertEqual(pool.active_lanes, 2)
            self.assertEqual([executor.submit(threading.get_ident).result()
                              for executor in pool.executors], owners)
            pointers = lane_addresses(pool)
            for i in range(3):
                self.assertIs(pool.lanes[i].graph.model, r.model)
                for j in range(i + 1, 3):
                    self.assertTrue(pointers[i].isdisjoint(pointers[j]))
            self.assertEqual(pool.setup['lanes'], 3)
            self.assertEqual(pool.prefill_setup['lanes'], 3)
        finally:
            r.close()
        for executor in pool.executors:
            with self.assertRaises(RuntimeError):
                executor.submit(lambda: None)

    def test_two_three_two_dispatch_restores_input_order_and_keeps_all_banks(self):
        r = runner('legacy_baseline')
        r.tokenizer.eos_token_id = 1000
        prompts = ['1 2', '7', '1 2 3 4 5', '7', '2 3', '1', '6', '9 10', '2', '1 2']
        references = [r.generate(prompt, 16) for prompt in prompts]
        pool = attach_cpu_three_pool(r)
        pointers, bank_ids = lane_addresses(pool), [id(lane.prefill_bank) for lane in pool.lanes]
        calls = [[], [], []]
        originals = [lane.prefill_bank.generate_encoded for lane in pool.lanes]

        def tracked(index):
            def generate(ids, count):
                calls[index].append(threading.get_ident())
                return originals[index](ids, count)
            return generate

        try:
            with patch.object(pool.lanes[0].prefill_bank, 'generate_encoded', side_effect=tracked(0)), \
                 patch.object(pool.lanes[1].prefill_bank, 'generate_encoded', side_effect=tracked(1)), \
                 patch.object(pool.lanes[2].prefill_bank, 'generate_encoded', side_effect=tracked(2)):
                for active, expected_counts in [(2, [5, 5, 0]), (3, [4, 3, 3]), (2, [5, 5, 0])]:
                    before = [len(values) for values in calls]
                    pool.set_active_lanes(active)
                    actual = r.generate_batch(prompts, 16)
                    self.assertEqual([row['tokens'] for row in actual], [row['tokens'] for row in references])
                    self.assertEqual([row['text'] for row in actual], [row['text'] for row in references])
                    self.assertEqual([row['prompt_len'] for row in actual], [row['prompt_len'] for row in references])
                    self.assertEqual(pool.last_lane_requests, expected_counts)
                    self.assertEqual([len(values) - prior for values, prior in zip(calls, before)], expected_counts)
                    self.assertEqual(r.last_batch_stats['graph_lanes'], active)
                    self.assertEqual(r.last_batch_stats['prefill_graph_requests'], 10)
                    self.assertEqual(r.last_batch_stats['dynamic_single_requests'], 0)
            for i in range(3):
                self.assertEqual(set(calls[i]), {pool.lanes[i].capture_thread_id})
            self.assertEqual(lane_addresses(pool), pointers)
            self.assertEqual([id(lane.prefill_bank) for lane in pool.lanes], bank_ids)
        finally:
            r.close()

    def test_mixed_graph_eager_prefill_and_dynamic_wait_for_every_lane(self):
        r = runner('legacy_baseline')
        r.tokenizer.eos_token_id = 1000
        prompts = [' '.join(['1'] * 65), '2', '3 4', '5', '2']
        references = [r.generate(prompt, 128) for prompt in prompts]
        pool = attach_cpu_three_pool(r)
        active, completed, guard = set(), [], threading.Lock()
        originals = [lane.prefill_bank.generate_encoded for lane in pool.lanes]
        dynamic = r._generate_chunk

        def tracked(index):
            def generate(ids, count):
                with guard:
                    active.add(index)
                try:
                    return originals[index](ids, count)
                finally:
                    with guard:
                        active.remove(index)
                        completed.append(index)
            return generate

        def checked_dynamic(ids, count):
            with guard:
                self.assertFalse(active)
                self.assertEqual(len(completed), 4)
            return dynamic(ids, count)

        try:
            pool.set_active_lanes(3)
            with patch.object(pool.lanes[0].prefill_bank, 'generate_encoded', side_effect=tracked(0)), \
                 patch.object(pool.lanes[1].prefill_bank, 'generate_encoded', side_effect=tracked(1)), \
                 patch.object(pool.lanes[2].prefill_bank, 'generate_encoded', side_effect=tracked(2)), \
                 patch.object(r, '_generate_chunk', side_effect=checked_dynamic):
                actual = r.generate_batch(prompts, 128)
            self.assertEqual([row['tokens'] for row in actual], [row['tokens'] for row in references])
            self.assertEqual(pool.last_lane_requests, [2, 1, 1])
            self.assertEqual(r.last_batch_stats['prefill_graph_requests'], 4)
            self.assertEqual(r.last_batch_stats['prefill_dynamic_requests'], 1)
            eager = r.generate(' '.join(['1'] * 65), 16)
            self.assertEqual(eager['prompt_len'], 65)
            self.assertEqual(r.last_batch_stats['prefill_eager_requests'], 1)
            self.assertEqual(pool.last_lane_requests, [1, 0, 0])
        finally:
            r.close()

    def test_owner_invalid_active_closed_and_worker_failure_are_rejected(self):
        r = runner('legacy_baseline')
        pool = attach_cpu_three_pool(r)
        seen = []
        try:
            with self.assertRaisesRegex(RuntimeError, 'retained capture thread'):
                pool._worker(0, [(0, [1])], 3)
            for invalid in (0, 1, 4, True, 2.0, '3'):
                with self.subTest(active=invalid), self.assertRaises((ValueError, TypeError)):
                    pool.set_active_lanes(invalid)
            pool.set_active_lanes(3)
            flags = lambda: (torch.backends.cuda.math_sdp_enabled(), torch.backends.cuda.flash_sdp_enabled(),
                             torch.backends.cuda.mem_efficient_sdp_enabled())
            before = flags()
            def other(index):
                def generated(ids, count):
                    seen.append((index, threading.get_ident(), flags()))
                    return dict(tokens=[1] * count)
                return generated
            with patch.object(pool.lanes[0].prefill_bank, 'generate_encoded', side_effect=RuntimeError('injected worker failure')), \
                 patch.object(pool.lanes[1].prefill_bank, 'generate_encoded', side_effect=other(1)), \
                 patch.object(pool.lanes[2].prefill_bank, 'generate_encoded', side_effect=other(2)), \
                 patch.object(r, '_generate_chunk', side_effect=AssertionError('No fallback after failure')):
                with self.assertRaisesRegex(RuntimeError, 'injected worker failure'):
                    r.generate_batch(['1', '2', '3', ' '.join(['4'] * 65)], 128)
            self.assertEqual({index for index, _, _ in seen}, {1, 2})
            self.assertTrue(all(owner == pool.lanes[index].capture_thread_id for index, owner, _ in seen))
            self.assertTrue(all(observed == (True, False, False) for _, _, observed in seen))
            self.assertEqual(flags(), before)
        finally:
            r.close()
        with self.assertRaisesRegex(RuntimeError, 'closed'):
            pool.set_active_lanes(2)
        with self.assertRaisesRegex(RuntimeError, 'closed'):
            pool.generate_encoded([[1]], 3)

    def test_active_lane_change_waits_for_current_api_batch(self):
        r = runner('legacy_baseline')
        pool = attach_cpu_three_pool(r)
        entered, release, setter_started, setter_finished = [threading.Event() for _ in range(4)]
        original = pool.lanes[0].prefill_bank.generate_encoded
        def held(ids, count):
            entered.set()
            if not release.wait(5):
                raise RuntimeError('Test release did not arrive')
            return original(ids, count)
        def change():
            setter_started.set()
            pool.set_active_lanes(3)
            setter_finished.set()
        try:
            with ThreadPoolExecutor(max_workers=2) as api_workers, \
                 patch.object(pool.lanes[0].prefill_bank, 'generate_encoded', side_effect=held):
                generating = api_workers.submit(r.generate_batch, ['1', '2'], 3)
                try:
                    self.assertTrue(entered.wait(5))
                    changing = api_workers.submit(change)
                    self.assertTrue(setter_started.wait(5))
                    self.assertFalse(setter_finished.is_set(), 'Configuration changed during an in-flight batch')
                    self.assertEqual(pool.active_lanes, 2)
                finally:
                    release.set()
                generating.result(timeout=5)
                changing.result(timeout=5)
            self.assertEqual(pool.last_lane_requests, [1, 1, 0])
            self.assertEqual(pool.active_lanes, 3)
        finally:
            release.set()
            r.close()

    def test_duplicate_capture_owners_and_capture_failure_close_all_three_executors(self):
        r = runner('legacy_baseline')
        proxy = SimpleNamespace(model=r.model, semantics=r.semantics,
                                device=torch.device('cuda'), _sync=lambda: None)
        for outcome in ('duplicate_owner', 'capture_failure'):
            with self.subTest(outcome=outcome):
                executors = []
                factory = module.ThreadPoolExecutor
                def tracked(**kwargs):
                    executor = factory(**kwargs)
                    executors.append(executor)
                    return executor
                def initialize(*_args):
                    if outcome == 'capture_failure':
                        raise RuntimeError('injected capture failure')
                    return SimpleNamespace(graph=SimpleNamespace(setup={}), capture_thread_id=123)
                with patch.object(module, 'ThreadPoolExecutor', side_effect=tracked), \
                     patch.object(module.ThreeLaneProbePool, '_initialize_lane', side_effect=initialize), \
                     redirect_stdout(io.StringIO()):
                    with self.assertRaises(RuntimeError):
                        module.ThreeLaneProbePool(proxy, 192, False, captured_lanes=3)
                self.assertEqual(len(executors), 3)
                for executor in executors:
                    with self.assertRaises(RuntimeError):
                        executor.submit(lambda: None)


def paired_measurements(gain=0.12, single_multiplier=1.0):
    rows = []
    for trial in (1, 2, 3):
        base = dict(ttft_ms=40.0, tpot_ms=30.0, prefill_tokens_per_sec=250.0,
                    decode_tokens_per_sec=40.0 + trial)
        candidate = base | dict(ttft_ms=base['ttft_ms'] * single_multiplier,
                                tpot_ms=base['tpot_ms'] * single_multiplier,
                                prefill_tokens_per_sec=base['prefill_tokens_per_sec'] / single_multiplier,
                                decode_tokens_per_sec=base['decode_tokens_per_sec'] * (1 + gain))
        for mode, performance in [('two_lane', base), ('three_lane', candidate)]:
            rows.append(dict(trial=trial, mode=mode, performance=performance,
                             batch=dict(wall_s=1280 / performance['decode_tokens_per_sec'], output_tokens=1280),
                             sequential=dict(wall_s=99999)))
    return rows


class ThreeLaneProtocolTests(unittest.TestCase):
    def test_output_gate_requires_tokens_text_lengths_and_fails_before_measurements(self):
        expected = [dict(tokens=[1, 2], text='1 2', prompt_len=3)]
        report = {}
        module.check_rows(report, 'valid', expected, copy.deepcopy(expected))
        self.assertEqual(report['checks'][-1]['status'], 'PASS')
        mutations = [dict(tokens=[1, 3]), dict(tokens=[1]), dict(text='wrong'), dict(prompt_len=4)]
        for changed in mutations:
            with self.subTest(changed=changed):
                failed = {}
                with self.assertRaises(ValueError):
                    module.check_rows(failed, 'bad', expected, [expected[0] | changed])
                self.assertEqual(failed['checks'][-1]['status'], 'FAIL')
                self.assertNotIn('measurements', failed)

    def test_original_sequential_formulas_do_not_use_progress_wall(self):
        rows = [dict(prompt_len=8, tokens=[1] * 4, ttft_s=.04, total_s=.20),
                dict(prompt_len=12, tokens=[2] * 8, ttft_s=.06, total_s=.46)]
        metrics = module.sequential_metrics(rows)
        self.assertAlmostEqual(metrics['ttft_ms'], 50.0)
        self.assertAlmostEqual(metrics['tpot_ms'], (0.16 + 0.40) / 12 * 1000)
        self.assertAlmostEqual(metrics['prefill_tokens_per_sec'], 20 / .10)
        self.assertNotIn('decode_tokens_per_sec', metrics)

    def test_batch_measurement_times_complete_public_api_and_no_progress_work(self):
        events, clock_values = [], iter([10.0, 12.5])
        expected = [dict(prompt_len=2, tokens=[1, 2, 3])]
        def clock():
            events.append('clock')
            return next(clock_values)
        def generate(prompts, count):
            self.assertEqual(prompts, ['1 2'])
            self.assertEqual(count, 3)
            events.append('public_generate_batch')
            return expected
        fake = SimpleNamespace(_sync=lambda: events.append('pre_sync'), generate_batch=generate)
        rows, wall_s = module.batch_measurement(fake, ['1 2'], 3, clock=clock)
        self.assertIs(rows, expected)
        self.assertEqual(wall_s, 2.5)
        self.assertEqual(events, ['pre_sync', 'clock', 'public_generate_batch', 'clock'])

    def test_ten_percent_three_positive_pairs_and_single_metrics_all_required(self):
        good = module.summarize_measurements(paired_measurements())
        self.assertEqual(good['status'], 'THREE_LANE_PROBE_PROMISING_NOT_OFFICIAL_SCORE')
        self.assertTrue(good['gain_gate']['promising'])
        self.assertAlmostEqual(good['gain_gate']['decode_median_gain_percent'], 12.0)
        self.assertEqual(len(good['pairs']), 3)
        for row in good['pairs']:
            self.assertAlmostEqual(row['decode_gain_percent'], 12.0)
        small = module.summarize_measurements(paired_measurements(gain=.09))
        self.assertFalse(small['gain_gate']['at_least_ten_percent'])
        self.assertFalse(small['gain_gate']['promising'])
        slow = module.summarize_measurements(paired_measurements(single_multiplier=1.06))
        self.assertFalse(slow['gain_gate']['single_metrics_within_five_percent'])
        self.assertFalse(slow['gain_gate']['promising'])
        for key, factor in [('ttft_ms', 1.051), ('tpot_ms', 1.051), ('prefill_tokens_per_sec', .949)]:
            with self.subTest(single_metric=key):
                one_slow_metric = paired_measurements()
                for row in one_slow_metric:
                    if row['mode'] == 'three_lane':
                        row['performance'][key] *= factor
                gate = module.summarize_measurements(one_slow_metric)['gain_gate']
                self.assertFalse(gate['single_metrics_within_five_percent'])
                self.assertFalse(gate['promising'])
        one_bad_pair = paired_measurements(gain=.20)
        one_bad_pair[1]['performance']['decode_tokens_per_sec'] = 40.0
        bad = module.summarize_measurements(one_bad_pair)
        self.assertTrue(bad['gain_gate']['at_least_ten_percent'])
        self.assertFalse(bad['gain_gate']['all_three_pairs_positive'])
        self.assertEqual(bad['status'], 'THREE_LANE_PROBE_CORRECT_NO_REQUIRED_GAIN')
        small_pair = paired_measurements(gain=.20)
        small_pair[1]['performance']['decode_tokens_per_sec'] = 41.0 * 1.01
        not_repeatable = module.summarize_measurements(small_pair)
        self.assertTrue(not_repeatable['gain_gate']['at_least_ten_percent'])
        self.assertTrue(not_repeatable['gain_gate']['all_three_pairs_positive'])
        self.assertFalse(not_repeatable['gain_gate']['all_three_pairs_above_five_percent'])
        self.assertFalse(not_repeatable['gain_gate']['promising'])
        self.assertNotIn('official_score', good)

    def test_missing_duplicate_invalid_metrics_and_nonfinite_are_rejected(self):
        bad_rows = [paired_measurements()[:-1], paired_measurements() + [paired_measurements()[0]]]
        for key in ('ttft_ms', 'tpot_ms', 'prefill_tokens_per_sec', 'decode_tokens_per_sec'):
            for invalid in (0.0, -1.0, float('nan'), float('inf')):
                rows = paired_measurements()
                rows[0]['performance'][key] = invalid
                bad_rows.append(rows)
        for rows in bad_rows:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                module.summarize_measurements(rows)


if __name__ == '__main__':
    unittest.main(verbosity=2)
