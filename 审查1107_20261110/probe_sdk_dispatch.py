"""Read installed Qwen2 SDPA dispatch metadata; no model construction or GPU calls.
Can also be imported by an existing runner harness: collect_dispatch(runner).
"""
import hashlib
import inspect
import json
from pathlib import Path
import torch
import transformers
import transformers.models.qwen2.modeling_qwen2 as qwen


def _class_info(cls):
    if cls is None:
        return None
    owner = next((base for base in cls.__mro__ if 'forward' in base.__dict__), None)
    method = getattr(cls, 'forward', None)
    try:
        source_file = inspect.getsourcefile(method)
        source_line = inspect.getsourcelines(method)[1]
    except (OSError, TypeError):
        source_file, source_line = None, None
    return {
        'class': f'{cls.__module__}.{cls.__qualname__}',
        'mro': [f'{base.__module__}.{base.__qualname__}' for base in cls.__mro__],
        'defines_own_forward': 'forward' in cls.__dict__,
        'forward_owner': f'{owner.__module__}.{owner.__qualname__}' if owner else None,
        'forward_qualname': getattr(method, '__qualname__', None),
        'forward_source_file': source_file,
        'forward_source_line': source_line,
    }


def collect_dispatch(runner=None):
    module_path = Path(qwen.__file__).resolve()
    attention_map = getattr(qwen, 'QWEN2_ATTENTION_CLASSES', {})
    mapped_sdpa = attention_map.get('sdpa')
    sdpa = getattr(qwen, 'Qwen2SdpaAttention', None)
    result = {
        'diagnostic_only': True,
        'model_constructed_by_probe': False,
        'gpu_api_called_by_probe': False,
        'torch_version': torch.__version__,
        'transformers_version': transformers.__version__,
        'qwen_module_path': str(module_path),
        'qwen_module_sha256': hashlib.sha256(module_path.read_bytes()).hexdigest(),
        'base_attention': _class_info(qwen.Qwen2Attention),
        'mapped_sdpa': _class_info(mapped_sdpa),
        'sdpa_has_separate_forward': sdpa is not None and sdpa.forward is not qwen.Qwen2Attention.forward,
    }
    if runner is not None:
        model = runner.model
        layers = model.model.layers
        actual = [type(layer.self_attn) for layer in layers]
        unique = list(dict.fromkeys(actual))
        result['existing_runner'] = {
            'layer_count': len(actual),
            'attention_classes': [_class_info(cls) for cls in unique],
            'config_attn_implementation': getattr(model.config, '_attn_implementation', None),
            'first_layer_forward_is_base_forward': type(layers[0].self_attn).forward is qwen.Qwen2Attention.forward,
        }
    return result


if __name__ == '__main__':
    print(json.dumps(collect_dispatch(), ensure_ascii=False, indent=2))
