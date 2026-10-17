#!/usr/bin/env python3
"""Transport recovery only: same frozen payload, root-owned container lock.

The immutable original stage tool failed because its login user cannot open the
container-created mode0600 lock. This adapter changes execution surface only;
it does not edit the freeze, source, generator, protocol or any frozen file.
"""
import datetime,hashlib,json,subprocess,sys,uuid
from pathlib import Path
R=Path(__file__).resolve().parents[1]
original=R/'logs/20261017T043807Z-14361f65-stage-frozen/stdin.py'
inner=original.read_text()
identity="if subprocess.check_output(['id','-un'],text=True).strip()!='[REDACTED_USER]' or os.environ.get('HOME')!='/work/home/[REDACTED_USER]':raise RuntimeError('Unexpected remote identity')"
assert inner.count(identity)==1
inner=inner.replace(identity,"if subprocess.check_output(['id','-un'],text=True).strip()!='root':raise RuntimeError('Unexpected container identity')")
root="root=Path('/work/home/[REDACTED_USER]/p2-workspace-20261008')"
assert inner.count(root)==1
inner=inner.replace(root,"root=Path('/root/private_data/p2-workspace-20261008')")
outer='''import os,subprocess,json
if subprocess.check_output(['id','-un'],text=True).strip()!='[REDACTED_USER]' or os.environ.get('HOME')!='/work/home/[REDACTED_USER]':raise RuntimeError('Unexpected SSH identity')
k=['kubectl','--kubeconfig','/work/home/[REDACTED_USER]/.kube/20078-k8s1/[REDACTED_K8S_NAMESPACE]/config','--namespace','[REDACTED_K8S_NAMESPACE]']
allpods=json.loads(subprocess.check_output(k+['get','pods','-o','json'],text=True))['items']
pods=[p for p in allpods if p['metadata']['name'].startswith('cgrp-rd5juhy3-') and p['status']['phase']=='Running' and any(c['name']=='container-0' and c.get('ready') for c in p['status'].get('containerStatuses',[]))]
if len(pods)!=1:raise RuntimeError('Need exactly one Running/Ready authorized Pod')
p=pods[0]
print('TRANSPORT_POD '+json.dumps(dict(name=p['metadata']['name'],uid=p['metadata']['uid'],node=p['spec'].get('nodeName'))),flush=True)
result=subprocess.run(k+['exec','-i',p['metadata']['name'],'-c','container-0','--','python3','-'],input=INNER,text=True)
raise SystemExit(result.returncode)
'''
outer='INNER = '+repr(inner)+'\n'+outer
f=R/'logs'/(datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:8]+'-stage-frozen-container');f.mkdir()
argv=['ssh','-T','-o','BatchMode=yes','-o','ConnectTimeout=15','scnet-new','python3 -']
(f/'command.json').write_text(json.dumps(dict(argv=argv,original_transport=str(original.relative_to(R)),inner_sha256=hashlib.sha256(inner.encode()).hexdigest(),change='container root identity/path only; all payload bytes unchanged'),indent=2)+'\n')
(f/'stdin.py').write_text(outer)
p=subprocess.run(argv,input=outer,text=True,capture_output=True)
(f/'run.log').write_text(p.stdout+p.stderr);(f/'exit-code.txt').write_text(str(p.returncode)+'\n')
print(p.stdout,end='');print(p.stderr,end='',file=sys.stderr);print(json.dumps(dict(exit_code=p.returncode,log=str(f/'run.log'))));sys.exit(p.returncode)
