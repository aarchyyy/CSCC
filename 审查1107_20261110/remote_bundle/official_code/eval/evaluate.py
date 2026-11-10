"""统一读取A/C参考。A严格匹配；C按组委会配置核验；失败返回非零。"""
from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path
import statistics
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from contest import (ROOT, VOCAB_SIZE, SCHEMA_VERSION, prefill_contract, align_reference, collect_environment, input_identity, load_records,
                     read_json, resolve_model, sha256_file, validate_results, write_json)
from eval.metrics import check_policy, compute_correctness, compute_sequential_metrics, compute_batch_throughput
from progress import heartbeat


def load_submission(name, model):
    if name == "baseline":
        from baseline.baseline import BaselineRunner
        return BaselineRunner(model)
    path = Path(name)
    if path.is_dir():
        path = path / "submission.py"
    if not path.is_file():
        raise FileNotFoundError(f"找不到提交入口: {path}")
    spec = importlib.util.spec_from_file_location("contest_submission", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    runner = module.create_runner(model)
    if not all(callable(getattr(runner, key, None)) for key in ("generate", "generate_batch")):
        raise ValueError("提交必须实现generate和generate_batch")
    return runner


def sequential(runner, rows, label):
    outputs = []
    for index, row in enumerate(rows, 1):
        with heartbeat(f"{label} {index}/{len(rows)}"):
            outputs.append(runner.generate(row["prompt"], max_new_tokens=256))
    return outputs


def run_once(runner, tokenizer, datasets, references, policy, quick):
    import torch
    rows_a, rows_b, rows_c = datasets
    refs_a, refs_c = references
    identities_a = [input_identity(tokenizer, r) for r in rows_a]
    identities_c = [input_identity(tokenizer, r, long_context=True) for r in rows_c]
    vocab_size = VOCAB_SIZE  # 模型词表含padding位置，不能用tokenizer条目数替代logits维度。
    result = {"correctness": {}, "performance": {}, "kv_cache_oom": False}

    generated_a = sequential(runner, rows_a, "1/5 A单条正确性")
    validate_results(generated_a, identities_a, vocab_size)
    result["correctness"]["a_single"] = compute_correctness(refs_a, generated_a)
    with heartbeat("2/5 A批量正确性"):
        generated_batch = runner.generate_batch([r["prompt"] for r in rows_a], max_new_tokens=256)
    validate_results(generated_batch, identities_a, vocab_size)
    result["correctness"]["a_batch"] = compute_correctness(refs_a, generated_batch)

    seq_rows = rows_b[:2 if quick else 50]
    seq_results = sequential(runner, seq_rows, "3/5 B顺序性能")
    validate_results(seq_results, [input_identity(tokenizer, r) for r in seq_rows], vocab_size)
    result["performance"].update(compute_sequential_metrics(seq_results))
    batch_rows = rows_b[:2 if quick else 500]
    with heartbeat(f"4/5 B批处理吞吐 {len(batch_rows)}条"):
        torch.cuda.synchronize()
        started = time.perf_counter()
        batch_results = runner.generate_batch([r["prompt"] for r in batch_rows], max_new_tokens=256)
        torch.cuda.synchronize()
        wall_time = time.perf_counter() - started
    validate_results(batch_results, [input_identity(tokenizer, r) for r in batch_rows], vocab_size)
    result["performance"].update({
        "decode_tokens_per_sec": compute_batch_throughput(batch_results, wall_time),
        "batch_size": len(batch_rows), "sequential_samples": len(seq_rows),
        "throughput_definition": "输出token总数/含prefill的批处理总墙钟时间"})

    try:
        torch.cuda.reset_peak_memory_stats()
        generated_c = sequential(runner, rows_c, "5/5 C长上下文正确性与显存")
        torch.cuda.synchronize()
        validate_results(generated_c, identities_c, vocab_size)
        result["correctness"]["c_longcontext"] = compute_correctness(
            refs_c, generated_c, rule=policy["c_rule"], policy=policy)
        result["performance"]["c_process_peak_allocated_mb"] = torch.cuda.max_memory_allocated() / 1024**2
    except torch.cuda.OutOfMemoryError as exc:
        result["kv_cache_oom"] = True
        result["correctness"]["c_longcontext"] = {"passed": False, "error": str(exc)}
    return result


def final_status(runs, policy, *, formal=False, env_differences=None):
    passed = all(r["correctness"]["a_single"]["passed"]
                 and r["correctness"]["a_batch"]["passed"]
                 and not r["kv_cache_oom"]
                 and r["correctness"]["c_longcontext"].get("passed") is not False for r in runs)
    if not passed:
        return "FAIL", 2
    if policy.get("min_position_match_rate") is None:
        return "RULE_PENDING", 3
    if env_differences:
        return "LOCAL_ONLY_ENV_MISMATCH", 3
    return ("PASS" if formal else "LOCAL_PASS"), 0


def run(args):
    policy = read_json(args.policy)
    check_policy(policy, formal=args.formal)
    if args.formal and args.quick:
        raise ValueError("--quick仅供调试，不能与--formal同时使用")
    model = resolve_model(args.model)
    from transformers import AutoTokenizer
    tokenizer = AutoTokenizer.from_pretrained(model, local_files_only=True)
    rows_a, rows_b, rows_c = (load_records(path) for path in (args.data_a, args.data_b, args.data_c))
    if args.quick and len(rows_c) > 2:
        rows_c = [rows_c[0], rows_c[-1]]
    with heartbeat("完整模型指纹核验"):
        fingerprint = collect_environment(model)
    if not fingerprint["software"]["hip"] or not fingerprint["device"]["name"]:
        raise RuntimeError("评测必须在海光HIP/DCU环境运行")
    refs_a, diffs_a = align_reference(read_json(args.ref_a),
        [input_identity(tokenizer, row) for row in rows_a], fingerprint, formal=args.formal)
    refs_c, diffs_c = align_reference(read_json(args.ref_c),
        [input_identity(tokenizer, row, long_context=True) for row in rows_c], fingerprint, formal=args.formal)
    differences = {"A": diffs_a, "C": diffs_c}
    if diffs_a or diffs_c:
        print("[WARN] 本地环境与参考不同，结果仅用于排查，不能证明正式通过", flush=True)
    runner = load_submission(args.submission, model)
    repeats = args.repeats if args.repeats is not None else (3 if args.formal else 1)
    if repeats < 1 or (args.formal and repeats < 3):
        raise ValueError("正式评测至少3次，其余模式至少1次")
    runs = []
    for index in range(repeats):
        print(f"==> 评测轮次 {index + 1}/{repeats}", flush=True)
        runs.append(run_once(runner, tokenizer, (rows_a, rows_b, rows_c),
                             (refs_a, refs_c), policy, args.quick))
    status, exit_code = final_status(runs, policy, formal=args.formal, env_differences=diffs_a or diffs_c)
    numeric_metrics = ("ttft_ms", "tpot_ms", "prefill_tokens_per_sec", "decode_tokens_per_sec",
                       "c_process_peak_allocated_mb")
    medians = {}
    for key in numeric_metrics:
        values = [r["performance"].get(key) for r in runs]
        medians[key] = statistics.median(values) if all(isinstance(x, (int, float)) for x in values) else None
    result = {"schema_version": SCHEMA_VERSION, "status": status, "formal": args.formal, "quick": args.quick,
              "baseline_prefill_execution": prefill_contract(),
              "submission": args.submission, "model": model, "fingerprint": fingerprint,
              "environment_differences": differences, "policy": policy,
              "policy_sha256": sha256_file(args.policy),
              "reference_files_sha256": {"A": sha256_file(args.ref_a), "C": sha256_file(args.ref_c)},
              "input_counts": {"A": len(rows_a), "B": len(rows_b), "C": len(rows_c)},
              "runs": runs, "performance_median": medians,
              "memory_note": "进程PyTorch峰值已分配显存，包含权重/激活等，不等于KV cache独占显存；外部运行时分配可能不可见"}
    write_json(args.out, result, overwrite=True)
    print(json.dumps({"status": status, "performance_median": medians, "out": args.out}, ensure_ascii=False, indent=2))
    return exit_code


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model")
    parser.add_argument("--submission", default="baseline")
    parser.add_argument("--data-a", default="data/dataset_A_correctness.jsonl")
    parser.add_argument("--data-b", default="data/dataset_B_throughput.jsonl")
    parser.add_argument("--data-c", default="data/dataset_C_longcontext.jsonl")
    parser.add_argument("--ref-a", default="data/dataset_A_reference.json")
    parser.add_argument("--ref-c", default="data/dataset_C_reference.json")
    parser.add_argument("--policy", default="config/evaluation_policy.json")
    parser.add_argument("--out", default="results.json")
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--formal", action="store_true")
    parser.add_argument("--repeats", type=int)
    args = parser.parse_args()
    try:
        return run(args)
    except Exception as exc:
        write_json(args.out, {"status": "ERROR", "error_type": type(exc).__name__, "error": str(exc)}, overwrite=True)
        print(f"STATUS: ERROR — {type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
