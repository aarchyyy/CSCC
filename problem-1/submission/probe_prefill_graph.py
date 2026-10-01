"""Reversible exact-length prefill Graph candidate on the frozen e9 runner.

Capture generic lengths 1..64 on each retained lane thread, sequentially. Keep
the original model, ExactPrefixCache writes, buffers and decode graphs. Input
copy, cache preparation and prefill replay stay inside the request TTFT block.
Requires the already uploaded probe_prefill_direct.py and probe_prefill.py;
only their verification helpers are reused, not the rejected direct-KV path.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import statistics
import tempfile
import threading
import time

_spec = importlib.util.spec_from_file_location('prefill_graph_helpers', Path(__file__).with_name('probe_prefill_direct.py'))
helpers = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(helpers)
common = helpers.common
torch, sdpa_kernel, SDPBackend = common.torch, common.sdpa_kernel, common.SDPBackend
MODES = ('existing', 'prefill_graph')
KEYS = ('ttft_ms', 'tpot_ms', 'prefill_tokens_per_sec')
EXPECTED_HASHES = {
    'submission.py': 'e9cb3022713565de928a9f96f86275f85c01ba815bdcdcd837f4ef1fcae78edb',
    'probe_prefill.py': 'a9e6f704551f95bce07af23b5ba2f6075b9ad31bae9a87eee27f356dd56c08d7',
    'probe_prefill_direct.py': 'aee8ccea9be454e4b1bbd94e08bd3106cdd791b4ecf88dcd3340f9c8cb02983e',
}
_MISSING = object()


class PrefillGraphBank:
    def __init__(self, graph, max_width=64, owner_thread_id=None):
        if graph.runner.semantics != 'legacy_baseline' or graph.clear_kv:
            raise ValueError('Expected the frozen metadata-only legacy graph')
        if type(max_width) is not int or not 1 <= max_width < graph.capacity:
            raise ValueError('Invalid generic prefill width bound')
        self.graph = graph
        self.max_width = max_width
        self.owner_thread_id = threading.get_ident() if owner_thread_id is None else owner_thread_id
        self.inputs, self.positions, self.graphs = {}, {}, {}
        self.original_generate = graph.generate_encoded
        self.graph_calls = self.fallback_calls = 0

    def _owner(self):
        if threading.get_ident() != self.owner_thread_id:
            raise RuntimeError('Prefill moved away from retained capture thread')

    def _step(self, width):
        # Preserve the exact eager operations and attention shapes. Metadata
        # is prepared by capture/request code; all GPU writes are captured.
        g = self.graph
        out = g.model(input_ids=self.inputs[width], attention_mask=None,
                      position_ids=self.positions[width].unsqueeze(0), cache_position=self.positions[width],
                      past_key_values=g.cache, use_cache=True, num_logits_to_keep=1)
        g.token.copy_(out.logits[:, -1:].argmax(-1))
        g.position.fill_(width)
        del out

    @torch.inference_mode()
    def capture(self):
        self._owner()
        g = self.graph
        if g.device.type != 'cuda':
            raise RuntimeError('Real prefill Graph capture requires DCU')
        g.runner._sync()
        start = time.perf_counter()
        reserved_before = torch.cuda.memory_reserved()
        side = torch.cuda.Stream(device=g.device)
        side.wait_stream(torch.cuda.current_stream())
        for width in range(1, self.max_width + 1):
            if g.memory_info()[0] < 1024 ** 3:
                raise RuntimeError(f'Prefill Graph memory budget reached after {len(self.graphs)} shapes')
            with torch.cuda.stream(side), sdpa_kernel(SDPBackend.MATH):
                self.inputs[width] = torch.zeros((1, width), dtype=torch.long, device=g.device)
                self.positions[width] = torch.arange(width, device=g.device)
                for _ in range(3):
                    g.cache.reset(clear=False)
                    g.cache.prepare(0, width)
                    self._step(width)
            side.synchronize()
            g.cache.reset(clear=False)
            g.cache.prepare(0, width)
            captured = torch.cuda.CUDAGraph()
            # No pool-sharing token: each graph keeps its independent private
            # allocator pool, matching the established decode capture policy.
            with sdpa_kernel(SDPBackend.MATH), torch.cuda.graph(captured, stream=side):
                self._step(width)
            side.synchronize()
            self.graphs[width] = captured
            if width == 1 or width % 16 == 0 or width == self.max_width:
                print(f'Prefill Graph setup: {width}/{self.max_width}; thread={self.owner_thread_id}', flush=True)
        g.runner._sync()
        self.setup = dict(shapes=len(self.graphs), generic_width_min=1, generic_width_max=self.max_width,
                          setup_s=time.perf_counter() - start, capture_thread_id=self.owner_thread_id,
                          reserved_before_bytes=reserved_before, reserved_after_bytes=torch.cuda.memory_reserved(),
                          free_after_bytes=g.memory_info()[0])
        print('PREFILL_GRAPH_LANE_SETUP ' + json.dumps(self.setup), flush=True)

    @torch.inference_mode()
    def _prefill(self, encoded):
        self._owner()
        width = len(encoded)
        if width not in self.graphs:
            raise ValueError('Prefill input is not covered by captured generic lengths')
        g = self.graph
        # Same GPU ids construction outside TTFT as the old path. The extra
        # write into the captured input buffer is counted INSIDE TTFT.
        ids = torch.tensor([encoded], dtype=torch.long, device=g.device)
        g.runner._sync()
        start = time.perf_counter()
        g.cache.reset(clear=False)
        g.cache.prepare(0, width)
        with sdpa_kernel(SDPBackend.MATH):
            self.inputs[width].copy_(ids)
            self.graphs[width].replay()
            g.runner._sync()
            ttft = time.perf_counter() - start
        self.graph_calls += 1
        return ttft, start, width

    @torch.inference_mode()
    def generate_encoded(self, encoded, count):
        self._owner()
        if len(encoded) not in self.graphs:
            self.fallback_calls += 1
            return self.original_generate(encoded, count)
        g = self.graph
        if not g.supports(encoded, count):
            raise ValueError('Request exceeds existing decode graph capacity')
        width = len(encoded)
        if any(pos not in g.graphs for pos in range(width, width + count)):
            raise RuntimeError('Existing decode graph initialization is incomplete')
        # Keep the backend context active through prefill and all old decode
        # replays; no library setting is restored while device work is active.
        with sdpa_kernel(SDPBackend.MATH):
            ttft, start, width = self._prefill(encoded)
            tokens = []
            for step in range(count):
                if tokens and tokens[-1] == g.runner.tokenizer.eos_token_id:
                    break
                g.graphs[width + step].replay()
                tokens.append(int(g.token.item()))
            g.runner._sync()
            total = time.perf_counter() - start
        return dict(tokens=tokens, text=g.runner.tokenizer.decode(tokens, skip_special_tokens=True),
                    prompt_len=width, ttft_s=ttft, total_s=total)

    @torch.inference_mode()
    def prefill_only(self, encoded):
        ttft, _, width = self._prefill(encoded)
        g = self.graph
        prediction = int(g.token.item())
        return dict(mode='prefill_graph', prompt_len=width, ttft_s=ttft, prefill_prediction=prediction,
                    fixed_token=prediction, fixed_position=int(g.position.item()),
                    valid_kv=common.cache_snapshot(g.cache, width), worker_thread_id=threading.get_ident())


def capture_banks(runner, report):
    pool = runner.prefix_graph_pool
    before = helpers.buffer_identity(pool)
    banks = []
    start = time.perf_counter()
    report['prefill_lane_setup'] = []
    with pool._lock, sdpa_kernel(SDPBackend.MATH):
        if pool._closed:
            raise RuntimeError('Graph lane pool is closed')
        # Capture serially across lanes on the original retained threads.
        for i, executor in enumerate(pool.executors):
            def work(index=i):
                lane = pool.lanes[index]
                with pool._lane_context(lane):
                    bank = PrefillGraphBank(lane.graph, owner_thread_id=lane.capture_thread_id)
                    bank.capture()
                    return bank
            bank = executor.submit(work).result()
            banks.append(bank)
            report['prefill_lane_setup'].append(bank.setup)
    if before != helpers.buffer_identity(pool):
        raise RuntimeError('Existing decode graphs or buffers changed during prefill capture')
    report['prefill_bank_setup_s'] = time.perf_counter() - start
    print('PREFILL_GRAPH_BANK_SETUP ' + json.dumps(dict(setup_s=report['prefill_bank_setup_s'],
                                                      lanes=len(banks), shapes_per_lane=64)), flush=True)
    return banks


@contextmanager
def generation_mode(pool, banks, mode):
    if mode not in MODES or len(banks) != len(pool.lanes):
        raise ValueError('Invalid generation mode/lane count')
    if mode == 'existing':
        yield
        return
    prior = [lane.graph.__dict__.get('generate_encoded', _MISSING) for lane in pool.lanes]
    with pool._lock:
        if pool._closed:
            raise RuntimeError('Graph lane pool is closed')
        for lane, bank in zip(pool.lanes, banks):
            if bank.graph is not lane.graph or bank.owner_thread_id != lane.capture_thread_id:
                raise ValueError('Bank does not belong to the retained lane')
        for lane, bank in zip(pool.lanes, banks):
            lane.graph.generate_encoded = bank.generate_encoded
    try:
        yield
    finally:
        # The old pool waits for all lane tasks before any API return/error.
        with pool._lock:
            for lane, value in zip(pool.lanes, prior):
                if value is _MISSING:
                    delattr(lane.graph, 'generate_encoded')
                else:
                    lane.graph.generate_encoded = value


def generate(runner, banks, mode, prompts, count=128, batch=False):
    before = sum(b.graph_calls for b in banks)
    with generation_mode(runner.prefix_graph_pool, banks, mode):
        rows = runner.generate_batch(prompts, count) if batch else [runner.generate(p, count) for p in prompts]
    return rows, sum(b.graph_calls for b in banks) - before


def run_prefill_rows(runner, banks, encoded, mode):
    if mode == 'existing':
        return common.run_lane(None, runner.prefix_graph_pool, encoded, 'exact_prefix', include_cache=True)
    if mode != 'prefill_graph':
        raise ValueError('Unknown prefill mode')
    pool = runner.prefix_graph_pool

    def work():
        lane = pool.lanes[0]
        with pool._lane_context(lane):
            return [banks[0].prefill_only(ids) for ids in encoded]

    with pool._lock, sdpa_kernel(SDPBackend.MATH):
        if pool._closed:
            raise RuntimeError('Graph lane pool is closed')
        return pool.executors[0].submit(work).result()


def edge_checks(runner, banks, report):
    pool = runner.prefix_graph_pool
    token = runner.tokenizer('Hello')['input_ids'][0]
    encoded = [[token] * width for width in (1, 64, 65)]
    def run(mode):
        runner.last_batch_stats = dict(requests=3, replayed=0, prefill_replays=0, decode_replays=0)
        before = sum(b.graph_calls for b in banks)
        fallback_before = sum(b.fallback_calls for b in banks)
        with generation_mode(pool, banks, mode):
            rows = pool.generate_encoded(encoded, 16)
        return rows, sum(b.graph_calls for b in banks) - before, sum(b.fallback_calls for b in banks) - fallback_before
    old, _, _ = run('existing')
    new, calls, fallbacks = run('prefill_graph')
    if [r['tokens'] for r in old] != [r['tokens'] for r in new] or calls != 2 or fallbacks != 1:
        raise ValueError('Length 1/64 or length-65 old-prefill fallback differs')
    report.setdefault('checks', []).append(dict(label='encoded lengths 1/64/65, 16-token graph/fallback', requests=3, status='PASS'))
    print('PREFILL_GRAPH_EDGE_CHECK PASS; graph_prefills=2; old_prefill_fallbacks=1', flush=True)


def experiment(runner, banks, a, refs, b, c, report, metrics):
    pool = runner.prefix_graph_pool
    if pool is None or len(pool.lanes) != 2 or pool.clear_kv or runner.semantics != 'legacy_baseline':
        raise ValueError('Expected the frozen two-lane legacy runner')
    if not a or len(a) != len(refs) or not b or not c:
        raise ValueError('Missing A/reference/B/C inputs')
    encoded = runner.tokenizer(a + b, padding=False)['input_ids']
    if any(not pool.lanes[0].graph.supports(ids, 128) or len(ids) > 64 for ids in encoded):
        raise ValueError('Measured A/B must fit the generic 128-token prefill/decode paths')
    before = helpers.buffer_identity(pool)
    report['stage'] = 'prefill_predictions_and_all_valid_kv'
    old = run_prefill_rows(runner, banks, encoded, 'existing')
    new = run_prefill_rows(runner, banks, encoded, 'prefill_graph')
    common.compare_rows(old, new, 'A+B prefill Graph prediction and all valid KV vs existing', report)
    del old, new
    report['stage'] = 'full_output_and_edge_gates'
    for batch in (False, True):
        rows, calls = generate(runner, banks, 'prefill_graph', a, batch=batch)
        helpers.check_tokens(refs, rows, f'A prefill Graph {"batch" if batch else "single"}/reference', report, a, runner, 128)
        if calls != len(a):
            raise ValueError('A candidate prefill coverage incomplete')
    rows, _ = generate(runner, banks, 'existing', b)
    b_ref = [r['tokens'] for r in rows]
    helpers.check_tokens(b_ref, rows, 'B existing singleton live control', report, b, runner, 128)
    for batch in (False, True):
        rows, calls = generate(runner, banks, 'prefill_graph', b, batch=batch)
        helpers.check_tokens(b_ref, rows, f'B prefill Graph {"batch" if batch else "single"}/existing', report, b, runner, 128)
        if calls != len(b):
            raise ValueError('B candidate prefill coverage incomplete')
    mixed = [a[0], b[0], a[-1], b[-1], a[0]]
    for count in (1, 3, 16):
        old, _ = generate(runner, banks, 'existing', mixed, count)
        new, calls = generate(runner, banks, 'prefill_graph', mixed, count, batch=True)
        helpers.check_tokens([r['tokens'] for r in old], new, f'mixed/repeated {count} tokens', report, mixed, runner, count)
        if calls != len(mixed):
            raise ValueError('Mixed candidate prefill coverage incomplete')
    edge_checks(runner, banks, report)
    report['stage'] = 'available_C_memory_check_with_banks_resident'
    rows, calls = generate(runner, banks, 'prefill_graph', c, 256, batch=True)
    if len(rows) != len(c) or calls != 0 or any(not 0 < len(r['tokens']) <= 256 for r in rows):
        raise ValueError('Unexpected C fallback results')
    report['long_context'] = dict(requests=len(c), output_limit=256, graph_prefill_calls=calls,
                                  kv_cache_oom=False, output_tokens=[len(r['tokens']) for r in rows],
                                  scope='Memory check only with additional prefill banks resident; original dynamic path, no C token baseline comparison')
    common.snapshot('after_gates_C_and_warmup', report, runner)
    report['stage'] = 'three_paired_B_128_token_sequential_timings'
    report['measurements'] = []
    for trial in range(3):
        for mode in (MODES if trial != 1 else MODES[::-1]):
            rows, calls = generate(runner, banks, mode, b)
            helpers.check_tokens(b_ref, rows, f'timing {trial + 1} {mode}', report, b, runner, 128)
            if mode == 'prefill_graph' and calls != len(b):
                raise ValueError('Measured candidate prefill coverage incomplete')
            row = dict(trial=trial + 1, mode=mode, requests=len(rows), graph_prefill_calls=calls,
                       output_tokens=sum(len(r['tokens']) for r in rows), **metrics.compute_sequential_metrics(rows),
                       per_request=[dict(prompt_len=r['prompt_len'], output_tokens=len(r['tokens']),
                                         ttft_s=r['ttft_s'], total_s=r['total_s']) for r in rows])
            report['measurements'].append(row)
            print('PREFILL_GRAPH_MEASUREMENT ' + json.dumps(row), flush=True)
            common.snapshot(f'after_trial_{trial + 1}_{mode}', report, runner)
    if before != helpers.buffer_identity(pool):
        raise RuntimeError('Existing decode graphs, buffers or owner threads changed')
    report['decode_identity_unchanged'] = True
    report['medians'] = {mode: {k: statistics.median(r[k] for r in report['measurements'] if r['mode'] == mode)
                                for k in KEYS} for mode in MODES}
    report['paired_differences'] = [dict(trial=i, **{
        k: next(r[k] for r in report['measurements'] if r['trial'] == i and r['mode'] == 'prefill_graph')
           - next(r[k] for r in report['measurements'] if r['trial'] == i and r['mode'] == 'existing')
        for k in KEYS}) for i in range(1, 4)]
    report['status'] = 'PREFILL_GRAPH_PROBE_PASS_NOT_OFFICIAL_SCORE'
    print('PREFILL_GRAPH_MEDIANS ' + json.dumps(report['medians']), flush=True)
    print('PREFILL_GRAPH_PAIRED_DIFFERENCES ' + json.dumps(report['paired_differences']), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--code-root', default=str(Path(__file__).resolve().parent.parent))
    root = Path(parser.parse_args().code_root).resolve()
    (root / 'logs').mkdir(exist_ok=True)
    out_dir = Path(tempfile.mkdtemp(prefix='prefill-graph-', dir=root / 'logs'))
    print(f'Experiment directory: {out_dir}', flush=True)
    report = dict(status='FAIL', stage='prepare',
                  scope='Generic exact-length prefill Graph 1..64; same two lanes/cache/attention shapes and old decode graphs',
                  timing_scope='Extra fixed-input copy is inside TTFT; full B128 paired TTFT/TPOT/Prefill formulas; no new Decode score',
                  interpretation='PASS means gates/timings completed, not a stable performance win or official score',
                  resource_scope='Boundary snapshots do not establish full-interval exclusive access')
    runner, banks, code = None, [], 2
    try:
        paths = [Path(__file__).resolve(), Path(__file__).with_name('probe_prefill_direct.py'),
                 Path(__file__).with_name('probe_prefill.py'), root / 'submission/submission.py', root / 'eval/metrics.py',
                 root / 'data/dataset_A_correctness.jsonl', root / 'data/dataset_A_reference.json',
                 root / 'data/dataset_B_throughput.jsonl', root / 'data/dataset_C_longcontext.jsonl']
        report['sha256'] = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
        print('PREFILL_GRAPH_SOURCE_HASHES ' + json.dumps(report['sha256']), flush=True)
        for p, h in report['sha256'].items():
            if Path(p).name in EXPECTED_HASHES and EXPECTED_HASHES[Path(p).name] != h:
                raise ValueError('Frozen main/helper version differs; stop before model loading')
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
        module = common.load_module('prefill_graph_submission', root / 'submission/submission.py')
        metrics = common.load_module('prefill_graph_metrics', root / 'eval/metrics.py')
        report['stage'] = 'existing_two_lane_runner_initialization'
        runner = module.create_runner(str(root / 'models/Qwen2.5-1.5B-Instruct'))
        report['decode_setup'] = runner.prefix_graph_pool.setup
        report['environment'] = dict(torch=torch.__version__, transformers=common.transformers.__version__,
                                     hip=torch.version.hip, device=torch.cuda.get_device_name(0),
                                     cpu_threads=torch.get_num_threads(), cpu_interop_threads=torch.get_num_interop_threads())
        print('PREFILL_GRAPH_ENVIRONMENT ' + json.dumps(report['environment']), flush=True)
        common.snapshot('after_existing_decode_initialization', report, runner)
        report['stage'] = 'generic_prefill_bank_capture'
        banks = capture_banks(runner, report)
        common.snapshot('after_additional_prefill_capture', report, runner)
        a = [json.loads(l)['prompt'] for l in paths[-4].read_text().splitlines() if l.strip()]
        refs = json.loads(paths[-3].read_text())['tokens']
        b = [json.loads(l)['prompt'] for l in paths[-2].read_text().splitlines() if l.strip()]
        c = [json.loads(l)['prompt'] for l in paths[-1].read_text().splitlines() if l.strip()]
        report['actual_requests'] = dict(A=len(a), B=len(b), C=len(c))
        experiment(runner, banks, a, refs, b, c, report, metrics)
        if any(hashlib.sha256(Path(p).read_bytes()).hexdigest() != h for p, h in report['sha256'].items()):
            raise RuntimeError('Source or data changed during experiment')
        code = 0
    except (Exception, KeyboardInterrupt) as exc:
        report.update(status='FAIL', error=f'{type(exc).__name__}: {exc}')
        print('PREFILL_GRAPH_ERROR ' + report['error'], flush=True)
    finally:
        if runner is not None and runner.prefix_graph_pool is not None:
            try:
                runner.prefix_graph_pool.close()
            except (Exception, KeyboardInterrupt) as exc:
                report.update(status='FAIL', cleanup_error=f'{type(exc).__name__}: {exc}')
                code = 2
        with (out_dir / 'summary.json').open('x', encoding='utf-8') as handle:
            json.dump(report, handle, ensure_ascii=False, indent=2)
        print('PREFILL_GRAPH_STATUS ' + report['status'] + '; stage=' + report['stage'], flush=True)
        print(f'Experiment summary: {out_dir / "summary.json"}', flush=True)
    return code


if __name__ == '__main__':
    raise SystemExit(main())
