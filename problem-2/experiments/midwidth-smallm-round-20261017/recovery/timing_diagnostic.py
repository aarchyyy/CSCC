#!/usr/bin/env python3
"""Independent timing-order diagnosis; never replaces frozen acceptance rows."""
import json,shlex,sys
from pathlib import Path
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/'tools'))
from research_new import REMOTE,REMOTE_SETUP,local_manifest,remote_call
_,ms=local_manifest();f=json.loads((R/'acceptance-freeze.json').read_text())
m=json.loads((R/'data/holdout/manifest.json').read_text())
cases=[dict(file='misaligned_250x130x40_d30.bin',relative='reference/数据集/misaligned_250x130x40_d30.bin',sha256='1a58d61d8fbade2f08eac028f06011e233f3c4ff75348174b06092a66f85f09e')]
for name in ['smh21_n40_uniform.bin','smh22_n127_mixed.bin']:
    e=next(x for x in m['cases'] if x['file']==name)
    cases.append(dict(file=name,relative='experiments/'+R.name+'/data/holdout/'+name,sha256=e['sha256']))
payload=dict(remote=REMOTE,manifest_sha256=ms,freeze=f,cases=cases)
script=REMOTE_SETUP+r'''
import socket
receipts={}
for version in payload['freeze']['candidates']:
    v=experiment/'versions'/version
    receipt=json.loads((v/'matched-receipt-v2.json').read_text())
    if digest((v/'matched_bench-build/matched_bench').read_bytes())!=payload['freeze']['binaries'][version]:raise RuntimeError('ELF differs')
    if digest((v/'code/solution_template.hip').read_bytes())!=payload['freeze']['candidates'][version]:raise RuntimeError('Source differs')
    receipts[version]=receipt
datasets=[]
for e in payload['cases']:
    p=root/e['relative']
    if digest(p.read_bytes())!=e['sha256']:raise RuntimeError('Input differs')
    datasets.append(str(p))
print('DIAGNOSTIC_PLAN '+json.dumps(dict(scope='separate_post_acceptance_diagnosis_no_score_replacement',hostname=socket.gethostname(),cases=payload['cases'],receipts=receipts,pairs=6,iters=[200,2000],modes=['same_control_binary','cross_source'])),flush=True)
for iters in [200,2000]:
  for mode in ['same_control_binary','cross_source']:
    aliases=[('A','current_control'),('B','current_control' if mode=='same_control_binary' else 'midwidth_tile256_smallm')]
    for pair in range(6):
      order=aliases if pair%2==0 else list(reversed(aliases))
      for label,version in order:
        exe=experiment/'versions'/version/'matched_bench-build/matched_bench'
        record=dict(mode=mode,pair=pair,label=label,version=version,iters=iters,binary_sha256=digest(exe.read_bytes()))
        print('DIAGNOSTIC_PROCESS_BEGIN '+json.dumps(record),flush=True)
        run(['timeout','600',str(exe),str(iters)]+datasets)
        print('DIAGNOSTIC_PROCESS_END '+json.dumps(record),flush=True)
for version,r in receipts.items():
    if digest((experiment/'versions'/version/'matched_bench-build/matched_bench').read_bytes())!=r['binary_sha256']:raise RuntimeError('Post ELF differs')
for e in payload['cases']:
    if digest((root/e['relative']).read_bytes())!=e['sha256']:raise RuntimeError('Post input differs')
if validate_workspace(root)[1]!=ms:raise RuntimeError('Reference changed')
print('TIMING_DIAGNOSTIC_PASS',flush=True)
'''
sys.exit(remote_call('timing-diagnostic','python3 -c '+shlex.quote('payload = '+repr(payload)+'\n'+script))[0])
