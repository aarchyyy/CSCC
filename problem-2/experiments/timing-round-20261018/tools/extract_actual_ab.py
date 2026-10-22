#!/usr/bin/env python3
"""Extract/read back ISA from the receipt-bound diagnostic A/B ELF."""
import base64
import hashlib
import json
from pathlib import Path
import shlex
import sys
from research_new import ROUND, REMOTE, REMOTE_SETUP, local_manifest, remote_call


def item(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError('Nonregular extraction helper')
    data = path.read_bytes()
    return dict(sha256=hashlib.sha256(data).hexdigest(),content=base64.b64encode(data).decode())


_, ms = local_manifest()
splitter = ROUND.parent/'frontier-round-20261004-052536/tools/split_actual_bundle.py'
payload = dict(remote=REMOTE,manifest_sha256=ms,
    extract=item(ROUND/'diagnostic/extract_codegen_v2.py'),splitter=item(splitter))
script = REMOTE_SETUP+r'''
helpers=experiment/'codegen-helpers';helpers.mkdir(exist_ok=True)
put(helpers/'extract_codegen_v2.py',payload['extract'])
put(helpers/'split_actual_bundle.py',payload['splitter'])
out=experiment/'artifacts'/'actual-ab-codegen-v2'
run(['python3',str(helpers/'extract_codegen_v2.py'),'--work',str(experiment/'diagnostics/ab'),
     '--splitter',str(helpers/'split_actual_bundle.py'),'--output',str(out)])
files=[]
for path in sorted(out.iterdir()):
    if path.is_file() and (path.suffix in ['.json','.make','.asm','.notes','.symbols']):
        data=path.read_bytes()
        if len(data)>5000000:raise RuntimeError('Unexpected extraction artifact size')
        files.append(dict(path=path.name,sha256=digest(data),content=base64.b64encode(data).decode()))
if validate_workspace(root)[1]!=ms:raise RuntimeError('Protected reference changed')
print('CODEGEN_ARTIFACTS '+json.dumps(files),flush=True)
print('ACTUAL_AB_CODEGEN_PASS',flush=True)
'''
rc, folder=remote_call('actual-ab-codegen','python3 -c '+shlex.quote('payload = '+repr(payload)+'\n'+script))
if rc == 0:
    lines=(folder/'run.log').read_text().splitlines()
    rows=[json.loads(line.split(' ',1)[1]) for line in lines if line.startswith('CODEGEN_ARTIFACTS ')]
    if len(rows)!=1 or lines.count('ACTUAL_AB_CODEGEN_PASS')!=1:
        raise ValueError('Incomplete codegen artifact response')
    out=folder/'artifacts';out.mkdir(exist_ok=False)
    seen=set()
    for row in rows[0]:
        name=row['path']
        if Path(name).name!=name or name in seen:raise ValueError('Invalid artifact name')
        seen.add(name);data=base64.b64decode(row['content'],validate=True)
        if hashlib.sha256(data).hexdigest()!=row['sha256']:raise ValueError('Artifact transport hash differs')
        (out/name).write_bytes(data)
    if 'extraction-receipt.json' not in seen:raise ValueError('Missing actual-ELF extraction receipt')
    print(json.dumps(dict(artifacts=len(seen),folder=str(out))))
sys.exit(rc)
