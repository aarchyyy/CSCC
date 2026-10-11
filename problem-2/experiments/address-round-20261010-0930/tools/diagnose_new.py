#!/usr/bin/env python3
"""Capture narrow runtime diagnostics; makes no system changes."""
import shlex,sys
from research_new import remote_call
script=r'''
import ctypes,datetime,json,os,subprocess
print('UTC '+str(datetime.datetime.now(datetime.timezone.utc)),flush=True)
probe='import ctypes; h=ctypes.CDLL("/opt/dtk/hip/lib/libamdhip64.so"); print("init",h.hipInit(0),flush=True); print("setdevice",h.hipSetDevice(0),flush=True); p=ctypes.c_void_p(); print("malloc",h.hipMalloc(ctypes.byref(p),ctypes.c_size_t(128)),p,flush=True)'
exe='/root/private_data/p2-workspace-20261008/experiments/address-round-20261010-0930/versions/current_control/build/test_spmm'
commands=[['hostname'],['python3','-c','import torch; print(torch.cuda.get_device_properties(0))'],['python3','-c',probe],[exe,'--correctness-only'],['gdb','-batch','-ex','run','-ex','bt 12','--args',exe,'--correctness-only']]
for command in commands:
    print('DIAGNOSTIC_COMMAND '+json.dumps(command),flush=True)
    r=subprocess.run(command)
    print('DIAGNOSTIC_EXIT '+json.dumps(dict(command=command,returncode=r.returncode)),flush=True)
print('DIAGNOSTICS_CAPTURED_NO_RUNTIME_PASS',flush=True)
'''
sys.exit(remote_call('runtime-diagnostic','python3 -c '+shlex.quote(script))[0])
