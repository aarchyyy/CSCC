"""
example_submission.py —— 参赛队提交接口示例

提交约定（evaluate.py 依赖 create_runner）：
    create_runner(model_id) -> runner 对象
    runner.generate(prompt, max_new_tokens=128) -> dict
        {"tokens": [int], "text": str, "prompt_len": int, "ttft_s": float, "total_s": float}
    runner.generate_batch(prompts, max_new_tokens=128) -> list[dict]

本示例给出三个递进方案，通过环境变量或下方 USE_* 开关切换：

方案 1（T2）：SDPA（可选 flash_attention_2）+ 显式贪心解码
方案 2（T3）：vLLM 连续批处理 + PagedAttention（并发吞吐大幅提升）
方案 3（T3）：AWQ INT4 量化（显存减半、吞吐提升）

评测时只需让 create_runner 返回对应实现即可。
"""

from __future__ import annotations

import os
import time
from typing import Dict, List

import torch

# 选择方案：1=flash+greedy，2=vllm，3=awq（默认 1，最易复现）
USE_PLAN = int(os.environ.get("USE_PLAN", "1"))


class FlashGreedyRunner:
    """方案 1：SDPA/FlashAttention + 显式贪心解码（KV cache 复用，无批处理）。"""

    def __init__(self, model_id: str):
        from transformers import AutoModelForCausalLM, AutoTokenizer
        self.tokenizer = AutoTokenizer.from_pretrained(model_id, trust_remote_code=True)
        attention_backend = os.environ.get("ATTN_IMPLEMENTATION", "sdpa")
        self.model = AutoModelForCausalLM.from_pretrained(
            model_id,
            torch_dtype=torch.float16,
            trust_remote_code=True,
            attn_implementation=attention_backend,
        ).to("cuda")
        self.model.eval()

    @torch.no_grad()
    def generate(self, prompt: str, max_new_tokens: int = 128) -> Dict:
        ids = self.tokenizer(prompt, return_tensors="pt")["input_ids"].to("cuda")
        prompt_len = ids.shape[1]

        torch.cuda.synchronize()
        t0 = time.perf_counter()
        out = self.model(input_ids=ids, use_cache=True)
        past = out.past_key_values
        next_id = out.logits[:, -1:].argmax(-1)
        torch.cuda.synchronize()
        ttft_s = time.perf_counter() - t0

        gen_ids = []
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
        return {
            "tokens": gen_ids,
            "text": self.tokenizer.decode(gen_ids, skip_special_tokens=True),
            "prompt_len": prompt_len,
            "ttft_s": ttft_s,
            "total_s": time.perf_counter() - t0,
        }

    def generate_batch(self, prompts: List[str], max_new_tokens: int = 128) -> List[Dict]:
        return [self.generate(p, max_new_tokens) for p in prompts]


class VLLMRunner:
    """方案 2：vLLM 连续批处理 + PagedAttention（并发吞吐最优解）。"""

    def __init__(self, model_id: str):
        from vllm import LLM, SamplingParams
        self.llm = LLM(
            model=model_id,
            dtype="half",
            block_size=16,          # PagedAttention 页大小
            max_num_seqs=64,        # 并发 batch 上限
        )
        self.sampling = SamplingParams(temperature=0.0, max_tokens=128)

    def _convert(self, outputs) -> List[Dict]:
        results = []
        for o in outputs:
            results.append({
                "tokens": o.outputs[0].token_ids,
                "text": o.outputs[0].text,
                "prompt_len": len(o.prompt_token_ids),
                "ttft_s": o.metrics.first_token_time - o.metrics.arrival_time,
                "total_s": o.metrics.finished_time - o.metrics.arrival_time,
            })
        return results

    def generate(self, prompt: str, max_new_tokens: int = 128) -> Dict:
        self.sampling.max_tokens = max_new_tokens
        return self._convert(self.llm.generate([prompt], self.sampling))[0]

    def generate_batch(self, prompts: List[str], max_new_tokens: int = 128) -> List[Dict]:
        self.sampling.max_tokens = max_new_tokens
        return self._convert(self.llm.generate(prompts, self.sampling))


class AWQRunner:
    """方案 3：AWQ INT4 量化（显存减半、吞吐提升），其余同方案 1。"""

    def __init__(self, model_id: str):
        from awq import AutoAWQForCausalLM
        from transformers import AutoTokenizer
        # 使用预量化权重（或自行 AWQ 校准生成）
        self.tokenizer = AutoTokenizer.from_pretrained(model_id, trust_remote_code=True)
        self.model = AutoAWQForCausalLM.from_quantized(
            model_id + "-AWQ", fuse_layers=True, trust_remote_code=True).to("cuda")
        self.model.eval()


def create_runner(model_id: str):
    """evaluate.py 会调用此函数构造 runner。"""
    if USE_PLAN == 2:
        return VLLMRunner(model_id)
    if USE_PLAN == 3:
        raise RuntimeError(
            "AWQ 示例尚未形成可评测实现；请先准备 DCU 兼容的 AWQ 权重和运行时。"
        )
    return FlashGreedyRunner(model_id)
