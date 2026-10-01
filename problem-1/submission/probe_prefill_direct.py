"""One reversible prefill candidate, compared through complete generation.

Retain the existing static-cache write, then return the current prefill K/V
directly. Decode graphs and their buffers are unchanged. Development experiment
only; no main submission edit, output-based retry, or new graph capture.
Requires the already uploaded probe_prefill.py for shared diagnostic helpers.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import statistics
import tempfile
import threading
import time

_spec = importlib.util.spec_from_file_location('prefill_direct_common', Path(__file__).with_name('probe_prefill.py'))
common = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(common)  # Sets offline/writable HF cache before Torch/Transformers.
torch = common.torch
sdpa_kernel, SDPBackend = common.sdpa_kernel, common.SDPBackend
MODES = ('existing', 'direct_prefill')
KEYS = ('ttft_ms', 'tpot_ms', 'prefill_tokens_per_sec')
_MISSING = object()


def restore_attribute(obj, name, prior):
    if prior is _MISSING:
        delattr(obj, name)
    else:
        setattr(obj, name, prior)


@contextmanager
def temporary_prefill(cache, enabled, stats):
    """Patch one idle lane's cache only, restoring its exact prior attribute.

The controlled graph prefill prepares [0, width) and passes arange(width) as
cache_position. StaticCache.update still performs the original indexed write.
Every nonzero-past/incomplete-prefix call retains the previous implementation.
"""
    if not enabled:
        yield
        return
    prior = cache.__dict__.get('update', _MISSING)
    original = cache.update

    def update(key_states, value_states, layer_idx, cache_kwargs=None):
        if (cache.past_length == 0 and key_states.shape[-2] == cache.visible_length
                and value_states.shape[-2] == cache.visible_length):
            cache.storage.update(key_states, value_states, layer_idx, cache_kwargs)
            stats['direct_calls'] += 1
            return key_states, value_states
        stats['fallback_calls'] += 1
        return original(key_states, value_states, layer_idx, cache_kwargs)

    cache.update = update
    try:
        yield
    finally:
        restore_attribute(cache, 'update', prior)


@contextmanager
def generation_mode(pool, mode):
    if mode not in MODES:
        raise ValueError('Unknown generation mode')
    stats = [dict(direct_calls=0, fallback_calls=0) for _ in pool.lanes]
    if mode == 'existing':
        yield stats
        return
    prior = pool.__dict__.get('_worker', _MISSING)
    original = pool._worker

    def worker(lane_index, indexed, count):
        lane = pool.lanes[lane_index]
        if threading.get_ident() != lane.capture_thread_id:
            raise RuntimeError('Candidate moved away from its retained capture thread')
        with temporary_prefill(lane.graph.cache, True, stats[lane_index]):
            return original(lane_index, indexed, count)

    # The single driver invokes APIs sequentially. Do not hold this nonreentrant
    # API lock over yield: the real generate call acquires it itself. Its wait()
    # drains all workers before return/error, so restoration is never premature.
    with pool._lock:
        if pool._closed:
            raise RuntimeError('Graph lane pool is closed')
        pool._worker = worker
    try:
        yield stats
    finally:
        with pool._lock:
            restore_attribute(pool, '_worker', prior)


def generate(runner, mode, prompts, count=128, batch=False):
    with generation_mode(runner.prefix_graph_pool, mode) as stats:
        rows = runner.generate_batch(prompts, count) if batch else [runner.generate(p, count) for p in prompts]
    return rows, sum(s['direct_calls'] for s in stats)


def prefill_rows(module, runner, encoded, mode):
    if mode not in MODES:
        raise ValueError('Unknown prefill mode')
    pool = runner.prefix_graph_pool

    def work():
        lane = pool.lanes[0]
        if threading.get_ident() != lane.capture_thread_id:
            raise RuntimeError('Prefill moved away from its retained capture thread')
        stats = dict(direct_calls=0, fallback_calls=0)
        with pool._lane_context(lane), temporary_prefill(lane.graph.cache, mode == 'direct_prefill', stats):
            rows = [common.prefill(module, lane.graph, ids, 'exact_prefix', include_cache=True) for ids in encoded]
        if mode == 'direct_prefill' and stats['direct_calls'] != len(encoded) * runner.model.config.num_hidden_layers:
            raise ValueError('Prefill candidate did not cover every input/layer')
        return rows

    with pool._lock, sdpa_kernel(SDPBackend.MATH):
        if pool._closed:
            raise RuntimeError('Graph lane pool is closed')
        return pool.executors[0].submit(work).result()


def check_tokens(expected, rows, label, report, prompts, runner, count):
    check = dict(label=label, requests=len(expected), status='PASS')
    report.setdefault('checks', []).append(check)
    failure = None
    if len(rows) != len(expected) or len(prompts) != len(expected):
        failure = dict(reason='request count differs', actual_requests=len(rows))
    for i, (ref, row, prompt) in enumerate(zip(expected, rows, prompts)):
        if failure:
            break
        got = row['tokens']
        if (not isinstance(got, list) or any(type(t) is not int for t in got)
                or not 0 < len(got) <= count or not isinstance(row['text'], str)
                or row['prompt_len'] != len(runner.tokenizer(prompt)['input_ids'])
                or any(not math.isfinite(row[k]) or row[k] <= 0 for k in ('ttft_s', 'total_s'))
                or row['total_s'] < row['ttft_s']):
            failure = dict(reason='invalid generation result', request=i)
        elif ref != got:
            first = next((j for j, (x, y) in enumerate(zip(ref, got)) if x != y), min(len(ref), len(got)))
            failure = dict(reason='output differs', request=i, first_difference=first,
                           expected_length=len(ref), actual_length=len(got),
                           expected=ref[max(0, first - 2):first + 3], actual=got[max(0, first - 2):first + 3])
    if failure:
        check.update(status='FAIL', first_difference=failure)
    print('DIRECT_PREFILL_CHECK ' + json.dumps(check), flush=True)
    if failure:
        raise ValueError(f'Mismatch at {label}; performance tests skipped/stopped')


def buffer_identity(pool):
    return [dict(buffers=[t.data_ptr() for t in lane.graph.cache.storage.key_cache
                         + lane.graph.cache.storage.value_cache + [lane.graph.token, lane.graph.position]],
                 graphs={pos: id(graph) for pos, graph in lane.graph.graphs.items()},
                 capture_thread_id=lane.capture_thread_id) for lane in pool.lanes]


def experiment(module, runner, a, refs, b, report, metrics):
    pool = runner.prefix_graph_pool
    if pool is None or len(pool.lanes) != 2 or pool.clear_kv or runner.semantics != 'legacy_baseline':
        raise ValueError('Expected the current two-lane metadata-only legacy runner')
    if not a or len(a) != len(refs) or not b:
        raise ValueError('Missing/misaligned A reference or B inputs')
    encoded = runner.tokenizer(a + b, padding=False)['input_ids']
    if any(not pool.lanes[0].graph.supports(ids, 128) for ids in encoded):
        raise ValueError('All measured A/B inputs must fit the existing 128-token graph path')
    before = buffer_identity(pool)
    report['stage'] = 'prefill_prediction_and_effective_cache_validation'
    old = prefill_rows(module, runner, encoded, 'existing')
    new = prefill_rows(module, runner, encoded, 'direct_prefill')
    common.compare_rows(old, new, 'A+B direct prefill prediction and all valid KV vs existing', report)
    del old, new
    report['stage'] = 'full_128_token_and_mixed_output_gates'
    for batch in (False, True):
        rows, calls = generate(runner, 'direct_prefill', a, batch=batch)
        check_tokens(refs, rows, f'A direct {"batch" if batch else "single"}/reference', report, a, runner, 128)
        report.setdefault('coverage', []).append(dict(label=f'A batch={batch}', direct_calls=calls))
    rows, _ = generate(runner, 'existing', b)
    b_ref = [r['tokens'] for r in rows]
    check_tokens(b_ref, rows, 'B existing singleton live control', report, b, runner, 128)
    for batch in (False, True):
        rows, calls = generate(runner, 'direct_prefill', b, batch=batch)
        check_tokens(b_ref, rows, f'B direct {"batch" if batch else "single"}/existing', report, b, runner, 128)
        report['coverage'].append(dict(label=f'B batch={batch}', direct_calls=calls))
    mixed = [a[0], b[0], a[-1], b[-1], a[0]]
    for count in (1, 3, 16):
        old, _ = generate(runner, 'existing', mixed, count)
        new, calls = generate(runner, 'direct_prefill', mixed, count, batch=True)
        check_tokens([r['tokens'] for r in old], new, f'mixed/repeated {count} tokens', report, mixed, runner, count)
        report['coverage'].append(dict(label=f'mixed {count}', direct_calls=calls))
    expected_calls = runner.model.config.num_hidden_layers
    if any(c['direct_calls'] != expected_calls * (len(mixed) if c['label'].startswith('mixed')
                                                  else len(a) if c['label'].startswith('A') else len(b))
           for c in report['coverage']):
        raise ValueError('Candidate prefill branch coverage is incomplete')
    common.snapshot('after_output_gates_and_warmup', report, runner)
    report['stage'] = 'same_runner_three_paired_full_128_token_sequential_timings'
    report['measurements'] = []
    for trial in range(3):
        order = MODES if trial != 1 else MODES[::-1]
        for mode in order:
            rows, calls = generate(runner, mode, b)
            check_tokens(b_ref, rows, f'timing {trial + 1} {mode}', report, b, runner, 128)
            if mode == 'direct_prefill' and calls != len(b) * expected_calls:
                raise ValueError('Measured candidate did not cover every B input/layer')
            stats = metrics.compute_sequential_metrics(rows)
            row = dict(trial=trial + 1, mode=mode, requests=len(rows), direct_calls=calls,
                       output_tokens=sum(len(r['tokens']) for r in rows), **stats,
                       per_request=[dict(prompt_len=r['prompt_len'], output_tokens=len(r['tokens']),
                                         ttft_s=r['ttft_s'], total_s=r['total_s']) for r in rows])
            report['measurements'].append(row)
            print('DIRECT_PREFILL_MEASUREMENT ' + json.dumps(row), flush=True)
            common.snapshot(f'after_trial_{trial + 1}_{mode}', report, runner)
    if before != buffer_identity(pool):
        raise RuntimeError('Captured graph/buffer/thread identity changed during experiment')
    report['buffer_identity_unchanged'] = True
    report['medians'] = {mode: {k: statistics.median(r[k] for r in report['measurements'] if r['mode'] == mode)
                                for k in KEYS} for mode in MODES}
    report['paired_differences'] = [dict(trial=i, **{
        k: next(r[k] for r in report['measurements'] if r['trial'] == i and r['mode'] == 'direct_prefill')
           - next(r[k] for r in report['measurements'] if r['trial'] == i and r['mode'] == 'existing')
        for k in KEYS}) for i in range(1, 4)]
    report['status'] = 'DIRECT_PREFILL_PROBE_PASS_NOT_OFFICIAL_SCORE'
    print('DIRECT_PREFILL_MEDIANS ' + json.dumps(report['medians']), flush=True)
    print('DIRECT_PREFILL_PAIRED_DIFFERENCES ' + json.dumps(report['paired_differences']), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--code-root', default=str(Path(__file__).resolve().parent.parent))
    root = Path(parser.parse_args().code_root).resolve()
    (root / 'logs').mkdir(exist_ok=True)
    out_dir = Path(tempfile.mkdtemp(prefix='prefill-direct-', dir=root / 'logs'))
    print(f'Experiment directory: {out_dir}', flush=True)
    report = dict(status='FAIL', stage='prepare',
                  scope='One prefill K/V return candidate; unchanged existing two-lane runner/decode graphs',
                  timing_scope='Complete B sequential generate, 128 tokens, original TTFT/TPOT/Prefill formulas; no Decode/C score',
                  correctness_scope='A single/batch reference; B single/batch existing control; mixed and all-layer valid KV',
                  interpretation='PASS means validation/timing completed, not a performance win or official acceptance',
                  resource_scope='Boundary snapshots do not establish full-interval exclusive device access')
    runner, code = None, 2
    try:
        paths = [Path(__file__).resolve(), Path(__file__).with_name('probe_prefill.py'),
                 root / 'submission/submission.py', root / 'eval/metrics.py',
                 root / 'data/dataset_A_correctness.jsonl', root / 'data/dataset_A_reference.json',
                 root / 'data/dataset_B_throughput.jsonl']
        report['sha256'] = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
        print('DIRECT_PREFILL_SOURCE_HASHES ' + json.dumps(report['sha256']), flush=True)
        user = os.environ.get('USER', 'student')
        for key, path in dict(HF_HOME=f'/tmp/hf_cache_{user}', XDG_CACHE_HOME=f'/tmp/xdg_cache_{user}',
                              XDG_CONFIG_HOME=f'/tmp/xdg_config_{user}', MIOPEN_USER_DB_PATH=f'/tmp/miopen_{user}').items():
            os.environ.setdefault(key, path)
            Path(os.environ[key]).mkdir(parents=True, exist_ok=True)
        os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', TOKEN_SEMANTICS='legacy_baseline',
                          PREFIX_GRAPH='1', PREFIX_GRAPH_LANES='2', PREFIX_GRAPH_CAPACITY='192', PREFIX_CLEAR_KV='0')
        report['configuration'] = {k: os.environ[k] for k in ('TOKEN_SEMANTICS', 'PREFIX_GRAPH',
                                  'PREFIX_GRAPH_LANES', 'PREFIX_GRAPH_CAPACITY', 'PREFIX_CLEAR_KV')}
        common.idle_check(report)
        module = common.load_module('direct_prefill_submission', root / 'submission/submission.py')
        metrics = common.load_module('direct_prefill_metrics', root / 'eval/metrics.py')
        report['stage'] = 'existing_two_lane_runner_initialization'
        runner = module.create_runner(str(root / 'models/Qwen2.5-1.5B-Instruct'))
        report['graph_setup'] = runner.prefix_graph_pool.setup
        report['environment'] = dict(torch=torch.__version__, transformers=common.transformers.__version__,
                                     hip=torch.version.hip, device=torch.cuda.get_device_name(0),
                                     cpu_threads=torch.get_num_threads(), cpu_interop_threads=torch.get_num_interop_threads())
        print('DIRECT_PREFILL_ENVIRONMENT ' + json.dumps(report['environment']), flush=True)
        common.snapshot('after_runner_initialization', report, runner)
        a = [json.loads(line)['prompt'] for line in paths[-3].read_text().splitlines() if line.strip()]
        refs = json.loads(paths[-2].read_text())['tokens']
        b = [json.loads(line)['prompt'] for line in paths[-1].read_text().splitlines() if line.strip()]
        report['actual_requests'] = dict(A=len(a), B=len(b))
        experiment(module, runner, a, refs, b, report, metrics)
        if any(hashlib.sha256(Path(p).read_bytes()).hexdigest() != h for p, h in report['sha256'].items()):
            raise RuntimeError('Source or data changed during experiment')
        code = 0
    except (Exception, KeyboardInterrupt) as exc:
        report.update(status='FAIL', error=f'{type(exc).__name__}: {exc}')
        print('DIRECT_PREFILL_ERROR ' + report['error'], flush=True)
    finally:
        if runner is not None and runner.prefix_graph_pool is not None:
            try:
                runner.prefix_graph_pool.close()
            except (Exception, KeyboardInterrupt) as exc:
                report.update(status='FAIL', cleanup_error=f'{type(exc).__name__}: {exc}')
                code = 2
                print('DIRECT_PREFILL_CLEANUP_ERROR ' + report['cleanup_error'], flush=True)
        with (out_dir / 'summary.json').open('x', encoding='utf-8') as handle:
            json.dump(report, handle, ensure_ascii=False, indent=2)
        print('DIRECT_PREFILL_STATUS ' + report['status'] + '; stage=' + report['stage'], flush=True)
        print(f'Experiment summary: {out_dir / "summary.json"}', flush=True)
    return code


if __name__ == '__main__':
    raise SystemExit(main())
