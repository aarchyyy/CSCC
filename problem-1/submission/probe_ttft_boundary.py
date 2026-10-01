"""Locate prefill latency spikes on the frozen existing lane-0 path.

One B input, original full-generation controls, observed full generation and
three consecutive prefill-only observations per round. No optimization, cache
change, additional graph capture or GC tuning. Requires probe_prefill.py.
Host forward timing includes asynchronous submission; thread CPU time and wall
time do not establish GPU kernel cost. GC intervals can overlap phase timings.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import gc
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import statistics
import tempfile
import threading
import time

_spec = importlib.util.spec_from_file_location('ttft_boundary_common', Path(__file__).with_name('probe_prefill.py'))
common = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(common)
torch, sdpa_kernel, SDPBackend = common.torch, common.sdpa_kernel, common.SDPBackend
MODES = ('native_full', 'observed_full', 'observed_prefill')
PHASES = ('cache_reset_prepare', 'model_forward_host', 'argmax_fixed_buffers', 'release_output', 'prefill_end_sync')
EXPECTED_MAIN_SHA = 'e9cb3022713565de928a9f96f86275f85c01ba815bdcdcd837f4ef1fcae78edb'
EXPECTED_COMMON_SHA = 'a9e6f704551f95bce07af23b5ba2f6075b9ad31bae9a87eee27f356dd56c08d7'


def tick():
    return time.perf_counter(), time.thread_time()


@contextmanager
def gc_observer(events, state):
    owner = threading.get_ident()
    starts = {}

    def callback(action, info):
        # Do not alter collection policy or other callbacks. Observations are
        # limited to collections executing on this retained worker thread.
        if threading.get_ident() != owner:
            return
        generation = info.get('generation', -1)
        if action == 'start':
            starts[generation] = (*tick(), state['phase'])
        elif action == 'stop' and generation in starts:
            start_wall, start_cpu, start_phase = starts.pop(generation)
            end_wall, end_cpu = tick()
            events.append(dict(generation=generation, worker_thread_id=owner,
                               phase_start=start_phase, phase_end=state['phase'],
                               wall_ms=(end_wall - start_wall) * 1000,
                               thread_cpu_ms=(end_cpu - start_cpu) * 1000,
                               collected=info.get('collected'), uncollectable=info.get('uncollectable')))

    gc.callbacks.append(callback)
    try:
        yield
    finally:
        # Remove our own registration; preserve existing callback order/state.
        for i, item in enumerate(gc.callbacks):
            if item is callback:
                del gc.callbacks[i]
                break


@torch.inference_mode()
def observe_generation(graph, encoded, count=128, prefill_only=False):
    """Mirror frozen ExactPrefixGraph.generate_encoded, adding host boundaries.

The original start/end positions remain around reset through final prefill
sync. Instrumentation is diagnostic overhead; it is not a replacement scorer.
The prefill prediction is read after TTFT and before decode for validation.
"""
    if graph.runner.semantics != 'legacy_baseline' or not graph.supports(encoded, count):
        raise ValueError('Expected a supported existing legacy graph request')
    width = len(encoded)
    if not prefill_only and any(pos not in graph.graphs for pos in range(width, width + count)):
        raise RuntimeError('Existing decode graph initialization is incomplete')
    ids = torch.tensor([encoded], dtype=torch.long, device=graph.device)
    positions = torch.arange(width, device=graph.device)
    marks = [None] * 6
    events, state = [], dict(phase='before_ttft')
    gc_before = dict(enabled=gc.isenabled(), counts=list(gc.get_count()))
    with gc_observer(events, state):
        graph.runner._sync()
        start = time.perf_counter()
        state['phase'] = PHASES[0]
        marks[0] = tick()
        graph.cache.reset(clear=graph.clear_kv)
        graph.cache.prepare(0, width)
        marks[1] = tick()
        state['phase'] = PHASES[1]
        with sdpa_kernel(SDPBackend.MATH):
            out = graph.model(input_ids=ids, attention_mask=None,
                              position_ids=positions.unsqueeze(0), cache_position=positions,
                              past_key_values=graph.cache, use_cache=True, num_logits_to_keep=1)
            marks[2] = tick()
            state['phase'] = PHASES[2]
            graph.token.copy_(out.logits[:, -1:].argmax(-1))
            graph.position.fill_(width)
            marks[3] = tick()
            state['phase'] = PHASES[3]
            del out
            marks[4] = tick()
            state['phase'] = PHASES[4]
            graph.runner._sync()
            marks[5] = tick()
            ttft = time.perf_counter() - start
            state['phase'] = 'after_ttft_prediction_read'
            prediction = int(graph.token.item())
            tokens = []
            if not prefill_only:
                state['phase'] = 'decode'
                for step in range(count):
                    if tokens and tokens[-1] == graph.runner.tokenizer.eos_token_id:
                        break
                    graph.graphs[width + step].replay()
                    tokens.append(int(graph.token.item()))
                graph.runner._sync()
            total = time.perf_counter() - start
        state['phase'] = 'after_generation'
    phases = [dict(name=name, wall_ms=(right[0] - left[0]) * 1000,
                   thread_cpu_ms=(right[1] - left[1]) * 1000)
              for name, left, right in zip(PHASES, marks, marks[1:])]
    return dict(generation=dict(tokens=tokens, text=graph.runner.tokenizer.decode(tokens, skip_special_tokens=True),
                                prompt_len=width, ttft_s=ttft, total_s=total),
                prefill_prediction=prediction, phases=phases, gc_events=events,
                gc_before=gc_before, gc_enabled_after=gc.isenabled(),
                worker_thread_id=threading.get_ident(),
                residual_wall_ms=ttft * 1000 - sum(p['wall_ms'] for p in phases))


def run_lane(runner, encoded, mode):
    if mode not in MODES:
        raise ValueError('Unknown observation mode')
    pool = runner.prefix_graph_pool

    def work():
        lane = pool.lanes[0]
        if threading.get_ident() != lane.capture_thread_id:
            raise RuntimeError('Observation moved away from retained capture thread')
        with pool._lane_context(lane):
            if mode == 'native_full':
                return dict(generation=lane.graph.generate_encoded(encoded, 128),
                            worker_thread_id=threading.get_ident())
            return observe_generation(lane.graph, encoded, prefill_only=mode == 'observed_prefill')

    with pool._lock, sdpa_kernel(SDPBackend.MATH):
        if pool._closed:
            raise RuntimeError('Graph lane pool is closed')
        return pool.executors[0].submit(work).result()


def identity(pool):
    return [dict(addresses=[t.data_ptr() for t in lane.graph.cache.storage.key_cache
                           + lane.graph.cache.storage.value_cache + [lane.graph.token, lane.graph.position]],
                 graph_ids={pos: id(g) for pos, g in lane.graph.graphs.items()},
                 owner=lane.capture_thread_id) for lane in pool.lanes]


def check(row, mode, expected_tokens, expected_prediction):
    if mode != 'observed_prefill' and row['generation']['tokens'] != expected_tokens:
        raise ValueError(f'Full output differs in {mode}; observation stopped')
    if mode != 'native_full' and row['prefill_prediction'] != expected_prediction:
        raise ValueError(f'Prefill prediction differs in {mode}; observation stopped')
    if mode == 'observed_prefill' and row['generation']['tokens']:
        raise ValueError('Prefill-only observation unexpectedly decoded output')


def experiment(runner, encoded, report):
    pool = runner.prefix_graph_pool
    if (pool is None or len(pool.lanes) != 2 or pool.clear_kv or runner.semantics != 'legacy_baseline'
            or not pool.lanes[0].graph.supports(encoded, 128)):
        raise ValueError('Expected the frozen two-lane metadata-only supported legacy path')
    before = identity(pool)
    report['stage'] = 'existing_path_control_and_warmup'
    native = run_lane(runner, encoded, 'native_full')
    expected_tokens = native['generation']['tokens']
    # common.prefill's module argument is used only by dynamic modes.
    prediction = common.run_lane(None, pool, [encoded], 'exact_prefix')[0]['prefill_prediction']
    report['controls'] = dict(native_tokens=expected_tokens, prefill_prediction=prediction)
    for mode in MODES[1:]:
        check(run_lane(runner, encoded, mode), mode, expected_tokens, prediction)
    previous_mode, previous_finish = 'observed_prefill_warmup', time.perf_counter()
    common.snapshot('after_controls_and_warmup', report, runner)
    report['stage'] = 'rotating_full_generation_and_prefill_bursts'
    report['measurements'] = []
    for trial in range(3):
        for mode in MODES[trial:] + MODES[:trial]:
            for burst in range(3 if mode == 'observed_prefill' else 1):
                gap_ms = (time.perf_counter() - previous_finish) * 1000
                row = run_lane(runner, encoded, mode)
                previous_finish = time.perf_counter()
                check(row, mode, expected_tokens, prediction)
                if row['worker_thread_id'] != pool.lanes[0].capture_thread_id:
                    raise RuntimeError('Worker identity changed')
                measurement = dict(trial=trial + 1, mode=mode, burst_index=burst + 1,
                                   previous_mode=previous_mode, driver_gap_ms=gap_ms,
                                   ttft_ms=row['generation']['ttft_s'] * 1000, **row)
                previous_mode = mode
                report['measurements'].append(measurement)
                # Full token arrays stay in summary.json; keep terminal rows
                # focused on the observed boundaries and avoid scroll loss.
                console_row = {k: v for k, v in measurement.items() if k != 'generation'}
                console_row['output_tokens'] = len(measurement['generation']['tokens'])
                print('TTFT_BOUNDARY_MEASUREMENT ' + json.dumps(console_row), flush=True)
        common.snapshot(f'after_round_{trial + 1}', report, runner)
    if before != identity(pool):
        raise RuntimeError('Captured graph/buffer/thread identity changed')
    report['buffer_identity_unchanged'] = True
    report['medians'] = {mode: dict(ttft_ms=statistics.median(r['ttft_ms'] for r in report['measurements']
                                                             if r['mode'] == mode)) for mode in MODES}
    report['observed_phase_medians'] = {
        mode: {phase: {key: statistics.median(p[key] for r in report['measurements'] if r['mode'] == mode
                                               for p in r['phases'] if p['name'] == phase)
                        for key in ('wall_ms', 'thread_cpu_ms')} for phase in PHASES}
        for mode in MODES[1:]}
    report['prefill_burst_medians'] = {i: dict(ttft_ms=statistics.median(
        r['ttft_ms'] for r in report['measurements'] if r['mode'] == 'observed_prefill' and r['burst_index'] == i))
        for i in range(1, 4)}
    report['status'] = 'TTFT_BOUNDARY_DIAGNOSTIC_COMPLETE_NOT_CANDIDATE_OR_OFFICIAL_SCORE'
    print('TTFT_BOUNDARY_MEDIANS ' + json.dumps(report['medians']), flush=True)
    print('TTFT_BOUNDARY_PHASE_MEDIANS ' + json.dumps(report['observed_phase_medians']), flush=True)
    print('TTFT_BOUNDARY_BURST_MEDIANS ' + json.dumps(report['prefill_burst_medians']), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--code-root', default=str(Path(__file__).resolve().parent.parent))
    root = Path(parser.parse_args().code_root).resolve()
    (root / 'logs').mkdir(exist_ok=True)
    out_dir = Path(tempfile.mkdtemp(prefix='ttft-boundary-', dir=root / 'logs'))
    print(f'Experiment directory: {out_dir}', flush=True)
    report = dict(status='FAIL', stage='prepare',
                  scope='Frozen e9 path, B[0], lane0 owner/stream, lane1 idle; original full controls and host-phase observations',
                  interpretation='Diagnostic overhead only; host submission/sync/GC observations do not establish pure GPU execution cost',
                  phase_scope='Wall phases partition observed prefill except reported residual; GC intervals overlap phases',
                  observer_limits='Model host phase includes backend-context entry; observation may itself trigger GC; compare native controls before attribution',
                  timing_scope='Observed replica keeps old prefill start/end positions; full total includes an extra post-TTFT prediction.item read, not a TPOT/Decode score',
                  history_scope='Mode medians mix different preceding work; native vs observed is not a matched instrumentation-overhead estimate; inspect burst 1 vs 2/3 and driver gaps',
                  gc_scope='Only lane0-thread GC is observed; no events do not rule out other-thread GC/GIL pauses; low thread CPU versus wall does not identify a GPU cause',
                  resource_scope='Boundary snapshots do not prove full-interval device exclusivity')
    runner, code = None, 2
    try:
        paths = [Path(__file__).resolve(), Path(__file__).with_name('probe_prefill.py'),
                 root / 'submission/submission.py', root / 'data/dataset_B_throughput.jsonl']
        report['sha256'] = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
        print('TTFT_BOUNDARY_SOURCE_HASHES ' + json.dumps(report['sha256']), flush=True)
        if (report['sha256'][str(paths[2])] != EXPECTED_MAIN_SHA
                or report['sha256'][str(paths[1])] != EXPECTED_COMMON_SHA):
            raise ValueError('This diagnostic requires the frozen e9 main and a9e6 shared helper; stop before model loading')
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
        module = common.load_module('ttft_boundary_submission', root / 'submission/submission.py')
        report['stage'] = 'existing_two_lane_runner_initialization'
        runner = module.create_runner(str(root / 'models/Qwen2.5-1.5B-Instruct'))
        report['graph_setup'] = runner.prefix_graph_pool.setup
        report['environment'] = dict(torch=torch.__version__, transformers=common.transformers.__version__,
                                     hip=torch.version.hip, device=torch.cuda.get_device_name(0),
                                     cpu_threads=torch.get_num_threads(), cpu_interop_threads=torch.get_num_interop_threads())
        print('TTFT_BOUNDARY_ENVIRONMENT ' + json.dumps(report['environment']), flush=True)
        common.snapshot('after_runner_initialization', report, runner)
        prompts = [json.loads(line)['prompt'] for line in paths[-1].read_text().splitlines() if line.strip()]
        if not prompts:
            raise ValueError('No B input')
        encoded = runner.tokenizer(prompts[0])['input_ids']
        report['sample'] = dict(dataset='B', row=0, prompt_len=len(encoded), full_output_limit=128)
        experiment(runner, encoded, report)
        if any(hashlib.sha256(Path(p).read_bytes()).hexdigest() != h for p, h in report['sha256'].items()):
            raise RuntimeError('Source or data changed during observation')
        code = 0
    except (Exception, KeyboardInterrupt) as exc:
        report.update(status='FAIL', error=f'{type(exc).__name__}: {exc}')
        print('TTFT_BOUNDARY_ERROR ' + report['error'], flush=True)
    finally:
        if runner is not None and runner.prefix_graph_pool is not None:
            try:
                runner.prefix_graph_pool.close()
            except (Exception, KeyboardInterrupt) as exc:
                report.update(status='FAIL', cleanup_error=f'{type(exc).__name__}: {exc}')
                code = 2
        with (out_dir / 'summary.json').open('x', encoding='utf-8') as handle:
            json.dump(report, handle, ensure_ascii=False, indent=2)
        print('TTFT_BOUNDARY_STATUS ' + report['status'] + '; stage=' + report['stage'], flush=True)
        print(f'Experiment summary: {out_dir / "summary.json"}', flush=True)
    return code


if __name__ == '__main__':
    raise SystemExit(main())
