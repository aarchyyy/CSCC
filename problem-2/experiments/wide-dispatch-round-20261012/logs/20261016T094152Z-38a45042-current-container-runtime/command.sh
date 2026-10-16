python3 -c 'payload = {'"'"'remote'"'"': '"'"'/root/private_data/p2-workspace-20261008/experiments/wide-dispatch-round-20261012'"'"', '"'"'manifest_sha256'"'"': '"'"'74343d6ac3667bc76b2c5d1dc6196b5a9f534a76e82a575cb7342709c3129fed'"'"', '"'"'pod'"'"': {'"'"'name'"'"': '"'"'cgrp-rd5juhy3-7655ddb6f5-lrzm2'"'"', '"'"'uid'"'"': '"'"'71b188d0-c3dc-47d9-9930-c57b02b86771'"'"', '"'"'node'"'"': '"'"'10.20.1.36'"'"', '"'"'created'"'"': '"'"'2026-10-16T09:23:30Z'"'"', '"'"'containers'"'"': [{'"'"'name'"'"': '"'"'container-0'"'"', '"'"'ready'"'"': True, '"'"'restarts'"'"': 0, '"'"'state'"'"': {'"'"'running'"'"': {'"'"'startedAt'"'"': '"'"'2026-10-16T09:27:35Z'"'"'}}}]}}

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

import socket
print('"'"'CURRENT_CONTAINER_IDENTITY '"'"'+json.dumps(dict(hostname=socket.gethostname(),expected_pod=payload['"'"'pod'"'"'])),flush=True)
if socket.gethostname()!=payload['"'"'pod'"'"']['"'"'name'"'"']:raise RuntimeError('"'"'Pod changed during recovery'"'"')
probe=r"""
import ctypes,json,torch
+h=ctypes.CDLL('"'"'/opt/dtk/hip/lib/libamdhip64.so'"'"')
+h.hipMalloc.argtypes=[ctypes.POINTER(ctypes.c_void_p),ctypes.c_size_t];h.hipMalloc.restype=ctypes.c_int
+h.hipFree.argtypes=[ctypes.c_void_p];h.hipFree.restype=ctypes.c_int
+for api in ['"'"'hipInit'"'"','"'"'hipSetDevice'"'"']:
+    rc=getattr(h,api)(0);print('"'"'CURRENT_RUNTIME_API '"'"'+json.dumps(dict(api=api,status=rc)),flush=True)
+    if rc:raise SystemExit(1)
+p=ctypes.c_void_p();rc=h.hipMalloc(ctypes.byref(p),128);print('"'"'CURRENT_RUNTIME_API '"'"'+json.dumps(dict(api='"'"'hipMalloc128'"'"',status=rc,allocated=bool(p.value))),flush=True)
+if rc or not p.value:raise SystemExit(1)
+rc=h.hipFree(p);print('"'"'CURRENT_RUNTIME_API '"'"'+json.dumps(dict(api='"'"'hipFree'"'"',status=rc)),flush=True)
+if rc:raise SystemExit(1)
+props=torch.cuda.get_device_properties(0)
+print('"'"'CURRENT_DEVICE '"'"'+json.dumps(dict(name=props.name,arch=props.gcnArchName,compute_units=props.multi_processor_count,hip=torch.version.hip)),flush=True)
+print('"'"'CURRENT_HIP_ALLOCATION_FREE_PASS'"'"',flush=True)
""".replace('"'"'\n+'"'"','"'"'\n'"'"')
result=subprocess.run(['"'"'python3'"'"','"'"'-c'"'"',probe],env=env)
print('"'"'CURRENT_RUNTIME_PROCESS_EXIT '"'"'+str(result.returncode),flush=True)
if result.returncode:raise RuntimeError('"'"'New-container runtime failed; no kernel timing'"'"')
if validate_workspace(root)[1]!=ms:raise RuntimeError('"'"'Reference changed'"'"')
print('"'"'CURRENT_CONTAINER_RUNTIME_PASS'"'"',flush=True)
'
