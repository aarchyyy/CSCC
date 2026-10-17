#!/usr/bin/env python3
"""Execute both official BaselineRunner.generate bodies with deterministic CPU fakes.

No source is changed. The imported torch/transformers dependencies are stubs;
BaselineRunner.__init__ is bypassed. This proves control flow only, not model/DCU
correctness, numerical equivalence, or speed.
"""
from __future__ import annotations

import importlib.util
import json
import sys
import types
from pathlib import Path


ROOT = Path(__file__).resolve().parents[5]
OLD = ROOT / "第二次测试/补充/(小)第一题/code"
NEW = ROOT / "CSCC/第一题更新文件/code"


class NoGrad:
    def __call__(self, function):
        return function

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


torch = types.ModuleType("torch")
torch.no_grad = lambda: NoGrad()
torch.float16 = "float16"
torch.cuda = types.SimpleNamespace(synchronize=lambda: None)
sys.modules["torch"] = torch
transformers = types.ModuleType("transformers")
transformers.AutoModelForCausalLM = object
transformers.AutoTokenizer = object
sys.modules["transformers"] = transformers


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Tensor:
    shape = (1, 3)

    def __init__(self, token=0):
        self.token = token

    def to(self, *_):
        return self

    def __getitem__(self, _):
        return self

    def argmax(self, _):
        return self

    def item(self):
        return self.token


class Tokenizer:
    eos_token_id = 99

    def __call__(self, *_, **__):
        return {"input_ids": Tensor()}

    def decode(self, tokens, **_):
        return " ".join(map(str, tokens))


class Model:
    def __init__(self, sequence):
        self.sequence = sequence
        self.calls = 0

    def __call__(self, **_):
        token = self.sequence[self.calls]
        self.calls += 1
        return types.SimpleNamespace(logits=Tensor(token), past_key_values=self.calls)


def execute(module, sequence, limit):
    runner = module.BaselineRunner.__new__(module.BaselineRunner)
    runner.tokenizer = Tokenizer()
    runner.model = Model(sequence)
    result = runner.generate("same deterministic prompt", max_new_tokens=limit)
    return {"tokens": result["tokens"], "forward_calls": runner.model.calls}


def main():
    old = load("old_baseline", OLD / "baseline/baseline.py")
    new = load("new_baseline", NEW / "baseline/baseline.py")
    cases = [
        ("ordinary_3", [11, 12, 13, 14, 99], 3,
         {"tokens": [12, 13, 14], "forward_calls": 4},
         {"tokens": [11, 12, 13], "forward_calls": 3}),
        ("prefill_is_eos", [99, 12, 13, 14, 99], 3,
         {"tokens": [12, 13, 14], "forward_calls": 4},
         {"tokens": [99], "forward_calls": 1}),
        ("second_is_eos", [11, 99, 13, 14, 99], 3,
         {"tokens": [99], "forward_calls": 2},
         {"tokens": [11, 99], "forward_calls": 2}),
        ("one_requested", [11, 12, 13], 1,
         {"tokens": [12], "forward_calls": 2},
         {"tokens": [11], "forward_calls": 1}),
        ("zero_requested", [11, 12, 13], 0,
         {"tokens": [], "forward_calls": 1},
         {"tokens": [], "forward_calls": 1}),
    ]
    evidence = {"scope": "Real official generate methods; fake tensor/model; no DCU/performance claim",
                "baseline_cases": []}
    for name, seq, limit, expected_old, expected_new in cases:
        actual_old, actual_new = execute(old, seq, limit), execute(new, seq, limit)
        assert actual_old == expected_old, (name, actual_old)
        assert actual_new == expected_new, (name, actual_new)
        evidence["baseline_cases"].append(dict(name=name, model_outputs=seq,
            max_new_tokens=limit, old=actual_old, new=actual_new, passed=True))

    old_metrics = load("old_metrics", OLD / "eval/metrics.py")
    new_metrics = load("new_metrics", NEW / "eval/metrics.py")
    rows = [{"tokens": [11, 12, 13, 14], "prompt_len": 10,
             "ttft_s": .1, "total_s": .4}]
    old_perf = old_metrics.compute_sequential_metrics(rows)
    new_perf = new_metrics.compute_sequential_metrics(rows)
    assert abs(old_perf["tpot_ms"] - 75) < 1e-9
    assert abs(new_perf["tpot_ms"] - 100) < 1e-9
    evidence["tpot_identical_timing_example"] = dict(input=rows, old=old_perf, new=new_perf)
    mismatch = new_metrics.compute_correctness([[11, 12, 13]], [[12, 13, 14]], 99)
    assert mismatch["matched"] == 0
    assert mismatch["first_mismatches"][0]["first_token_index"] == 0
    evidence["new_correctness_diagnostic"] = mismatch
    evidence["status"] = "CPU_CONTROL_FLOW_REPRODUCED_7_CHECKS_PASS"
    print(json.dumps(evidence, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
