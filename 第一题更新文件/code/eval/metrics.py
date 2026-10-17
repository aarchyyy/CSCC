"""
metrics.py —— 推理性能指标计算

统一的结果结构（results.json）：
{
  "team": str,
  "model": str,
  "correctness": {"matched": int, "total": int, "match_rate": float},
  "performance": {
    "decode_tokens_per_sec": float,   # 并发批处理吞吐
    "prefill_tokens_per_sec": float,
    "ttft_ms": float,                 # 平均首 token 延迟
    "tpot_ms": float,                 # 平均每 token 延迟
    "kv_cache_peak_mb": float,        # 可选
  },
  "kv_cache_oom": bool,
}
"""

from __future__ import annotations

from typing import Dict, List


def compute_correctness(ref_tokens: List[List[int]],
                        gen_tokens: List[List[int]],
                        eos_token_id: int | None = None) -> Dict:
    """贪心解码逐 token 对齐。

    贪心解码（do_sample=False）是确定性的：同一模型同一输入应产出完全相同的
    token 序列（含 EOS）。逐 token 精确比对，EOS 及其之后内容忽略。
    """
    def _trim(toks: List[int]) -> List[int]:
        if eos_token_id is not None and eos_token_id in toks:
            return toks[: toks.index(eos_token_id) + 1]
        return toks

    matched = 0
    first_mismatches = []
    total = len(ref_tokens)
    for sample_index, (ref, gen) in enumerate(zip(ref_tokens, gen_tokens)):
        ref = _trim(ref)
        gen = _trim(gen)
        if ref == gen:
            matched += 1
            continue

        first_index = next(
            (index for index, (expected, actual) in enumerate(zip(ref, gen))
             if expected != actual),
            min(len(ref), len(gen)),
        )
        first_mismatches.append({
            "sample_index": sample_index,
            "first_token_index": first_index,
            "expected": ref[first_index] if first_index < len(ref) else None,
            "actual": gen[first_index] if first_index < len(gen) else None,
            "reference_length": len(ref),
            "generated_length": len(gen),
        })

    return {
        "matched": matched,
        "total": total,
        "match_rate": matched / total if total else 0.0,
        "first_mismatches": first_mismatches[:10],
    }


def compute_sequential_metrics(results: List[Dict]) -> Dict:
    """从 generate() 的单条结果计算 TTFT / TPOT / prefill 吞吐。

    results 中每条包含：prompt_len, tokens, ttft_s, total_s。
    """
    total_ttft = 0.0
    total_decode_tokens = 0
    total_decode_time = 0.0
    total_prefill_tokens = 0
    for r in results:
        total_ttft += r["ttft_s"]
        total_prefill_tokens += r.get("prompt_len", 0)
        n_tok = len(r["tokens"])
        # TTFT 已包含第一个 token；TPOT 只统计后续 decode token。
        total_decode_tokens += max(n_tok - 1, 0)
        total_decode_time += r["total_s"] - r["ttft_s"]

    n = max(len(results), 1)
    ttft_ms = total_ttft / n * 1000.0
    tpot_ms = (total_decode_time / total_decode_tokens * 1000.0) if total_decode_tokens else 0.0
    prefill_tps = (total_prefill_tokens / total_ttft) if total_ttft > 0 else 0.0
    return {
        "ttft_ms": ttft_ms,
        "tpot_ms": tpot_ms,
        "prefill_tokens_per_sec": prefill_tps,
    }


def compute_batch_throughput(results: List[Dict], wall_time_s: float) -> float:
    """并发批处理吞吐：所有输出 token 数 / 总墙钟时间。"""
    total_tokens = sum(len(r["tokens"]) for r in results)
    return total_tokens / wall_time_s if wall_time_s > 0 else 0.0
