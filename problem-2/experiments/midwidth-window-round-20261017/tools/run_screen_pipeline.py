#!/usr/bin/env python3
import json,subprocess,sys
from pathlib import Path
R=Path(__file__).resolve().parents[1]
def step(name,*args):
    cmd=[sys.executable,str(R/'tools'/name),*map(str,args)]
    print('SCREEN_COMMAND '+json.dumps(cmd),flush=True)
    rc=subprocess.run(cmd).returncode;print('SCREEN_EXIT '+str(rc),flush=True)
    if rc:sys.exit(rc)
step('research_new.py','official','--source',R/'control/solution_template.hip','--iters','200')
step('research_new.py','official','--source',R/'candidates/midwidth_tile256_window.hip','--iters','200')
step('research_new.py','suite','current_control')
step('research_new.py','suite','midwidth_tile256_window')
step('qualify_new.py','build','current_control','midwidth_tile256_window')
step('qualify_new.py','measure','current_control','midwidth_tile256_window','--panels','public','tuning','--rounds','2','--iters','200')
print('SMALLM_SCREEN_PIPELINE_PASS',flush=True)
