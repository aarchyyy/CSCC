#!/usr/bin/env python3
"""Isolated kernel experiments; unchanged new-account reference and formal source."""
import argparse, base64, datetime, hashlib, json, os, re, shlex, subprocess, sys, uuid, zlib
from pathlib import Path

ROUND = Path(__file__).resolve().parents[1]
P2 = ROUND.parents[1]
sys.path.insert(0, str(P2/'tools/new-account'))
from p2_new_common import local_manifest, ssh_sync, container_command, parse_public_log, REMOTE_LIBRARY
RUNNER = P2/'tools/new-account/dcu-run-new'
REMOTE = '/root/private_data/p2-workspace-20261008/experiments/'+ROUND.name
PREFIX = '/opt/dtk-25.04/.hyhal'

def sha(data): return hashlib.sha256(data).hexdigest()
def frozen(path):
    path = Path(path).resolve()
    if path.parent not in (ROUND/'control', ROUND/'candidates', ROUND/'validation') or not path.is_file():
        raise ValueError('Input must be an ordinary file within this isolated round')
    data = path.read_bytes()
    if len(data)>200000 or b'PRIVATE KEY-----' in data: raise ValueError('Unsafe input')
    return dict(name=path.name, sha256=sha(data), content=base64.b64encode(data).decode())

def remote_call(label, command):
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:8]
    folder=ROUND/'logs'/(stamp+'-'+label)
    folder.mkdir(exist_ok=False)
    (folder/'command.sh').write_text(command+'\n')
    if len(command)>40000:
        parts=shlex.split(command)
        if parts[:2]!=['python3','-c'] or len(parts)!=3: raise ValueError('Large payload must be a Python script')
        packed=base64.b64encode(zlib.compress(parts[2].encode(),9)).decode()
        shell_script='import base64,zlib; exec(zlib.decompress(base64.b64decode('+repr(packed)+')).decode())'
        command='python3 -c '+shlex.quote(shell_script)
    (folder/'command.json').write_text(json.dumps(dict(runner=str(RUNNER),command=command),indent=2)+'\n')
    with (folder/'run.log').open('wb') as log:
        p=subprocess.Popen([str(RUNNER),command],stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        for chunk in iter(lambda:p.stdout.read1(65536),b''):
            log.write(chunk); log.flush()
        rc=p.wait()
    (folder/'exit-code.txt').write_text(str(rc)+'\n')
    print(json.dumps(dict(label=label,exit_code=rc,log=str(folder/'run.log'))),flush=True)
    return rc,folder

def official(source,iters):
    entry=frozen(source); manifest,ms=local_manifest()
    inspect=ssh_sync(dict(action='inspect',source_sha256=entry['sha256']))
    if inspect['reference_manifest_sha256']!=ms: raise ValueError('Reference mismatch')
    upload=ssh_sync(dict(action='upload',source_sha256=entry['sha256'],manifest_sha256=ms,content_base64=entry['content']))
    if upload['source_sha256']!=entry['sha256'] or upload['reference_manifest_sha256']!=ms: raise ValueError('Upload mismatch')
    rid=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:12]
    payload=dict(run_id=rid,baseline=False,iters=iters,source_sha256=entry['sha256'],manifest_sha256=ms)
    cmd='export CMAKE_PREFIX_PATH='+shlex.quote(PREFIX)+'; '+container_command(payload)
    rc,folder=remote_call('official-'+Path(source).stem,cmd)
    summary=parse_public_log((folder/'run.log').read_text(errors='replace'),rc)
    summary.update(payload)
    (folder/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary,ensure_ascii=False),flush=True)
    return 0 if summary['success'] else 1

REMOTE_SETUP=REMOTE_LIBRARY+r'''
import fcntl, shutil, subprocess
root=Path('/root/private_data/p2-workspace-20261008')
lock=os.open(root/'.p2-test.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
_,ms=validate_workspace(root)
if ms!=payload['manifest_sha256']: raise RuntimeError('Reference mismatch')
experiment=Path(payload['remote'])
if experiment.is_symlink() or experiment.resolve()!=experiment: raise RuntimeError('Unsafe experiment')
experiment.mkdir(parents=True,exist_ok=True)
env=dict(os.environ,CMAKE_PREFIX_PATH='/opt/dtk-25.04/.hyhal')
def put(path,entry):
    data=base64.b64decode(entry['content'],validate=True)
    if digest(data)!=entry['sha256']: raise RuntimeError('Payload hash mismatch')
    if path.exists():
        if path.is_symlink() or digest(path.read_bytes())!=entry['sha256']: raise RuntimeError('Existing file differs '+str(path))
    else:
        with path.open('xb') as f: f.write(data)
def run(args,cwd=None):
    print('COMMAND '+json.dumps(args),flush=True)
    subprocess.run(args,cwd=cwd,env=env,check=True)
'''

def prepare(sources):
    _,ms=local_manifest()
    entries=[]
    for src in sources:
        entry=frozen(src); entry['version']='current_control' if Path(src).parent.name=='control' else Path(src).stem
        if not re.fullmatch('[a-zA-Z0-9_]+',entry['version']): raise ValueError('Invalid version')
        entries.append(entry)
    validator=frozen(ROUND/'validation/precision_bench.hip')
    payload=dict(remote=REMOTE,manifest_sha256=ms,entries=entries,validator=validator)
    script=REMOTE_SETUP+r'''
for entry in payload['entries']:
    v=experiment/'versions'/entry['version']; code=v/'code'
    code.mkdir(parents=True,exist_ok=True)
    put(code/'solution_template.hip',entry)
    for name in ['CMakeLists.txt','ns_spmm.h','test_spmm.hip','run_all.sh']:
        original=root/'reference/测试代码'/name
        data=original.read_bytes(); target=code/name
        if target.exists():
            if target.is_symlink() or target.read_bytes()!=data: raise RuntimeError('Official copy mismatch')
        else:
            with target.open('xb') as f: f.write(data)
    link=v/'数据集'
    if not link.exists(): link.symlink_to(root/'reference/数据集',target_is_directory=True)
    run(['cmake','-S',str(code),'-B',str(v/'build')])
    run(['cmake','--build',str(v/'build'),'-j2'])
    wrapper=v/'precision-src'; wrapper.mkdir(exist_ok=True)
    put(wrapper/'precision_bench.hip',payload['validator'])
    for name in ['solution_template.hip','ns_spmm.h','test_spmm.hip']:
        target=wrapper/name
        if not target.exists(): target.symlink_to(code/name)
    cm=(code/'CMakeLists.txt').read_text().replace('test_spmm','precision_bench')
    target=wrapper/'CMakeLists.txt'
    if target.exists() and target.read_text()!=cm: raise RuntimeError('Wrapper config differs')
    if not target.exists(): target.write_text(cm)
    run(['cmake','-S',str(wrapper),'-B',str(v/'precision-build')])
    run(['cmake','--build',str(v/'precision-build'),'-j2'])
    receipt=dict(version=entry['version'],source_sha256=entry['sha256'],precision_sha256=digest((v/'precision-build/precision_bench').read_bytes()),official_sha256=digest((v/'build/test_spmm').read_bytes()))
    (v/'build-receipt.json').write_text(json.dumps(receipt,indent=2))
    print('BUILD_RECEIPT '+json.dumps(receipt),flush=True)
_,after=validate_workspace(root)
if after!=ms: raise RuntimeError('Reference changed')
print('PREPARE_PASS',flush=True)
'''
    cmd='python3 -c '+shlex.quote(script+'\npayload = '+repr(payload))
    # payload must be assigned before setup executes.
    cmd='python3 -c '+shlex.quote('payload = '+repr(payload)+'\n'+script)
    return remote_call('prepare',cmd)[0]

def screen(versions,iters,rounds):
    _,ms=local_manifest()
    payload=dict(remote=REMOTE,manifest_sha256=ms,versions=versions,iters=iters,rounds=rounds)
    script=REMOTE_SETUP+r'''
datasets=sorted((root/'reference/数据集').glob('*.bin'))
for version in payload['versions']:
    v=experiment/'versions'/version
    receipt=json.loads((v/'build-receipt.json').read_text())
    if digest((v/'code/solution_template.hip').read_bytes())!=receipt['source_sha256']: raise RuntimeError('Source changed')
    if digest((v/'precision-build/precision_bench').read_bytes())!=receipt['precision_sha256']: raise RuntimeError('Binary changed')
    print('GATE_VERSION '+json.dumps(receipt),flush=True)
    exe=str(v/'build/test_spmm')
    run([exe,'--correctness-only'])
    for data in datasets+sorted((root/'reference/数据集/dynamic').glob('*.bin')): run([exe,'--correctness-only',str(data)])
for r in range(payload['rounds']):
    versions=payload['versions'] if r%2==0 else list(reversed(payload['versions']))
    for version in versions:
        print('TIMING_VERSION '+json.dumps(dict(round=r,version=version)),flush=True)
        run([str(experiment/'versions'/version/'precision-build/precision_bench'),str(payload['iters'])]+[str(p) for p in datasets])
_,after=validate_workspace(root)
if after!=ms: raise RuntimeError('Reference changed')
print('SCREEN_PASS',flush=True)
'''
    rc,folder=remote_call('screen','python3 -c '+shlex.quote('payload = '+repr(payload)+'\n'+script))
    return rc

def suite(version):
    _,ms=local_manifest(); val=frozen(ROUND/'validation/stage3_validate.hip')
    payload=dict(remote=REMOTE,manifest_sha256=ms,version=version,validator=val)
    script=REMOTE_SETUP+r'''
v=experiment/'versions'/payload['version']; code=v/'code'; wrapper=v/'suite-src'
wrapper.mkdir(exist_ok=True)
put(wrapper/'stage3_validate.hip',payload['validator'])
for name in ['solution_template.hip','ns_spmm.h']:
    target=wrapper/name
    if not target.exists(): target.symlink_to(code/name)
cm=(code/'CMakeLists.txt').read_text().replace('test_spmm','stage3_validate')
target=wrapper/'CMakeLists.txt'
if target.exists() and target.read_text()!=cm: raise RuntimeError('Wrapper config differs')
if not target.exists(): target.write_text(cm)
run(['cmake','-S',str(wrapper),'-B',str(v/'suite-build')])
run(['cmake','--build',str(v/'suite-build'),'-j2'])
run(['timeout','240',str(v/'suite-build/stage3_validate')])
_,after=validate_workspace(root)
if after!=ms: raise RuntimeError('Reference changed')
print('SUITE_PASS',flush=True)
'''
    return remote_call('suite-'+version,'python3 -c '+shlex.quote('payload = '+repr(payload)+'\n'+script))[0]

def main():
    p=argparse.ArgumentParser(); sub=p.add_subparsers(dest='mode',required=True)
    o=sub.add_parser('official'); o.add_argument('--source',required=True); o.add_argument('--iters',type=int,default=200)
    b=sub.add_parser('prepare'); b.add_argument('sources',nargs='+')
    s=sub.add_parser('screen'); s.add_argument('versions',nargs='+'); s.add_argument('--iters',type=int,default=200); s.add_argument('--rounds',type=int,default=2)
    v=sub.add_parser('suite'); v.add_argument('version')
    a=p.parse_args()
    if a.mode=='official': return official(a.source,a.iters)
    if a.mode=='prepare': return prepare(a.sources)
    if a.mode=='screen': return screen(a.versions,a.iters,a.rounds)
    return suite(a.version)
if __name__=='__main__': sys.exit(main())
