import argparse
import hashlib
import json
from pathlib import Path
p = argparse.ArgumentParser()
p.add_argument('source', type=Path)
p.add_argument('manifest', type=Path)
p.add_argument('--allow-solution', action='store_true')
p.add_argument('--allow-cmake', action='store_true')
a = p.parse_args()
for name, expected in json.loads(a.manifest.read_text()).items():
    if a.allow_solution and name == '测试代码/solution_template.hip':
        continue
    if a.allow_cmake and name == '测试代码/CMakeLists.txt':
        continue
    actual = hashlib.sha256((a.source / name).read_bytes()).hexdigest()
    if actual != expected:
        raise SystemExit(f'SHA MISMATCH {name}: {actual} expected {expected}')
    print(actual, name)
print('MANIFEST PASS')
