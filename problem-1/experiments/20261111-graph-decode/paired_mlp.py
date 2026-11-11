"""QKV baseline versus MLP fusion, same model/weights, ABBA BAAB.

Two independently captured graph pools are serially alternated. Not a full evaluator.
"""
import hashlib
import importlib.util
import json
import os
import statistics
import sys
import time
import types
from pathlib import Path

import torch

root = Path(os.environ.get('OPT_WORKDIR', '/root/codex_opt_20261110'))
official = Path(os.environ.get('OPT_OFFICIAL_CODE', '/root/audit_1107_20261110/remote_bundle/official_code'))
mode = 'mlp'
candidate = root / (mode + '_candidate') / 'submission'
os.environ.update(FUSED_QKV='1', HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1')
sys.path[:0] = [str(candidate), str(official)]
from submission import create_runner
from eval.metrics import compute_sequential_metrics, compute_batch_throughput

model = os.environ.get('MODEL_PATH', '/public/home/xdzs2026_b0113/models/Qwen2.5-1.5B-Instruct-989aa798')
prompts = [json.loads(line)['prompt'] for line in (official/'data/dataset_B_throughput.jsonl').read_text().splitlines()]
assert len(prompts) == 10
sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
out = root / (mode + '_paired_b.json')
record = {'mode': mode, 'order': ['control', 'candidate', 'candidate', 'control', 'candidate', 'control', 'control', 'candidate'],
          'notes': 'Same QKV-fused model and weights; candidate and baseline MLP Graph pools retained and used serially; ABBA BAAB.',
          'candidate_native_sha256': sha(candidate/'native_027.py'),
          'candidate_support_sha256': sha(candidate/'candidate_support.py'),
          'b_data_sha256': sha(official/'data/dataset_B_throughput.jsonl'),
          'runs': []}

def save():
    out.write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n')

runner = create_runner(model)
experimental_pool = runner.prefix_graph_pool
baseline_pool = None
try:
    spec = importlib.util.spec_from_file_location('original_native_for_packed', root/'qkv_candidate/submission/native_027.py')
    original = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(original)
    operator = runner._final_rope_operator
    record['mlp_candidate_capture_dispatches'] = operator._mlp_probe_dispatches
    assert record['mlp_candidate_capture_dispatches'] > 0
    operator.forward_mlp = operator._mlp_baseline_forward
    original.ExactPrefixCache.DEFAULT_OPERATOR = operator
    baseline_pool = original.ExactPrefixGraphPool(runner, capacity=300, clear_kv=False,
                                                   prefill_graph=True, num_lanes=4)
    assert operator._mlp_probe_dispatches == record['mlp_candidate_capture_dispatches']
    operator.forward_mlp = operator._mlp_probe_forward
    record['setup_dispatches'] = runner._final_candidate_metadata['qkv_python_dispatches_during_setup']
    assert record['setup_dispatches'] > 0

    def select(label):
        runner.prefix_graph_pool = baseline_pool if label == 'control' else experimental_pool

    def exercise(label):
        select(label)
        seq = [runner.generate(prompt, max_new_tokens=256) for prompt in prompts]
        assert runner.last_batch_stats['dynamic_single_requests'] == 0
        seq_stats = compute_sequential_metrics(seq)
        torch.cuda.synchronize()
        started = time.perf_counter()
        batch = runner.generate_batch(prompts, max_new_tokens=256)
        torch.cuda.synchronize()
        elapsed = time.perf_counter() - started
        assert runner.last_batch_stats['graph_requests'] == 10
        assert runner.last_batch_stats['prefill_graph_requests'] == 10
        assert runner.last_batch_stats['dynamic_single_requests'] == 0
        return {'label': label, 'ttft_ms': seq_stats['ttft_ms'], 'tpot_ms': seq_stats['tpot_ms'],
                'prefill_tokens_per_sec': seq_stats['prefill_tokens_per_sec'],
                'decode_tokens_per_sec': compute_batch_throughput(batch, elapsed),
                'batch_wall_s': elapsed, 'seq_tokens': [row['tokens'] for row in seq],
                'batch_tokens': [row['tokens'] for row in batch]}

    for label in ('control', 'candidate'):
        select(label)
        runner.generate(prompts[0], max_new_tokens=16)
    for label in record['order']:
        started = time.time()
        row = exercise(label)
        row['wall_s'] = time.time() - started
        record['runs'].append(row)
        save()
        print('PAIRED_RUN', mode, label, len(record['runs']), flush=True)
    record['within_group_seq_identical'] = all(all(r['seq_tokens'] == next(x['seq_tokens'] for x in record['runs'] if x['label'] == label) for r in record['runs'] if r['label'] == label) for label in ('control','candidate'))
    record['within_group_batch_identical'] = all(all(r['batch_tokens'] == next(x['batch_tokens'] for x in record['runs'] if x['label'] == label) for r in record['runs'] if r['label'] == label) for label in ('control','candidate'))
    first = record['runs'][0]
    record['all_seq_tokens_identical'] = all(row['seq_tokens'] == first['seq_tokens'] for row in record['runs'])
    record['all_batch_tokens_identical'] = all(row['batch_tokens'] == first['batch_tokens'] for row in record['runs'])
    for key in ('ttft_ms', 'tpot_ms', 'prefill_tokens_per_sec', 'decode_tokens_per_sec'):
        record.setdefault('median', {})[key] = {label: statistics.median(row[key] for row in record['runs'] if row['label'] == label)
                                                for label in ('control', 'candidate')}
    save()
finally:
    if baseline_pool is not None:
        baseline_pool.close()
    runner.prefix_graph_pool = experimental_pool
    runner.close()
