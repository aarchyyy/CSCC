#!/usr/bin/env python3
"""Resume only the sealed S07 screen on the existing authorized DCU.

No instance creation, package installation, final selection, holdout access or
formal-source update. run_remote retains a new outer log on each attempt.
"""
from datetime import datetime, timezone
from pathlib import Path
import argparse
import json
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
REMOTE_ROOT = '/root/private_data/cscc-p2-frontier-round-20261004-052536'
ARCHIVES = {
    'cscc-p2-frontier-stage-s07.tar.gz': 'f95bfb06d976f7d3931090285275bf9cc5922bbf07049d46cea27b43bc597f22',
    'cscc-p2-frontier-diagnostic-lds-v2.tar.gz': '3035492cc5194ca09c19b13648a480f9de9b121e07a29e771713a693effe1c8b',
    'cscc-p2-frontier-stage-s07-tools-v2.tar.gz': 'b01d3e75243e3756b89d7c70fa16df8118ed43c5900c6db5b2655b94ff97cae4',
}
VERSIONS = [
    'current_control', 'sharedB_half16_min64_full', 'sharedB_p8_min64_full',
    'composite_half16_stage8', 'composite_p8shared_stage8', 'vector4_dynamicLDS8k',
]


def command():
    proof = json.dumps(ARCHIVES, sort_keys=True)
    lines = [
        'set -euo pipefail',
        'cd ' + REMOTE_ROOT,
        # Refuse a rerun of a partially/completely executed cohort. Existing
        # failed outer attempts with no GPU tasks do not create this triplet.
        'test ! -e logs/current_control-s07-original-configure.command.json',
        "python3 - <<'PY'",
        'from pathlib import Path',
        'import hashlib,json,tarfile',
        'archives = json.loads(' + repr(proof) + ')',
        'for name, expected in archives.items():',
        '    path = Path("/root/private_data") / name',
        '    assert path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == expected, name',
        '    with tarfile.open(path, "r:gz") as archive:',
        '        for member in archive.getmembers():',
        '            p = Path(member.name)',
        '            assert not p.is_absolute() and ".." not in p.parts, member.name',
        '            assert member.isfile() and not p.name.startswith("._"), member.name',
        'print("S07_UPLOAD_SHA_AND_MEMBERS_VERIFIED")',
        'PY',
    ]
    lines.extend('tar -xzf /root/private_data/' + name for name in ARCHIVES)
    lines.extend([
        'rocm-smi',
        'ps -eo pid,etime,comm',
        'python3 tools/frontier_screen.py --label s07 ' + ' '.join(VERSIONS),
        'python3 tools/analyze_screen.py --label s07 --output-label s07 --versions ' + ' '.join(VERSIONS),
        'rocm-smi',
    ])
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--name', default='screen-s07-resume-' + datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S'))
    parser.add_argument('--print-command', action='store_true', help='display only; no SSH or GPU invocation')
    args = parser.parse_args()
    if args.print_command:
        print(command())
        return
    result = subprocess.run([sys.executable, str(ROOT / 'run_remote.py'), '--name', args.name, '--command', command()], check=False)
    raise SystemExit(result.returncode)


if __name__ == '__main__':
    main()
