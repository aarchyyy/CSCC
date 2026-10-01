"""Four-metric wrapper gates on real tiny Qwen CPU and controlled clocks.

Replay stubs preserve model/cache/routing operations but do not prove HIP
capture or accelerator performance. Saved remote evidence is reused explicitly.
"""
from contextlib import contextmanager, redirect_stdout
import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
import statistics
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import torch

from test_submission import runner
from test_prefix_graph_submission import attach_cpu_pool


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / '第一小题/submission/benchmark_prefill_graph.py'
SUBMISSION = SOURCE.parent
EVAL_ROOT = ROOT / '第二次测试/补充/(小)第一题/code'
EVIDENCE = ROOT / '第一小题/验证记录/20260930-提分起点/prefill-graph-remote-summary.json'


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


benchmark = load('benchmark_prefill_graph_under_test', SOURCE)
probe = load('prefill_graph_for_benchmark_test', SUBMISSION / 'probe_prefill_graph.py')
metrics = load('prefill_benchmark_metrics', EVAL_ROOT / 'eval/metrics.py')


def fixture_banks(pool):
    banks = []
    for index, lane in enumerate(pool.lanes):
        def build(lane=lane):
            with pool._lane_context(lane), torch.inference_mode():
                bank = probe.PrefillGraphBank(lane.graph, owner_thread_id=lane.capture_thread_id)
                bank.inputs = {width: torch.zeros((1, width), dtype=torch.long) for width in range(1, 65)}
                bank.positions = {width: torch.arange(width) for width in range(1, 65)}
                bank.graphs = {width: SimpleNamespace(replay=lambda width=width: bank._step(width))
                               for width in range(1, 65)}
                return bank
        banks.append(pool.executors[index].submit(build).result())
    return banks


class ControlledClock:
    def __init__(self):
        self.value = 0.0

    def __call__(self):
        return self.value

    def advance(self, seconds):
        self.value += seconds


class PrefillGraphBenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.evidence = json.loads(EVIDENCE.read_text())
        self.hashes = dict(self.evidence['sha256'])
        self.actual = dict(self.evidence['actual_requests'])

    def test_real_saved_evidence_accepts_and_rejects_missing_or_tampered_gates(self):
        benchmark.validate_evidence(self.evidence, self.hashes, self.actual)
        mutations = {
            'failed status': lambda d: d.update(status='FAIL'),
            'missing gate': lambda d: d['checks'].pop(0),
            'failed batch gate': lambda d: d['checks'][2].update(status='FAIL'),
            'wrong gate requests': lambda d: d['checks'][0].update(requests=19),
            'missing C evidence': lambda d: d.pop('long_context'),
            'C OOM': lambda d: d['long_context'].update(kv_cache_oom=True),
            'changed decode identity': lambda d: d.update(decode_identity_unchanged=False),
            'wrong main version': lambda d: d['sha256'].update({next(k for k in d['sha256'] if k.endswith('/submission.py')): '0' * 64}),
            'wrong probe version': lambda d: d['sha256'].update({next(k for k in d['sha256'] if k.endswith('/probe_prefill_graph.py')): '0' * 64}),
            'wrong B size': lambda d: d['actual_requests'].update(B=9),
            'wrong config': lambda d: d['configuration'].update(PREFIX_CLEAR_KV='1'),
            'missing measured round': lambda d: d['measurements'].pop(),
            'wrong prior batch owner': lambda d: d['prefill_lane_setup'][1].update(capture_thread_id=1),
            'missing source binding': lambda d: d['sha256'].pop(next(iter(d['sha256']))),
        }
        for description, mutate in mutations.items():
            with self.subTest(description=description):
                data = copy.deepcopy(self.evidence)
                mutate(data)
                with self.assertRaises((ValueError, RuntimeError)):
                    benchmark.validate_evidence(data, self.hashes, self.actual)

    def test_full_evidence_file_hash_and_environment_binding(self):
        verified = benchmark.read_evidence(EVIDENCE, self.hashes, self.actual)
        # The report must bind the complete saved file, not only selected fields.
        self.assertIn(hashlib.sha256(EVIDENCE.read_bytes()).hexdigest(), json.dumps(verified))
        benchmark.validate_environment(self.evidence['environment'], self.evidence['environment'])
        for key in ('torch', 'transformers', 'hip', 'device', 'cpu_threads', 'cpu_interop_threads'):
            with self.subTest(key=key):
                wrong = dict(self.evidence['environment'])
                wrong[key] = 'different'
                with self.assertRaises((ValueError, RuntimeError)):
                    benchmark.validate_environment(self.evidence['environment'], wrong)

    def test_real_tiny_qwen_wrapper_preserves_single_batch_outputs_order_and_restoration(self):
        r = runner('legacy_baseline')
        # B in this wrapper is explicitly 128-output-token data. Keep the
        # random fixture from ending at its arbitrary vocabulary EOS token.
        r.tokenizer.eos_token_id = 1000
        pool = attach_cpu_pool(r, 192, clear_kv=False)
        banks = fixture_banks(pool)
        prompts = ['1 2', '4', '1 2 3 4 5', '1 2', '7', '2 3', '7', '8 9 10', '4', '1 2']
        expected = [r.generate(p, 128)['tokens'] for p in prompts]
        identity = probe.helpers.buffer_identity(pool)
        report = {}
        try:
            with redirect_stdout(io.StringIO()), \
                 patch.object(probe, 'experiment', side_effect=AssertionError('Old A/C gates must not rerun')), \
                 patch.object(probe, 'capture_banks', side_effect=AssertionError('No experiment recapture')), \
                 patch.object(probe.common, 'snapshot'):
                benchmark.experiment(probe, r, banks, prompts, report, metrics)
            self.assertEqual([row['tokens'] for row in report['live_B_control']['rows']], expected)
            self.assertEqual([row['prompt_len'] for row in report['live_B_control']['rows']], [2, 1, 5, 2, 1, 2, 1, 3, 1, 2])
            self.assertEqual(len(report['measurements']), 6)
            self.assertEqual(len(report['checks']), 12)
            self.assertTrue(all(row['status'] == 'PASS' for row in report['checks']))
            self.assertEqual(probe.helpers.buffer_identity(pool), identity)
            self.assertTrue(all('generate_encoded' not in lane.graph.__dict__ for lane in pool.lanes))
            self.assertNotIn('long_context', report, 'No new C memory result may be invented')
            self.assertNotIn('correctness', report, 'A correctness is reused evidence, not new verification')
        finally:
            r.close()

    def controlled_experiment(self, failure=None):
        """Real reversible mode switching; deterministic API work/timing."""
        r = runner('legacy_baseline')
        pool = attach_cpu_pool(r, 192, clear_kv=False)
        banks = fixture_banks(pool)
        prompts = ['1', '2 3', '4', '2 3', '5', '6 7', '8', '9 10', '11', '12 13']
        report, seen = {}, []
        clock = ControlledClock()
        state = dict(groups=0, active_group=None, in_group=0)
        original_mode = probe.generation_mode
        original_check = benchmark.check_output

        def active_mode():
            return 'prefill_graph' if 'generate_encoded' in pool.lanes[0].graph.__dict__ else 'existing'

        @contextmanager
        def counted_mode(selected_pool, selected_banks, mode):
            clock.advance(100)
            with original_mode(selected_pool, selected_banks, mode):
                yield
            clock.advance(200)

        def counted_check(*args, **kwargs):
            clock.advance(1000)
            return original_check(*args, **kwargs)

        def stats(batch):
            return dict(requests=10 if batch else 1, graph_requests=10 if batch else 1,
                        graph_lanes=2 if batch else 1, dynamic_single_requests=0,
                        replayed=0, prefill_replays=0, decode_replays=0)

        def row(prompt, mode, factor):
            ids = r.tokenizer(prompt)['input_ids']
            tokens = [ids[-1]] * 128
            if failure == 'tokens' and mode == 'prefill_graph':
                tokens[0] = (tokens[0] + 1) % 32
            ttft = len(ids) * (0.004 if mode == 'existing' else 0.002) * factor
            return dict(tokens=tokens, text=r.tokenizer.decode(tokens), prompt_len=len(ids),
                        ttft_s=ttft, total_s=ttft + 128 * (0.004 if mode == 'existing' else 0.005) * factor)

        def single(prompt, count):
            self.assertEqual(count, 128)
            if state['in_group'] == 0:
                index = state['groups']
                state['active_group'] = index
                state['groups'] += 1
                seen.append(('sequential', active_mode(), index // 2 + 1))
            mode, factor = active_mode(), (3, 1, 2)[state['active_group'] // 2]
            if failure == 'api' and mode == 'prefill_graph':
                raise RuntimeError('injected public API error')
            result = row(prompt, mode, factor)
            clock.advance(result['total_s'])
            if mode == 'prefill_graph':
                banks[0].graph_calls += 1
            r.last_batch_stats = stats(False)
            state['in_group'] = (state['in_group'] + 1) % 10
            return result

        def batch(selected_prompts, count):
            self.assertEqual(selected_prompts, prompts)
            self.assertEqual(count, 128)
            mode, factor = active_mode(), (3, 1, 2)[state['active_group'] // 2]
            seen.append(('batch', mode, state['active_group'] // 2 + 1))
            result = [row(p, mode, factor) for p in selected_prompts]
            clock.advance((0.2 if mode == 'existing' else 0.1) * factor)
            if mode == 'prefill_graph':
                banks[0].graph_calls += 5
                banks[1].graph_calls += 5
            r.last_batch_stats = stats(True)
            return result

        with redirect_stdout(io.StringIO()), \
             patch.object(probe, 'generation_mode', side_effect=counted_mode), \
             patch.object(benchmark, 'check_output', side_effect=counted_check), \
             patch.object(probe, 'experiment', side_effect=AssertionError('Must not rerun old experiment')), \
             patch.object(probe, 'capture_banks', side_effect=AssertionError('No recapture')), \
             patch.object(probe.common, 'snapshot', side_effect=lambda *_args: clock.advance(500)), \
             patch.object(r, 'generate', side_effect=single), \
             patch.object(r, 'generate_batch', side_effect=batch):
            try:
                benchmark.experiment(probe, r, banks, prompts, report, metrics, clock=clock)
            except (ValueError, RuntimeError) as error:
                if failure is None:
                    raise
                report['captured_test_error'] = str(error)
            finally:
                self.assertTrue(all('generate_encoded' not in lane.graph.__dict__ for lane in pool.lanes))
                r.close()
        return report, seen, prompts

    def test_three_pairs_use_original_metrics_medians_and_new_minus_old_directions(self):
        report, seen, prompts = self.controlled_experiment()
        order = ['existing', 'prefill_graph', 'prefill_graph', 'existing', 'existing', 'prefill_graph']
        self.assertEqual([mode for kind, mode, _trial in seen if kind == 'sequential'], order)
        self.assertEqual([mode for kind, mode, _trial in seen if kind == 'batch'], order)
        self.assertEqual(len(report['measurements']), 6)
        for measurement in report['measurements']:
            rows = [dict(prompt_len=r['prompt_len'], tokens=[0] * r['output_tokens'],
                         ttft_s=r['ttft_s'], total_s=r['total_s'])
                    for r in measurement['sequential']['per_request']]
            expected = metrics.compute_sequential_metrics(rows)
            for key, value in expected.items():
                self.assertAlmostEqual(measurement[key], value)
            self.assertAlmostEqual(measurement['decode_tokens_per_sec'], 1280 / measurement['batch']['wall_s'])
            self.assertEqual(measurement['output_tokens'], 1280)
            self.assertEqual(measurement['requests'], 10)
            calls = 10 if measurement['mode'] == 'prefill_graph' else 0
            self.assertEqual(measurement['sequential']['graph_prefill_calls'], calls)
            self.assertEqual(measurement['batch']['graph_prefill_calls'], calls)
        for mode, values in report['medians'].items():
            for key, value in values.items():
                self.assertEqual(value, statistics.median(row[key] for row in report['measurements'] if row['mode'] == mode))
        for pair in report['paired_differences']:
            matched = {row['mode']: row for row in report['measurements'] if row['trial'] == pair['trial']}
            for key in ('ttft_ms', 'tpot_ms', 'prefill_tokens_per_sec', 'decode_tokens_per_sec'):
                self.assertAlmostEqual(pair[key], matched['prefill_graph'][key] - matched['existing'][key])
            self.assertLess(pair['ttft_ms'], 0)
            self.assertGreater(pair['tpot_ms'], 0)
            self.assertGreater(pair['prefill_tokens_per_sec'], 0)
            self.assertGreater(pair['decode_tokens_per_sec'], 0)
        direction_counts = {key: sum((pair[key] < 0) if key in ('ttft_ms', 'tpot_ms') else (pair[key] > 0)
                                    for pair in report['paired_differences'])
                            for key in ('ttft_ms', 'tpot_ms', 'prefill_tokens_per_sec', 'decode_tokens_per_sec')}
        self.assertEqual(direction_counts, dict(ttft_ms=3, tpot_ms=0,
                                                prefill_tokens_per_sec=3, decode_tokens_per_sec=3))

    def test_batch_external_wall_excludes_mode_install_restore_and_output_checks(self):
        report, _seen, _prompts = self.controlled_experiment()
        for measurement in report['measurements']:
            factor = (3, 1, 2)[measurement['trial'] - 1]
            expected_wall = factor * (0.2 if measurement['mode'] == 'existing' else 0.1)
            self.assertAlmostEqual(measurement['batch']['wall_s'], expected_wall, places=8)
            self.assertAlmostEqual(measurement['decode_tokens_per_sec'], 1280 / expected_wall, places=5)

    def test_output_or_api_error_stops_later_groups_and_restores_modes(self):
        for failure in ('tokens', 'api'):
            with self.subTest(failure=failure):
                report, seen, _prompts = self.controlled_experiment(failure)
                self.assertIn('captured_test_error', report)
                self.assertEqual(seen, [('sequential', 'existing', 1), ('batch', 'existing', 1),
                                        ('sequential', 'prefill_graph', 1)])
                self.assertLessEqual(len(report.get('measurements', [])), 1)
                self.assertNotIn('medians', report)
                self.assertNotIn('paired_differences', report)
                self.assertTrue(report['workers_drained_before_mode_restore_after_error'])

    def test_main_rejects_version_or_evidence_before_any_probe_import_or_model(self):
        self.assertEqual(benchmark.digest(SUBMISSION / 'submission.py'),
                         benchmark.EXPECTED_HASHES['submission.py'])
        self.assertEqual(benchmark.digest(SUBMISSION / 'probe_prefill_graph.py'),
                         benchmark.EXPECTED_HASHES['probe_prefill_graph.py'])
        for failure in ('main_version', 'missing_gate'):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory(prefix='prefill-score-test-') as directory:
                code_root = Path(directory)
                for path in benchmark.source_paths(code_root):
                    path.parent.mkdir(parents=True, exist_ok=True)
                    source = SUBMISSION / path.name if path.parent.name == 'submission' else EVAL_ROOT / path.relative_to(code_root)
                    if path.name == 'dataset_A_reference.json':
                        path.write_text('{"tokens": []}')
                    else:
                        shutil.copyfile(source, path)
                evidence = copy.deepcopy(self.evidence)
                if failure == 'missing_gate':
                    evidence['checks'].pop(0)
                evidence_path = code_root / 'evidence.json'
                evidence_path.write_text(json.dumps(evidence))
                original_digest = benchmark.digest
                def current_hash(path):
                    # Local reference is unavailable. This placeholder is not
                    # being accepted remotely: this isolated pre-model test
                    # supplies its saved remote hash to reach the next gate.
                    if Path(path).name == 'dataset_A_reference.json':
                        return benchmark.EXPECTED_HASHES['dataset_A_reference.json']
                    if failure == 'main_version' and Path(path).name == 'submission.py':
                        return '0' * 64
                    return original_digest(path)
                with redirect_stdout(io.StringIO()), \
                     patch.object(sys, 'argv', [str(SOURCE), '--code-root', str(code_root), '--evidence', str(evidence_path)]), \
                     patch.object(benchmark, 'digest', side_effect=current_hash), \
                     patch.object(benchmark.importlib.util, 'spec_from_file_location',
                                  side_effect=AssertionError('No probe/model import before evidence passes')) as imports:
                    self.assertEqual(benchmark.main(), 2)
                imports.assert_not_called()
                summary_paths = list((code_root / 'logs').glob('prefill-score-*/summary.json'))
                self.assertEqual(len(summary_paths), 1)
                report = json.loads(summary_paths[0].read_text())
                self.assertEqual(report['status'], 'FAIL')
                self.assertEqual(report['stage'], 'verify_complete_prior_evidence_before_model')
                self.assertIn('versions differ' if failure == 'main_version' else 'sixteen', report['error'])
                self.assertFalse(report['current_A_validation'])
                self.assertFalse(report['current_C_memory_validation'])
                self.assertIn('no new A or C', report['reused_gate_scope'])


if __name__ == '__main__':
    torch.set_num_threads(1)
    unittest.main(verbosity=2)
