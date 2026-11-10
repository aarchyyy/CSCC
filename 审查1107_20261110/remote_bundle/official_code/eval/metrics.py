"""A严格一致；C可配置容差。位置匹配率与样本通过率分别命名。"""
from __future__ import annotations


def check_policy(policy, *, formal=False):
    if policy.get("a_rule") != "exact":
        raise ValueError("FP16 A集必须严格一致")
    if policy.get("c_rule") != "position_rate":
        raise ValueError("已确认C集固定按token位置匹配率判断，不采用前缀替代规则")
    threshold = policy.get("min_position_match_rate")
    if threshold is None:
        if formal:
            raise ValueError("C集阈值尚未确定：请组委会修改config/evaluation_policy.json中的min_position_match_rate")
        return
    if isinstance(threshold, bool) or not isinstance(threshold, (int, float)) or not 0 <= threshold <= 1:
        raise ValueError("位置匹配率阈值须为0到1的数值；未确定时用null")


def compare_tokens(reference, candidate):
    prefix = 0
    for expected, actual in zip(reference, candidate):
        if expected != actual:
            break
        prefix += 1
    exact = reference == candidate
    denominator = max(len(reference), len(candidate), 1)
    return {"exact": exact, "matching_prefix_tokens": prefix,
            "position_match_rate": sum(a == b for a, b in zip(reference, candidate)) / denominator,
            "first_divergence_index": None if exact else prefix,
            "reference_length": len(reference), "generated_length": len(candidate)}


def judge(reference, candidate, rule, threshold=None):
    metric = compare_tokens(reference, candidate)
    if rule == "exact":
        passed = metric["exact"]
    elif rule == "position_rate":
        passed = None if threshold is None else metric["position_match_rate"] >= threshold
    else:
        raise ValueError("未知比较规则")
    return {**metric, "passed": passed}


def compute_correctness(reference_items, generated, *, rule="exact", policy=None):
    if len(reference_items) != len(generated) or not reference_items:
        raise ValueError("参考/输出条数不符或为空")
    policy = policy or {}
    details = []
    for reference, result in zip(reference_items, generated):
        metric = judge(reference["tokens"], result["tokens"], rule,
                       policy.get("min_position_match_rate"))
        details.append({"input_sha256": reference["input_sha256"], **metric})
    return {"rule": rule, "total": len(details),
            "exact_match_rate": sum(x["exact"] for x in details) / len(details),
            "mean_position_match_rate": sum(x["position_match_rate"] for x in details) / len(details),
            "minimum_observed_position_match_rate": min(x["position_match_rate"] for x in details),
            "passed": None if any(x["passed"] is None for x in details) else all(x["passed"] for x in details),
            "samples": details}


def compute_sequential_metrics(results):
    ttft = sum(r["ttft_s"] for r in results)
    decode_time = sum(r["total_s"] - r["ttft_s"] for r in results)
    decode_tokens = sum(max(len(r["tokens"]) - 1, 0) for r in results)
    return {"ttft_ms": ttft / len(results) * 1000,
            "tpot_ms": decode_time / decode_tokens * 1000 if decode_tokens else None,
            "prefill_tokens_per_sec": sum(r["prompt_len"] for r in results) / ttft}


def compute_batch_throughput(results, wall_time_s):
    if wall_time_s <= 0:
        raise ValueError("批处理总时间必须为正")
    return sum(len(r["tokens"]) for r in results) / wall_time_s
