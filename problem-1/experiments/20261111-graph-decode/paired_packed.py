"""Interleaved B-set experiment on one model and serially used retained graph pools.

qkv: capture two pools using the same packed model, with fused QKV on/off.
ttft: bind the baseline/experimental prefill method on the same captured pool.
This is an experiment, not a substitute for the full official evaluator.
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
mode = 'packed'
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
record = {'mode': mode, 'order': ['control', 'candidate', 'candidate', 'control'],
          'notes': 'Same model, graph pools retained in one process and executed serially; no external GPU work intended.',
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
    original.ExactPrefixCache.DEFAULT_OPERATOR = runner._final_rope_operator
    baseline_pool = original.ExactPrefixGraphPool(runner, capacity=300, clear_kv=False,
                                                   prefill_graph=True, num_lanes=4)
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
