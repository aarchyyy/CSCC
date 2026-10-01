"""Prefix-shaped KV/Graph development probe; main submission stays unchanged.

Depends only on existing submission.py plus installed torch/transformers.
Preallocates storage but returns contiguous, exact-length K/V to attention.
Separate graphs are needed for separate prefix lengths: never replay one graph
at a different shape. Default: short probe; --full: A/B 128-token validation.
--reset-ablation compares submission dynamic / graph clear / metadata reset.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import statistics
import tempfile
import time

import torch
import transformers
from torch.nn.attention import SDPBackend, sdpa_kernel
from transformers.cache_utils import Cache, StaticCache


def cuda_memory_info(device):
    # Torch 2.4.1 mem_get_info does not resolve an index-less torch.device.
    index = device.index if device.index is not None else torch.cuda.current_device()
    return torch.cuda.mem_get_info(index)


class PrefixCache(Cache):
    def __init__(self, storage):
        super().__init__()
        self.storage = storage
        self.past_length = 0
        self.visible_length = 0

    def prepare(self, past_length, visible_length):
        if not 0 <= past_length < visible_length <= self.storage.max_cache_len:
            raise ValueError('Invalid prefix cache lengths')
        self.past_length, self.visible_length = past_length, visible_length

    def get_seq_length(self, layer_idx=0):
        return self.past_length

    def get_max_cache_shape(self):
        return self.storage.max_cache_len

    def update(self, key_states, value_states, layer_idx, cache_kwargs=None):
        k, v = self.storage.update(key_states, value_states, layer_idx, cache_kwargs)
        # DynamicCache.cat produces contiguous K/V. Preserve that layout as well
        # as its logical length; the copy cost is real and remains in timing.
        return (k[:, :, :self.visible_length, :].contiguous(),
                v[:, :, :self.visible_length, :].contiguous())

    def reset(self):
        self.storage.reset()
        self.past_length = self.visible_length = 0


class PrefixProbe:
    @torch.inference_mode()
    def __init__(self, runner, capacity=256):
        self.runner, self.model, self.device = runner, runner.model, runner.device
        if getattr(self.model.config, 'sliding_window', None) is not None:
            raise ValueError('Probe requires full attention')
        self.capacity = capacity
        storage = StaticCache(self.model.config, batch_size=1, max_cache_len=capacity,
                              device=self.device, dtype=next(self.model.parameters()).dtype)
        self.cache = PrefixCache(storage)
        self.token = torch.zeros((1, 1), dtype=torch.long, device=self.device)
        self.position = torch.zeros(1, dtype=torch.long, device=self.device)
        self.graphs = {}

    def _step(self, past_length):
        self.cache.prepare(past_length, past_length + 1)
        # No padding: Qwen SDPA also drops the original all-ones dynamic mask.
        # None avoids a tensor-to-host all(mask) decision during capture.
        out = self.model(input_ids=self.token, attention_mask=None,
                         position_ids=self.position.view(1, 1),
                         cache_position=self.position, past_key_values=self.cache,
                         use_cache=True, num_logits_to_keep=1)
        self.token.copy_(out.logits[:, -1:].argmax(-1))
        self.position.add_(1)

    @torch.inference_mode()
    def capture_range(self, start_position, steps):
        if start_position < 1 or steps < 1 or start_position + steps > self.capacity:
            raise ValueError('Capture range exceeds capacity')
        return self.capture_positions(range(start_position, start_position + steps))

    @torch.inference_mode()
    def capture_positions(self, positions):
        if self.device.type != 'cuda':
            raise RuntimeError('Actual graph capture requires DCU')
        positions = sorted(set(positions))
        if not positions or positions[0] < 1 or positions[-1] >= self.capacity:
            raise ValueError('Capture positions exceed capacity')
        pending = [pos for pos in positions if pos not in self.graphs]
        self.runner._sync()
        started = time.perf_counter()
        side = torch.cuda.Stream()
        side.wait_stream(torch.cuda.current_stream())
        for i, pos in enumerate(pending, 1):
            # Separate private graph pools retain memory. Stop before consuming
            # the last GiB; this is a development budget, not an OOM guarantee.
            free_bytes, _ = cuda_memory_info(self.device)
            if free_bytes < 1024 ** 3:
                raise RuntimeError(f'Graph memory budget reached: captured={len(self.graphs)}, '
                                   f'free_bytes={free_bytes}; performance tests skipped')
            with torch.cuda.stream(side), sdpa_kernel(SDPBackend.MATH):
                for _ in range(3):
                    self.position.fill_(pos)
                    self.token.zero_()
                    self._step(pos)
                self.position.fill_(pos)
                self.token.zero_()
            side.synchronize()
            graph = torch.cuda.CUDAGraph()
            with sdpa_kernel(SDPBackend.MATH), torch.cuda.graph(graph, stream=side):
                self._step(pos)
            side.synchronize()
            self.graphs[pos] = graph
            if i == 1 or i % 8 == 0 or i == len(pending):
                print(f'PREFIX GRAPH captured {i}/{len(pending)}, context={pos + 1}', flush=True)
        self.runner._sync()
        return time.perf_counter() - started

    @torch.inference_mode()
    def generate(self, prompt, max_new_tokens=128, use_graph=False):
        if type(max_new_tokens) is not int or max_new_tokens < 1:
            raise ValueError('Probe requires a positive output limit')
        encoded = self.runner.tokenizer(prompt)['input_ids']
        width = len(encoded)
        steps = max_new_tokens - (self.runner.semantics == 'standard')
        if width < 1 or width + steps > self.capacity:
            raise ValueError('Request exceeds prefix probe capacity')
        if use_graph and any(pos not in self.graphs for pos in range(width, width + steps)):
            raise ValueError('Required graph shapes have not been captured')
        ids = torch.tensor([encoded], dtype=torch.long, device=self.device)
        positions = torch.arange(width, device=self.device)
        self.runner._sync()
        start = time.perf_counter()
        self.cache.reset()
        self.cache.prepare(0, width)
        with sdpa_kernel(SDPBackend.MATH):
            out = self.model(input_ids=ids, attention_mask=None,
                             position_ids=positions.unsqueeze(0), cache_position=positions,
                             past_key_values=self.cache, use_cache=True, num_logits_to_keep=1)
            self.token.copy_(out.logits[:, -1:].argmax(-1))
            self.position.fill_(width)
            del out
            self.runner._sync()
            ttft = time.perf_counter() - start
            tokens = []
            if self.runner.semantics == 'standard':
                tokens.append(int(self.token.item()))
            for step in range(steps):
                if tokens and tokens[-1] == self.runner.tokenizer.eos_token_id:
                    break
                if use_graph:
                    self.graphs[width + step].replay()
                else:
                    self._step(width + step)
                tokens.append(int(self.token.item()))
            self.runner._sync()
            total = time.perf_counter() - start
        return dict(tokens=tokens, text=self.runner.tokenizer.decode(tokens, skip_special_tokens=True),
                    prompt_len=width, ttft_s=ttft, total_s=total)


def check(report, label, expected, actual):
    diff = None
    if expected != actual:
        i = next((i for i, (a, b) in enumerate(zip(expected, actual)) if a != b),
                 min(len(expected), len(actual)))
        diff = dict(first_difference=i, expected_length=len(expected), actual_length=len(actual),
                    expected=expected[max(0, i - 2):i + 3], actual=actual[max(0, i - 2):i + 3])
    report.setdefault('checks', []).append(dict(check=label, difference=diff))
    print(label + ': ' + ('PASS' if diff is None else json.dumps(diff)), flush=True)
    if diff is not None:
        raise ValueError(f'Mismatch at {label}; stop this candidate')


def required_positions(runner, prompts, max_new_tokens, capacity):
    steps = max_new_tokens - (runner.semantics == 'standard')
    positions = set()
    for prompt in prompts:
        width = len(runner.tokenizer(prompt)['input_ids'])
        if width < 1 or width + steps > capacity:
            raise ValueError(f'Request exceeds prefix probe capacity: width={width}, steps={steps}')
        positions.update(range(width, width + steps))
    if not positions:
        raise ValueError('No decode shapes requested')
    return sorted(positions)


def measure(runner, modes, prompt, expected, count, report):
    # Every generation resets request state. Checks are outside timing;
    # no fallback, reference replay or lazy capture occurs in the measured path.
    for name, fn in modes.items():
        check(report, f'warmup {name}', expected, fn(prompt, count)['tokens'])
    report['stage'] = f'interleaved_{count}_token_timings'
    report['measurements'] = []
    order = list(modes)
    for trial in range(3):
        offset = trial % len(order)
        for name in order[offset:] + order[:offset]:
            runner._sync()
            start = time.perf_counter()
            result = modes[name](prompt, count)
            runner._sync()
            wall = time.perf_counter() - start
            check(report, f'timing {trial + 1} {name}', expected, result['tokens'])
            row = dict(mode=name, trial=trial + 1, output_tokens=len(result['tokens']),
                       ttft_ms=result['ttft_s'] * 1000,
                       tpot_ms=(result['total_s'] - result['ttft_s']) * 1000 / len(result['tokens']),
                       wall_ms=wall * 1000)
            report['measurements'].append(row)
            print('MEASUREMENT ' + json.dumps(row), flush=True)
    report['medians'] = {name: {k: statistics.median(r[k] for r in report['measurements'] if r['mode'] == name)
                               for k in ('ttft_ms', 'tpot_ms', 'wall_ms')} for name in modes}
    print('MEDIANS ' + json.dumps(report['medians']), flush=True)


def experiment(runner, prompts_a, refs, prompt_b, report):
    report['stage'] = 'prefix_cache_initialization'
    probe = PrefixProbe(runner)
    report['stage'] = 'A_prefix_correctness'
    for i, (prompt, ref) in enumerate(zip(prompts_a, refs)):
        expected = runner.generate(prompt)['tokens']
        check(report, f'A[{i}] dynamic vs reference', ref, expected)
        check(report, f'A[{i}] exact-prefix vs dynamic', expected, probe.generate(prompt)['tokens'])
    report['stage'] = 'B_short_prefix_correctness'
    expected = runner.generate(prompt_b, 16)['tokens']
    check(report, 'B[0] prefix vs dynamic', expected, probe.generate(prompt_b, 16)['tokens'])
    report['stage'] = 'capture_16_prefix_shapes'
    report['allocated_before_capture_bytes'] = torch.cuda.memory_allocated()
    report['graph_setup_s'] = probe.capture_range(len(runner.tokenizer(prompt_b)['input_ids']), 16)
    report['allocated_after_capture_bytes'] = torch.cuda.memory_allocated()
    print(f'PREFIX GRAPH SETUP: {report["graph_setup_s"]:.3f}s for 16 shapes', flush=True)
    report['stage'] = 'B_short_graph_correctness'
    check(report, 'B[0] prefix-graph vs dynamic', expected,
          probe.generate(prompt_b, 16, use_graph=True)['tokens'])
    modes = {'dynamic': runner.generate, 'prefix': probe.generate,
             'prefix_graph': lambda p, n: probe.generate(p, n, use_graph=True)}
    measure(runner, modes, prompt_b, expected, 16, report)
    report['status'] = 'PREFIX_PROBE_PASS_NOT_OFFICIAL_SCORE'


def full_experiment(runner, prompts_a, refs, prompts_b, report):
    report['stage'] = 'prefix_cache_initialization'
    probe = PrefixProbe(runner)
    report['stage'] = 'B_short_prefix_correctness'
    expected = runner.generate(prompts_b[0], 16)['tokens']
    check(report, 'B[0] prefix vs dynamic, 16 tokens', expected,
          probe.generate(prompts_b[0], 16)['tokens'])
    report['stage'] = 'plan_full_prefix_shapes'
    positions = required_positions(runner, prompts_a + prompts_b, 128, probe.capacity)
    report['capture_positions'] = positions
    report['graph_shape_count'] = len(positions)
    print(f'PREFIX GRAPH PLAN: {len(positions)} shapes; context={positions[0] + 1}..{positions[-1] + 1}', flush=True)
    report['stage'] = 'capture_full_prefix_shapes'
    report['allocated_before_capture_bytes'] = torch.cuda.memory_allocated()
    report['reserved_before_capture_bytes'] = torch.cuda.memory_reserved()
    report['graph_setup_s'] = probe.capture_positions(positions)
    report['allocated_after_capture_bytes'] = torch.cuda.memory_allocated()
    report['reserved_after_capture_bytes'] = torch.cuda.memory_reserved()
    report['free_after_capture_bytes'] = cuda_memory_info(runner.device)[0]
    print('PREFIX GRAPH SETUP: ' + json.dumps({k: report[k] for k in (
        'graph_setup_s', 'graph_shape_count', 'allocated_before_capture_bytes',
        'allocated_after_capture_bytes', 'reserved_before_capture_bytes',
        'reserved_after_capture_bytes', 'free_after_capture_bytes')}), flush=True)
    report['stage'] = 'A_full_graph_correctness'
    for i, (prompt, ref) in enumerate(zip(prompts_a, refs)):
        check(report, f'A[{i}] prefix-graph vs reference, 128 tokens', ref,
              probe.generate(prompt, 128, use_graph=True)['tokens'])
    report['stage'] = 'B_full_graph_correctness'
    expected_first = None
    for i, prompt in enumerate(prompts_b):
        expected = runner.generate(prompt, 128)['tokens']
        check(report, f'B[{i}] prefix-graph vs dynamic, 128 tokens', expected,
              probe.generate(prompt, 128, use_graph=True)['tokens'])
        if i == 0:
            expected_first = expected
    modes = {'dynamic': runner.generate,
             'prefix_graph': lambda p, n: probe.generate(p, n, use_graph=True)}
    measure(runner, modes, prompts_b[0], expected_first, 128, report)
    report['status'] = 'FULL_PREFIX_PROBE_PASS_NOT_OFFICIAL_SCORE'


def reset_experiment(runner, prompts_a, refs, prompts_b, report):
    graph = getattr(runner, 'prefix_graph', None)
    if graph is None:
        raise ValueError('--reset-ablation requires PREFIX_GRAPH=1')
    report['graph_setup'] = graph.setup
    report['stage'] = 'reset_ablation_capacity_check'
    for prompt in prompts_a + prompts_b:
        if not graph.supports(runner.tokenizer(prompt)['input_ids'], 128):
            raise ValueError('All A/B requests must fit graph capacity in this ablation')
    saved_clear = graph.clear_kv

    def run(mode, prompt, count):
        runner.prefix_graph = None if mode == 'dynamic' else graph
        graph.clear_kv = mode != 'graph_metadata_reset'
        return runner.generate(prompt, count)

    try:
        report['stage'] = 'A_metadata_reset_batch_correctness'
        runner.prefix_graph = graph
        graph.clear_kv = False
        rows = runner.generate_batch(prompts_a, 128)
        if len(rows) != len(refs):
            raise ValueError('Metadata-reset batch returned wrong row count')
        for i, (ref, row) in enumerate(zip(refs, rows)):
            check(report, f'A[{i}] metadata-reset batch vs reference', ref, row['tokens'])
        report['stage'] = 'B_metadata_reset_single_correctness'
        expected_b = []
        for i, prompt in enumerate(prompts_b):
            expected = run('dynamic', prompt, 128)['tokens']
            expected_b.append(expected)
            check(report, f'B[{i}] metadata-reset vs dynamic', expected,
                  run('graph_metadata_reset', prompt, 128)['tokens'])
        modes = {name: (lambda p, n, name=name: run(name, p, n)) for name in (
            'dynamic', 'graph_clear', 'graph_metadata_reset')}
        # Same B subset as quick evaluation. One output token keeps this
        # diagnostic focused on prefill; this is not a 128-token score run.
        subset = prompts_b[:5]
        report['stage'] = 'prefill_warmup'
        for name, fn in modes.items():
            for i, prompt in enumerate(subset):
                check(report, f'prefill warmup {name} B[{i}]', expected_b[i][:1],
                      fn(prompt, 1)['tokens'])
        report['stage'] = 'prefill_reset_ablation'
        report['prefill_measurements'] = []
        order = list(modes)
        for trial in range(3):
            for name in order[trial:] + order[:trial]:
                rows = []
                for i, prompt in enumerate(subset):
                    row = modes[name](prompt, 1)
                    check(report, f'prefill timing {trial + 1} {name} B[{i}]',
                          expected_b[i][:1], row['tokens'])
                    rows.append(row)
                total_ttft = sum(r['ttft_s'] for r in rows)
                measurement = dict(mode=name, trial=trial + 1, requests=len(rows),
                                   max_new_tokens=1,
                                   ttft_ms=1000 * total_ttft / len(rows),
                                   prefill_tokens_per_sec=sum(r['prompt_len'] for r in rows) / total_ttft,
                                   individual_ttft_ms=[r['ttft_s'] * 1000 for r in rows])
                report['prefill_measurements'].append(measurement)
                print('PREFILL_ABLATION ' + json.dumps(measurement), flush=True)
        report['prefill_medians'] = {name: {
            k: statistics.median(r[k] for r in report['prefill_measurements'] if r['mode'] == name)
            for k in ('ttft_ms', 'prefill_tokens_per_sec')} for name in modes}
        print('PREFILL_MEDIANS ' + json.dumps(report['prefill_medians']), flush=True)
        measure(runner, modes, prompts_b[0], expected_b[0], 128, report)
        report['status'] = 'RESET_ABLATION_PASS_NOT_OFFICIAL_SCORE'
    finally:
        runner.prefix_graph = graph
        graph.clear_kv = saved_clear


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--code-root', default=str(Path(__file__).resolve().parent.parent))
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--full', action='store_true',
                       help='A/B all rows at 128 tokens; three paired timings on B[0]; no batch/C test')
    group.add_argument('--reset-ablation', action='store_true',
                       help='Submission reset comparison: A/B output gates, B[:5] prefill, B[0] 128-token timings')
    args = parser.parse_args()
    root = Path(args.code_root).resolve()
    source = Path(__file__).with_name('submission.py')
    paths = [source, Path(__file__).resolve(), root / 'data/dataset_A_correctness.jsonl',
             root / 'data/dataset_B_throughput.jsonl', root / 'data/dataset_A_reference.json']
    os.environ.setdefault('HF_HUB_OFFLINE', '1')
    os.environ.setdefault('TRANSFORMERS_OFFLINE', '1')
    (root / 'logs').mkdir(exist_ok=True)
    out_dir = Path(tempfile.mkdtemp(prefix='prefix-graph-', dir=root / 'logs'))
    print(f'Experiment directory: {out_dir}', flush=True)
    scope = ('A all graph/reference and B all graph/dynamic at 128 tokens; '
             'B[0] single-request timings; no batch/C test; not official scoring') if args.full else (
             'A eager-prefix correctness; B[0] 16-token graph only; not official scoring')
    if args.reset_ablation:
        scope = ('A batch metadata-reset/reference and B single metadata-reset/dynamic, 128-token gates; '
                 'B[:5] 1-token prefill and B[0] 128-token reset ablation; no C test; not official scoring')
    report = dict(status='FAIL', stage='load', scope=scope)
    code = 2
    try:
        report['sha256'] = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
        spec = importlib.util.spec_from_file_location('prefix_candidate', source)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        runner = module.create_runner(str(root / 'models/Qwen2.5-1.5B-Instruct'))
        if runner.semantics != 'legacy_baseline':
            raise ValueError('Reference gate requires legacy_baseline')
        report['environment'] = dict(torch=torch.__version__, transformers=transformers.__version__,
                                    hip=torch.version.hip, device=torch.cuda.get_device_name(0))
        a = [json.loads(s)['prompt'] for s in paths[2].read_text().splitlines() if s.strip()]
        b = [json.loads(s)['prompt'] for s in paths[3].read_text().splitlines() if s.strip()]
        refs = json.loads(paths[4].read_text())['tokens']
        if not a or not b or len(a) != len(refs):
            raise ValueError('Dataset/reference count mismatch')
        if args.reset_ablation:
            reset_experiment(runner, a, refs, b, report)
        elif args.full:
            full_experiment(runner, a, refs, b, report)
        else:
            experiment(runner, a, refs, b[0], report)
        if any(hashlib.sha256(Path(p).read_bytes()).hexdigest() != h for p, h in report['sha256'].items()):
            raise RuntimeError('Input/source changed during experiment')
        code = 0
    except Exception as exc:
        report.update(status='FAIL', error=f'{type(exc).__name__}: {exc}')
        import traceback
        traceback.print_exc()
    finally:
        with (out_dir / 'summary.json').open('x', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        print(f'PROBE STATUS: {report["status"]}; stage={report["stage"]}', flush=True)
        print(f'Experiment summary: {out_dir / "summary.json"}', flush=True)
    return code


if __name__ == '__main__':
    raise SystemExit(main())
