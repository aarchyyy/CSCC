#!/usr/bin/env python3
"""Package explicit source/evidence metadata only; reject binary artifacts."""
from pathlib import Path
import hashlib
import json
import zipfile

run = Path(__file__).resolve().parents[1]
project = run.parents[1]
destination = project / '交付包/ns-spmm-source-20261003-next-round.zip'
if destination.exists():
    raise SystemExit('Refusing to overwrite an existing source package')
paths = [project / n for n in ['README.md', 'HANDOFF.md', 'NEXT_ROUND_OPTIMIZATION_PROMPT.md',
         '第二题/赛题说明.md', '第二题/使用说明.txt', '第二题/数据集/generate_dataset.py',
         'experiments/evaluation-audit.md', 'experiments/kernel-design.md',
         'experiments/dataset-stats.json', 'experiments/NEXT_ACTIVE_RUN']]
paths += [p for p in (project / '第二题/测试代码').iterdir() if p.is_file()]
for name in ['control', 'best', 'candidates', 'tools', 'validation', 'scripts']:
    paths += [p for p in (run / name).rglob('*') if p.is_file() and '__pycache__' not in p.parts]
paths += [run / n for n in ['RUNBOOK.md', 'RESULTS.md', 'run-config.json', 'results.json',
          'source-manifest.json', 'protected-current-manifest.json', 'protection-check.json',
          'stage-manifest.json', 'final-artifact-manifest.json', 'selection-before-holdout.json', 'codegen-summary.json',
          'n40-results.json', 'n40-diagnostic-results.md', 'acceptance-review.md',
          'custom-data-freeze.json', 'custom-data-validation.json', 'custom-data-plan.md',
          'codegen-review.md', 'parser-validation.json']]
paths += [p for p in (run / 'custom-data').iterdir() if p.is_file()]
allowed = {'.md', '.txt', '.py', '.sh', '.hip', '.h', '.json', '.diff'}
manifest = {}
for p in sorted(set(paths)):
    if not p.is_file():
        raise SystemExit(f'Missing source artifact: {p}')
    if p.suffix not in allowed and p.name not in ['CMakeLists.txt', 'NEXT_ACTIVE_RUN']:
        raise SystemExit(f'Unexpected source artifact: {p}')
    manifest[str(p.relative_to(project.parent))] = hashlib.sha256(p.read_bytes()).hexdigest()
with zipfile.ZipFile(destination, 'x', zipfile.ZIP_DEFLATED) as z:
    for name in manifest:
        z.write(project.parent / name, name)
with zipfile.ZipFile(destination) as z:
    if z.testzip() is not None:
        raise SystemExit('Archive integrity failure')
    for name, sha in manifest.items():
        if hashlib.sha256(z.read(name)).hexdigest() != sha:
            raise SystemExit(f'Archive SHA mismatch: {name}')
package_meta = {'file': str(destination.relative_to(project)), 'sha256': hashlib.sha256(destination.read_bytes()).hexdigest(),
                'bytes': destination.stat().st_size, 'file_count': len(manifest), 'entries': manifest}
(destination.with_suffix('.manifest.json')).write_text(json.dumps(package_meta, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({k: v for k, v in package_meta.items() if k != 'entries'}, ensure_ascii=False, indent=2))
