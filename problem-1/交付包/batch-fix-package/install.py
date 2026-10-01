#!/usr/bin/env python3
"""Install into a new sibling submission directory; never overwrite user files."""
import argparse
import hashlib
import json
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--code-root', required=True)
    parser.add_argument('--verify', action='store_true', help='run DCU checks after installation')
    args = parser.parse_args()
    source = Path(__file__).resolve().parent
    root = Path(args.code_root).resolve()
    required = ('check_env.py', 'baseline/baseline.py', 'eval/evaluate.py',
                'eval/metrics.py', 'data/dataset_A_correctness.jsonl',
                'data/dataset_A_reference.json')
    missing = [name for name in required if not (root / name).is_file()]
    if missing:
        raise SystemExit('Not a complete existing code/ directory (no files changed): ' + ', '.join(missing))
    manifest = json.loads((source / 'SHA256.json').read_text())
    names = ('submission.py', 'verify_submission.py', 'verify_remote.sh')
    if set(manifest) != set(names):
        raise SystemExit('Invalid package manifest')
    for name in names:
        content = (source / 'submission' / name).read_bytes()
        if hashlib.sha256(content).hexdigest() != manifest[name]:
            raise SystemExit('Checksum mismatch: ' + name)
    destination = Path(tempfile.mkdtemp(prefix='submission_batch_fixed_', dir=root))
    for name in names:
        shutil.copy2(source / 'submission' / name, destination / name)
    shutil.copy2(source / 'SHA256.json', destination / 'SHA256.json')
    print('Installed: ' + str(destination), flush=True)
    print('Original submission, baseline, data and reference were preserved.', flush=True)
    script = destination / 'verify_remote.sh'
    print('Verify: bash ' + shlex.quote(str(script)), flush=True)
    print('Full evaluation (after verification passes): cd ' + shlex.quote(str(root))
          + ' && bash run.sh --submission ' + shlex.quote(str(destination)), flush=True)
    if args.verify:
        return subprocess.run(['bash', str(script)], cwd=root).returncode
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
