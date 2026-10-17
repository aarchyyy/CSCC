"""Verify the transferred archive and extract regular relative files only."""
import hashlib
import json
from pathlib import Path
import tarfile

here = Path(__file__).resolve().parent
metadata = json.loads((here / 'evidence-transfer.json').read_text())
archive = here / 'remote-evidence.tar.gz'
assert archive.stat().st_size == metadata['size']
assert hashlib.sha256(archive.read_bytes()).hexdigest() == metadata['sha256']
target = here / 'remote-evidence'
assert not target.exists()
with tarfile.open(archive, 'r:gz') as source:
    members = source.getmembers()
    assert len(members) == metadata['files']
    names = set()
    for member in members:
        path = Path(member.name)
        assert member.isfile() and not path.is_absolute()
        assert '..' not in path.parts and member.name not in names
        names.add(member.name)
    target.mkdir()
    files = {}
    for member in members:
        path = target / member.name
        path.parent.mkdir(parents=True, exist_ok=True)
        body = source.extractfile(member).read()
        with path.open('xb') as handle:
            handle.write(body)
        files[member.name] = hashlib.sha256(body).hexdigest()
(here / 'fetched-file-manifest.json').write_text(json.dumps(dict(
    archive_sha256=metadata['sha256'], files=files), indent=2) + '\n')
print(json.dumps(dict(status='ARCHIVE_SHA_AND_REGULAR_MEMBERS_VERIFIED', files=len(files),
    archive_sha256=metadata['sha256'], root=str(target))))
