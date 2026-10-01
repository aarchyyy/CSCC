"""CPU subprocess checks for the six-run evidence coordinator; no DCU tests."""
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

source = Path(__file__).resolve().parents[1] / 'submission/benchmark_remote.py'
spec = importlib.util.spec_from_file_location('paired_benchmark', source)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class BenchmarkRemoteTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / '含空格 code'
        self.root.mkdir()
        for name in ('submission/submission.py', 'baseline/baseline.py', 'eval/metrics.py'):
            path = self.root / name
            path.parent.mkdir(exist_ok=True)
            path.write_text('# frozen ' + name)
        (self.root / 'data').mkdir()
        for name, count in (('A_correctness', 10), ('B_throughput', 10), ('C_longcontext', 3)):
            (self.root / f'data/dataset_{name}.jsonl').write_text(
                ''.join(json.dumps({'prompt': 'test'}) + '\n' for _ in range(count)))
        (self.root / 'data/dataset_A_reference.json').write_text(json.dumps({'tokens': [[1]] * 10}))
        self.calls = self.root / 'calls.jsonl'
        self.environment = dict(PAIRED_TEST_CALLS=str(self.calls))
        for key in ('HF_HOME', 'XDG_CACHE_HOME', 'XDG_CONFIG_HOME', 'MIOPEN_USER_DB_PATH'):
            self.environment[key] = str(self.root / 'cache' / key)
        self.smi = self.root / 'fake-smi'
        self.smi.write_text('#!' + sys.executable + '\n' + '''
import os
busy = os.environ.get('PAIRED_TEST_BUSY') == '1'
print('DCU[0] : DCU use (%): ' + ('100.0' if busy else '0.0'))
print('DCU[0] : vram Total Used Memory (MiB): ' + ('7502' if busy else '2'))
''')
        self.smi.chmod(0o755)
        (self.root / 'eval/evaluate.py').write_text('''
import argparse, json, os
from pathlib import Path
p = argparse.ArgumentParser()
for key in ('submission', 'model', 'out', 'seq-limit', 'batch-limit', 'long-limit', 'long-new-tokens'):
    p.add_argument('--' + key)
a = p.parse_args()
trial = int(Path(a.out).stem.split('_')[1])
mode = 'baseline' if a.submission == 'baseline' else 'candidate'
with open(os.environ['PAIRED_TEST_CALLS'], 'a') as f:
    f.write(json.dumps(dict(args=vars(a), mode=mode, trial=trial,
                           prefix_graph=os.environ['PREFIX_GRAPH'],
                           prefix_lanes=os.environ['PREFIX_GRAPH_LANES'])) + '\\n')
if os.environ.get('PAIRED_TEST_FAIL') == mode:
    raise SystemExit(7)
if os.environ.get('PAIRED_TEST_MUTATE'):
    with open('submission/submission.py', 'a') as f: f.write('\\n# external change')
if mode == 'candidate' and not os.environ.get('PAIRED_TEST_GRAPH_MISSING'):
    print("PREFIX GRAPH LANES INITIALIZATION: {'lanes': 2, 'shapes_per_lane': 191, 'setup_s': 123.0}")
candidate = mode == 'candidate'
result = dict(correctness=dict(matched=10, total=10, match_rate=1.0),
              kv_cache_oom=bool(os.environ.get('PAIRED_TEST_OOM') and candidate),
              performance=dict(ttft_ms=(80 if candidate else 100) + trial,
                               tpot_ms=(30 if candidate else 50) + trial,
                               prefill_tokens_per_sec=(220 if candidate else 200) + trial,
                               decode_tokens_per_sec=(40 if candidate else 20) + trial,
                               batch_size=10))
Path(a.out).write_text(json.dumps(result))
''')

    def run_coordinator(self, extra=None):
        out = self.root / 'logs' / 'test-run'
        out.mkdir(parents=True)
        report = dict(status='FAIL', stage='prepare', runs=[])
        environment = dict(self.environment, **(extra or {}))
        with patch.dict(os.environ, environment), \
             patch.object(module.shutil, 'which', return_value=str(self.smi)), \
             patch.object(module.time, 'sleep'):
            module.run(self.root, self.root / 'models/fixed', out, report)
        return report

    def test_six_independent_runs_full_parameters_and_medians(self):
        report = self.run_coordinator()
        calls = [json.loads(line) for line in self.calls.read_text().splitlines()]
        self.assertEqual([(c['trial'], c['mode']) for c in calls],
                         [(1, 'baseline'), (1, 'candidate'), (2, 'candidate'),
                          (2, 'baseline'), (3, 'baseline'), (3, 'candidate')])
        self.assertEqual(report['actual_samples'],
                         dict(correctness=10, sequential=10, throughput=10, long_context=3))
        self.assertEqual(report['medians']['baseline']['ttft_ms'], 102)
        self.assertEqual(report['medians']['candidate']['decode_tokens_per_sec'], 42)
        self.assertEqual(len({c['args']['out'] for c in calls}), 6)
        for call, run in zip(calls, report['runs']):
            self.assertEqual([call['args'][k] for k in ('seq_limit','batch_limit','long_limit','long_new_tokens')],
                             ['50', '500', '10', '256'])
            self.assertEqual(call['prefix_graph'], '1' if call['mode'] == 'candidate' else '0')
            self.assertEqual(call['prefix_lanes'], '2' if call['mode'] == 'candidate' else '1')
            self.assertEqual(call['args']['submission'],
                             str(self.root / 'submission') if call['mode'] == 'candidate' else 'baseline')
            self.assertEqual(run['status'], 'PASS')
            self.assertEqual(len(run['before']), 3)
            self.assertTrue(Path(run['results_path']).exists())
            self.assertGreater(run['process_wall_s'], 0)
            if call['mode'] == 'candidate':
                self.assertEqual(run['graph_setup'], [dict(lanes=2, shapes_per_lane=191, setup_s=123.0)])

    def test_busy_card_stops_before_loading_any_evaluator(self):
        with self.assertRaisesRegex(RuntimeError, 'Device is busy'):
            self.run_coordinator(dict(PAIRED_TEST_BUSY='1'))
        self.assertFalse(self.calls.exists())

    def test_failed_child_preserves_failure_and_stops_later_runs(self):
        with self.assertRaisesRegex(RuntimeError, 'Evaluator failed'):
            self.run_coordinator(dict(PAIRED_TEST_FAIL='candidate'))
        calls = [json.loads(line) for line in self.calls.read_text().splitlines()]
        self.assertEqual(len(calls), 2)
        self.assertTrue((self.root / 'logs/test-run/trial_1_candidate.log').exists())
        self.assertFalse((self.root / 'logs/test-run/trial_2_candidate.json').exists())

    def test_oom_is_rejected_even_if_child_returns_zero(self):
        with self.assertRaisesRegex(RuntimeError, 'Correctness/OOM gate failed'):
            self.run_coordinator(dict(PAIRED_TEST_OOM='1'))
        self.assertEqual(len(self.calls.read_text().splitlines()), 2)

    def test_missing_two_lane_setup_stops_instead_of_accepting_old_submission(self):
        with self.assertRaisesRegex(RuntimeError, 'Two-lane Graph initialization not confirmed'):
            self.run_coordinator(dict(PAIRED_TEST_GRAPH_MISSING='1'))
        self.assertEqual(len(self.calls.read_text().splitlines()), 2)

    def test_changed_source_stops_without_publishing_medians(self):
        with self.assertRaisesRegex(RuntimeError, 'Source/data/reference changed'):
            self.run_coordinator(dict(PAIRED_TEST_MUTATE='1'))
        self.assertEqual(len(self.calls.read_text().splitlines()), 1)


if __name__ == '__main__':
    unittest.main(verbosity=2)
