#!/usr/bin/env python3
"""Run a known command through the existing dcu-run connection; retain evidence."""
import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("--name", required=True)
p.add_argument("--command", required=True)
p.add_argument("--quiet", action="store_true", help="write full logs without replaying stdout")
a = p.parse_args()
root = Path(__file__).resolve().parents[1]
run = root.parent / (root / "experiments/ACTIVE_RUN").read_text().strip()
# ACTIVE_RUN stores a workspace-relative path.
if not run.exists():
    run = Path.cwd() / (root / "experiments/ACTIVE_RUN").read_text().strip()
meta = {"command": ["dcu-run", a.command], "started_utc": datetime.now(timezone.utc).isoformat()}
with (run / (a.name + ".log")).open("wb") as out:
    proc = subprocess.Popen(meta["command"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    for line in iter(proc.stdout.readline, b""):
        out.write(line)
        out.flush()
        if not a.quiet:
            sys.stdout.buffer.write(line)
            sys.stdout.buffer.flush()
    meta["exit_code"] = proc.wait()
meta["finished_utc"] = datetime.now(timezone.utc).isoformat()
(run / (a.name + ".command.json")).write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n")
if a.quiet:
    print(f"{a.name}: exit={meta['exit_code']} log={run / (a.name + '.log')}")
sys.exit(meta["exit_code"])
