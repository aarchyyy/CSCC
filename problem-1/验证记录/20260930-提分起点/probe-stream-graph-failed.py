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
import statistics
import tempfile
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
    def __init__(self, runner, module, capacity=192):
        if runner.device.type != 'cuda':
            raise RuntimeError('This experiment requires DCU')
        if any('dynamic' in getattr(m, 'rope_type', '') for m in runner.model.modules()):
            raise ValueError('Concurrent probe requires immutable RoPE buffers')
        if getattr(runner, 'prefix_graph', None) is not None:
            raise ValueError('Set PREFIX_GRAPH=0; probe constructs exactly two lane graphs')
        self.runner, self.lanes = runner, []
        runner._sync()
        started = time.perf_counter()
        for lane_index in range(2):
            stream = torch.cuda.Stream(device=runner.device)
            proxy = SimpleNamespace(model=runner.model, tokenizer=runner.tokenizer,
                                    semantics=runner.semantics, device=runner.device,
                                    _sync=stream.synchronize)
            print(f'STREAM LANE {lane_index + 1}/2 initializing', flush=True)
            with torch.cuda.stream(stream):
                graph = module.ExactPrefixGraph(proxy, capacity, clear_kv=False)
                graph.capture()
            self.lanes.append(Lane(graph, stream))
        self.setup_s = time.perf_counter() - started
        self.executor = ThreadPoolExecutor(max_workers=2)
        print(f'STREAM GRAPH SETUP: {self.setup_s:.3f}s for two independent lanes', flush=True)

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
                groups = [self._worker(0, indexed, max_new_tokens)]
            else:
                futures = [self.executor.submit(self._worker, i, indexed[i::active], max_new_tokens)
                           for i in range(active)]
                wait(futures)
                groups = [future.result() for future in futures]
            for group in groups:
                for index, row in group:
                    results[index] = row
        return results

    def close(self):
        self.executor.shutdown(wait=True)


def check(report, label, expected, rows):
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
    if failures:
        raise ValueError(f'Mismatch at {label}; performance tests skipped')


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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--code-root', default=str(Path(__file__).resolve().parent.parent))
    args = parser.parse_args()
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
    pool, code = None, 2
    try:
        report['sha256'] = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
        spec = importlib.util.spec_from_file_location('stream_candidate', paths[0])
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        runner = module.create_runner(str(root / 'models/Qwen2.5-1.5B-Instruct'))
        if runner.semantics != 'legacy_baseline':
            raise ValueError('Reference gate requires legacy_baseline')
        a = [json.loads(line)['prompt'] for line in paths[2].read_text().splitlines() if line.strip()]
        refs = json.loads(paths[3].read_text())['tokens']
        b = [json.loads(line)['prompt'] for line in paths[4].read_text().splitlines() if line.strip()]
        if not a or len(a) != len(refs) or len(b) < 2:
            raise ValueError('Dataset/reference count mismatch')
        report['environment'] = dict(torch=torch.__version__, transformers=transformers.__version__,
                                    hip=torch.version.hip, device=torch.cuda.get_device_name(0))
        report['stage'] = 'two_lane_initialization'
        pool = StreamGraphPool(runner, module)
        report['setup_s'] = pool.setup_s
        report['lane_setup'] = [lane.graph.setup for lane in pool.lanes]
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
