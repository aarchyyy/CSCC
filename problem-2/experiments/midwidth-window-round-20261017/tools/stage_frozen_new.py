#!/usr/bin/env python3
"""Stage immutable research code/receipts through authorized SSH stdin."""
import base64, datetime, hashlib, json, shlex, subprocess, sys, uuid, zlib
from pathlib import Path
from research_new import ROUND,P2,local_manifest
from p2_new_common import REMOTE_LIBRARY
sys.dont_write_bytecode=True
sha=lambda b:hashlib.sha256(b).hexdigest()
freeze_raw=(ROUND/'acceptance-freeze.json').read_bytes();freeze=json.loads(freeze_raw)
_,manifest_sha=local_manifest();entries=[]
for rel,wanted in freeze['inputs'].items():
    path=ROUND/rel;data=path.read_bytes()
    if path.is_symlink() or sha(data)!=wanted:raise ValueError('Frozen input differs '+rel)
    entries.append(dict(relative=rel,sha256=wanted,content=None if path.suffix=='.bin' else base64.b64encode(data).decode()))
entries.append(dict(relative='acceptance-freeze.json',sha256=sha(freeze_raw),content=base64.b64encode(freeze_raw).decode()))
payload=dict(round=ROUND.name,manifest_sha256=manifest_sha,entries=entries)
packed=base64.b64encode(zlib.compress(json.dumps(payload).encode(),9)).decode()
script=REMOTE_LIBRARY+'''
import fcntl,subprocess
if subprocess.check_output(['id','-un'],text=True).strip()!='root':raise RuntimeError('Unexpected container identity')
root=Path('/root/private_data/p2-workspace-20261008')
import zlib
payload=json.loads(zlib.decompress(base64.b64decode(PACKED)))
lock=os.open(root/'.p2-test.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
if validate_workspace(root)[1]!=payload['manifest_sha256']:raise RuntimeError('Protected reference differs')
experiment=root/'experiments'/payload['round']
if experiment.is_symlink() or experiment.resolve()!=experiment:raise RuntimeError('Unsafe experiment')
experiment.mkdir(parents=True,exist_ok=True)
for e in payload['entries']:
    rel=Path(e['relative'])
    if rel.is_absolute() or '..' in rel.parts:raise RuntimeError('Unsafe relative path')
    path=experiment/rel
    if path.resolve()!=path or path.is_symlink():raise RuntimeError('Unsafe destination')
    if path.exists():
        if not path.is_file() or digest(path.read_bytes())!=e['sha256']:raise RuntimeError('Existing research file differs '+str(rel))
    elif e['content'] is None:raise RuntimeError('Stage exposed byte inputs first: '+str(rel))
    else:
        data=base64.b64decode(e['content'],validate=True)
        if digest(data)!=e['sha256']:raise RuntimeError('Payload hash differs')
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('xb') as f:f.write(data)
    if digest(path.read_bytes())!=e['sha256']:raise RuntimeError('Post-write differs')
if validate_workspace(root)[1]!=payload['manifest_sha256']:raise RuntimeError('Protected reference changed')
print('FROZEN_INPUTS_STAGED '+json.dumps(dict(count=len(payload['entries']),round=payload['round'])))
'''
inner='PACKED = '+repr(packed)+'\n'+script
outer='''import os,subprocess,json
if subprocess.check_output(['id','-un'],text=True).strip()!='scnuz0kitg' or os.environ.get('HOME')!='/work/home/scnuz0kitg':raise RuntimeError('Unexpected SSH identity')
k=['kubectl','--kubeconfig','/work/home/scnuz0kitg/.kube/20078-k8s1/account-1501687613687808-95ca83b5/config','--namespace','account-1501687613687808-95ca83b5']
items=json.loads(subprocess.check_output(k+['get','pods','-o','json'],text=True))['items']
pods=[p for p in items if p['metadata']['name'].startswith('cgrp-rd5juhy3-') and p['status']['phase']=='Running' and any(c['name']=='container-0' and c.get('ready') for c in p['status'].get('containerStatuses',[]))]
if len(pods)!=1:raise RuntimeError('Need exactly one authorized Running/Ready Pod')
p=pods[0];print('TRANSPORT_POD '+json.dumps(dict(name=p['metadata']['name'],uid=p['metadata']['uid'])),flush=True)
result=subprocess.run(k+['exec','-i',p['metadata']['name'],'-c','container-0','--','python3','-'],input=INNER,text=True)
raise SystemExit(result.returncode)
'''
script='INNER = '+repr(inner)+'\n'+outer
folder=ROUND/'logs'/(datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:8]+'-stage-frozen');folder.mkdir()
argv=['ssh','-T','-o','BatchMode=yes','-o','ConnectTimeout=15','scnet-new','python3 -']
(folder/'command.json').write_text(json.dumps(dict(argv=argv,stdin_sha256=sha(script.encode()),freeze_sha256=sha(freeze_raw)),indent=2)+'\n')
(folder/'stdin.py').write_text(script)
result=subprocess.run(argv,input=script,text=True,capture_output=True)
(folder/'run.log').write_text(result.stdout+result.stderr);(folder/'exit-code.txt').write_text(str(result.returncode)+'\n')
print(result.stdout,end='');print(result.stderr,end='',file=sys.stderr);print(json.dumps(dict(exit_code=result.returncode,log=str(folder/'run.log'))));sys.exit(result.returncode)
