#!/usr/bin/env python3
"""Summarize notes and static ISA counts from actual timed gfx906 objects.

No inference from counts to dynamic instruction/traffic/occupancy measurements.
Raw unbundled objects, notes and disassembly remain the authoritative evidence.
"""
import collections
import hashlib
import json
import re
import sys
from pathlib import Path

out = Path(sys.argv[1])
summary_path = out / "resource-summary.json"
if summary_path.exists():
    raise SystemExit("refusing to overwrite resource summary")
objects = []
for notes in sorted(out.glob("actual-gfx906-*.notes.txt")):
    prefix = notes.name.removesuffix(".notes.txt")
    kernels = []
    active = False
    item = None
    for line in notes.read_text().splitlines():
        if line.strip() == "amdhsa.kernels:":
            active = True
            continue
        if not active:
            continue
        if line.startswith("  - "):
            if item is not None:
                kernels.append(item)
            item = {}
        if line and not line[0].isspace() and not line.startswith("---"):
            if item is not None:
                kernels.append(item)
                item = None
            active = False
        match = re.match(r"^    \.(\w+):\s*(.*?)\s*$", line)
        if item is not None and match:
            key, value = match.groups()
            if value:
                item[key] = int(value) if re.fullmatch(r"\d+", value) else value.strip("'\"")
    if item is not None:
        kernels.append(item)
    disassembly = out / f"{prefix}.disassembly.txt"
    instructions = {}
    symbol = None
    for line in disassembly.read_text().splitlines():
        match = re.match(r"^[0-9a-fA-F]+ <([^>]+)>:$", line)
        if match:
            symbol = match.group(1)
            instructions[symbol] = collections.Counter()
            continue
        match = re.match(r"^\s+([a-z][a-z0-9_]+)\s", line)
        if symbol is not None and match and "//" in line:
            instructions[symbol][match.group(1)] += 1
    for kernel in kernels:
        counts = instructions.get(kernel.get("name"), {})
        if not kernel.get("name") or not counts:
            raise SystemExit("kernel metadata has no matching parsed ISA: " + repr(kernel.get("name")))
        kernel["static_instruction_counts"] = dict(sorted(counts.items()))
        kernel["static_instruction_count"] = sum(counts.values())
        kernel["static_global_load_instructions"] = sum(
            v for k, v in counts.items() if k.startswith("global_load"))
        kernel["static_global_dwordx4_load_instructions"] = counts.get("global_load_dwordx4", 0)
        kernel["static_wait_instructions"] = sum(
            v for k, v in counts.items() if k.startswith("s_waitcnt"))
        kernel["static_fma_mad_instructions"] = sum(
            v for k, v in counts.items() if k.startswith(("v_fma_f32", "v_fmac_f32", "v_mad_f32", "v_mac_f32")))
    obj = out / f"{prefix}.co"
    objects.append({"object": obj.name, "object_sha256": hashlib.sha256(obj.read_bytes()).hexdigest(),
                    "notes": notes.name, "disassembly": disassembly.name, "kernels": kernels})
if not objects:
    raise SystemExit("no actual gfx906 notes found")
if not any(obj["kernels"] for obj in objects):
    raise SystemExit("no kernel metadata parsed from actual gfx906 objects; retain raw evidence")
summary = {
    "architecture": "gfx906",
    "provenance": "extracted from actual timed multiarchitecture CMake precision_bench executable; no recompilation",
    "timed_target": "precision_bench",
    "frozen_executable": "precision_bench.actual",
    "build_metadata": "actual-precision-build-flags.txt",
    "CMake_snapshot": "precision_bench.CMakeLists.txt",
    "exe_sha256": hashlib.sha256((out / "precision_bench.actual").read_bytes()).hexdigest(),
    "interpretation": "ELF metadata and static ISA counts only. Missing spill fields are unknown. Counts include all branches and loop bodies once; they are not executed instruction counts, HBM traffic, cache hits, waits in cycles or dynamic occupancy.",
    "objects": objects,
}
summary_path.write_text(json.dumps(summary, indent=2) + "\n")
print(json.dumps(summary, indent=2))
