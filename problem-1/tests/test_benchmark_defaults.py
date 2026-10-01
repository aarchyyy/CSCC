"""Validate default-entry subprocess protocol without importing Torch/DCU."""
import hashlib
import json
import os
import statistics
import tempfile
import unittest
from unittest.mock import patch

import test_benchmark_remote as fixtures

module = fixtures.module


class DefaultBenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.BenchmarkRemoteTests('test_six_independent_runs_full_parameters_and_medians')
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root = self.fixture.root
        self.calls = self.fixture.calls
        self.environment = self.fixture.environment
        self.expected = hashlib.sha256((self.root / 'submission/submission.py').read_bytes()).hexdigest()
        (self.root / 'eval/evaluate.py').write_text('''
import argparse, json, os
from pathlib import Path
p = argparse.ArgumentParser()
for key in ('submission', 'model', 'out', 'seq-limit', 'batch-limit', 'long-limit', 'long-new-tokens'):
    p.add_argument('--' + key)
a = p.parse_args()
trial = int(Path(a.out).stem.split('_')[1])
keys = ('TOKEN_SEMANTICS','MAX_BATCH_SIZE','MAX_BATCH_TOKENS','BATCH_REPLAY','BATCH_REPLAY_RTOL',
        'BATCH_REPLAY_LOG','PREFIX_GRAPH','PREFIX_GRAPH_LANES','PREFIX_GRAPH_CAPACITY','PREFIX_CLEAR_KV','PREFIX_PREFILL_GRAPH')
with open(os.environ['PAIRED_TEST_CALLS'], 'a') as f:
    f.write(json.dumps(dict(trial=trial, args=vars(a), settings={k:os.environ.get(k) for k in keys}))+'\\n')
if os.environ.get('PAIRED_TEST_FAIL'): raise SystemExit(7)
if os.environ.get('PAIRED_TEST_MUTATE'):
    with open('submission/submission.py','a') as f: f.write('changed')
decode = dict(lanes=2, shapes_per_lane=191, setup_s=123.0, capture_thread_ids=[11,22])
print('PREFIX GRAPH LANES INITIALIZATION: ' + repr(decode))
if not os.environ.get('DEFAULT_TEST_BANK_MISSING'):
    owners = [22,11] if os.environ.get('DEFAULT_TEST_BAD_OWNER') else [11,22]
    bank = dict(lanes=2, shapes_per_lane=64, setup_s=40.0, capture_thread_ids=owners,
                lane_setup=[dict(shapes=64, generic_width_min=1, generic_width_max=64, capture_thread_id=o) for o in owners])
    print('PREFIX PREFILL GRAPH INITIALIZATION: ' + repr(bank))
flag = 'False' if os.environ.get('DEFAULT_TEST_BAD_FLAG') else 'True'
print('Runner: PyTorch math SDPA; semantics=legacy_baseline; max_batch_size=4; max_batch_tokens=4096; '
      'batch_replay=True; replay_rtol=0.002; prefix_graph=True; prefix_graph_lanes=2; '
      'prefix_prefill_graph='+flag+'; prefix_clear_kv=False')
result = dict(correctness=dict(matched=10,total=10,match_rate=1.0), kv_cache_oom=bool(os.environ.get('PAIRED_TEST_OOM')),
              performance=dict(ttft_ms=80+trial,tpot_ms=30+trial,prefill_tokens_per_sec=220+trial,
                               decode_tokens_per_sec=40+trial,batch_size=10))
Path(a.out).write_text(json.dumps(result))
''')

    def run_defaults(self, extra=None, expected=None):
        (self.root / 'logs').mkdir(exist_ok=True)
        out = fixtures.Path(tempfile.mkdtemp(prefix='default-run-', dir=self.root / 'logs'))
        self.report = dict(status='FAIL', stage='prepare', runs=[])
        poison = {key:'wrong-parent-setting' for key in module.SUBMISSION_KEYS}
        with patch.dict(os.environ, self.environment | poison | (extra or {})), \
             patch.object(module, 'DEFAULT_SUBMISSION_SHA256', expected or self.expected), \
             patch.object(module.shutil, 'which', return_value=str(self.fixture.smi)), \
             patch.object(module.time, 'sleep'):
            before = dict(os.environ)
            try:
                module.run(self.root, self.root/'models/fixed', out, self.report,
                           candidate_only=True, submission_defaults=True)
            finally:
                self.assertEqual(dict(os.environ), before)
        return self.report

    def test_three_fresh_children_clear_all_submission_settings_and_keep_parent(self):
        report = self.run_defaults()
        calls = [json.loads(line) for line in self.calls.read_text().splitlines()]
        self.assertEqual([c['trial'] for c in calls], [1,2,3])
        self.assertEqual(len({c['args']['out'] for c in calls}), 3)
        for call, entry in zip(calls, report['runs']):
            self.assertEqual(call['args']['submission'], str(self.root/'submission'))
            self.assertTrue(all(v is None for v in call['settings'].values()))
            self.assertTrue(all(entry['configuration'][k] is None for k in module.SUBMISSION_KEYS))
            self.assertEqual([call['args'][k] for k in ('seq_limit','batch_limit','long_limit','long_new_tokens')],
                             ['50','500','10','256'])
            self.assertEqual(len(entry['before']), 3)
            self.assertEqual(entry['status'], 'PASS')
        self.assertEqual(report['medians'], {'candidate':dict(ttft_ms=82,tpot_ms=32,
                         prefill_tokens_per_sec=222,decode_tokens_per_sec=42)})
        self.assertAlmostEqual(report['variation']['candidate']['ttft_ms']['population_stdev'],
                               statistics.pstdev([81,82,83]))
        self.assertEqual(report['status'], 'AVAILABLE_DATA_DEFAULT_THREE_RUN_PASS_NOT_OFFICIAL_RANKING')

    def test_wrong_source_stops_before_starting_any_child(self):
        with self.assertRaisesRegex(RuntimeError, 'upload differs'):
            self.run_defaults(expected='0'*64)
        self.assertFalse(self.calls.exists())

    def test_busy_card_stops_before_starting_any_child(self):
        with self.assertRaisesRegex(RuntimeError, 'Device is busy'):
            self.run_defaults({'PAIRED_TEST_BUSY':'1'})
        self.assertFalse(self.calls.exists())

    def test_bad_setup_flags_or_owners_stop_after_first_child(self):
        for key in ('DEFAULT_TEST_BANK_MISSING','DEFAULT_TEST_BAD_OWNER','DEFAULT_TEST_BAD_FLAG'):
            with self.subTest(key=key):
                if self.calls.exists(): self.calls.unlink()
                with self.assertRaisesRegex(RuntimeError, 'Default two-lane prefill configuration not confirmed'):
                    self.run_defaults({key:'1'})
                self.assertEqual(len(self.calls.read_text().splitlines()), 1)
                self.assertNotIn('medians', self.report)

    def test_evaluator_failure_or_oom_stops_after_first_child(self):
        for key, message in (('PAIRED_TEST_FAIL','Evaluator failed'),('PAIRED_TEST_OOM','Correctness/OOM gate failed')):
            with self.subTest(key=key):
                if self.calls.exists(): self.calls.unlink()
                with self.assertRaisesRegex(RuntimeError, message):
                    self.run_defaults({key:'1'})
                self.assertEqual(len(self.calls.read_text().splitlines()), 1)
                self.assertNotIn('medians', self.report)

    def test_changed_source_stops_without_medians(self):
        with self.assertRaisesRegex(RuntimeError, 'Source/data/reference changed'):
            self.run_defaults({'PAIRED_TEST_MUTATE':'1'})
        self.assertEqual(len(self.calls.read_text().splitlines()), 1)
        self.assertNotIn('medians', self.report)

    def test_default_protocol_rejects_pairing_before_starting_any_child(self):
        with self.assertRaisesRegex(ValueError,'require candidate-only'):
            module.run(self.root,self.root/'models/fixed',self.root,self.report if hasattr(self,'report') else {},
                       candidate_only=False,submission_defaults=True)
        self.assertFalse(self.calls.exists())
