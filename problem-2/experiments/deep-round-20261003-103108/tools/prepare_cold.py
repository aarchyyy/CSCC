#!/usr/bin/env python3
"""Prepare first-call wrapper with precisely the version's tested CMake flags.

Usage: python3 tools/prepare_cold.py VERSION
No configure/build/GPU execution occurs here. It creates only a target-specific
source directory and a provenance manifest. Existing different files are refused.
"""
from pathlib import Path
import hashlib
import json
import sys


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: prepare_cold.py VERSION")
    version = sys.argv[1]
    if not version or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for c in version):
        raise SystemExit("invalid version")
    root = Path(__file__).resolve().parents[1]
    tests = root / "versions" / version / "测试代码"
    original_cmake = tests / "CMakeLists.txt"
    source = original_cmake.read_text()
    if source.count("test_spmm") != 6:
        raise SystemExit("unexpected CMake target structure; inspect before adapting")
    generated = source.replace("test_spmm", "probe_cold_call")
    out = root / "versions" / version / "cold-src"
    out.mkdir(exist_ok=True)
    cmake = out / "CMakeLists.txt"
    if cmake.exists():
        if cmake.read_text() != generated:
            raise SystemExit(f"refusing to overwrite different {cmake}")
    else:
        cmake.write_text(generated)
    inputs = {
        "solution_template.hip": tests / "solution_template.hip",
        "ns_spmm.h": tests / "ns_spmm.h",
        "test_spmm.hip": tests / "test_spmm.hip",
        "probe_cold_call.hip": root / "validation" / "probe_cold_call.hip",
    }
    for name, target in inputs.items():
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
    provenance = {
        "version": version,
        "target": "probe_cold_call",
        "transformation": "replace six test_spmm strings only; identical Release flags/architectures",
        "CMake_original_sha256": sha(original_cmake),
        "CMake_generated_sha256": sha(cmake),
        "inputs_sha256": {name: sha(path) for name, path in inputs.items()},
        "first_call_boundary": "external input/C upload and stream sync complete; first ns_spmm plus passed stream wait",
        "runtime_boundary": "hipInit(0), hipSetDevice(0), nonblocking stream creation and sync, before device allocation",
        "warming": "no operator or naive launch before FIRST_CALL; then five explicit warmups",
        "steady_protocol": "200 serial ns_spmm+stream-wait raw values; dirty-C upload and finite/guard/reference checks outside each interval",
    }
    manifest = out / "cold-provenance.json"
    encoded = json.dumps(provenance, ensure_ascii=False, indent=2) + "\n"
    if manifest.exists():
        if manifest.read_text() != encoded:
            raise SystemExit(f"refusing overwrite different {manifest}")
    else:
        manifest.write_text(encoded)
    print(out)


if __name__ == "__main__":
    main()
