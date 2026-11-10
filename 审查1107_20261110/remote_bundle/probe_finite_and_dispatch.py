"""CPU-only audit probe, imports original submission module without constructing model."""
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import torch
import transformers.models.qwen2.modeling_qwen2 as qwen

source = Path(sys.argv[1]).resolve()
spec = importlib.util.spec_from_file_location('audit_native', source)
native = importlib.util.module_from_spec(spec)
spec.loader.exec_module(native)

class FakeTokenizer:
    eos_token_id = 151645
    pad_token_id = 151645
    def decode(self, tokens, **kwargs):
        return 'audit injected logits'

class InjectedModel:
    def __init__(self, stage):
        self.stage = stage
        self.calls = 0
    def __call__(self, **kwargs):
        self.calls += 1
        logits = torch.zeros((1, 1, 3))
        logits[..., 1] = 1.0
        if self.stage == 'prefill' or self.calls > 1:
            logits[..., 0] = float('nan')
        return SimpleNamespace(logits=logits, past_key_values=kwargs['past_key_values'])

results = []
for stage in ('prefill', 'decode'):
    runner = native.BatchedGreedyRunner.__new__(native.BatchedGreedyRunner)
    runner.device = torch.device('cpu')
    runner.tokenizer = FakeTokenizer()
    runner.model = InjectedModel(stage)
    runner._sync = lambda: None
    runner.batch_replay = False
    runner.prefill_chunk_size = 1024
    runner.semantics = 'standard'
    try:
        out = runner._generate_chunk([[1, 2]], 256)[0]
        results.append(dict(stage=stage, raised=False, tokens_len=len(out['tokens']),
                            first_tokens=out['tokens'][:8], model_calls=runner.model.calls))
    except Exception as exc:
        results.append(dict(stage=stage, raised=True, error_type=type(exc).__name__, error=str(exc)))

original = qwen.Qwen2Attention.forward
has_sdpa_class = hasattr(qwen, 'Qwen2SdpaAttention')
if has_sdpa_class:
    prior = qwen.Qwen2SdpaAttention.forward
    marker = lambda *args, **kwargs: None
    qwen.Qwen2Attention.forward = marker
    results.append(dict(kind='qkv_patch_dispatch', sdpa_class_defines_own_forward='forward' in qwen.Qwen2SdpaAttention.__dict__,
                        sdpa_forward_changed_by_base_patch=qwen.Qwen2SdpaAttention.forward is marker,
                        sdpa_forward_same_as_before=qwen.Qwen2SdpaAttention.forward is prior))
    qwen.Qwen2Attention.forward = original
else:
    results.append(dict(kind='qkv_patch_dispatch', sdpa_class_exists=False))
print(json.dumps(dict(torch_version=torch.__version__, results=results), indent=2))
