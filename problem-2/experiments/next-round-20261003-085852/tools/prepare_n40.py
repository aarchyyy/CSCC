"""Create a wrapper target with the tested version's unchanged CMake settings."""
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
if len(sys.argv) != 2:
    raise SystemExit("usage: prepare_n40.py VERSION")
version = sys.argv[1]
if not version or version in (".", "..") or "/" in version:
    raise SystemExit("invalid version")
work = root / "versions" / version
tests = work / "测试代码"
out = work / "n40-src"
source = (tests / "CMakeLists.txt").read_text()
if source.count("test_spmm") != 6:
    raise SystemExit("unexpected CMake target structure; inspect before adapting")
generated = source.replace("test_spmm", "n40_diagnostic")
out.mkdir(exist_ok=True)
cmake_file = out / "CMakeLists.txt"
if cmake_file.exists() and cmake_file.read_text() != generated:
    raise SystemExit("refusing to replace different N40 CMake configuration")
cmake_file.write_text(generated)
links = {
    "solution_template.hip": tests / "solution_template.hip",
    "ns_spmm.h": tests / "ns_spmm.h",
    "test_spmm.hip": tests / "test_spmm.hip",
    "n40_diagnostic.hip": root / "validation" / "n40_diagnostic.hip",
}
for name, target in links.items():
    destination = out / name
    if destination.is_symlink():
        if destination.resolve() != target.resolve():
            raise SystemExit(f"unexpected symlink: {destination}")
    elif destination.exists():
        raise SystemExit(f"refusing to overwrite: {destination}")
    else:
        destination.symlink_to(target)
print(out)
