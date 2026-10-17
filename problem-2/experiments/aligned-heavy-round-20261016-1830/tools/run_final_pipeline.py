#!/usr/bin/env python3
"""Single serialized continuation of the reviewed midwidth experiment."""
import json,subprocess,sys
from pathlib import Path
R=Path(__file__).resolve().parents[1]
def step(tool,*args):
    path=R/tool
    command=[sys.executable,str(path),*map(str,args)]
    print('FINAL_PIPELINE_COMMAND '+json.dumps(command),flush=True)
    rc=subprocess.run(command).returncode
    print('FINAL_PIPELINE_EXIT '+str(rc),flush=True)
    if rc:sys.exit(rc)
step('tools/research_new.py','prepare',R/'control/solution_template.hip',R/'candidates/midwidth_tile256.hip')
step('tools/research_new.py','suite','current_control')
step('tools/research_new.py','suite','midwidth_tile256')
step('tools/qualify_final_new.py','build','current_control','midwidth_tile256')
step('tools/freeze_midwidth.py','--build-log',R/'logs/20261016T104019Z-452691dc-matched-build/run.log',
     '--screen-log',R/'logs/20261016T104050Z-a55fa5f9-qualification/run.log')
step('validation/fresh_midwidth_data.py','--panel','holdout','--acceptance-freeze',R/'acceptance-freeze.json')
step('validation/fresh_midwidth_data.py','--panel','holdout','--acceptance-freeze',R/'acceptance-freeze.json','--verify-existing')
step('tools/stage_exposed_new.py')
step('tools/stage_frozen_new.py')
step('tools/stage_holdout_new.py')
step('tools/qualify_final_new.py','measure','current_control','midwidth_tile256','--panels','public','holdout','--rounds','6','--iters','200','--acceptance')
step('tools/auxiliary_new.py','build')
step('tools/auxiliary_new.py','measure')
step('tools/environment_new.py','--label','after')
print('FINAL_PIPELINE_PASS',flush=True)
