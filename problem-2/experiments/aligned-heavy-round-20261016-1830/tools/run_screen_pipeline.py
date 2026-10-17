#!/usr/bin/env python3
"""Serialize build/correctness/matched screens; every remote call has raw logs."""
import json, subprocess, sys
from pathlib import Path
ROUND=Path(__file__).resolve().parents[1]
tools=ROUND/'tools'
def step(tool,*args):
    command=[sys.executable,str(tools/tool),*map(str,args)]
    print('PIPELINE_COMMAND '+json.dumps(command),flush=True)
    result=subprocess.run(command)
    print('PIPELINE_EXIT '+str(result.returncode),flush=True)
    if result.returncode: sys.exit(result.returncode)
step('research_new.py','suite','current_control')
step('research_new.py','suite','midwidth_tile256')
step('qualify_new.py','build','current_control','midwidth_tile256')
step('qualify_new.py','measure','current_control','midwidth_tile256',
     '--panels','public','tuning','--rounds','2','--iters','200')
step('research_new.py','suite','aligned_heavy_fp64_s4')
step('research_new.py','extra','aligned_heavy_fp64_s4',
     ROUND/'validation/aligned_heavy_stress.hip')
step('qualify_new.py','build','current_control','aligned_heavy_fp64_s4')
step('qualify_new.py','measure','current_control','aligned_heavy_fp64_s4',
     '--panels','public','tuning','--rounds','2','--iters','200')
print('SCREEN_PIPELINE_PASS',flush=True)
