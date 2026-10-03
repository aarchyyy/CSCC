#!/usr/bin/env python3
"""Use the existing DCU connection and retain isolated, immutable run evidence."""
import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument('--name', required=True)
p.add_argument('--command', required=True)
a = p.parse_args()
out = Path(__file__).resolve().parent / 'logs'
out.mkdir(parents=True, exist_ok=True)
if not a.name or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_' for c in a.name):
    p.error('name must contain only letters, numbers, dash, or underscore')
log = out / (a.name + '.log')
meta_path = out / (a.name + '.command.json')
if log.exists() or meta_path.exists():
    p.error('refusing to overwrite evidence; choose a new name')
meta = {'command': ['dcu-run', a.command], 'started_utc': datetime.now(timezone.utc).isoformat()}
with log.open('xb') as f:
    proc = subprocess.Popen(meta['command'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    for chunk in iter(proc.stdout.readline, b''):
        f.write(chunk)
        f.flush()
    meta['exit_code'] = proc.wait()
meta['finished_utc'] = datetime.now(timezone.utc).isoformat()
meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + '\n')
print(f"{a.name}: exit={meta['exit_code']} log={log}")
sys.exit(meta['exit_code'])
