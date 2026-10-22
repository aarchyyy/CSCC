"""Explicitly built, graph-safe HIP RoPE probe; no installation or main edit.

build_library(build_dir) runs the existing hipcc once, before graph capture.
ExactRope(path, native).apply has the transformers apply_rotary_pos_emb API.
Unsupported input metadata goes directly to the saved native function.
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
    # Explicit unique experiment directories prevent stale binaries from being
    # silently reused. Compilation failure is a gate failure, never an install.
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
    def __init__(self, library_path, native=None):
        if native is None:
            from transformers.models.qwen2.modeling_qwen2 import apply_rotary_pos_emb
            native = apply_rotary_pos_emb
        self.native = native
        self.library_path = str(Path(library_path).resolve())
        self.library = ctypes.CDLL(self.library_path)
        self.kernel = self.library.rope_exact_f16
        self.kernel.argtypes = [ctypes.c_void_p] * 6 + [ctypes.c_int64] * 4 + [ctypes.c_void_p]
        self.kernel.restype = ctypes.c_int
        # Counts Python dispatch/capture calls, not subsequent graph replays.
        self.launch_count = 0
        self.fallback_count = 0

    @staticmethod
    def physical_layout(tensor):
        if tensor.ndim != 4:
            return False
        batch, heads, sequence, dim = tensor.shape
        expected = (sequence * heads * dim, dim, heads * dim, 1)
        # A size-one dimension's stride cannot affect physical indexing.
        return all(size == 1 or actual == wanted
                   for size, actual, wanted in zip(tensor.shape, tensor.stride(), expected))

    @staticmethod
    def supports(q, k, cos, sin, unsqueeze_dim=1):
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
        # Exactly the dense transpose emitted by Qwen q_proj/k_proj.
        if not ExactRope.physical_layout(q) or not ExactRope.physical_layout(k):
            return False
        return (q.numel() + k.numel() + 255) // 256 < 2**31

    def apply(self, q, k, cos, sin, position_ids=None, unsqueeze_dim=1):
        if not self.supports(q, k, cos, sin, unsqueeze_dim):
            self.fallback_count += 1
            return self.native(q, k, cos, sin, position_ids, unsqueeze_dim)
        out_q = torch.empty_like(q, memory_format=torch.preserve_format)
        out_k = torch.empty_like(k, memory_format=torch.preserve_format)
        if not self.physical_layout(out_q) or not self.physical_layout(out_k):
            # Do not alter attention layout in a supposedly elementwise change.
            self.fallback_count += 1
            return self.native(q, k, cos, sin, position_ids, unsqueeze_dim)
        with torch.cuda.device(q.device):
            stream = torch.cuda.current_stream(q.device).cuda_stream
            rc = self.kernel(q.data_ptr(), k.data_ptr(), cos.data_ptr(), sin.data_ptr(),
                             out_q.data_ptr(), out_k.data_ptr(), q.shape[0], q.shape[1],
                             k.shape[1], q.shape[2], stream)
        if rc:
            raise RuntimeError(f"rope_exact_f16 HIP launch error: {rc}")
        self.launch_count += 1
        return out_q, out_k
