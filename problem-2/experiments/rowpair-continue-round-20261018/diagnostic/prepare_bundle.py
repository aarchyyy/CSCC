#!/usr/bin/env python3
"""Make an exclusive local diagnostic build bundle. Never compiles or runs HIP."""
import argparse
import hashlib
import json
import re
import stat
from pathlib import Path


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--a", type=Path, required=True)
    p.add_argument("--b", type=Path, required=True)
    p.add_argument("--reference", type=Path, required=True,
                   help="Directory containing unchanged ns_spmm.h and test_spmm.hip")
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--expected-a-sha256", default="d429c2634b07251ef19c70bd63a21531747ac7d10024f625937c112065b77acc")
    p.add_argument("--expected-b-sha256", default=None)
    args = p.parse_args()
    expected_reference = {
        "ns_spmm.h": "4408483f08a7f928b860cf7d72c9126ba8e6646aa555944fb514d5774262e51d",
        "test_spmm.hip": "55836285e19014db9b88190a81b72cb7b712f8646610637ec6b67e330d94c965",
    }
    for f in (args.a, args.b, args.reference / "ns_spmm.h", args.reference / "test_spmm.hip"):
        if f.is_symlink() or not stat.S_ISREG(f.stat().st_mode):
            raise SystemExit(f"Expected non-symlink regular input: {f}")
    if args.output.is_symlink():
        raise SystemExit("Output must not be a symlink")
    a, b, ref, out = args.a.resolve(), args.b.resolve(), args.reference.resolve(), args.output.resolve()
    diagnostic = Path(__file__).resolve().parent
    for name, expected in expected_reference.items():
        if sha(ref / name) != expected:
            raise SystemExit(f"Protected official hash differs: {name}")
    if not re.fullmatch(r"[a-f0-9]{64}", args.expected_a_sha256) or sha(a) != args.expected_a_sha256:
        raise SystemExit("Diagnostic source A differs from its expected identity")
    if args.expected_b_sha256 is not None and (not re.fullmatch(r"[a-f0-9]{64}", args.expected_b_sha256) or sha(b) != args.expected_b_sha256):
        raise SystemExit("Diagnostic source B differs from its expected identity")
    for src in (a, b):
        includes = re.findall(r'^#include\s+([<"].*[>"])', src.read_text(), re.M)
        if includes != ['<hip/hip_runtime.h>', '<cstddef>', '<cstdint>', '"ns_spmm.h"']:
            raise SystemExit(f"Source includes changed: audit namespace-wrapper prerequisites: {src}")
        exports = re.findall(r'extern\s+"C"\s+void\s+(\w+)\s*\(', src.read_text())
        if exports != ["ns_spmm", "ns_spmm_fused_mask"]:
            raise SystemExit(f"External C symbols changed: {exports}")
    out.mkdir(parents=True, exist_ok=False)
    for source, name in ((a, "source_a.hip"), (b, "source_b.hip"),
                         (ref / "ns_spmm.h", "ns_spmm.h"),
                         (ref / "test_spmm.hip", "test_spmm.hip"),
                         (diagnostic / "paired_inprocess.hip", "paired_inprocess.hip")):
        (out / name).write_bytes(source.read_bytes())
    for label in ("a", "b"):
        # Preinclude all source dependencies globally. The unchanged source's
        # duplicate includes are guarded, so its helper/kernel definitions alone
        # enter a distinct namespace. External C API symbols are macro renamed.
        text = f'''#include <hip/hip_runtime.h>
#include <cstddef>
#include <cstdint>
#define ns_spmm diag_spmm_{label}
#define ns_spmm_fused_mask diag_mask_{label}
#include "ns_spmm.h"
namespace diag_variant_{label} {{
#include "source_{label}.hip"
}}
#undef ns_spmm_fused_mask
#undef ns_spmm
'''
        (out / f"wrapper_{label}.hip").write_text(text)
    (out / "CMakeLists.txt").write_text('''cmake_minimum_required(VERSION 3.16)
project(p2_diagnostic LANGUAGES CXX)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release CACHE STRING "Build type" FORCE)
endif()
find_package(HIP REQUIRED)
if(COMMAND hip_add_executable)
  hip_add_executable(paired_inprocess wrapper_a.hip wrapper_b.hip paired_inprocess.hip)
else()
  enable_language(HIP)
  set(CMAKE_HIP_STANDARD 17)
  set(CMAKE_HIP_STANDARD_REQUIRED ON)
  set_source_files_properties(wrapper_a.hip wrapper_b.hip paired_inprocess.hip PROPERTIES LANGUAGE HIP)
  add_executable(paired_inprocess wrapper_a.hip wrapper_b.hip paired_inprocess.hip)
endif()
target_include_directories(paired_inprocess PRIVATE ${CMAKE_CURRENT_SOURCE_DIR})
''')
    files = [{"path": f.name, "size": f.stat().st_size, "sha256": sha(f)}
             for f in sorted(out.iterdir()) if f.is_file()]
    manifest = {"schema": "p2_same_process_diagnostic_bundle_v1",
                "source_a": {"path": str(a), "sha256": sha(a)},
                "source_b": {"path": str(b), "sha256": sha(b)},
                "expected_a_sha256": args.expected_a_sha256,
                "expected_b_sha256": args.expected_b_sha256,
                "same_source": sha(a) == sha(b), "files": files,
                "diagnostic_only": True, "replaces_old_acceptance": False,
                "not_validated_here": ["HIP compilation", "symbol linkage", "GPU correctness", "timings"]}
    (out / "bundle-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
