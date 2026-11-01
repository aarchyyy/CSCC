"""Production setup for the bounded RoPE/concat variants; no timed overrides."""
import hashlib
import importlib.util
import json
import sys
import time

import torch
import transformers.models.qwen2.modeling_qwen2 as qwen

FROZEN_SHA = '3f7dbc2e5682f66eb728097e78953fda9ae3a87b5a3955638d962cf1aa465d6a'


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

    qwen.apply_rotary_pos_emb = operator.apply_rope
    qwen.Qwen2RMSNorm.forward = patched_rmsnorm
    qwen.Qwen2MLP.forward = patched_mlp
    qwen.repeat_kv = operator.apply_repeat_kv

    controllers = []

    def prepare_concat(runner):
        if mode == 'combined' and not controllers:
            from concat_exact import install
            controllers.append(install(runner.model))

    original_pool = native.ExactPrefixGraphPool
    original_graph = native.ExactPrefixGraph

    def pool_factory(runner, *args, **kwargs):
        prepare_concat(runner)
        return original_pool(runner, *args, **kwargs)

    class PreparedGraph(original_graph):
        def __init__(self, runner, *args, **kwargs):
            prepare_concat(runner)
            super().__init__(runner, *args, **kwargs)

    native.ExactPrefixGraphPool = pool_factory
    native.ExactPrefixGraph = PreparedGraph
    started = time.perf_counter()
    try:
        runner = native.create_runner(model_id)
        prepare_concat(runner)
    except BaseException:
        qwen.apply_rotary_pos_emb = original_rope
        qwen.Qwen2RMSNorm.forward = original_rmsnorm
        qwen.Qwen2MLP.forward = original_mlp
        qwen.repeat_kv = original_repeat_kv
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
        qwen.apply_rotary_pos_emb = original_rope
        qwen.Qwen2RMSNorm.forward = original_rmsnorm
        qwen.Qwen2MLP.forward = original_mlp
        qwen.repeat_kv = original_repeat_kv

    runner.close = close
    print('FINAL_CANDIDATE_SETUP ' + json.dumps(runner._final_candidate_metadata), flush=True)
    return runner
