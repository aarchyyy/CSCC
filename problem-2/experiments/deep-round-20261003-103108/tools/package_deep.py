#!/usr/bin/env python3
"""Create a source-only delivery; preserve all large raw evidence in the run."""
from pathlib import Path
import hashlib
import json
import zipfile

run = Path(__file__).resolve().parents[1]
project = run.parents[1]
destination = project / '交付包/ns-spmm-source-20261004-deep.zip'
required = ['RESULTS.md', 'results.json', 'selection-before-holdout.json',
            'final-artifact-manifest.json', 'promotion.json', 'RUNBOOK.md',
            'acceptance-review.md', 'independent-final-acceptance.md',
            'first-dynamic-independent.json']
for name in required:
    if not (run / name).is_file():
        raise SystemExit('Missing finalized evidence: ' + name)
if destination.exists() or destination.with_suffix('.manifest.json').exists():
    raise SystemExit('Refusing to overwrite a delivery')
allowed = {'.md', '.txt', '.py', '.sh', '.hip', '.h', '.json', '.diff'}
paths = [project / n for n in ['README.md', 'HANDOFF.md', 'DEEP_OPTIMIZATION_PROMPT.md',
         '第二题/赛题说明.md', '第二题/使用说明.txt', '第二题/数据集/generate_dataset.py',
         'experiments/DEEP_ACTIVE_RUN', 'experiments/evaluation-audit.md',
         'experiments/dataset-stats.json']]
paths += [p for p in (project / '第二题/测试代码').iterdir()
          if p.is_file() and (p.suffix in allowed or p.name == 'CMakeLists.txt')]
for name in ['control', 'best', 'candidates', 'tools', 'validation', 'scripts']:
    paths += [p for p in (run / name).rglob('*') if p.is_file() and not p.is_symlink()
              and '__pycache__' not in p.parts and (p.suffix in allowed or p.name == 'CMakeLists.txt')]
paths += [p for p in run.iterdir() if p.is_file() and p.suffix in {'.md', '.json', '.py'}]
paths += [p for p in (run / 'data').iterdir() if p.is_file() and p.suffix in {'.json', '.py'}]
paths += [run / 'numerics/manifest.json']
for name in ['final-paired/qualified-coop6', 'first-dynamic-paired/n260-first6']:
    paths += [p for p in (run / name).rglob('*') if p.is_file() and not p.is_symlink()
              and (p.suffix == '.json' or p.name in ['plan.sha256', 'CMakeLists.txt', 'flags.make'])]
paths += list((run / 'logs').glob('*.command.json'))
paths += list((run / 'codegen-actual').glob('*/resource-summary.json'))
entries = {}
for p in sorted(set(paths)):
    if p.name.startswith('._'):
        continue
    if not p.is_file():
        raise SystemExit('Missing source: ' + str(p))
    if p.is_symlink() or p.resolve().is_relative_to(project) is False:
        raise SystemExit('Unexpected source path: ' + str(p))
    if p.suffix not in allowed and p.name not in ['CMakeLists.txt', 'DEEP_ACTIVE_RUN', 'plan.sha256', 'flags.make']:
        raise SystemExit('Unexpected source type: ' + str(p))
    entries[str(p.relative_to(project.parent))] = hashlib.sha256(p.read_bytes()).hexdigest()
destination.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(destination, 'x', zipfile.ZIP_DEFLATED) as archive:
    for name in entries:
        archive.write(project.parent / name, name)
with zipfile.ZipFile(destination) as archive:
    if archive.testzip() is not None:
        raise SystemExit('ZIP integrity failure')
    for name, sha in entries.items():
        if hashlib.sha256(archive.read(name)).hexdigest() != sha:
            raise SystemExit('Archive SHA mismatch: ' + name)
manifest = {'file': str(destination.relative_to(project)),
            'sha256': hashlib.sha256(destination.read_bytes()).hexdigest(),
            'bytes': destination.stat().st_size, 'file_count': len(entries),
            'excluded': ['bin datasets', 'ELF executables/code objects', 'raw profiler/benchmark logs',
                         'credentials', 'build directories'], 'entries': entries}
destination.with_suffix('.manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({k: v for k, v in manifest.items() if k != 'entries'}, ensure_ascii=False, indent=2))
