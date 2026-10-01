"""Short single-request development profile; never an official score.

Uses the existing model/runtime and writes only a unique logs directory.
Uninstrumented timing and instrumented operator statistics are kept separate.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import statistics
import tempfile
import time

import torch
import transformers


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def capture_profile(runner, prompt, steps, activities):
    original_forward, original_sync = runner.model.forward, runner._sync
    counts = {'prefill': 0, 'decode': 0}

    def forward(*args, **kwargs):
        phase = 'prefill' if sum(counts.values()) == 0 else 'decode'
        counts[phase] += 1
        with torch.profiler.record_function('model_' + phase):
            return original_forward(*args, **kwargs)

    def sync():
        with torch.profiler.record_function('explicit_device_sync'):
            return original_sync()

    runner.model.forward, runner._sync = forward, sync
    try:
        with torch.profiler.profile(activities=activities, record_shapes=True,
                                    profile_memory=False, with_stack=False) as prof:
            with torch.profiler.record_function('single_generation'):
                result = runner.generate(prompt, steps)
        return prof, result, counts
    finally:
        runner.model.forward, runner._sync = original_forward, original_sync


def operator_rows(prof):
    rows = []
    for event in prof.key_averages():
        rows.append({
            'name': event.key, 'calls': event.count,
            'self_cpu_us': event.self_cpu_time_total,
            'total_cpu_us': event.cpu_time_total,
            'self_device_us': getattr(event, 'self_device_time_total', 0.0),
            'total_device_us': getattr(event, 'device_time_total', 0.0),
        })
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--code-root', default=str(Path(__file__).resolve().parent.parent))
    parser.add_argument('--steps', type=int, default=16)
    args = parser.parse_args()
    if not 1 <= args.steps <= 32:
        parser.error('--steps must be between 1 and 32 for this short diagnostic')
    root = Path(args.code_root).resolve()
    source = Path(__file__).with_name('submission.py')
    data = root / 'data/dataset_B_throughput.jsonl'
    os.environ.setdefault('HF_HUB_OFFLINE', '1')
    os.environ.setdefault('TRANSFORMERS_OFFLINE', '1')
    (root / 'logs').mkdir(exist_ok=True)
    out_dir = Path(tempfile.mkdtemp(prefix='single-profile-', dir=root / 'logs'))
    print(f'Profile directory: {out_dir}', flush=True)
    report = {'purpose': 'development single-request microbenchmark, not official scoring',
              'status': 'INCOMPLETE', 'steps_limit': args.steps,
              'sha256': {str(p): sha(p) for p in (source, data, Path(__file__).resolve())}}
    try:
        spec = importlib.util.spec_from_file_location('candidate_profile', source)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        runner = module.create_runner(str(root / 'models/Qwen2.5-1.5B-Instruct'))
        report['environment'] = {
            'python': platform.python_version(), 'torch': torch.__version__,
            'transformers': transformers.__version__, 'hip': torch.version.hip,
            'device': torch.cuda.get_device_name(0),
            'device_total_memory_bytes': torch.cuda.get_device_properties(0).total_memory,
            'cpu_threads': torch.get_num_threads(),
            'cpu_interop_threads': torch.get_num_interop_threads(),
            'semantics': runner.semantics,
        }
        prompts = [json.loads(line)['prompt'] for line in data.read_text().splitlines() if line.strip()]
        if not prompts:
            raise ValueError('Dataset B is empty')
        prompt = prompts[0]
        report['sample'] = {'dataset': str(data), 'row': 0,
                            'prompt_len': len(runner.tokenizer(prompt)['input_ids'])}
        print('Warmup: one short generation', flush=True)
        expected = runner.generate(prompt, args.steps)['tokens']
        report['uninstrumented_runs'] = []
        torch.cuda.reset_peak_memory_stats()
        for i in range(3):
            runner._sync()
            start = time.perf_counter()
            result = runner.generate(prompt, args.steps)
            runner._sync()
            wall = time.perf_counter() - start
            if result['tokens'] != expected:
                raise RuntimeError('Repeated uninstrumented single generation changed tokens')
            row = {'ttft_ms': result['ttft_s'] * 1000,
                   'tpot_ms': (result['total_s'] - result['ttft_s']) * 1000 / len(expected),
                   'external_wall_ms': wall * 1000, 'output_tokens': len(expected)}
            report['uninstrumented_runs'].append(row)
            print(f'UNINSTRUMENTED {i + 1}/3 ' + json.dumps(row), flush=True)
        report['uninstrumented_median'] = {
            key: statistics.median(row[key] for row in report['uninstrumented_runs'])
            for key in ('ttft_ms', 'tpot_ms', 'external_wall_ms')}
        report['peak_allocated_bytes_weights_included'] = torch.cuda.max_memory_allocated()
        supported = torch.profiler.supported_activities()
        activities = [torch.profiler.ProfilerActivity.CPU]
        if torch.profiler.ProfilerActivity.CUDA in supported:
            activities.append(torch.profiler.ProfilerActivity.CUDA)
        report['profiler_activities'] = [str(a) for a in activities]
        print('Capturing short profile: ' + str(report['profiler_activities']), flush=True)
        prof, profiled, counts = capture_profile(runner, prompt, args.steps, activities)
        report['profiled_outputs_match'] = profiled['tokens'] == expected
        report['forward_counts'] = counts
        rows = operator_rows(prof)
        report['top_self_cpu'] = sorted(rows, key=lambda x: x['self_cpu_us'], reverse=True)[:20]
        report['top_self_device'] = sorted(rows, key=lambda x: x['self_device_us'], reverse=True)[:20]
        report['device_timing_present'] = any(row['total_device_us'] > 0 for row in rows)
        report['phase_events'] = [row for row in rows if row['name'] in (
            'model_prefill', 'model_decode', 'explicit_device_sync', 'single_generation')]
        report['interpretation'] = ('Profiler times include instrumentation overhead; CPU/device totals '
                                    'can overlap and must not be added or subtracted as exclusive costs.')
        tables = ['CPU SELF\n' + prof.key_averages().table(sort_by='self_cpu_time_total', row_limit=20)]
        if report['device_timing_present']:
            tables.append('DEVICE SELF\n' + prof.key_averages().table(
                sort_by='self_device_time_total', row_limit=20))
        else:
            print('Device timings unavailable; only CPU events captured. Do not infer device idle time.', flush=True)
        (out_dir / 'operators.txt').write_text('\n\n'.join(tables), encoding='utf-8')
        print('\n\n'.join(tables), flush=True)
        try:
            prof.export_chrome_trace(str(out_dir / 'trace.json'))
        except Exception as exc:
            report['trace_export_error'] = f'{type(exc).__name__}: {exc}'
        if not report['profiled_outputs_match']:
            raise RuntimeError('Profiled generation changed output tokens')
        if any(sha(Path(p)) != h for p, h in report['sha256'].items()):
            raise RuntimeError('Source or input data changed during profiling')
        report['status'] = 'PROFILE_COMPLETE'
    except Exception as exc:
        report['error'] = f'{type(exc).__name__}: {exc}'
        raise
    finally:
        with (out_dir / 'summary.json').open('x', encoding='utf-8') as handle:
            json.dump(report, handle, ensure_ascii=False, indent=2)
        print(f'Profile summary: {out_dir / "summary.json"}', flush=True)


if __name__ == '__main__':
    main()
