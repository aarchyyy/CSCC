"""Development-only three-lane pool; leave the verified submission unchanged."""

import threading
import time
from concurrent.futures import ThreadPoolExecutor, wait
from types import SimpleNamespace

import torch
from torch.nn.attention import SDPBackend, sdpa_kernel

from submission import ExactPrefixGraph, ExactPrefixGraphPool


class ThreeLaneProbePool(ExactPrefixGraphPool):
    """Capture three independent lanes once; compare dispatch on two or three."""

    def __init__(self, runner, capacity, clear_kv, prefill_graph=False,
                 *, captured_lanes=3, active_lanes=2):
        if type(captured_lanes) is not int or captured_lanes != 3:
            raise ValueError('The probe captures exactly three lanes')
        self._validate_active_lanes(active_lanes)
        if type(prefill_graph) is not bool:
            raise TypeError('prefill_graph must be bool')
        if prefill_graph and (capacity != 192 or clear_kv or runner.semantics != 'legacy_baseline'):
            raise ValueError('Prefill graphs require the validated legacy capacity-192 metadata-only configuration')
        if runner.device.type != 'cuda':
            raise RuntimeError('Graph lanes require DCU')
        if any('dynamic' in getattr(m, 'rope_type', '') for m in runner.model.modules()):
            raise ValueError('Graph lanes require immutable RoPE buffers')
        self.runner, self.lanes = runner, []
        self.clear_kv = clear_kv
        self.prefill_graph, self.prefill_setup = prefill_graph, None
        self.captured_lanes, self.active_lanes = captured_lanes, active_lanes
        self.last_lane_requests = [0] * captured_lanes
        self._lock = threading.Lock()
        self._closed = False
        self.executors = [ThreadPoolExecutor(max_workers=1, thread_name_prefix=f'prefix-lane-{i}')
                          for i in range(captured_lanes)]
        runner._sync()
        started = time.perf_counter()
        try:
            # Captures must not overlap. Keep all owner threads alive so their
            # thread-local native BLAS handles are not returned to the pool.
            with sdpa_kernel(SDPBackend.MATH):
                for i, executor in enumerate(self.executors):
                    lane = executor.submit(self._initialize_lane, runner, capacity, clear_kv, i).result()
                    self.lanes.append(lane)
            if len({lane.capture_thread_id for lane in self.lanes}) != captured_lanes:
                raise RuntimeError('Graph lanes require distinct retained capture threads')
            self.setup = dict(lanes=captured_lanes, shapes_per_lane=capacity - 1,
                              setup_s=time.perf_counter() - started,
                              capture_thread_ids=[lane.capture_thread_id for lane in self.lanes],
                              lane_setup=[lane.graph.setup for lane in self.lanes])
            print(f'PREFIX GRAPH LANES INITIALIZATION: {self.setup}', flush=True)
            if prefill_graph:
                # Finish every decode bank first, then capture generic prefill
                # banks on the same retained owners, each with a private pool.
                prefill_started = time.perf_counter()
                with sdpa_kernel(SDPBackend.MATH):
                    setup = [executor.submit(self._initialize_prefill_bank, i).result()
                             for i, executor in enumerate(self.executors)]
                self.prefill_setup = dict(lanes=captured_lanes, shapes_per_lane=64,
                    setup_s=time.perf_counter() - prefill_started,
                    capture_thread_ids=[lane.capture_thread_id for lane in self.lanes], lane_setup=setup)
                print(f'PREFIX PREFILL GRAPH INITIALIZATION: {self.prefill_setup}', flush=True)
        except BaseException:
            self.close()
            raise

    @staticmethod
    def _validate_active_lanes(active_lanes):
        if type(active_lanes) is not int or active_lanes not in (2, 3):
            raise ValueError('The probe dispatches on two or three lanes')

    def set_active_lanes(self, active_lanes):
        self._validate_active_lanes(active_lanes)
        with self._lock:
            if self._closed:
                raise RuntimeError('Graph lane pool is closed')
            self.active_lanes = active_lanes

    @staticmethod
    @torch.inference_mode()
    def _initialize_lane(runner, capacity, clear_kv, lane_index):
        with torch.cuda.device(runner.device):
            stream = torch.cuda.Stream(device=runner.device)
            proxy = SimpleNamespace(model=runner.model, tokenizer=runner.tokenizer,
                                    semantics=runner.semantics, device=runner.device,
                                    _sync=stream.synchronize)
            print(f'PREFIX GRAPH LANE {lane_index + 1}/3; thread={threading.get_ident()}', flush=True)
            with torch.cuda.stream(stream):
                graph = ExactPrefixGraph(proxy, capacity, clear_kv)
                graph.capture()
            return SimpleNamespace(graph=graph, stream=stream, capture_thread_id=threading.get_ident(), prefill_bank=None)

    def generate_encoded(self, encoded, count):
        # As in the verified pool, serialize API calls; overlap only lanes
        # inside one call and keep dynamic requests after all graph work.
        with self._lock:
            if self._closed:
                raise RuntimeError('Graph lane pool is closed')
            supported, dynamic = [], []
            for index, ids in enumerate(encoded):
                target = supported if self.lanes[0].graph.supports(ids, count) else dynamic
                target.append((index, ids))
            rows = [None] * len(encoded)
            active = min(self.active_lanes, len(supported))
            self.runner.last_batch_stats.update(graph_requests=len(supported),
                                                dynamic_single_requests=len(dynamic), graph_lanes=active)
            # The backend flags are process-global; every worker must finish
            # before this outer context restores the previous settings.
            with sdpa_kernel(SDPBackend.MATH):
                futures = [self.executors[i].submit(self._worker, i, supported[i::active], count)
                           for i in range(active)]
                wait(futures)
                for future in futures:
                    for index, row in future.result():
                        rows[index] = row
                # Count on the API thread only after each graph request's
                # internal TTFT/TPOT timer has finished; include no extra sync.
                self.last_lane_requests = [len(supported[i::active]) if i < active else 0
                                           for i in range(self.captured_lanes)]
                if getattr(self, 'prefill_graph', False):
                    graphed = sum(len(ids) <= 64 for _, ids in supported)
                    self.runner.last_batch_stats.update(prefill_graph_requests=graphed,
                        prefill_eager_requests=len(supported) - graphed, prefill_dynamic_requests=len(dynamic))
                for index, ids in dynamic:
                    rows[index] = self.runner._generate_chunk([ids], count)[0]
            return rows

# Protocol below is development-only; no verified submission file is edited.
import argparse
from contextlib import contextmanager
import json
import math
import os
from pathlib import Path
import statistics
import sys
import tempfile
import traceback

import transformers
import benchmark_remote as coordinator
from submission import create_runner

MODES = ('two_lane', 'three_lane')
METRICS = coordinator.METRICS
EXPECTED_HASHES = {
    'submission.py': '027d859684cdba2de8f8987db06493953cae4fc1391c66162eb44879d0788369',
    'benchmark_remote.py': '7f57a70aaa79a8e0e8f8019ec56d4a6b3d396da287e15598f40a9ee376caf278',
    'baseline.py': '8d86893aa630de47758aad4da9e60f85737bfb891c92d0dc16ba0e265e8361a0',
    'evaluate.py': '86079230af8203c0fcc31023f4df9f292c3aa3a273d6ca8403ea0847a06c5298',
    'metrics.py': '93553c5cd383e3d6cfe8d01247ec44eecb2ca6fceef834dbad7a0e263487d7f9',
    'dataset_A_correctness.jsonl': '462a47891418dc9aa03e7248c05ef32ba99b7502599e9dceeb7c5f44ce923a80',
    'dataset_A_reference.json': '07a3eab380ee4f31ac9ea7e4acc10b29f7bb552fe9da71950ee83c4fba535088',
    'dataset_B_throughput.jsonl': 'c84238385a39605c7085b241b44fe76e26c3fec4dd64e2e885fb0006c5f17b86',
    'dataset_C_longcontext.jsonl': '059dbd2a65cc614bba311adf6b3b20ccb792ec347c00bde8c50e65671d7613af',
}


def check_rows(report, label, expected, actual):
    failures = []
    if len(expected) != len(actual):
        failures.append(dict(reason='row count', expected=len(expected), actual=len(actual)))
    for i, (want, got) in enumerate(zip(expected, actual)):
        for key in ('tokens', 'text', 'prompt_len'):
            if key not in want or key not in got or want[key] != got[key]:
                failure = dict(row=i, field=key)
                if key == 'tokens' and isinstance(want.get(key), list) and isinstance(got.get(key), list):
                    a, b = want[key], got[key]
                    pos = next((j for j, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
                    failure.update(first_difference=pos, expected_length=len(a), actual_length=len(b),
                                   expected=a[max(0, pos-2):pos+3], actual=b[max(0, pos-2):pos+3])
                failures.append(failure)
    check = dict(label=label, requests=len(expected), status='FAIL' if failures else 'PASS')
    if failures:
        check['failures'] = failures
    report.setdefault('checks', []).append(check)
    print('THREE_LANE_CHECK ' + json.dumps(check), flush=True)
    if failures:
        raise ValueError('Output mismatch at ' + label + '; later timing skipped')


def sequential_metrics(rows):
    if not rows:
        raise ValueError('Empty measurement')
    ttft = sum(r['ttft_s'] for r in rows)
    decode = sum(r['total_s']-r['ttft_s'] for r in rows)
    inputs = sum(r['prompt_len'] for r in rows)
    outputs = sum(len(r['tokens']) for r in rows)
    if (outputs <= 0 or inputs <= 0 or not all(math.isfinite(r['ttft_s']) and r['ttft_s'] > 0
        and math.isfinite(r['total_s']) and r['total_s'] >= r['ttft_s'] for r in rows)):
        raise ValueError('Invalid sequential measurements')
    return dict(ttft_ms=1000*ttft/len(rows), tpot_ms=1000*decode/outputs,
                prefill_tokens_per_sec=inputs/ttft)


def summarize_measurements(measurements):
    indexed = {}
    for row in measurements:
        key = (row['trial'], row['mode'])
        if key in indexed or row['trial'] not in (1, 2, 3) or row['mode'] not in MODES:
            raise ValueError('Duplicate or invalid measurement')
        for metric in METRICS:
            value = row['performance'][metric]
            if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
                raise ValueError('Invalid metric ' + metric)
        indexed[key] = row
    if set(indexed) != {(trial, mode) for trial in (1, 2, 3) for mode in MODES}:
        raise ValueError('All three pairs are required')
    medians = {mode: {metric: statistics.median(indexed[(i, mode)]['performance'][metric]
               for i in (1, 2, 3)) for metric in METRICS} for mode in MODES}
    pairs = [dict(trial=i, decode_gain_percent=100*(
        indexed[(i, 'three_lane')]['performance']['decode_tokens_per_sec']/
        indexed[(i, 'two_lane')]['performance']['decode_tokens_per_sec']-1)) for i in (1, 2, 3)]
    a, b = medians['two_lane'], medians['three_lane']
    gain = 100*(b['decode_tokens_per_sec']/a['decode_tokens_per_sec']-1)
    gate = dict(decode_median_gain_percent=gain, at_least_ten_percent=gain >= 10-1e-10,
                all_three_pairs_positive=all(p['decode_gain_percent'] > 0 for p in pairs),
                all_three_pairs_above_five_percent=all(p['decode_gain_percent'] >= 5-1e-10 for p in pairs),
                single_metrics_within_five_percent=(b['ttft_ms'] <= a['ttft_ms']*1.05
                    and b['tpot_ms'] <= a['tpot_ms']*1.05
                    and b['prefill_tokens_per_sec'] >= a['prefill_tokens_per_sec']*.95))
    gate['promising'] = all(gate[k] for k in ('at_least_ten_percent', 'all_three_pairs_positive',
                                           'all_three_pairs_above_five_percent',
                                           'single_metrics_within_five_percent'))
    return dict(medians=medians, pairs=pairs, gain_gate=gate,
                status=('THREE_LANE_PROBE_PROMISING_NOT_OFFICIAL_SCORE' if gate['promising']
                        else 'THREE_LANE_PROBE_CORRECT_NO_REQUIRED_GAIN'))


@contextmanager
def runner_environment(root):
    original = dict(os.environ)
    env = coordinator.common_environment(root)
    for key in coordinator.SUBMISSION_KEYS:
        env.pop(key, None)
    env.update(TOKEN_SEMANTICS='legacy_baseline', MAX_BATCH_SIZE='4', MAX_BATCH_TOKENS='4096',
               BATCH_REPLAY='1', BATCH_REPLAY_RTOL='0.002', BATCH_REPLAY_LOG='0',
               PREFIX_GRAPH='0', PREFIX_PREFILL_GRAPH='0')
    os.environ.clear()
    os.environ.update(env)
    try:
        yield
    finally:
        os.environ.clear()
        os.environ.update(original)


@contextmanager
def dynamic_only(runner):
    pool, graph = runner.prefix_graph_pool, runner.prefix_graph
    runner._sync()
    runner.prefix_graph_pool = runner.prefix_graph = None
    try:
        yield
    finally:
        try:
            runner._sync()
        finally:
            runner.prefix_graph_pool, runner.prefix_graph = pool, graph


def load_prompts(path):
    return [json.loads(line)['prompt'] for line in path.read_text().splitlines() if line.strip()]


def source_paths(root):
    return [root/p for p in ('submission/submission.py', 'submission/benchmark_remote.py',
        'baseline/baseline.py', 'eval/evaluate.py', 'eval/metrics.py',
        'data/dataset_A_correctness.jsonl', 'data/dataset_A_reference.json',
        'data/dataset_B_throughput.jsonl', 'data/dataset_C_longcontext.jsonl')]


def validate_sources_and_evidence(root, evidence_path):
    observed = coordinator.hashes(source_paths(root))
    if {Path(k).name:v for k,v in observed.items()} != EXPECTED_HASHES:
        raise ValueError('Frozen source/data differs; no model loaded')
    evidence = json.loads(evidence_path.read_text())
    if (evidence.get('status') != 'AVAILABLE_DATA_DEFAULT_THREE_RUN_PASS_NOT_OFFICIAL_RANKING'
        or {Path(k).name:v for k,v in evidence.get('sha256', {}).items()} != EXPECTED_HASHES
        or evidence.get('protocol', {}).get('submission_defaults') is not True
        or evidence.get('actual_samples') != dict(correctness=10, sequential=10, throughput=10, long_context=3)
        or len(evidence.get('runs', [])) != 3):
        raise ValueError('Complete verified default three-run evidence is required')
    for row in evidence['runs']:
        if (row.get('status') != 'PASS' or row.get('returncode') != 0
            or row.get('result', {}).get('correctness', {}).get('match_rate') != 1
            or row.get('result', {}).get('kv_cache_oom') is not False
            or any(row.get('configuration', {}).get(k, 'missing') is not None
                   for k in coordinator.SUBMISSION_KEYS)):
            raise ValueError('Incomplete default evidence')
    observed.update(coordinator.hashes([evidence_path, Path(__file__)]))
    return observed


def resource_record(runner, command, label, report):
    runner._sync()
    row = coordinator.snapshot(command, label)
    row.update(torch_allocated_bytes=torch.cuda.memory_allocated(),
               torch_reserved_bytes=torch.cuda.memory_reserved(),
               torch_allocator_peak_allocated_bytes=torch.cuda.max_memory_allocated(),
               torch_allocator_peak_reserved_bytes=torch.cuda.max_memory_reserved())
    report.setdefault('resources', []).append(row)
    return row


def check_b_paths(runner, pool, n, active):
    stats = dict(runner.last_batch_stats)
    expected = [len(range(i, n, active)) if i < active else 0 for i in range(3)]
    if (stats.get('graph_requests') != n or stats.get('dynamic_single_requests') != 0
        or stats.get('graph_lanes') != active or stats.get('prefill_graph_requests') != n
        or stats.get('prefill_eager_requests') != 0 or stats.get('replayed') != 0
        or pool.last_lane_requests != expected):
        raise ValueError('Unexpected graph dispatch; no valid timing result')
    return dict(path_stats=stats, lane_requests=list(pool.last_lane_requests))


def collect_single(runner, prompts, count, label):
    rows = []
    for i,prompt in enumerate(prompts):
        rows.append(runner.generate(prompt, count))
        print(f'{label}: {i+1}/{len(prompts)}', flush=True)
    return rows


def batch_measurement(runner, prompts, count, clock=time.perf_counter):
    runner._sync()
    started = clock()
    rows = runner.generate_batch(prompts, count)
    return rows, clock() - started


def run_experiment(runner, root, report, resource_command):
    a = load_prompts(root/'data/dataset_A_correctness.jsonl')
    b = load_prompts(root/'data/dataset_B_throughput.jsonl')
    c = load_prompts(root/'data/dataset_C_longcontext.jsonl')
    refs = json.loads((root/'data/dataset_A_reference.json').read_text())['tokens']
    if (len(a),len(b),len(c),len(refs)) != (10,10,3,10):
        raise ValueError('This probe requires available A10/B10/C3')
    control_a = [dict(tokens=tokens,text=runner.tokenizer.decode(tokens,skip_special_tokens=True),
                      prompt_len=len(runner.tokenizer(prompt)['input_ids'])) for prompt,tokens in zip(a,refs)]
    report['stage'] = 'B_live_dynamic_control'
    control_b = collect_single(runner,b,128,'B live dynamic')
    report['live_B_control'] = control_b
    report['stage'] = 'capture_three_lanes'
    torch.cuda.reset_peak_memory_stats()
    pool = ThreeLaneProbePool(runner,192,False,prefill_graph=True)
    runner.prefix_graph_pool = pool
    report['decode_setup'],report['prefill_setup'] = pool.setup,pool.prefill_setup
    report['configuration'] = dict(semantics=runner.semantics, captured_lanes=3,
        dispatch_modes=[2,3], capacity=192, clear_kv=pool.clear_kv,
        prefill_graph=pool.prefill_graph, generic_prefill_widths=[1,64], singleton_lane=0)
    print('THREE_LANE_CONFIGURATION '+json.dumps(report['configuration']),flush=True)
    report['three_bank_control'] = 'All three decode/prefill banks remain resident in both dispatch modes; two-lane control is not a separate default two-bank process'
    report['stage'] = 'A_single_correctness'
    check_rows(report,'A single/reference',control_a,collect_single(runner,a,128,'A single'))
    for active in (2,3):
        pool.set_active_lanes(active)
        report['stage'] = f'A_B_batch_{active}_lanes_correctness'
        check_rows(report,f'A {active}-lane batch/reference',control_a,runner.generate_batch(a,128))
        rows=runner.generate_batch(b,128)
        check_rows(report,f'B {active}-lane batch/live dynamic',control_b,rows)
        check_b_paths(runner,pool,10,active)
    pool.set_active_lanes(3)
    for repeat in (1,2):
        for index in (0,6):
            report['stage'] = 'sensitive_rows_all_owners'
            check_rows(report,f'A[{index}] all owners repeat {repeat}',[control_a[index]]*3,
                       runner.generate_batch([a[index]]*3,128))
            if pool.last_lane_requests != [1,1,1]:
                raise ValueError('Sensitive row did not visit all owners')
    overflow=runner.tokenizer.decode(runner.tokenizer(c[0])['input_ids'][:200],skip_special_tokens=False)
    if len(runner.tokenizer(overflow)['input_ids']) <= 192:
        raise ValueError('Mixed fallback prompt did not exceed graph capacity')
    mixed=[a[0],a[6],a[0],b[0],a[-1],overflow]
    for count in (1,3,16):
        with dynamic_only(runner):
            control=collect_single(runner,mixed,count,f'mixed live {count}')
        for active in (2,3):
            pool.set_active_lanes(active)
            report['stage']=f'mixed_{count}_{active}_lanes'
            check_rows(report,f'mixed/repeated {count} tokens/{active} lanes',control,
                       runner.generate_batch(mixed,count))
            if runner.last_batch_stats.get('dynamic_single_requests') != 1:
                raise ValueError('Mixed batch did not exercise the dynamic singleton fallback')
    report['stage']='C_256_memory_gate'
    pool.set_active_lanes(3)
    started=time.perf_counter()
    rows=runner.generate_batch(c,256)
    report['C_memory_gate']=dict(status='PASS_NO_OOM_ONLY',wall_s=time.perf_counter()-started,
        requests=len(rows),output_lengths=[len(row['tokens']) for row in rows],path_stats=dict(runner.last_batch_stats))
    if len(rows)!=3 or runner.last_batch_stats.get('dynamic_single_requests')!=3:
        raise ValueError('Unexpected C path')
    resource_record(runner,resource_command,'after_all_correctness_gates',report)
    for active in (2,3):
        pool.set_active_lanes(active)
        check_rows(report,f'warmup {active} lanes',control_b[:3],runner.generate_batch(b[:3],128))
    measurements=[]
    for trial,order in enumerate(((2,3),(3,2),(2,3)),1):
        for active in order:
            mode=MODES[active-2]
            pool.set_active_lanes(active)
            report['stage']=f'timing_{trial}_{mode}'
            coordinator.assert_stable(report['sha256'])
            seq=collect_single(runner,b,128,f'timing {trial} {mode} sequential')
            check_rows(report,f'timing {trial} {mode} sequential/live',control_b,seq)
            metrics=sequential_metrics(seq)
            batch,wall=batch_measurement(runner,b,128)
            check_rows(report,f'timing {trial} {mode} batch/live',control_b,batch)
            if not math.isfinite(wall) or wall<=0:
                raise ValueError('Invalid batch wall time')
            batch_meta=check_b_paths(runner,pool,len(b),active)
            outputs=sum(len(row['tokens']) for row in batch)
            metrics['decode_tokens_per_sec']=outputs/wall
            measure=dict(trial=trial,mode=mode,performance=metrics,
                sequential=dict(per_request=seq,scope='Returned request timers; excludes between-request progress; original evaluator formulas'),
                batch=dict(wall_s=wall,output_tokens=outputs,wall_scope='Full runner.generate_batch including tokenizer/dispatch/results',**batch_meta))
            measurements.append(measure)
            report['measurements']=measurements
            print('THREE_LANE_MEASUREMENT '+json.dumps({k:v for k,v in measure.items() if k!='sequential'}),flush=True)
            resource_record(runner,resource_command,f'after_timing_{trial}_{mode}',report)
    summary=summarize_measurements(measurements)
    timing_resources=[r for r in report['resources'] if r['label'].startswith('after_timing_')]
    stable=(len(timing_resources)==6 and all(r.get('returncode')==0 and r.get('device_use_percent',100)<=5
        and 'used_vram_mib' in r for r in timing_resources)
        and max(r['used_vram_mib'] for r in timing_resources)-min(r['used_vram_mib'] for r in timing_resources)<=256)
    report.update(summary,resource_stability_gate=stable)
    if not stable:
        report['status']='THREE_LANE_PROBE_RESOURCE_VARIATION_NOT_CANDIDATE_PASS'
    report['stage']='three_paired_B_sequential_and_batch_timings'
    coordinator.assert_stable(report['sha256'])
    print('THREE_LANE_MEDIANS '+json.dumps(report['medians']),flush=True)
    print('THREE_LANE_GAIN_GATE '+json.dumps(report['gain_gate']),flush=True)


def main():
    parser=argparse.ArgumentParser(description='Development-only 2-vs-3 independent singleton lane dispatch comparison; main submission stays frozen.')
    parser.add_argument('--code-root',default=str(Path(__file__).resolve().parent.parent))
    parser.add_argument('--model')
    parser.add_argument('--evidence',default='logs/default-full-a8kx1lz9/summary.json')
    args=parser.parse_args()
    root=Path(args.code_root).resolve(); evidence=Path(args.evidence)
    if not evidence.is_absolute(): evidence=root/evidence
    (root/'logs').mkdir(exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix='three-lane-',dir=root/'logs'))
    report=dict(status='FAIL',stage='preflight',scope='Development dispatch ablation on available A10/B10/C3; not integrated source or official score',
                thresholds=dict(minimum_Decode_median_gain_percent=10,minimum_each_paired_Decode_gain_percent=5,
                                single_metric_median_regression_percent=5,resource_spread_mib=256),
                timing_scope='Setup/control/verification/resources excluded from request formulas; all three banks resident in both modes',
                memory_scope='torch peaks cover this process allocator; SMI samples are device boundary snapshots, not device peak',checks=[])
    runner=None
    print('Experiment directory: '+str(out),flush=True)
    exit_code=0
    try:
        report['sha256']=validate_sources_and_evidence(root,evidence)
        print('THREE_LANE_HASHES '+json.dumps(report['sha256']),flush=True)
        smi=coordinator.shutil.which('rocm-smi')
        if smi is None: raise RuntimeError('Installed rocm-smi is required; no install attempted')
        command=[smi,'--showuse','--showclocks','--showmeminfo','vram']
        coordinator.idle_preflight(command,'before_model',report)
        if not torch.cuda.is_available() or torch.version.hip is None:
            raise RuntimeError('A working HIP/DCU runtime is required')
        report['environment']=dict(torch=torch.__version__,transformers=transformers.__version__,hip=torch.version.hip,
            device=torch.cuda.get_device_name(0),cpu_threads=torch.get_num_threads(),cpu_interop_threads=torch.get_num_interop_threads())
        print('THREE_LANE_ENVIRONMENT '+json.dumps(report['environment']),flush=True)
        expected=dict(torch='2.4.1',transformers='4.46.3',hip='6.1.25065',device='Z200SM_80',cpu_threads=32,cpu_interop_threads=32)
        if report['environment']!=expected:
            raise ValueError('Runtime differs from the measured stable candidate; no model loaded')
        with runner_environment(root):
            runner=create_runner(args.model or str(root/'models/Qwen2.5-1.5B-Instruct'))
            if runner.prefix_graph is not None or runner.prefix_graph_pool is not None or runner.semantics!='legacy_baseline':
                raise RuntimeError('Initial dynamic-only runner configuration failed')
            run_experiment(runner,root,report,command)
    except BaseException as exc:
        report['status']='FAIL'
        report['error']=f'{type(exc).__name__}: {exc}'
        traceback.print_exc()
        exit_code=1
    finally:
        if runner is not None:
            try:
                runner.close()
                report['runner_closed']=True
            except BaseException as exc:
                report.update(status='FAIL',close_error=f'{type(exc).__name__}: {exc}')
                exit_code=1
        if 'sha256' in report:
            try:
                coordinator.assert_stable(report['sha256'])
                report['source_data_evidence_unchanged']=True
            except BaseException as exc:
                report.update(status='FAIL',source_error=f'{type(exc).__name__}: {exc}')
                exit_code=1
        (out/'summary.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
        print('THREE_LANE_STATUS '+report['status']+'; stage='+report['stage'],flush=True)
        print('Experiment summary: '+str(out/'summary.json'),flush=True)
    return exit_code


if __name__=='__main__':
    sys.exit(main())
