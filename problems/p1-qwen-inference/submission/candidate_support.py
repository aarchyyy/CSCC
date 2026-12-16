"""Production setup for the bounded RoPE/concat variants; no timed overrides."""
import ctypes
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import weakref

import torch
import transformers.models.qwen2.modeling_qwen2 as qwen

from smallwidth_qkv import SmallQKV

FROZEN_SHA = '1c2f477a01ce27d13938925802edaf5364422f62cdbafec3e69481dca03c9f64'

_GLOBAL_PATCH_LOCK = threading.Lock()
_ORIGINAL_QWEN = None
_ACTIVE_CONTEXTS = []
_THREAD_CTX = threading.local()
_MODULE_SEQ = 0


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _active_ctx_for_thread():
    ctx = getattr(_THREAD_CTX, 'ctx', None)
    if ctx is not None and not ctx['closed']:
        return ctx
    return None


def _patched_apply_rope(q, k, cos, sin, position_ids=None, unsqueeze_dim=1):
    ctx = _active_ctx_for_thread()
    if ctx is not None:
        return ctx['operator'].apply_rope(q, k, cos, sin, position_ids, unsqueeze_dim)
    return _ORIGINAL_QWEN['apply_rope'](q, k, cos, sin, position_ids, unsqueeze_dim)


def _patched_repeat_kv(hidden_states, n_rep):
    ctx = _active_ctx_for_thread()
    if ctx is not None:
        return ctx['operator'].apply_repeat_kv(hidden_states, n_rep)
    return _ORIGINAL_QWEN['repeat_kv'](hidden_states, n_rep)


def patched_rmsnorm(self, hidden_states):
    ctx = getattr(self, '_r3_ctx', None)
    if ctx is None or ctx['closed']:
        return _ORIGINAL_QWEN['rmsnorm'](self, hidden_states)
    tls = getattr(self, '_cross_norm_tls', None)
    if tls is not None:
        pending = getattr(tls, 'pending', None)
        if pending is not None:
            tls.pending = None
            ref, norm_out = pending
            if ref() is hidden_states and norm_out.shape == hidden_states.shape:
                return norm_out
    return ctx['operator'].forward_rmsnorm(self, hidden_states)


def patched_mlp(self, x):
    ctx = getattr(self, '_r3_ctx', None)
    if ctx is None or ctx['closed']:
        return _ORIGINAL_QWEN['mlp'](self, x)
    return ctx['operator'].forward_mlp(self, x)


def patched_attn_forward(
    self,
    hidden_states: torch.Tensor,
    attention_mask=None,
    position_ids=None,
    past_key_value=None,
    output_attentions=False,
    use_cache=False,
    cache_position=None,
    position_embeddings=None,
    **kwargs,
):
    ctx = getattr(self, '_r3_ctx', None)
    if ctx is None or ctx['closed']:
        return _ORIGINAL_QWEN['attn'](
            self, hidden_states, attention_mask=attention_mask, position_ids=position_ids,
            past_key_value=past_key_value, output_attentions=output_attentions,
            use_cache=use_cache, cache_position=cache_position,
            position_embeddings=position_embeddings, **kwargs,
        )
    operator = ctx['operator']
    packed_w = getattr(self, '_packed_qkv_weight', None)
    fused_enabled = os.environ.get('FUSED_QKV', '1') == '1'
    if (packed_w is not None
            and fused_enabled
            and hidden_states.dtype == torch.float16
            and not output_attentions
            and hidden_states.shape[1] == 1):
        bsz, q_len, _ = hidden_states.size()
        packed_b = getattr(self, '_packed_qkv_bias', None)
        qkv = torch.nn.functional.linear(hidden_states, packed_w, packed_b)
        query_states = qkv[..., :1536].view(bsz, q_len, self.num_heads, self.head_dim).transpose(1, 2)
        key_states = qkv[..., 1536:1792].view(bsz, q_len, self.num_key_value_heads, self.head_dim).transpose(1, 2)
        value_states = qkv[..., 1792:2048].view(bsz, q_len, self.num_key_value_heads, self.head_dim).transpose(1, 2)

        kv_seq_len = key_states.shape[-2]
        if past_key_value is not None:
            kv_seq_len += past_key_value.get_usable_length(kv_seq_len, self.layer_idx)
        if position_embeddings is None:
            cos, sin = self.rotary_emb(value_states, seq_len=kv_seq_len)
        else:
            cos, sin = position_embeddings
        query_states, key_states = operator.apply_rope(query_states, key_states, cos, sin, position_ids)

        if past_key_value is not None:
            cache_kwargs = {'sin': sin, 'cos': cos, 'cache_position': cache_position}
            key_states, value_states = past_key_value.update(key_states, value_states, self.layer_idx, cache_kwargs)

        key_states = operator.apply_repeat_kv(key_states, self.num_key_value_groups)
        value_states = operator.apply_repeat_kv(value_states, self.num_key_value_groups)

        causal_mask = attention_mask
        if attention_mask is not None:
            causal_mask = causal_mask[:, :, :, : key_states.shape[-2]]

        is_causal = True if causal_mask is None and q_len > 1 else False

        attn_output = torch.nn.functional.scaled_dot_product_attention(
            query_states,
            key_states,
            value_states,
            attn_mask=causal_mask,
            dropout_p=0.0,
            is_causal=is_causal,
        )

        attn_output = attn_output.transpose(1, 2).contiguous()
        attn_output = attn_output.view(bsz, q_len, self.hidden_size)
        attn_output = self.o_proj(attn_output)

        return attn_output, None, past_key_value
    prev_ctx = getattr(_THREAD_CTX, 'ctx', None)
    _THREAD_CTX.ctx = ctx
    try:
        return _ORIGINAL_QWEN['attn'](
            self, hidden_states, attention_mask=attention_mask, position_ids=position_ids,
            past_key_value=past_key_value, output_attentions=output_attentions,
            use_cache=use_cache, cache_position=cache_position,
            position_embeddings=position_embeddings, **kwargs,
        )
    finally:
        _THREAD_CTX.ctx = prev_ctx


def patched_sdpa_forward(
    self, hidden_states, attention_mask=None, position_ids=None,
    past_key_value=None, output_attentions=False, use_cache=False,
    cache_position=None, position_embeddings=None,
):
    """Use a packed projection only for supported one-token SDPA calls."""
    ctx = getattr(self, '_r3_ctx', None)
    if ctx is None or ctx['closed']:
        return _ORIGINAL_QWEN['sdpa'](
            self, hidden_states, attention_mask=attention_mask,
            position_ids=position_ids, past_key_value=past_key_value,
            output_attentions=output_attentions, use_cache=use_cache,
            cache_position=cache_position, position_embeddings=position_embeddings,
        )
    small_qkv = ctx['small_qkv']
    operator = ctx['operator']
    if small_qkv.supported(self, hidden_states, past_key_value, output_attentions, position_embeddings):
        prev_ctx = getattr(_THREAD_CTX, 'ctx', None)
        _THREAD_CTX.ctx = ctx
        try:
            return small_qkv.forward(self, hidden_states, attention_mask, past_key_value,
                                     cache_position, position_embeddings)
        finally:
            _THREAD_CTX.ctx = prev_ctx
    if small_qkv.decode_attn_supported(self, hidden_states, attention_mask, past_key_value,
                                       output_attentions, cache_position, position_embeddings):
        return small_qkv.forward_decode_attn(self, hidden_states, past_key_value,
                                             cache_position, position_embeddings)
    packed_w = getattr(self, '_packed_qkv_weight', None)
    if not (packed_w is not None and os.environ.get('FUSED_QKV', '1') == '1'
            and hidden_states.dtype == torch.float16
            and not output_attentions and hidden_states.shape[1] == 1
            and position_embeddings is not None):
        prev_ctx = getattr(_THREAD_CTX, 'ctx', None)
        _THREAD_CTX.ctx = ctx
        try:
            return _ORIGINAL_QWEN['sdpa'](
                self, hidden_states, attention_mask=attention_mask,
                position_ids=position_ids, past_key_value=past_key_value,
                output_attentions=output_attentions, use_cache=use_cache,
                cache_position=cache_position, position_embeddings=position_embeddings,
            )
        finally:
            _THREAD_CTX.ctx = prev_ctx
    ctx['qkv_dispatches'] += 1  # Python dispatches during eager calls and graph capture, not graph replay.
    bsz, q_len, _ = hidden_states.size()
    qkv = torch.nn.functional.linear(hidden_states, packed_w, getattr(self, '_packed_qkv_bias', None))
    cos, sin = position_embeddings
    used_fused_rope_kv = False
    if (os.environ.get('FUSED_ROPE_KV', '1') == '1'
            and bsz == 1 and q_len == 1
            and past_key_value is not None
            and hasattr(past_key_value, 'update_from_qkv')):
        query_states = torch.empty((1, 12, 1, 128), dtype=torch.float16, device=hidden_states.device)
        kv_pair = past_key_value.update_from_qkv(qkv, cos, sin, query_states, self.layer_idx)
        if kv_pair is not None:
            key_states, value_states = kv_pair
            used_fused_rope_kv = True
    if not used_fused_rope_kv:
        query_states = qkv[..., :1536].view(bsz, q_len, self.num_heads, self.head_dim).transpose(1, 2)
        key_states = qkv[..., 1536:1792].view(bsz, q_len, self.num_key_value_heads, self.head_dim).transpose(1, 2)
        value_states = qkv[..., 1792:2048].view(bsz, q_len, self.num_key_value_heads, self.head_dim).transpose(1, 2)
        query_states, key_states = operator.apply_rope(query_states, key_states, cos, sin)
        if past_key_value is not None:
            cache_kwargs = {'sin': sin, 'cos': cos, 'cache_position': cache_position}
            key_states, value_states = past_key_value.update(key_states, value_states, self.layer_idx, cache_kwargs)
        key_states = operator.apply_repeat_kv(key_states, self.num_key_value_groups)
        value_states = operator.apply_repeat_kv(value_states, self.num_key_value_groups)
    causal_mask = attention_mask
    if attention_mask is not None:
        causal_mask = causal_mask[:, :, :, :key_states.shape[-2]]
    if query_states.device.type == 'cuda' and attention_mask is not None:
        query_states = query_states.contiguous()
        key_states = key_states.contiguous()
        value_states = value_states.contiguous()
    is_causal = True if causal_mask is None and q_len > 1 else False
    attn_output = torch.nn.functional.scaled_dot_product_attention(
        query_states, key_states, value_states, attn_mask=causal_mask,
        dropout_p=self.attention_dropout if self.training else 0.0,
        is_causal=is_causal,
    )
    attn_output = attn_output.transpose(1, 2).contiguous().view(bsz, q_len, self.hidden_size)
    return self.o_proj(attn_output), None, past_key_value


def patched_decoder_forward(
    self,
    hidden_states: torch.Tensor,
    attention_mask=None,
    position_ids=None,
    past_key_value=None,
    output_attentions=False,
    use_cache=False,
    cache_position=None,
    position_embeddings=None,
    **kwargs,
):
    ctx = getattr(self, '_r3_ctx', None)
    if ctx is None or ctx['closed']:
        return _ORIGINAL_QWEN['decoder'](
            self, hidden_states, attention_mask=attention_mask, position_ids=position_ids,
            past_key_value=past_key_value, output_attentions=output_attentions,
            use_cache=use_cache, cache_position=cache_position,
            position_embeddings=position_embeddings, **kwargs,
        )
    small_qkv = ctx['small_qkv']
    operator = ctx['operator']
    residual = hidden_states
    hidden_states = self.input_layernorm(hidden_states)

    # Self Attention (+ optional fused PostGSU<4> + Residual Add + Post-Attn RMSNorm on decode)
    if (not kwargs
            and isinstance(self.self_attn, qwen.Qwen2SdpaAttention)
            and 'forward' not in self.self_attn.__dict__
            and not self.self_attn._forward_hooks
            and not self.self_attn._forward_pre_hooks
            and small_qkv.can_fuse_norm(self.post_attention_layernorm, residual, hidden_states)
            and small_qkv.decode_attn_supported(
                self.self_attn, hidden_states, attention_mask, past_key_value,
                output_attentions, cache_position, position_embeddings)):
        residual, hidden_states, self_attn_weights, present_key_value = small_qkv.forward_decode_attn(
            self.self_attn, hidden_states, past_key_value, cache_position, position_embeddings,
            residual=residual, norm_module=self.post_attention_layernorm,
        )
    else:
        prev_ctx = getattr(_THREAD_CTX, 'ctx', None)
        _THREAD_CTX.ctx = ctx
        try:
            hidden_states, self_attn_weights, present_key_value = self.self_attn(
                hidden_states=hidden_states,
                attention_mask=attention_mask,
                position_ids=position_ids,
                past_key_value=past_key_value,
                output_attentions=output_attentions,
                use_cache=use_cache,
                cache_position=cache_position,
                position_embeddings=position_embeddings,
                **kwargs,
            )
        finally:
            _THREAD_CTX.ctx = prev_ctx
        # Fused Residual Add + Post Attention RMSNorm
        residual, hidden_states = operator.forward_add_rmsnorm(self.post_attention_layernorm, residual, hidden_states)

    # Fully Connected (+ optional fused PostGSU<8> + Cross-Layer Residual Add + Next RMSNorm)
    next_norm = getattr(self, '_next_layernorm', None)
    can_cross_fuse = (
        next_norm is not None
        and os.environ.get('FUSED_CROSS_NORM', '1') == '1'
        and 'forward' not in self.mlp.__dict__
        and not self.mlp._forward_hooks
        and not self.mlp._forward_pre_hooks
        and small_qkv.can_fuse_norm(next_norm, residual, hidden_states)
    )
    if can_cross_fuse and small_qkv.decode_mlp_supported(self.mlp, hidden_states):
        hidden_states, norm_out = small_qkv.forward_decode_mlp(
            self.mlp, hidden_states, residual=residual, norm_module=next_norm,
        )
        tls = getattr(next_norm, '_cross_norm_tls', None)
        if tls is not None:
            tls.pending = (weakref.ref(hidden_states), norm_out)
    elif can_cross_fuse and small_qkv.prefill_mlp_supported(self.mlp, hidden_states):
        hidden_states, norm_out = small_qkv.forward_prefill_mlp(
            self.mlp, hidden_states, residual=residual, norm_module=next_norm,
        )
        tls = getattr(next_norm, '_cross_norm_tls', None)
        if tls is not None:
            tls.pending = (weakref.ref(hidden_states), norm_out)
    else:
        hidden_states = self.mlp(hidden_states)
        if (next_norm is not None
                and os.environ.get('FUSED_CROSS_NORM', '1') == '1'
                and torch.version.hip
                and hidden_states.device.type == 'cuda'
                and hidden_states.dtype == torch.float16
                and residual.dtype == torch.float16
                and hidden_states.shape == residual.shape
                and hidden_states.shape[-1] == 1536
                and hidden_states.is_contiguous()
                and residual.is_contiguous()
                and not hidden_states.requires_grad
                and not residual.requires_grad):
            hidden_states, norm_out = operator.forward_add_rmsnorm(next_norm, residual, hidden_states)
            tls = getattr(next_norm, '_cross_norm_tls', None)
            if tls is not None:
                tls.pending = (weakref.ref(hidden_states), norm_out)
        else:
            hidden_states = residual + hidden_states

    outputs = (hidden_states,)
    if output_attentions:
        outputs += (self_attn_weights,)
    if use_cache:
        outputs += (present_key_value,)
    return outputs


def _install_global_patches_locked(ctx):
    global _ORIGINAL_QWEN
    if not _ACTIVE_CONTEXTS:
        _ORIGINAL_QWEN = {
            'apply_rope': qwen.apply_rotary_pos_emb,
            'rmsnorm': qwen.Qwen2RMSNorm.forward,
            'mlp': qwen.Qwen2MLP.forward,
            'repeat_kv': qwen.repeat_kv,
            'decoder': qwen.Qwen2DecoderLayer.forward,
            'attn': qwen.Qwen2Attention.forward,
            'sdpa': qwen.Qwen2SdpaAttention.forward,
        }
        qwen.apply_rotary_pos_emb = _patched_apply_rope
        qwen.Qwen2RMSNorm.forward = patched_rmsnorm
        qwen.Qwen2MLP.forward = patched_mlp
        qwen.repeat_kv = _patched_repeat_kv
        qwen.Qwen2DecoderLayer.forward = patched_decoder_forward
        qwen.Qwen2Attention.forward = patched_attn_forward
        qwen.Qwen2SdpaAttention.forward = patched_sdpa_forward
    _ACTIVE_CONTEXTS.append(ctx)


def _restore_global_patches_locked():
    if _ORIGINAL_QWEN is None:
        return
    qwen.apply_rotary_pos_emb = _ORIGINAL_QWEN['apply_rope']
    qwen.Qwen2RMSNorm.forward = _ORIGINAL_QWEN['rmsnorm']
    qwen.Qwen2MLP.forward = _ORIGINAL_QWEN['mlp']
    qwen.repeat_kv = _ORIGINAL_QWEN['repeat_kv']
    qwen.Qwen2DecoderLayer.forward = _ORIGINAL_QWEN['decoder']
    qwen.Qwen2Attention.forward = _ORIGINAL_QWEN['attn']
    qwen.Qwen2SdpaAttention.forward = _ORIGINAL_QWEN['sdpa']


def _tag_model_ctx(model, ctx_value):
    for layer in model.model.layers:
        layer._r3_ctx = ctx_value
        layer.self_attn._r3_ctx = ctx_value
        layer.mlp._r3_ctx = ctx_value
        layer.input_layernorm._r3_ctx = ctx_value
        layer.post_attention_layernorm._r3_ctx = ctx_value
    model.model.norm._r3_ctx = ctx_value


def construct(model_id, mode, here):
    global _MODULE_SEQ
    if os.environ.get('FUSED_LOGITS', '1') not in ('0', '1'):
        raise ValueError('FUSED_LOGITS must be 0 or 1')
    if os.environ.get('FUSED_ROPE_KV', '1') not in ('0', '1'):
        raise ValueError('FUSED_ROPE_KV must be 0 or 1')
    if os.environ.get('FUSED_CROSS_NORM', '1') not in ('0', '1'):
        raise ValueError('FUSED_CROSS_NORM must be 0 or 1')
    if int(os.environ.get('REPLAY_CHUNK', '1')) != 1:
        raise ValueError('Strict candidate requires REPLAY_CHUNK=1')
    if os.environ.get('TOKEN_SEMANTICS', 'standard') != 'standard':
        raise ValueError('Strict candidate requires TOKEN_SEMANTICS=standard')
    if os.environ.get('QUANTIZATION', 'none').lower() != 'none':
        raise ValueError('Strict candidate requires QUANTIZATION=none')
    if os.environ.get('FAST_SDPA', '0') != '0':
        raise ValueError('Strict candidate requires FAST_SDPA=0')
    if mode not in ('rope', 'combined'):
        raise ValueError('Unknown production variant')
    if sha(here / 'native_027.py') != FROZEN_SHA:
        raise ValueError('Adapted native source differs')
    hipcc = shutil.which(os.environ.get('HIPCC', '/opt/dtk/bin/hipcc')) or shutil.which('hipcc')
    build = json.loads((here / 'rope_exact.build.json').read_text())
    hip_path = here / 'kernels' / 'rope_exact.hip'
    if not hip_path.exists():
        hip_path = here / 'rope_exact.hip'
    if sha(hip_path) != build['source_sha256']:
        raise ValueError('RoPE source differs from the validated build')
    architecture = torch.cuda.get_device_properties(0).gcnArchName if torch.cuda.is_available() else build['arch']
    if not architecture.startswith('gfx') or any(c not in 'abcdefghijklmnopqrstuvwxyz0123456789_:+-' for c in architecture):
        raise ValueError(f'Unexpected DCU architecture: {architecture!r}')
    rope_build_dir = None
    if not torch.cuda.is_available() or architecture == build['arch']:
        if sha(here / 'rope_exact.so') != build['library_sha256']:
            raise ValueError('RoPE binary differs from the validated build')
        rope_lib_path = here / 'rope_exact.so'
    else:
        if hipcc is None:
            raise RuntimeError('HIP compiler unavailable for RoPE compilation')
        rope_build_dir = tempfile.TemporaryDirectory(prefix='qwen_rope_exact_')
        rope_lib_path = os.path.join(rope_build_dir.name, 'rope_exact.so')
        rope_cmd = [
            hipcc, '-O3', '-shared', '-fPIC', '-fno-fast-math', '-ffp-contract=off',
            f'--offload-arch={architecture}', str(hip_path), '-o', rope_lib_path,
        ]
        rope_res = subprocess.run(rope_cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if rope_res.returncode:
            raise RuntimeError(f'RoPE HIP compilation failed: {rope_res.stdout}')
        build = {
            'command': rope_cmd,
            'source_sha256': sha(hip_path),
            'library_sha256': hashlib.sha256(open(rope_lib_path, 'rb').read()).hexdigest(),
            'arch': architecture,
        }

    with _GLOBAL_PATCH_LOCK:
        _MODULE_SEQ += 1
        seq = _MODULE_SEQ

    name = f'_frozen_027_{mode}_{seq}'
    spec = importlib.util.spec_from_file_location(name, here / 'native_027.py')
    native = importlib.util.module_from_spec(spec)
    sys.modules[name] = native
    spec.loader.exec_module(native)

    rope_name = f'_exact_rope_wrapper_{mode}_{seq}'
    rope_spec = importlib.util.spec_from_file_location(rope_name, here / 'rope_exact.py')
    rope_module = importlib.util.module_from_spec(rope_spec)
    sys.modules[rope_name] = rope_module
    rope_spec.loader.exec_module(rope_module)
    ExactRope = rope_module.ExactRope

    with _GLOBAL_PATCH_LOCK:
        base_orig = _ORIGINAL_QWEN or {
            'apply_rope': qwen.apply_rotary_pos_emb,
            'rmsnorm': qwen.Qwen2RMSNorm.forward,
            'mlp': qwen.Qwen2MLP.forward,
            'repeat_kv': qwen.repeat_kv,
        }
        original_rope = base_orig['apply_rope']
        original_rmsnorm = base_orig['rmsnorm']
        original_mlp = base_orig['mlp']
        original_repeat_kv = base_orig['repeat_kv']

    operator = ExactRope(
        rope_lib_path,
        native_rope=original_rope,
        native_rmsnorm=original_rmsnorm,
        native_mlp=original_mlp,
        native_repeat_kv=original_repeat_kv,
    )
    if rope_build_dir is not None:
        operator._rope_build_dir = rope_build_dir

    # Independent MLP GEMV experiment: compile source for this device before
    # graph capture and only select it for a single contiguous FP16 token.
    source = here / 'mlp_gemv_probe.hip'
    prepared_library = here / 'mlp_gemv.so'
    prepared_meta = here / 'mlp_gemv.build.json'
    use_prebuilt_mlp = False
    if prepared_library.exists() or prepared_meta.exists():
        if not prepared_library.is_file() or not prepared_meta.is_file():
            raise RuntimeError('Incomplete MLP build artifacts')
        build_info = json.loads(prepared_meta.read_text())
        if build_info.get('source_sha256') != sha(source):
            raise RuntimeError('MLP build artifacts do not match source')
        if build_info.get('arch') == architecture:
            if build_info.get('library_sha256') != sha(prepared_library):
                raise RuntimeError('MLP build artifacts do not match binary')
            use_prebuilt_mlp = True
    if use_prebuilt_mlp:
        mlp_library_path = str(prepared_library)
        command = ['prebuilt_by_run_sh']
    else:
        if hipcc is None:
            raise RuntimeError('HIP compiler unavailable for MLP compilation')
        # Also permit a direct create_runner entry without invoking run.sh.
        mlp_build_dir = tempfile.TemporaryDirectory(prefix='qwen_mlp_gemv_')
        mlp_library_path = os.path.join(mlp_build_dir.name, 'mlp_gemv.so')
        command = [hipcc, '-O3', '-shared', '-fPIC', '-fno-fast-math',
                   '-ffp-contract=off', f'--offload-arch={architecture}', str(source), '-o', mlp_library_path]
        result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if result.returncode:
            raise RuntimeError(f'MLP HIP compilation failed: {result.stdout}')
        operator._mlp_build_dir = mlp_build_dir
    operator._mlp_library = ctypes.CDLL(mlp_library_path)
    mlp_kernel = operator._mlp_library.run_mlp_gemv
    mlp_kernel.argtypes = [ctypes.c_void_p] * 4
    mlp_kernel.restype = ctypes.c_int
    original_forward_mlp = operator.forward_mlp
    operator._mlp_probe_dispatches = 0

    # Isolated experiment: prepare this library before any Graph capture.
    # Keep the CDLL and temporary-directory owner alive through the operator.
    if hipcc is None:
        raise RuntimeError('HIP compiler unavailable for logits reduction compilation')
    logits_source = here / 'logits_reduce.hip'
    logits_build_dir = tempfile.TemporaryDirectory(prefix='qwen_logits_reduce_')
    logits_library_path = os.path.join(logits_build_dir.name, 'logits_reduce.so')
    logits_command = [hipcc, '-O3', '-std=c++17', '-shared', '-fPIC',
                      '-fno-fast-math', '-ffp-contract=off',
                      f'--offload-arch={architecture}', str(logits_source), '-o', logits_library_path]
    logits_result = subprocess.run(logits_command, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, text=True)
    if logits_result.returncode:
        raise RuntimeError(f'Logits reduction HIP compilation failed: {logits_result.stdout}')
    logits_library = ctypes.CDLL(logits_library_path)
    logits_run = logits_library.run_logits_reduce
    logits_run.argtypes = ([ctypes.c_void_p, ctypes.c_int] + [ctypes.c_void_p] * 6
                          + [ctypes.c_int, ctypes.c_int64, ctypes.c_void_p])
    logits_run.restype = ctypes.c_int
    logits_run_uva = logits_library.run_logits_reduce_uva
    logits_run_uva.argtypes = ([ctypes.c_void_p, ctypes.c_int] + [ctypes.c_void_p] * 7
                              + [ctypes.c_int, ctypes.c_int64, ctypes.c_void_p])
    logits_run_uva.restype = ctypes.c_int
    logits_run_batch = logits_library.run_logits_reduce_batch
    logits_run_batch.argtypes = ([ctypes.c_void_p, ctypes.c_int, ctypes.c_int] + [ctypes.c_void_p] * 6
                                + [ctypes.c_int, ctypes.c_int64, ctypes.c_void_p])
    logits_run_batch.restype = ctypes.c_int
    logits_run_batch_uva = logits_library.run_logits_reduce_batch_uva
    logits_run_batch_uva.argtypes = ([ctypes.c_void_p, ctypes.c_int, ctypes.c_int] + [ctypes.c_void_p] * 7
                                    + [ctypes.c_int, ctypes.c_int64, ctypes.c_void_p])
    logits_run_batch_uva.restype = ctypes.c_int
    logits_build = {'source_sha256': sha(logits_source),
                    'library_sha256': hashlib.sha256(open(logits_library_path, 'rb').read()).hexdigest(),
                    'arch': architecture, 'command': logits_command}
    operator._logits_reducer = {'run': logits_run, 'run_uva': logits_run_uva,
                               'run_batch': logits_run_batch, 'run_batch_uva': logits_run_batch_uva,
                               'library': logits_library,
                               'build_dir': logits_build_dir, 'build': logits_build,
                               'dispatches': 0}
    print('LOGITS_REDUCE_EXPERIMENT', json.dumps(logits_build), flush=True)

    small_qkv = SmallQKV(here)
    operator._small_qkv = small_qkv

    def mlp_probe_forward(module, x):
        if small_qkv.decode_mlp_supported(module, x):
            return small_qkv.forward_decode_mlp(module, x)
        if small_qkv.prefill_mlp_supported(module, x):
            return small_qkv.forward_prefill_mlp(module, x)
        weight = getattr(module, '_packed_gate_up', None)
        if not (small_qkv.enabled
                and torch.version.hip and x.device.type == 'cuda' and x.dtype == torch.float16
                and not x.requires_grad and x.is_contiguous() and x.numel() == 1536
                and x.shape[-1] == 1536 and isinstance(weight, torch.Tensor)
                and weight.device == x.device and weight.dtype == torch.float16
                and weight.is_contiguous() and tuple(weight.shape) == (17920, 1536)):
            return original_forward_mlp(module, x)
        output = torch.empty((*x.shape[:-1], 8960), device=x.device, dtype=x.dtype)
        with torch.cuda.device(x.device):
            rc = mlp_kernel(x.data_ptr(), weight.data_ptr(), output.data_ptr(),
                            torch.cuda.current_stream(x.device).cuda_stream)
        if rc:
            raise RuntimeError(f'MLP GEMV HIP launch failed: {rc}')
        operator._mlp_probe_dispatches += 1
        return module.down_proj(output)

    operator.forward_mlp = mlp_probe_forward
    operator._mlp_baseline_forward = original_forward_mlp
    operator._mlp_probe_forward = mlp_probe_forward
    print('MLP_GEMV_EXPERIMENT', json.dumps({'source_sha256': sha(source), 'arch': architecture,
                                             'command': command}, ensure_ascii=False), flush=True)

    ctx = {
        'operator': operator,
        'small_qkv': small_qkv,
        'native': native,
        'module_names': (name, rope_name),
        'qkv_dispatches': 0,
        'closed': False,
    }
    with _GLOBAL_PATCH_LOCK:
        _install_global_patches_locked(ctx)
    native.ExactPrefixCache.DEFAULT_OPERATOR = operator

    controllers = []

    def prepare_concat(runner):
        if mode == 'combined' and not controllers:
            try:
                from concat_exact import install
                controllers.append(install(runner.model))
            except ImportError:
                # 0-VRAM Concat is integrated in prepare_model; external concat module optional
                pass

    class W8A16Linear(torch.nn.Module):
        """INT8 Weight-Only Dynamic Quantization Reserve (Direction B2).
        Activated via QUANTIZATION=int8 or QUANTIZATION=w8a16.
        It dequantizes weights to the input dtype before matmul.
        """
        def __init__(self, original_linear: torch.nn.Linear):
            super().__init__()
            w = original_linear.weight.data
            scales = (w.abs().amax(dim=-1, keepdim=True) / 127.0).clamp_min(1e-8)
            qweight = (w / scales).round().clamp(-128, 127).to(torch.int8)
            self.register_buffer('qweight', qweight)
            self.register_buffer('scales', scales.to(w.dtype))
            if original_linear.bias is not None:
                self.bias = torch.nn.Parameter(original_linear.bias.data.clone(), requires_grad=False)
            else:
                self.bias = None

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            w_fp = self.qweight.to(x.dtype) * self.scales
            out = torch.matmul(x, w_fp.t())
            if self.bias is not None:
                out += self.bias
            return out

    def prepare_model(model):
        if getattr(model, '_r3_prepared', False):
            return
        # Direction B2: Quantization reserve hook (covers full model linear projections)
        quant_mode = os.environ.get('QUANTIZATION', 'none').lower()
        if quant_mode in ('int8', 'w8a16'):
            print('[QUANTIZATION RESERVE] Activating W8A16 dynamic quantization across all linear layers...', flush=True)
            for layer in model.model.layers:
                layer.self_attn.q_proj = W8A16Linear(layer.self_attn.q_proj)
                layer.self_attn.k_proj = W8A16Linear(layer.self_attn.k_proj)
                layer.self_attn.v_proj = W8A16Linear(layer.self_attn.v_proj)
                layer.self_attn.o_proj = W8A16Linear(layer.self_attn.o_proj)
                layer.mlp.gate_proj = W8A16Linear(layer.mlp.gate_proj)
                layer.mlp.up_proj = W8A16Linear(layer.mlp.up_proj)
                layer.mlp.down_proj = W8A16Linear(layer.mlp.down_proj)
            if hasattr(model, 'lm_head') and isinstance(model.lm_head, torch.nn.Linear):
                model.lm_head = W8A16Linear(model.lm_head)
            print('[QUANTIZATION RESERVE] INT8 weight storage active; linear operations dequantize before matmul', flush=True)

        # Note on Quantization / Concat interaction:
        # In default FP16 mode, 0-VRAM packing merges weights in-place for fused GEMM.
        # In W8A16 mode, linear projections are INT8-quantized and use dynamic dequantization,
        # bypassing FP16 weight concatenation.
        # 1. 0-VRAM Concat Packing (MLP)
        for layer in model.model.layers:
            mlp = layer.mlp
            if hasattr(mlp.gate_proj, 'weight') and hasattr(mlp.up_proj, 'weight'):
                packed = torch.cat((mlp.gate_proj.weight.data, mlp.up_proj.weight.data), dim=0)
                mlp._packed_gate_up = packed
                mlp.gate_proj.weight = torch.nn.Parameter(packed.narrow(0, 0, 8960), requires_grad=False)
                mlp.up_proj.weight = torch.nn.Parameter(packed.narrow(0, 8960, 8960), requires_grad=False)

        # 2. 0-VRAM QKV Attention Packing (Decode M=1 GEMV专属融合)
        if os.environ.get('FUSED_QKV', '1') == '1':
            for layer in model.model.layers:
                attn = layer.self_attn
                if hasattr(attn.q_proj, 'weight') and hasattr(attn.k_proj, 'weight') and hasattr(attn.v_proj, 'weight'):
                    packed_qkv = torch.cat((attn.q_proj.weight.data, attn.k_proj.weight.data, attn.v_proj.weight.data), dim=0)
                    attn._packed_qkv_weight = packed_qkv
                    attn.q_proj.weight = torch.nn.Parameter(packed_qkv.narrow(0, 0, 1536), requires_grad=False)
                    attn.k_proj.weight = torch.nn.Parameter(packed_qkv.narrow(0, 1536, 256), requires_grad=False)
                    attn.v_proj.weight = torch.nn.Parameter(packed_qkv.narrow(0, 1792, 256), requires_grad=False)
                    if getattr(attn.q_proj, 'bias', None) is not None:
                        packed_b = torch.cat((attn.q_proj.bias.data, attn.k_proj.bias.data, attn.v_proj.bias.data), dim=0)
                        attn._packed_qkv_bias = packed_b
                        attn.q_proj.bias = torch.nn.Parameter(packed_b.narrow(0, 0, 1536), requires_grad=False)
                        attn.k_proj.bias = torch.nn.Parameter(packed_b.narrow(0, 1536, 256), requires_grad=False)
                        attn.v_proj.bias = torch.nn.Parameter(packed_b.narrow(0, 1792, 256), requires_grad=False)
        # 3. Cross-layer Post-MLP Add + Next RMSNorm wiring
        layers = list(model.model.layers)
        for idx, layer in enumerate(layers):
            layer._next_layernorm = layers[idx + 1].input_layernorm if idx + 1 < len(layers) else model.model.norm
            layer.input_layernorm._cross_norm_tls = threading.local()
        model.model.norm._cross_norm_tls = threading.local()
        _tag_model_ctx(model, ctx)

        # 4. 0-ULP Precomputed Exact RoPE Table (replaces 8 rotary_emb kernels/step with 1 HIP gather)
        rot_mod = getattr(model.model, 'rotary_emb', None)
        if rot_mod is not None and os.environ.get('FAST_ROPE_TABLE', '1') == '1':
            dev = next(model.parameters()).device
            if dev.type == 'cuda' and getattr(rot_mod, 'rope_type', 'default') in ('default', ''):
                orig_rot_fwd = rot_mod.forward
                max_pos = max(33792, int(getattr(model.config, 'max_position_embeddings', 32768)) + 1024)
                with torch.inference_mode():
                    dummy_x = torch.zeros((1, 1, 128), dtype=torch.float16, device=dev)
                    all_pos = torch.arange(max_pos, dtype=torch.long, device=dev).unsqueeze(0)
                    c_tab, s_tab = orig_rot_fwd(dummy_x, all_pos)
                    c_tab = c_tab[0].contiguous()
                    s_tab = s_tab[0].contiguous()

                def fast_rotary_forward(x, position_ids, *r_args, **r_kwargs):
                    if (not r_args and not r_kwargs
                            and isinstance(x, torch.Tensor) and x.dtype == torch.float16
                            and x.device == c_tab.device
                            and isinstance(position_ids, torch.Tensor)
                            and position_ids.dtype == torch.long
                            and position_ids.device == c_tab.device):
                        pos_contig = position_ids if position_ids.is_contiguous() else position_ids.contiguous()
                        gathered = operator.gather_cos_sin(pos_contig, c_tab, s_tab)
                        if gathered is not None:
                            return gathered
                    return orig_rot_fwd(x, position_ids, *r_args, **r_kwargs)

                rot_mod._orig_forward = orig_rot_fwd
                rot_mod._cos_table_exact = c_tab
                rot_mod._sin_table_exact = s_tab
                rot_mod.forward = fast_rotary_forward

        # 5. 0-ULP Zero-Spill Coalesced-LDS LM-Head (preserves nn.Module forward hooks)
        lm_mod = getattr(model, 'lm_head', None)
        if (quant_mode == 'none'
                and isinstance(lm_mod, torch.nn.Linear)
                and os.environ.get('FAST_LM_HEAD', '1') == '1'
                and not hasattr(lm_mod, '_orig_forward')):
            orig_lm_fwd = lm_mod.forward

            def fast_lm_head_forward(x, *l_args, **l_kwargs):
                if not l_args and not l_kwargs and small_qkv.lm_head_supported(lm_mod, x):
                    return small_qkv.forward_lm_head(lm_mod, x)
                return orig_lm_fwd(x, *l_args, **l_kwargs)

            lm_mod._orig_forward = orig_lm_fwd
            lm_mod.forward = fast_lm_head_forward

        import gc
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        model._r3_prepared = True

    def release_ctx(model=None):
        with _GLOBAL_PATCH_LOCK:
            if ctx['closed']:
                return False
            ctx['closed'] = True
            if ctx in _ACTIVE_CONTEXTS:
                _ACTIVE_CONTEXTS.remove(ctx)
            if not _ACTIVE_CONTEXTS:
                _restore_global_patches_locked()
            native.ExactPrefixCache.DEFAULT_OPERATOR = None
            for mod_name in ctx['module_names']:
                sys.modules.pop(mod_name, None)
        if model is not None:
            _tag_model_ctx(model, None)
        return True

    original_pool = native.ExactPrefixGraphPool
    original_graph = native.ExactPrefixGraph

    def pool_factory(runner, *args, **kwargs):
        prepare_concat(runner)
        prepare_model(runner.model)
        return original_pool(runner, *args, **kwargs)

    class PreparedGraph(original_graph):
        def __init__(self, runner, *args, **kwargs):
            prepare_concat(runner)
            prepare_model(runner.model)
            super().__init__(runner, *args, **kwargs)

    native.ExactPrefixGraphPool = pool_factory
    native.ExactPrefixGraph = PreparedGraph
    started = time.perf_counter()
    try:
        runner = native.create_runner(model_id)
        prepare_concat(runner)
        prepare_model(runner.model)
    except BaseException:
        for controller in controllers:
            controller.close_restore()
        release_ctx()
        raise
    runner._final_candidate_metadata = dict(
        mode=mode, native_sha256=FROZEN_SHA, initialization_s=time.perf_counter() - started,
        rope_build=build, rope_capture_dispatches=operator.launch_count,
        rope_capture_fallbacks=operator.fallback_count,
        qkv_python_dispatches_during_setup=ctx['qkv_dispatches'],
        logits_reduce_build=logits_build,
        small_qkv_build=small_qkv.build,
        small_qkv_prefill_attn_dispatches=small_qkv.dispatches,
        small_qkv_prefill_mlp_dispatches=small_qkv.prefill_mlp_dispatches,
        small_qkv_decode_attn_dispatches=small_qkv.decode_attn_dispatches,
        small_qkv_decode_mlp_dispatches=small_qkv.decode_mlp_dispatches,
        small_qkv_fused_postgsu_norm_dispatches=small_qkv.fused_postgsu_norm_dispatches,
        small_qkv_lm_head_dispatches=small_qkv.lm_head_dispatches,
        logits_python_dispatches_during_setup=operator._logits_reducer['dispatches'],
        concat_preparation=controllers[0].preparation if controllers else None,
        scope='Generic setup before capture; finite checks run inside inference timing.')
    runner._final_rope_operator = operator
    runner._final_concat_controllers = controllers
    runner._qkv_python_dispatches = lambda: ctx['qkv_dispatches']
    original_close = runner.close

    def close():
        if ctx['closed']:
            return
        for layer in runner.model.model.layers:
            tls = getattr(layer.input_layernorm, '_cross_norm_tls', None)
            if tls is not None:
                tls.pending = None
        norm_tls = getattr(runner.model.model.norm, '_cross_norm_tls', None)
        if norm_tls is not None:
            norm_tls.pending = None
        rot_mod = getattr(runner.model.model, 'rotary_emb', None)
        if rot_mod is not None and hasattr(rot_mod, '_orig_forward'):
            rot_mod.forward = rot_mod._orig_forward
        lm_mod = getattr(runner.model, 'lm_head', None)
        if lm_mod is not None and hasattr(lm_mod, '_orig_forward'):
            lm_mod.forward = lm_mod._orig_forward
        original_close()
        for controller in controllers:
            controller.close_restore()
        release_ctx(runner.model)

    runner.close = close
    print('FINAL_CANDIDATE_SETUP ' + json.dumps(runner._final_candidate_metadata), flush=True)
    return runner
