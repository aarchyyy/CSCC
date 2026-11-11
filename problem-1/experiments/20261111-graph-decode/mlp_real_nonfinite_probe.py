"""Instrument the real MLP candidate to inject nonfinite values into a decode graph.

This test creates a temporary instrumented copy, not a delivery or performance run.
"""
import importlib.util
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

import torch

root = Path(os.environ['OPT_WORKDIR'])
code = Path(os.environ['OPT_OFFICIAL_CODE'])
os.environ.update(FUSED_QKV='1', HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1')
destination = root/'mlp_real_nonfinite_probe.json'
with tempfile.TemporaryDirectory(prefix='mlp_injection_') as temp:
    here = Path(temp)/'submission'
    shutil.copytree(root/'mlp_candidate/submission', here, ignore=shutil.ignore_patterns('__pycache__'))
    support = here/'candidate_support.py'
    text = support.read_text()
    before = '    operator._mlp_probe_dispatches = 0\n'
    after = (before + "    operator._injection_flag = torch.zeros((), dtype=torch.int32, device='cuda')\n"
             "    operator._injection_target = None\n")
    assert text.count(before) == 1
    text = text.replace(before, after)
    before = '        return module.down_proj(output)\n\n    operator.forward_mlp = mlp_probe_forward'
    after = '''        result = module.down_proj(output)
        if operator._injection_target is None:
            operator._injection_target = id(module)
        if id(module) == operator._injection_target:
            flag = operator._injection_flag
            result = torch.where(flag == 1, torch.full_like(result, float('nan')), result)
            result = torch.where(flag == 2, torch.full_like(result, float('inf')), result)
        return result

    operator.forward_mlp = mlp_probe_forward'''
    assert text.count(before) == 1
    support.write_text(text.replace(before, after))
    sys.path[:0] = [str(here), str(code)]
    from submission import create_runner
    rows = [json.loads(line) for line in (code/'data/dataset_A_correctness.jsonl').read_text().splitlines()]
    runner = create_runner(os.environ['MODEL_PATH'])
    try:
        op = runner._final_rope_operator
        assert op._mlp_probe_dispatches > 0 and op._injection_target is not None
        assert len(runner.tokenizer(rows[0]['prompt'])['input_ids']) > 1
        results = {'note': 'Temporary instrumented candidate injects NaN/Inf after a real MLP decode '
                           'projection, using live device flag captured into actual model Graph; '
                           'injection test only, not performance or official accuracy.',
                   'mlp_capture_dispatches': op._mlp_probe_dispatches, 'cases': {}}
        for name, value in (('normal', 0), ('nan', 1), ('inf', 2)):
            op._injection_flag.fill_(value)
            torch.cuda.synchronize()
            try:
                output = runner.generate(rows[0]['prompt'], max_new_tokens=16)
                results['cases'][name] = {'raised': False, 'token_count': len(output['tokens'])}
            except FloatingPointError as exc:
                results['cases'][name] = {'raised': True, 'type': type(exc).__name__, 'message': str(exc)}
        assert not results['cases']['normal']['raised']
        assert results['cases']['nan']['raised'] and results['cases']['inf']['raised']
        destination.write_text(json.dumps(results, indent=2)+'\n')
        print(json.dumps(results, indent=2), flush=True)
    finally:
        runner.close()
