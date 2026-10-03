"""Package only this task's source/config/evidence metadata; no input binaries."""
from pathlib import Path
import hashlib
import json
import zipfile

root = Path(__file__).resolve().parents[1]
run = root.parent / (root/'experiments/ACTIVE_RUN').read_text().strip()
paths = [root/'README.md',root/'HANDOFF.md',root/'experiments/ACTIVE_RUN',
         root/'第二题/赛题说明.md',root/'第二题/使用说明.txt',
         root/'第二题/数据集/generate_dataset.py',
         root/'experiments/evaluation-audit.md',root/'experiments/dataset-stats.json']
for folder in [root/'第二题/测试代码',root/'tools',root/'validation',run/'original',run/'candidates',run/'best']:
    paths += [p for p in folder.iterdir() if p.is_file() and p.suffix not in ['.pyc','.bin']]
paths += [run/name for name in ['source-manifest.json','run-config.json','results.json']]
destination = root/'交付包/ns-spmm-source-20261003.zip'
destination.parent.mkdir(exist_ok=True)
manifest = {}
with zipfile.ZipFile(destination,'w',zipfile.ZIP_DEFLATED) as archive:
    for path in sorted(set(paths)):
        if path.suffix not in ['.md','.txt','.py','.sh','.hip','.h','.json'] and path.name not in ['CMakeLists.txt','ACTIVE_RUN']:
            raise SystemExit(f'unexpected source artifact: {path}')
        name = str(path.relative_to(root.parent))
        data = path.read_bytes()
        archive.writestr(name, data)
        manifest[name] = hashlib.sha256(data).hexdigest()
with zipfile.ZipFile(destination) as archive:
    if archive.testzip() is not None: raise SystemExit('zip integrity failure')
    for name, expected in manifest.items():
        if hashlib.sha256(archive.read(name)).hexdigest() != expected: raise SystemExit(f'SHA mismatch: {name}')
(destination.parent/'source-package-manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
print(f'{destination}: {len(manifest)} source files, {destination.stat().st_size} bytes')
print('SHA256',hashlib.sha256(destination.read_bytes()).hexdigest())
