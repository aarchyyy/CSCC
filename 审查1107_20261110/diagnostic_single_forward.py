"""Optional diagnostic helper for an ALREADY loaded runner.
Import has no model loading, hooks, monkey patches, device calls, or execution.
The caller must deliberately invoke inspect_single_forward, which performs one
short eager forward and synchronizing numerical checks. Never use its timing
or any enclosing generation timing as original submission performance.
"""
import json
import torch
from torch.nn.attention import SDPBackend, sdpa_kernel
from transformers.cache_utils import DynamicCache


def inspect_single_forward(runner, prompt, *, max_prompt_tokens=64):
    encoded = runner.tokenizer(prompt, return_tensors='pt', truncation=False, padding=False)
    input_ids = encoded['input_ids']
    if input_ids.shape[0] != 1 or not 1 <= input_ids.shape[1] <= max_prompt_tokens:
        raise ValueError('Diagnostic is restricted to one short nonempty prompt')
    if runner.model.training:
        raise ValueError('Diagnostic requires an already-loaded eval-mode runner')
    input_ids = input_ids.to(runner.device)
    width = input_ids.shape[1]
    positions = torch.arange(width, device=runner.device)
    with torch.inference_mode(), sdpa_kernel(SDPBackend.MATH):
        output = runner.model(
            input_ids=input_ids, attention_mask=None,
            position_ids=positions.unsqueeze(0), cache_position=positions,
            past_key_values=DynamicCache(), use_cache=True,
            num_logits_to_keep=1,
        )
        logits = output.logits
        finite = bool(torch.isfinite(logits).all().item())
        nan_count = int(torch.isnan(logits).sum().item())
        inf_count = int(torch.isinf(logits).sum().item())
        result = {
            'diagnostic_only': True,
            'performance_valid': False,
            'scope': 'one eager forward of already-loaded candidate model; not HIP Graph replay',
            'prompt_len': width,
            'logits_shape': list(logits.shape),
            'logits_dtype': str(logits.dtype),
            'finite': finite,
            'nan_count': nan_count,
            'inf_count': inf_count,
            'argmax_token': int(logits[:, -1:].argmax(-1).item()) if finite else None,
        }
        del output, logits
    if not finite:
        raise FloatingPointError(json.dumps(result, ensure_ascii=False))
    return result
