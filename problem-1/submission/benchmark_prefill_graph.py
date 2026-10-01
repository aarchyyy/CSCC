"""Four-metric B comparison using the already verified prefill Graph candidate.

Requires --evidence pointing to the complete prior prefill Graph summary.json.
Reuse its identical-version A/KV/mixed/edge/C gates; this run measures only B10
and does not claim a new A or C acceptance, a performance win, or official score.
The frozen main and probe are never edited. Both modes keep both banks resident.
"""
from __future__ import annotations

import argparse
from contextlib import redirect_stdout
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import statistics
import tempfile
import time


MODES = ('existing', 'prefill_graph')
KEYS = ('ttft_ms', 'tpot_ms', 'prefill_tokens_per_sec', 'decode_tokens_per_sec')
EXPECTED_CONFIGURATION = dict(TOKEN_SEMANTICS='legacy_baseline', PREFIX_GRAPH='1',
                              PREFIX_GRAPH_LANES='2', PREFIX_GRAPH_CAPACITY='192', PREFIX_CLEAR_KV='0')
EXPECTED_ENVIRONMENT = dict(torch='2.4.1', transformers='4.46.3', hip='6.1.25065',
                            device='Z200SM_80', cpu_threads=32, cpu_interop_threads=32)
EXPECTED_HASHES = {
    'probe_prefill_graph.py': '0ea7151a5b8dc8d11ab9a6d35bf79fc15e4643eeb23c77b79ae41ad0e184edf5',
    'probe_prefill_direct.py': 'aee8ccea9be454e4b1bbd94e08bd3106cdd791b4ecf88dcd3340f9c8cb02983e',
    'probe_prefill.py': 'a9e6f704551f95bce07af23b5ba2f6075b9ad31bae9a87eee27f356dd56c08d7',
    'submission.py': 'e9cb3022713565de928a9f96f86275f85c01ba815bdcdcd837f4ef1fcae78edb',
    'metrics.py': '93553c5cd383e3d6cfe8d01247ec44eecb2ca6fceef834dbad7a0e263487d7f9',
    'dataset_A_correctness.jsonl': '462a47891418dc9aa03e7248c05ef32ba99b7502599e9dceeb7c5f44ce923a80',
    'dataset_A_reference.json': '07a3eab380ee4f31ac9ea7e4acc10b29f7bb552fe9da71950ee83c4fba535088',
    'dataset_B_throughput.jsonl': 'c84238385a39605c7085b241b44fe76e26c3fec4dd64e2e885fb0006c5f17b86',
    'dataset_C_longcontext.jsonl': '059dbd2a65cc614bba311adf6b3b20ccb792ec347c00bde8c50e65671d7613af',
}
EXPECTED_CHECKS = {
    'A+B prefill Graph prediction and all valid KV vs existing': 20,
    'A prefill Graph single/reference': 10,
    'A prefill Graph batch/reference': 10,
    'B existing singleton live control': 10,
    'B prefill Graph single/existing': 10,
    'B prefill Graph batch/existing': 10,
    'mixed/repeated 1 tokens': 5,
    'mixed/repeated 3 tokens': 5,
    'mixed/repeated 16 tokens': 5,
    'encoded lengths 1/64/65, 16-token graph/fallback': 3,
    'timing 1 existing': 10,
    'timing 1 prefill_graph': 10,
    'timing 2 prefill_graph': 10,
    'timing 2 existing': 10,
    'timing 3 existing': 10,
    'timing 3 prefill_graph': 10,
}
_MISSING = object()


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def source_paths(root):
    return [root / 'submission' / name for name in ('probe_prefill_graph.py', 'probe_prefill_direct.py',
            'probe_prefill.py', 'submission.py')] + [root / 'eval/metrics.py'] + [root / 'data' / name for name in
            ('dataset_A_correctness.jsonl', 'dataset_A_reference.json',
             'dataset_B_throughput.jsonl', 'dataset_C_longcontext.jsonl')]


def named_hashes(hashes):
    if not isinstance(hashes, dict) or len(hashes) != len(EXPECTED_HASHES):
        raise ValueError('Expected exactly nine frozen source/data hashes')
    named = {}
    for path, value in hashes.items():
        name = Path(path).name
        if name in named:
            raise ValueError('Duplicate source/data basename in evidence')
        named[name] = value
    if named != EXPECTED_HASHES:
        raise ValueError('Frozen source/data versions differ from the verified candidate')
    return named


def validate_environment(evidence_environment, current_environment):
    if evidence_environment != EXPECTED_ENVIRONMENT or current_environment != evidence_environment:
        raise ValueError('Torch/Transformers/HIP/device/CPU-thread environment differs from the complete gate evidence')


def validate_evidence(evidence, current_hashes, actual_requests):
    """Pure validation; reject incomplete or different-version gates pre-model."""
    if not isinstance(evidence, dict):
        raise ValueError('Gate evidence must be the complete JSON object')
    if (evidence.get('status') != 'PREFILL_GRAPH_PROBE_PASS_NOT_OFFICIAL_SCORE'
            or evidence.get('stage') != 'three_paired_B_128_token_sequential_timings'
            or evidence.get('decode_identity_unchanged') is not True):
        raise ValueError('Prior complete prefill Graph gates did not finish successfully')
    if evidence.get('configuration') != EXPECTED_CONFIGURATION:
        raise ValueError('Prior graph configuration differs')
    if actual_requests != dict(A=10, B=10, C=3) or evidence.get('actual_requests') != actual_requests:
        raise ValueError('Expected the same available A10/B10/C3 data')
    if named_hashes(evidence.get('sha256')) != named_hashes(current_hashes):
        raise ValueError('Gate evidence source/data hashes differ')
    validate_environment(evidence.get('environment'), EXPECTED_ENVIRONMENT)
    checks = evidence.get('checks')
    if not isinstance(checks, list) or len(checks) != len(EXPECTED_CHECKS):
        raise ValueError('Expected all sixteen prior gate/timing checks')
    labels = {}
    for check in checks:
        if (not isinstance(check, dict) or check.get('label') in labels
                or check.get('status') != 'PASS' or 'first_difference' in check):
            raise ValueError('Missing, duplicate, or failed prior output/KV check')
        labels[check.get('label')] = check.get('requests')
    if labels != EXPECTED_CHECKS:
        raise ValueError('Prior gate labels/request counts differ')
    context = evidence.get('long_context', {})
    if (context.get('requests') != 3 or context.get('output_limit') != 256
            or context.get('graph_prefill_calls') != 0 or context.get('kv_cache_oom') is not False
            or context.get('output_tokens') != [256, 256, 256]):
        raise ValueError('Prior resident-bank C3 x 256 memory gate is incomplete')
    setup = evidence.get('decode_setup', {})
    owners = setup.get('capture_thread_ids', [])
    banks = evidence.get('prefill_lane_setup', [])
    if (setup.get('lanes') != 2 or setup.get('shapes_per_lane') != 191
            or len(owners) != 2 or len(set(owners)) != 2 or len(banks) != 2):
        raise ValueError('Prior retained two-lane decode/prefill setup is incomplete')
    for bank, owner in zip(banks, owners):
        if (bank.get('shapes') != 64 or bank.get('generic_width_min') != 1
                or bank.get('generic_width_max') != 64 or bank.get('capture_thread_id') != owner):
            raise ValueError('Prior generic 1..64 bank owner/coverage differs')
    measurements = evidence.get('measurements', [])
    expected_order = [(1, 'existing'), (1, 'prefill_graph'), (2, 'prefill_graph'),
                      (2, 'existing'), (3, 'existing'), (3, 'prefill_graph')]
    if (not isinstance(measurements, list) or len(measurements) != 6
            or [(m.get('trial'), m.get('mode')) for m in measurements] != expected_order):
        raise ValueError('Prior three-pair measurements are incomplete')
    for row in measurements:
        if (row.get('requests') != 10 or row.get('output_tokens') != 1280
                or row.get('graph_prefill_calls') != (10 if row['mode'] == 'prefill_graph' else 0)
                or len(row.get('per_request', [])) != 10
                or any(r.get('output_tokens') != 128 for r in row['per_request'])):
            raise ValueError('Prior measured B128 output/coverage evidence is incomplete')
    return evidence


def read_evidence(path, current_hashes, actual_requests):
    raw = Path(path).read_bytes()
    evidence = validate_evidence(json.loads(raw), current_hashes, actual_requests)
    return evidence, hashlib.sha256(raw).hexdigest()


def count_calls(banks):
    return ([bank.graph_calls for bank in banks], [bank.fallback_calls for bank in banks])


def print_resource(row):
    keys = ('label', 'utc_time', 'device_use_percent', 'used_vram_mib', 'device_free_bytes',
            'allocated_bytes', 'reserved_bytes', 'error')
    print('PREFILL_SCORE_RESOURCE ' + json.dumps({k: row[k] for k in keys if k in row}), flush=True)


def snapshot(common, label, report, runner):
    # The full SMI output is already saved by common.snapshot in report. Keep
    # the terminal compact; every snapshot occurs outside measured API calls.
    with redirect_stdout(io.StringIO()):
        row = common.snapshot(label, report, runner)
    print_resource(row if isinstance(row, dict) else dict(label=label))


def call_delta(before, after):
    return dict(per_lane_graph_calls=[b - a for a, b in zip(before[0], after[0])],
                graph_prefill_calls=sum(after[0]) - sum(before[0]),
                fallback_prefill_calls=sum(after[1]) - sum(before[1]))


def check_paths(stats, requests, lanes):
    expected = dict(requests=requests, replayed=0, prefill_replays=0, decode_replays=0,
                    graph_requests=requests, dynamic_single_requests=0, graph_lanes=lanes)
    if not isinstance(stats, dict) or any(type(stats.get(k)) is not int or stats[k] != v
                                         for k, v in expected.items()):
        raise ValueError(f'Unexpected graph/dynamic/replay routing: {stats}')


def check_coverage(delta, mode, batch):
    expected = ([5, 5] if batch else [10, 0]) if mode == 'prefill_graph' else [0, 0]
    if (delta['per_lane_graph_calls'] != expected or delta['graph_prefill_calls'] != sum(expected)
            or delta['fallback_prefill_calls'] != 0):
        raise ValueError(f'Unexpected {mode} prefill coverage: {delta}')


def check_output(runner, prompts, rows, control, label, report):
    check = dict(label=label, requests=len(prompts), status='FAIL')
    report.setdefault('checks', []).append(check)
    if len(rows) != len(prompts) or (control is not None and len(control) != len(prompts)):
        raise ValueError(f'{label}: request count differs')
    encoded = runner.tokenizer(prompts, padding=False)['input_ids']
    for i, (row, ids) in enumerate(zip(rows, encoded)):
        tokens = row.get('tokens')
        if (not isinstance(tokens, list) or len(tokens) != 128 or any(type(t) is not int for t in tokens)
                or type(row.get('prompt_len')) is not int or row['prompt_len'] != len(ids)
                or not isinstance(row.get('text'), str)
                or row['text'] != runner.tokenizer.decode(tokens, skip_special_tokens=True)
                or any(type(row.get(k)) not in (int, float) or not math.isfinite(row[k]) or row[k] <= 0
                       for k in ('ttft_s', 'total_s')) or row['total_s'] < row['ttft_s']):
            check['request'] = i
            raise ValueError(f'{label}: invalid token/text/length/timing result at request {i}')
        if control is not None and any(row[k] != control[i][k] for k in ('tokens', 'text', 'prompt_len')):
            ref = control[i]['tokens']
            check['first_difference'] = dict(request=i, expected_length=len(ref), actual_length=len(tokens),
                token_index=next((j for j, (a, b) in enumerate(zip(ref, tokens)) if a != b), min(len(ref), len(tokens))))
            raise ValueError(f'{label}: output differs from this run\'s first existing singleton control')
    check['status'] = 'PASS'
    print('PREFILL_SCORE_OUTPUT_CHECK ' + json.dumps(check), flush=True)


def drain_workers(pool, report):
    # On interruption, keep the temporary methods installed until all already
    # queued lane work ends. Empty sentinels perform no model/device operation.
    with pool._lock:
        futures = [executor.submit(lambda: None) for executor in pool.executors]
        for future in futures:
            future.result()
    report['workers_drained_before_mode_restore_after_error'] = True


def experiment(probe, runner, banks, b, report, metrics, clock=time.perf_counter):
    pool = runner.prefix_graph_pool
    if (pool is None or len(pool.lanes) != 2 or len(banks) != 2 or pool.clear_kv
            or runner.semantics != 'legacy_baseline' or len(b) != 10):
        raise ValueError('Expected the frozen two-lane legacy B10 experiment')
    encoded = runner.tokenizer(b, padding=False)['input_ids']
    if any(not pool.lanes[0].graph.supports(ids, 128) or not 1 <= len(ids) <= 64 for ids in encoded):
        raise ValueError('B128 inputs must fit the generic prefill/decode graph paths')
    before_identity = probe.helpers.buffer_identity(pool)
    prior_methods = [lane.graph.__dict__.get('generate_encoded', _MISSING) for lane in pool.lanes]
    report.update(stage='three_paired_B_sequential_and_batch_timings', measurements=[],
                  no_additional_request_warmup=True, B_prompt_lengths=[len(ids) for ids in encoded],
                  mode_flow='Install mode; B10 singleton calls with per-request progress; output/path checks; '
                            'B10 public batch API timed; output/path checks; restore mode; resource snapshot')
    control, previous_mode, previous_end = None, None, None
    for trial in range(1, 4):
        for mode in (MODES if trial != 2 else MODES[::-1]):
            began = clock()
            print(f'PREFILL_SCORE_GROUP_BEGIN trial={trial}; mode={mode}; previous={previous_mode}; '
                  'B10 singleton128 then B10 batch128; no extra request warmup', flush=True)
            measurement = dict(trial=trial, mode=mode, previous_mode=previous_mode, requests=10,
                               driver_gap_since_previous_group_s=None if previous_end is None else began - previous_end)
            with probe.generation_mode(pool, banks, mode):
                try:
                    seq_before = count_calls(banks)
                    seq_start = clock()
                    rows, path_stats = [], []
                    for i, prompt in enumerate(b):
                        rows.append(runner.generate(prompt, 128))
                        seq_end = clock()
                        path_stats.append(dict(runner.last_batch_stats))
                        print(f'PREFILL_SCORE_SEQ_PROGRESS trial={trial}; mode={mode}; '
                              f'{i + 1}/10; elapsed_s={seq_end - seq_start:.1f}', flush=True)
                    seq_delta = call_delta(seq_before, count_calls(banks))
                    check_coverage(seq_delta, mode, batch=False)
                    for stats in path_stats:
                        check_paths(stats, 1, 1)
                    check_output(runner, b, rows, control, f'trial {trial} {mode} singleton/live B control', report)
                    if control is None:
                        if trial != 1 or mode != 'existing':
                            raise RuntimeError('First measurement must establish the existing singleton B control')
                        control = [dict(tokens=list(r['tokens']), text=r['text'], prompt_len=r['prompt_len']) for r in rows]
                        report['live_B_control'] = dict(trial=trial, mode=mode, phase='singleton', rows=control)
                    measurement.update(metrics.compute_sequential_metrics(rows),
                                       output_tokens=sum(len(r['tokens']) for r in rows))
                    measurement['sequential'] = dict(wall_s=seq_end - seq_start, **seq_delta,
                        per_request=[dict(prompt_len=r['prompt_len'], output_tokens=len(r['tokens']),
                                          ttft_s=r['ttft_s'], total_s=r['total_s']) for r in rows],
                        per_request_path_stats=path_stats,
                        wall_scope='Diagnostic only; includes between-request progress, not used for three sequential formulas')
                    print(f'PREFILL_SCORE_BATCH_BEGIN trial={trial}; mode={mode}; requests=10; '
                          '128 tokens; approximately 25-35s without intermediate output', flush=True)
                    batch_before = count_calls(banks)
                    batch_start = clock()
                    batch_rows = runner.generate_batch(b, 128)
                    batch_wall = clock() - batch_start
                    # All checks, counters, prints and mode restore follow the
                    # wall endpoint. No extra sync or heartbeat enters the API.
                    batch_stats = dict(runner.last_batch_stats)
                    batch_delta = call_delta(batch_before, count_calls(banks))
                    if not math.isfinite(batch_wall) or batch_wall <= 0:
                        raise ValueError('Nonpositive/nonfinite external batch wall time')
                    check_coverage(batch_delta, mode, batch=True)
                    check_paths(batch_stats, 10, 2)
                    check_output(runner, b, batch_rows, control, f'trial {trial} {mode} batch/live B control', report)
                    measurement['batch'] = dict(wall_s=batch_wall, output_tokens=sum(len(r['tokens']) for r in batch_rows),
                                                **batch_delta, path_stats=batch_stats,
                                                wall_scope='Only runner.generate_batch(B10, 128); includes tokenizer/dispatch/results')
                    measurement['decode_tokens_per_sec'] = metrics.compute_batch_throughput(batch_rows, batch_wall)
                except BaseException:
                    drain_workers(pool, report)
                    raise
            if any(lane.graph.__dict__.get('generate_encoded', _MISSING) is not value
                   for lane, value in zip(pool.lanes, prior_methods)):
                raise RuntimeError('Temporary generation methods did not restore exactly')
            report['measurements'].append(measurement)
            print('PREFILL_SCORE_MEASUREMENT ' + json.dumps(measurement), flush=True)
            snapshot(probe.common, f'after_trial_{trial}_{mode}_singleton_and_batch', report, runner)
            previous_mode, previous_end = mode, clock()
    if before_identity != probe.helpers.buffer_identity(pool):
        raise RuntimeError('Existing decode graph/buffer/owner identity changed')
    report['decode_identity_unchanged'] = report['generation_methods_restored'] = True
    report['medians'] = {mode: {key: statistics.median(r[key] for r in report['measurements'] if r['mode'] == mode)
                              for key in KEYS} for mode in MODES}
    report['paired_differences'] = [dict(trial=trial, direction='prefill_graph minus existing', **{
        key: next(r[key] for r in report['measurements'] if r['trial'] == trial and r['mode'] == 'prefill_graph')
           - next(r[key] for r in report['measurements'] if r['trial'] == trial and r['mode'] == 'existing')
        for key in KEYS}) for trial in range(1, 4)]
    report['status'] = 'PREFILL_SCORE_COMPARISON_PASS_NOT_WIN_OR_OFFICIAL_SCORE'
    print('PREFILL_SCORE_MEDIANS ' + json.dumps(report['medians']), flush=True)
    print('PREFILL_SCORE_PAIRED_DIFFERENCES ' + json.dumps(report['paired_differences']), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--code-root', default=str(Path(__file__).resolve().parent.parent))
    parser.add_argument('--evidence', required=True, help='Complete prior prefill-graph summary.json, with sixteen PASS checks')
    args = parser.parse_args()
    root, evidence_path = Path(args.code_root).resolve(), Path(args.evidence).resolve()
    (root / 'logs').mkdir(exist_ok=True)
    out_dir = Path(tempfile.mkdtemp(prefix='prefill-score-', dir=root / 'logs'))
    print(f'Experiment directory: {out_dir}', flush=True)
    report = dict(status='FAIL', stage='verify_complete_prior_evidence_before_model',
                  scope='B10 x 128; three paired singleton+batch groups; both generic prefill banks resident in both modes',
                  timing_scope='Original metrics.py formulas; batch external wall contains only the public API call',
                  interpretation='PASS means output gates and four-metric comparison finished; not a win or official score',
                  resource_scope='Boundary resources only; no full-interval exclusivity proof',
                  current_A_validation=False, current_C_memory_validation=False, fresh_C_run=False,
                  reused_gate_scope='Prior identical-version A/KV/mixed/edge/C memory gates; no new A or C execution')
    runner, banks, code, watched = None, [], 2, {}
    try:
        paths = source_paths(root)
        current_hashes = {str(path): digest(path) for path in paths}
        named_hashes(current_hashes)
        watched = {**current_hashes, str(Path(__file__).resolve()): digest(__file__)}
        report['sha256'] = watched
        prompts = {}
        for key, name in (('A', 'dataset_A_correctness.jsonl'), ('B', 'dataset_B_throughput.jsonl'),
                          ('C', 'dataset_C_longcontext.jsonl')):
            prompts[key] = [json.loads(line)['prompt'] for line in (root / 'data' / name).read_text().splitlines() if line.strip()]
            if any(not isinstance(p, str) or not p for p in prompts[key]):
                raise ValueError('Missing/non-string prompt in frozen data')
        actual_requests = {key: len(value) for key, value in prompts.items()}
        evidence, evidence_sha = read_evidence(evidence_path, current_hashes, actual_requests)
        watched[str(evidence_path)] = evidence_sha
        report['actual_requests'] = actual_requests
        report['configuration'] = dict(EXPECTED_CONFIGURATION)
        report['reused_evidence'] = dict(path=str(evidence_path), sha256=evidence_sha, status=evidence['status'],
            environment=evidence['environment'], configuration=evidence['configuration'], source_data_sha256=evidence['sha256'],
            checks=evidence['checks'], long_context=evidence['long_context'], decode_identity_unchanged=True,
            C_scope='Previous C3 x 256 resident-bank memory PASS reused; no new C generation or memory acceptance in this run')
        print('PREFILL_SCORE_EVIDENCE_VERIFIED ' + json.dumps(dict(path=str(evidence_path), sha256=evidence_sha,
              checks=16, previous_C_requests=3, previous_C_output_limit=256, source_data_hashes=9)), flush=True)
        user = os.environ.get('USER', 'student')
        for key, path in dict(HF_HOME=f'/tmp/hf_cache_{user}', XDG_CACHE_HOME=f'/tmp/xdg_cache_{user}',
                              XDG_CONFIG_HOME=f'/tmp/xdg_config_{user}', MIOPEN_USER_DB_PATH=f'/tmp/miopen_{user}').items():
            os.environ.setdefault(key, path)
            Path(os.environ[key]).mkdir(parents=True, exist_ok=True)
        os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', **EXPECTED_CONFIGURATION)
        spec = importlib.util.spec_from_file_location('verified_prefill_graph_for_score', root / 'submission/probe_prefill_graph.py')
        probe = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(probe)
        common, torch = probe.common, probe.torch
        prior_resources = len(report.get('resource_snapshots', []))
        try:
            with redirect_stdout(io.StringIO()):
                common.idle_check(report)
        finally:
            for row in report.get('resource_snapshots', [])[prior_resources:]:
                print_resource(row)
        environment = dict(torch=torch.__version__, transformers=common.transformers.__version__, hip=torch.version.hip,
                           device=torch.cuda.get_device_name(0), cpu_threads=torch.get_num_threads(),
                           cpu_interop_threads=torch.get_num_interop_threads())
        validate_environment(evidence['environment'], environment)
        report['environment'] = environment
        print('PREFILL_SCORE_ENVIRONMENT ' + json.dumps(environment), flush=True)
        module = common.load_module('frozen_prefill_score_submission', root / 'submission/submission.py')
        metrics = common.load_module('frozen_prefill_score_metrics', root / 'eval/metrics.py')
        report['stage'] = 'existing_two_lane_runner_initialization'
        runner = module.create_runner(str(root / 'models/Qwen2.5-1.5B-Instruct'))
        report['decode_setup'] = runner.prefix_graph_pool.setup
        snapshot(common, 'after_existing_decode_initialization', report, runner)
        report['stage'] = 'same_generic_prefill_banks_captured_on_retained_threads'
        banks = probe.capture_banks(runner, report)
        snapshot(common, 'after_additional_prefill_capture', report, runner)
        experiment(probe, runner, banks, prompts['B'], report, metrics)
        code = 0
    except (Exception, KeyboardInterrupt) as exc:
        report.update(status='FAIL', error=f'{type(exc).__name__}: {exc}')
        print('PREFILL_SCORE_ERROR ' + report['error'], flush=True)
    finally:
        if runner is not None:
            try:
                runner.close()
                report['runner_closed'] = True
            except (Exception, KeyboardInterrupt) as exc:
                report.update(status='FAIL', cleanup_error=f'{type(exc).__name__}: {exc}')
                code = 2
        if watched:
            try:
                changed = [path for path, value in watched.items() if digest(path) != value]
                if changed:
                    raise RuntimeError(f'Source/data/evidence changed during experiment: {changed}')
                report['source_data_evidence_hashes_unchanged'] = True
            except (Exception, KeyboardInterrupt) as exc:
                report.update(status='FAIL', integrity_error=f'{type(exc).__name__}: {exc}')
                code = 2
        with (out_dir / 'summary.json').open('x', encoding='utf-8') as handle:
            json.dump(report, handle, ensure_ascii=False, indent=2)
        print('PREFILL_SCORE_STATUS ' + report['status'] + '; stage=' + report['stage'], flush=True)
        print(f'Experiment summary: {out_dir / "summary.json"}', flush=True)
    return code


if __name__ == '__main__':
    raise SystemExit(main())
