#!/usr/bin/env python3
"""Clone the exact tested CMake flags, replacing only the wrapper target name."""
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
if len(sys.argv) != 2:
    raise SystemExit("usage: prepare_rotation.py VERSION")
version = sys.argv[1]
if not version or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for c in version):
    raise SystemExit("invalid version")
tests = root / "versions" / version / "测试代码"
source = (tests / "CMakeLists.txt").read_text()
if source.count("test_spmm") != 6:
    raise SystemExit("unexpected CMake target structure; inspect before adapting")
out = root / "versions" / version / "rotation-src"
out.mkdir(exist_ok=True)
generated = source.replace("test_spmm", "b_rotation_diagnostic")
cmake = out / "CMakeLists.txt"
if cmake.exists() and cmake.read_text() != generated:
    raise SystemExit("refusing to replace different rotation CMake")
cmake.write_text(generated)
for name, target in {
    "solution_template.hip": tests / "solution_template.hip",
    "ns_spmm.h": tests / "ns_spmm.h",
    "test_spmm.hip": tests / "test_spmm.hip",
    "b_rotation_diagnostic.hip": root / "validation" / "b_rotation_diagnostic.hip",
}.items():
    link = out / name
    if link.is_symlink():
        if link.resolve() != target.resolve():
            raise SystemExit(f"unexpected symlink {link}")
    elif link.exists():
        raise SystemExit(f"refusing overwrite {link}")
    else:
        link.symlink_to(target)
print(out)
