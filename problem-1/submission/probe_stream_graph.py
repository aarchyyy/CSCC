"""Two independent singleton Graph lanes on one DCU; development probe only.

Shares immutable model weights, never KV/token/position buffers or graph pools.
Keeps forward batch=1. No throughput claim until full A/B tokens pass.
"""
from __future__ import annotations
import argparse
from concurrent.futures import ThreadPoolExecutor, wait
from contextlib import contextmanager, nullcontext
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import statistics
import subprocess
import tempfile
import threading
import time
from types import SimpleNamespace

import torch
import transformers
from torch.nn.attention import SDPBackend, sdpa_kernel


class Lane:
    def __init__(self, graph, stream=None):
        self.graph, self.stream = graph, stream

    @contextmanager
    def context(self):
        if self.stream is None:
            # CPU state/routing tests only; never used for the DCU experiment.
            with nullcontext():
                yield
        else:
            with torch.cuda.device(self.graph.device), torch.cuda.stream(self.stream):
                yield


class StreamGraphPool:
    def __init__(self, runner, module, capacity=192, capture_workers=False):
        if runner.device.type != 'cuda':
            raise RuntimeError('This experiment requires DCU')
        if any('dynamic' in getattr(m, 'rope_type', '') for m in runner.model.modules()):
            raise ValueError('Concurrent probe requires immutable RoPE buffers')
        if getattr(runner, 'prefix_graph', None) is not None:
            raise ValueError('Set PREFIX_GRAPH=0; probe constructs exactly two lane graphs')
        self.runner, self.lanes = runner, []
        self.capture_workers = capture_workers
        self.executor = None
        self.lane_executors = []
        runner._sync()
        started = time.perf_counter()
        try:
            if capture_workers:
                # Both workers stay alive, retaining their thread-local BLAS
                # handles. Capture sequentially: no overlapping global capture.
                self.lane_executors = [ThreadPoolExecutor(max_workers=1, thread_name_prefix=f'lane-{i}')
                                       for i in range(2)]
            else:
                self.executor = ThreadPoolExecutor(max_workers=2)
            with sdpa_kernel(SDPBackend.MATH):
                for lane_index in range(2):
                    args = (runner, module, capacity, lane_index)
                    if capture_workers:
                        lane = self.submit(lane_index, self._initialize_lane, *args).result()
                    else:
                        lane = self._initialize_lane(*args)
                    self.lanes.append(lane)
            if capture_workers and len({lane.capture_thread_id for lane in self.lanes}) != 2:
                raise RuntimeError('Lane captures must use two distinct retained threads')
        except Exception:
            self.close()
            raise
        self.setup_s = time.perf_counter() - started
        print(f'STREAM GRAPH SETUP: {self.setup_s:.3f}s for two independent lanes', flush=True)

    @staticmethod
    @torch.inference_mode()
    def _initialize_lane(runner, module, capacity, lane_index):
        with torch.cuda.device(runner.device):
            stream = torch.cuda.Stream(device=runner.device)
            proxy = SimpleNamespace(model=runner.model, tokenizer=runner.tokenizer,
                                    semantics=runner.semantics, device=runner.device,
                                    _sync=stream.synchronize)
            print(f'STREAM LANE {lane_index + 1}/2 initializing; thread={threading.get_ident()}', flush=True)
            with torch.cuda.stream(stream):
                graph = module.ExactPrefixGraph(proxy, capacity, clear_kv=False)
                graph.capture()
            lane = Lane(graph, stream)
            lane.capture_thread_id = threading.get_ident()
            return lane

    def submit(self, lane_index, function, *args):
        executor = self.lane_executors[lane_index] if getattr(self, 'lane_executors', []) else self.executor
        return executor.submit(function, *args)

    @torch.inference_mode()
    def _worker(self, lane_index, rows, count):
        lane = self.lanes[lane_index]
        with lane.context():
            return [(index, lane.graph.generate_encoded(ids, count)) for index, ids in rows]

    def generate_batch(self, prompts, max_new_tokens=128, parallel=True):
        if type(max_new_tokens) is not int or max_new_tokens < 1:
            raise ValueError('Probe requires a positive output limit')
        if not prompts:
            return []
        if any(not isinstance(p, str) for p in prompts):
            raise TypeError('prompts must contain strings')
        encoded = self.runner.tokenizer(prompts, padding=False)['input_ids']
        if any(not self.lanes[0].graph.supports(ids, max_new_tokens) for ids in encoded):
            raise ValueError('All requests must fit Graph capacity; no silent fallback')
        active = min(len(prompts), len(self.lanes)) if parallel else 1
        indexed = list(enumerate(encoded))
        results = [None] * len(prompts)
        # Backend flags are process-global. Establish math-only before workers
        # enter their nested sdpa contexts and wait for ALL workers before exit.
        with sdpa_kernel(SDPBackend.MATH):
            if active == 1:
                if getattr(self, 'capture_workers', False):
                    groups = [self.submit(0, self._worker, 0, indexed, max_new_tokens).result()]
                else:
                    groups = [self._worker(0, indexed, max_new_tokens)]
            else:
                futures = [self.submit(i, self._worker, i, indexed[i::active], max_new_tokens)
                           for i in range(active)]
                wait(futures)
                groups = [future.result() for future in futures]
            for group in groups:
                for index, row in group:
                    results[index] = row
        return results

    def close(self):
        for executor in getattr(self, 'lane_executors', []):
            executor.shutdown(wait=True)
        if self.executor is not None:
            self.executor.shutdown(wait=True)


def check(report, label, expected, rows, stop_on_failure=True):
    actual = [row['tokens'] for row in rows]
    failures = []
    if len(expected) != len(actual):
        failures.append(dict(error='Different output row count'))
    for i, (ref, got) in enumerate(zip(expected, actual)):
        if ref != got:
            at = next((j for j, (a, b) in enumerate(zip(ref, got)) if a != b), min(len(ref), len(got)))
            failures.append(dict(row=i, first_difference=at, expected_length=len(ref),
                                 actual_length=len(got), expected=ref[max(0, at - 2):at + 3],
                                 actual=got[max(0, at - 2):at + 3]))
    report.setdefault('checks', []).append(dict(check=label, failures=failures))
    print(f'{label}: ' + (f'PASS {len(expected)}/{len(expected)}' if not failures else json.dumps(failures)), flush=True)
    if failures and stop_on_failure:
        raise ValueError(f'Mismatch at {label}; performance tests skipped')
    return not failures


@torch.inference_mode()
def prepare_decode(lane, ids):
    """Prepare one request completely before starting simultaneous decode."""
    graph, width = lane.graph, len(ids)
    with lane.context(), sdpa_kernel(SDPBackend.MATH):
        graph.runner._sync()
        graph.cache.reset(clear=False)
        graph.cache.prepare(0, width)
        positions = torch.arange(width, device=graph.device)
        out = graph.model(input_ids=torch.tensor([ids], dtype=torch.long, device=graph.device),
                          attention_mask=None, position_ids=positions.unsqueeze(0),
                          cache_position=positions, past_key_values=graph.cache,
                          use_cache=True, num_logits_to_keep=1)
        graph.token.copy_(out.logits[:, -1:].argmax(-1))
        graph.position.fill_(width)
        graph.runner._sync()


@torch.inference_mode()
def decode_prepared(lane, width, count):
    graph, tokens = lane.graph, []
    with lane.context():
        for step in range(count):
            if tokens and tokens[-1] == graph.runner.tokenizer.eos_token_id:
                break
            graph.graphs[width + step].replay()
            tokens.append(int(graph.token.item()))
        graph.runner._sync()
    return dict(tokens=tokens)


def diagnose(runner, pool, a, refs, count, report):
    if runner.semantics != 'legacy_baseline':
        raise ValueError('Decode isolation currently targets legacy_baseline')
    prompts = a[:2]
    expected = [tokens[:count] for tokens in refs[:2]]
    encoded = runner.tokenizer(prompts, padding=False)['input_ids']
    if any(not lane.graph.supports(ids, count) for lane in pool.lanes for ids in encoded):
        raise ValueError('Diagnostic requests must fit both lane capacities')
    identities = []
    for i, lane in enumerate(pool.lanes):
        graph = lane.graph
        identities.append(dict(lane=i, token=graph.token.data_ptr(), position=graph.position.data_ptr(),
                               keys=[t.data_ptr() for t in graph.cache.storage.key_cache],
                               values=[t.data_ptr() for t in graph.cache.storage.value_cache]))
    sets = [{entry['token'], entry['position'], *entry['keys'], *entry['values']} for entry in identities]
    report['buffer_identities'] = identities
    report['buffers_disjoint'] = sets[0].isdisjoint(sets[1])
    print(f'STREAM BUFFERS DISJOINT: {report["buffers_disjoint"]}', flush=True)
    if not report['buffers_disjoint']:
        raise ValueError('Lane buffers alias; stop diagnosis')
    indexed = list(enumerate(encoded))
    report['stage'] = 'diagnose_each_lane_main_thread'
    for lane_index in range(2):
        rows = [row for _, row in pool._worker(lane_index, indexed, count)]
        check(report, f'diagnostic main-thread lane {lane_index}', expected, rows, False)
    report['stage'] = 'diagnose_each_lane_worker_thread'
    with sdpa_kernel(SDPBackend.MATH):
        for lane_index in range(2):
            rows = [row for _, row in pool.submit(lane_index, pool._worker, lane_index, indexed, count).result()]
            check(report, f'diagnostic worker-thread SERIAL lane {lane_index}', expected, rows, False)
    report['stage'] = 'diagnose_eager_concurrency'
    saved = [lane.graph.graphs for lane in pool.lanes]
    try:
        # Real eager forward on DCU, using the same storage and exact prefix.
        # Captured graphs remain alive; this is a launch-path diagnostic only.
        for lane, graphs in zip(pool.lanes, saved):
            graph = lane.graph
            graph.graphs = {pos: SimpleNamespace(replay=lambda pos=pos, graph=graph: graph._step(pos))
                            for pos in graphs}
        for trial in range(2):
            rows = pool.generate_batch(prompts, count)
            check(report, f'diagnostic PARALLEL eager trial {trial + 1}', expected, rows, False)
    finally:
        for lane, graphs in zip(pool.lanes, saved):
            lane.graph.graphs = graphs
    report['stage'] = 'diagnose_graph_concurrency'
    for trial in range(2):
        rows = pool.generate_batch(prompts, count)
        check(report, f'diagnostic PARALLEL graph trial {trial + 1}', expected, rows, False)
    report['stage'] = 'diagnose_decode_only_concurrency'
    for trial in range(2):
        with sdpa_kernel(SDPBackend.MATH):
            for lane, ids in zip(pool.lanes, encoded):
                prepare_decode(lane, ids)
            futures = [pool.submit(i, decode_prepared, lane, len(ids), count)
                       for i, (lane, ids) in enumerate(zip(pool.lanes, encoded))]
            wait(futures)
            rows = [future.result() for future in futures]
            check(report, f'diagnostic SERIAL prefill/PARALLEL decode trial {trial + 1}', expected, rows, False)
    report['stage'] = 'diagnose_post_concurrency_serial'
    for lane_index in range(2):
        rows = [row for _, row in pool._worker(lane_index, indexed, count)]
        check(report, f'diagnostic post-concurrency lane {lane_index}', expected, rows, False)
    report['diagnostic_summary'] = {row['check']: 'FAIL' if row['failures'] else 'PASS' for row in report['checks']}
    print('STREAM_DIAGNOSIS ' + json.dumps(report['diagnostic_summary']), flush=True)
    # Completion of diagnosis is not correctness acceptance, even if short
    # inputs pass: the original 128-token failure remains unresolved.
    report['status'] = 'DIAGNOSTIC_COMPLETE_NOT_CANDIDATE_PASS'


def experiment(runner, pool, a, refs, b, report):
    report['stage'] = 'A_single_lane_correctness'
    for i, (prompt, ref) in enumerate(zip(a, refs)):
        check(report, f'A[{i}] single lane/reference', [ref], pool.generate_batch([prompt]))
    report['stage'] = 'A_two_lane_batch_correctness'
    check(report, 'A two-lane batch/reference', refs, pool.generate_batch(a))
    report['stage'] = 'B_live_dynamic_correctness'
    expected_b = []
    for i, prompt in enumerate(b):
        expected_b.append(runner.generate(prompt)['tokens'])
        print(f'B live dynamic {i + 1}/{len(b)}', flush=True)
    report['stage'] = 'B_two_lane_batch_correctness'
    check(report, 'B two-lane batch/dynamic', expected_b, pool.generate_batch(b))
    # Repeat/eos/state transitions without maintaining references in generation.
    probes = [b[1], b[0], b[1], b[0]]
    probe_refs = [expected_b[1], expected_b[0], expected_b[1], expected_b[0]]
    for count in (1, 3, 16):
        check(report, f'repeated/mixed supported prompts, {count} tokens',
              [tokens[:count] for tokens in probe_refs], pool.generate_batch(probes, count))
    timing_prompts, expected = b[:2], expected_b[:2]
    report['stage'] = 'warmup_two_request_timings'
    for parallel in (False, True):
        check(report, f'warmup parallel={parallel}', [tokens[:16] for tokens in expected],
              pool.generate_batch(timing_prompts, 16, parallel))
    report['stage'] = 'interleaved_two_request_128_token_timings'
    report['measurements'] = []
    for trial in range(3):
        order = (False, True) if trial % 2 == 0 else (True, False)
        for parallel in order:
            runner._sync()
            started = time.perf_counter()
            rows = pool.generate_batch(timing_prompts, 128, parallel)
            runner._sync()
            wall = time.perf_counter() - started
            mode = 'two_lane' if parallel else 'serial_graph'
            check(report, f'timing {trial + 1} {mode}', expected, rows)
            measurement = dict(mode=mode, trial=trial + 1, requests=len(rows),
                               output_tokens=sum(len(row['tokens']) for row in rows),
                               wall_s=wall, tokens_per_sec=sum(len(row['tokens']) for row in rows) / wall,
                               individual_ttft_ms=[row['ttft_s'] * 1000 for row in rows])
            report['measurements'].append(measurement)
            print('STREAM_MEASUREMENT ' + json.dumps(measurement), flush=True)
    report['medians'] = {mode: {k: statistics.median(r[k] for r in report['measurements'] if r['mode'] == mode)
                               for k in ('wall_s', 'tokens_per_sec')} for mode in ('serial_graph', 'two_lane')}
    print('STREAM_MEDIANS ' + json.dumps(report['medians']), flush=True)
    report['status'] = 'STREAM_PROBE_PASS_NOT_OFFICIAL_SCORE'


def rocm_read_command():
    """Discover only documented read flags in the installed tool; no install."""
    path = shutil.which('rocm-smi')
    if path is None:
        return None
    try:
        help_text = subprocess.run([path, '--help'], stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, text=True, timeout=5).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    args = [path]
    for flag in ('--showuse', '--showpids', '--showclocks'):
        if flag in help_text:
            args.append(flag)
    if '--showmeminfo' in help_text and 'vram' in help_text:
        args.extend(('--showmeminfo', 'vram'))
    return args if len(args) > 1 else None


def resource_snapshot(runner, label, report):
    """Device-wide free and this process's allocator have different scopes."""
    row = dict(label=label, utc_time=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
               pid=os.getpid(), cpu_threads=torch.get_num_threads(),
               cpu_interop_threads=torch.get_num_interop_threads())
    try:
        if torch.cuda.is_available():
            device = getattr(runner, 'device', torch.device('cuda'))
            index = device.index if device.index is not None else torch.cuda.current_device()
            free, total = torch.cuda.mem_get_info(index)
            row.update(device_free_bytes=free, device_total_bytes=total,
                       process_allocated_bytes=torch.cuda.memory_allocated(index),
                       process_reserved_bytes=torch.cuda.memory_reserved(index))
        else:
            row['device_memory_unavailable'] = True
    except Exception as exc:
        row['device_memory_error'] = f'{type(exc).__name__}: {exc}'
    command = report.get('rocm_smi_read_command')
    if command:
        try:
            result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    text=True, timeout=5)
            row['rocm_smi'] = dict(returncode=result.returncode, output=result.stdout[:12000])
        except (OSError, subprocess.TimeoutExpired) as exc:
            row['rocm_smi'] = dict(error=f'{type(exc).__name__}: {exc}')
    else:
        row['rocm_smi'] = dict(available=False)
    report.setdefault('resource_snapshots', []).append(row)
    print('RESOURCE_SNAPSHOT ' + json.dumps(row), flush=True)


@torch.inference_mode()
def integrated_compare(runner, b, report, metrics, count=128):
    """Same runner/graphs/prompts; no recapture, no official-score claim."""
    pool = getattr(runner, 'prefix_graph_pool', None)
    if pool is None or len(pool.lanes) != 2:
        raise ValueError('Integrated comparison requires PREFIX_GRAPH=1 and PREFIX_GRAPH_LANES=2')
    if runner.semantics != 'legacy_baseline':
        raise ValueError('Integrated comparison requires legacy_baseline')
    prompts = b[:2]
    if len(prompts) != 2:
        raise ValueError('Integrated comparison requires two B prompts')
    encoded = runner.tokenizer(prompts, padding=False)['input_ids']
    if any(not lane.graph.supports(ids, count) for lane in pool.lanes for ids in encoded):
        raise ValueError('Both comparison requests must fit both Graph lanes')
    report['stage'] = 'integrated_live_dynamic_reference'
    expected = [runner._generate_chunk([ids], count)[0]['tokens'] for ids in encoded]

    def generate(mode, limit):
        if mode == 'dynamic_single':
            # Called only while both graph workers are idle. Do not route
            # through generate() or this would measure the Graph path again.
            return [runner._generate_chunk([ids], limit)[0] for ids in encoded]
        if mode == 'serial_graph':
            return [runner.generate(prompt, limit) for prompt in prompts]
        return runner.generate_batch(prompts, limit)

    modes = ('dynamic_single', 'serial_graph', 'two_lane')
    report['stage'] = 'integrated_comparison_correctness'
    for mode in modes:
        check(report, f'integrated full output {mode}', expected, generate(mode, count))
    report['stage'] = 'integrated_comparison_warmup'
    for mode in modes:
        check(report, f'integrated warmup {mode}', [t[:16] for t in expected], generate(mode, 16))
    resource_snapshot(runner, 'after_correctness_and_warmup', report)
    report['stage'] = 'integrated_three_round_rotating_timings'
    report['measurements'] = []
    for trial in range(3):
        # Each mode runs first, second and third once. No telemetry work is
        # inside request or external batch timing intervals.
        for mode in modes[trial:] + modes[:trial]:
            runner._sync()
            start = time.perf_counter()
            rows = generate(mode, count)
            runner._sync()
            wall = time.perf_counter() - start
            check(report, f'integrated timing {trial + 1} {mode}', expected, rows)
            row = dict(mode=mode, trial=trial + 1, requests=len(rows),
                       output_tokens=sum(len(r['tokens']) for r in rows), wall_s=wall,
                       tokens_per_sec=sum(len(r['tokens']) for r in rows) / wall,
                       individual_ttft_ms=[r['ttft_s'] * 1000 for r in rows],
                       individual_tpot_ms=[(r['total_s'] - r['ttft_s']) * 1000 / len(r['tokens'])
                                           for r in rows])
            if mode != 'two_lane':
                # Import the unchanged evaluator formula. Concurrent per-row
                # delays must not be presented as official sequential metrics.
                row['sequential_metrics'] = metrics.compute_sequential_metrics(rows)
            report['measurements'].append(row)
            print('INTEGRATED_MEASUREMENT ' + json.dumps(row), flush=True)
        resource_snapshot(runner, f'after_round_{trial + 1}', report)
    report['medians'] = {}
    for mode in modes:
        runs = [r for r in report['measurements'] if r['mode'] == mode]
        values = {k: statistics.median(r[k] for r in runs) for k in ('wall_s', 'tokens_per_sec')}
        if mode != 'two_lane':
            values['sequential_metrics'] = {k: statistics.median(r['sequential_metrics'][k] for r in runs)
                                           for k in ('ttft_ms', 'tpot_ms', 'prefill_tokens_per_sec')}
        report['medians'][mode] = values
    print('INTEGRATED_MEDIANS ' + json.dumps(report['medians']), flush=True)
    report['status'] = 'INTEGRATED_COMPARISON_PASS_NOT_OFFICIAL_SCORE'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--code-root', default=str(Path(__file__).resolve().parent.parent))
    parser.add_argument('--diagnose', action='store_true', help='A[:2] lane/thread/eager/graph isolation, no performance')
    parser.add_argument('--diagnostic-tokens', type=int, default=16, choices=(16, 128))
    parser.add_argument('--capture-workers', action='store_true',
                        help='Sequentially capture each lane on its own retained worker thread')
    parser.add_argument('--integrated-compare', action='store_true',
                        help='Reuse integrated runner: B[:2] dynamic/serial Graph/two-lane rotating comparison')
    args = parser.parse_args()
    if args.integrated_compare and (args.diagnose or args.capture_workers):
        parser.error('--integrated-compare cannot be combined with standalone probe modes')
    if args.integrated_compare and (os.environ.get('PREFIX_GRAPH') != '1' or
                                   os.environ.get('PREFIX_GRAPH_LANES') != '2'):
        parser.error('--integrated-compare requires PREFIX_GRAPH=1 PREFIX_GRAPH_LANES=2')
    root = Path(args.code_root).resolve()
    paths = [Path(__file__).with_name('submission.py'), Path(__file__).resolve(),
             root / 'data/dataset_A_correctness.jsonl', root / 'data/dataset_A_reference.json',
             root / 'data/dataset_B_throughput.jsonl']
    os.environ.setdefault('HF_HUB_OFFLINE', '1')
    os.environ.setdefault('TRANSFORMERS_OFFLINE', '1')
    (root / 'logs').mkdir(exist_ok=True)
    out_dir = Path(tempfile.mkdtemp(prefix='stream-graph-', dir=root / 'logs'))
    print(f'Experiment directory: {out_dir}', flush=True)
    report = dict(status='FAIL', stage='load', scope='A/B 128-token gates; B[:2] three paired throughput trials; no C; not official scoring')
    report['capture_mode'] = 'retained_lane_workers' if args.capture_workers else 'main_thread'
    if args.diagnose:
        report['scope'] = f'A[:2] {args.diagnostic_tokens}-token concurrency diagnosis; no B/C or timings; not candidate acceptance'
    if args.integrated_compare:
        report.update(scope='B[:2] 128-token three-mode rotating comparison, one runner/two Graph lanes; no full A/B/C or official score',
                      capture_mode='integrated_retained_lane_workers',
                      configuration={k: os.environ.get(k) for k in ('TOKEN_SEMANTICS', 'PREFIX_GRAPH',
                                     'PREFIX_GRAPH_LANES', 'PREFIX_GRAPH_CAPACITY', 'PREFIX_CLEAR_KV')})
        paths.extend((root / 'eval/metrics.py', root / 'eval/evaluate.py'))
    pool, code = None, 2
    try:
        report['sha256'] = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
        if args.integrated_compare:
            print('STREAM SOURCE HASHES: ' + json.dumps(report['sha256']), flush=True)
        spec = importlib.util.spec_from_file_location('stream_candidate', paths[0])
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        if args.integrated_compare:
            report['rocm_smi_read_command'] = rocm_read_command()
            resource_snapshot(None, 'before_runner_initialization', report)
        runner = module.create_runner(str(root / 'models/Qwen2.5-1.5B-Instruct'))
        if args.integrated_compare:
            pool = getattr(runner, 'prefix_graph_pool', None)
        if runner.semantics != 'legacy_baseline':
            raise ValueError('Reference gate requires legacy_baseline')
        a = [json.loads(line)['prompt'] for line in paths[2].read_text().splitlines() if line.strip()]
        refs = json.loads(paths[3].read_text())['tokens']
        b = [json.loads(line)['prompt'] for line in paths[4].read_text().splitlines() if line.strip()]
        if not a or len(a) != len(refs) or len(b) < 2:
            raise ValueError('Dataset/reference count mismatch')
        report['environment'] = dict(torch=torch.__version__, transformers=transformers.__version__,
                                    hip=torch.version.hip, device=torch.cuda.get_device_name(0))
        print('STREAM ENVIRONMENT: ' + json.dumps(report['environment']), flush=True)
        report['stage'] = 'two_lane_initialization'
        print('STREAM CAPTURE MODE: ' + report['capture_mode'], flush=True)
        if args.integrated_compare:
            if pool is None:
                raise ValueError('Integrated runner did not initialize its lane pool')
            report['setup_s'] = pool.setup['setup_s']
            resource_snapshot(runner, 'after_runner_initialization', report)
        else:
            pool = StreamGraphPool(runner, module, capture_workers=args.capture_workers)
            report['setup_s'] = pool.setup_s
        report['lane_setup'] = [lane.graph.setup for lane in pool.lanes]
        report['capture_thread_ids'] = [lane.capture_thread_id for lane in pool.lanes]
        if args.integrated_compare:
            metric_spec = importlib.util.spec_from_file_location('integrated_metrics', root / 'eval/metrics.py')
            metric_module = importlib.util.module_from_spec(metric_spec)
            metric_spec.loader.exec_module(metric_module)
            integrated_compare(runner, b, report, metric_module)
        elif args.diagnose:
            diagnose(runner, pool, a, refs, args.diagnostic_tokens, report)
        else:
            experiment(runner, pool, a, refs, b, report)
        if any(hashlib.sha256(Path(p).read_bytes()).hexdigest() != h for p, h in report['sha256'].items()):
            raise RuntimeError('Source/data changed during probe')
        code = 0
    except Exception as exc:
        report.update(status='FAIL', error=f'{type(exc).__name__}: {exc}')
        import traceback
        traceback.print_exc()
    finally:
        if pool is not None:
            pool.close()
        with (out_dir / 'summary.json').open('x', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        print(f'STREAM PROBE STATUS: {report["status"]}; stage={report["stage"]}', flush=True)
        print(f'Experiment summary: {out_dir / "summary.json"}', flush=True)
    return code


if __name__ == '__main__':
    raise SystemExit(main())
