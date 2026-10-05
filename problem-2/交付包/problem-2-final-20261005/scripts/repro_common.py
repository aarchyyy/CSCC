#!/usr/bin/env python3
"""Local, portable build/evidence helpers. No remote access or package changes."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import uuid

ROOT = Path(__file__).resolve().parents[1]
TEST_HASHES = {
    "CMakeLists.txt": "16854971592e6722b1649be6b0289bb1d16dc45b116767b82a87d232ab62bd1a",
    "ns_spmm.h": "4408483f08a7f928b860cf7d72c9126ba8e6646aa555944fb514d5774262e51d",
    "run_all.sh": "9f78e1efc05e670a8efa37a3eb37a6c899946dc23a06163fc9d3ee153bd51b7b",
    "solution_template.hip": "55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0",
    "test_spmm.hip": "55836285e19014db9b88190a81b72cb7b712f8646610637ec6b67e330d94c965",
}
REFERENCE_HASHES = {
    "p4_control.hip": "9ce92a56bc4fe9202508806f60088de052849bd2d506d3fa1f5125014d956f38",
    "numeric_long_stage_p8_shortfast.hip": "9029ad106390e253887aac1dd1c2ea5b009f6d3a33983e78df267a8eca643d60",
}
STATIC_NAMES = (
    "block_1024x1024x256_d25.bin", "extreme_2048x2048x512_d1pct.bin",
    "longtail_1024x1024x256_d5.bin", "misaligned_250x130x40_d30.bin",
    "uniform_1024x1024x256_d50.bin", "uniform_2048x2048x512_d10.bin",
)


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def sha(path):
    result = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


def new_output(path, label):
    if path is None:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        path = Path(tempfile.gettempdir()) / f"ns-spmm-{label}-{stamp}-{uuid.uuid4().hex[:8]}"
    path = Path(path).expanduser().resolve()
    require(not path.exists(), f"refusing to overwrite output: {path}")
    path.mkdir(parents=True)
    return path


def source_inventory():
    result = {}
    for name, expected in TEST_HASHES.items():
        path = ROOT / "测试代码" / name
        require(path.is_file() and sha(path) == expected, f"frozen public source changed: {path}")
        result[f"测试代码/{name}"] = expected
    for name, expected in REFERENCE_HASHES.items():
        path = ROOT / "references" / name
        require(path.is_file() and sha(path) == expected, f"frozen reference source changed: {path}")
        result[f"references/{name}"] = expected
    require((ROOT / "validation/test_spmm.hip").read_bytes() == (ROOT / "测试代码/test_spmm.hip").read_bytes(),
            "validation/test_spmm.hip differs from original evaluator")
    for directory in ("scripts", "validation"):
        for path in sorted((ROOT / directory).iterdir()):
            if path.is_file():
                result[str(path.relative_to(ROOT))] = sha(path)
    result["build.sh"] = sha(ROOT / "build.sh")
    return result


def record_command(out, stem, command, cwd=None):
    """Save exact argv before execution; keep log/exit even on command failure."""
    directory = Path(out) / "commands"
    directory.mkdir(exist_ok=True)
    paths = {kind: directory / f"{stem}.{extension}" for kind, extension in
             (("command", "command.json"), ("log", "log"), ("exit", "exit"))}
    require(not any(path.exists() for path in paths.values()), f"duplicate command stem: {stem}")
    argv = [str(value) for value in command]
    working = Path(cwd or out).resolve()
    write_json(paths["command"], dict(argv=argv, cwd=str(working)))
    with paths["log"].open("xb") as log:
        try:
            completed = subprocess.run(argv, cwd=working, stdout=log, stderr=subprocess.STDOUT, check=False)
            code = completed.returncode
        except OSError as error:
            log.write((f"launch failed: {error}\n").encode())
            code = 127
    with paths["exit"].open("x", encoding="utf-8") as stream:
        stream.write(f"{code}\n")
    record = dict(stem=stem, argv=argv, cwd=str(working), returncode=code,
                  artifacts={kind: dict(path=str(path.relative_to(out)), sha256=sha(path))
                             for kind, path in paths.items()})
    return record, paths["log"].read_text(encoding="utf-8", errors="replace")


def checked_command(out, stem, argv, records):
    record, log = record_command(out, stem, argv)
    records.append(record)
    require(record["returncode"] == 0, f"command failed ({record['returncode']}): {stem}; see {out}/commands/{stem}.log")
    return log


def public_data(data_dir):
    base = Path(data_dir).expanduser().resolve()
    static = sorted(base.glob("*.bin"))
    dynamic = sorted((base / "dynamic").glob("*.bin"))
    require(tuple(path.name for path in static) == STATIC_NAMES,
            "--data-dir must contain exactly the six official static .bin files")
    require(tuple(path.name for path in dynamic) == tuple(f"frame_{index:02d}.bin" for index in range(8)),
            "--data-dir/dynamic must contain exactly frame_00.bin through frame_07.bin")
    return base, static, dynamic


def data_inventory(base, files):
    return {str(path.relative_to(base)): dict(sha256=sha(path), bytes=path.stat().st_size) for path in files}


def read_flags(build, target):
    path = build / "CMakeFiles" / f"{target}.dir" / "flags.make"
    require(path.is_file(), f"missing original Makefiles compile flags: {path}")
    values = {}
    for line in path.read_text().splitlines():
        if " = " in line:
            key, value = line.split(" = ", 1)
            if key.endswith(("_FLAGS", "_DEFINES")):
                values[key] = value
    combined = " ".join(values.values())
    require(values and re.search(r"(?:^|\s)-O3(?:\s|$)", combined), "Release compilation must include -O3")
    require(not any(flag in combined for flag in ("fast-math", "-Ofast", "-ffinite-math-only", "-funsafe-math-optimizations", "-fassociative-math")),
            "fast-math or unsafe floating-point flags are forbidden")
    return dict(values=values, flags_sha256=sha(path), flags_path=str(path))


def build_target(out, version, source, target, records, jobs=2):
    require(target in ("test_spmm", "precision_bench"), "unsupported target")
    expected_source_sha = sha(source)
    source_dir = out / "builds" / version / "source"
    build = out / "builds" / version / "build"
    source_dir.mkdir(parents=True)
    for name in TEST_HASHES:
        shutil.copyfile(ROOT / "测试代码" / name, source_dir / name)
    shutil.copyfile(source, source_dir / "solution_template.hip")
    require(sha(source_dir / "solution_template.hip") == expected_source_sha,
            "source changed while copying isolated build inputs")
    cmake = (source_dir / "CMakeLists.txt").read_text(encoding="utf-8")
    if target == "precision_bench":
        require(cmake.count("test_spmm") == 6, "original CMake target layout changed")
        (source_dir / "CMakeLists.txt").write_text(cmake.replace("test_spmm", "precision_bench"), encoding="utf-8")
        shutil.copyfile(ROOT / "validation/precision_bench.hip", source_dir / "precision_bench.hip")
    checked_command(out, f"{version}-configure", ["cmake", "-S", source_dir, "-B", build,
                    "-G", "Unix Makefiles", "-DCMAKE_BUILD_TYPE=Release", "-DCMAKE_EXPORT_COMPILE_COMMANDS=ON"], records)
    checked_command(out, f"{version}-build", ["cmake", "--build", build, "-j", jobs], records)
    executable = build / target
    require(executable.is_file() and os.access(executable, os.X_OK), f"missing executable: {executable}")
    flags = read_flags(build, target)
    require(sha(source_dir / "solution_template.hip") == expected_source_sha,
            "isolated build source changed during compilation")
    record = dict(version=version, target=target, source_sha256=expected_source_sha,
                  source_dir=str(source_dir.relative_to(out)), executable=str(executable.relative_to(out)),
                  executable_sha256=sha(executable), flags=flags,
                  cmake_sha256=sha(source_dir / "CMakeLists.txt"),
                  cmake_transformation="none" if target == "test_spmm" else "six literal test_spmm strings renamed to precision_bench only")
    record["build_input_sha256"] = {str(path.relative_to(out)): sha(path)
                                    for path in sorted(source_dir.iterdir()) if path.is_file()}
    # Retain exact compile inputs and build configuration. No binary is copied
    # into the delivery bundle; these artifacts live only in a new run directory.
    record["build_configuration_sha256"] = {
        str(path.relative_to(out)): sha(path) for path in
        (build / "CMakeCache.txt", build / "CMakeFiles" / f"{target}.dir" / "flags.make")}
    compile_commands = build / "compile_commands.json"
    if compile_commands.is_file():
        record["build_configuration_sha256"][str(compile_commands.relative_to(out))] = sha(compile_commands)
    return executable, record


def environment_commands(out, records):
    for name in ("hipcc", "cmake"):
        checked_command(out, f"environment-{name}", [name, "--version"], records)


def build_main():
    parser = argparse.ArgumentParser(description="Build the unchanged final public evaluator in a new output directory; never run the GPU.")
    parser.add_argument("action", choices=["build"])
    parser.add_argument("--out", type=Path, help="must not exist; default is a unique temporary directory")
    parser.add_argument("--jobs", type=int, default=2)
    args = parser.parse_args()
    require(args.jobs > 0, "--jobs must be positive")
    inventory = source_inventory()
    out = new_output(args.out, "build")
    records = []
    status = dict(schema_version=1, purpose="compile only; no GPU execution", source_sha256=inventory)
    try:
        environment_commands(out, records)
        executable, build = build_target(out, "final", ROOT / "测试代码/solution_template.hip", "test_spmm", records, args.jobs)
        require(source_inventory() == inventory, "bundled sources changed during build")
        status.update(status="PASS", build=build)
        print(f"BUILT {executable}\nEVIDENCE {out}")
    except Exception as error:
        status.update(status="FAIL", error=str(error))
        raise
    finally:
        status["commands"] = records
        write_json(out / "build-evidence.json", status)


if __name__ == "__main__":
    build_main()
