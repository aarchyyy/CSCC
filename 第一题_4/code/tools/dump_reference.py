"""统一生成A/C参考。官方参考必须在最终DCU容器中生成，不能在本地伪造。"""
from pathlib import Path
import argparse
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from baseline.baseline import BaselineRunner
from contest import (EOS_ID, MODEL_ID, SCHEMA_VERSION, ROOT, REFERENCE_BACKEND,
                     collect_environment, decoding_contract, input_identity,
                     load_records, reference_output_diagnostics, resolve_model, sha256_file, validate_tokens, write_json)
from progress import heartbeat


def dump(model, data, out, *, official=False, overwrite=False,
         independent_check=True, long_context=False, limit=None):
    if Path(out).exists() and not overwrite:
        raise FileExistsError(f"参考已存在: {out}；默认不覆盖，重新生成需显式--overwrite")
    if official and (not independent_check or limit is not None):
        raise ValueError("正式参考必须覆盖全数据并执行独立交叉检查")
    rows = load_records(data)
    if limit is not None:
        if limit < 1:
            raise ValueError("limit必须大于0")
        rows = rows if len(rows) <= limit else [rows[0], rows[-1]] if limit == 2 else rows[:limit]
    model = resolve_model(model)
    with heartbeat("核验模型权重并采集环境"):
        fingerprint = collect_environment(model)
    if not fingerprint["software"]["hip"] or not fingerprint["device"]["name"]:
        raise RuntimeError("参考必须在可用的海光HIP/DCU环境生成")
    if official and not fingerprint["device"]["gfx_arch"]:
        raise RuntimeError("官方参考缺少真实gfx架构，先检查DTK/PyTorch适配环境")
    runner = BaselineRunner(model)  # 固定FP16权重+SDPA math，不受学生优化后端环境变量影响。
    identities = [input_identity(runner.tokenizer, row, long_context=long_context) for row in rows]
    if len({x["input_sha256"] for x in identities}) != len(identities):
        raise ValueError("官方参考输入须唯一；发现重复prompt，请组委会明确样本身份")
    items = []
    for index, (row, identity) in enumerate(zip(rows, identities), 1):
        runner.torch.cuda.reset_peak_memory_stats()
        with heartbeat(f"生成参考 {index}/{len(rows)}，输入{identity['prompt_len']} token"):
            tokens = runner.generate(row["prompt"], max_new_tokens=256)["tokens"]
            validate_tokens(tokens, runner.model.config.vocab_size)
            decoded = runner.tokenizer.decode(tokens, skip_special_tokens=False)
            print(f"[参考文本预览 {index}/{len(rows)}] " + json.dumps(decoded[:240], ensure_ascii=False), flush=True)
            diagnostics = reference_output_diagnostics(tokens)
            for warning in diagnostics["warnings"]:
                print(f"[WARN] 样本{index}: {warning}", flush=True)
            if independent_check:
                standard = runner.standard_tokens(row["prompt"], max_new_tokens=256)
                if tokens != standard:
                    raise RuntimeError(f"样本{index}手写基线与独立HF generate不一致，拒绝发布参考")
            if official:
                repeated = runner.generate(row["prompt"], max_new_tokens=256)["tokens"]
                if repeated != tokens:
                    raise RuntimeError(f"样本{index}重复生成不一致，拒绝发布官方参考")
        runner.torch.cuda.synchronize()
        peak_allocated = runner.torch.cuda.max_memory_allocated() / 1024**2
        peak_reserved = runner.torch.cuda.max_memory_reserved() / 1024**2
        print(f"[参考核验显存] PyTorch峰值已分配={peak_allocated:.1f} MiB，"
              f"峰值保留={peak_reserved:.1f} MiB（含权重/临时张量，非KV独占）", flush=True)
        items.append({**identity, "tokens": tokens,
                      "text": decoded, "output_diagnostics": diagnostics,
                      "validation_peak_allocated_mb": peak_allocated,
                      "validation_peak_reserved_mb": peak_reserved})
    reference = {
        "schema_version": SCHEMA_VERSION, "reference_kind": "official" if official else "local",
        "model": MODEL_ID, "eos_token_id": EOS_ID, "max_new_tokens": 256,
        "contract": decoding_contract(), "fingerprint": fingerprint,
        "dataset_sha256": sha256_file(data), "data_kind": "C" if long_context else "A",
        "generator": {"attention_backend": REFERENCE_BACKEND,
                      "prefill_execution": runner.prefill_execution,
                      "prefill_implementation_sha256": sha256_file(ROOT / "baseline" / "chunked_qwen.py"),
                      "baseline_sha256": sha256_file(ROOT / "baseline" / "baseline.py"),
                      "numerics_sha256": sha256_file(ROOT / "baseline" / "numerics.py"),
                      "finite_logits_check": True,
                      "output_sanity_check": "reject_constant_budget_v1",
                      "tool_sha256": sha256_file(__file__),
                      "independent_hf_check": independent_check,
                      "independent_check_scope": "手写decode与HF generate共用SDPA math分块前向；每次前向检查有限值，并非独立数值实现",
                      "repeat_check": official},
        "items": items,
    }
    write_json(out, reference, overwrite=overwrite)
    print(f"参考写入 {out}，{len(items)}条，类型={reference['reference_kind']}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model")
    parser.add_argument("--data", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--max-new-tokens", type=int, default=256)
    parser.add_argument("--env", action="store_true", help="兼容老师命令；新版总是附带完整指纹")
    parser.add_argument("--official", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--no-independent-check", action="store_true", help="仅本地调试允许")
    parser.add_argument("--long-context", action="store_true")
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    if args.max_new_tokens != 256:
        parser.error("老师统一契约要求256；快速模式仅缩减样本数量")
    dump(args.model, args.data, args.out, official=args.official, overwrite=args.overwrite,
         independent_check=not args.no_independent_check,
         long_context=args.long_context or Path(args.data).name.startswith("dataset_C"), limit=args.limit)


if __name__ == "__main__":
    main()
