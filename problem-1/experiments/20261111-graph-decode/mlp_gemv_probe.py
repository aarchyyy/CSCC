"""Isolated real-weight, synthetic-input GEMV + SwiGLU screening; not model evaluation."""
import ctypes
import hashlib
import json
import os
import statistics
from pathlib import Path

import torch
import torch.nn.functional as F
from safetensors import safe_open

root = Path(os.environ['OPT_WORKDIR'])
model = Path(os.environ['MODEL_PATH'])
hip = ctypes.CDLL(str(root / 'mlp_gemv_probe.so'))
actlib = ctypes.CDLL(str(root / 'qkv_candidate/submission/rope_exact.so'))
hip.run_mlp_gemv.argtypes = [ctypes.c_void_p] * 4
hip.run_mlp_gemv.restype = ctypes.c_int
actlib.packed_gate_up_silu_mul_exact_f16.argtypes = [ctypes.c_void_p, ctypes.c_void_p,
                                                    ctypes.c_int64, ctypes.c_int64, ctypes.c_void_p]
actlib.packed_gate_up_silu_mul_exact_f16.restype = ctypes.c_int

with safe_open(model / 'model.safetensors', framework='pt', device='cpu') as f:
    w = torch.cat([f.get_tensor('model.layers.0.mlp.gate_proj.weight'),
                   f.get_tensor('model.layers.0.mlp.up_proj.weight')]).to('cuda', dtype=torch.float16).contiguous()
assert tuple(w.shape) == (17920, 1536) and w.dtype == torch.float16
torch.manual_seed(112026)
x = torch.randn((1, 1, 1536), device='cuda', dtype=torch.float16)
y0 = torch.empty((8960,), device='cuda', dtype=torch.float16)
y1 = torch.empty_like(y0)

def baseline():
    gu = F.linear(x, w)
    rc = actlib.packed_gate_up_silu_mul_exact_f16(gu.data_ptr(), y0.data_ptr(), 1, 8960,
                                                   torch.cuda.current_stream().cuda_stream)
    if rc: raise RuntimeError(f'activation error {rc}')

def candidate():
    rc = hip.run_mlp_gemv(x.data_ptr(), w.data_ptr(), y1.data_ptr(),
                           torch.cuda.current_stream().cuda_stream)
    if rc: raise RuntimeError(f'GEMV error {rc}')

for _ in range(5): baseline(); candidate()
torch.cuda.synchronize()
g0, g1 = torch.cuda.CUDAGraph(), torch.cuda.CUDAGraph()
with torch.cuda.graph(g0): baseline()
with torch.cuda.graph(g1): candidate()
g0.replay(); g1.replay(); torch.cuda.synchronize()
delta = (y0.float() - y1.float()).abs()
comparison = {'same_count': int((y0 == y1).sum().item()), 'total': y0.numel(),
              'max_abs': float(delta.max().item()), 'mean_abs': float(delta.mean().item()),
              'finite_baseline': bool(torch.isfinite(y0).all().item()),
              'finite_candidate': bool(torch.isfinite(y1).all().item())}
samples = []
for name in ('baseline', 'candidate', 'candidate', 'baseline',
             'candidate', 'baseline', 'baseline', 'candidate'):
    graph = g0 if name == 'baseline' else g1
    start, end = torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)
    start.record()
    for _ in range(100): graph.replay()
    end.record(); end.synchronize()
    samples.append({'name': name, 'ms_per_replay': start.elapsed_time(end) / 100})
summary = {name: statistics.median(s['ms_per_replay'] for s in samples if s['name'] == name)
           for name in ('baseline', 'candidate')}
result = {'note': 'Real layer-0 gate/up weights, one synthetic fixed input; single stream, '
                  'Graph CUDA-event timing. Isolated screening, not end-to-end correctness or score.',
          'source_sha256': hashlib.sha256((root/'mlp_gemv_probe.hip').read_bytes()).hexdigest(),
          'weight_shape': list(w.shape), 'input_seed': 112026, 'comparison': comparison,
          'samples': samples, 'median_ms_per_replay': summary}
(root/'mlp_gemv_probe.json').write_text(json.dumps(result, indent=2)+'\n')
print(json.dumps(result, indent=2), flush=True)
