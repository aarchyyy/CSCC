"""Isolated single-request StaticCache/Graph feasibility experiment.

Not a submission. No batching, weight changes, answer replay or dependency installs.
Stops on output mismatch. Setup and steady-state timings are reported separately.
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
from transformers.cache_utils import StaticCache


class StaticProbe:
    @torch.inference_mode()
    def __init__(self, runner, capacity=256):
        self.runner = runner
        self.model, self.device = runner.model, runner.device
        self.capacity = capacity
        if getattr(self.model.config, 'sliding_window', None) is not None:
            raise ValueError('This minimal probe requires full attention, not sliding window')
        self.cache = StaticCache(self.model.config, batch_size=1,
                                 max_cache_len=capacity, device=self.device,
                                 dtype=next(self.model.parameters()).dtype)
        self.token = torch.zeros((1, 1), dtype=torch.long, device=self.device)
        self.position = torch.zeros(1, dtype=torch.long, device=self.device)
        self.mask = torch.ones((1, capacity), dtype=torch.long, device=self.device)
        self.graph = None

    def _step(self):
        # No host reads or dynamic shapes in capture. Input/output storage and
        # cache addresses stay stable. The graph advances its own cache position.
        out = self.model(input_ids=self.token, attention_mask=self.mask,
                         position_ids=self.position.view(1, 1),
                         cache_position=self.position, past_key_values=self.cache,
                         use_cache=True, num_logits_to_keep=1)
        self.token.copy_(out.logits[:, -1:].argmax(-1))
        self.position.add_(1)

    @torch.inference_mode()
    def capture(self):
        if self.device.type != 'cuda':
            raise RuntimeError('Graph capture requires the actual DCU runtime')
        self.runner._sync()
        started = time.perf_counter()
        side = torch.cuda.Stream()
        side.wait_stream(torch.cuda.current_stream())
        with torch.cuda.stream(side), sdpa_kernel(SDPBackend.MATH):
            self.cache.reset()
            self.token.zero_()
            self.position.zero_()
            for _ in range(3):
                self._step()
        torch.cuda.current_stream().wait_stream(side)
        self.runner._sync()
        graph = torch.cuda.CUDAGraph()
        with sdpa_kernel(SDPBackend.MATH), torch.cuda.graph(graph, stream=side):
            self._step()
        self.runner._sync()
        self.graph = graph
        return time.perf_counter() - started

    @torch.inference_mode()
    def generate(self, prompt, max_new_tokens=128, use_graph=False):
        if type(max_new_tokens) is not int or max_new_tokens < 1:
            raise ValueError('Probe requires a positive integer output limit')
        if use_graph and self.graph is None:
            raise RuntimeError('Capture must finish before replay')
        encoded = self.runner.tokenizer(prompt)['input_ids']
        width = len(encoded)
        decode_steps = max_new_tokens - (self.runner.semantics == 'standard')
        if width < 1 or width + decode_steps > self.capacity:
            raise ValueError(f'Request needs {width + decode_steps} cache slots, capacity={self.capacity}')
        ids = torch.tensor([encoded], dtype=torch.long, device=self.device)
        positions = torch.arange(width, device=self.device)
        self.runner._sync()
        started = time.perf_counter()
        # Reset is INSIDE request timing. No state from a previous prompt survives.
        self.cache.reset()
        with sdpa_kernel(SDPBackend.MATH):
            out = self.model(input_ids=ids, attention_mask=self.mask,
                             position_ids=positions.unsqueeze(0), cache_position=positions,
                             past_key_values=self.cache, use_cache=True, num_logits_to_keep=1)
            self.token.copy_(out.logits[:, -1:].argmax(-1))
            self.position.fill_(width)
            del out
            self.runner._sync()
            ttft = time.perf_counter() - started
            tokens = []
            eos = self.runner.tokenizer.eos_token_id
            if self.runner.semantics == 'standard':
                tokens.append(int(self.token.item()))
            for _ in range(decode_steps):
                if tokens and tokens[-1] == eos:
                    break
                if use_graph:
                    self.graph.replay()
                else:
                    self._step()
                tokens.append(int(self.token.item()))
            self.runner._sync()
            total = time.perf_counter() - started
        return dict(tokens=tokens, prompt_len=width, ttft_s=ttft, total_s=total,
                    text=self.runner.tokenizer.decode(tokens, skip_special_tokens=True))


def difference(expected, actual):
    if expected == actual:
        return None
    index = next((i for i, (a, b) in enumerate(zip(expected, actual)) if a != b),
                 min(len(expected), len(actual)))
    return dict(first_difference=index, expected_length=len(expected), actual_length=len(actual),
                expected=expected[max(0, index - 2):index + 3],
                actual=actual[max(0, index - 2):index + 3])


def run_experiment(runner, prompts_a, reference, prompt_b, report):
    def check(label, expected, actual):
        diff = difference(expected, actual)
        report.setdefault('checks', []).append({'check': label, 'difference': diff})
        print(f'{label}: ' + ('PASS' if diff is None else json.dumps(diff)), flush=True)
        if diff is not None:
            raise ValueError(f'Output mismatch at {label}; performance tests skipped')

    report['stage'] = 'static_cache_initialization'
    start = time.perf_counter()
    probe = StaticProbe(runner)
    runner._sync()
    report['static_setup_s'] = time.perf_counter() - start
    report['cache_capacity'] = probe.capacity
    report['stage'] = 'short_static_correctness'
    expected_short = runner.generate(prompt_b, 16)['tokens']
    check('B[0] static vs dynamic, 16 tokens', expected_short,
          probe.generate(prompt_b, 16)['tokens'])
    print('Capturing one decode step; no framework installation', flush=True)
    report['stage'] = 'graph_capture'
    report['graph_warmup_capture_s'] = probe.capture()
    print(f'GRAPH CAPTURE PASS: {report["graph_warmup_capture_s"]:.3f}s', flush=True)
    report['stage'] = 'short_graph_correctness'
    check('B[0] graph vs dynamic, 16 tokens', expected_short,
          probe.generate(prompt_b, 16, use_graph=True)['tokens'])
    # The first short sample is not enough: include original long divergences,
    # all A rows and reuse the same captured memory across changing prompts.
    report['stage'] = 'A_full_output_correctness'
    for i, (prompt, ref) in enumerate(zip(prompts_a, reference)):
        dynamic = runner.generate(prompt)['tokens']
        check(f'A[{i}] dynamic vs existing reference', ref, dynamic)
        static = probe.generate(prompt)['tokens']
        check(f'A[{i}] static vs dynamic', dynamic, static)
        graphed = probe.generate(prompt, use_graph=True)['tokens']
        check(f'A[{i}] graph vs dynamic', dynamic, graphed)
    report['stage'] = 'short_interleaved_timings'
    # Warm every mode, then rotate order to reduce simple ordering bias.
    modes = {'dynamic': runner.generate, 'static': probe.generate,
             'graph': lambda prompt, count: probe.generate(prompt, count, use_graph=True)}
    for mode in modes.values():
        check('timing warmup', expected_short, mode(prompt_b, 16)['tokens'])
    report['measurements'] = []
    for trial, order in enumerate((('dynamic', 'static', 'graph'),
                                    ('static', 'graph', 'dynamic'),
                                    ('graph', 'dynamic', 'static')), start=1):
        for name in order:
            runner._sync()
            start = time.perf_counter()
            result = modes[name](prompt_b, 16)
            runner._sync()
            wall = time.perf_counter() - start
            check(f'timing {trial} {name} tokens', expected_short, result['tokens'])
            row = dict(mode=name, trial=trial, ttft_ms=result['ttft_s'] * 1000,
                       tpot_ms=(result['total_s'] - result['ttft_s']) * 1000 / len(result['tokens']),
                       wall_ms=wall * 1000, output_tokens=len(result['tokens']))
            report['measurements'].append(row)
            print('MEASUREMENT ' + json.dumps(row), flush=True)
    report['medians'] = {name: {key: statistics.median(
        row[key] for row in report['measurements'] if row['mode'] == name)
        for key in ('ttft_ms', 'tpot_ms', 'wall_ms')} for name in modes}
    print('MEDIANS ' + json.dumps(report['medians']), flush=True)
    report['status'] = 'PROBE_PASS_NOT_OFFICIAL_SCORE'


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
    out_dir = Path(tempfile.mkdtemp(prefix='static-graph-', dir=root / 'logs'))
    print(f'Experiment directory: {out_dir}', flush=True)
    report = {'status': 'FAIL', 'stage': 'load',
              'scope': 'single request, fixed 256-slot cache; not batching, long-context or official scoring'}
    code = 2
    try:
        report['sha256'] = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
        spec = importlib.util.spec_from_file_location('candidate_graph_probe', source)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        runner = module.create_runner(str(root / 'models/Qwen2.5-1.5B-Instruct'))
        if runner.semantics != 'legacy_baseline':
            raise ValueError('Existing reference gate requires legacy_baseline')
        report['environment'] = dict(torch=torch.__version__, transformers=transformers.__version__,
                                    hip=torch.version.hip, device=torch.cuda.get_device_name(0))
        prompts_a = [json.loads(line)['prompt'] for line in paths[2].read_text().splitlines() if line.strip()]
        prompts_b = [json.loads(line)['prompt'] for line in paths[3].read_text().splitlines() if line.strip()]
        reference = json.loads(paths[4].read_text())['tokens']
        if not prompts_a or len(prompts_a) != len(reference) or not prompts_b:
            raise ValueError('Empty data or reference count mismatch; reference is never regenerated')
        run_experiment(runner, prompts_a, reference, prompts_b[0], report)
        if any(hashlib.sha256(Path(p).read_bytes()).hexdigest() != h
               for p, h in report['sha256'].items()):
            raise RuntimeError('Source/reference/data changed during experiment')
        code = 0
    except Exception as exc:
        report['status'] = 'FAIL'
        report['error'] = f'{type(exc).__name__}: {exc}'
        import traceback
        traceback.print_exc()
    finally:
        with (out_dir / 'summary.json').open('x', encoding='utf-8') as handle:
            json.dump(report, handle, ensure_ascii=False, indent=2)
        print(f'PROBE STATUS: {report["status"]}; stage={report["stage"]}', flush=True)
        print(f'Experiment summary: {out_dir / "summary.json"}', flush=True)
    return code


if __name__ == '__main__':
    raise SystemExit(main())
