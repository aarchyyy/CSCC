"""Production setup for the bounded RoPE/concat variants; no timed overrides."""
import hashlib
import importlib.util
import json
import sys
import time

import torch
import transformers.models.qwen2.modeling_qwen2 as qwen

FROZEN_SHA = '57bf32af8b98cbf933d5f8e863dfe4e83c638052aab98d93ec2643f61cc43b96'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def construct(model_id, mode, here):
    if mode not in ('rope', 'combined'):
        raise ValueError('Unknown production variant')
    if sha(here / 'native_027.py') != FROZEN_SHA:
        raise ValueError('Adapted native source differs')
    build = json.loads((here / 'rope_exact.build.json').read_text())
    if (sha(here / 'rope_exact.so') != build['library_sha256']
            or sha(here / 'rope_exact.hip') != build['source_sha256']):
        raise ValueError('RoPE source/binary differs from the validated build')
    architecture = torch.cuda.get_device_properties(0).gcnArchName
    if architecture != build['arch']:
        raise RuntimeError('RoPE binary architecture differs from this device; build the supplied source for the target first')
    name = '_frozen_027_' + mode
    spec = importlib.util.spec_from_file_location(name, here / 'native_027.py')
    native = importlib.util.module_from_spec(spec)
    sys.modules[name] = native
    spec.loader.exec_module(native)

    rope_name = '_exact_rope_wrapper_' + mode
    rope_spec = importlib.util.spec_from_file_location(rope_name, here / 'rope_exact.py')
    rope_module = importlib.util.module_from_spec(rope_spec)
    sys.modules[rope_name] = rope_module
    rope_spec.loader.exec_module(rope_module)
    ExactRope = rope_module.ExactRope
    original_rope = qwen.apply_rotary_pos_emb
    original_rmsnorm = qwen.Qwen2RMSNorm.forward
    original_mlp = qwen.Qwen2MLP.forward
    original_repeat_kv = qwen.repeat_kv
    original_decoder_forward = qwen.Qwen2DecoderLayer.forward

    operator = ExactRope(
        here / 'rope_exact.so',
        native_rope=original_rope,
        native_rmsnorm=original_rmsnorm,
        native_mlp=original_mlp,
        native_repeat_kv=original_repeat_kv,
    )

    def patched_rmsnorm(self, hidden_states):
        return operator.forward_rmsnorm(self, hidden_states)

    def patched_mlp(self, x):
        return operator.forward_mlp(self, x)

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
        residual = hidden_states
        hidden_states = self.input_layernorm(hidden_states)

        # Self Attention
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
        # Fused Residual Add + Post Attention RMSNorm
        residual, hidden_states = operator.forward_add_rmsnorm(self.post_attention_layernorm, residual, hidden_states)

        # Fully Connected
        hidden_states = self.mlp(hidden_states)
        hidden_states = residual + hidden_states

        outputs = (hidden_states,)
        if output_attentions:
            outputs += (self_attn_weights,)
        if use_cache:
            outputs += (present_key_value,)
        return outputs

    qwen.apply_rotary_pos_emb = operator.apply_rope
    qwen.Qwen2RMSNorm.forward = patched_rmsnorm
    qwen.Qwen2MLP.forward = patched_mlp
    qwen.repeat_kv = operator.apply_repeat_kv
    qwen.Qwen2DecoderLayer.forward = patched_decoder_forward
    native.ExactPrefixCache.DEFAULT_OPERATOR = operator

    controllers = []

    def prepare_concat(runner):
        if mode == 'combined' and not controllers:
            from concat_exact import install
            controllers.append(install(runner.model))

    def prepare_model(model):
        if getattr(model, '_r3_prepared', False):
            return
        # 1. 0-VRAM Concat Packing
        for layer in model.model.layers:
            mlp = layer.mlp
            packed = torch.cat((mlp.gate_proj.weight.data, mlp.up_proj.weight.data), dim=0)
            mlp._packed_gate_up = packed
            mlp.gate_proj.weight = torch.nn.Parameter(packed.narrow(0, 0, 8960), requires_grad=False)
            mlp.up_proj.weight = torch.nn.Parameter(packed.narrow(0, 8960, 8960), requires_grad=False)
        import gc
        gc.collect()
        torch.cuda.empty_cache()
        model._r3_prepared = True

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
        native.ExactPrefixCache.DEFAULT_OPERATOR = None
        qwen.apply_rotary_pos_emb = original_rope
        qwen.Qwen2RMSNorm.forward = original_rmsnorm
        qwen.Qwen2MLP.forward = original_mlp
        qwen.repeat_kv = original_repeat_kv
        qwen.Qwen2DecoderLayer.forward = original_decoder_forward
        for controller in controllers:
            controller.close_restore()
        raise
    runner._final_candidate_metadata = dict(
        mode=mode, native_sha256=FROZEN_SHA, initialization_s=time.perf_counter()-started,
        rope_build=build, rope_capture_dispatches=operator.launch_count,
        rope_capture_fallbacks=operator.fallback_count,
        concat_preparation=controllers[0].preparation if controllers else None,
        scope='Generic setup before original capture. Original generate/batch and official timers unchanged.')
    runner._final_rope_operator = operator
    runner._final_concat_controllers = controllers
    original_close = runner.close

    def close():
        original_close()
        for controller in controllers:
            controller.close_restore()
        native.ExactPrefixCache.DEFAULT_OPERATOR = None
        qwen.apply_rotary_pos_emb = original_rope
        qwen.Qwen2RMSNorm.forward = original_rmsnorm
        qwen.Qwen2MLP.forward = original_mlp
        qwen.repeat_kv = original_repeat_kv
        qwen.Qwen2DecoderLayer.forward = original_decoder_forward

    runner.close = close
    print('FINAL_CANDIDATE_SETUP ' + json.dumps(runner._final_candidate_metadata), flush=True)
    return runner
