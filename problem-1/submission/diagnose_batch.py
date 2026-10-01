"""Development diagnostics only: forward hooks add synchronization overhead.

Reads dataset A; never reads reference tokens or changes submission/model outputs.
Compares the shared generator at batch=1 and configured batch size, then repeats
each mismatching input without padding. Timings here are NOT benchmark results.
"""
from __future__ import annotations

import argparse
from collections import defaultdict, deque
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import tempfile

import torch
import transformers


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def first_difference(a, b):
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return i
    return min(len(a), len(b)) if len(a) != len(b) else None


def traced_generate(runner, prompts, count):
    """Observe the actual shared generator, including its omitted prefill token."""
    encoded = runner.tokenizer(prompts, padding=False)['input_ids']
    pending = defaultdict(deque)
    for i, ids in enumerate(encoded):
        pending[tuple(ids)].append(i)
    traces = [[] for _ in prompts]
    chunks = []
    active = []
    original_chunk = runner._generate_chunk

    def observed_chunk(rows, max_new_tokens):
        active[:] = [pending[tuple(row)].popleft() for row in rows]
        chunks.append({'rows': list(active), 'input_lengths': list(map(len, rows)),
                       'padded_width': max(map(len, rows))})
        return original_chunk(rows, max_new_tokens)

    def observe(model, args, kwargs, output):
        logits = output.logits[:, -1, :].detach()
        # argmax is collected separately: topk tie ordering need not match it.
        chosen = logits.argmax(-1).cpu().tolist()
        scores, ids = logits.topk(min(5, logits.shape[-1]), dim=-1)
        scores, ids = scores.float().cpu().tolist(), ids.cpu().tolist()
        inputs = kwargs['input_ids'].detach().cpu().tolist()
        positions = kwargs['position_ids'].detach().cpu().tolist()
        masks = kwargs['attention_mask'].detach().cpu().tolist()
        cache_positions = kwargs['cache_position'].detach().cpu().tolist()
        for j, row in enumerate(active):
            current_mask = masks[j][-len(inputs[j]):]
            traces[row].append({
                'chosen': chosen[j], 'top_ids': ids[j], 'top_scores': scores[j],
                'top2_gap': scores[j][0] - scores[j][1],
                'input_ids': [v for v, keep in zip(inputs[j], current_mask) if keep],
                'position_ids': [v for v, keep in zip(positions[j], current_mask) if keep],
                'valid_context': sum(masks[j]), 'cache_positions': cache_positions,
                'mask_width': len(masks[j]), 'masked_positions': masks[j].count(0),
            })

    handle = runner.model.register_forward_hook(observe, with_kwargs=True)
    runner._generate_chunk = observed_chunk
    try:
        results = runner.generate_batch(prompts, count)
    finally:
        runner._generate_chunk = original_chunk
        handle.remove()
    # Finished rows can remain in a batch; omit predictions after their EOS.
    for i, result in enumerate(results):
        traces[i] = traces[i][:len(result['tokens']) + 1]
    return results, traces, chunks


def describe_difference(single, batch, single_trace, batch_trace, tokenizer):
    output_index = first_difference(single['tokens'], batch['tokens'])
    raw_index = first_difference([x['chosen'] for x in single_trace],
                                 [x['chosen'] for x in batch_trace])
    detail = {'first_output_difference_zero_based': output_index,
              'first_forward_prediction_difference_zero_based': raw_index,
              'single_output_length': len(single['tokens']),
              'batch_output_length': len(batch['tokens'])}
    if raw_index is not None and raw_index < min(len(single_trace), len(batch_trace)):
        a, b = single_trace[raw_index], batch_trace[raw_index]
        detail['same_logical_inputs_through_difference'] = all(
            x['input_ids'] == y['input_ids'] and x['position_ids'] == y['position_ids']
            and x['valid_context'] == y['valid_context']
            for x, y in zip(single_trace[:raw_index + 1], batch_trace[:raw_index + 1]))
        for label, trace in [('single', a), ('batch', b)]:
            detail[label] = dict(trace, top_text=[tokenizer.decode([t]) for t in trace['top_ids']])
    return detail


def diagnose(runner, prompts, count):
    configured_batch = runner.max_batch_size
    report = {'single_traces': [], 'single_results': [], 'mixed_chunks': [],
              'differences': [], 'duplicate_controls': []}
    try:
        runner.max_batch_size = 1
        for i, prompt in enumerate(prompts):
            rows, traces, _ = traced_generate(runner, [prompt], count)
            report['single_results'].append({'tokens': rows[0]['tokens']})
            report['single_traces'].append(traces[0])
            print(f'Diagnostic single {i + 1}/{len(prompts)}', flush=True)
        runner.max_batch_size = configured_batch
        rows, traces, chunks = traced_generate(runner, prompts, count)
        report['mixed_results'] = [{'tokens': row['tokens']} for row in rows]
        report['mixed_traces'], report['mixed_chunks'] = traces, chunks
        for i, row in enumerate(rows):
            single = report['single_results'][i]
            if single['tokens'] == row['tokens']:
                continue
            detail = describe_difference(single, row, report['single_traces'][i],
                                         traces[i], runner.tokenizer)
            detail['row'] = i
            report['differences'].append(detail)
            print('MIXED DIFFERENCE ' + json.dumps(detail, ensure_ascii=False), flush=True)
        print(f'Mixed exact matches: {len(prompts) - len(report["differences"])}/{len(prompts)}', flush=True)
        for failure in report['differences']:
            i = failure['row']
            repeated = [prompts[i]] * configured_batch
            dup_rows, dup_traces, dup_chunks = traced_generate(runner, repeated, count)
            single, single_trace = report['single_results'][i], report['single_traces'][i]
            controls = [describe_difference(single, row, single_trace, trace, runner.tokenizer)
                        for row, trace in zip(dup_rows, dup_traces)]
            control = {'source_row': i, 'chunks': dup_chunks,
                       'matched': sum(row['tokens'] == single['tokens'] for row in dup_rows),
                       'total': len(dup_rows), 'comparisons': controls}
            report['duplicate_controls'].append(control)
            print(f'NO-PADDING source row {i}: {control["matched"]}/{control["total"]} matches', flush=True)
            if control['matched'] < control['total']:
                print('NO-PADDING FIRST DIFFERENCE ' + json.dumps(next(
                    item for item in controls if item['first_output_difference_zero_based'] is not None),
                    ensure_ascii=False), flush=True)
        return report
    finally:
        runner.max_batch_size = configured_batch


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--code-root', default=str(Path(__file__).resolve().parent.parent))
    args = parser.parse_args()
    root = Path(args.code_root).resolve()
    source = Path(__file__).with_name('submission.py')
    data = root / 'data/dataset_A_correctness.jsonl'
    files = [source, Path(__file__).resolve(), data]
    os.environ.setdefault('HF_HUB_OFFLINE', '1')
    os.environ.setdefault('TRANSFORMERS_OFFLINE', '1')
    os.environ.setdefault('TOKEN_SEMANTICS', 'legacy_baseline')
    os.environ.setdefault('MAX_BATCH_SIZE', '10')
    os.environ.setdefault('MAX_BATCH_TOKENS', '4096')
    # Trace the raw numerical difference; singleton replay changes chunk nesting.
    os.environ.setdefault('BATCH_REPLAY', '0')
    (root / 'logs').mkdir(exist_ok=True)
    out_dir = Path(tempfile.mkdtemp(prefix='batch-diagnostic-', dir=root / 'logs'))
    print(f'Diagnostic directory: {out_dir}', flush=True)
    report = {'purpose': 'correctness diagnosis; instrumented timings are invalid for performance',
              'sha256': {str(p): sha(p) for p in files}, 'status': 'INCOMPLETE'}
    try:
        spec = importlib.util.spec_from_file_location('candidate_diagnostic', source)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        runner = module.create_runner(str(root / 'models/Qwen2.5-1.5B-Instruct'))
        if getattr(runner, 'batch_replay', False):
            raise ValueError('Raw diagnostic requires BATCH_REPLAY=0; use verify_remote.sh to test the guard')
        if runner.semantics != 'legacy_baseline' or runner.max_batch_size < 2:
            raise ValueError('Use legacy_baseline and MAX_BATCH_SIZE >= 2 for this diagnostic')
        report['environment'] = {
            'torch': torch.__version__, 'transformers': transformers.__version__,
            'hip': torch.version.hip, 'device': torch.cuda.get_device_name(0),
            'device_total_memory_bytes': torch.cuda.get_device_properties(0).total_memory,
            'max_batch_size': runner.max_batch_size, 'max_batch_tokens': runner.max_batch_tokens,
            'allow_fp16_reduced_precision_reduction': torch.backends.cuda.matmul.allow_fp16_reduced_precision_reduction,
        }
        prompts = [json.loads(line)['prompt'] for line in data.read_text().splitlines() if line.strip()]
        report.update(diagnose(runner, prompts, 128))
        if any(sha(Path(p)) != h for p, h in report['sha256'].items()):
            raise RuntimeError('A source or data file changed during diagnosis')
        report['status'] = 'DIAGNOSIS_COMPLETE_NOT_CORRECTNESS_PASS'
    except Exception as exc:
        report['error'] = f'{type(exc).__name__}: {exc}'
        raise
    finally:
        with (out_dir / 'diagnosis.json').open('x', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        summary = {k: v for k, v in report.items()
                   if k not in ('single_traces', 'mixed_traces', 'single_results', 'mixed_results')}
        with (out_dir / 'summary.json').open('x', encoding='utf-8') as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)
        print(f'Diagnostic summary: {out_dir / "summary.json"}', flush=True)


if __name__ == '__main__':
    main()
