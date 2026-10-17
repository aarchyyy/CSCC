"""Final local preservation, delivery and link checks; no model execution."""
import hashlib
import json
from pathlib import Path
import re
import zipfile

here = Path(__file__).resolve().parent
workspace = here.parents[3]
delivery = here / 'delivery-standard-rope-20261017'
checks = []

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def require(condition, name):
    checks.append(dict(name=name, passed=bool(condition)))
    assert condition, name

production = json.loads((here / 'production-before.json').read_text())
for directory in (workspace / 'CSCC/problem-1/submission', workspace / '第一小题/submission', here / 'frozen'):
    for name, digest in production.items():
        require(sha(directory / name) == digest, 'original preserved: ' + str(directory / name))

source = json.loads((here / 'diff-audit/source-manifest.json').read_text())
for row in source['files']:
    require(sha(workspace / 'CSCC/第一题更新文件' / row['updated']) == row['new_sha256'],
            'updated official file preserved: ' + row['updated'])
    require(sha(workspace / row['old']) == row['old_sha256'], 'old official file preserved: ' + row['old'])

fetched = json.loads((here / 'fetched-file-manifest.json').read_text())
for relative, digest in fetched['files'].items():
    require(sha(here / 'remote-evidence' / relative) == digest, 'fetched unchanged: ' + relative)

manifest = json.loads((delivery / 'delivery-manifest.json').read_text())
for relative, digest in manifest['files'].items():
    require(sha(delivery / relative) == digest, 'delivery unchanged: ' + relative)
require(manifest['production_installed'] is False and manifest['screen_review']['valid'] is True
        and manifest['screen_review']['promising'] is False, 'delivery disposition')
package = delivery / 'candidate/submission'
files = json.loads((package / 'source-manifest.json').read_text())['files']
require(len(files) == 7, 'complete seven-file source manifest')
for name, digest in files.items():
    require(sha(package / name) == sha(here / 'remote-evidence/adapted' / name) == digest,
            'packaged bytes equal tested bytes: ' + name)
with zipfile.ZipFile(delivery / 'standard-rope-candidate-20261017.zip') as archive:
    require(len(archive.namelist()) == 10, 'ZIP has exactly seven source and three documentation files')
    for name in archive.namelist():
        require(archive.read(name) == (delivery / 'candidate' / name).read_bytes(), 'ZIP bytes: ' + name)

documents = {here / 'README.md': (here / 'README.md').read_text()}
for path in delivery.rglob('*.md'):
    documents[path] = path.read_text()
for relative in ('CSCC/problem-1/README.md', 'CSCC/problem-1/HANDOFF.md', '第一小题/HANDOFF.md'):
    path = workspace / relative
    text = path.read_text()
    # Prior historical links are outside this update's scope.
    documents[path] = text.split('## 历史：')[0].split('## 2026-10-11：')[0]
for path, text in documents.items():
    for match in re.finditer(r'\[[^\]]+\]\((?:<([^>]+)>|([^\s)]+))\)', text):
        target = match[1] or match[2]
        if not target.startswith(('https://', 'http://', '#')):
            require((path.parent / target.split('#')[0]).exists(), 'document link: ' + str(path) + ' -> ' + target)

result = dict(status='PASS_FINAL_LOCAL_PRESERVATION_AND_DELIVERY_QA', checks=checks,
              check_count=len(checks), remote_original_model_scope='Remote pre/postflight attestations, locally bound by independent audit',
              candidate_production_installed=False)
(here / 'final-local-qa.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({key: value for key, value in result.items() if key != 'checks'}, ensure_ascii=False))
