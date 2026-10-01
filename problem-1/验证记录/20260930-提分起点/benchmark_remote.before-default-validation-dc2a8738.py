"""Three paired runs of the unchanged evaluator on all available local data.

Stdlib-only coordinator: does not load Torch, a model, or a GPU context.
Resource snapshots are outside evaluation timing; no installs or unrelated process control.
"""
from __future__ import annotations
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time


METRICS = ('ttft_ms', 'tpot_ms', 'prefill_tokens_per_sec', 'decode_tokens_per_sec')
ORDER = (('baseline', 'candidate'), ('candidate', 'baseline'), ('baseline', 'candidate'))
CONFIG_KEYS = ('TOKEN_SEMANTICS', 'MAX_BATCH_SIZE', 'MAX_BATCH_TOKENS', 'BATCH_REPLAY',
               'BATCH_REPLAY_RTOL', 'BATCH_REPLAY_LOG', 'PREFIX_GRAPH', 'PREFIX_GRAPH_LANES',
               'PREFIX_GRAPH_CAPACITY', 'PREFIX_CLEAR_KV', 'HF_HOME', 'XDG_CACHE_HOME',
               'XDG_CONFIG_HOME', 'MIOPEN_USER_DB_PATH', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS')


def hashes(paths):
    return {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}


def assert_stable(expected):
    if hashes([Path(p) for p in expected]) != expected:
        raise RuntimeError('Source/data/reference changed; stop without accepting medians')


def snapshot(command, label):
    row = dict(label=label, utc_time=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()))
    try:
        result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, timeout=8)
        row.update(returncode=result.returncode, output=result.stdout)
        uses = re.findall(r'(?:DCU|GPU) use \(%\):\s*([\d.]+)', result.stdout)
        memory = re.findall(r'vram Total Used Memory \(MiB\):\s*(\d+)', result.stdout)
        if len(uses) == len(memory) == 1:
            row.update(device_use_percent=float(uses[0]), used_vram_mib=int(memory[0]))
    except (OSError, subprocess.TimeoutExpired) as exc:
        row['error'] = f'{type(exc).__name__}: {exc}'
    print('BENCH_RESOURCE ' + json.dumps(row), flush=True)
    return row


def idle_preflight(command, label, entry):
    # The first sample may still include the previous evaluation's activity.
    # Require the last two samples to be quiet; do not silently wait/retry jobs.
    samples = []
    for i in range(3):
        if i:
            time.sleep(1)
        samples.append(snapshot(command, f'{label}_idle_{i + 1}'))
    entry['before'] = samples
    if any(r.get('returncode') != 0 or 'used_vram_mib' not in r for r in samples):
        raise RuntimeError('Idle resource check unavailable; snapshots saved, no evaluation started')
    if any(r['device_use_percent'] > 5 or r['used_vram_mib'] > 256 for r in samples[-2:]):
        raise RuntimeError('Device is busy before model loading; stop and inspect saved snapshots')


def common_environment(root):
    env = os.environ.copy()
    user = env.get('USER', 'student')
    defaults = dict(HF_HOME=f'/tmp/hf_cache_{user}', XDG_CACHE_HOME=f'/tmp/xdg_cache_{user}',
                    XDG_CONFIG_HOME=f'/tmp/xdg_config_{user}', MIOPEN_USER_DB_PATH=f'/tmp/miopen_{user}')
    for key, value in defaults.items():
        env.setdefault(key, value)
        Path(env[key]).mkdir(parents=True, exist_ok=True)
    env.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', TOKEN_SEMANTICS='legacy_baseline',
               MAX_BATCH_SIZE='4', MAX_BATCH_TOKENS='4096', BATCH_REPLAY='1',
               BATCH_REPLAY_RTOL='0.002', BATCH_REPLAY_LOG='1', PREFIX_GRAPH_CAPACITY='192',
               PREFIX_CLEAR_KV='0')
    return env


def execute(command, cwd, env, log_path):
    started = time.perf_counter()
    with log_path.open('x', encoding='utf-8') as log:
        process = subprocess.Popen(command, cwd=cwd, env=env, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, text=True, bufsize=1)
        try:
            for line in process.stdout:
                print(line, end='', flush=True)
                log.write(line)
                log.flush()
            code = process.wait()
        finally:
            process.stdout.close()
            if process.poll() is None:
                # Only this coordinator's own evaluator child on interruption.
                process.terminate()
                process.wait()
    return code, time.perf_counter() - started


def run(root, model, out_dir, report):
    paths = [root / p for p in ('submission/submission.py', 'baseline/baseline.py',
                               'eval/evaluate.py', 'eval/metrics.py', 'data/dataset_A_correctness.jsonl',
                               'data/dataset_B_throughput.jsonl', 'data/dataset_C_longcontext.jsonl',
                               'data/dataset_A_reference.json')]
    paths.append(Path(__file__).resolve())
    report['sha256'] = hashes(paths)
    counts = {name: sum(bool(line.strip()) for line in (root / f'data/dataset_{name}.jsonl').read_text().splitlines())
              for name in ('A_correctness', 'B_throughput', 'C_longcontext')}
    refs = json.loads((root / 'data/dataset_A_reference.json').read_text())['tokens']
    if not refs or len(refs) != counts['A_correctness'] or not all(counts.values()):
        raise ValueError('Dataset/reference count mismatch or empty data')
    report['actual_samples'] = dict(correctness=len(refs), sequential=min(50, counts['B_throughput']),
                                    throughput=min(500, counts['B_throughput']),
                                    long_context=min(10, counts['C_longcontext']))
    report['limits'] = dict(seq_limit=50, batch_limit=500, long_limit=10, long_new_tokens=256)
    print('BENCH_HASHES ' + json.dumps(report['sha256']), flush=True)
    print('BENCH_SAMPLES ' + json.dumps(report['actual_samples']), flush=True)
    smi = shutil.which('rocm-smi')
    if smi is None:
        raise RuntimeError('Installed rocm-smi is required for the observed-resource preflight; no install attempted')
    resource_command = [smi, '--showuse', '--showclocks', '--showmeminfo', 'vram']
    env_common = common_environment(root)
    for trial, order in enumerate(ORDER, 1):
        for mode in order:
            report['stage'] = f'trial_{trial}_{mode}'
            entry = dict(trial=trial, mode=mode, status='INCOMPLETE')
            report['runs'].append(entry)
            assert_stable(report['sha256'])
            try:
                entry['visible_processes'] = subprocess.run(
                    ['ps', '-eo', 'pid,ppid,etime,comm'], stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT, text=True, timeout=5).stdout
            except (OSError, subprocess.TimeoutExpired) as exc:
                entry['visible_processes_error'] = str(exc)
            idle_preflight(resource_command, report['stage'], entry)
            env = env_common.copy()
            env.update(PREFIX_GRAPH='1' if mode == 'candidate' else '0',
                       PREFIX_GRAPH_LANES='2' if mode == 'candidate' else '1')
            entry['configuration'] = {k: env.get(k) for k in CONFIG_KEYS}
            output = out_dir / f'trial_{trial}_{mode}.json'
            log = out_dir / f'trial_{trial}_{mode}.log'
            command = [sys.executable, '-u', str(root / 'eval/evaluate.py'), '--submission',
                       str(root / 'submission') if mode == 'candidate' else 'baseline',
                       '--model', str(model), '--seq-limit', '50', '--batch-limit', '500',
                       '--long-limit', '10', '--long-new-tokens', '256', '--out', str(output)]
            entry.update(command=command, results_path=str(output), log_path=str(log))
            print(f'BENCH_RUN trial={trial} mode={mode}', flush=True)
            entry['returncode'], entry['process_wall_s'] = execute(command, root, env, log)
            entry['after'] = snapshot(resource_command, report['stage'] + '_after')
            assert_stable(report['sha256'])
            if output.exists():
                entry['result'] = json.loads(output.read_text())
            entry['graph_setup'] = [ast.literal_eval(line.split(': ', 1)[1])
                                    for line in log.read_text().splitlines()
                                    if line.startswith('PREFIX GRAPH LANES INITIALIZATION: ')]
            if entry['returncode'] != 0:
                entry['status'] = 'FAIL'
                raise RuntimeError(f'Evaluator failed in {report["stage"]}; stop later runs')
            if mode == 'candidate':
                setups = entry['graph_setup']
                setup = setups[0] if len(setups) == 1 and isinstance(setups[0], dict) else {}
                seconds = setup.get('setup_s')
                if (setup.get('lanes') != 2 or setup.get('shapes_per_lane') != 191 or
                    type(seconds) not in (int, float) or not 0 < seconds < float('inf')):
                    entry['status'] = 'FAIL'
                    raise RuntimeError('Two-lane Graph initialization not confirmed; stop later runs')
            result = entry.get('result', {})
            if (result.get('correctness', {}).get('match_rate') != 1.0 or
                result.get('correctness', {}).get('total') != len(refs) or
                result.get('kv_cache_oom') is not False):
                entry['status'] = 'FAIL'
                raise RuntimeError('Correctness/OOM gate failed; stop later runs')
            if result.get('performance', {}).get('batch_size') != report['actual_samples']['throughput']:
                raise RuntimeError('Evaluator batch size differs from the recorded input count')
            for key in METRICS:
                value = result['performance'].get(key)
                if type(value) not in (int, float) or not 0 < value < float('inf'):
                    raise ValueError(f'Invalid metric {key}')
            entry['status'] = 'PASS'
    report['medians'] = {mode: {key: statistics.median(r['result']['performance'][key]
                           for r in report['runs'] if r['mode'] == mode) for key in METRICS}
                         for mode in ('baseline', 'candidate')}
    report['status'] = 'AVAILABLE_DATA_PAIRED_PASS_NOT_OFFICIAL_LARGE_SCALE'
    print('BENCH_MEDIANS ' + json.dumps(report['medians']), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--code-root', default=str(Path(__file__).resolve().parent.parent))
    parser.add_argument('--model')
    args = parser.parse_args()
    root = Path(args.code_root).resolve()
    (root / 'logs').mkdir(exist_ok=True)
    out_dir = Path(tempfile.mkdtemp(prefix='full-paired-', dir=root / 'logs'))
    print(f'Benchmark directory: {out_dir}', flush=True)
    print(f'Coordinator PID: {os.getpid()} (no model or Torch loaded here)', flush=True)
    report = dict(status='FAIL', stage='prepare', runs=[],
                  scope='Three paired runs on available data, unchanged evaluator; not official large-scale data',
                  resource_scope='Pre/post snapshots and idle check do not guarantee exclusive access during evaluation',
                  timing_scope='process_wall includes model loading and graph setup; graph_setup measures only captured graph preparation')
    code = 2
    try:
        run(root, Path(args.model).resolve() if args.model else root / 'models/Qwen2.5-1.5B-Instruct', out_dir, report)
        code = 0
    except (Exception, KeyboardInterrupt) as exc:
        report['error'] = f'{type(exc).__name__}: {exc}'
        print('BENCH_ERROR ' + report['error'], flush=True)
    finally:
        with (out_dir / 'summary.json').open('x', encoding='utf-8') as handle:
            json.dump(report, handle, ensure_ascii=False, indent=2)
        print('BENCH_STATUS ' + report['status'], flush=True)
        print(f'Benchmark summary: {out_dir / "summary.json"}', flush=True)
    return code


if __name__ == '__main__':
    raise SystemExit(main())
