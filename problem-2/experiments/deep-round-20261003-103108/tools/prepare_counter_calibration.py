#!/usr/bin/env python3
"""Prepare independent streaming counter target with the frozen CMake flags.

Usage: prepare_counter_calibration.py VERSION
No candidate or evaluator TU is linked. No configure/build/GPU execution.
"""
from pathlib import Path
import hashlib
import json
import sys


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: prepare_counter_calibration.py VERSION")
    version = sys.argv[1]
    if not version or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for c in version):
        raise SystemExit("invalid version")
    root = Path(__file__).resolve().parents[1]
    original = root / "versions" / version / "测试代码" / "CMakeLists.txt"
    source = original.read_text()
    lines = source.splitlines(keepends=True)
    if source.count("test_spmm") != 6 or sum(line.strip() == "solution_template.hip" for line in lines) != 3:
        raise SystemExit("unexpected frozen CMake structure; inspect before adapting")
    generated = "".join(line for line in lines if line.strip() != "solution_template.hip")
    if any(line.strip() == "solution_template.hip" for line in generated.splitlines()):
        raise SystemExit("solution TU removal did not match exact three source lines")
    generated = generated.replace("test_spmm", "counter_calibrate")
    out = root / "versions" / version / "calibrate-src"
    out.mkdir(exist_ok=True)
    cmake = out / "CMakeLists.txt"
    if cmake.exists():
        if cmake.read_text() != generated:
            raise SystemExit(f"refusing overwrite different {cmake}")
    else:
        cmake.write_text(generated)
    target = root / "validation" / "counter_calibrate.hip"
    if not target.is_file():
        raise SystemExit(f"missing source {target}")
    link = out / "counter_calibrate.hip"
    if link.is_symlink():
        if link.resolve() != target.resolve():
            raise SystemExit(f"unexpected symlink {link}")
    elif link.exists():
        raise SystemExit(f"refusing overwrite {link}")
    else:
        link.symlink_to(target)
    provenance = {
        "target": "counter_calibrate",
        "flags_lineage_version": version,
        "CMake_original_sha256": sha(original),
        "CMake_generated_sha256": sha(cmake),
        "source_sha256": sha(target),
        "transformation": "remove three exact solution_template.hip source lines, replace six test_spmm strings; preserve all flags/architectures",
        "no_ns_spmm_or_evaluator_linked": True,
        "protocol": "one fresh process nMiB; disjoint guarded arrays;5 warm+2 dispatches;logical read/write nMiB each perdispatch;all output words finite/exact",
    }
    encoded = json.dumps(provenance, ensure_ascii=False, indent=2) + "\n"
    manifest = out / "calibration-provenance.json"
    if manifest.exists():
        if manifest.read_text() != encoded:
            raise SystemExit(f"refusing overwrite different {manifest}")
    else:
        manifest.write_text(encoded)
    print(out)


if __name__ == "__main__":
    main()
