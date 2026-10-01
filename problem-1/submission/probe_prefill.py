"""Isolate prefill differences on the existing lane-0 owner thread/stream.

Development diagnosis only. Reuses the integrated runner's two graphs; lane 1
stays idle. No cache replacement, graph recapture, or submission modification.
Only prefill predictions/effective KV prefixes are verified, not full decode.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import tempfile
import threading
import time

# Transformers resolves its cache location while importing. Set the writable
# offline default first; existing caller-provided cache locations still win.
os.environ.setdefault('HF_HOME', f'/tmp/hf_cache_{os.environ.get("USER", "student")}')
os.environ.setdefault('HF_HUB_OFFLINE', '1')
os.environ.setdefault('TRANSFORMERS_OFFLINE', '1')

import torch
import transformers
from torch.nn.attention import SDPBackend, sdpa_kernel


MODES = ('dynamic_native', 'dynamic_aligned', 'exact_prefix')
MODE_DETAILS = {
    'dynamic_native': 'DynamicCache, all-ones mask, local argmax: current dynamic singleton prefill',
    'dynamic_aligned': 'DynamicCache, no mask, same fixed token/position writes and output lifetime as prefix prefill',
    'exact_prefix': 'Current ExactPrefixCache, no mask, metadata reset, fixed token/position writes',
}


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def snapshot(label, report, runner=None):
    row = dict(label=label, utc_time=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()))
    smi = shutil.which('rocm-smi')
    if smi:
        try:
            result = subprocess.run([smi, '--showuse', '--showclocks', '--showmeminfo', 'vram'],
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=5)
            row.update(returncode=result.returncode, output=result.stdout)
            uses = re.findall(r'(?:DCU|GPU) use \(%\):\s*([\d.]+)', result.stdout)
            memory = re.findall(r'vram Total Used Memory \(MiB\):\s*(\d+)', result.stdout)
            if len(uses) == len(memory) == 1:
                row.update(device_use_percent=float(uses[0]), used_vram_mib=int(memory[0]))
        except (OSError, subprocess.TimeoutExpired) as exc:
            row['error'] = f'{type(exc).__name__}: {exc}'
    else:
        row['error'] = 'Installed rocm-smi unavailable; no installation attempted'
    if runner is not None and runner.device.type == 'cuda':
        index = runner.device.index if runner.device.index is not None else torch.cuda.current_device()
        free, total = torch.cuda.mem_get_info(index)
        row.update(device_free_bytes=free, device_total_bytes=total,
                   allocated_bytes=torch.cuda.memory_allocated(index),
                   reserved_bytes=torch.cuda.memory_reserved(index))
    report.setdefault('resource_snapshots', []).append(row)
    print('PREFILL_RESOURCE ' + json.dumps(row), flush=True)
    return row


def idle_check(report):
    rows = []
    for i in range(3):
        if i:
            time.sleep(1)
        rows.append(snapshot(f'before_model_{i + 1}', report))
    if any(row.get('returncode') != 0 or 'used_vram_mib' not in row for row in rows):
        raise RuntimeError('Idle check unavailable; stop before loading the model')
    if any(row['device_use_percent'] > 5 or row['used_vram_mib'] > 256 for row in rows[-2:]):
        raise RuntimeError('Device busy before model loading; stop with snapshots saved')


def cache_snapshot(cache, width):
    storage = getattr(cache, 'storage', cache)
    if not storage.key_cache or len(storage.key_cache) != len(storage.value_cache):
        raise ValueError('Effective cache is empty or has mismatched key/value layers')
    if any(min(k.shape[-2], v.shape[-2]) < width for k, v in zip(storage.key_cache, storage.value_cache)):
        raise ValueError('Effective cache does not cover the complete input prefix')
    # Copy after the timed block. Never compare StaticCache's unused tail.
    return [(k[:, :, :width, :].detach().cpu().clone(),
             v[:, :, :width, :].detach().cpu().clone())
            for k, v in zip(storage.key_cache, storage.value_cache)]


@torch.inference_mode()
def prefill(module, graph, encoded, mode, include_cache=False):
    if mode not in MODES:
        raise ValueError('Unknown prefill mode')
    if not encoded or len(encoded) >= graph.capacity:
        raise ValueError('Prefill input must fit the existing prefix cache')
    if graph.clear_kv:
        raise ValueError('This comparison requires the measured metadata-only reset')
    width = len(encoded)
    ids = torch.tensor([encoded], dtype=torch.long, device=graph.device)
    positions = torch.arange(width, device=graph.device).unsqueeze(0)
    cache_positions = positions[0]
    mask = torch.ones_like(ids) if mode == 'dynamic_native' else None
    # All input preparation, initial sync, host token reads and KV verification
    # stay outside the current TTFT block. Use the lane's sync in EVERY mode.
    graph.runner._sync()
    start = time.perf_counter()
    if mode == 'exact_prefix':
        cache = graph.cache
        cache.reset(clear=False)
        cache.prepare(0, width)
    else:
        cache = module.DynamicCache()
    with sdpa_kernel(SDPBackend.MATH):
        out = graph.model(input_ids=ids, attention_mask=mask, position_ids=positions,
                          cache_position=cache_positions, past_key_values=cache,
                          use_cache=True, num_logits_to_keep=1)
        predicted = out.logits[:, -1:].argmax(-1)
        if mode != 'dynamic_native':
            graph.token.copy_(predicted)
            graph.position.fill_(width)
            # Mirror the existing prefix path's lifetime before ending sync.
            del out
        graph.runner._sync()
        elapsed = time.perf_counter() - start
    row = dict(mode=mode, prompt_len=width, ttft_s=elapsed,
               prefill_prediction=int(predicted.item()), worker_thread_id=threading.get_ident())
    if include_cache:
        row['valid_kv'] = cache_snapshot(cache, width)
        if mode != 'dynamic_native':
            row['fixed_token'] = int(graph.token.item())
            row['fixed_position'] = int(graph.position.item())
    return row


def run_lane(module, pool, encoded, mode, include_cache=False):
    # This diagnostic never runs a second task or changes the captured buffers.
    def work():
        lane = pool.lanes[0]
        if threading.get_ident() != lane.capture_thread_id:
            raise RuntimeError('Prefill moved away from its retained capture thread')
        with pool._lane_context(lane):
            return [prefill(module, lane.graph, ids, mode, include_cache) for ids in encoded]

    with pool._lock, sdpa_kernel(SDPBackend.MATH):
        if pool._closed:
            raise RuntimeError('Graph lane pool is closed')
        return pool.executors[0].submit(work).result()


def compare_rows(expected, actual, label, report):
    row = dict(label=label, requests=len(expected), status='PASS')
    report.setdefault('checks', []).append(row)
    failure = None
    if len(expected) != len(actual):
        failure = dict(reason='request count differs', actual_requests=len(actual))
    for i, (left, right) in enumerate(zip(expected, actual)):
        if failure is not None:
            break
        if left['prompt_len'] != right['prompt_len'] or left['prefill_prediction'] != right['prefill_prediction']:
            failure = dict(reason='prefill prediction/input length differs', request=i,
                           expected=left['prefill_prediction'], actual=right['prefill_prediction'])
        elif 'fixed_token' in right and (right['fixed_token'] != right['prefill_prediction'] or
                                        right['fixed_position'] != right['prompt_len']):
            failure = dict(reason='fixed token/position differs', request=i)
        elif 'valid_kv' in left and 'valid_kv' in right:
            if len(left['valid_kv']) != len(right['valid_kv']) or not left['valid_kv']:
                failure = dict(reason='effective cache layer count differs or is empty', request=i)
            else:
                for layer, (kv_left, kv_right) in enumerate(zip(left['valid_kv'], right['valid_kv'])):
                    for kind, x, y in zip(('key', 'value'), kv_left, kv_right):
                        if x.shape != y.shape or not torch.equal(x, y):
                            failure = dict(reason='effective KV prefix differs', request=i, layer=layer, kind=kind,
                                           expected_shape=list(x.shape), actual_shape=list(y.shape))
                            if x.shape == y.shape:
                                failure['max_abs_difference'] = float((x.float() - y.float()).abs().max())
                            break
                    if failure is not None:
                        break
    if failure is not None:
        row.update(status='FAIL', first_difference=failure)
        print('PREFILL_CHECK ' + json.dumps(row), flush=True)
        raise ValueError(f'Prefill diagnostic mismatch at {label}; performance tests skipped/stopped')
    print('PREFILL_CHECK ' + json.dumps(row), flush=True)


def experiment(module, runner, encoded, report, metrics):
    pool = runner.prefix_graph_pool
    if pool is None or len(pool.lanes) != 2 or pool.clear_kv or runner.semantics != 'legacy_baseline':
        raise ValueError('Expected the current two-lane metadata-only legacy runner')
    if not encoded or any(not ids or len(ids) >= pool.lanes[0].graph.capacity for ids in encoded):
        raise ValueError('All B inputs must fit the existing prefix cache')
    report['mode_details'] = MODE_DETAILS
    report['stage'] = 'prefill_prediction_and_effective_cache_validation'
    references = run_lane(module, pool, encoded, 'dynamic_native', include_cache=True)
    # The initial validation passes also warm all B prompt shapes and modes.
    compare_rows(references, references, 'dynamic_native effective-cache reference', report)
    for mode in MODES[1:]:
        compare_rows(references, run_lane(module, pool, encoded, mode, include_cache=True),
                     f'{mode} prediction and valid KV vs dynamic_native', report)
    del references
    expected = run_lane(module, pool, encoded, 'dynamic_native')
    snapshot('after_validation_and_warmup', report, runner)
    report['stage'] = 'same_lane_three_round_rotating_prefill_timings'
    report['measurements'] = []
    for trial in range(3):
        for mode in MODES[trial:] + MODES[:trial]:
            rows = run_lane(module, pool, encoded, mode)
            compare_rows(expected, rows, f'timing {trial + 1} {mode} predictions', report)
            # Use only the two relevant fields of the unchanged evaluator.
            stats = metrics.compute_sequential_metrics([
                dict(prompt_len=r['prompt_len'], ttft_s=r['ttft_s'], total_s=r['ttft_s'], tokens=[])
                for r in rows])
            measurement = dict(trial=trial + 1, mode=mode, requests=len(rows),
                               ttft_ms=stats['ttft_ms'], prefill_tokens_per_sec=stats['prefill_tokens_per_sec'],
                               per_request=[dict(prompt_len=r['prompt_len'], ttft_ms=r['ttft_s'] * 1000,
                                                 prefill_prediction=r['prefill_prediction'],
                                                 worker_thread_id=r['worker_thread_id']) for r in rows])
            report['measurements'].append(measurement)
            print('PREFILL_MEASUREMENT ' + json.dumps(measurement), flush=True)
        snapshot(f'after_round_{trial + 1}', report, runner)
    report['medians'] = {mode: {key: statistics.median(r[key] for r in report['measurements'] if r['mode'] == mode)
                                for key in ('ttft_ms', 'prefill_tokens_per_sec')} for mode in MODES}
    report['grouped_path_differences_ms'] = dict(
        prefix_minus_aligned_dynamic=report['medians']['exact_prefix']['ttft_ms'] - report['medians']['dynamic_aligned']['ttft_ms'],
        aligned_minus_native_dynamic=report['medians']['dynamic_aligned']['ttft_ms'] - report['medians']['dynamic_native']['ttft_ms'])
    report['status'] = 'PREFILL_DIAGNOSTIC_PASS_NOT_CANDIDATE_OR_OFFICIAL_SCORE'
    print('PREFILL_MEDIANS ' + json.dumps(report['medians']), flush=True)
    print('PREFILL_GROUPED_DIFFERENCES ' + json.dumps(report['grouped_path_differences_ms']), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--code-root', default=str(Path(__file__).resolve().parent.parent))
    args = parser.parse_args()
    root = Path(args.code_root).resolve()
    (root / 'logs').mkdir(exist_ok=True)
    out_dir = Path(tempfile.mkdtemp(prefix='prefill-probe-', dir=root / 'logs'))
    print(f'Experiment directory: {out_dir}', flush=True)
    report = dict(status='FAIL', stage='prepare',
                  scope='B prefill only: same lane-0 owner thread/stream, three aligned-path controls; no full decode or C',
                  timing_scope='Current TTFT block; input preparation, initial sync, host verification and resource queries excluded',
                  comparison_scope='Cache/path group differences, not exclusive operator costs; all modes use lane stream synchronization',
                  correctness_scope='Prefill prediction and effective KV exact checks only; no candidate/full-output acceptance',
                  resource_scope='Before/after snapshots do not establish exclusive access throughout timings')
    runner, code = None, 2
    try:
        paths = [Path(__file__).resolve(), root / 'submission/submission.py',
                 root / 'eval/metrics.py', root / 'data/dataset_B_throughput.jsonl']
        report['sha256'] = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
        print('PREFILL_SOURCE_HASHES ' + json.dumps(report['sha256']), flush=True)
        user = os.environ.get('USER', 'student')
        for key, path in dict(HF_HOME=f'/tmp/hf_cache_{user}', XDG_CACHE_HOME=f'/tmp/xdg_cache_{user}',
                              XDG_CONFIG_HOME=f'/tmp/xdg_config_{user}', MIOPEN_USER_DB_PATH=f'/tmp/miopen_{user}').items():
            os.environ.setdefault(key, path)
            Path(os.environ[key]).mkdir(parents=True, exist_ok=True)
        os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', TOKEN_SEMANTICS='legacy_baseline',
                          PREFIX_GRAPH='1', PREFIX_GRAPH_LANES='2', PREFIX_GRAPH_CAPACITY='192', PREFIX_CLEAR_KV='0')
        report['configuration'] = {k: os.environ.get(k) for k in ('TOKEN_SEMANTICS', 'PREFIX_GRAPH',
                                  'PREFIX_GRAPH_LANES', 'PREFIX_GRAPH_CAPACITY', 'PREFIX_CLEAR_KV',
                                  'HF_HOME', 'XDG_CACHE_HOME', 'XDG_CONFIG_HOME', 'MIOPEN_USER_DB_PATH')}
        idle_check(report)
        module = load_module('prefill_submission', root / 'submission/submission.py')
        metrics = load_module('prefill_metrics', root / 'eval/metrics.py')
        report['stage'] = 'existing_two_lane_runner_initialization'
        runner = module.create_runner(str(root / 'models/Qwen2.5-1.5B-Instruct'))
        pool = runner.prefix_graph_pool
        report['graph_setup'] = pool.setup
        report['environment'] = dict(torch=torch.__version__, transformers=transformers.__version__,
                                     hip=torch.version.hip, device=torch.cuda.get_device_name(0),
                                     cpu_threads=torch.get_num_threads(), cpu_interop_threads=torch.get_num_interop_threads())
        print('PREFILL_ENVIRONMENT ' + json.dumps(report['environment']), flush=True)
        snapshot('after_runner_initialization', report, runner)
        prompts = [json.loads(line)['prompt'] for line in paths[-1].read_text().splitlines() if line.strip()]
        encoded = runner.tokenizer(prompts, padding=False)['input_ids']
        report['actual_requests'] = len(encoded)
        experiment(module, runner, encoded, report, metrics)
        if any(hashlib.sha256(Path(p).read_bytes()).hexdigest() != h for p, h in report['sha256'].items()):
            raise RuntimeError('Source or data changed during diagnosis')
        code = 0
    except (Exception, KeyboardInterrupt) as exc:
        report.update(status='FAIL', error=f'{type(exc).__name__}: {exc}')
        print('PREFILL_ERROR ' + report['error'], flush=True)
    finally:
        if runner is not None and runner.prefix_graph_pool is not None:
            try:
                runner.prefix_graph_pool.close()
            except (Exception, KeyboardInterrupt) as exc:
                # Keep the diagnostic evidence even if worker cleanup fails.
                report.update(status='FAIL', cleanup_error=f'{type(exc).__name__}: {exc}')
                code = 2
                print('PREFILL_CLEANUP_ERROR ' + report['cleanup_error'], flush=True)
        with (out_dir / 'summary.json').open('x', encoding='utf-8') as handle:
            json.dump(report, handle, ensure_ascii=False, indent=2)
        print('PREFILL_STATUS ' + report['status'] + '; stage=' + report['stage'], flush=True)
        print(f'Experiment summary: {out_dir / "summary.json"}', flush=True)
    return code


if __name__ == '__main__':
    raise SystemExit(main())
