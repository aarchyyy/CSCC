from pathlib import Path
import json, os, shutil, subprocess, tempfile
source = Path(__file__).resolve().parents[1] / '交付包' / 'run.sh'
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp); team = root / 'team'; official = root / 'official'
    (team / 'submission/kernels').mkdir(parents=True); official.mkdir()
    shutil.copy2(source, team / 'run.sh')
    (team / 'submission/submission.py').write_text('')
    (team / 'submission/kernels/build.sh').write_text('#!/bin/sh\nexit 0\n')
    (official / 'run.sh').write_text('#!/bin/bash\nprintf "%s\\n" "$@"\n')
    env = dict(os.environ, CONTEST_CODE_DIR=str(official))
    cases = [([], 0), (['--policy', 'temporary.json'], 0), (['--formal','--policy','temporary.json'], 0), (['--prepare-reference'], 2), (['--quick'], 2), (['--refresh-local-reference'], 2), (['--submission','other'], 2)]
    results=[]
    for args, expected in cases:
        p=subprocess.run(['bash', str(team/'run.sh'), *args], env=env, text=True, capture_output=True)
        if p.returncode != expected: raise AssertionError((args,p.returncode,p.stderr))
        if expected == 0:
            output=p.stdout.splitlines()
            if output.count('--formal') != 1 or '--submission' not in output: raise AssertionError((args,output))
        results.append({'args':args,'exit_code':p.returncode,'pass':True})
    print(json.dumps(results, ensure_ascii=False, indent=2))
