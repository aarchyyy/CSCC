"""
evaluate.py —— 统一评测脚本

流程：
1. 加载提交模块（--submission baseline 或队伍目录）；
2. 正确性：数据集 A（贪心解码），与参考答案逐 token 对齐；
3. 性能：
   - 顺序模式：数据集 B 子集，统计 TTFT / TPOT / Prefill 吞吐；
   - 批处理模式：数据集 B，统计并发 Decode 吞吐；
4. 输出标准 results.json（供 scoring/score.py 汇总评分）。

提交接口约定（submission.py 必须实现）：
    generate(prompt, max_new_tokens=128) -> dict
        返回 {"tokens": [int], "text": str, "prompt_len": int, "ttft_s": float, "total_s": float}
    generate_batch(prompts, max_new_tokens=128) -> list[dict]
        返回同上的列表（可内部批处理）
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
import threading
import time
from pathlib import Path
from typing import Callable, Dict, List, TypeVar

from metrics import compute_batch_throughput, compute_correctness, compute_sequential_metrics


PROJECT_ROOT = Path(__file__).resolve().parent.parent
BUNDLED_MODEL = PROJECT_ROOT / "models" / "Qwen2.5-1.5B-Instruct"
DEFAULT_MODEL = (
    str(BUNDLED_MODEL)
    if (BUNDLED_MODEL / "config.json").is_file()
    else "Qwen/Qwen2.5-1.5B-Instruct"
)

T = TypeVar("T")
REFERENCE_SCHEMA_VERSION = 2
REFERENCE_GENERATOR = "transformers.generate.pure_greedy.v2"
REFERENCE_MAX_NEW_TOKENS = 128


def run_sequential_with_progress(
        prompts: List[str], generate: Callable[[str], T], label: str) -> List[T]:
    """逐条执行并显示进度；不改变原有评测语义。"""
    total = len(prompts)
    print(f"[{label}] 开始，共 {total} 条", flush=True)
    results: List[T] = []
    started = time.perf_counter()
    report_every = max(1, total // 10)

    for index, prompt in enumerate(prompts, start=1):
        results.append(generate(prompt))
        if index == total or index == 1 or index % report_every == 0:
            elapsed = time.perf_counter() - started
            print(f"[{label}] {index}/{total}，已用时 {elapsed:.1f}s", flush=True)

    return results


def run_with_heartbeat(label: str, operation: Callable[[], T],
                       interval_s: float = 15.0) -> T:
    """对不能拆分的批处理打印心跳，避免影响批量和性能口径。"""
    stopped = threading.Event()
    started = time.perf_counter()

    def report() -> None:
        while not stopped.wait(interval_s):
            elapsed = time.perf_counter() - started
            print(f"[{label}] 仍在运行，已用时 {elapsed:.1f}s", flush=True)

    print(f"[{label}] 开始", flush=True)
    reporter = threading.Thread(target=report, daemon=True)
    reporter.start()
    try:
        result = operation()
    except BaseException:
        elapsed = time.perf_counter() - started
        print(f"[{label}] 失败，已用时 {elapsed:.1f}s", flush=True)
        raise
    else:
        elapsed = time.perf_counter() - started
        print(f"[{label}] 完成，已用时 {elapsed:.1f}s", flush=True)
        return result
    finally:
        stopped.set()
        reporter.join()


def load_prompts(path: str, limit: int | None = None) -> List[str]:
    prompts = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if limit is not None and len(prompts) >= limit:
                break
            prompts.append(json.loads(line)["prompt"])
    return prompts


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def model_manifest_fingerprint(model_id: str) -> str:
    """对模型配置与权重清单做轻量指纹，不依赖上传后的绝对路径。"""
    model_path = Path(model_id)
    digest = hashlib.sha256()
    if not model_path.is_dir():
        digest.update(model_id.encode("utf-8"))
        return digest.hexdigest()

    metadata_files = (
        "config.json",
        "generation_config.json",
        "tokenizer_config.json",
        "model.safetensors.index.json",
    )
    for name in metadata_files:
        path = model_path / name
        if path.is_file():
            digest.update(name.encode("utf-8"))
            digest.update(path.read_bytes())

    weights = sorted(model_path.glob("*.safetensors"))
    for path in weights:
        digest.update(path.name.encode("utf-8"))
        digest.update(str(path.stat().st_size).encode("ascii"))
    return digest.hexdigest()


def reference_metadata(model_id: str, data_a: str) -> Dict:
    import torch
    import transformers

    return {
        "schema_version": REFERENCE_SCHEMA_VERSION,
        "generator": REFERENCE_GENERATOR,
        "max_new_tokens": REFERENCE_MAX_NEW_TOKENS,
        "model_fingerprint": model_manifest_fingerprint(model_id),
        "dataset_sha256": sha256_file(Path(data_a)),
        "torch_version": torch.__version__,
        "transformers_version": transformers.__version__,
        "hip_runtime": torch.version.hip,
        "device_name": torch.cuda.get_device_name(0),
        "dtype": "float16",
    }


def validate_reference(ref_data: Dict, model_id: str, data_a: str) -> None:
    stored = ref_data.get("metadata")
    if not isinstance(stored, dict):
        raise RuntimeError(
            "正确性参考答案是旧格式，缺少环境与模型指纹。"
            "请在当前正式环境先运行 baseline 重新生成。"
        )

    current = reference_metadata(model_id, data_a)
    mismatches = [
        f"{key}: 参考={stored.get(key)!r}, 当前={value!r}"
        for key, value in current.items()
        if stored.get(key) != value
    ]
    if mismatches:
        raise RuntimeError(
            "正确性参考答案与当前评测环境不匹配：\n  - "
            + "\n  - ".join(mismatches)
            + "\n请先在当前设备上运行 baseline 重建参考答案。"
        )


def load_submission(name: str):
    """加载提交模块。baseline 从 baseline/baseline.py 导入，其余从目录 submission 导入。"""
    if name == "baseline":
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "baseline"))
        mod = importlib.import_module("baseline")
        return mod.BaselineRunner
    path = Path(name) / "submission.py"
    if not path.exists():
        raise FileNotFoundError(f"找不到提交文件 {path}")
    spec = importlib.util.spec_from_file_location("submission", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if hasattr(mod, "create_runner"):
        return mod.create_runner
    raise AttributeError("submission.py 必须实现 create_runner(model_id) -> runner")


def dump_reference(model_id: str, data_a: str, out_path: str, limit: int | None = None):
    """用 Transformers 标准 generate 独立生成 fp16 贪心解码参考。"""
    import torch

    Runner = load_submission("baseline")
    runner = Runner(model_id)
    prompts = load_prompts(data_a, limit)

    def generate_standard(prompt: str) -> List[int]:
        encoded = runner.tokenizer(prompt, return_tensors="pt")
        input_ids = encoded["input_ids"].to("cuda")
        attention_mask = encoded.get("attention_mask")
        if attention_mask is not None:
            attention_mask = attention_mask.to("cuda")
        with torch.no_grad():
            output_ids = runner.model.generate(
                input_ids=input_ids,
                attention_mask=attention_mask,
                do_sample=False,
                use_cache=True,
                max_new_tokens=REFERENCE_MAX_NEW_TOKENS,
                # Qwen Instruct 的 generation_config.json 默认用采样和
                # repetition_penalty=1.1。正确性基线是原始 logits
                # argmax，因此必须显式关闭这些生成处理器。
                temperature=None,
                top_p=None,
                top_k=None,
                repetition_penalty=1.0,
                eos_token_id=runner.tokenizer.eos_token_id,
                pad_token_id=runner.tokenizer.eos_token_id,
            )
        return output_ids[0, input_ids.shape[1]:].tolist()

    ref = run_sequential_with_progress(
        prompts, generate_standard, "生成正确性参考答案")
    eos_id = runner.tokenizer.eos_token_id
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({
            "model": model_id,
            "eos_token_id": eos_id,
            "metadata": reference_metadata(model_id, data_a),
            "tokens": ref,
        }, f, ensure_ascii=False, indent=2)
    print(f"参考答案已写入 {out_path}（{len(ref)} 条）")


def run(model_id: str, submission: str, out_path: str,
        data_a: str, data_b: str, data_c: str,
        ref_path: str, seq_limit: int = 50, batch_limit: int = 500,
        long_limit: int = 10, long_new_tokens: int = 256) -> Dict:
    Runner = load_submission(submission)
    runner = Runner(model_id)

    result = {
        "team": submission,
        "model": model_id,
        "correctness": {},
        "performance": {},
        "kv_cache_oom": False,
    }

    # ---- 正确性（数据集 A） ----
    with open(ref_path, "r", encoding="utf-8") as f:
        ref_data = json.load(f)
    validate_reference(ref_data, model_id, data_a)
    ref = ref_data["tokens"]
    eos_id = ref_data.get("eos_token_id")
    prompts_a = load_prompts(data_a, len(ref))
    generated_a = run_sequential_with_progress(
        prompts_a, runner.generate, "1/4 正确性")
    gen_tokens = [item["tokens"] for item in generated_a]
    result["correctness"] = compute_correctness(ref, gen_tokens, eos_token_id=eos_id)

    # ---- 顺序性能（数据集 B 子集）：TTFT / TPOT / Prefill 吞吐 ----
    prompts_b_seq = load_prompts(data_b, seq_limit)
    seq_results = run_sequential_with_progress(
        prompts_b_seq, runner.generate, "2/4 顺序性能")
    result["performance"].update(compute_sequential_metrics(seq_results))

    # ---- 批处理吞吐（数据集 B）：Decode 吞吐 ----
    prompts_b_batch = load_prompts(data_b, batch_limit)

    def generate_batch_timed():
        t0 = time.perf_counter()
        generated = runner.generate_batch(prompts_b_batch)
        return generated, time.perf_counter() - t0

    batch_results, wall = run_with_heartbeat(
        f"3/4 批处理吞吐（{len(prompts_b_batch)} 条）",
        generate_batch_timed,
    )
    result["performance"]["decode_tokens_per_sec"] = compute_batch_throughput(batch_results, wall)
    result["performance"]["batch_size"] = len(prompts_b_batch)

    # ---- 长上下文显存（数据集 C，可选）：OOM 检测 ----
    prompts_c = load_prompts(data_c, long_limit)
    try:
        run_with_heartbeat(
            f"4/4 长上下文显存（{len(prompts_c)} 条）",
            lambda: runner.generate_batch(
                prompts_c, max_new_tokens=long_new_tokens),
        )
    except torch_oom():
        result["kv_cache_oom"] = True

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(f"评测结果已写入 {out_path}")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return result


def torch_oom():
    import torch
    return torch.cuda.OutOfMemoryError


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="DCU 大模型推理评测")
    p.add_argument("--submission", default="baseline")
    p.add_argument("--model", default=DEFAULT_MODEL)
    p.add_argument("--dump-reference", action="store_true")
    p.add_argument("--data-a", default="data/dataset_A_correctness.jsonl")
    p.add_argument("--data-b", default="data/dataset_B_throughput.jsonl")
    p.add_argument("--data-c", default="data/dataset_C_longcontext.jsonl")
    p.add_argument("--ref", default="data/dataset_A_reference.json")
    p.add_argument("--out", default="results.json")
    p.add_argument("--seq-limit", type=int, default=50)
    p.add_argument("--batch-limit", type=int, default=500)
    p.add_argument("--long-limit", type=int, default=10)
    p.add_argument("--long-new-tokens", type=int, default=256)
    args = p.parse_args()

    if args.dump_reference:
        dump_reference(args.model, args.data_a, args.ref)
    else:
        evaluation = run(args.model, args.submission, args.out,
                         args.data_a, args.data_b, args.data_c,
                         args.ref, args.seq_limit, args.batch_limit,
                         args.long_limit, args.long_new_tokens)
        passed = (
            evaluation["correctness"].get("match_rate") == 1.0
            and not evaluation["kv_cache_oom"]
        )
        print("STATUS: " + ("PASS" if passed else "FAIL"))
        raise SystemExit(0 if passed else 2)
