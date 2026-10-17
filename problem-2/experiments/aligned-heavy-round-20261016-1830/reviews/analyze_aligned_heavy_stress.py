#!/usr/bin/env python3
"""Independently bind actual remote stress output to frozen source and fixture.

The 30 expected negative failures must be finite numerical failures, not
compilation errors, timeouts, guard corruption, or accidental fallback inputs.
"""
import argparse
import ast
import base64
import hashlib
import json
import math
from pathlib import Path
import re
import shlex

ROUND=Path(__file__).resolve().parents[1]
VALIDATOR=ROUND/'validation/aligned_heavy_stress.hip'

def digest(data):return hashlib.sha256(data).hexdigest()

def case_rows(text):
    out={}
    for line in text.splitlines():
        if not line.startswith('ALIGNED_HEAVY_STRESS_CASE '):continue
        row=dict(part.split('=',1) for part in line.split()[1:])
        key=(row['name'],int(row['order']))
        if key in out:raise ValueError('duplicate case '+str(key))
        out[key]=row
    return out

def analyze(folder,source,negative,expected):
    folder=Path(folder).resolve();source=Path(source).resolve()
    command=shlex.split((folder/'command.sh').read_text())
    if command[:2]!=['python3','-c'] or len(command)!=3:raise ValueError('unexpected remote entry')
    tree=ast.parse(command[2]);payload=None
    for stmt in tree.body:
        if isinstance(stmt,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='payload' for t in stmt.targets):
            payload=ast.literal_eval(stmt.value);break
    if payload is None:raise ValueError('missing payload')
    run=json.loads((folder/'command.json').read_text())
    expected_runner=ROUND.parents[1]/'tools/new-account/dcu-run-new'
    if Path(run['runner']).resolve()!=expected_runner.resolve():raise ValueError('wrong runner')
    fixture=payload['validator'];data=base64.b64decode(fixture['content'],validate=True)
    if data!=VALIDATOR.read_bytes() or digest(data)!=fixture['sha256']:raise ValueError('fixture payload drift')
    if fixture['name']!='aligned_heavy_stress.hip' or payload['target']!='aligned_heavy_stress':raise ValueError('wrong target')
    if payload['version']!=source.stem:raise ValueError('wrong version')
    if payload.get('arguments')!=[] or payload.get('public') is not False:raise ValueError('unexpected arguments')
    text=(folder/'run.log').read_text();rc=int((folder/'exit-code.txt').read_text())
    if rc!=(1 if negative else 0):raise ValueError('wrong remote exit code')
    receipts=[json.loads(line[len('EXTRA_RECEIPT '):]) for line in text.splitlines() if line.startswith('EXTRA_RECEIPT ')]
    if len(receipts)!=1:raise ValueError('missing/duplicate actual build receipt')
    receipt=receipts[0]
    if receipt['source_sha256']!=digest(source.read_bytes()):raise ValueError('source receipt drift')
    if receipt['validator_sha256']!=digest(VALIDATOR.read_bytes()):raise ValueError('validator receipt drift')
    if receipt['target']!='aligned_heavy_stress' or not re.fullmatch('[0-9a-f]{64}',receipt['binary_sha256']):raise ValueError('bad actual ELF receipt')
    begins=[line for line in text.splitlines() if line.startswith('ALIGNED_HEAVY_STRESS_BEGIN ')]
    if len(begins)!=1 or 'cases=104 orders=2 negative_signature_cases=15 ' not in begins[0]:raise ValueError('wrong actual fixture begin')
    rows=case_rows(text)
    if set(rows)!=set(expected) or len(rows)!=208:raise ValueError('incomplete actual case set')
    metadata=['M','K','N','row','degree','nnz','aligned','expected_split','expected_split_rows','negative_signature','ref_finite']
    failed=[]
    for key,row in rows.items():
        model=expected[key]
        for name in metadata:
            if row[name]!=model[name]:raise ValueError('fixture metadata mismatch '+str((key,name)))
        for name in ['finite','ref_finite','guards','input_unchanged']:
            if row[name]!='1':raise ValueError('non-numeric negative/control failure '+str((key,name)))
        numbers={name:float(row[name]) for name in ['max_error','tolerance','target_first','target_ref','model_split2','model_split4','model_split8']}
        if not all(math.isfinite(x) for x in numbers.values()):raise ValueError('nonfinite record')
        expected_pass=not(negative and row['negative_signature']=='1')
        if (row['pass']=='1')!=expected_pass:raise ValueError('unexpected actual case result '+str(key))
        if (numbers['max_error']<=numbers['tolerance'])!=expected_pass:raise ValueError('pass flag does not match actual error')
        if row['negative_signature']=='1':
            if row['expected_split']!='1' or abs(numbers['model_split4']-numbers['target_ref'])<=numbers['tolerance']:
                raise ValueError('ineffective negative signature '+str(key))
        if not expected_pass:
            if abs(numbers['target_first']-numbers['model_split4'])>1e-7:raise ValueError('negative is not modeled split output')
            failed.append(dict(name=key[0],order=key[1],error=numbers['max_error'],tolerance=numbers['tolerance']))
    expected_count=30 if negative else 0
    if len(failed)!=expected_count:raise ValueError('wrong negative count')
    final=('ALIGNED_HEAVY_STRESS_FAIL cases=104 orders=2 failures=30 negative_signature_failures=30' if negative else
           'ALIGNED_HEAVY_STRESS_PASS cases=104 orders=2 failures=0 negative_signature_failures=0')
    if text.splitlines().count(final)!=1:raise ValueError('missing exact final fixture marker')
    if negative:
        if '\nEXTRA_PASS\n' in '\n'+text+'\n':raise ValueError('negative unexpectedly claims outer success')
    elif text.splitlines().count('EXTRA_PASS')!=1:raise ValueError('positive missing wrapper success')
    return dict(folder=str(folder),exit_code=rc,source_sha256=digest(source.read_bytes()),validator_sha256=digest(VALIDATOR.read_bytes()),
                binary_sha256=receipt['binary_sha256'],log_sha256=digest((folder/'run.log').read_bytes()),
                calls=len(rows),numeric_failures=len(failed),failures=failed,
                guards_all_intact=True,input_arrays_all_unchanged=True,references_all_finite=True,outputs_all_finite=True,
                expected_source_version=source.stem)

def main():
    p=argparse.ArgumentParser();p.add_argument('positive');p.add_argument('negative')
    p.add_argument('--positive-source',type=Path,default=ROUND/'candidates/aligned_heavy_fp64_s4.hip')
    p.add_argument('--negative-source',type=Path,required=True)
    p.add_argument('--output',type=Path,default=ROUND/'reviews/aligned-heavy-gpu-independent.json')
    a=p.parse_args()
    positive_source=a.positive_source.read_text();negative_source=a.negative_source.read_text()
    marker='// P2_ALIGNED_HEAVY_NUMERIC_GATE: negative control replaces only test.'
    if positive_source.count(marker)!=1:raise ValueError('ambiguous numeric guard marker')
    before,after=positive_source.split(marker)
    expected_negative=before+marker+after.replace('if (bound <= 0.0005)','if (true)',1)
    if negative_source!=expected_negative:raise ValueError('negative source changes more than the one new numeric guard')
    fixture_review=json.loads((ROUND/'reviews/aligned-fixture-cpu-review.json').read_text())
    if fixture_review['source_sha256']!=digest(VALIDATOR.read_bytes()) or fixture_review['pass'] is not True:
        raise ValueError('CPU fixture design self-audit drift')
    model_log=ROUND/'reviews/aligned-fixture-cpu-original_p_double.log'
    if digest(model_log.read_bytes())!=fixture_review['original_p_double']['stdout_sha256']:
        raise ValueError('CPU model-case inventory drift')
    model=case_rows(model_log.read_text())
    review=dict(scope='ACTUAL_REMOTE_GPU_POSITIVE_AND_NUMERIC_NEGATIVE',
                positive=analyze(a.positive,a.positive_source,False,model),
                negative=analyze(a.negative,a.negative_source,True,model))
    review['negative_source_only_disables_new_numeric_guard']=True
    review['pass']=True
    with a.output.open('x') as f:json.dump(review,f,indent=2);f.write('\n')
    print(json.dumps(review,indent=2))

if __name__=='__main__':main()
