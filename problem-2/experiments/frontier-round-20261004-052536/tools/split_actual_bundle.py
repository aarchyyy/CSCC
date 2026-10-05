#!/usr/bin/env python3
"""Bounded parser for DTK's observed CLANG bundles, never assumes bundle == ELF.

The parser was checked against the previous DTK hipcc --genco bundle. Entries
must fit in the captured .hip_fatbin. Each exact bundle is saved for the installed
clang-offload-bundler, rather than interpreting instruction bytes ourselves.
"""
import hashlib
import json
import struct
import sys
from pathlib import Path

raw_path, destination = map(Path, sys.argv[1:3])
raw = raw_path.read_bytes()
destination.mkdir(exist_ok=False)
magic = b"__CLANG_OFFLOAD_BUNDLE__"
cursor = 0
bundles = []
while True:
    base = raw.find(magic, cursor)
    if base < 0:
        break
    header = base + len(magic)
    if header + 8 > len(raw):
        raise SystemExit("truncated bundle count")
    count = struct.unpack_from("<Q", raw, header)[0]
    if not 1 <= count <= 64:
        raise SystemExit(f"invalid bundle count at {base}: {count}")
    header += 8
    entries = []
    extent = 0
    for _ in range(count):
        if header + 24 > len(raw):
            raise SystemExit("truncated bundle descriptor")
        offset, size, name_length = struct.unpack_from("<QQQ", raw, header)
        header += 24
        if not 1 <= name_length <= 1024 or header + name_length > len(raw):
            raise SystemExit("invalid bundle target length")
        target = raw[header:header + name_length].decode("ascii")
        header += name_length
        if base + offset + size > len(raw):
            raise SystemExit("bundle payload outside .hip_fatbin")
        extent = max(extent, offset + size)
        entries.append({"target": target, "offset": offset, "size": size,
                        "payload_sha256": hashlib.sha256(
                            raw[base + offset:base + offset + size]).hexdigest(),
                        "payload_is_elf": raw[base + offset:base + offset + 4] == b"\x7fELF"})
    if extent < header - base:
        raise SystemExit("bundle extent does not contain descriptor table")
    name = f"bundle-{len(bundles):02d}.bin"
    data = raw[base:base + extent]
    (destination / name).write_bytes(data)
    bundles.append({"file": name, "section_offset": base, "size": extent,
                    "sha256": hashlib.sha256(data).hexdigest(), "entries": entries})
    cursor = base + extent
if not bundles:
    raise SystemExit("no uncompressed CLANG bundles found; retain raw bytes")
manifest = {"source": str(raw_path), "source_sha256": hashlib.sha256(raw).hexdigest(),
            "scope": "exact sections from actual timed executable, no recompilation",
            "bundles": bundles}
(destination / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
for bundle in bundles:
    for entry in bundle["entries"]:
        if "amdgcn" in entry["target"] and "gfx906" in entry["target"]:
            print(bundle["file"], entry["target"])
