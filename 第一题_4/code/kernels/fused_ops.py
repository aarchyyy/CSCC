"""
fused_ops.py —— 加载 HIP 内核并提供 Python 接口

通过 torch.utils.cpp_extension.load 在 ROCm/DCU 环境自动用 hipcc 编译 .hip 内核。
首次运行会编译（需要 ninja），之后缓存。

用法：
    from kernels.fused_ops import rmsnorm, rope, silu_mul

    # y = rmsnorm(x + residual) * weight
    y = rmsnorm(x, weight, residual=res, eps=1e-5)

    # 原地 RoPE 旋转
    rope(q, k, pos, nhead=28, nkv_head=4, theta_base=10000.0)

    # out = silu(gate) * up
    out = silu_mul(gate, up)
"""

from pathlib import Path

import torch
from torch.utils.cpp_extension import load

_HERE = Path(__file__).resolve().parent

# 内核源文件（.hip 会被 torch 扩展当作 CUDA/HIP 源用 hipcc 编译）
_sources = [
    str(_HERE / "rmsnorm_fused.hip"),
    str(_HERE / "rope_fused.hip"),
    str(_HERE / "silu_mul_fused.hip"),
    str(_HERE / "bindings.cpp"),
]

_mod = load(
    name="dcu_fused_ops",
    sources=_sources,
    extra_cflags=["-O3"],
    extra_cuda_cflags=["-O3"],
    verbose=False,
)


def rmsnorm(x: torch.Tensor, weight: torch.Tensor,
            residual: torch.Tensor | None = None, eps: float = 1e-5) -> torch.Tensor:
    """融合 RMSNorm。x/weight/residual 均为 fp16 CUDA 张量，shape [*, cols]。"""
    return _mod.rmsnorm(x.contiguous(), weight.contiguous(), residual, eps)


def rope(q: torch.Tensor, k: torch.Tensor, pos: torch.Tensor,
         nhead: int, nkv_head: int, theta_base: float = 10000.0) -> None:
    """原地 RoPE 旋转。q: [seq, nhead, dim], k: [seq, nkv_head, dim], pos: [seq] int32。"""
    _mod.rope(q, k, pos, nhead, nkv_head, theta_base)


def silu_mul(gate: torch.Tensor, up: torch.Tensor) -> torch.Tensor:
    """SwiGLU 中 silu(gate) * up 的融合实现。"""
    return _mod.silu_mul(gate.contiguous(), up.contiguous())


if __name__ == "__main__":
    # 冒烟测试：验证内核数值正确性
    torch.manual_seed(0)
    x = torch.randn(4, 4096, dtype=torch.float16, device="cuda")
    w = torch.randn(4096, dtype=torch.float16, device="cuda")
    res = torch.randn(4, 4096, dtype=torch.float16, device="cuda")

    y = rmsnorm(x, w, residual=res, eps=1e-5)
    ref = torch.nn.functional.rms_norm(x.float() + res.float(),
                                       (4096,), w.float(), 1e-5).half()
    err = (y - ref).abs().max().item()
    print(f"RMSNorm 最大误差: {err:.6f}")

    gate = torch.randn(4, 4096, dtype=torch.float16, device="cuda")
    up = torch.randn(4, 4096, dtype=torch.float16, device="cuda")
    out = silu_mul(gate, up)
    ref2 = (torch.nn.functional.silu(gate.float()) * up.float()).half()
    print(f"silu_mul 最大误差: {(out - ref2).abs().max().item():.6f}")
