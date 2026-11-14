"""Native gfx936 QKV+RoPE for initial batch1 FP16 prefill M=2..64.

No evaluation input/reference access, weight edits, or fallback inside this path.
The caller retains the original path for decode and other unsupported phases.
"""
import ctypes
import hashlib
import json
import os
import subprocess
import tempfile
import torch
from transformers.models.qwen2 import modeling_qwen2 as qwen

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

class SmallQKV:
    def __init__(self, here):
        if os.environ.get('SMALL_QKV', '1') not in ('0', '1'):
            raise ValueError('SMALL_QKV must be 0 or 1')
        self.config = json.loads((here / 'smallwidth_config.json').read_text())
        arch = torch.cuda.get_device_properties(0).gcnArchName
        if not torch.version.hip or arch != self.config['arch']:
            raise RuntimeError('Small-width QKV requires the validated gfx936 architecture')
        self.parameters = self.config['parameters']
        for m in range(2, 65):
            p = self.parameters[str(m)]
            if ((p['q'] >> 24) & 15) != 1 or ((p['k'] >> 24) & 15) != ((p['v'] >> 24) & 15):
                raise ValueError('Invalid small-width QKV split configuration')
        self.build_dir = tempfile.TemporaryDirectory(prefix='qwen_smallwidth_qkv_')
        source = here / 'smallwidth_qkv.hip'
        target = os.path.join(self.build_dir.name, 'smallwidth_qkv.so')
        command = ['/opt/dtk/bin/hipcc', '-O3', '-std=c++17', '-shared', '-fPIC',
                   '-fno-fast-math', '-ffp-contract=off', f'--offload-arch={arch}',
                   str(source), '-o', target]
        proc = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if proc.returncode:
            raise RuntimeError(f'Small-width QKV compilation failed: {proc.stdout}')
        self.library = ctypes.CDLL(target)
        self.run = self.library.run_qkv_rope
        self.run.argtypes = [ctypes.c_void_p] * 8 + [ctypes.c_int] * 4 + [ctypes.c_void_p]
        self.run.restype = ctypes.c_int
        self.dispatches = 0  # Python eager/capture calls; not device graph replays.
        self.build = dict(arch=arch, source_sha256=sha(source), config_sha256=sha(here / 'smallwidth_config.json'),
                          library_sha256=hashlib.sha256(open(target, 'rb').read()).hexdigest(), command=command)
        print('SMALL_QKV_BUILD ' + json.dumps(self.build), flush=True)

    def supported(self, module, x, past, output_attentions, positions):
        if os.environ.get('SMALL_QKV', '1') == '0':
            return False
        if x.ndim != 3 or x.shape[0] != 1 or not 2 <= x.shape[1] <= 64:
            return False
        if output_attentions or positions is None:
            return False
        return past is None or past.get_seq_length(module.layer_idx) == 0

    def forward(self, module, x, attention_mask, past, cache_position, positions):
        m = x.shape[1]
        w = getattr(module, '_packed_qkv_weight', None)
        b = getattr(module, '_packed_qkv_bias', None)
        cos, sin = positions
        if (x.dtype != torch.float16 or x.device.type != 'cuda' or x.requires_grad
                or x.shape[-1] != 1536 or not x.is_contiguous() or x.data_ptr() % 8
                or w is None or w.dtype != x.dtype or w.device != x.device
                or tuple(w.shape) != (2048, 1536) or not w.is_contiguous() or w.data_ptr() % 8
                or module.num_heads != 12 or module.num_key_value_heads != 2):
            raise ValueError('Unsupported tensor in selected small-width QKV path; no fallback')
        if b is not None and (b.dtype != x.dtype or b.device != x.device or tuple(b.shape) != (2048,) or not b.is_contiguous()):
            raise ValueError('Invalid QKV bias')
        if any(t.dtype != x.dtype or t.device != x.device or tuple(t.shape) != (1, m, 128) or not t.is_contiguous() for t in (cos, sin)):
            raise ValueError('Invalid rotary positions in selected small-width QKV path')
        query = torch.empty((1, 12, m, 128), dtype=x.dtype, device=x.device)
        key = torch.empty((1, 2, m, 128), dtype=x.dtype, device=x.device)
        value = torch.empty_like(key)
        p = self.parameters[str(m)]
        with torch.cuda.device(x.device):
            rc = self.run(x.data_ptr(), w.data_ptr(), 0 if b is None else b.data_ptr(),
                          cos.data_ptr(), sin.data_ptr(), query.data_ptr(), key.data_ptr(), value.data_ptr(),
                          m, p['q'], p['k'], p['v'], torch.cuda.current_stream(x.device).cuda_stream)
        if rc:
            raise RuntimeError(f'Small-width QKV HIP launch failed: {rc}')
        self.dispatches += 1
        if past is not None:
            key, value = past.update(key, value, module.layer_idx,
                                    {'sin': sin, 'cos': cos, 'cache_position': cache_position})
        key = qwen.repeat_kv(key, module.num_key_value_groups)
        value = qwen.repeat_kv(value, module.num_key_value_groups)
        mask = attention_mask[:, :, :, :key.shape[-2]] if attention_mask is not None else None
        if mask is not None:
            query, key, value = query.contiguous(), key.contiguous(), value.contiguous()
        output = torch.nn.functional.scaled_dot_product_attention(
            query, key, value, attn_mask=mask,
            dropout_p=module.attention_dropout if module.training else 0.0,
            is_causal=mask is None and m > 1)
        output = output.transpose(1, 2).contiguous().view(1, m, 1536)
        return module.o_proj(output), None, past
