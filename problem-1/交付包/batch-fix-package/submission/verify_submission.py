"""Read-only DCU correctness gate. Never rewrites baseline/data/reference.
Checks BOTH interfaces against live baseline and the existing reference.
"""
from __future__ import annotations
import argparse
import gc
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import platform
import time
import torch
import transformers


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def checked(rows, prompts, tokenizer, count):
    if not isinstance(rows, list) or len(rows) != len(prompts):
        raise ValueError('generate_batch returned the wrong number of rows')
    for row, prompt in zip(rows, prompts):
        if not isinstance(row, dict):
            raise TypeError('Each result must be a dict')
        tokens = row['tokens']
        if not isinstance(tokens, list) or any(type(t) is not int for t in tokens):
            raise TypeError('tokens must be list[int]')
        if not 0 < len(tokens) <= count:
            raise ValueError('Output token count is invalid')
        if type(row['prompt_len']) is not int:
            raise TypeError('prompt_len must be int, not torch.Size or a tensor')
        if row['prompt_len'] != len(tokenizer(prompt)['input_ids']):
            raise ValueError('prompt_len includes padding or otherwise differs from tokenization')
        if not isinstance(row['text'], str):
            raise TypeError('text must be str')
        for key in ('ttft_s', 'total_s'):
            value = row[key]
            if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
                raise ValueError(f'{key} must be a positive finite number')
        if row['total_s'] < row['ttft_s']:
            raise ValueError('total_s is smaller than ttft_s')
    return [r['tokens'] for r in rows]


def compare(label, expected, actual, failures):
    matched = 0
    if len(expected) != len(actual):
        failures.append({'check': label, 'error': 'different number of rows'})
    for i, (ref, got) in enumerate(zip(expected, actual)):
        if ref == got:
            matched += 1
        else:
            first = next((j for j, (a, b) in enumerate(zip(ref, got)) if a != b),
                         min(len(ref), len(got)))
            failures.append({'check': label, 'row': i, 'first_difference': first,
                             'expected_length': len(ref), 'actual_length': len(got),
                             'expected_near_difference': ref[max(0, first-2):first+4],
                             'actual_near_difference': got[max(0, first-2):first+4]})
    print(f'{label}: {matched}/{len(expected)} exact matches', flush=True)


def run(args, report):
    root = Path(args.code_root).resolve()
    baseline_file = root / 'baseline/baseline.py'
    submission_file = Path(__file__).with_name('submission.py')
    data_file = root / 'data/dataset_A_correctness.jsonl'
    ref_file = root / 'data/dataset_A_reference.json'
    for path in (baseline_file, submission_file, data_file, ref_file):
        if not path.is_file():
            raise FileNotFoundError(f'Missing {path}; do not regenerate reference silently')
    files = [baseline_file, submission_file, data_file, ref_file,
             root / 'eval/evaluate.py', root / 'eval/metrics.py']
    report['sha256'] = {str(p): sha(p) for p in files}
    report['environment'] = dict(python=platform.python_version(), torch=torch.__version__,
                                 transformers=transformers.__version__, hip=torch.version.hip,
                                 device=torch.cuda.get_device_name(0),
                                 semantics=os.environ.get('TOKEN_SEMANTICS', 'legacy_baseline'),
                                 max_batch_size=os.environ.get('MAX_BATCH_SIZE', '4'),
                                 max_batch_tokens=os.environ.get('MAX_BATCH_TOKENS', '4096'))
    if report['environment']['semantics'] != 'legacy_baseline':
        raise ValueError('This gate targets the unchanged legacy baseline/reference')
    prompts = [json.loads(line)['prompt'] for line in data_file.read_text().splitlines() if line.strip()]
    reference = json.loads(ref_file.read_text())['tokens']
    if not prompts or len(prompts) != len(reference):
        raise ValueError('Reference and dataset counts differ or are empty')
    probes = ['你好', '请用一句话解释矩阵乘法。',
              '请阅读后概括：' + '推理需要复用历史计算，同时保持输出顺序。' * 20,
              'Explain why padding must be masked.', '你好']
    baseline = load_module(baseline_file, 'baseline_gate').BaselineRunner(args.model)
    expected = []
    for i, prompt in enumerate(prompts):
        expected.append(baseline.generate(prompt)['tokens'])
        print(f'Live baseline {i+1}/{len(prompts)}', flush=True)
    failures = report['failures']
    compare('live baseline vs existing reference', reference, expected, failures)
    if failures:
        print('Reference mismatch: stopping before candidate/performance tests.', flush=True)
        return
    probe_expected = {n: [baseline.generate(p, n)['tokens'] for p in probes] for n in (1, 3, 16)}
    del baseline
    gc.collect()
    torch.cuda.empty_cache()
    candidate = load_module(submission_file, 'submission_gate').create_runner(args.model)
    single = []
    for i, prompt in enumerate(prompts):
        row = candidate.generate(prompt)
        single.extend(checked([row], [prompt], candidate.tokenizer, 128))
        print(f'Candidate single {i+1}/{len(prompts)}', flush=True)
    compare('single vs live baseline', expected, single, failures)
    batched = checked(candidate.generate_batch(prompts), prompts, candidate.tokenizer, 128)
    compare('batch vs live baseline', expected, batched, failures)
    compare('batch vs single', single, batched, failures)
    for n in (1, 3, 16):
        generated = checked(candidate.generate_batch(probes, n), probes, candidate.tokenizer, n)
        compare(f'mixed lengths / repeated prompt / max_new_tokens={n}',
                probe_expected[n], generated, failures)
    if candidate.generate_batch([]) != []:
        failures.append({'check': 'empty batch', 'error': 'expected []'})
    # Verify inputs have not changed during this gate.
    if any(sha(Path(p)) != digest for p, digest in report['sha256'].items()):
        failures.append({'check': 'file stability', 'error': 'a source/reference changed during verification'})
    report['status'] = 'PASS' if not failures else 'FAIL'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--code-root', default=str(Path(__file__).resolve().parent.parent))
    parser.add_argument('--model', required=True)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    report = {'status': 'FAIL', 'failures': [], 'started_at': time.strftime('%Y-%m-%dT%H:%M:%S%z')}
    try:
        run(args, report)
    except Exception as exc:
        report['failures'].append({'error': f'{type(exc).__name__}: {exc}'})
        import traceback
        traceback.print_exc()
    finally:
        # Exclusive creation prevents accidentally replacing previous evidence.
        with open(args.out, 'x', encoding='utf-8') as handle:
            json.dump(report, handle, ensure_ascii=False, indent=2)
    print('BATCH CORRECTNESS: ' + report['status'], flush=True)
    return 0 if report['status'] == 'PASS' else 2


if __name__ == '__main__':
    raise SystemExit(main())
