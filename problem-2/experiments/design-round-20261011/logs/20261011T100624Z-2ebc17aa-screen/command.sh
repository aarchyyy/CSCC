python3 -c 'payload = {'"'"'remote'"'"': '"'"'/root/private_data/p2-workspace-20261008/experiments/design-round-20261011'"'"', '"'"'manifest_sha256'"'"': '"'"'74343d6ac3667bc76b2c5d1dc6196b5a9f534a76e82a575cb7342709c3129fed'"'"', '"'"'versions'"'"': ['"'"'current_control'"'"', '"'"'coop_balanced_small'"'"', '"'"'wave64_scalarcsr'"'"'], '"'"'iters'"'"': 200, '"'"'rounds'"'"': 2, '"'"'panel'"'"': '"'"'public'"'"', '"'"'data_manifest'"'"': None}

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

if payload['"'"'panel'"'"']=='"'"'public'"'"':
    datasets=sorted((root/'"'"'reference/数据集'"'"').glob('"'"'*.bin'"'"'))
else:
    panel_dir=experiment/'"'"'data'"'"'/payload['"'"'panel'"'"']; datasets=[]
    for entry in payload['"'"'data_manifest'"'"']['"'"'cases'"'"']:
        path=panel_dir/entry['"'"'file'"'"']
        if path.is_symlink() or digest(path.read_bytes())!=entry['"'"'sha256'"'"']: raise RuntimeError('"'"'Fixture changed'"'"')
        datasets.append(path)
print('"'"'SCREEN_PLAN '"'"'+json.dumps(dict(versions=payload['"'"'versions'"'"'],iters=payload['"'"'iters'"'"'],rounds=payload['"'"'rounds'"'"'],panel=payload['"'"'panel'"'"'],cases=[p.name for p in datasets])),flush=True)
for version in payload['"'"'versions'"'"']:
    v=experiment/'"'"'versions'"'"'/version
    receipt=json.loads((v/'"'"'build-receipt.json'"'"').read_text())
    if digest((v/'"'"'code/solution_template.hip'"'"').read_bytes())!=receipt['"'"'source_sha256'"'"']: raise RuntimeError('"'"'Source changed'"'"')
    if digest((v/'"'"'precision-build/precision_bench'"'"').read_bytes())!=receipt['"'"'precision_sha256'"'"']: raise RuntimeError('"'"'Binary changed'"'"')
    if digest((v/'"'"'build/test_spmm'"'"').read_bytes())!=receipt['"'"'official_sha256'"'"']: raise RuntimeError('"'"'Official binary changed'"'"')
    print('"'"'GATE_VERSION '"'"'+json.dumps(receipt),flush=True)
    exe=str(v/'"'"'build/test_spmm'"'"')
    run([exe,'"'"'--correctness-only'"'"'])
    dynamics=sorted((root/'"'"'reference/数据集/dynamic'"'"').glob('"'"'*.bin'"'"')) if payload['"'"'panel'"'"']=='"'"'public'"'"' else []
    for data in datasets+dynamics: run([exe,'"'"'--correctness-only'"'"',str(data)])
for r in range(payload['"'"'rounds'"'"']):
    versions=payload['"'"'versions'"'"'] if r%2==0 else list(reversed(payload['"'"'versions'"'"']))
    for version in versions:
        print('"'"'TIMING_VERSION '"'"'+json.dumps(dict(round=r,version=version)),flush=True)
        run([str(experiment/'"'"'versions'"'"'/version/'"'"'precision-build/precision_bench'"'"'),str(payload['"'"'iters'"'"'])]+[str(p) for p in datasets])
_,after=validate_workspace(root)
if after!=ms: raise RuntimeError('"'"'Reference changed'"'"')
print('"'"'SCREEN_PASS'"'"',flush=True)
'
