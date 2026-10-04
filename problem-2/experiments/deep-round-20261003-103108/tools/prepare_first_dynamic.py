#!/usr/bin/env python3
"""Prepare one first-after-upload serial diagnostic; no build or GPU calls.

Only adds first_dynamic-src under the version. Replaces exactly six target
strings in its tested CMake, preserving Release flags and four architectures.
When the final plan exists, verify frozen source/harness/header/CMake hashes.
"""
from pathlib import Path
import hashlib
import json
import sys


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: prepare_first_dynamic.py VERSION")
    version = sys.argv[1]
    allowed = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-"
    if not version or any(c not in allowed for c in version):
        raise SystemExit("invalid version")
    root = Path(__file__).resolve().parents[1]
    tests = root / "versions" / version / "测试代码"
    original = tests / "CMakeLists.txt"
    inputs = {
        "solution_template.hip": tests / "solution_template.hip",
        "ns_spmm.h": tests / "ns_spmm.h",
        "stage3_validate.hip": root / "validation/stage3_validate.hip",
        "probe_dynamic_first.hip": root / "validation/probe_dynamic_first.hip",
    }
    for path in [original, *inputs.values()]:
        if not path.is_file():
            raise SystemExit(f"missing frozen input {path}")
    source = original.read_text()
    if source.count("test_spmm") != 6:
        raise SystemExit("unexpected frozen CMake target structure")
    plan_path = root / "final-paired/qualified-coop6/plan.json"
    plan_sha = None
    if plan_path.is_file():
        plan_sha = sha(plan_path)
        if (plan_path.parent / "plan.sha256").read_text().strip() != plan_sha:
            raise SystemExit("final frozen plan SHA differs")
        plan = json.loads(plan_path.read_text())
        if version not in (plan["control"], plan["winner"]):
            raise SystemExit("version is not a frozen final side")
        for path in (original, inputs["solution_template.hip"],
                     inputs["ns_spmm.h"], inputs["stage3_validate.hip"]):
            relative = str(path.relative_to(root))
            if sha(path) != plan["snapshots"].get(relative):
                raise SystemExit(f"frozen input differs: {relative}")
    generated = source.replace("test_spmm", "probe_dynamic_first")
    out = root / "versions" / version / "first_dynamic-src"
    cmake = out / "CMakeLists.txt"
    manifest = out / "first-dynamic-provenance.json"
    provenance = {
        "version": version,
        "target": "probe_dynamic_first",
        "transformation": "replace six test_spmm strings only; preserve tested flags/architectures",
        "CMake_original_sha256": sha(original),
        "CMake_generated_sha256": hashlib.sha256(generated.encode()).hexdigest(),
        "inputs_sha256": {name: sha(path) for name, path in inputs.items()},
        "frozen_final_plan_sha256_if_available": plan_sha,
        "selected_frames": "all four original dynamic_cases frames with N==260; original frame indices/order",
        "allocation_capacities": "all56 frozen dynamic_cases, identical to original time_dynamic capacity calculation",
        "warmup": "five calls on selected first N260 frame, outside measurement",
        "measurement": "200 repeats per four frames; first ns_spmm plus stream-wait after each external upload/poison/sync; no events",
        "validation": "CPU double-to-fp32, finite, dirty C and both guards after every one of 800 measured calls",
        "other_costs": "runtime/allocation/reference/upload/poison/checks/stdout outside each timed interval",
        "boundary_difference_from_frozen_dynamic_serial": "direct ns_spmm and stream wait; hipGetLastError API checks outside, not DeviceBuffers.launch inside",
        "use": "independent diagnostic only; does not change frozen main metric, source, guard or holdout selection",
    }
    encoded = json.dumps(provenance, ensure_ascii=False, indent=2) + "\n"
    if cmake.exists() and cmake.read_text() != generated:
        raise SystemExit(f"refusing overwrite different {cmake}")
    if manifest.exists() and manifest.read_text() != encoded:
        raise SystemExit(f"refusing overwrite different {manifest}")
    for name, target in inputs.items():
        link = out / name
        if link.is_symlink():
            if link.resolve() != target.resolve():
                raise SystemExit(f"unexpected symlink {link}")
        elif link.exists():
            raise SystemExit(f"refusing overwrite {link}")
    out.mkdir(exist_ok=True)
    if not cmake.exists():
        cmake.write_text(generated)
    for name, target in inputs.items():
        link = out / name
        if not link.is_symlink():
            link.symlink_to(target)
    if not manifest.exists():
        manifest.write_text(encoded)
    print(out)


if __name__ == "__main__":
    main()
