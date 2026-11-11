"""A-only screening using official identity, output validation and exact scoring."""
import json
import os
import sys
from pathlib import Path

root = Path(os.environ['OPT_WORKDIR'])
code = Path(os.environ['OPT_OFFICIAL_CODE'])
model = os.environ['MODEL_PATH']
os.environ.update(FUSED_QKV='1', HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1')
sys.path[:0] = [str(root/'mlp_candidate/submission'), str(code)]
from transformers import AutoTokenizer
from contest import (VOCAB_SIZE, align_reference, collect_environment, input_identity,
                     load_records, read_json, validate_results)
from eval.metrics import compute_correctness
from submission import create_runner

rows = load_records(code/'data/dataset_A_correctness.jsonl')
tokenizer = AutoTokenizer.from_pretrained(model, local_files_only=True)
identities = [input_identity(tokenizer, row) for row in rows]
references, env_differences = align_reference(read_json(code/'data/dataset_A_reference.json'),
                                               identities, collect_environment(model), formal=False)
runner = create_runner(model)
out = {'note': 'A-only screening with official reference and exact scoring, not the full contest evaluator.',
       'environment_differences': env_differences, 'input_count': len(rows)}
path = root/'mlp_a_gate.json'
try:
    op = runner._final_rope_operator
    out['mlp_capture_dispatches'] = op._mlp_probe_dispatches
    assert out['mlp_capture_dispatches'] > 0, 'MLP candidate was not captured'
    single = [runner.generate(r['prompt'], max_new_tokens=256) for r in rows]
    validate_results(single, identities, VOCAB_SIZE)
    out['a_single'] = compute_correctness(references, single)
    path.write_text(json.dumps(out, ensure_ascii=False, indent=2)+'\n')
    print('A_SINGLE', json.dumps(out['a_single'], ensure_ascii=False), flush=True)
    batch = runner.generate_batch([r['prompt'] for r in rows], max_new_tokens=256)
    validate_results(batch, identities, VOCAB_SIZE)
    out['a_batch'] = compute_correctness(references, batch)
    out['single_equals_batch'] = all(a['tokens'] == b['tokens'] for a, b in zip(single, batch))
    out['tokens_single'] = [r['tokens'] for r in single]
    out['tokens_batch'] = [r['tokens'] for r in batch]
    path.write_text(json.dumps(out, ensure_ascii=False, indent=2)+'\n')
    print('A_BATCH', json.dumps(out['a_batch'], ensure_ascii=False), flush=True)
    print('MLP_CAPTURE_DISPATCHES', out['mlp_capture_dispatches'], flush=True)
finally:
    runner.close()
