#!/usr/bin/env python3
"""Prepare stage3-dynamic and cold wrappers; no compilation or GPU execution."""
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
if len(sys.argv) != 2:
    raise SystemExit("usage: prepare_final_wrappers.py VERSION")
version = sys.argv[1]
if not version or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for c in version):
    raise SystemExit("invalid version")
tests = root / "versions" / version / "测试代码"
original = (tests / "CMakeLists.txt").read_text()
if original.count("test_spmm") != 6:
    raise SystemExit("unexpected frozen CMake structure")
out = root / "versions" / version / "stage3_dynamic_bench-src"
out.mkdir(exist_ok=True)
generated = original.replace("test_spmm", "stage3_dynamic_bench")
cmake = out / "CMakeLists.txt"
if cmake.exists():
    if cmake.read_text() != generated:
        raise SystemExit(f"refusing overwrite {cmake}")
else:
    cmake.write_text(generated)
for name, target in {
    "solution_template.hip": tests / "solution_template.hip",
    "ns_spmm.h": tests / "ns_spmm.h",
    "stage3_validate.hip": root / "validation/stage3_validate.hip",
    "stage3_dynamic_bench.hip": root / "validation/stage3_dynamic_bench.hip",
}.items():
    if not target.is_file():
        raise SystemExit(f"missing frozen input {target}")
    link = out / name
    if link.is_symlink():
        if link.resolve() != target.resolve():
            raise SystemExit(f"unexpected symlink {link}")
    elif link.exists():
        raise SystemExit(f"refusing overwrite {link}")
    else:
        link.symlink_to(target)
subprocess.run([sys.executable, str(root / "tools/prepare_cold.py"), version], check=True)
print(out)
