python3 -c 'payload = {'"'"'remote'"'"': '"'"'/root/private_data/p2-workspace-20261008/experiments/aligned-heavy-round-20261016-1830'"'"', '"'"'manifest_sha256'"'"': '"'"'74343d6ac3667bc76b2c5d1dc6196b5a9f534a76e82a575cb7342709c3129fed'"'"', '"'"'label'"'"': '"'"'before'"'"'}

import base64, hashlib, json, os, re, sys
from pathlib import Path
def digest(data):
    return hashlib.sha256(data).hexdigest()
def safe_path(root, rel):
    p = Path(rel)
    if not rel or p.is_absolute() or '"'"'..'"'"' in p.parts or chr(92) in rel:
        raise RuntimeError('"'"'Unsafe manifest path: '"'"' + repr(rel))
    path = root / p
    if path.is_symlink() or path.resolve() != path or not path.is_file():
        raise RuntimeError('"'"'Missing or symlinked protected file: '"'"' + rel)
    return path
def validate_workspace(root):
    if not root.is_dir() or root.is_symlink() or root.resolve() != root:
        raise RuntimeError('"'"'Workspace missing or symlinked: '"'"' + str(root))
    raw = safe_path(root, '"'"'reference-manifest.json'"'"').read_bytes()
    manifest = json.loads(raw)
    entries = manifest.get('"'"'files'"'"')
    if not isinstance(entries, list) or not entries:
        raise RuntimeError('"'"'Manifest files missing.'"'"')
    seen = set()
    for entry in entries:
        rel, wanted = entry['"'"'path'"'"'], entry['"'"'sha256'"'"']
        if rel in seen or not re.fullmatch('"'"'[0-9a-f]{64}'"'"', wanted):
            raise RuntimeError('"'"'Invalid/duplicate manifest entry.'"'"')
        seen.add(rel)
        if digest(safe_path(root, rel).read_bytes()) != wanted:
            raise RuntimeError('"'"'Protected remote file changed: '"'"' + rel)
    code = ['"'"'CMakeLists.txt'"'"','"'"'ns_spmm.h'"'"','"'"'test_spmm.hip'"'"','"'"'run_all.sh'"'"']
    static = ['"'"'block_1024x1024x256_d25.bin'"'"','"'"'extreme_2048x2048x512_d1pct.bin'"'"','"'"'longtail_1024x1024x256_d5.bin'"'"','"'"'misaligned_250x130x40_d30.bin'"'"','"'"'uniform_1024x1024x256_d50.bin'"'"','"'"'uniform_2048x2048x512_d10.bin'"'"']
    required = {'"'"'reference/测试代码/'"'"' + name for name in code}
    required.update('"'"'reference/数据集/'"'"' + name for name in static)
    required.update('"'"'reference/数据集/dynamic/frame_%02d.bin'"'"' % i for i in range(8))
    required.add('"'"'baseline/solution_template.hip'"'"')
    if not required.issubset(seen):
        raise RuntimeError('"'"'Manifest does not cover official tests/data and original baseline.'"'"')
    if next(entry['"'"'sha256'"'"'] for entry in entries if entry['"'"'path'"'"'] == '"'"'baseline/solution_template.hip'"'"') != '"'"'1225879a6b0e39a132bc5516050121593565bbd75d61d593c054d1b3be53aad7'"'"':
        raise RuntimeError('"'"'Manifest baseline hash is not the original naive template.'"'"')
    return manifest, digest(raw)

import fcntl, shutil, subprocess
root=Path('"'"'/root/private_data/p2-workspace-20261008'"'"')
lock=os.open(root/'"'"'.p2-test.lock'"'"',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
_,ms=validate_workspace(root)
if ms!=payload['"'"'manifest_sha256'"'"']: raise RuntimeError('"'"'Reference mismatch'"'"')
experiment=Path(payload['"'"'remote'"'"'])
if experiment.is_symlink() or experiment.resolve()!=experiment: raise RuntimeError('"'"'Unsafe experiment'"'"')
experiment.mkdir(parents=True,exist_ok=True)
env=dict(os.environ,CMAKE_PREFIX_PATH='"'"'/opt/dtk-25.04/.hyhal'"'"')
def put(path,entry):
    data=base64.b64decode(entry['"'"'content'"'"'],validate=True)
    if digest(data)!=entry['"'"'sha256'"'"']: raise RuntimeError('"'"'Payload hash mismatch'"'"')
    if path.exists():
        if path.is_symlink() or digest(path.read_bytes())!=entry['"'"'sha256'"'"']: raise RuntimeError('"'"'Existing file differs '"'"'+str(path))
    else:
        with path.open('"'"'xb'"'"') as f: f.write(data)
def run(args,cwd=None):
    print('"'"'COMMAND '"'"'+json.dumps(args),flush=True)
    subprocess.run(args,cwd=cwd,env=env,check=True)

import datetime,socket,torch
props=torch.cuda.get_device_properties(0)
commands={}
for name,argv in [('"'"'compiler'"'"',['"'"'/opt/dtk/bin/hipcc'"'"','"'"'--version'"'"']),('"'"'driver'"'"',['"'"'hy-smi'"'"','"'"'--showdriverversion'"'"']),('"'"'device'"'"',['"'"'hy-smi'"'"'])]:
    try:
        r=subprocess.run(argv,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=30)
        commands[name]=dict(argv=argv,exit_code=r.returncode,output=r.stdout)
    except FileNotFoundError:
        commands[name]=dict(argv=argv,missing=True)
snapshot=dict(label=payload['"'"'label'"'"'],utc=str(datetime.datetime.now(datetime.timezone.utc)),
    hostname=socket.gethostname(),card=props.name,arch=props.gcnArchName,
    compute_units=props.multi_processor_count,total_memory=props.total_memory,
    torch_version=torch.__version__,hip_library=torch.version.hip,
    runtime_realpath=str(Path('"'"'/opt/dtk/hip/lib/libamdhip64.so'"'"').resolve()),commands=commands,
    protected_reference_sha256=validate_workspace(root)[1])
if snapshot['"'"'protected_reference_sha256'"'"']!=ms:raise RuntimeError('"'"'Reference changed'"'"')
print('"'"'ENVIRONMENT_SNAPSHOT '"'"'+json.dumps(snapshot),flush=True)
print('"'"'ENVIRONMENT_PASS'"'"',flush=True)
'
