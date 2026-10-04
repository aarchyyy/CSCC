"""Prepare an independent executable using the same CMake flags as the evaluator."""
from pathlib import Path
import sys
root = Path(__file__).resolve().parents[1]
version = sys.argv[1]
work = root/'versions'/version
tests = work/'测试代码'
out = work/'precision-src'
out.mkdir(exist_ok=True)
source = (tests/'CMakeLists.txt').read_text()
(out/'CMakeLists.txt').write_text(source.replace('test_spmm', 'precision_bench'))
links = {'solution_template.hip':tests/'solution_template.hip',
         'ns_spmm.h':tests/'ns_spmm.h','test_spmm.hip':tests/'test_spmm.hip',
         'precision_bench.hip':root/'validation/precision_bench.hip'}
for name,target in links.items():
    destination = out/name
    if not destination.exists(): destination.symlink_to(target)
print(out)
