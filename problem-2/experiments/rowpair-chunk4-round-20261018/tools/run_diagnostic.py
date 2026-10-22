#!/usr/bin/env python3
"""Isolated, new-account-only A/A and A/B timing diagnosis, never a score update.

First prepare local bundles with diagnostic/prepare_bundle.py. Build/measure
commands hold the existing global DCU lock and preserve immutable file hashes.
All measured inputs are explicitly exposed historical inputs.
"""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import shlex
import sys

from research_new import ROUND, REMOTE, REMOTE_SETUP, local_manifest, remote_call

CONTROL = 'd429c2634b07251ef19c70bd63a21531747ac7d10024f625937c112065b77acc'
CANDIDATE = '1ab0b2ce74949452a9020db1ee39549593d9823bb49b1d01fc9a6a2d392e4da6'
EXPOSED = ROUND.parent / 'midwidth-window-round-20261017'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def entry(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 250000:
        raise ValueError('Invalid diagnostic input: ' + str(path))
    data = path.read_bytes()
    return dict(sha256=sha(data), content=base64.b64encode(data).decode())


def inputs(kind):
    reference, _ = local_manifest()
    del reference
    manifest = json.loads((EXPOSED / 'data/holdout/manifest.json').read_text())
    selected = [
        ('reference/数据集/misaligned_250x130x40_d30.bin',
         '1a58d61d8fbade2f08eac028f06011e233f3c4ff75348174b06092a66f85f09e')
    ]
    for name in ['wmh23_n40_uniform.bin', 'wmh24_n127_mixed.bin']:
        c = next(c for c in manifest['cases'] if c['file'] == name)
        path = EXPOSED / 'data/holdout' / name
        if sha(path.read_bytes()) != c['sha256']:
            raise ValueError('Exposed input changed')
        selected.append(('experiments/' + EXPOSED.name + '/data/holdout/' + name, c['sha256']))
    if kind == 'ab':
        selected.extend([
            ('reference/数据集/block_1024x1024x256_d25.bin', '526e73762c66c7a8f01eac3eb0b3dfe30663c0f4714556c13f0c50fe164c73fa'),
            ('reference/数据集/longtail_1024x1024x256_d5.bin', 'ac5f096e011df7e53d60af3a0641880453723b117bbe3d93c44ba95384a268d1'),
            ('reference/数据集/uniform_1024x1024x256_d50.bin', '79b24bf242410d2e4edaa7f1e87b2f4e9756b1e5da226dc18602c0bceca65cf2'),
            ('reference/数据集/extreme_2048x2048x512_d1pct.bin',
             '543179179c727394c5f71840ff4353010acb01976a77f803f9d0197f663bbaf6'),
            ('reference/数据集/uniform_2048x2048x512_d10.bin',
             'a84236ee618ecb3de24e9d61df08c7d8d13a7ecc85a84a1b7ed6863628559c41')
        ])
    return [dict(relative=p, sha256=h) for p, h in selected]


def bundle(kind):
    folder = ROUND / 'bundles' / kind
    entry(folder / 'bundle-manifest.json')
    document = json.loads((folder / 'bundle-manifest.json').read_text())
    if document.get('schema') != 'p2_same_process_diagnostic_bundle_v1':
        raise ValueError('Unexpected diagnostic bundle schema')
    expected_b = CONTROL if kind == 'aa' else CANDIDATE
    if document['source_a']['sha256'] != CONTROL or document['source_b']['sha256'] != expected_b:
        raise ValueError('Unexpected A/A or A/B source identity')
    entries = {}
    for item in document['files']:
        name = item['path']
        if Path(name).name != name or name in entries:
            raise ValueError('Bundle path is not a filename')
        value = entry(folder / name)
        if value['sha256'] != item['sha256'] or (folder / name).stat().st_size != item['size']:
            raise ValueError('Diagnostic bundle changed: ' + name)
        entries[name] = value
    required = {'CMakeLists.txt', 'ns_spmm.h', 'test_spmm.hip', 'paired_inprocess.hip',
                'wrapper_a.hip', 'wrapper_b.hip', 'source_a.hip', 'source_b.hip'}
    if set(entries) != required:
        raise ValueError('Incomplete or unexpected diagnostic bundle inventory')
    expected_sources = {'source_a.hip': CONTROL, 'source_b.hip': expected_b,
                        'ns_spmm.h': '4408483f08a7f928b860cf7d72c9126ba8e6646aa555944fb514d5774262e51d',
                        'test_spmm.hip': '55836285e19014db9b88190a81b72cb7b712f8646610637ec6b67e330d94c965',
                        'paired_inprocess.hip': sha((ROUND / 'diagnostic/paired_inprocess.hip').read_bytes())}
    if any(entries[name]['sha256'] != expected for name, expected in expected_sources.items()):
        raise ValueError('Diagnostic actual source/reference bytes differ from their declared identities')
    entries['bundle-manifest.json'] = entry(folder / 'bundle-manifest.json')
    return entries


SCRIPT = REMOTE_SETUP + r'''
import datetime,socket
kind=payload['kind']
work=experiment/'diagnostics'/kind
if work.is_symlink() or work.resolve()!=work:raise RuntimeError('Unsafe diagnostic work directory')
code=work/'code';code.mkdir(parents=True,exist_ok=True)
if code.is_symlink() or code.resolve()!=code:raise RuntimeError('Unsafe diagnostic code directory')
for name,value in payload['bundle'].items():put(code/name,value)
paths=[]
for fixture in payload['inputs']:
    path=root/fixture['relative']
    if path.is_symlink() or not path.is_file() or digest(path.read_bytes())!=fixture['sha256']:
        raise RuntimeError('Exposed diagnostic input differs '+str(path))
    paths.append(str(path))
build=work/'build';exe=build/'paired_inprocess'
if build.is_symlink() or build.resolve()!=build:raise RuntimeError('Unsafe diagnostic build directory')
def build_identity():
    if exe.is_symlink() or not exe.is_file():raise RuntimeError('Invalid diagnostic ELF')
    flag_paths=sorted(build.rglob('flags.make'))
    if any(p.is_symlink() for p in flag_paths):raise RuntimeError('Diagnostic flags symlink')
    flags={str(p.relative_to(build)):digest(p.read_bytes()) for p in flag_paths}
    commands=build/'compile_commands.json'
    if not flags or commands.is_symlink() or not commands.is_file():raise RuntimeError('Missing diagnostic build configuration')
    return dict(binary_sha256=digest(exe.read_bytes()),flags=flags,
                compile_commands_sha256=digest(commands.read_bytes()))
def identity():
    if any((code/name).is_symlink() for name in payload['bundle']):raise RuntimeError('Diagnostic code symlink')
    files={name:digest((code/name).read_bytes()) for name in payload['bundle']}
    expected={name:value['sha256'] for name,value in payload['bundle'].items()}
    if files!=expected:raise RuntimeError('Diagnostic code changed')
    for fixture in payload['inputs']:
        if digest((root/fixture['relative']).read_bytes())!=fixture['sha256']:
            raise RuntimeError('Diagnostic input changed')
    if validate_workspace(root)[1]!=ms:raise RuntimeError('Protected files changed')
    return files
before=identity()
if payload['action']=='build':
    run(['cmake','-S',str(code),'-B',str(build),'-DCMAKE_EXPORT_COMPILE_COMMANDS=ON'])
    run(['cmake','--build',str(build),'-j2'])
    receipt=dict(kind=kind,hostname=socket.gethostname(),bundle=before,
                 **build_identity(),
                 protected_reference_sha256=ms)
    target=work/'build-receipt.json'
    if target.is_symlink():raise RuntimeError('Diagnostic receipt symlink')
    if target.exists() and json.loads(target.read_text())!=receipt:raise RuntimeError('Existing build receipt differs')
    if not target.exists():
        with target.open('x') as stream:stream.write(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
    print('DIAG_BUILD_RECEIPT '+json.dumps(receipt),flush=True)
else:
    target=work/'build-receipt.json'
    if target.is_symlink():raise RuntimeError('Diagnostic receipt symlink')
    receipt=json.loads(target.read_text())
    if receipt['kind']!=kind or receipt['protected_reference_sha256']!=ms or receipt['bundle']!=before or any(receipt[key]!=value for key,value in build_identity().items()):
        raise RuntimeError('Measured binary/bundle does not match build')
    print('DIAG_IDENTITY_BEFORE '+json.dumps(receipt),flush=True)
    modes=['same_pointer','separate_objects'] if kind=='aa' else ['separate_objects']
    for mode in modes:
      for event_mode in ['natural','queued']:
        name=mode+'-'+event_mode
        argv=['timeout','600',str(exe),mode,event_mode,'200',str(payload['rounds']),'50']+paths
        header=dict(kind=kind,name=name,argv=argv,source_a=payload['source_a'],source_b=payload['source_b'],
                    binary_sha256=receipt['binary_sha256'],exposed_inputs=payload['inputs'])
        print('DIAG_EXEC_BEGIN '+json.dumps(header),flush=True)
        result=subprocess.run(argv,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        sys.stdout.write(result.stdout.decode('utf-8',errors='strict'));sys.stdout.flush()
        print('DIAG_EXEC_END '+json.dumps(dict(name=name,exit_code=result.returncode,
              stdout_sha256=digest(result.stdout))),flush=True)
        if result.returncode:raise RuntimeError('Diagnostic subprocess failed '+str(result.returncode))
    if any(receipt[key]!=value for key,value in build_identity().items()):raise RuntimeError('Post-measure build identity changed')
if identity()!=before:raise RuntimeError('Diagnostic post-identity differs')
print('DIAGNOSTIC_ROUND_PASS',flush=True)
'''


def extract_process_logs(folder, payload):
    raw = (folder / 'run.log').read_bytes()
    current = None
    body = []
    receipts = []
    identities = [json.loads(line.split(b' ', 1)[1]) for line in raw.splitlines()
                  if line.startswith(b'DIAG_IDENTITY_BEFORE ')]
    if len(identities) != 1:
        raise ValueError('Missing or duplicate build identity')
    receipt = identities[0]
    expected_bundle = {name: value['sha256'] for name, value in payload['bundle'].items()}
    if receipt['kind'] != payload['kind'] or receipt['bundle'] != expected_bundle or receipt['protected_reference_sha256'] != payload['manifest_sha256']:
        raise ValueError('Build receipt disagrees with requested local bundle')
    modes = ['same_pointer', 'separate_objects'] if payload['kind'] == 'aa' else ['separate_objects']
    expected_names = {mode + '-' + event_mode for mode in modes for event_mode in ['natural', 'queued']}
    seen = set()
    for line in raw.splitlines(keepends=True):
        if line.startswith(b'DIAG_EXEC_BEGIN '):
            if current is not None:
                raise ValueError('Nested child process')
            current = json.loads(line.split(b' ', 1)[1]);body = []
            name = current['name']
            if name not in expected_names or name in seen:
                raise ValueError('Unplanned or duplicate diagnostic process')
            if any(current[key] != payload[key] for key in ['kind', 'source_a', 'source_b']) or current['exposed_inputs'] != payload['inputs'] or current['binary_sha256'] != receipt['binary_sha256']:
                raise ValueError('Child process source/binary/input identity differs')
            mode, event_mode = name.rsplit('-', 1)
            expected_paths = ['/root/private_data/p2-workspace-20261008/' + item['relative'] for item in payload['inputs']]
            expected_exe = payload['remote'] + '/diagnostics/' + payload['kind'] + '/build/paired_inprocess'
            if current['argv'] != ['timeout', '600', expected_exe, mode, event_mode, '200', str(payload['rounds']), '50'] + expected_paths:
                raise ValueError('Child arguments differ from requested diagnostic plan')
        elif line.startswith(b'DIAG_EXEC_END '):
            end = json.loads(line.split(b' ', 1)[1])
            if current is None or end['name'] != current['name'] or end['exit_code'] != 0:
                raise ValueError('Child process failure or identity mismatch')
            data = b''.join(body)
            if sha(data) != end['stdout_sha256']:
                raise ValueError('Child log byte hash differs')
            if data.splitlines().count(b'DIAG_ALL_PASSED') != 1 or sum(line.startswith(b'DIAG_MODE ') for line in data.splitlines()) != 1:
                raise ValueError('Child diagnostic markers are incomplete')
            path = folder / (end['name'] + '.log')
            with path.open('xb') as stream:
                stream.write(data)
            receipts.append({**current, **end, 'local_log': path.name})
            seen.add(end['name'])
            current = None;body = []
        elif current is not None:
            body.append(line)
    if current is not None or seen != expected_names or raw.splitlines().count(b'DIAGNOSTIC_ROUND_PASS') != 1:
        raise ValueError('Incomplete diagnostic subprocess inventory')
    (folder / 'child-receipts.json').write_text(json.dumps(receipts,indent=2)+'\n')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action', choices=['build','measure'])
    p.add_argument('kind', choices=['aa','ab'])
    p.add_argument('--rounds', type=int, default=6)
    a = p.parse_args()
    if not 1 <= a.rounds <= 100:
        raise ValueError('Invalid diagnostic round count')
    _, protected_sha = local_manifest()
    payload = dict(remote=REMOTE,manifest_sha256=protected_sha,action=a.action,kind=a.kind,
                   bundle=bundle(a.kind),inputs=inputs(a.kind),rounds=a.rounds,
                   source_a=CONTROL,source_b=CONTROL if a.kind=='aa' else CANDIDATE)
    rc, folder = remote_call('diagnostic-'+a.action+'-'+a.kind,
                            'python3 -c '+shlex.quote('payload = '+repr(payload)+'\n'+SCRIPT))
    if rc == 0 and a.action == 'measure':
        extract_process_logs(folder, payload)
    return rc


if __name__ == '__main__':
    sys.exit(main())
