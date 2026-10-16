#!/usr/bin/env python3
"""Pass only when HIP allocation/free really succeed; capture exit otherwise."""
import shlex,sys
from research_new import REMOTE,REMOTE_SETUP,local_manifest,remote_call
_,ms=local_manifest()
payload=dict(remote=REMOTE,manifest_sha256=ms)
script=REMOTE_SETUP+r'''
probe=r"""
import ctypes,json,sys
h=ctypes.CDLL('/opt/dtk/hip/lib/libamdhip64.so')
h.hipMalloc.argtypes=[ctypes.POINTER(ctypes.c_void_p),ctypes.c_size_t]
h.hipMalloc.restype=ctypes.c_int
h.hipFree.argtypes=[ctypes.c_void_p];h.hipFree.restype=ctypes.c_int
for name,arg in [('hipInit',0),('hipSetDevice',0)]:
    rc=getattr(h,name)(arg);print('RUNTIME_API '+json.dumps(dict(api=name,status=rc)),flush=True)
    if rc:sys.exit(1)
p=ctypes.c_void_p()
rc=h.hipMalloc(ctypes.byref(p),ctypes.c_size_t(128))
print('RUNTIME_API '+json.dumps(dict(api='hipMalloc128',status=rc,allocated=bool(p.value))),flush=True)
if rc or not p.value:sys.exit(1)
rc=h.hipFree(p);print('RUNTIME_API '+json.dumps(dict(api='hipFree',status=rc)),flush=True)
if rc:sys.exit(1)
print('HIP_ALLOCATION_FREE_PASS',flush=True)
"""
run(['hostname'])
result=subprocess.run(['python3','-c',probe],env=env)
print('RUNTIME_PROCESS_EXIT '+str(result.returncode),flush=True)
if validate_workspace(root)[1]!=ms:raise RuntimeError('Reference changed')
if result.returncode:raise RuntimeError('HIP runtime allocation gate failed; do not time kernels')
print('RUNTIME_GATE_PASS',flush=True)
'''
sys.exit(remote_call('runtime-gate','python3 -c '+shlex.quote('payload = '+repr(payload)+'\n'+script))[0])
