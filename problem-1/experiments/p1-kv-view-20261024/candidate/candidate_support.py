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
    # The HIP ctypes library is also named rope_exact.so. Python extension
    # discovery prefers it over rope_exact.py, so load the wrapper explicitly.
    rope_name = '_exact_rope_wrapper_' + mode
    rope_spec = importlib.util.spec_from_file_location(rope_name, here / 'rope_exact.py')
    rope_module = importlib.util.module_from_spec(rope_spec)
    sys.modules[rope_name] = rope_module
    rope_spec.loader.exec_module(rope_module)
    ExactRope = rope_module.ExactRope
    original_rope = qwen.apply_rotary_pos_emb
    operator = ExactRope(here / 'rope_exact.so', original_rope)
    qwen.apply_rotary_pos_emb = operator.apply
    controllers = []

    def prepare_concat(runner):
        if mode == 'combined' and not controllers:
            from concat_exact import install
            controllers.append(install(runner.model))

    # Prepare weights on the constructor thread, before either owner captures.
    # The original runner model loading, graph construction and timers remain.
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
    # Original pool owner construction also resolves this symbol. Concat is
    # already prepared once before workers start; this call does not recopy it.
    native.ExactPrefixGraph = PreparedGraph
    started = time.perf_counter()
    try:
        runner = native.create_runner(model_id)
        prepare_concat(runner)  # Explicit non-graph configurations still work.
    except BaseException:
        qwen.apply_rotary_pos_emb = original_rope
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

    runner.close = close
    print('FINAL_CANDIDATE_SETUP ' + json.dumps(runner._final_candidate_metadata), flush=True)
    return runner
