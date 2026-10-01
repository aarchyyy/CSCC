"""Prefix-shaped KV/Graph development probe; main submission stays unchanged.

Depends only on existing submission.py plus installed torch/transformers.
Preallocates storage but returns contiguous, exact-length K/V to attention.
Separate graphs are needed for separate prefix lengths: never replay one graph
at a different shape. This probe captures only a short range after correctness.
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
        if self.device.type != 'cuda':
            raise RuntimeError('Actual graph capture requires DCU')
        if start_position < 1 or steps < 1 or start_position + steps > self.capacity:
            raise ValueError('Capture range exceeds capacity')
        self.runner._sync()
        started = time.perf_counter()
        side = torch.cuda.Stream()
        side.wait_stream(torch.cuda.current_stream())
        for pos in range(start_position, start_position + steps):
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
            print(f'PREFIX GRAPH captured {len(self.graphs)}/{steps}, context={pos + 1}', flush=True)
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
    # Repeated generation resets all cache tensors. Checks are outside timing;
    # no fallback, reference replay or lazy capture occurs in the measured path.
    modes = {'dynamic': runner.generate, 'prefix': probe.generate,
             'prefix_graph': lambda p, n: probe.generate(p, n, use_graph=True)}
    for name, fn in modes.items():
        check(report, f'warmup {name}', expected, fn(prompt_b, 16)['tokens'])
    report['stage'] = 'interleaved_short_timings'
    report['measurements'] = []
    order = list(modes)
    for trial in range(3):
        for name in order[trial:] + order[:trial]:
            runner._sync()
            start = time.perf_counter()
            result = modes[name](prompt_b, 16)
            runner._sync()
            wall = time.perf_counter() - start
            check(report, f'timing {trial + 1} {name}', expected, result['tokens'])
            row = dict(mode=name, trial=trial + 1, ttft_ms=result['ttft_s'] * 1000,
                       tpot_ms=(result['total_s'] - result['ttft_s']) * 1000 / len(result['tokens']),
                       wall_ms=wall * 1000)
            report['measurements'].append(row)
            print('MEASUREMENT ' + json.dumps(row), flush=True)
    report['medians'] = {name: {k: statistics.median(r[k] for r in report['measurements'] if r['mode'] == name)
                               for k in ('ttft_ms', 'tpot_ms', 'wall_ms')} for name in modes}
    print('MEDIANS ' + json.dumps(report['medians']), flush=True)
    report['status'] = 'PREFIX_PROBE_PASS_NOT_OFFICIAL_SCORE'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--code-root', default=str(Path(__file__).resolve().parent.parent))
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
    report = dict(status='FAIL', stage='load', scope='A eager-prefix correctness; B[0] 16-token graph only; not official scoring')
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
