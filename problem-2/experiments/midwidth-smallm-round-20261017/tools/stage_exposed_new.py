#!/usr/bin/env python3
"""Copy exact exposed research inputs within the authorized workspace."""
import json, shlex, sys
from research_new import ROUND, REMOTE, REMOTE_SETUP, local_manifest, remote_call

_, ms = local_manifest()
manifest = json.loads((ROUND/'data/tuning/manifest.json').read_text())
payload = dict(remote=REMOTE, manifest_sha256=ms, manifest=manifest)
script = REMOTE_SETUP + r'''
target=experiment/'data/tuning'; target.mkdir(parents=True,exist_ok=True)
old=root/'experiments/aligned-heavy-round-20261016-1830/data'
for entry in payload['manifest']['cases']:
    source=old/entry['origin_panel']/entry['origin_file']
    dest=target/entry['file']
    if source.is_symlink() or digest(source.read_bytes())!=entry['sha256']:
        raise RuntimeError('Exposed input source differs: '+str(source))
    if dest.exists():
        if dest.is_symlink() or digest(dest.read_bytes())!=entry['sha256']:
            raise RuntimeError('Existing research destination differs')
    else:
        with dest.open('xb') as f: f.write(source.read_bytes())
    if digest(dest.read_bytes())!=entry['sha256']: raise RuntimeError('Copy differs')
text=json.dumps(payload['manifest'],ensure_ascii=False,indent=2)+'\n'
m=target/'manifest.json'
if m.exists() and m.read_text()!=text: raise RuntimeError('Manifest differs')
if not m.exists(): m.write_text(text)
if validate_workspace(root)[1]!=ms: raise RuntimeError('Protected reference changed')
print('EXPOSED_INPUTS_PASS '+json.dumps(dict(count=len(payload['manifest']['cases']),
      manifest_sha256=digest(text.encode()),fresh_holdout=False)),flush=True)
'''
sys.exit(remote_call('stage-exposed','python3 -c '+shlex.quote('payload = '+repr(payload)+'\n'+script))[0])
