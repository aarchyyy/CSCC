#!/usr/bin/env python3
"""Extract gfx906 objects from the receipt-bound A/B diagnostic ELF.

This performs no SSH, compilation, allocation, or GPU execution. Run inside the
authorized container under the parent's .p2-test.lock after the A/B build. The
splitter is the existing, previously successful DTK bundle parser, not a new
assumption that .hip_fatbin or its target payload is an ELF.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

CONTROL = "d429c2634b07251ef19c70bd63a21531747ac7d10024f625937c112065b77acc"
CANDIDATE = "a2f226d77021663a298d236d27b62daa9d34a225da2ec2258dbf76093b46343d"
SPLITTER = "ffa8a5f99f0f07e87bdd10198b5638f75ba64ae5726b29f2a48ca141cd0096f5"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def regular(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected non-symlink regular file: " + str(path))
    return path


def safe_relative(name):
    path = Path(name)
    if path.is_absolute() or ".." in path.parts or "\\" in name:
        raise ValueError("Unsafe receipt path: " + name)
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True,
                        help="Existing diagnostics/ab directory, containing code/, build/, build-receipt.json")
    parser.add_argument("--splitter", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="New, exclusive output directory")
    parser.add_argument("--llvm", type=Path, default=Path("/opt/dtk/llvm/bin"))
    args = parser.parse_args()
    work = args.work
    receipt_path = regular(work / "build-receipt.json")
    receipt = json.loads(receipt_path.read_text())
    if receipt.get("kind") != "ab":
        raise ValueError("This review binds the a2f226 A/B build only")
    if sha(regular(args.splitter)) != SPLITTER:
        raise ValueError("Previously audited bundle splitter differs")
    exe = regular(work / "build/paired_inprocess")

    def identity():
        if sha(exe) != receipt["binary_sha256"]:
            raise ValueError("ELF differs from the build receipt")
        for name, expected in receipt["bundle"].items():
            if sha(regular(work / "code" / safe_relative(name))) != expected:
                raise ValueError("Diagnostic build input changed: " + name)
        for name, expected in receipt["flags"].items():
            if sha(regular(work / "build" / safe_relative(name))) != expected:
                raise ValueError("Compiler flags changed: " + name)
        if sha(regular(work / "build/compile_commands.json")) != receipt["compile_commands_sha256"]:
            raise ValueError("Compile commands changed")
        if sha(regular(work / "code/source_a.hip")) != CONTROL:
            raise ValueError("Source A is not d429")
        if sha(regular(work / "code/source_b.hip")) != CANDIDATE:
            raise ValueError("Source B is not a2f226")
        return sha(receipt_path)

    receipt_sha = identity()
    if args.output.is_symlink():
        raise ValueError("Output cannot be a symlink")
    args.output.mkdir(parents=True, exist_ok=False)
    out = args.output.resolve()
    calls = []

    def run(argv, stdout=None):
        argv = list(map(str, argv))
        result = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        calls.append(dict(argv=argv, exit_code=result.returncode,
                          stdout_sha256=hashlib.sha256(result.stdout).hexdigest(),
                          stderr_sha256=hashlib.sha256(result.stderr).hexdigest()))
        (out / "commands.json").write_text(json.dumps(calls, indent=2) + "\n")
        if stdout is not None:
            stdout.write_bytes(result.stdout)
        if result.returncode:
            sys.stderr.buffer.write(result.stderr)
            raise RuntimeError("Extraction command failed: " + repr(argv))
        return result.stdout

    snapshot = out / "paired_inprocess.actual"
    shutil.copyfile(exe, snapshot)
    shutil.copyfile(receipt_path, out / "build-receipt.json")
    shutil.copyfile(work / "build/compile_commands.json", out / "compile_commands.json")
    for i, (name, _) in enumerate(sorted(receipt["flags"].items())):
        shutil.copyfile(work / "build" / name, out / ("flags-%02d.make" % i))
    run([args.llvm / "llvm-objcopy", "--dump-section", ".hip_fatbin=" + str(out / "hip-fatbin.raw"),
         snapshot, out / "objcopy-output.tmp"])
    if sha(snapshot) != receipt["binary_sha256"]:
        raise RuntimeError("objcopy modified the ELF snapshot")
    run([sys.executable, args.splitter, out / "hip-fatbin.raw", out / "bundles"])
    manifest = json.loads((out / "bundles/manifest.json").read_text())
    objects = []
    for i, bundle in enumerate(manifest["bundles"]):
        packed = out / "bundles" / safe_relative(bundle["file"])
        if sha(packed) != bundle["sha256"]:
            raise RuntimeError("Saved bundle differs from parser manifest")
        for j, target in enumerate(bundle["entries"]):
            if "amdgcn" not in target["target"] or "gfx906" not in target["target"]:
                continue
            stem = "gfx906-%02d-%02d" % (i, j)
            obj = out / (stem + ".co")
            run([args.llvm / "clang-offload-bundler", "-type=o", "-unbundle",
                 "-targets=" + target["target"], "-inputs=" + str(packed), "-outputs=" + str(obj)])
            if obj.read_bytes()[:4] != bytes.fromhex("7f454c46"):
                raise RuntimeError("Unbundled target is not an ELF; preserve evidence and stop")
            run([args.llvm / "llvm-objdump", "--disassemble", "--mcpu=gfx906", obj], out / (stem + ".asm"))
            run([args.llvm / "llvm-readobj", "--notes", obj], out / (stem + ".notes"))
            run([args.llvm / "llvm-nm", "--defined-only", "--demangle", obj], out / (stem + ".symbols"))
            objects.append(dict(path=obj.name, sha256=sha(obj), target=target["target"]))
    if not objects:
        raise RuntimeError("No gfx906 target found; no codegen review claimed")
    if identity() != receipt_sha:
        raise RuntimeError("Build receipt changed during extraction")
    result = dict(schema="p2_actual_ab_codegen_extraction_v1", binary_sha256=sha(exe),
                  receipt_sha256=receipt_sha, source_a_sha256=CONTROL, source_b_sha256=CANDIDATE,
                  splitter_sha256=SPLITTER, objects=objects,
                  scope="Exact diagnostic A/B ELF extraction only; no numerical, timing, occupancy or speedup claim")
    (out / "extraction-receipt.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
