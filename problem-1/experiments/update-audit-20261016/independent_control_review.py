#!/usr/bin/env python3
"""Execute candidate methods with scalar/list stubs; never imports torch.

This checks Python sequencing, EOS, capacity, timing boundaries, and repeated
request reset. It cannot validate GPU capture, floating point, or performance.
"""
import ast
import copy
import hashlib
import json
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
import threading

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "adapted/native_027.py"
tree = ast.parse(SOURCE.read_text())


class Clock:
    value = 0.0

    def tick(self, event):
        self.value += 1.0
        self.events.append((event, self.value))

    def perf_counter(self):
        return self.value

    def __init__(self):
        self.events = []


clock = Clock()


def flatten(value):
    if isinstance(value, list):
        return [item for row in value for item in flatten(row)]
    return [value]


class Tensor:
    def __init__(self, value):
        self.value = copy.deepcopy(value)

    def item(self):
        clock.tick("token_to_host")
        values = flatten(self.value)
        assert len(values) == 1
        return values[0]

    def copy_(self, other):
        self.value = copy.deepcopy(other.value)
        clock.tick("tensor_copy")
        return self

    def fill_(self, value):
        self.value = [value]
        clock.tick("position_fill")
        return self

    def add_(self, value):
        self.value = [x + value for x in flatten(self.value)]
        clock.tick("position_add")
        return self

    def view(self, *args):
        return self

    def unsqueeze(self, axis):
        return self


class TorchStub:
    long = object()

    @staticmethod
    def inference_mode():
        return lambda method: method

    @staticmethod
    def tensor(value, **kwargs):
        clock.tick("input_tensor")
        return Tensor(value)

    @staticmethod
    def arange(count, **kwargs):
        clock.tick("position_tensor")
        return Tensor(list(range(count)))


namespace = dict(torch=TorchStub, threading=threading, time=clock,
                 sdpa_kernel=lambda *args: nullcontext(),
                 SDPBackend=SimpleNamespace(MATH="math"))
selection = {
    "ExactPrefixGraph": {"supports", "generate_encoded", "_step"},
    "PrefillGraphBank": {"__init__", "_owner", "_step", "_prefill", "generate_encoded"},
}
nodes = []
for node in tree.body:
    if isinstance(node, ast.ClassDef) and node.name in selection:
        node.body = [method for method in node.body
                     if isinstance(method, ast.FunctionDef)
                     and method.name in selection[node.name]]
        nodes.append(node)
exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE), "exec"), namespace)
Graph = namespace["ExactPrefixGraph"]
Bank = namespace["PrefillGraphBank"]


class Cache:
    def __init__(self, capacity):
        self.capacity = capacity
        self.storage = [-999] * capacity
        self.past = self.visible = 0

    def reset(self, clear=True):
        clock.tick("cache_reset")
        self.past = self.visible = 0
        if clear:
            self.storage[:] = [-999] * self.capacity

    def prepare(self, past, visible):
        assert 0 <= past < visible <= self.capacity
        self.past, self.visible = past, visible
        clock.tick("cache_prepare")


class Logits:
    def __init__(self, token):
        self.token = token

    def __getitem__(self, key):
        return self

    def argmax(self, axis):
        return Tensor([[self.token]])


def next_token(prefix):
    # Deliberately depends on the complete visible prefix and its length.
    return (sum(prefix) * 7 + prefix[-1] * 3 + len(prefix)) % 97


def oracle(encoded, count, eos, semantics):
    prefix, tokens = encoded[:], []
    for index in range(count + (semantics == "legacy_baseline")):
        token = next_token(prefix)
        prefix.append(token)
        if semantics == "legacy_baseline" and index == 0:
            continue
        tokens.append(token)
        if token == eos:
            break
    return tokens


class Model:
    def __init__(self):
        self.calls = []

    def __call__(self, input_ids, cache_position, past_key_values, **kwargs):
        ids, positions = flatten(input_ids.value), flatten(cache_position.value)
        cache = past_key_values
        assert len(ids) == len(positions)
        assert positions == list(range(cache.past, cache.visible))
        for position, token in zip(positions, ids):
            cache.storage[position] = token
        prefix = cache.storage[:cache.visible]
        assert -999 not in prefix
        self.calls.append((cache.past, cache.visible, tuple(ids)))
        clock.tick("model")
        return SimpleNamespace(logits=Logits(next_token(prefix)))


class Replay:
    def __init__(self, callback, label):
        self.callback, self.label = callback, label
        self.calls = 0

    def replay(self):
        self.calls += 1
        clock.tick(self.label)
        self.callback()


def make(semantics="standard", eos=1000):
    graph = Graph.__new__(Graph)
    graph.runner = SimpleNamespace(
        semantics=semantics,
        tokenizer=SimpleNamespace(eos_token_id=eos,
                                  decode=lambda toks, **kw: str(toks)),
        _sync=lambda: clock.tick("sync"))
    graph.device = "stub"
    graph.model = Model()
    graph.capacity, graph.clear_kv = 192, False
    graph.cache = Cache(192)
    graph.token, graph.position = Tensor([[0]]), Tensor([0])
    graph.graphs = {position: Replay(lambda p=position: graph._step(p), "decode_replay")
                    for position in range(1, 192)}
    bank = Bank(graph)
    bank.inputs = {width: Tensor([[0] * width]) for width in range(1, 65)}
    bank.positions = {width: Tensor(list(range(width))) for width in range(1, 65)}
    bank.graphs = {width: Replay(lambda w=width: bank._step(w), "prefill_replay")
                   for width in range(1, 65)}
    return graph, bank


checks = []


def check(name, condition):
    assert condition, name
    checks.append(name)


for semantics in ("standard", "legacy_baseline"):
    graph, bank = make(semantics)
    for width, count in ((1, 1), (1, 8), (64, 1), (64, 128), (65, 1), (65, 127)):
        encoded = [index % 89 + 1 for index in range(width)]
        before = len(graph.model.calls)
        row = bank.generate_encoded(encoded, count)
        check(f"{semantics}_width{width}_count{count}_tokens",
              row["tokens"] == oracle(encoded, count, 1000, semantics))
        expected_calls = count + (semantics == "legacy_baseline")
        check(f"{semantics}_width{width}_count{count}_calls",
              len(graph.model.calls) - before == expected_calls)
        check(f"{semantics}_width{width}_count{count}_time",
              0 < row["ttft_s"] <= row["total_s"])
    # Cache contamination: long -> short -> same prompt with different count.
    for encoded, count in ((list(range(64)), 100), ([4], 1), ([17, 4], 9), ([4], 3)):
        row = bank.generate_encoded(encoded, count)
        check(f"{semantics}_repeat{len(checks)}", row["tokens"] == oracle(encoded, count, 1000, semantics))
    for width in (1, 64, 65):
        try:
            bank.generate_encoded([2] * width, 0)
        except ValueError:
            pass
        else:
            raise AssertionError("count0 must be routed away by supports")
        check(f"{semantics}_count0_width{width}_rejected", not graph.supports([2] * width, 0))

graph, bank = make()
for width in (1, 64, 65, 191, 192):
    count = 193 - width
    check(f"capacity_accept_width{width}", graph.supports([2] * width, count))
    check(f"capacity_reject_width{width}", not graph.supports([2] * width, count + 1))
    row = bank.generate_encoded([2] * width, count)
    check(f"capacity_output_width{width}", row["tokens"] == oracle([2] * width, count, 1000, "standard"))

for eos_index in (0, 3, 8):
    encoded = [3, 8, 2]
    baseline = oracle(encoded, 16, 1000, "standard")
    eos = baseline[eos_index]
    # This sequence has no duplicated EOS before the selected boundary.
    assert eos not in baseline[:eos_index]
    graph, bank = make(eos=eos)
    row = bank.generate_encoded(encoded, 16)
    check(f"eos_index{eos_index}_included", row["tokens"] == baseline[:eos_index + 1])
    check(f"eos_index{eos_index}_no_extra_decode", len(graph.model.calls) == eos_index + 1)

# Independent source check: unchanged methods retain original syntax/behavior.
frozen_tree = ast.parse((ROOT / "frozen/native_027.py").read_text())
candidate_tree = ast.parse(SOURCE.read_text())
def methods(parsed):
    return {(node.name, method.name): ast.dump(method, include_attributes=False)
            for node in parsed.body if isinstance(node, ast.ClassDef)
            for method in node.body if isinstance(method, ast.FunctionDef)}
old, new = methods(frozen_tree), methods(candidate_tree)
changed = [f"{cls}.{method}" for (cls, method) in new if old[(cls, method)] != new[(cls, method)]]
check("only_expected_methods_changed", changed == ["PrefillGraphBank.__init__", "PrefillGraphBank.generate_encoded",
      "ExactPrefixGraphPool.__init__", "BatchedGreedyRunner.__init__"])

result = dict(status="PASS_CONTROL_FLOW_ONLY", candidate_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
              checks=len(checks), passed=checks, changed_methods=changed,
              limitations=["No torch import or tensor arithmetic", "No GPU capture/replay execution",
                           "No FP16 or reference-token validation", "No timing/performance measurement",
                           "count0 bank rejection relies on public pool routing to dynamic zero-result method"])
(ROOT / "independent-control-review.json").write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps({key: value for key, value in result.items() if key != "passed"}, indent=2))
