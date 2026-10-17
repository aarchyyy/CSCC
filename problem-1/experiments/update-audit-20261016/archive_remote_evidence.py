"""Run on the remote host only after both validations have a terminal result."""
import hashlib
import json
from pathlib import Path
import tarfile

root = Path('/root/private_data/p1-update-audit-20261016-v1')
execution = json.loads((root / 'logs/execution.json').read_text())
assert execution['status'] == 'UPDATED_STANDARD_FULL_GATES_AND_THREE_FULL_EVALUATOR_PAIRS_PASS'
screen = json.loads((root / 'evidence/standard-real-batch-screen.json').read_text())
assert screen['status'] != 'RUNNING' and screen['runner_closed'] is True
assert screen['protected_postflight'] == 'PASS'
target = root.with_name(root.name + '-evidence.tar.gz')
paths = sorted(path for path in root.rglob('*')
               if not path.is_symlink() and path.is_file()
               and 'models' not in path.relative_to(root).parts
               and '__pycache__' not in path.relative_to(root).parts)
with tarfile.open(target, 'x:gz') as archive:
    for path in paths:
        archive.add(path, arcname=path.relative_to(root).as_posix(), recursive=False)
print(json.dumps(dict(archive=str(target), size=target.stat().st_size,
    sha256=hashlib.sha256(target.read_bytes()).hexdigest(), files=len(paths))))
