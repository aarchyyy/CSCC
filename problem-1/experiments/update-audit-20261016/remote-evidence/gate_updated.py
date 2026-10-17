#!/usr/bin/env python3
"""Update compatibility gates. Real model/DCU execution, no official-source edits.

Run from the independent experiment root after dumping the updated reference:
  python3 -u gate_updated.py --mode frozen-legacy
  python3 -u gate_updated.py --mode frozen-standard
  python3 -u gate_updated.py --mode adapted

The legacy audit succeeds only when its incompatibility is observed; its status
is EXPECTED_LEGACY_INCOMPATIBLE, never a correctness PASS. Other modes require A
to match. Adapted also requires full graph/batch versus dynamic-single equality.
No timings produced by this gate are claimed as performance measurements.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time
import traceback


ROOT = Path(__file__).resolve().parent
CONFIG_KEYS = (
    "TOKEN_SEMANTICS", "MAX_BATCH_SIZE", "MAX_BATCH_TOKENS", "BATCH_REPLAY",
    "BATCH_REPLAY_RTOL", "BATCH_REPLAY_LOG", "PREFIX_GRAPH", "PREFIX_GRAPH_LANES",
    "PREFIX_GRAPH_CAPACITY", "PREFIX_CLEAR_KV", "PREFIX_PREFILL_GRAPH",
)


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_local(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", required=True,
                        choices=("frozen-legacy", "frozen-standard", "adapted"))
    parser.add_argument("--model", type=Path,
                        default=ROOT / "models/Qwen2.5-1.5B-Instruct")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    model = args.model.resolve()
    output = (args.out or ROOT / "evidence" / ("gates-" + args.mode + ".json")).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)

    evidence = {
        "mode": args.mode,
        "status": "RUNNING",
        "scope": "Real-model correctness gates, not performance measurements or official ranking",
        "started_unix_s": time.time(),
        "model": str(model),
        "checks": [],
        "results": {},
        "runner_closed": False,
    }

    def save():
        temporary = output.with_name(output.name + ".tmp")
        temporary.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n")
        temporary.replace(output)

    def require(condition, label, details=None):
        evidence["checks"].append({"name": label, "passed": bool(condition), "details": details})
        save()
        if not condition:
            raise AssertionError(label + (": " + repr(details) if details is not None else ""))

    def say(label):
        print("UPDATED_GATE_PROGRESS " + label, flush=True)

    runner = None
    source_before = {}
    torch = None
    failure = None
    started = time.perf_counter()
    try:
        evidence["environment_before"] = {key: os.environ.get(key) for key in CONFIG_KEYS}
        for key in CONFIG_KEYS:
            os.environ.pop(key, None)
        if args.mode != "adapted":
            os.environ["TOKEN_SEMANTICS"] = (
                "legacy_baseline" if args.mode == "frozen-legacy" else "standard")
            os.environ["PREFIX_GRAPH"] = "0"
        evidence["effective_submission_environment"] = {
            key: os.environ.get(key) for key in CONFIG_KEYS}

        # All source imports resolve against this isolated experiment directory.
        sys.path.insert(0, str(ROOT / "eval"))
        metrics = load_local("metrics", ROOT / "eval/metrics.py")
        evaluate = load_local("updated_gate_evaluate", ROOT / "eval/evaluate.py")
        import torch as torch_module
        torch = torch_module
        require(torch.cuda.is_available() and bool(torch.version.hip), "HIP/DCU runtime available")
        require((model / "config.json").is_file(), "local unified model exists")
        data_a = ROOT / "data/dataset_A_correctness.jsonl"
        data_b = ROOT / "data/dataset_B_throughput.jsonl"
        data_c = ROOT / "data/dataset_C_longcontext.jsonl"
        ref_path = ROOT / "data/dataset_A_reference.json"
        selected = ROOT / ("adapted" if args.mode == "adapted" else "frozen")
        files = [Path(__file__).resolve(), ROOT / "eval/evaluate.py", ROOT / "eval/metrics.py",
                 ROOT / "baseline/baseline.py", data_a, data_b, data_c, ref_path]
        files.extend(sorted(path for path in selected.iterdir() if path.is_file()
                            and path.suffix in (".py", ".hip", ".so", ".json")))
        for optional in (ROOT / "input-manifest.json", ROOT / "production-before.json"):
            if optional.is_file():
                files.append(optional)
        source_before = {str(path.relative_to(ROOT)): sha(path) for path in files}
        evidence["source_sha256_before"] = source_before
        reference = json.loads(ref_path.read_text())
        evaluate.validate_reference(reference, str(model), str(data_a))
        evidence["reference_metadata"] = reference["metadata"]
        require(True, "updated reference metadata matches model/data/runtime")
        prompts_a = evaluate.load_prompts(str(data_a), 10)
        prompts_b = evaluate.load_prompts(str(data_b), 10)
        prompts_c = evaluate.load_prompts(str(data_c), 3)
        require(len(prompts_a) == 10 and len(reference["tokens"]) == 10,
                "A10 and 10 reference rows available")
        require(len(prompts_b) == 10 and len(prompts_c) == 3, "B10 and C3 available")

        def memory():
            torch.cuda.synchronize()
            free, total = torch.cuda.mem_get_info()
            return dict(allocated_bytes=torch.cuda.memory_allocated(),
                        reserved_bytes=torch.cuda.memory_reserved(),
                        max_allocated_bytes=torch.cuda.max_memory_allocated(),
                        max_reserved_bytes=torch.cuda.max_memory_reserved(),
                        device_free_bytes=free, device_total_bytes=total,
                        scope="Torch allocator peaks and discrete device free-memory snapshot")

        torch.cuda.reset_peak_memory_stats()
        evidence["memory_before_runner"] = memory()
        say("construct " + args.mode)
        build_started = time.perf_counter()
        create_runner = evaluate.load_submission(str(selected))
        runner = create_runner(str(model))
        evidence["runner_initialization_s"] = time.perf_counter() - build_started
        pool = getattr(runner, "prefix_graph_pool", None)
        evidence["setup"] = dict(
            semantics=runner.semantics,
            prefix_prefill_graph=getattr(runner, "prefix_prefill_graph", None),
            pool_setup=getattr(pool, "setup", None),
            prefill_setup=getattr(pool, "prefill_setup", None),
            final_candidate_metadata=getattr(runner, "_final_candidate_metadata", None),
        )
        evidence["memory_after_runner"] = memory()
        expected_semantics = "legacy_baseline" if args.mode == "frozen-legacy" else "standard"
        require(runner.semantics == expected_semantics, "requested token semantics active")
        if args.mode == "adapted":
            require(pool is not None and len(pool.lanes) == 2,
                    "adapted default uses exactly two graph lanes")
            require(bool(runner.prefix_prefill_graph) and bool(pool.prefill_graph)
                    and not pool.clear_kv, "adapted generic prefill and metadata-only KV reset active")
            evidence["setup"]["owners"] = [
                dict(owner_thread_id=lane.capture_thread_id,
                     prefill_owner_thread_id=lane.prefill_bank.owner_thread_id,
                     capacity=lane.graph.capacity, decode_shapes=len(lane.graph.graphs),
                     prefill_shapes=len(lane.prefill_bank.graphs)) for lane in pool.lanes]
            require(len({lane.capture_thread_id for lane in pool.lanes}) == 2
                    and all(lane.prefill_bank.owner_thread_id == lane.capture_thread_id
                            and lane.graph.capacity == 192 and len(lane.prefill_bank.graphs) == 64
                            for lane in pool.lanes), "retained owners, capacity192 and generic widths1..64")
        else:
            require(pool is None and getattr(runner, "prefix_graph", None) is None,
                    "frozen semantic audit disables all graphs")

        def public(label, prompts, count):
            say(label + " public n=" + str(len(prompts)) + " count=" + str(count))
            rows = runner.generate_batch(prompts, max_new_tokens=count)
            item = dict(prompts=prompts, max_new_tokens=count, rows=rows,
                        last_batch_stats=copy.deepcopy(runner.last_batch_stats))
            evidence["results"][label] = item
            save()
            require(len(rows) == len(prompts), label + " output row count")
            return rows, item["last_batch_stats"]

        def dynamic(label, prompts, count):
            rows, stats = [], []
            for index, prompt in enumerate(prompts):
                say(label + " dynamic " + str(index + 1) + "/" + str(len(prompts)))
                ids = runner.tokenizer([prompt], padding=False)["input_ids"][0]
                runner.last_batch_stats = dict(requests=1, replayed=0,
                    prefill_replays=0, decode_replays=0)
                # _generate_chunk is normally reached from the decorated
                # public API. Preserve its inference context for this direct
                # singleton oracle; eval() alone does not disable autograd.
                with torch.inference_mode():
                    rows.append(runner._generate_chunk([ids], count)[0])
                stats.append(copy.deepcopy(runner.last_batch_stats))
            evidence["results"][label] = dict(prompts=prompts, max_new_tokens=count,
                rows=rows, last_batch_stats=stats, path="actual _generate_chunk singleton")
            save()
            return rows

        def compare(label, actual, expected):
            mismatches = []
            if len(actual) != len(expected):
                mismatches.append(dict(error="row count", actual=len(actual), expected=len(expected)))
            for index, (row, ref_row) in enumerate(zip(actual, expected)):
                if row["tokens"] != ref_row["tokens"] or row["prompt_len"] != ref_row["prompt_len"]:
                    first = next((i for i, (a, b) in enumerate(zip(row["tokens"], ref_row["tokens"]))
                                  if a != b), min(len(row["tokens"]), len(ref_row["tokens"])))
                    mismatches.append(dict(sample_index=index, first_token_index=first,
                        actual_length=len(row["tokens"]), expected_length=len(ref_row["tokens"]),
                        actual_prompt_len=row["prompt_len"], expected_prompt_len=ref_row["prompt_len"]))
            require(not mismatches, label + " complete token equality", mismatches)

        # A is explicitly the single-request public API, not one A10 batch.
        a_rows, a_stats = [], []
        for index, prompt in enumerate(prompts_a):
            say("A single " + str(index + 1) + "/10")
            a_rows.append(runner.generate(prompt, max_new_tokens=128))
            a_stats.append(copy.deepcopy(runner.last_batch_stats))
            evidence["results"]["A10_single"] = dict(prompts=prompts_a[:index + 1],
                rows=a_rows, last_batch_stats=a_stats)
            save()
        correct = metrics.compute_correctness(reference["tokens"][:10],
            [row["tokens"] for row in a_rows], eos_token_id=reference.get("eos_token_id"))
        evidence["A_correctness"] = correct
        if args.mode == "frozen-legacy":
            require(correct["matched"] < 10, "legacy incompatibility observed as expected", correct)
            evidence["status"] = "EXPECTED_LEGACY_INCOMPATIBLE"
        else:
            require(correct["matched"] == 10, "A10 matches updated standard reference", correct)
            evidence["status"] = "FROZEN_STANDARD_DYNAMIC_A10_PASS"

        if args.mode == "adapted":
            evidence["status"] = "RUNNING"
            actual, _ = public("B10_batch", prompts_b, 128)
            expected = dynamic("B10_dynamic_single", prompts_b, 128)
            compare("B10 batch versus dynamic singleton", actual, expected)

            actual, stats = public("C3x256_public", prompts_c, 256)
            require(stats.get("dynamic_single_requests") == 3 and stats.get("graph_requests") == 0,
                    "C3x256 uses dynamic singleton fallback", stats)
            expected = dynamic("C3x256_dynamic_single", prompts_c, 256)
            compare("C3x256 fallback versus independent dynamic singleton", actual, expected)

            def width_of(prompt):
                return len(runner.tokenizer([prompt], padding=False)["input_ids"][0])

            def prompt_with_width(width):
                for unit in (" x", " a", " hello", " test", "中", "1", "."):
                    candidate = unit * width
                    if width_of(candidate) == width:
                        return candidate
                    # Handle a tokenizer which inserts a fixed BOS or merges
                    # the first unit differently, while retaining real text IO.
                    for count in (width - 2, width - 1, width + 1, width + 2):
                        candidate = unit * count
                        if width_of(candidate) == width:
                            return candidate
                raise RuntimeError("Cannot synthesize exact token width " + str(width))

            p64, p65, p190 = [prompt_with_width(width) for width in (64, 65, 190)]
            evidence["synthetic_prompt_widths"] = {"width64": width_of(p64),
                "width65": width_of(p65), "width190": width_of(p190)}
            actual, stats = public("prefill_width64_65", [p64, p65], 3)
            require(stats.get("graph_requests") == 2 and stats.get("prefill_graph_requests") == 1
                    and stats.get("prefill_eager_requests") == 1,
                    "width64 prefill graph and width65 eager prefill", stats)
            compare("width64/65", actual, dynamic("width64_65_dynamic", [p64, p65], 3))
            for count, graph_count in ((3, 1), (4, 0)):
                label = "capacity192_count" + str(count)
                actual, stats = public(label, [p190], count)
                require(stats.get("graph_requests") == graph_count
                        and stats.get("dynamic_single_requests") == 1 - graph_count,
                        label + " expected graph/fallback boundary", stats)
                compare(label, actual, dynamic(label + "_dynamic", [p190], count))

            for count in (0, 1, 3, 16):
                label = "short_count" + str(count)
                actual, _ = public(label, [prompts_a[0]], count)
                compare(label, actual, dynamic(label + "_dynamic", [prompts_a[0]], count))

            mixed = [p65, prompts_a[0], p64, prompts_a[0]]
            actual, _ = public("mixed_repeated", mixed, 3)
            compare("mixed repeated order and KV reuse", actual,
                    dynamic("mixed_repeated_dynamic", mixed, 3))

            owners = [prompts_a[0], prompts_a[6]]
            owner_refs = dynamic("owner_swap_dynamic", owners, 128)
            for reverse in (False, True):
                items = owners[::-1] if reverse else owners
                refs = owner_refs[::-1] if reverse else owner_refs
                label = "owner_swap_reversed" if reverse else "owner_swap_forward"
                actual, stats = public(label, items, 128)
                require(stats.get("graph_requests") == 2 and stats.get("graph_lanes") == 2,
                        label + " exercises both retained owners", stats)
                compare(label, actual, refs)

            # Temporarily choose the actual prefill candidate as EOS, thereby
            # testing first-token EOS on both graph owners without fake logits.
            prefill = dynamic("eos_prefill_probe", [prompts_a[0]], 1)[0]["tokens"][0]
            previous_eos = runner.tokenizer.eos_token_id
            evidence["forced_eos"] = dict(original=previous_eos, temporary=prefill, restored=False)
            try:
                runner.tokenizer.eos_token_id = prefill
                actual, _ = public("forced_prefill_eos_public", [prompts_a[0]] * 2, 16)
                expected = dynamic("forced_prefill_eos_dynamic", [prompts_a[0]] * 2, 16)
                require(all(row["tokens"] == [prefill] for row in actual + expected),
                        "first prefill token EOS stops immediately on both lanes and dynamic")
                compare("forced first-token EOS", actual, expected)
            finally:
                runner.tokenizer.eos_token_id = previous_eos
                evidence["forced_eos"]["restored"] = runner.tokenizer.eos_token_id == previous_eos
                save()
            require(evidence["forced_eos"]["restored"], "tokenizer EOS restored")
            evidence["status"] = "ADAPTED_ALL_CORRECTNESS_GATES_PASS"
        evidence["memory_after_gates"] = memory()
    except BaseException as exc:
        failure = exc
        evidence["status"] = "FAIL"
        evidence["error"] = repr(exc)
        evidence["traceback"] = traceback.format_exc()
        print(evidence["traceback"], file=sys.stderr, flush=True)
    finally:
        if runner is not None:
            try:
                runner.close()
                evidence["runner_closed"] = True
                evidence["pool_closed"] = getattr(getattr(runner, "prefix_graph_pool", None), "_closed", None)
            except BaseException as exc:
                failure = failure or exc
                evidence["close_error"] = traceback.format_exc()
                evidence["status"] = "FAIL"
        if source_before:
            try:
                after = {relative: sha(ROOT / relative) for relative in source_before}
                evidence["source_sha256_after"] = after
                evidence["sources_data_reference_unchanged"] = after == source_before
                if after != source_before:
                    failure = failure or RuntimeError("Source/data/reference changed during gates")
                    evidence["status"] = "FAIL"
            except BaseException as exc:
                failure = failure or exc
                evidence["source_check_error"] = traceback.format_exc()
                evidence["status"] = "FAIL"
        evidence["elapsed_s"] = time.perf_counter() - started
        evidence["ended_unix_s"] = time.time()
        save()
    print("UPDATED_GATE_STATUS " + json.dumps(dict(mode=args.mode, status=evidence["status"],
        A_correctness=evidence.get("A_correctness"), checks=len(evidence["checks"]),
        runner_closed=evidence["runner_closed"], output=str(output)), ensure_ascii=False), flush=True)
    return 1 if failure is not None else 0


if __name__ == "__main__":
    raise SystemExit(main())
