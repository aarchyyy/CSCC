#!/usr/bin/env python3
"""Real HIP allocation gate, isolated logs, existing account only."""
import shlex
import sys
from research_new import REMOTE, REMOTE_SETUP, local_manifest, remote_call

_, manifest_sha = local_manifest()
payload = dict(remote=REMOTE, manifest_sha256=manifest_sha)
script = REMOTE_SETUP + r'''
import ctypes,socket
lib=ctypes.CDLL('/opt/dtk/hip/lib/libamdhip64.so')
lib.hipInit.argtypes=[ctypes.c_uint]
lib.hipSetDevice.argtypes=[ctypes.c_int]
lib.hipMalloc.argtypes=[ctypes.POINTER(ctypes.c_void_p),ctypes.c_size_t]
lib.hipFree.argtypes=[ctypes.c_void_p]
p=ctypes.c_void_p()
codes=[lib.hipInit(0),lib.hipSetDevice(0)]
if codes!=[0,0]:raise RuntimeError('HIP init/setdevice failed '+repr(codes))
codes.append(lib.hipMalloc(ctypes.byref(p),128))
if codes!=[0,0,0] or not p.value:raise RuntimeError('HIP allocation failed '+repr(codes))
codes.append(lib.hipFree(p))
if codes!=[0,0,0,0]:raise RuntimeError('HIP free failed '+repr(codes))
telemetry={}
for name in ['/sys/fs/cgroup/cpu.stat','/sys/fs/cgroup/cpu.max',
             '/sys/fs/cgroup/cpu/cpu.stat','/sys/fs/cgroup/cpu/cpu.cfs_quota_us',
             '/sys/fs/cgroup/cpu/cpu.cfs_period_us','/proc/self/cgroup','/proc/loadavg']:
    try:telemetry[name]=Path(name).read_text()
    except OSError as e:telemetry[name]=str(e)
if validate_workspace(root)[1]!=ms:raise RuntimeError('Protected reference changed')
print('RUNTIME_GATE '+json.dumps(dict(hostname=socket.gethostname(),codes=codes,
      runtime_realpath=str(Path('/opt/dtk/hip/lib/libamdhip64.so').resolve()),cpu=telemetry)),flush=True)
print('RUNTIME_PASS',flush=True)
'''
sys.exit(remote_call('runtime-gate','python3 -c '+shlex.quote('payload = '+repr(payload)+'\n'+script))[0])
