"""Bounded batching. Default TOKEN_SEMANTICS=legacy_baseline preserves the
published baseline's omitted-first-token convention (including first EOS).
Set standard only with an independently agreed reference. Both interfaces use
the SAME generator. No vLLM/flash_attn extension; PyTorch math SDPA only.
"""
from __future__ import annotations
import os
import time
from typing import Dict, List
import torch
from torch.nn.attention import SDPBackend, sdpa_kernel
from transformers import AutoModelForCausalLM, AutoTokenizer
from transformers.cache_utils import DynamicCache


class BatchedGreedyRunner:
    def __init__(self, model_id: str):
        self.semantics = os.environ.get("TOKEN_SEMANTICS", "legacy_baseline")
        if self.semantics not in ("legacy_baseline", "standard"):
            raise ValueError("TOKEN_SEMANTICS must be legacy_baseline or standard")
        self.max_batch_size = int(os.environ.get("MAX_BATCH_SIZE", "4"))
        self.max_batch_tokens = int(os.environ.get("MAX_BATCH_TOKENS", "4096"))
        if min(self.max_batch_size, self.max_batch_tokens) < 1:
            raise ValueError("Batch limits must be positive integers")
        if not torch.cuda.is_available() or torch.version.hip is None:
            raise RuntimeError("This submission requires a working HIP/DCU PyTorch runtime")
        self.device = torch.device("cuda")
        self.tokenizer = AutoTokenizer.from_pretrained(model_id, trust_remote_code=True)
        self.tokenizer.padding_side = "left"
        if self.tokenizer.pad_token_id is None:
            if self.tokenizer.eos_token_id is None:
                raise ValueError("Tokenizer requires a pad or EOS token")
            self.tokenizer.pad_token_id = self.tokenizer.eos_token_id
        self.model = AutoModelForCausalLM.from_pretrained(
            model_id, torch_dtype=torch.float16, trust_remote_code=True,
            attn_implementation="sdpa",
        ).to(self.device).eval()
        print(f"Runner: PyTorch math SDPA; semantics={self.semantics}; "
              f"max_batch_size={self.max_batch_size}; "
              f"max_batch_tokens={self.max_batch_tokens}", flush=True)

    def _sync(self):
        if self.device.type == "cuda":
            torch.cuda.synchronize(self.device)

    def generate(self, prompt: str, max_new_tokens: int = 128) -> Dict:
        return self.generate_batch([prompt], max_new_tokens)[0]

    @torch.inference_mode()
    def generate_batch(self, prompts: List[str], max_new_tokens: int = 128) -> List[Dict]:
        if type(max_new_tokens) is not int or max_new_tokens < 0:
            raise ValueError("max_new_tokens must be a non-negative integer")
        if not prompts:
            return []
        if not all(isinstance(p, str) for p in prompts):
            raise TypeError("prompts must contain strings")
        encoded = self.tokenizer(prompts, padding=False)["input_ids"]
        if any(not ids for ids in encoded):
            raise ValueError("Empty token sequences are unsupported; supply a nonempty prompt")
        ordered = sorted(enumerate(encoded), key=lambda row: len(row[1]))
        results = [None] * len(prompts)
        chunk = []
        extra = max_new_tokens + (self.semantics == "legacy_baseline")

        def flush():
            if chunk:
                generated = self._generate_chunk([ids for _, ids in chunk], max_new_tokens)
                for (index, _), result in zip(chunk, generated):
                    results[index] = result

        for row in ordered:
            # Bound padded inputs + generated tokens. A singleton may exceed the
            # budget; this is a batching limit, not a guarantee against OOM.
            cost = (len(chunk) + 1) * (len(row[1]) + extra)
            if chunk and (len(chunk) >= self.max_batch_size or cost > self.max_batch_tokens):
                flush()
                chunk = []
            chunk.append(row)
        flush()
        return results

    def _generate_chunk(self, encoded: List[List[int]], max_new_tokens: int) -> List[Dict]:
        lengths = [int(len(ids)) for ids in encoded]
        n = len(encoded)
        tokens = [[] for _ in encoded]
        if max_new_tokens == 0:
            return [dict(tokens=[], text="", prompt_len=length, ttft_s=0.0, total_s=0.0)
                    for length in lengths]
        width = max(lengths)
        pad = self.tokenizer.pad_token_id
        ids = torch.tensor([[pad] * (width - len(row)) + row for row in encoded],
                           dtype=torch.long, device=self.device)
        mask = torch.tensor([[0] * (width - len(row)) + [1] * len(row) for row in encoded],
                            dtype=torch.long, device=self.device)
        positions = mask.cumsum(-1) - 1
        positions.masked_fill_(mask == 0, 0)
        # Allocate once: decode uses views instead of concatenating a growing
        # attention mask and reducing its rows on every generated token.
        mask_buffer = torch.ones((n, width + max_new_tokens), dtype=mask.dtype,
                                 device=self.device)
        mask_buffer[:, :width] = mask
        decode_positions = torch.tensor(lengths, dtype=torch.long,
                                        device=self.device).unsqueeze(-1)
        prefill_cache_position = torch.arange(width, device=self.device)
        decode_cache_position = torch.tensor([width], device=self.device)
        done = [False] * n
        completed_at = [None] * n
        eos = self.tokenizer.eos_token_id

        def record(next_ids):
            # One device-to-host transfer per step, not one .item() per row.
            values = next_ids.squeeze(-1).tolist()
            elapsed = time.perf_counter() - start
            for i, tok in enumerate(values):
                if not done[i]:
                    tokens[i].append(int(tok))
                    if tok == eos:
                        done[i] = True
                        completed_at[i] = elapsed

        self._sync()
        start = time.perf_counter()
        with sdpa_kernel(SDPBackend.MATH):
            out = self.model(input_ids=ids, attention_mask=mask,
                             position_ids=positions, use_cache=True,
                             past_key_values=DynamicCache(),
                             cache_position=prefill_cache_position,
                             num_logits_to_keep=1)
            past = out.past_key_values
            next_ids = out.logits[:, -1:].argmax(-1)
            self._sync()
            ttft = time.perf_counter() - start
            if self.semantics == "standard":
                record(next_ids)  # Prefill's prediction is the first output token.
                steps = max_new_tokens - 1
            else:
                # Explicit compatibility with the supplied reference, not a silent
                # modification of baseline or reference and not reference replay.
                steps = max_new_tokens
            for step in range(steps):
                if all(done):
                    break
                out = self.model(input_ids=next_ids,
                                 attention_mask=mask_buffer[:, :width + step + 1],
                                 position_ids=decode_positions, past_key_values=past,
                                 cache_position=decode_cache_position,
                                 use_cache=True, num_logits_to_keep=1)
                past = out.past_key_values
                next_ids = out.logits[:, -1:].argmax(-1)
                record(next_ids)
                decode_positions.add_(1)
                decode_cache_position.add_(1)
            self._sync()
            elapsed = time.perf_counter() - start
        return [dict(tokens=row, text=self.tokenizer.decode(row, skip_special_tokens=True),
                     prompt_len=lengths[i], ttft_s=float(ttft),
                     total_s=float(completed_at[i] if completed_at[i] is not None else elapsed))
                for i, row in enumerate(tokens)]


def create_runner(model_id: str):
    return BatchedGreedyRunner(model_id)
