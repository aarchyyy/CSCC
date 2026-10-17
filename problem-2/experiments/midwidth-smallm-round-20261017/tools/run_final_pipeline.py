#!/usr/bin/env python3
import argparse,json,subprocess,sys
from pathlib import Path
R=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--build-log',type=Path,required=True);p.add_argument('--screen-log',type=Path,required=True);a=p.parse_args()
def step(relative,*args):
    cmd=[sys.executable,str(R/relative),*map(str,args)]
    print('FINAL_COMMAND '+json.dumps(cmd),flush=True)
    rc=subprocess.run(cmd).returncode;print('FINAL_EXIT '+str(rc),flush=True)
    if rc:sys.exit(rc)
step('tools/freeze_midwidth.py','--candidate','midwidth_tile256_smallm','--build-log',a.build_log,'--screen-log',a.screen_log)
step('validation/fresh_midwidth_data.py','--panel','holdout','--acceptance-freeze',R/'acceptance-freeze.json')
step('validation/fresh_midwidth_data.py','--panel','holdout','--acceptance-freeze',R/'acceptance-freeze.json','--verify-existing')
step('tools/stage_frozen_new.py')
step('tools/stage_holdout_new.py')
step('tools/qualify_final_new.py','measure','current_control','midwidth_tile256_smallm','--panels','public','holdout','--rounds','6','--iters','200','--acceptance')
step('tools/auxiliary_new.py','build')
step('tools/auxiliary_new.py','measure')
step('tools/environment_new.py','--label','after')
print('SMALLM_FINAL_PIPELINE_PASS',flush=True)
