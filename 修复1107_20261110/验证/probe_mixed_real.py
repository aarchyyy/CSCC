"""Diagnostic: compare dynamic padded batch to singleton generation on real DCU.

This exercises the default four-lane pool with both graph-supported requests and
longer requests that must share a dynamically padded fallback batch. It does not
alter the submission and is not a performance benchmark.
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys

import torch

ROOT = Path('/root/audit_1107_20261110/remote_bundle')
SUBMISSION = Path('/root/p1_fix_20261110/submission')
MODEL = '/public/home/xdzs2026_b0113/models/Qwen2.5-1.5B-Instruct-989aa798'
OUT = Path('/root/p1_fix_mixed_real.json')
os.environ['PREFIX_GRAPH'] = '1'
os.environ['PREFIX_GRAPH_LANES'] = '4'
os.environ['PREFIX_GRAPH_CAPACITY'] = '300'
os.environ['TOKEN_SEMANTICS'] = 'standard'
os.environ['QUANTIZATION'] = 'none'
os.environ['BATCH_REPLAY'] = '1'
os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['TRANSFORMERS_OFFLINE'] = '1'
sys.path.insert(0, str(SUBMISSION))
spec = importlib.util.spec_from_file_location('audit_submission', SUBMISSION / 'submission.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
runner = module.create_runner(MODEL)
prompts = ['你好', '海光加速卡推理性能测试。' * 70,
           '用一句话介绍海光DCU。', '缓存与注意力计算示例。' * 90]
try:
    singles = [runner.generate(prompt, max_new_tokens=16) for prompt in prompts]
    batches = runner.generate_batch(prompts, max_new_tokens=16)
    stats = dict(runner.last_batch_stats)
    original_chunk = runner._generate_chunk
    split_sizes = []
    def track_chunk(rows, count):
        split_sizes.append([len(row) for row in rows])
        return original_chunk(rows, count)
    runner._generate_chunk = track_chunk
    runner.max_batch_tokens = 700
    split_batches = runner.generate_batch(prompts, max_new_tokens=16)
    split_correct = [single['tokens'] == row['tokens'] for single, row in zip(singles, split_batches)]
    checks = []
    for index, (prompt, single, batch) in enumerate(zip(prompts, singles, batches)):
        expected_len = len(runner.tokenizer(prompt)['input_ids'])
        checks.append({'index': index, 'prompt_sha256': hashlib.sha256(prompt.encode()).hexdigest(),
                       'prompt_len': expected_len, 'reported_len': batch['prompt_len'],
                       'single_len': len(single['tokens']), 'batch_len': len(batch['tokens']),
                       'exact_single_batch': single['tokens'] == batch['tokens'],
                       'prompt_len_correct': expected_len == batch['prompt_len']})
    dispatch_pass = stats.get('graph_requests') == 2 and stats.get('dynamic_single_requests') == 2
    result = {'diagnostic_only': True, 'default_graph_pool': True, 'max_new_tokens': 16,
              'submission_native_sha256': hashlib.sha256((SUBMISSION / 'native_027.py').read_bytes()).hexdigest(),
              'submission_support_sha256': hashlib.sha256((SUBMISSION / 'candidate_support.py').read_bytes()).hexdigest(),
              'device': torch.cuda.get_device_name(0), 'arch': torch.cuda.get_device_properties(0).gcnArchName,
              'torch': torch.__version__, 'batch_stats': stats, 'checks': checks,
              'dispatch_expected_graph2_dynamic2': dispatch_pass, 'split_batch_sizes': split_sizes, 'split_single_batch_equal': split_correct,
              'all_checks_pass': dispatch_pass and len(split_sizes) == 2 and all(len(x) == 1 for x in split_sizes) and all(split_correct) and len(checks) == len(prompts) == len(batches) and all(x['exact_single_batch'] and x['prompt_len_correct'] for x in checks)}
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)
    if not result['all_checks_pass']:
        raise SystemExit(2)
finally:
    runner.close()
