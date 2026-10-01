"""Prefill graph routing/cache tests on tiny Qwen and real CPU workers.

Replay stubs execute the captured body's Python equivalent. They check output,
state, ownership and formula invariants, not HIP capture or performance.
"""
from contextlib import contextmanager, nullcontext
import importlib.util
from pathlib import Path
import statistics
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import torch

from test_submission import module, runner
from test_prefix_graph_submission import attach_cpu_pool


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / '第一小题' / 'submission' / 'probe_prefill_graph.py'
spec = importlib.util.spec_from_file_location('prefill_graph_probe_under_test', SOURCE)
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)
metrics_spec = importlib.util.spec_from_file_location(
    'prefill_graph_official_metrics',
    ROOT / '第二次测试' / '补充' / '(小)第一题' / 'code' / 'eval' / 'metrics.py')
metrics = importlib.util.module_from_spec(metrics_spec)
metrics_spec.loader.exec_module(metrics)


def bank_identity(pool, banks):
    return [(tuple(t.data_ptr() for t in lane.graph.cache.storage.key_cache
                   + lane.graph.cache.storage.value_cache + [lane.graph.token, lane.graph.position]),
             tuple((p, id(g)) for p, g in lane.graph.graphs.items()),
             tuple((p, t.data_ptr()) for p, t in bank.inputs.items()),
             tuple((p, t.data_ptr()) for p, t in bank.positions.items()),
             tuple((p, id(g)) for p, g in bank.graphs.items()), lane.capture_thread_id)
            for lane, bank in zip(pool.lanes, banks)]


class PrefillGraphProbeTests(unittest.TestCase):
    def setUp(self):
        self.runner = runner('legacy_baseline')
        class FixtureTokenizer(type(self.runner.tokenizer)):
            def __call__(self, prompts, **kwargs):
                if prompts == 'Hello':
                    return {'input_ids': [1]}
                return super().__call__(prompts, **kwargs)
        self.runner.tokenizer = FixtureTokenizer()
        self.pool = attach_cpu_pool(self.runner, 192, clear_kv=False)
        self.banks = []
        for index, lane in enumerate(self.pool.lanes):
            def build(lane=lane):
                with self.pool._lane_context(lane), torch.inference_mode():
                    bank = probe.PrefillGraphBank(lane.graph, max_width=64,
                                                  owner_thread_id=lane.capture_thread_id)
                    bank.inputs = {width: torch.zeros((1, width), dtype=torch.long)
                                   for width in range(1, 65)}
                    bank.positions = {width: torch.arange(width) for width in range(1, 65)}
                    bank.graphs = {width: SimpleNamespace(replay=lambda width=width: bank._step(width))
                                   for width in range(1, 65)}
                    return bank
            self.banks.append(self.pool.executors[index].submit(build).result())

    def tearDown(self):
        self.runner.close()

    def test_real_prefill_predictions_all_valid_kv_poison_and_fixed_addresses(self):
        encoded = [[1], [i % 30 + 1 for i in range(64)], [2, 3, 4], [1], [2, 3, 4]]
        before = bank_identity(self.pool, self.banks)
        threads = []
        hook = self.runner.model.register_forward_pre_hook(
            lambda _model, _args: threads.append(threading.get_ident()))
        try:
            expected = probe.run_prefill_rows(self.runner, self.banks, encoded, 'existing')
            with torch.inference_mode():
                for lane in self.pool.lanes:
                    for tensor in lane.graph.cache.storage.key_cache + lane.graph.cache.storage.value_cache:
                        tensor.fill_(float('nan'))
            with patch.object(probe.PrefillGraphBank, 'capture',
                              side_effect=AssertionError('No recapture during generation')):
                actual = probe.run_prefill_rows(self.runner, self.banks, encoded, 'prefill_graph')
        finally:
            hook.remove()
        probe.common.compare_rows(expected, actual, 'poisoned prefill graph', {'checks': []})
        self.assertEqual(before, bank_identity(self.pool, self.banks))
        self.assertEqual(set(threads), {self.pool.lanes[0].capture_thread_id})
        for ids, row in zip(encoded, actual):
            self.assertEqual(row['prompt_len'], len(ids))
            self.assertEqual(row['worker_thread_id'], self.pool.lanes[0].capture_thread_id)
            self.assertEqual(row['fixed_token'], row['prefill_prediction'])
            self.assertEqual(row['fixed_position'], len(ids))
            for key, value in row['valid_kv']:
                self.assertEqual(key.shape[-2], len(ids))
                self.assertTrue(torch.isfinite(key).all())
                self.assertTrue(torch.isfinite(value).all())

    def test_real_full_single_and_batch_preserve_outputs_order_and_owner_threads(self):
        prompts = ['1 2', '4', '1 2 3 4 5', '1 2']
        before = bank_identity(self.pool, self.banks)
        threads = []
        hook = self.runner.model.register_forward_pre_hook(
            lambda _model, _args: threads.append(threading.get_ident()))
        try:
            with patch.object(probe.PrefillGraphBank, 'capture',
                              side_effect=AssertionError('No recapture during generation')):
                for batch in (False, True):
                    expected, old_calls = probe.generate(self.runner, self.banks, 'existing', prompts,
                                                         count=128, batch=batch)
                    actual, calls = probe.generate(self.runner, self.banks, 'prefill_graph', prompts,
                                                   count=128, batch=batch)
                    self.assertEqual(old_calls, 0)
                    self.assertEqual(calls, len(prompts))
                    self.assertEqual([r['tokens'] for r in actual], [r['tokens'] for r in expected])
                    self.assertEqual([r['text'] for r in actual], [r['text'] for r in expected])
                    self.assertEqual([r['prompt_len'] for r in actual], [2, 1, 5, 2])
                    self.assertTrue(all(r['total_s'] >= r['ttft_s'] > 0 for r in actual))
        finally:
            hook.remove()
        self.assertEqual(set(threads), {lane.capture_thread_id for lane in self.pool.lanes})
        self.assertEqual(before, bank_identity(self.pool, self.banks))
        for lane in self.pool.lanes:
            self.assertNotIn('generate_encoded', lane.graph.__dict__)

    def test_width_one_sixtyfour_graph_and_sixtyfive_original_fallback(self):
        prompts = ['1', ' '.join(str(i % 30 + 1) for i in range(64)),
                   ' '.join(str(i % 30 + 1) for i in range(65))]
        before = bank_identity(self.pool, self.banks)
        expected, _ = probe.generate(self.runner, self.banks, 'existing', prompts, count=16)
        fallbacks = sum(bank.fallback_calls for bank in self.banks)
        actual, calls = probe.generate(self.runner, self.banks, 'prefill_graph', prompts, count=16)
        self.assertEqual(calls, 2)
        self.assertEqual(sum(bank.fallback_calls for bank in self.banks) - fallbacks, 1)
        self.assertEqual([r['tokens'] for r in actual], [r['tokens'] for r in expected])
        self.assertEqual([r['prompt_len'] for r in actual], [1, 64, 65])
        self.assertEqual(before, bank_identity(self.pool, self.banks))
        with self.assertRaises(RuntimeError):
            self.banks[0].prefill_only([1])

    def test_mode_restores_absent_and_existing_attributes_after_normal_and_worker_error(self):
        for lane in self.pool.lanes:
            self.assertNotIn('generate_encoded', lane.graph.__dict__)
        with probe.generation_mode(self.pool, self.banks, 'existing'):
            self.assertTrue(all('generate_encoded' not in lane.graph.__dict__ for lane in self.pool.lanes))
        with probe.generation_mode(self.pool, self.banks, 'prefill_graph'):
            self.assertTrue(all(lane.graph.generate_encoded.__self__ is bank
                                for lane, bank in zip(self.pool.lanes, self.banks)))
        self.assertTrue(all('generate_encoded' not in lane.graph.__dict__ for lane in self.pool.lanes))
        original = self.pool.lanes[0].graph.generate_encoded
        def prior(ids, count):
            return original(ids, count)
        self.pool.lanes[0].graph.generate_encoded = prior
        with self.assertRaisesRegex(RuntimeError, 'injected context error'):
            with probe.generation_mode(self.pool, self.banks, 'prefill_graph'):
                raise RuntimeError('injected context error')
        self.assertIs(self.pool.lanes[0].graph.__dict__['generate_encoded'], prior)
        self.assertNotIn('generate_encoded', self.pool.lanes[1].graph.__dict__)
        with patch.object(self.banks[0], '_step', side_effect=RuntimeError('injected replay error')):
            with self.assertRaisesRegex(RuntimeError, 'injected replay error'):
                probe.generate(self.runner, self.banks, 'prefill_graph', ['1'], count=3)
        self.assertIs(self.pool.lanes[0].graph.__dict__['generate_encoded'], prior)
        self.assertNotIn('generate_encoded', self.pool.lanes[1].graph.__dict__)
        self.assertTrue(probe.generate(self.runner, self.banks, 'existing', ['1'], count=3)[0][0]['tokens'])

    def test_capture_checks_owner_and_sequential_warmup_capture_order(self):
        bank = self.banks[0]
        with self.assertRaises(RuntimeError):
            bank.capture()
        events = []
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
             patch.object(torch, 'arange', side_effect=cpu_arange):
            bank.capture()
        self.assertEqual([event for event in events if isinstance(event, tuple)],
                         [('step', width) for width in range(1, 65) for _ in range(4)])
        self.assertEqual(events.count('capture_enter'), 64)
        self.assertEqual(events.count('capture_exit'), 64)
        expected_events = ['wait']
        for width in range(1, 65):
            expected_events.extend([('step', width)] * 3 + ['sync', 'capture_enter',
                                  ('step', width), 'capture_exit', 'sync'])
        self.assertEqual(events, expected_events)
        self.assertEqual(set(bank.graphs), set(range(1, 65)))
        # A complete capture must not replace the old decode graph bank.
        self.assertEqual(set(bank.graph.graphs), set(range(1, 192)))
        old_identity = probe.helpers.buffer_identity(self.pool)
        retained_calls = []
        def retained_capture(candidate):
            retained_calls.append((candidate.graph, threading.get_ident(), candidate.owner_thread_id))
            candidate.setup = {'cpu_mock_capture': True}
        report = {}
        with patch.object(probe.PrefillGraphBank, 'capture', autospec=True,
                          side_effect=retained_capture):
            captured_banks = probe.capture_banks(self.runner, report)
        self.assertEqual([call[0] for call in retained_calls], [lane.graph for lane in self.pool.lanes])
        self.assertEqual([call[1] for call in retained_calls], [lane.capture_thread_id for lane in self.pool.lanes])
        self.assertTrue(all(actual == owner for _, actual, owner in retained_calls))
        self.assertEqual([candidate.owner_thread_id for candidate in captured_banks],
                         [lane.capture_thread_id for lane in self.pool.lanes])
        self.assertEqual(report['prefill_lane_setup'], [{'cpu_mock_capture': True}] * 2)
        self.assertEqual(old_identity, probe.helpers.buffer_identity(self.pool))

    def test_three_paired_complete_generation_rounds_use_original_formulas_and_medians(self):
        prompts, refs = ['1', '2 3 4'], [[1] * 128, [4] * 128]
        report, timed_order = {}, []
        trials = dict.fromkeys(probe.MODES, 0)
        prefill_time = dict(zip(probe.MODES, (0.001, 0.002)))
        decode_time = dict(zip(probe.MODES, (0.008, 0.004)))
        def controlled_generate(_runner, _banks, mode, inputs, count=128, batch=False):
            factor = 1
            if report.get('stage') == 'three_paired_B_128_token_sequential_timings':
                timed_order.append(mode)
                factor = (3, 1, 2)[trials[mode]]
                trials[mode] += 1
                self.assertFalse(batch)
                self.assertEqual(inputs, prompts)
                self.assertEqual(count, 128)
            rows = []
            for prompt in inputs:
                ids = self.runner.tokenizer(prompt)['input_ids']
                tokens = [ids[-1]] * count
                ttft = prefill_time[mode] * factor * len(ids)
                rows.append(dict(tokens=tokens, text=self.runner.tokenizer.decode(tokens),
                                 prompt_len=len(ids), ttft_s=ttft,
                                 total_s=ttft + decode_time[mode] * factor * len(tokens)))
            return rows, sum(len(self.runner.tokenizer(p)['input_ids']) <= 64 for p in inputs) if mode == 'prefill_graph' else 0
        with patch.object(probe, 'generate', side_effect=controlled_generate), \
             patch.object(probe.common, 'snapshot') as snapshots, \
             patch.object(metrics, 'compute_sequential_metrics', wraps=metrics.compute_sequential_metrics) as formula:
            probe.experiment(self.runner, self.banks, prompts, refs, prompts,
                             [' '.join(['1'] * 65)], report, metrics)
        expected_order = ['existing', 'prefill_graph', 'prefill_graph', 'existing', 'existing', 'prefill_graph']
        self.assertEqual(timed_order, expected_order)
        self.assertEqual([r['mode'] for r in report['measurements']], expected_order)
        self.assertEqual([r['trial'] for r in report['measurements']], [1, 1, 2, 2, 3, 3])
        self.assertEqual(formula.call_count, 6)
        self.assertEqual(len(report['checks']), 16)
        self.assertTrue(all(r['status'] == 'PASS' for r in report['checks']))
        self.assertTrue(report['decode_identity_unchanged'])
        self.assertEqual(report['status'], 'PREFILL_GRAPH_PROBE_PASS_NOT_OFFICIAL_SCORE')
        self.assertEqual(report['long_context']['requests'], 1)
        self.assertFalse(report['long_context']['kv_cache_oom'])
        self.assertEqual(report['long_context']['graph_prefill_calls'], 0)
        self.assertEqual(report['long_context']['output_tokens'], [256])
        self.assertEqual([c.args[0] for c in snapshots.call_args_list],
                         ['after_gates_C_and_warmup'] +
                         [f'after_trial_{r["trial"]}_{r["mode"]}' for r in report['measurements']])
        for measurement, call in zip(report['measurements'], formula.call_args_list):
            rows = call.args[0]
            total_ttft = sum(r['ttft_s'] for r in rows)
            total_tokens = sum(len(r['tokens']) for r in rows)
            total_decode = sum(r['total_s'] - r['ttft_s'] for r in rows)
            self.assertAlmostEqual(measurement['ttft_ms'], total_ttft / len(rows) * 1000)
            self.assertAlmostEqual(measurement['tpot_ms'], total_decode / total_tokens * 1000)
            self.assertAlmostEqual(measurement['prefill_tokens_per_sec'], 4 / total_ttft)
            self.assertEqual(measurement['output_tokens'], 256)
            self.assertEqual(measurement['requests'], 2)
            self.assertNotIn('decode_tokens_per_sec', measurement)
            self.assertNotIn('kv_cache_oom', measurement)
        for mode, values in report['medians'].items():
            self.assertEqual(set(values), set(probe.KEYS))
            matching = [r for r in report['measurements'] if r['mode'] == mode]
            for field, value in values.items():
                self.assertEqual(value, statistics.median(r[field] for r in matching))
            self.assertAlmostEqual(values['ttft_ms'], prefill_time[mode] * 4 * 1000)
            self.assertAlmostEqual(values['tpot_ms'], decode_time[mode] * 2 * 1000)
        for pair in report['paired_differences']:
            matching = {r['mode']: r for r in report['measurements'] if r['trial'] == pair['trial']}
            for field in probe.KEYS:
                self.assertEqual(pair[field], matching['prefill_graph'][field] - matching['existing'][field])

    def test_valid_kv_or_full_output_mismatch_stops_before_timing(self):
        prompts, refs = ['1'], [[1] * 128]
        original_prefill = probe.run_prefill_rows
        for failure in ('valid_kv', 'tokens'):
            report = {}
            def defective_prefill(_runner, _banks, encoded, mode):
                rows = original_prefill(_runner, _banks, encoded, mode)
                if failure == 'valid_kv' and mode == 'prefill_graph':
                    key, value = rows[0]['valid_kv'][0]
                    rows[0]['valid_kv'][0] = (key + 1, value)
                return rows
            def defective_generate(_runner, _banks, mode, inputs, count=128, batch=False):
                rows = []
                for prompt in inputs:
                    ids = self.runner.tokenizer(prompt)['input_ids']
                    tokens = [ids[-1]] * count
                    if failure == 'tokens' and mode == 'prefill_graph':
                        tokens[0] = (tokens[0] + 1) % 32
                    rows.append(dict(tokens=tokens, text=self.runner.tokenizer.decode(tokens),
                                     prompt_len=len(ids), ttft_s=0.001, total_s=1.0))
                return rows, len(inputs) if mode == 'prefill_graph' else 0
            with patch.object(probe, 'run_prefill_rows', side_effect=defective_prefill), \
                 patch.object(probe, 'generate', side_effect=defective_generate), \
                 patch.object(probe.common, 'snapshot') as snapshots, \
                 patch.object(metrics, 'compute_sequential_metrics') as formula:
                with self.assertRaises(ValueError):
                    probe.experiment(self.runner, self.banks, prompts, refs, prompts,
                                     [' '.join(['1'] * 65)], report, metrics)
            self.assertEqual(report.get('measurements', []), [])
            self.assertNotIn('medians', report)
            self.assertEqual(report['checks'][-1]['status'], 'FAIL')
            snapshots.assert_not_called()
            formula.assert_not_called()


if __name__ == '__main__':
    torch.set_num_threads(1)
    unittest.main(verbosity=2)
