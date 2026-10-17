#!/usr/bin/env python3
import json,subprocess,sys
from pathlib import Path
R=Path(__file__).resolve().parents[1]
def step(name,*args):
    cmd=[sys.executable,str(R/'tools'/name),*args]
    print('CONTINUE_COMMAND '+json.dumps(cmd),flush=True)
    rc=subprocess.run(cmd).returncode;print('CONTINUE_EXIT '+str(rc),flush=True)
    if rc:sys.exit(rc)
step('stage_holdout_new.py')
step('qualify_final_new.py','measure','current_control','midwidth_tile256','--panels','public','holdout','--rounds','6','--iters','200','--acceptance')
step('auxiliary_new.py','build')
step('auxiliary_new.py','measure')
step('environment_new.py','--label','after')
print('FINAL_CONTINUATION_PASS',flush=True)
