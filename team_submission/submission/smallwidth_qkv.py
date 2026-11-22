"""Native gfx936 0-ULP operator suite for:
1) Initial batch=1 FP16 short prefill M=2..64 (unified 72-WG QKV+RoPE+KV2 + causal GQA2 SDPA +
   M=2..32 0-ULP Coalesced-LDS GateUpSiLU & Split-8 Down_proj + fused PostGSU<8>+Add+RMSNorm);
2) Position-independent slot-mapped FP16 decode B=1..16 (fused QKV+RoPE+KV2 + 512t prefetched GQA2 SDPA +
   192-WG Coalesced-LDS Split-4 o_proj + fused PostGSU<4>+Add+RMSNorm +
   560-WG Coalesced-LDS GateUpSiLU + 384-WG Coalesced-LDS Split-8 Down_proj + fused PostGSU<8>+Add+RMSNorm);
3) Zero-spill 4-chunk unrolled Coalesced-LDS LM-Head ([M, 1536] x [151936, 1536]^T, M=1..16).

No evaluation input/reference access, weight edits, or silent numerical drift.
"""
from __future__ import annotations
import ctypes
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import threading
import torch
from transformers.models.qwen2 import modeling_qwen2 as qwen


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class SmallQKV:
    def __init__(self, here):
        for env_name in (
            'FUSED_QKV', 'SMALL_QKV', 'FAST_PREFILL_MLP', 'FAST_PREFILL_O',
            'FAST_DECODE_OPS', 'DECODE_B1_DPP', 'FUSED_POSTGSU_NORM', 'FAST_LM_HEAD',
        ):
            default_val = '0' if env_name in ('FAST_PREFILL_O', 'DECODE_B1_DPP') else '1'
            if os.environ.get(env_name, default_val) not in ('0', '1'):
                raise ValueError(f'{env_name} must be 0 or 1')
        self.config = json.loads((here / 'smallwidth_config.json').read_text())
        self._tls = threading.local()
        self.dispatches = 0
        self.prefill_mlp_dispatches = 0
        self.decode_attn_dispatches = 0
        self.decode_mlp_dispatches = 0
        self.fused_postgsu_norm_dispatches = 0
        self.lm_head_dispatches = 0
        self.enabled = False

        arch = torch.cuda.get_device_properties(0).gcnArchName if torch.cuda.is_available() else 'none'
        all_disabled = all(
            os.environ.get(k, '1') == '0'
            for k in ('SMALL_QKV', 'FAST_PREFILL_MLP', 'FAST_DECODE_OPS', 'FAST_LM_HEAD')
        )
        fused_qkv_disabled = os.environ.get('FUSED_QKV', '1') == '0'
        if not torch.version.hip or arch != self.config['arch'] or all_disabled or fused_qkv_disabled:
            if all_disabled:
                reason = 'disabled by environment flags'
            elif fused_qkv_disabled:
                reason = 'disabled because FUSED_QKV=0 (small-width QKV/decode kernels require packed QKV weights)'
            else:
                reason = f"architecture {arch!r} differs from validated {self.config['arch']!r}; using portable HIP/PyTorch path"
            self.build = dict(
                arch=arch,
                enabled=False,
                reason=reason,
            )
            print('SMALL_QKV_BUILD ' + json.dumps(self.build), flush=True)
            return

        hipcc = shutil.which(os.environ.get('HIPCC', '/opt/dtk/bin/hipcc')) or shutil.which('hipcc')
        if hipcc is None:
            raise RuntimeError('HIP compiler unavailable for small-width kernels')

        self.parameters = self.config['parameters']
        for m in range(2, 65):
            p = self.parameters[str(m)]
            if (((p['q'] >> 24) & 15) != 1
                    or ((p['k'] >> 24) & 15) != ((p['v'] >> 24) & 15)
                    or ((p['o'] >> 24) & 15) != 1
                    or ((p['gate'] >> 24) & 15) != 1
                    or p['gate'] != p['up']
                    or ((p['down'] >> 24) & 15) != 8
                    or (p['down'] & 255) < 2):
                raise ValueError(f'Invalid small-width configuration at M={m}')

        self.build_dir = tempfile.TemporaryDirectory(prefix='qwen_smallwidth_qkv_')
        source = here / 'smallwidth_qkv.hip'
        target = os.path.join(self.build_dir.name, 'smallwidth_qkv.so')
        command = [
            hipcc, '-O3', '-std=c++17', '-shared', '-fPIC',
            '-fno-fast-math', '-ffp-contract=off', f'--offload-arch={arch}',
            str(source), '-o', target,
        ]
        proc = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if proc.returncode:
            raise RuntimeError(f'Small-width HIP compilation failed: {proc.stdout}')
        self.library = ctypes.CDLL(target)

        # 1. Legacy standalone QKV+RoPE entrypoint
        self.run = self.library.run_qkv_rope
        self.run.argtypes = [ctypes.c_void_p] * 8 + [ctypes.c_int] * 4 + [ctypes.c_void_p]
        self.run.restype = ctypes.c_int

        # 2. Full short-prefill attention block (QKV+RoPE+KV2 + Causal SDPA + optional o_proj)
        self.run_prefill_attn = self.library.run_prefill_attn_full
        self.run_prefill_attn.argtypes = [ctypes.c_void_p] * 12 + [ctypes.c_int] * 6 + [ctypes.c_void_p]
        self.run_prefill_attn.restype = ctypes.c_int

        # 3. Full short-prefill 0-ULP Coalesced-LDS MLP block (+ optional fused PostGSU<8>+Add+RMSNorm)
        self.run_prefill_mlp = self.library.run_prefill_mlp_full
        self.run_prefill_mlp.argtypes = [ctypes.c_void_p] * 9 + [ctypes.c_int] * 3 + [ctypes.c_float, ctypes.c_void_p]
        self.run_prefill_mlp.restype = ctypes.c_int

        # 4. Full position-independent decode attention block (+ optional fused PostGSU<4>+Add+RMSNorm)
        self.run_decode_attn = self.library.run_decode_attn_full
        self.run_decode_attn.argtypes = [ctypes.c_void_p] * 17 + [ctypes.c_int] * 2 + [ctypes.c_float, ctypes.c_void_p]
        self.run_decode_attn.restype = ctypes.c_int

        # 5. Full decode MLP block (+ optional fused PostGSU<8>+Add+RMSNorm)
        self.run_decode_mlp = self.library.run_decode_mlp_full
        self.run_decode_mlp.argtypes = [ctypes.c_void_p] * 9 + [ctypes.c_int] * 2 + [ctypes.c_float, ctypes.c_void_p]
        self.run_decode_mlp.restype = ctypes.c_int

        # 6. Zero-spill 4-chunk unrolled Coalesced-LDS LM-Head (M=1..16)
        self.run_lm_head = self.library.run_lm_head_k128
        self.run_lm_head.argtypes = [ctypes.c_void_p] * 3 + [ctypes.c_int, ctypes.c_void_p]
        self.run_lm_head.restype = ctypes.c_int

        self.enabled = True
        self.build = dict(
            arch=arch,
            enabled=True,
            source_sha256=sha(source),
            config_sha256=sha(here / 'smallwidth_config.json'),
            library_sha256=hashlib.sha256(open(target, 'rb').read()).hexdigest(),
            command=command,
        )
        print('SMALL_QKV_BUILD ' + json.dumps(self.build), flush=True)

    def _scratch(self, device):
        bufs = getattr(self._tls, 'bufs', None)
        if bufs is None or bufs['device'] != device:
            bufs = {
                'device': device,
                'q': torch.empty((64, 12, 128), dtype=torch.float16, device=device),
                'attn': torch.empty((64, 1536), dtype=torch.float16, device=device),
                'inter': torch.empty((64, 8960), dtype=torch.float16, device=device),
                'part': torch.empty((8, 64, 1536), dtype=torch.float32, device=device),
            }
            self._tls.bufs = bufs
        return bufs

    def can_fuse_norm(self, norm_module, residual, hidden_states):
        if not self.enabled:
            return False
        if os.environ.get('FUSED_POSTGSU_NORM', '1') != '1' or norm_module is None or residual is None:
            return False
        if getattr(norm_module, '_forward_hooks', None) or getattr(norm_module, '_forward_pre_hooks', None):
            return False
        nw = getattr(norm_module, 'weight', None)
        return (
            torch.version.hip and not torch.is_grad_enabled()
            and isinstance(nw, torch.Tensor)
            and nw.device == hidden_states.device and nw.dtype == torch.float16
            and tuple(nw.shape) == (1536,)
            and nw.is_contiguous() and nw.data_ptr() % 8 == 0
            and isinstance(residual, torch.Tensor)
            and residual.device == hidden_states.device and residual.dtype == torch.float16
            and not residual.requires_grad and not hidden_states.requires_grad
            and residual.ndim == 3
            and residual.shape == hidden_states.shape and residual.shape[-1] == 1536
            and residual.is_contiguous() and residual.data_ptr() % 8 == 0
        )

    # ------------------------------------------------------------------
    # Short Prefill Attention (Batch = 1, M = 2..64, initial past_len=0)
    # ------------------------------------------------------------------
    def supported(self, module, x, past, output_attentions, positions):
        if not self.enabled or os.environ.get('SMALL_QKV', '1') == '0' or os.environ.get('FUSED_QKV', '1') != '1':
            return False
        if (x.ndim != 3 or x.shape[0] != 1 or not 2 <= x.shape[1] <= 64 or x.shape[2] != 1536
                or not torch.version.hip or x.dtype != torch.float16 or x.device.type != 'cuda'
                or x.requires_grad or not x.is_contiguous() or x.data_ptr() % 8 != 0):
            return False
        if output_attentions or positions is None:
            return False
        if not (past is None or past.get_seq_length(module.layer_idx) == 0):
            return False
        w = getattr(module, '_packed_qkv_weight', None)
        b = getattr(module, '_packed_qkv_bias', None)
        wo = getattr(module.o_proj, 'weight', None)
        cos, sin = positions
        if (not isinstance(w, torch.Tensor) or w.dtype != x.dtype or w.device != x.device
                or tuple(w.shape) != (2048, 1536) or not w.is_contiguous() or w.data_ptr() % 8 != 0
                or not isinstance(wo, torch.Tensor) or wo.dtype != x.dtype or wo.device != x.device
                or tuple(wo.shape) != (1536, 1536) or not wo.is_contiguous() or wo.data_ptr() % 8 != 0
                or getattr(module.o_proj, 'bias', None) is not None
                or module.num_heads != 12 or module.num_key_value_heads != 2):
            return False
        if b is not None and (not isinstance(b, torch.Tensor) or b.dtype != x.dtype or b.device != x.device
                              or tuple(b.shape) != (2048,) or not b.is_contiguous()):
            return False
        return all(
            isinstance(t, torch.Tensor) and t.dtype == x.dtype and t.device == x.device
            and tuple(t.shape) == (1, x.shape[1], 128) and t.is_contiguous()
            for t in (cos, sin)
        )

    def forward(self, module, x, attention_mask, past, cache_position, positions):
        m = x.shape[1]
        w = getattr(module, '_packed_qkv_weight', None)
        b = getattr(module, '_packed_qkv_bias', None)
        wo = getattr(module.o_proj, 'weight', None)
        cos, sin = positions
        if (x.dtype != torch.float16 or x.device.type != 'cuda' or x.requires_grad
                or x.shape[-1] != 1536 or not x.is_contiguous() or x.data_ptr() % 8
                or w is None or w.dtype != x.dtype or w.device != x.device
                or tuple(w.shape) != (2048, 1536) or not w.is_contiguous() or w.data_ptr() % 8
                or wo is None or wo.dtype != x.dtype or wo.device != x.device
                or tuple(wo.shape) != (1536, 1536) or not wo.is_contiguous() or wo.data_ptr() % 8
                or getattr(module.o_proj, 'bias', None) is not None
                or module.num_heads != 12 or module.num_key_value_heads != 2):
            raise ValueError('Unsupported tensor in selected small-width QKV path; no fallback')
        if b is not None and (b.dtype != x.dtype or b.device != x.device or tuple(b.shape) != (2048,) or not b.is_contiguous()):
            raise ValueError('Invalid QKV bias')
        if any(t.dtype != x.dtype or t.device != x.device or tuple(t.shape) != (1, m, 128) or not t.is_contiguous() for t in (cos, sin)):
            raise ValueError('Invalid rotary positions in selected small-width QKV path')

        if attention_mask is None:
            scratch = self._scratch(x.device)
            out = torch.empty((1, m, 1536), dtype=x.dtype, device=x.device)
            p = self.parameters[str(m)]
            use_fast_o = os.environ.get('FAST_PREFILL_O', '0') == '1'
            is_slot_cache2 = (past is not None and getattr(past, '_is_slot_cache2', False))
            if is_slot_cache2:
                kc2_ptr = past.key_cache2[module.layer_idx].data_ptr()
                vc2_ptr = past.value_cache2[module.layer_idx].data_ptr()
                slot_ptr = past.d_slots.data_ptr()
                max_len = past.max_cache_len
            else:
                temp_k = torch.empty((1, 2, m, 128), dtype=x.dtype, device=x.device)
                temp_v = torch.empty((1, 2, m, 128), dtype=x.dtype, device=x.device)
                kc2_ptr = temp_k.data_ptr()
                vc2_ptr = temp_v.data_ptr()
                slot_ptr = 0
                max_len = m
            with torch.cuda.device(x.device):
                rc = self.run_prefill_attn(
                    x.data_ptr(), w.data_ptr(), 0 if b is None else b.data_ptr(),
                    wo.data_ptr() if use_fast_o else 0,
                    cos.data_ptr(), sin.data_ptr(), slot_ptr,
                    scratch['q'].data_ptr(), scratch['attn'].data_ptr(),
                    kc2_ptr, vc2_ptr, out.data_ptr(),
                    m, max_len, p['q'], p['k'], p['v'], p['o'],
                    torch.cuda.current_stream(x.device).cuda_stream,
                )
            if rc:
                raise RuntimeError(f'Small-width prefill full attention HIP launch failed: {rc}')
            self.dispatches += 1
            if past is not None and not is_slot_cache2:
                past.update(temp_k, temp_v, module.layer_idx,
                            {'sin': sin, 'cos': cos, 'cache_position': cache_position})
            if not use_fast_o:
                out = module.o_proj(out)
            return out, None, past

        query = torch.empty((1, 12, m, 128), dtype=x.dtype, device=x.device)
        key = torch.empty((1, 2, m, 128), dtype=x.dtype, device=x.device)
        value = torch.empty_like(key)
        p = self.parameters[str(m)]
        with torch.cuda.device(x.device):
            rc = self.run(
                x.data_ptr(), w.data_ptr(), 0 if b is None else b.data_ptr(),
                cos.data_ptr(), sin.data_ptr(), query.data_ptr(), key.data_ptr(), value.data_ptr(),
                m, p['q'], p['k'], p['v'], torch.cuda.current_stream(x.device).cuda_stream,
            )
        if rc:
            raise RuntimeError(f'Small-width QKV HIP launch failed: {rc}')
        self.dispatches += 1
        if past is not None:
            key, value = past.update(key, value, module.layer_idx,
                                    {'sin': sin, 'cos': cos, 'cache_position': cache_position})
        key = qwen.repeat_kv(key, module.num_key_value_groups)
        value = qwen.repeat_kv(value, module.num_key_value_groups)
        mask = attention_mask[:, :, :, :key.shape[-2]]
        query, key, value = query.contiguous(), key.contiguous(), value.contiguous()
        output = torch.nn.functional.scaled_dot_product_attention(
            query, key, value, attn_mask=mask,
            dropout_p=module.attention_dropout if module.training else 0.0,
            is_causal=False,
        )
        output = output.transpose(1, 2).contiguous().view(1, m, 1536)
        return module.o_proj(output), None, past

    # ------------------------------------------------------------------
    # Short Prefill 0-ULP Coalesced-LDS MLP (Batch = 1, M = 2..32)
    # ------------------------------------------------------------------
    def prefill_mlp_supported(self, module, x):
        if not self.enabled or os.environ.get('FAST_PREFILL_MLP', '1') != '1':
            return False
        w_gu = getattr(module, '_packed_gate_up', None)
        w_d = getattr(module.down_proj, 'weight', None)
        return (
            torch.version.hip and x.ndim == 3 and x.shape[0] == 1 and 2 <= x.shape[1] <= 32
            and x.shape[2] == 1536 and x.dtype == torch.float16 and x.device.type == 'cuda'
            and not x.requires_grad and x.is_contiguous() and x.data_ptr() % 8 == 0
            and isinstance(w_gu, torch.Tensor) and w_gu.dtype == torch.float16
            and w_gu.device == x.device and tuple(w_gu.shape) == (17920, 1536)
            and w_gu.is_contiguous() and w_gu.data_ptr() % 8 == 0
            and isinstance(w_d, torch.Tensor) and w_d.dtype == torch.float16
            and w_d.device == x.device and tuple(w_d.shape) == (1536, 8960)
            and w_d.is_contiguous() and w_d.data_ptr() % 8 == 0
            and getattr(module.down_proj, 'bias', None) is None
        )

    def forward_prefill_mlp(self, module, x, residual=None, norm_module=None):
        m = x.shape[1]
        w_gu = module._packed_gate_up
        w_d = module.down_proj.weight
        scratch = self._scratch(x.device)
        fused = (residual is not None and norm_module is not None)
        out = torch.empty_like(residual) if fused else torch.empty((1, m, 1536), dtype=x.dtype, device=x.device)
        norm_out = torch.empty_like(x) if fused else None
        p = self.parameters[str(m)]
        with torch.cuda.device(x.device):
            rc = self.run_prefill_mlp(
                x.data_ptr(), w_gu.data_ptr(), w_d.data_ptr(),
                residual.data_ptr() if fused else 0,
                norm_module.weight.data_ptr() if fused else 0,
                scratch['inter'].data_ptr(), scratch['part'].data_ptr(),
                out.data_ptr(), norm_out.data_ptr() if fused else 0,
                m, p['gate'], p['down'],
                float(norm_module.variance_epsilon) if fused else 0.0,
                torch.cuda.current_stream(x.device).cuda_stream,
            )
        if rc:
            raise RuntimeError(f'Small-width prefill MLP HIP launch failed: {rc}')
        self.prefill_mlp_dispatches += 1
        if fused:
            self.fused_postgsu_norm_dispatches += 1
            return out, norm_out
        return out

    # ------------------------------------------------------------------
    # Position-Independent Single & Batched Decode Attention (B = 1..16)
    # ------------------------------------------------------------------
    def decode_attn_supported(self, module, x, attention_mask, past, output_attentions, cache_position, positions):
        if not self.enabled or os.environ.get('FAST_DECODE_OPS', '1') == '0' or os.environ.get('FUSED_QKV', '1') != '1':
            return False
        if (past is None or not getattr(past, '_is_slot_cache2', False)
                or past.max_cache_len > 1024 or attention_mask is not None
                or output_attentions or positions is None):
            return False
        if x.ndim != 3 or not 1 <= x.shape[0] <= 16 or x.shape[1] != 1 or x.shape[2] != 1536:
            return False
        bsz = x.shape[0]
        if (cache_position is not None and
                (cache_position.dtype != torch.long or cache_position.device != x.device
                 or tuple(cache_position.shape) != (bsz,) or not cache_position.is_contiguous())):
            return False
        w = getattr(module, '_packed_qkv_weight', None)
        wo = getattr(module.o_proj, 'weight', None)
        cos, sin = positions
        return (
            torch.version.hip and x.dtype == torch.float16 and x.device.type == 'cuda'
            and not x.requires_grad and x.is_contiguous() and x.data_ptr() % 8 == 0
            and isinstance(w, torch.Tensor) and w.dtype == torch.float16 and w.device == x.device
            and tuple(w.shape) == (2048, 1536) and w.is_contiguous() and w.data_ptr() % 8 == 0
            and isinstance(wo, torch.Tensor) and wo.dtype == torch.float16 and wo.device == x.device
            and tuple(wo.shape) == (1536, 1536) and wo.is_contiguous() and wo.data_ptr() % 8 == 0
            and getattr(module.o_proj, 'bias', None) is None
            and cos.dtype == torch.float16 and sin.dtype == torch.float16
            and tuple(cos.shape) == (bsz, 1, 128) and tuple(sin.shape) == (bsz, 1, 128)
            and cos.is_contiguous() and sin.is_contiguous()
            and module.num_heads == 12 and module.num_key_value_heads == 2
        )

    def forward_decode_attn(self, module, x, past, cache_position, positions, residual=None, norm_module=None):
        bsz = x.shape[0]
        w = module._packed_qkv_weight
        b = getattr(module, '_packed_qkv_bias', None)
        wo = module.o_proj.weight
        cos, sin = positions
        pos_ptr = cache_position.data_ptr() if cache_position is not None else past.d_positions.data_ptr()
        scratch = self._scratch(x.device)
        fused = (residual is not None and norm_module is not None)
        out = torch.empty_like(residual) if fused else torch.empty((bsz, 1, 1536), dtype=x.dtype, device=x.device)
        norm_out = torch.empty_like(x) if fused else None
        with torch.cuda.device(x.device):
            rc = self.run_decode_attn(
                x.data_ptr(), w.data_ptr(), 0 if b is None else b.data_ptr(), wo.data_ptr(),
                cos.data_ptr(), sin.data_ptr(),
                pos_ptr, past.d_slots.data_ptr(),
                residual.data_ptr() if fused else 0,
                norm_module.weight.data_ptr() if fused else 0,
                scratch['q'].data_ptr(), scratch['attn'].data_ptr(), scratch['part'].data_ptr(),
                past.key_cache2[module.layer_idx].data_ptr(),
                past.value_cache2[module.layer_idx].data_ptr(),
                out.data_ptr(), norm_out.data_ptr() if fused else 0,
                bsz, past.max_cache_len,
                float(norm_module.variance_epsilon) if fused else 0.0,
                torch.cuda.current_stream(x.device).cuda_stream,
            )
        if rc:
            raise RuntimeError(f'Decode full attention HIP launch failed: {rc}')
        self.decode_attn_dispatches += 1
        if fused:
            self.fused_postgsu_norm_dispatches += 1
            return out, norm_out, None, past
        return out, None, past

    # ------------------------------------------------------------------
    # Single & Batched Decode MLP (B = 1..16)
    # ------------------------------------------------------------------
    def decode_mlp_supported(self, module, x):
        if not self.enabled or os.environ.get('FAST_DECODE_OPS', '1') == '0':
            return False
        w_gu = getattr(module, '_packed_gate_up', None)
        w_d = getattr(module.down_proj, 'weight', None)
        return (
            torch.version.hip and x.dtype == torch.float16 and x.device.type == 'cuda'
            and not x.requires_grad and x.is_contiguous() and x.data_ptr() % 8 == 0
            and ((x.ndim == 3 and 1 <= x.shape[0] <= 16 and x.shape[1] == 1 and x.shape[2] == 1536)
                 or (x.ndim == 2 and 1 <= x.shape[0] <= 16 and x.shape[1] == 1536))
            and isinstance(w_gu, torch.Tensor) and w_gu.dtype == torch.float16
            and w_gu.device == x.device and tuple(w_gu.shape) == (17920, 1536)
            and w_gu.is_contiguous() and w_gu.data_ptr() % 8 == 0
            and isinstance(w_d, torch.Tensor) and w_d.dtype == torch.float16
            and w_d.device == x.device and tuple(w_d.shape) == (1536, 8960)
            and w_d.is_contiguous() and w_d.data_ptr() % 8 == 0
            and getattr(module.down_proj, 'bias', None) is None
        )

    def forward_decode_mlp(self, module, x, residual=None, norm_module=None):
        bsz = x.shape[0]
        w_gu = module._packed_gate_up
        w_d = module.down_proj.weight
        scratch = self._scratch(x.device)
        fused = (residual is not None and norm_module is not None)
        out = torch.empty_like(residual) if fused else torch.empty_like(x)
        norm_out = torch.empty_like(x) if fused else None
        use_b1_dpp = 1 if os.environ.get('DECODE_B1_DPP', '0') == '1' else 0
        with torch.cuda.device(x.device):
            rc = self.run_decode_mlp(
                x.data_ptr(), w_gu.data_ptr(), w_d.data_ptr(),
                residual.data_ptr() if fused else 0,
                norm_module.weight.data_ptr() if fused else 0,
                scratch['inter'].data_ptr(), scratch['part'].data_ptr(),
                out.data_ptr(), norm_out.data_ptr() if fused else 0,
                bsz, use_b1_dpp,
                float(norm_module.variance_epsilon) if fused else 0.0,
                torch.cuda.current_stream(x.device).cuda_stream,
            )
        if rc:
            raise RuntimeError(f'Decode full MLP HIP launch failed: {rc}')
        self.decode_mlp_dispatches += 1
        if fused:
            self.fused_postgsu_norm_dispatches += 1
            return out, norm_out
        return out

    # ------------------------------------------------------------------
    # Zero-Spill 4-Chunk Unrolled Coalesced-LDS LM-Head (M = 1..16)
    # ------------------------------------------------------------------
    def lm_head_supported(self, module, x):
        if not self.enabled or os.environ.get('FAST_LM_HEAD', '1') != '1':
            return False
        w = getattr(module, 'weight', None)
        return (
            torch.version.hip and not torch.is_grad_enabled()
            and isinstance(x, torch.Tensor)
            and x.device.type == 'cuda' and x.dtype == torch.float16
            and not x.requires_grad and x.ndim >= 2 and x.shape[-1] == 1536
            and 1 <= (x.numel() // 1536) <= 16
            and isinstance(w, torch.Tensor) and w.device == x.device and w.dtype == torch.float16
            and tuple(w.shape) == (151936, 1536)
            and w.is_contiguous() and w.data_ptr() % 8 == 0
            and getattr(module, 'bias', None) is None
        )

    def forward_lm_head(self, module, x):
        x_c = x if (x.is_contiguous() and x.data_ptr() % 8 == 0) else x.contiguous()
        rows = x_c.numel() // 1536
        w = module.weight
        out = torch.empty((*x.shape[:-1], 151936), dtype=x.dtype, device=x.device)
        with torch.cuda.device(x.device):
            rc = self.run_lm_head(
                x_c.data_ptr(), w.data_ptr(), out.data_ptr(),
                rows, torch.cuda.current_stream(x.device).cuda_stream,
            )
        if rc:
            raise RuntimeError(f'Fast LM-head HIP launch failed: {rc}')
        self.lm_head_dispatches += 1
        return out
