#!/usr/bin/env python3
"""Resume one explicit stage on the existing dcu-run connection only."""
import argparse,shlex,subprocess,sys
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--stage',choices=('bootstrap','stage1','stage2'),required=True);p.add_argument('--label',required=True);a=p.parse_args()
r=Path(__file__).resolve().parent
remote='/root/private_data/'+r.name
if a.stage=='bootstrap':
 command=f'set -euo pipefail; cd {shlex.quote(remote)}; test ! -d versions; tar -xzf bootstrap.tar.gz; tar -xzf prepared-update.tar.gz; bash tools/bootstrap.sh'
else: command=f'set -euo pipefail; cd {shlex.quote(remote)}; bash tools/{a.stage}.sh'
sys.exit(subprocess.call([sys.executable,str(r/'run_remote.py'),'--name',a.label,'--command',command]))
