#!/usr/bin/env python3
"""Validate frozen first-measurement executable and exact extraction recovery.

preflight is read-only. finalize first proves raw/code-object identity, then
preserves the objcopy-rewritten executable and atomically restores original
bytes from the verified frozen snapshot. No compilation/GPU/application runs.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import tempfile
from pathlib import Path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inputs(root, version):
    old = root / "codegen-actual" / version
    saved = old / "test_spmm.actual"
    entries = []
    for line in (old / "input-sha256.txt").read_text().splitlines():
        match = re.fullmatch(r"([0-9a-f]{64}) [ *](.+)", line)
        if not match:
            raise ValueError("unexpected SHA manifest format")
        checksum, filename = match.groups()
        entries.append((checksum, Path(filename)))
    if not entries:
        raise ValueError("empty input manifest")
    expected, executable = entries[0]
    expected_executable = root / "versions" / version / "测试代码/build/test_spmm"
    if executable.resolve() != expected_executable.resolve():
        raise ValueError(f"unexpected original executable path: {executable}")
    if not saved.is_file() or saved.read_bytes()[:4] != b"\x7fELF" or digest(saved) != expected:
        raise ValueError("frozen saved executable does not match first-measurement SHA; refusing restoration")
    # All source/build inputs must still equal the first-measurement record.
    work = root / "versions" / version / "测试代码"
    for checksum, path in entries[1:]:
        if path.resolve().parent != work.resolve():
            raise ValueError(f"unexpected protected source/build input: {path}")
        if not path.is_file() or digest(path) != checksum:
            raise ValueError(f"changed source/build input: {path}")
    if not executable.is_file() or executable.is_symlink():
        raise ValueError("original executable missing or symbolic; manual audit required")
    return old, saved, expected, executable, entries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=["preflight", "finalize"])
    parser.add_argument("root", type=Path)
    parser.add_argument("version")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.version):
        raise SystemExit("invalid version")
    root = args.root.resolve()
    old, saved, expected, executable, entries = inputs(root, args.version)
    before = digest(executable)
    if args.phase == "preflight":
        print(json.dumps({"version": args.version, "frozen_sha256": expected,
                          "original_current_sha256": before,
                          "source_build_sha_all_match": True, "action": "read_only_preflight"}))
        return
    verified = root / "codegen-actual" / f"{args.version}-verified"
    if (verified / "recovery-proof.json").exists():
        raise ValueError("refusing to overwrite existing recovery proof")
    if (verified / "extract.exit").read_text().strip() != "0":
        raise ValueError("fresh extraction did not complete successfully")
    if digest(verified / "test_spmm.actual") != expected:
        raise ValueError("fresh extraction snapshot differs from first-measurement bytes")
    compared = []
    old_objects = sorted(old.glob("actual-gfx906-*.co"))
    if not old_objects or {p.name for p in old_objects} != {p.name for p in verified.glob("actual-gfx906-*.co")}:
        raise ValueError("old/new gfx906 object set differs or is empty")
    for prior in [old / "hip-fatbin.raw", *old_objects]:
        current = verified / prior.name
        prior_sha, current_sha = digest(prior), digest(current)
        if prior_sha != current_sha or prior.read_bytes() != current.read_bytes():
            raise ValueError(f"old/new extracted payload mismatch: {prior.name}; no restoration performed")
        compared.append({"file": prior.name, "old_sha256": prior_sha,
                         "new_sha256": current_sha, "byte_identical": True})
    for directory in [old, verified]:
        summary = json.loads((directory / "resource-summary.json").read_text())
        if summary["exe_sha256"] != expected:
            raise ValueError(f"resource metadata provenance differs: {directory}")
    restored = before != expected
    backup_name = None
    if restored:
        backup = verified / "original-before-recovery.elf"
        if backup.exists():
            raise ValueError("refusing to replace original-executable backup")
        shutil.copy2(executable, backup)
        if digest(backup) != before:
            raise ValueError("rewritten executable changed while making evidence backup")
        backup_name = backup.name
        # Create a private sibling and verify it before atomic replacement.
        fd, temporary_name = tempfile.mkstemp(prefix=".test_spmm.recovery-", dir=executable.parent)
        os.close(fd)
        temporary = Path(temporary_name)
        try:
            shutil.copy2(saved, temporary)
            if digest(temporary) != expected or digest(executable) != before:
                raise ValueError("executable or frozen bytes changed during recovery; refusing replace")
            os.replace(temporary, executable)
        finally:
            if temporary.exists():
                temporary.unlink()
    if digest(saved) != expected or digest(executable) != expected:
        raise ValueError("restored executable/frozen snapshot final hash mismatch")
    for checksum, path in entries:
        if digest(path) != checksum:
            raise ValueError(f"final original input manifest mismatch: {path}")
    proof = {"version": args.version, "first_measurement_executable": str(executable),
             "first_measurement_sha256": expected, "saved_snapshot": str(saved),
             "saved_snapshot_sha256": digest(saved), "original_before_recovery_sha256": before,
             "original_after_recovery_sha256": digest(executable), "restored": restored,
             "rewritten_executable_evidence_backup": backup_name, "source_build_sha_all_match": True,
             "payload_comparisons": compared,
             "interpretation": "Old raw section and every gfx906 object are byte-identical to a fresh non-mutating extraction from first-measurement executable bytes. Timings precede extraction; no GPU retiming or recompilation performed. Old failures remain preserved."}
    (verified / "recovery-proof.json").write_text(json.dumps(proof, indent=2) + "\n")
    print(json.dumps(proof, indent=2))


if __name__ == "__main__":
    main()
