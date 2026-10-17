#!/usr/bin/env python3
"""Regenerate the post-freeze research panel remotely and compare all bytes."""
import base64,hashlib,json,shlex,sys
from research_new import ROUND,REMOTE,REMOTE_SETUP,local_manifest,remote_call
_,ms=local_manifest()
raw=(ROUND/'data/holdout/manifest.json').read_bytes();manifest=json.loads(raw)
payload=dict(remote=REMOTE,manifest_sha256=ms,expected=manifest,expected_sha256=hashlib.sha256(raw).hexdigest())
script=REMOTE_SETUP+r'''
args=['python3',str(experiment/'validation/fresh_midwidth_data.py'),'--panel','holdout',
      '--out',str(experiment/'data/holdout'),'--acceptance-freeze',str(experiment/'acceptance-freeze.json')]
if (experiment/'data/holdout').exists():args.append('--verify-existing')
run(args)
path=experiment/'data/holdout/manifest.json'
if json.loads(path.read_text())!=payload['expected'] or digest(path.read_bytes())!=payload['expected_sha256']:raise RuntimeError('Local/remote manifests differ')
for e in payload['expected']['cases']:
    p=experiment/'data/holdout'/e['file']
    if p.is_symlink() or digest(p.read_bytes())!=e['sha256']:raise RuntimeError('Remote data differs '+e['file'])
if validate_workspace(root)[1]!=ms:raise RuntimeError('Reference changed')
print('FRESH_HOLDOUT_EQUALITY_PASS '+json.dumps(dict(cases=len(payload['expected']['cases']),manifest_sha256=digest(path.read_bytes()))))
'''
sys.exit(remote_call('stage-fresh-holdout','python3 -c '+shlex.quote('payload = '+repr(payload)+'\n'+script))[0])
