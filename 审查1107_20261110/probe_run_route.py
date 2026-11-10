"""Execute an unmodified copy of submitted run.sh against inert evaluator fixture."""
import json,os
from pathlib import Path
import shutil,subprocess,tempfile
source=Path('CSCC/1107最终交付包/261107最终P1交付包/run.sh').resolve()
with tempfile.TemporaryDirectory(prefix='p1-run-route-audit-') as td:
 root=Path(td);team=root/'team';official=root/'official';team.mkdir();official.mkdir()
 (team/'submission').mkdir();(team/'submission/submission.py').write_text('# inert fixture\n')
 shutil.copy2(source,team/'run.sh')
 (official/'run.sh').write_text('#!/usr/bin/env bash\nprintf \'%s\\n\' "$@"\n')
 env=os.environ.copy();env['CONTEST_CODE_DIR']=str(official)
 rows=[]
 for args in ([],['--policy','config/practice_policy.json'],['--prepare-reference']):
  result=subprocess.run(['bash',str(team/'run.sh'),*args],env=env,capture_output=True,text=True,check=False)
  rows.append(dict(user_args=args,forwarded_args=result.stdout.splitlines(),exit_code=result.returncode))
 print(json.dumps(dict(original_source=str(source),real_official_evaluator_called=False,cases=rows),ensure_ascii=False,indent=2))
