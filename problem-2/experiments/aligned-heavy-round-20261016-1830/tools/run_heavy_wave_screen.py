#!/usr/bin/env python3
import json, subprocess, sys
from pathlib import Path
R=Path(__file__).resolve().parents[1]
def step(tool,*args,expected=0):
    argv=[sys.executable,str(R/'tools'/tool),*map(str,args)]
    print('PIPELINE_COMMAND '+json.dumps(argv),flush=True)
    rc=subprocess.run(argv).returncode
    print('PIPELINE_EXIT '+str(rc),flush=True)
    if rc!=expected: sys.exit(1)
step('research_new.py','extra','negative_aligned_ungated',R/'validation/aligned_heavy_stress.hip',expected=1)
step('research_new.py','suite','aligned_heavy_fp64_s2_wave')
step('research_new.py','extra','aligned_heavy_fp64_s2_wave',R/'validation/aligned_heavy_stress.hip')
step('qualify_new.py','build','current_control','aligned_heavy_fp64_s2_wave')
step('qualify_new.py','measure','current_control','aligned_heavy_fp64_s2_wave','--panels','public','tuning','--rounds','2','--iters','200')
print('HEAVY_WAVE_SCREEN_PASS',flush=True)
