"""Explicitly built, graph-safe HIP RoPE + RMSNorm + SiLU*Up probe.

build_library(build_dir) runs the existing hipcc once, before graph capture.
ExactRope(path, native) wraps RoPE, RMSNorm, and SiLU*Up with strict 0-ULP semantics.
"""
from __future__ import annotations

import ctypes
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

import torch


def build_library(build_dir, hipcc="/opt/dtk/bin/hipcc", arch=None):
    if not torch.cuda.is_available() or not torch.version.hip:
        raise RuntimeError("RoPE experiment requires the existing HIP runtime")
    compiler = shutil.which(hipcc)
    if compiler is None:
        raise RuntimeError(f"Existing hipcc not found: {hipcc}")
    source = Path(__file__).with_suffix(".hip")
    arch = arch or torch.cuda.get_device_properties(torch.cuda.current_device()).gcnArchName
    if not arch.startswith("gfx") or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789_:+-" for c in arch):
        raise ValueError(f"Unexpected architecture: {arch!r}")
    flags = ["-O3", "-shared", "-fPIC", "-fno-fast-math", "-ffp-contract=off",
             f"--offload-arch={arch}"]
    digest = hashlib.sha256(source.read_bytes() + repr(flags).encode()).hexdigest()[:16]
    directory = Path(build_dir).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    library = directory / f"rope_exact_{digest}.so"
    command = [compiler, *flags, str(source.resolve()), "-o", str(library)]
    if library.exists():
        raise FileExistsError(f"Build output already exists: {library}")
    result = subprocess.run(command, text=True, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, check=False)
    (directory / f"build-{digest}.log").write_text(result.stdout)
    if result.returncode:
        raise RuntimeError(f"HIP build failed ({result.returncode}): {result.stdout}")
    metadata = {"command": command, "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                "library_sha256": hashlib.sha256(library.read_bytes()).hexdigest(), "arch": arch}
    library.with_suffix(".build.json").write_text(json.dumps(metadata, indent=2) + "\n")
    return library


class ExactRope:
    def __init__(self, library_path, native_rope=None, native_rmsnorm=None, native_mlp=None, native_repeat_kv=None):
        if native_rope is None:
            from transformers.models.qwen2.modeling_qwen2 import apply_rotary_pos_emb
            native_rope = apply_rotary_pos_emb
        self.native_rope = native_rope
        self.native_rmsnorm = native_rmsnorm
        self.native_mlp = native_mlp
        self.native_repeat_kv = native_repeat_kv
        self.library_path = str(Path(library_path).resolve())
        self.library = ctypes.CDLL(self.library_path)

        # 1. RoPE
        self.kernel = self.library.rope_exact_f16
        self.kernel.argtypes = [ctypes.c_void_p] * 6 + [ctypes.c_int64] * 4 + [ctypes.c_void_p]
        self.kernel.restype = ctypes.c_int

        # 2. RMSNorm
        self.rmsnorm_kernel = getattr(self.library, "rmsnorm_exact_1536_f16", None)
        if self.rmsnorm_kernel is not None:
            self.rmsnorm_kernel.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                                            ctypes.c_int64, ctypes.c_float, ctypes.c_void_p]
            self.rmsnorm_kernel.restype = ctypes.c_int
        self.rmsnorm_decode_kernel = getattr(self.library, "rmsnorm_decode_1536_f16", None)
        if self.rmsnorm_decode_kernel is not None:
            self.rmsnorm_decode_kernel.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                                                   ctypes.c_int64, ctypes.c_float, ctypes.c_void_p]
            self.rmsnorm_decode_kernel.restype = ctypes.c_int

        # 3. SiLU * Up
        self.silu_mul_kernel = getattr(self.library, "silu_mul_exact_f16", None)
        if self.silu_mul_kernel is not None:
            self.silu_mul_kernel.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                                             ctypes.c_int64, ctypes.c_void_p]
            self.silu_mul_kernel.restype = ctypes.c_int

        self.packed_silu_mul_kernel = getattr(self.library, "packed_gate_up_silu_mul_exact_f16", None)
        if self.packed_silu_mul_kernel is not None:
            self.packed_silu_mul_kernel.argtypes = [ctypes.c_void_p, ctypes.c_void_p,
                                                    ctypes.c_int64, ctypes.c_int64, ctypes.c_void_p]
            self.packed_silu_mul_kernel.restype = ctypes.c_int

        # 4. KV update + repeat 6 (strided)
        self.kv_update_kernel = getattr(self.library, "kv_update_repeat6_f16", None)
        if self.kv_update_kernel is not None:
            self.kv_update_kernel.argtypes = [
                ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                ctypes.c_int64, ctypes.c_int64, ctypes.c_int64,
                ctypes.c_int64, ctypes.c_int64, ctypes.c_int64, ctypes.c_int64,
                ctypes.c_void_p
            ]
            self.kv_update_kernel.restype = ctypes.c_int

        # 5. Fused Add + RMSNorm
        self.add_rmsnorm_kernel = getattr(self.library, "add_rmsnorm_exact_1536_f16", None)
        if self.add_rmsnorm_kernel is not None:
            self.add_rmsnorm_kernel.argtypes = [
                ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                ctypes.c_void_p, ctypes.c_void_p,
                ctypes.c_int64, ctypes.c_float, ctypes.c_void_p
            ]
            self.add_rmsnorm_kernel.restype = ctypes.c_int
        self.add_rmsnorm_decode_kernel = getattr(self.library, "add_rmsnorm_decode_1536_f16", None)
        if self.add_rmsnorm_decode_kernel is not None:
            self.add_rmsnorm_decode_kernel.argtypes = [
                ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                ctypes.c_void_p, ctypes.c_void_p,
                ctypes.c_int64, ctypes.c_float, ctypes.c_void_p
            ]
            self.add_rmsnorm_decode_kernel.restype = ctypes.c_int

        # 6. Fused single-token Q/K RoPE + KV Cache Repeat6 Update
        self.rope_kv_update_kernel = getattr(self.library, "rope_kv_update_repeat6_f16", None)
        if self.rope_kv_update_kernel is not None:
            self.rope_kv_update_kernel.argtypes = [
                ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                ctypes.c_int64, ctypes.c_int64, ctypes.c_void_p
            ]
            self.rope_kv_update_kernel.restype = ctypes.c_int

        # 7. Single-kernel RoPE Cos/Sin table gather
        self.rope_gather_kernel = getattr(self.library, "rope_gather_cos_sin_f16", None)
        if self.rope_gather_kernel is not None:
            self.rope_gather_kernel.argtypes = [
                ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                ctypes.c_void_p, ctypes.c_void_p,
                ctypes.c_int64, ctypes.c_int64, ctypes.c_void_p
            ]
            self.rope_gather_kernel.restype = ctypes.c_int

        self.launch_count = 0
        self.fallback_count = 0

    @staticmethod
    def physical_layout(tensor):
        if tensor.ndim != 4:
            return False
        batch, heads, sequence, dim = tensor.shape
        expected = (sequence * heads * dim, dim, heads * dim, 1)
        return all(size == 1 or actual == wanted
                   for size, actual, wanted in zip(tensor.shape, tensor.stride(), expected))

    @staticmethod
    def supports_rope(q, k, cos, sin, unsqueeze_dim=1):
        tensors = (q, k, cos, sin)
        if unsqueeze_dim != 1 or not all(isinstance(x, torch.Tensor) for x in tensors):
            return False
        if not torch.version.hip or any(x.device.type != "cuda" or x.dtype != torch.float16 for x in tensors):
            return False
        if any(x.device != q.device or x.requires_grad for x in tensors):
            return False
        if q.ndim != 4 or k.ndim != 4:
            return False
        batch, heads, sequence, dim = q.shape
        if batch < 1 or sequence < 1 or heads != 12 or dim != 128:
            return False
        if k.shape != (batch, 2, sequence, dim):
            return False
        if cos.shape != (batch, sequence, dim) or sin.shape != cos.shape:
            return False
        if not cos.is_contiguous() or not sin.is_contiguous():
            return False
        if not ExactRope.physical_layout(q) or not ExactRope.physical_layout(k):
            return False
        return (q.numel() + k.numel() + 255) // 256 < 2**31

    def apply_rope(self, q, k, cos, sin, position_ids=None, unsqueeze_dim=1):
        if not self.supports_rope(q, k, cos, sin, unsqueeze_dim):
            self.fallback_count += 1
            return self.native_rope(q, k, cos, sin, position_ids, unsqueeze_dim)
        out_q = torch.empty_like(q, memory_format=torch.preserve_format)
        out_k = torch.empty_like(k, memory_format=torch.preserve_format)
        if not self.physical_layout(out_q) or not self.physical_layout(out_k):
            self.fallback_count += 1
            return self.native_rope(q, k, cos, sin, position_ids, unsqueeze_dim)
        with torch.cuda.device(q.device):
            stream = torch.cuda.current_stream(q.device).cuda_stream
            rc = self.kernel(q.data_ptr(), k.data_ptr(), cos.data_ptr(), sin.data_ptr(),
                             out_q.data_ptr(), out_k.data_ptr(), q.shape[0], q.shape[1],
                             k.shape[1], q.shape[2], stream)
        if rc:
            raise RuntimeError(f"rope_exact_f16 HIP launch error: {rc}")
        self.launch_count += 1
        return out_q, out_k

    def forward_rmsnorm(self, module, hidden_states):
        if (self.rmsnorm_kernel is None
            or not torch.version.hip
            or hidden_states.device.type != "cuda"
            or hidden_states.dtype != torch.float16
            or hidden_states.requires_grad
            or not hidden_states.is_contiguous()
            or hidden_states.shape[-1] != 1536
            or module.weight.dtype != torch.float16
            or module.weight.shape != (1536,)
            or not module.weight.is_contiguous()):
            return self.native_rmsnorm(module, hidden_states)

        out = torch.empty_like(hidden_states)
        rows = hidden_states.numel() // 1536
        eps = float(module.variance_epsilon)
        is_decode_seq1 = (hidden_states.ndim == 3 and hidden_states.shape[1] == 1 and self.rmsnorm_decode_kernel is not None)
        kern = self.rmsnorm_decode_kernel if is_decode_seq1 else self.rmsnorm_kernel
        with torch.cuda.device(hidden_states.device):
            stream = torch.cuda.current_stream(hidden_states.device).cuda_stream
            rc = kern(
                hidden_states.data_ptr(), module.weight.data_ptr(), out.data_ptr(),
                rows, eps, stream
            )
        if rc:
            raise RuntimeError(f"rmsnorm_exact_1536_f16 HIP launch error: {rc}")
        return out

    def forward_add_rmsnorm(self, module, residual, hidden_states):
        if (self.add_rmsnorm_kernel is None
            or not torch.version.hip
            or hidden_states.device.type != "cuda"
            or hidden_states.dtype != torch.float16
            or residual.device.type != "cuda"
            or residual.dtype != torch.float16
            or hidden_states.requires_grad
            or residual.requires_grad
            or not hidden_states.is_contiguous()
            or not residual.is_contiguous()
            or hidden_states.shape[-1] != 1536
            or residual.shape != hidden_states.shape
            or module.weight.dtype != torch.float16
            or module.weight.shape != (1536,)
            or not module.weight.is_contiguous()):
            res = residual + hidden_states
            return res, self.native_rmsnorm(module, res)

        residual_out = torch.empty_like(residual)
        norm_out = torch.empty_like(hidden_states)
        rows = hidden_states.numel() // 1536
        eps = float(module.variance_epsilon)
        is_decode_seq1 = (hidden_states.ndim == 3 and hidden_states.shape[1] == 1 and self.add_rmsnorm_decode_kernel is not None)
        kern = self.add_rmsnorm_decode_kernel if is_decode_seq1 else self.add_rmsnorm_kernel
        with torch.cuda.device(hidden_states.device):
            stream = torch.cuda.current_stream(hidden_states.device).cuda_stream
            rc = kern(
                residual.data_ptr(), hidden_states.data_ptr(), module.weight.data_ptr(),
                residual_out.data_ptr(), norm_out.data_ptr(),
                rows, eps, stream
            )
        if rc:
            raise RuntimeError(f"add_rmsnorm_exact_1536_f16 HIP launch error: {rc}")
        return residual_out, norm_out

    def forward_mlp(self, module, x):
        if (self.silu_mul_kernel is None
            or not torch.version.hip
            or x.device.type != "cuda"
            or x.dtype != torch.float16
            or x.requires_grad):
            return self.native_mlp(module, x)

        packed_weight = getattr(module, "_packed_gate_up", None)
        if (packed_weight is not None
            and getattr(self, "packed_silu_mul_kernel", None) is not None
            and x.numel() == 1536):
            gu = torch.nn.functional.linear(x, packed_weight)
            rows = gu.numel() // (8960 * 2)
            act_out = torch.empty((*gu.shape[:-1], 8960), dtype=torch.float16, device=x.device)
            with torch.cuda.device(x.device):
                stream = torch.cuda.current_stream(x.device).cuda_stream
                rc = self.packed_silu_mul_kernel(gu.data_ptr(), act_out.data_ptr(), rows, 8960, stream)
            if rc:
                raise RuntimeError(f"packed_gate_up_silu_mul_exact_f16 HIP launch error: {rc}")
            return module.down_proj(act_out)

        gate = module.gate_proj(x)
        up = module.up_proj(x)
        if (gate.dtype == torch.float16 and up.dtype == torch.float16
            and gate.shape == up.shape and gate.is_contiguous() and up.is_contiguous()):
            act_out = torch.empty_like(gate)
            n = gate.numel()
            with torch.cuda.device(gate.device):
                stream = torch.cuda.current_stream(gate.device).cuda_stream
                rc = self.silu_mul_kernel(gate.data_ptr(), up.data_ptr(), act_out.data_ptr(), n, stream)
            if rc:
                raise RuntimeError(f"silu_mul_exact_f16 HIP launch error: {rc}")
            return module.down_proj(act_out)
        return module.down_proj(module.act_fn(gate) * up)

    def update_kv_cache12(self, k, v, k_cache12_layer, v_cache12_layer, past_len, q_len, max_cache_len):
        if self.kv_update_kernel is None:
            raise RuntimeError("kv_update_kernel not loaded")
        with torch.cuda.device(k.device):
            stream = torch.cuda.current_stream(k.device).cuda_stream
            rc = self.kv_update_kernel(
                k.data_ptr(), v.data_ptr(),
                k_cache12_layer.data_ptr(), v_cache12_layer.data_ptr(),
                past_len, q_len, max_cache_len,
                k.stride(1), k.stride(2),
                v.stride(1), v.stride(2),
                stream
            )
        if rc:
            raise RuntimeError(f"kv_update_repeat6_f16 HIP launch error: {rc}")

    def rope_kv_update_cache12(self, qkv, cos, sin, out_q, k_cache12_layer, v_cache12_layer, past_len, max_cache_len):
        """Fused 0-ULP Q/K RoPE + GQA 2->12 KV cache update for single-token decode."""
        if (self.rope_kv_update_kernel is None
            or not torch.version.hip
            or qkv.device.type != "cuda"
            or qkv.dtype != torch.float16
            or cos.dtype != torch.float16 or sin.dtype != torch.float16
            or out_q.dtype != torch.float16
            or qkv.shape != (1, 1, 2048)
            or cos.shape != (1, 1, 128) or sin.shape != (1, 1, 128)
            or out_q.shape != (1, 12, 1, 128)
            or not qkv.is_contiguous()
            or not cos.is_contiguous() or not sin.is_contiguous()
            or not out_q.is_contiguous()
            or cos.device != qkv.device or sin.device != qkv.device or out_q.device != qkv.device):
            return False
        with torch.cuda.device(qkv.device):
            stream = torch.cuda.current_stream(qkv.device).cuda_stream
            rc = self.rope_kv_update_kernel(
                qkv.data_ptr(), cos.data_ptr(), sin.data_ptr(), out_q.data_ptr(),
                k_cache12_layer.data_ptr(), v_cache12_layer.data_ptr(),
                past_len, max_cache_len, stream
            )
        if rc:
            raise RuntimeError(f"rope_kv_update_repeat6_f16 HIP launch error: {rc}")
        self.launch_count += 1
        return True

    def apply_repeat_kv(self, hidden_states, n_rep):
        if hidden_states.shape[1] == 12:
            return hidden_states
        return self.native_repeat_kv(hidden_states, n_rep)

    def gather_cos_sin(self, position_ids, cos_tab, sin_tab):
        if (self.rope_gather_kernel is None
                or not torch.version.hip
                or position_ids.device.type != "cuda"
                or position_ids.dtype != torch.long
                or not position_ids.is_contiguous()
                or cos_tab.device != position_ids.device):
            return None
        total = position_ids.numel()
        out_shape = (*position_ids.shape, 128)
        out_cos = torch.empty(out_shape, dtype=torch.float16, device=position_ids.device)
        out_sin = torch.empty(out_shape, dtype=torch.float16, device=position_ids.device)
        with torch.cuda.device(position_ids.device):
            stream = torch.cuda.current_stream(position_ids.device).cuda_stream
            rc = self.rope_gather_kernel(
                position_ids.data_ptr(), cos_tab.data_ptr(), sin_tab.data_ptr(),
                out_cos.data_ptr(), out_sin.data_ptr(),
                total, cos_tab.shape[0], stream
            )
        if rc:
            raise RuntimeError(f"rope_gather_cos_sin_f16 HIP launch error: {rc}")
        return out_cos, out_sin
