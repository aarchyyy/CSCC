#!/usr/bin/env python3
"""Record current container/device identity; no build or benchmark execution."""
import argparse
import json
import shlex
import sys
from research_new import REMOTE, REMOTE_SETUP, local_manifest, remote_call


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--label', choices=['before', 'after'], required=True)
    args = p.parse_args()
    _, ms = local_manifest()
    payload = dict(remote=REMOTE, manifest_sha256=ms, label=args.label)
    script = REMOTE_SETUP + r'''
import datetime,socket,torch
props=torch.cuda.get_device_properties(0)
commands={}
for name,argv in [('compiler',['/opt/dtk/bin/hipcc','--version']),('driver',['hy-smi','--showdriverversion']),('device',['hy-smi'])]:
    try:
        r=subprocess.run(argv,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=30)
        commands[name]=dict(argv=argv,exit_code=r.returncode,output=r.stdout)
    except FileNotFoundError:
        commands[name]=dict(argv=argv,missing=True)
snapshot=dict(label=payload['label'],utc=str(datetime.datetime.now(datetime.timezone.utc)),
    hostname=socket.gethostname(),card=props.name,arch=props.gcnArchName,
    compute_units=props.multi_processor_count,total_memory=props.total_memory,
    torch_version=torch.__version__,hip_library=torch.version.hip,
    runtime_realpath=str(Path('/opt/dtk/hip/lib/libamdhip64.so').resolve()),commands=commands,
    protected_reference_sha256=validate_workspace(root)[1])
if snapshot['protected_reference_sha256']!=ms:raise RuntimeError('Reference changed')
print('ENVIRONMENT_SNAPSHOT '+json.dumps(snapshot),flush=True)
print('ENVIRONMENT_PASS',flush=True)
'''
    rc, folder = remote_call('environment-' + args.label,
                             'python3 -c ' + shlex.quote('payload = ' + repr(payload) + '\n' + script))
    if rc:
        return rc
    lines = (folder / 'run.log').read_text().splitlines()
    records = [json.loads(x.split(' ', 1)[1]) for x in lines if x.startswith('ENVIRONMENT_SNAPSHOT ')]
    if len(records) != 1 or lines.count('ENVIRONMENT_PASS') != 1:
        raise ValueError('Incomplete environment capture')
    (folder / 'environment.json').write_text(json.dumps(records[0], indent=2) + '\n')
    print(json.dumps(records[0]), flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
