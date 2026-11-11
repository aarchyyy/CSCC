"""Test create_runner without MLP build artifacts, using an isolated candidate copy."""
import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

root = Path(os.environ['OPT_WORKDIR'])
code = Path(os.environ['OPT_OFFICIAL_CODE'])
os.environ.update(FUSED_QKV='1', PREFIX_GRAPH='0', HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1')
with tempfile.TemporaryDirectory(prefix='mlp_direct_entry_') as temp:
    candidate = Path(temp)/'submission'
    shutil.copytree(root/'mlp_entry_candidate/submission', candidate,
                    ignore=shutil.ignore_patterns('__pycache__', 'mlp_gemv.so', 'mlp_gemv.build.json'))
    assert not (candidate/'mlp_gemv.so').exists()
    sys.path[:0] = [str(candidate), str(code)]
    from submission import create_runner
    row = json.loads((code/'data/dataset_A_correctness.jsonl').read_text().splitlines()[0])
    identity = hashlib.sha256(row['prompt'].encode('utf-8')).hexdigest()
    reference = next(r for r in json.loads((code/'data/dataset_A_reference.json').read_text())['items']
                     if r['input_sha256'] == identity)
    runner = create_runner(os.environ['MODEL_PATH'])
    try:
        operator = runner._final_rope_operator
        result = runner.generate(row['prompt'], max_new_tokens=4)
        record = {'note': 'Single A prompt, four tokens, PREFIX_GRAPH=0; direct entry fallback smoke test only.',
                  'mlp_library_built_in_temp': hasattr(operator, '_mlp_build_dir'),
                  'mlp_dispatches': operator._mlp_probe_dispatches,
                  'tokens': result['tokens'], 'reference_first_four': reference['tokens'][:4],
                  'matches_reference_first_four': result['tokens'] == reference['tokens'][:4]}
        assert record['mlp_library_built_in_temp'] and record['mlp_dispatches'] > 0
        assert record['matches_reference_first_four']
        (root/'mlp_direct_entry_probe.json').write_text(json.dumps(record, indent=2)+'\n')
        print(json.dumps(record, indent=2), flush=True)
    finally:
        runner.close()
