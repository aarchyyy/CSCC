"""Run the unmodified delivered sources using the unmodified official evaluator.

All writable build/results files stay in the isolated audit workspace.
No policy/reference regeneration or submission source patching is performed.
"""
from pathlib import Path
import atexit
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time

ROOT = Path('/root/audit_1107_20261110/remote_bundle')
CODE = ROOT / 'official_code'
TEAM = ROOT / 'team_submission'
MODEL = Path('/public/home/xdzs2026_b0113/models/Qwen2.5-1.5B-Instruct-989aa798')
RESULT = ROOT / 'live-audit'
RESULT.mkdir(exist_ok=True)


def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def snapshot(root, predicate=lambda p: True):
    return {str(p.relative_to(root)): sha(p) for p in sorted(root.rglob('*'))
            if p.is_file() and '__pycache__' not in p.parts and predicate(p)}


def write(name, value):
    (RESULT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


model_check = json.loads((ROOT / 'model-verification.json').read_text())
if model_check['status'] != 'EXACT_MODEL_VERIFIED':
    raise RuntimeError('Exact model must be verified first')
before_team = snapshot(TEAM)
before_official = snapshot(CODE, lambda p: not p.name.startswith('results_'))


def postflight():
    after_team = snapshot(TEAM)
    after_official = snapshot(CODE, lambda p: not p.name.startswith('results_'))
    source_changes = [name for name in sorted(set(before_team) | set(after_team))
                      if name.endswith(('.py', '.hip', '.sh'))
                      and before_team.get(name) != after_team.get(name)]
    write('postflight-manifest.json', {'team_files_after_build': after_team,
        'official_files_after': after_official,
        'submission_sources_changed': source_changes,
        'official_files_changed': [name for name in sorted(set(before_official) | set(after_official))
                                   if before_official.get(name) != after_official.get(name)],
        'exclusions': ['__pycache__', 'results_*']})


atexit.register(postflight)
expected = json.loads((TEAM / 'submission/source-manifest.json').read_text())['files']
for name, digest in expected.items():
    if sha(TEAM / 'submission' / name) != digest:
        raise ValueError('Original submission manifest mismatch: ' + name)

env = os.environ.copy()
submission_vars = ['TOKEN_SEMANTICS', 'PREFIX_GRAPH', 'PREFIX_GRAPH_LANES',
    'PREFIX_GRAPH_CAPACITY', 'PREFIX_CLEAR_KV', 'PREFIX_PREFILL_GRAPH',
    'MAX_BATCH_SIZE', 'MAX_BATCH_TOKENS', 'PREFILL_CHUNK_SIZE', 'BATCH_REPLAY',
    'BATCH_REPLAY_RTOL', 'BATCH_REPLAY_LOG', 'FAST_SDPA', 'REPLAY_CHUNK',
    'QUANTIZATION', 'FUSED_QKV', 'OFFLOAD_ARCH', 'HIPCC']
inherited = {name: env.get(name) for name in submission_vars}
for name in submission_vars:
    env.pop(name, None)
env.update(CONTEST_CODE_DIR=str(CODE), MODEL_PATH=str(MODEL),
           HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', PYTHONUNBUFFERED='1')
write('preflight-manifest.json', {'started_unix': time.time(), 'pid': os.getpid(),
    'original_submission_zip_sha256': sha(ROOT / 'original_submission.zip'),
    'team_files_before_build': before_team, 'official_files_before': before_official,
    'cleared_submission_variables': inherited,
    'cpu_thread_environment': {name: env.get(name) for name in ['OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'OPENBLAS_NUM_THREADS']},
    'model_verification': model_check})

sys.path.insert(0, str(CODE))
from contest import collect_environment, fingerprint_differences
current = collect_environment(str(MODEL))
reference = json.loads((CODE / 'data/dataset_A_reference.json').read_text())['fingerprint']
differences = fingerprint_differences(reference, current)
write('live-environment.json', current)
write('environment-differences.json', differences)
if differences:
    write('audit-status.json', {'status': 'BLOCKED_ENVIRONMENT_DIFFERENCE', 'differences': differences})
    raise SystemExit(3)

commands = [
    ('default_formal', ['bash', str(TEAM / 'run.sh')]),
    ('practice_formal_3rounds', ['bash', str(TEAM / 'run.sh'), '--formal', '--policy', str(CODE / 'config/practice_policy.json')]),
]
stages = []
for label, command in commands:
    started = time.time()
    output = CODE / 'results_submission_formal.json'
    if output.exists():
        output.replace(RESULT / ('previous-result-before-' + label + '.json'))
    print(json.dumps({'stage': label, 'command': command, 'started_unix': started}), flush=True)
    with (RESULT / (label + '.log')).open('w') as stream:
        process = subprocess.Popen(command, cwd=TEAM, env=env, stdout=stream, stderr=subprocess.STDOUT)
        write('active-stage.json', {'stage': label, 'pid': process.pid, 'command': command, 'started_unix': started})
        code = process.wait()
    item = {'stage': label, 'command': command, 'exit_code': code, 'wall_s': time.time() - started}
    if output.exists():
        shutil.copy2(output, RESULT / (label + '.json'))
        result = json.loads(output.read_text())
        item['result_status'] = result.get('status')
        if label == 'default_formal':
            item['error'] = result.get('error')
    stages.append(item)
    write('stage-results.json', stages)
    print(json.dumps(item, ensure_ascii=False), flush=True)
    if label == 'default_formal':
        if code != 2 or item.get('result_status') != 'ERROR' or 'C集阈值' not in item.get('error', ''):
            raise RuntimeError('Unexpected default formal outcome; inspect before continuing')
    elif code != 0:
        break

after_team = snapshot(TEAM)
after_official = snapshot(CODE, lambda p: not p.name.startswith('results_'))
source_changes = [name for name in sorted(set(before_team) | set(after_team))
                  if name.endswith(('.py', '.hip', '.sh')) and before_team.get(name) != after_team.get(name)]
write('postflight-manifest.json', {'team_files_after_build': after_team,
    'official_files_after': after_official,
    'submission_sources_changed': source_changes,
    'official_files_changed': [name for name in sorted(set(before_official) | set(after_official)) if before_official.get(name) != after_official.get(name)],
    'exclusions': ['__pycache__', 'results_*']})
write('audit-status.json', {'status': 'LIVE_AUDIT_COMPLETED', 'stages': stages,
    'submission_sources_changed': source_changes,
    'official_files_unchanged': after_official == before_official,
    'note': 'practice policy remains temporary; this is not final contest acceptance'})
