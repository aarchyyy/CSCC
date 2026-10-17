#!/usr/bin/env python3
"""Screen the frozen RoPE runner's existing standard-mode real batch path.

Caller must hold the shared GPU lock and run this in a fresh process. This
script neither changes production files nor regenerates the isolated reference.
A10 is checked first. The first B10 batch API call is timed without additional
B warmup; all numerical-guard singleton recomputation stays inside that call.
One sample of throughput is screening evidence, not three-trial acceptance.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import math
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
PRODUCTION_FILES = (
    "submission.py", "candidate_support.py", "native_027.py", "rope_exact.py",
    "rope_exact.hip", "rope_exact.so", "rope_exact.build.json",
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
    parser.add_argument("--model", type=Path,
                        default=ROOT / "models/Qwen2.5-1.5B-Instruct")
    parser.add_argument("--out", type=Path,
                        default=ROOT / "evidence/standard-real-batch-screen.json")
    args = parser.parse_args()
    output = args.out.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    # A repeated invocation must use a new output path rather than overwrite
    # an earlier screen. The isolated script is not added to any old manifest.
    with output.open("x", encoding="utf-8") as handle:
        handle.write("{}\n")
    model = args.model.resolve()
    report = dict(status="RUNNING", stage="preflight", checks=[], results={},
        scope="One real-batch throughput screen; not three-trial acceptance or official ranking",
        timing_scope="First B10 generate_batch API wall after A10; includes tokenization, guard checks and all recomputation",
        additional_B_warmup=False, model=str(model), runner_closed=False,
        B_throughput_valid_only_for_screening=False,
        source_sha256_before={}, started_unix_s=time.time())

    def save():
        temporary = output.with_name(output.name + ".tmp")
        temporary.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        temporary.replace(output)

    def require(condition, label, details=None):
        report["checks"].append(dict(name=label, passed=bool(condition), details=details))
        save()
        if not condition:
            raise AssertionError(label + (": " + repr(details) if details is not None else ""))

    def progress(label):
        print("STANDARD_BATCH_SCREEN_PROGRESS " + label, flush=True)

    def check_remote_manifest():
        path = ROOT / "remote-input-manifest.json"
        if not path.is_file():
            raise RuntimeError("Missing remote-input-manifest.json; refuse unbound remote screen")
        manifest = json.loads(path.read_text())
        for relative, expected in manifest["files"].items():
            actual = sha(ROOT / relative)
            if actual != expected:
                raise RuntimeError("Isolated input changed: " + relative)
        for category in ("original", "model"):
            for absolute, expected in manifest[category].items():
                if sha(Path(absolute)) != expected:
                    raise RuntimeError("Protected " + category + " input changed: " + absolute)

    runner = None
    original_chunk = None
    failure = None
    source_paths = []
    started = time.perf_counter()
    try:
        report["environment_before"] = {key: os.environ.get(key) for key in CONFIG_KEYS}
        for key in CONFIG_KEYS:
            os.environ.pop(key, None)
        os.environ.update(TOKEN_SEMANTICS="standard", PREFIX_GRAPH="0",
                          HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
        report["effective_submission_environment"] = {
            key: os.environ.get(key) for key in CONFIG_KEYS}
        check_remote_manifest()
        data_a = ROOT / "data/dataset_A_correctness.jsonl"
        data_b = ROOT / "data/dataset_B_throughput.jsonl"
        data_c = ROOT / "data/dataset_C_longcontext.jsonl"
        reference_path = ROOT / "data/dataset_A_reference.json"
        source_paths = [Path(__file__).resolve(), ROOT / "remote-input-manifest.json",
            ROOT / "eval/evaluate.py", ROOT / "eval/metrics.py",
            ROOT / "baseline/baseline.py", data_a, data_b, data_c, reference_path]
        source_paths += [ROOT / "frozen" / name for name in PRODUCTION_FILES]
        report["source_sha256_before"] = {
            str(path): sha(path) for path in source_paths}
        sys.path.insert(0, str(ROOT / "eval"))
        metrics = load_local("metrics", ROOT / "eval/metrics.py")
        evaluate = load_local("standard_batch_screen_evaluate", ROOT / "eval/evaluate.py")
        import torch
        require(torch.cuda.is_available() and bool(torch.version.hip), "HIP/DCU runtime available")
        reference = json.loads(reference_path.read_text())
        evaluate.validate_reference(reference, str(model), str(data_a))
        report["reference_metadata"] = reference["metadata"]
        prompts_a = evaluate.load_prompts(str(data_a))
        prompts_b = evaluate.load_prompts(str(data_b))
        prompts_c = evaluate.load_prompts(str(data_c))
        require(len(prompts_a) == len(reference["tokens"]) == 10,
                "Exactly A10 and 10 updated reference rows")
        require(len(prompts_b) == 10 and len(prompts_c) == 3, "Exactly B10 and C3")

        report["stage"] = "construct-frozen-standard"
        progress(report["stage"])
        build_start = time.perf_counter()
        runner = evaluate.load_submission(str(ROOT / "frozen"))(str(model))
        report["runner_initialization_s"] = time.perf_counter() - build_start
        report["setup"] = dict(semantics=runner.semantics,
            max_batch_size=runner.max_batch_size, max_batch_tokens=runner.max_batch_tokens,
            batch_replay=runner.batch_replay, replay_rtol=runner.replay_rtol,
            final_candidate_metadata=getattr(runner, "_final_candidate_metadata", None))
        require(runner.semantics == "standard" and runner.prefix_graph is None
                and runner.prefix_graph_pool is None and not runner.prefix_prefill_graph,
                "Frozen standard path has no graph banks")
        require(runner.max_batch_size == 4 and runner.max_batch_tokens == 4096
                and runner.batch_replay and runner.replay_rtol == 0.002,
                "Original real batch4, token budget and numerical guard defaults retained")

        report["stage"] = "A10-single-correctness"
        a_rows, a_stats = [], []
        for index, prompt in enumerate(prompts_a):
            progress("A10 single " + str(index + 1) + "/10")
            a_rows.append(runner.generate(prompt, max_new_tokens=128))
            a_stats.append(copy.deepcopy(runner.last_batch_stats))
            report["results"]["A10_single"] = dict(rows=a_rows, last_batch_stats=a_stats)
            save()
        correctness = metrics.compute_correctness(reference["tokens"],
            [row["tokens"] for row in a_rows], eos_token_id=reference.get("eos_token_id"))
        report["A_correctness"] = correctness
        require(correctness["matched"] == correctness["total"] == 10,
                "A10 single matches updated standard reference", correctness)

        # Observe chunk sizes to prove real multirow forwards were attempted.
        # The tiny Python observation overhead is included in the API wall.
        # Recursive numerical-guard retries also pass through this observer.
        calls = []
        original_chunk = runner._generate_chunk

        def observed_chunk(encoded, count):
            calls.append(dict(batch_size=len(encoded), input_lengths=[len(ids) for ids in encoded],
                              max_new_tokens=count))
            return original_chunk(encoded, count)

        runner._generate_chunk = observed_chunk
        report["stage"] = "B10-real-batch128-screen"
        progress(report["stage"])
        try:
            torch.cuda.synchronize()
            tick = time.perf_counter()
            b_rows = runner.generate_batch(prompts_b, max_new_tokens=128)
            wall = time.perf_counter() - tick
            b_stats = copy.deepcopy(runner.last_batch_stats)
        finally:
            runner._generate_chunk = original_chunk
        throughput = metrics.compute_batch_throughput(b_rows, wall)
        report["results"]["B10_batch128"] = dict(rows=b_rows, last_batch_stats=b_stats,
            api_wall_s=wall, decode_tokens_per_sec=throughput, chunk_calls=calls,
            emitted_tokens=sum(len(row["tokens"]) for row in b_rows),
            observation_overhead="Python chunk-size collection included inside API wall")
        save()
        require(len(b_rows) == 10 and math.isfinite(wall) and wall > 0
                and math.isfinite(throughput) and throughput > 0,
                "B10 API returns ten rows and finite positive wall/throughput")
        require(any(call["batch_size"] == 4 for call in calls)
                and all(1 <= call["batch_size"] <= 4 for call in calls),
                "Actual multirow batch4 path attempted; singleton guard recomputation included", calls)

        report["stage"] = "B10-dynamic-single-oracle"
        expected, expected_stats = [], []
        with torch.inference_mode():
            for index, prompt in enumerate(prompts_b):
                progress("B10 dynamic singleton " + str(index + 1) + "/10")
                ids = runner.tokenizer([prompt], padding=False)["input_ids"][0]
                runner.last_batch_stats = dict(requests=1, replayed=0,
                    prefill_replays=0, decode_replays=0)
                expected.append(runner._generate_chunk([ids], 128)[0])
                expected_stats.append(copy.deepcopy(runner.last_batch_stats))
                report["results"]["B10_dynamic_single128"] = dict(
                    rows=expected, last_batch_stats=expected_stats,
                    path="Actual _generate_chunk singleton with torch.inference_mode")
                save()
        mismatches = []
        for index, (actual, single) in enumerate(zip(b_rows, expected)):
            if actual["tokens"] != single["tokens"] or actual["prompt_len"] != single["prompt_len"]:
                first = next((i for i, (a, b) in enumerate(zip(actual["tokens"], single["tokens"]))
                              if a != b), min(len(actual["tokens"]), len(single["tokens"])))
                mismatches.append(dict(sample_index=index, first_token_index=first,
                    actual_token=actual["tokens"][first] if first < len(actual["tokens"]) else None,
                    expected_token=single["tokens"][first] if first < len(single["tokens"]) else None,
                    actual_length=len(actual["tokens"]), expected_length=len(single["tokens"]),
                    actual_prompt_len=actual["prompt_len"], expected_prompt_len=single["prompt_len"]))
        report["B_complete_token_mismatches"] = mismatches
        require(not mismatches, "B10 real batch and dynamic singleton complete token equality", mismatches)
        report["B_throughput_valid_only_for_screening"] = True

        # C is solely the original no-OOM gate. Its duration is not a reported
        # throughput result and no C reference equivalence is claimed.
        report["stage"] = "C3x256-no-OOM"
        progress(report["stage"])
        c_rows = runner.generate_batch(prompts_c, max_new_tokens=256)
        report["results"]["C3x256_no_OOM"] = dict(rows=c_rows,
            last_batch_stats=copy.deepcopy(runner.last_batch_stats),
            scope="No-OOM gate only; no performance comparison or reference correctness claim")
        require(len(c_rows) == 3, "C3x256 completed without OOM")
        report["status"] = "STANDARD_REAL_BATCH_FULL_OUTPUT_SCREEN_PASS_NOT_THREE_TRIAL_ACCEPTANCE"
    except BaseException as exc:
        failure = exc
        report.update(status="FAIL", error=repr(exc), traceback=traceback.format_exc())
        print(report["traceback"], file=sys.stderr, flush=True)
    finally:
        if runner is not None:
            if original_chunk is not None:
                runner._generate_chunk = original_chunk
            try:
                runner.close()
                report["runner_closed"] = True
            except BaseException as exc:
                failure = failure or exc
                report.update(status="FAIL", close_error=traceback.format_exc())
        if report["source_sha256_before"]:
            try:
                after = {str(path): sha(path) for path in source_paths}
                report["source_sha256_after"] = after
                if after != report["source_sha256_before"]:
                    raise RuntimeError("Source/data/reference changed during screen")
                check_remote_manifest()
                report["protected_postflight"] = "PASS"
            except BaseException as exc:
                failure = failure or exc
                report.update(status="FAIL", postflight_error=traceback.format_exc())
        report.update(elapsed_s=time.perf_counter() - started, ended_unix_s=time.time())
        save()
    batch = report["results"].get("B10_batch128", {})
    print("STANDARD_BATCH_SCREEN_STATUS " + json.dumps(dict(status=report["status"],
        A_correctness=report.get("A_correctness"),
        B_batch={key: batch.get(key) for key in (
            "api_wall_s", "decode_tokens_per_sec", "last_batch_stats", "emitted_tokens", "chunk_calls")},
        B_throughput_valid_only_for_screening=report["B_throughput_valid_only_for_screening"],
        B_complete_token_mismatches=report.get("B_complete_token_mismatches"),
        runner_closed=report["runner_closed"], output=str(output)), ensure_ascii=False), flush=True)
    return 1 if failure is not None else 0


if __name__ == "__main__":
    raise SystemExit(main())
