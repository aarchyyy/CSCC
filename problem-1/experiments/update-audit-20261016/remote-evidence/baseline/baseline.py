#!/usr/bin/env python3
"""
baseline.py —— 组委会统一基线脚本

设计原则：
1. 这是所有参赛队 speedup 计算的「分母」，必须公平、可复现；
2. 使用最朴素的 HuggingFace Transformers 推理：显式贪心解码 + 默认 KV cache，
   **不含** FlashAttention、算子融合、连续批处理、量化 —— 作为优化的起点；
3. 提供标准接口供 evaluate.py 调用：
     - generate(prompt, max_new_tokens)        -> 单条（精确拆分 prefill/decode 计时）
     - generate_batch(prompts, max_new_tokens) -> 并发（基线为串行循环）

注意：DCU 走 ROCm 后端，torch 设备名仍为 "cuda"。
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Dict, List

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer


PROJECT_ROOT = Path(__file__).resolve().parent.parent
BUNDLED_MODEL = PROJECT_ROOT / "models" / "Qwen2.5-1.5B-Instruct"
DEFAULT_MODEL = (
    str(BUNDLED_MODEL)
    if (BUNDLED_MODEL / "config.json").is_file()
    else "Qwen/Qwen2.5-1.5B-Instruct"
)


class BaselineRunner:
    def __init__(self, model_id: str, dtype: torch.dtype = torch.float16):
        self.model_id = model_id
        self.tokenizer = AutoTokenizer.from_pretrained(model_id, trust_remote_code=True)
        self.model = AutoModelForCausalLM.from_pretrained(
            model_id,
            torch_dtype=dtype,
            trust_remote_code=True,
        ).to("cuda")
        self.model.eval()

    @torch.no_grad()
    def generate(self, prompt: str, max_new_tokens: int = 128) -> Dict:
        """朴素贪心解码，精确拆分 prefill（TTFT）与 decode（TPOT）。

        返回 {tokens, text, prompt_len, ttft_s, total_s}
        """
        ids = self.tokenizer(prompt, return_tensors="pt")["input_ids"].to("cuda")
        prompt_len = ids.shape[1]

        # ---- Prefill：一次性编码全部输入 ----
        torch.cuda.synchronize()
        t0 = time.perf_counter()
        out = self.model(input_ids=ids, use_cache=True)
        past = out.past_key_values
        next_id = out.logits[:, -1:].argmax(-1)
        torch.cuda.synchronize()
        ttft_s = time.perf_counter() - t0

        # Prefill 的最后一个 logit 已经给出第一个生成 token。
        # 先记录它，再将它送入 decode，否则输出会从第二个 token 开始。
        gen_ids: List[int] = []
        if max_new_tokens > 0:
            tok = next_id.item()
            gen_ids.append(tok)
            for _ in range(max_new_tokens - 1):
                if tok == self.tokenizer.eos_token_id:
                    break
                out = self.model(input_ids=next_id, past_key_values=past, use_cache=True)
                past = out.past_key_values
                next_id = out.logits[:, -1:].argmax(-1)
                tok = next_id.item()
                gen_ids.append(tok)

        torch.cuda.synchronize()
        total_s = time.perf_counter() - t0
        text = self.tokenizer.decode(gen_ids, skip_special_tokens=True)

        return {
            "tokens": gen_ids,
            "text": text,
            "prompt_len": prompt_len,
            "ttft_s": ttft_s,
            "total_s": total_s,
        }

    def generate_batch(self, prompts: List[str], max_new_tokens: int = 128) -> List[Dict]:
        """并发/批处理生成（基线为串行循环，未做 batching 优化）。"""
        return [self.generate(p, max_new_tokens) for p in prompts]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="DCU 大模型推理基线")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--data", default="data/dataset_B_throughput.jsonl")
    parser.add_argument("--out", default="baseline_results.json")
    parser.add_argument("--limit", type=int, default=20)
    args = parser.parse_args()

    prompts = []
    with open(args.data, "r", encoding="utf-8") as f:
        for line in f:
            if len(prompts) >= args.limit:
                break
            prompts.append(json.loads(line)["prompt"])

    runner = BaselineRunner(args.model)
    results = runner.generate_batch(prompts)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"baseline 结果已写入 {args.out}（{len(results)} 条）")
