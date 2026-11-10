"""FP16权重、HF SDPA math分块基线；计时包含全部分块及数值检查。"""
from __future__ import annotations

import time
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from contest import EOS_ID, MAX_NEW_TOKENS, CONTEXT_WINDOW, REFERENCE_BACKEND, resolve_model, prefill_contract


class BaselineRunner:
    def __init__(self, model_id, attention_backend=REFERENCE_BACKEND):
        import torch
        from transformers import AutoTokenizer
        from baseline.chunked_qwen import ChunkedPrefillQwen2ForCausalLM
        self.torch = torch
        self.model_id = resolve_model(model_id)
        self.tokenizer = AutoTokenizer.from_pretrained(self.model_id, local_files_only=True)
        if self.tokenizer.eos_token_id != EOS_ID:
            raise ValueError("tokenizer EOS不符合151645契约")
        self.prefill_execution = prefill_contract()
        hf_backend = "sdpa" if attention_backend == "sdpa_math" else attention_backend
        self.model = ChunkedPrefillQwen2ForCausalLM.from_pretrained(
            self.model_id, torch_dtype=torch.float16, local_files_only=True,
            attn_implementation=hf_backend,
        ).to("cuda").eval()
        self.model.set_prefill_chunk_size(self.prefill_execution["prefill_chunk_size"])
        self.model.set_attention_policy(attention_backend)
        self.attention_backend = attention_backend
        if self.model.config._attn_implementation != hf_backend:
            raise RuntimeError("实际注意力后端与指定后端不同")
        print(f"[基线] 后端={self.attention_backend}，分块={self.model.prefill_chunk_size} token，"
              "FP16权重，完整KV Cache，每次前向检查NaN/Inf", flush=True)

    def generate(self, prompt, max_new_tokens=MAX_NEW_TOKENS):
        if max_new_tokens <= 0:
            raise ValueError("max_new_tokens必须大于0")
        torch = self.torch
        encoded = self.tokenizer(prompt, return_tensors="pt", truncation=False, padding=False)
        ids = encoded["input_ids"].to("cuda")
        prompt_len = ids.shape[1]
        if prompt_len + max_new_tokens > CONTEXT_WINDOW:
            raise ValueError("输入加输出预算超过模型上下文窗口")
        with torch.inference_mode():
            torch.cuda.synchronize()
            started = time.perf_counter()
            # wrapper在本计时区间内部完成全部分块，不漏计前面的prefill工作。
            output = self.model(input_ids=ids, use_cache=True, return_dict=True, num_logits_to_keep=1)
            past = output.past_key_values
            next_id = output.logits[:, -1:].argmax(-1)
            token = next_id.item()
            tokens = [token]
            del output
            torch.cuda.synchronize()
            ttft = time.perf_counter() - started
            for _ in range(max_new_tokens - 1):
                if token == EOS_ID:
                    break
                output = self.model(input_ids=next_id, past_key_values=past, use_cache=True,
                                    return_dict=True, num_logits_to_keep=1)
                past = output.past_key_values
                next_id = output.logits[:, -1:].argmax(-1)
                token = next_id.item()
                tokens.append(token)
                del output
            torch.cuda.synchronize()
            total = time.perf_counter() - started
        return {"tokens": tokens, "text": self.tokenizer.decode(tokens, skip_special_tokens=True),
                "prompt_len": prompt_len, "ttft_s": ttft, "total_s": total}

    def generate_batch(self, prompts, max_new_tokens=MAX_NEW_TOKENS):
        # 串行基线作为优化起点，不声称已实现真正的并发。
        return [self.generate(prompt, max_new_tokens) for prompt in prompts]

    def standard_tokens(self, prompt, max_new_tokens=MAX_NEW_TOKENS):
        """用HF generate独立复核decode；prefill共用经过前向等价测试的分块包装。"""
        from transformers import GenerationConfig
        config = GenerationConfig(
            do_sample=False, num_beams=1, max_new_tokens=max_new_tokens,
            eos_token_id=EOS_ID, pad_token_id=EOS_ID,
            bos_token_id=self.tokenizer.bos_token_id,
            repetition_penalty=1.0, temperature=None, top_p=None, top_k=None,
            use_cache=True,
        )
        encoded = self.tokenizer(prompt, return_tensors="pt", truncation=False, padding=False)
        encoded = {key: value.to("cuda") for key, value in encoded.items()}
        with self.torch.inference_mode():
            output = self.model.generate(**encoded, generation_config=config, num_logits_to_keep=1)
        return output[0, encoded["input_ids"].shape[1]:].tolist()
