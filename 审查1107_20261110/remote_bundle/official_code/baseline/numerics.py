"""原生非Flash SDPA math与数值有效性检查，不修补或掩盖NaN/Inf。"""
from contextlib import contextmanager

import torch
from torch.nn.attention import SDPBackend, sdpa_kernel


@contextmanager
def math_attention_only():
    # FP16权重/激活保持不变；math后端使用其原生的高精度中间计算。
    # 新版torch若允许降低math累加精度，明确关闭并在退出时恢复原状态。
    cuda = torch.backends.cuda
    getter = getattr(cuda, "fp16_bf16_reduction_math_sdp_allowed", None)
    setter = getattr(cuda, "allow_fp16_bf16_reduction_math_sdp", None)
    previous = getter() if getter is not None and setter is not None else None
    try:
        if previous is not None:
            setter(False)
        with sdpa_kernel(SDPBackend.MATH):
            yield
    finally:
        if previous is not None:
            setter(previous)


def require_finite_logits(logits, *, stage):
    if not isinstance(logits, torch.Tensor) or logits.numel() == 0:
        raise FloatingPointError(f"{stage}: logits为空或不是张量，拒绝生成token")
    if not torch.isfinite(logits).all().item():
        nan_count = torch.isnan(logits).sum().item()
        inf_count = torch.isinf(logits).sum().item()
        raise FloatingPointError(
            f"{stage}: logits含NaN/Inf（NaN={nan_count}, Inf={inf_count}, "
            f"shape={tuple(logits.shape)}, dtype={logits.dtype}）；"
            "已在argmax之前停止，禁止保存参考；请检查注意力计算和设备环境")


def attention_numerical_probe(device):
    """小型溢出探针：旧FP16先乘后缩放会溢出；math结果须有限且与FP32对照接近。"""
    q = torch.full((1, 1, 2, 128), 29.0, device=device, dtype=torch.float16)
    k = q.clone()
    v = torch.arange(256, device=device, dtype=torch.float16).view(1, 1, 2, 128) / 256
    with torch.inference_mode(), math_attention_only():
        actual = torch.nn.functional.scaled_dot_product_attention(q, k, v, is_causal=True)
        scores = (q.float() @ k.float().transpose(-2, -1)) / (128 ** 0.5)
        causal = torch.ones((2, 2), device=device, dtype=torch.bool).tril()
        expected = scores.masked_fill(~causal, float("-inf")).softmax(-1) @ v.float()
        require_finite_logits(actual, stage="SDPA math数值探针")
        torch.testing.assert_close(actual.float(), expected, atol=2e-3, rtol=2e-3)
    return float((actual.float() - expected).abs().max().item())
