#!/usr/bin/env python3
"""Prepare final targets with original CMake; --build compiles, never runs GPU.

Default is source preparation only. An explicit --build performs configure/build
for both requested versions, preserves immutable logs, and requires all eight
targets to have identical original flags / four architecture targets. No winner
selection, freeze, benchmark, correctness execution or holdout access occurs.
"""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

import frontier_screen as screen

ROOT = Path(__file__).resolve().parents[1]
ARCHITECTURES = {"gfx906", "gfx926", "gfx928", "gfx936"}
TARGETS = {
    "test_spmm": ("测试代码", "测试代码/build"),
    "precision_bench": ("precision_bench-src", "precision_bench-build"),
    "stage3_validate": ("stage3_validate-src", "stage3_validate-build"),
    "stage3_dynamic_bench": ("stage3_dynamic_bench-src", "stage3_dynamic_bench-build"),
    "frontier_validate": ("frontier_validate-src", "frontier_validate-build"),
    "frontier_deep_validate": ("frontier_deep_validate-src", "frontier_deep_validate-build"),
    "frontier_partial_validate": ("frontier_partial_validate-src", "frontier_partial_validate-build"),
    "probe_cold_call": ("cold-src", "cold-build"),
}


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save_same_or_new(path, value):
    text = json.dumps(value, ensure_ascii=False, indent=2) + "\n"
    if path.exists():
        require(path.read_text() == text, "refusing overwrite different " + str(path))
    else:
        with path.open("x", encoding="utf-8") as stream:
            stream.write(text)


def link_same_or_new(path, target):
    require(target.is_file() or target.is_dir(), "missing link input " + str(target))
    if path.is_symlink():
        require(path.resolve() == target.resolve(), "different existing link " + str(path))
    else:
        require(not path.exists(), "refusing replace " + str(path))
        path.symlink_to(target)


def ensure_version(root, version):
    tests = root / "versions" / version / "测试代码"
    tests.mkdir(parents=True, exist_ok=True)
    inputs = {"solution_template.hip": root / "candidates" / (version + ".hip"),
              "CMakeLists.txt": root / "control/CMakeLists.txt"}
    for name in ("ns_spmm.h", "test_spmm.hip", "run_all.sh"):
        inputs[name] = root / "package/测试代码" / name
    for name, source in inputs.items():
        require(source.is_file(), "missing frozen input " + str(source))
        destination = tests / name
        if destination.exists():
            require(destination.read_bytes() == source.read_bytes(), "version input differs: " + str(destination))
        else:
            shutil.copyfile(source, destination)
    link_same_or_new(tests.parent / "数据集", root / "package/数据集")
    return tests


def prepare_all(root, versions):
    result = {}
    previous_root = screen.ROOT
    screen.ROOT = root
    try:
        for version in versions:
            tests = ensure_version(root, version); work = tests.parent
            source_text = (tests / "CMakeLists.txt").read_text()
            require(source_text.count("test_spmm") == 6, "unexpected original CMake target structure")
            for target, (source_dir, _) in TARGETS.items():
                if target == "test_spmm":
                    continue
                prepared = screen.prepare(version, target)
                # The cold source has the same literal six-string rename as all
                # other targets; this alias retains the frozen deep layout.
                source = work / source_dir
                if source != prepared:
                    link_same_or_new(source, prepared)
                require((source / "CMakeLists.txt").read_text() == source_text.replace("test_spmm", target),
                        "generated CMake differs beyond target rename")
                require((source / "test_spmm.hip").is_file() and (source / (target + ".hip")).is_file(),
                        "missing evaluator/target HIP dependency")
                for dependency in (root / "validation").glob("*.hip"):
                    require((source / dependency.name).resolve() == dependency.resolve(),
                            "validation dependency link differs")
            inputs = {str(p.relative_to(root)): digest(p) for p in inputs_for(root, tests)}
            value = dict(version=version, source_sha256=digest(tests / "solution_template.hip"),
                         transformation="six test_spmm literal strings renamed only; original Release flags/architecture configuration unchanged",
                         targets=TARGETS, inputs_sha256=inputs, preparation_only=True,
                         GPU_executed=False, holdout_opened=False)
            save_same_or_new(work / "final-targets-prepared.json", value)
            result[version] = value
    finally:
        screen.ROOT = previous_root
    return result


def inputs_for(root, tests):
    return [tests / name for name in ("solution_template.hip", "CMakeLists.txt", "ns_spmm.h", "test_spmm.hip", "run_all.sh")] + sorted((root / "validation").glob("*.hip"))


def flags(path):
    result = {}
    for line in path.read_text().splitlines():
        if " = " in line:
            key, value = line.split(" = ", 1)
            if key.endswith(("_FLAGS", "_DEFINES")):
                result[key] = value
    require(bool(result), "missing compile flags " + str(path))
    return result


def verify_flags(vectors):
    original = next(iter(vectors.values()))["test_spmm"]
    for version, targets in vectors.items():
        require(set(targets) == set(TARGETS), "final target coverage differs: " + version)
        for target, vector in targets.items():
            require(vector == original, "original/control/target flags mismatch: " + version + "/" + target)
            arches = set(re.findall(r"--offload-arch=(gfx\d+)", " ".join(vector.values())))
            require(arches == ARCHITECTURES, "four architecture targets differ: " + version + "/" + target)
    return original


def compile_task(root, label, version, phase, command, source_sha):
    logdir = root / "final-build-logs"; logdir.mkdir(exist_ok=True)
    stem = logdir / f"{version}-{label}-{phase}"
    log, status, meta = (stem.with_suffix(ext) for ext in (".log", ".exit", ".command.json"))
    evidence = dict(version=version, label=label, phase=phase, command=[str(x) for x in command],
                    cwd=str(root), source_sha256=source_sha, GPU_executed=False)
    if any(path.exists() for path in (log, status, meta)):
        require(all(path.is_file() for path in (log, status, meta)), "partial build artifacts; use new label")
        old = json.loads(meta.read_text())
        require(status.read_text().strip() == "0" and old.get("exit_code") == 0 and old.get("log_sha256") == digest(log), "failed/tampered build task; use new label")
        require(all(old.get(k) == v for k, v in evidence.items()), "existing build task provenance differs")
        print("SKIP_COMPLETE", stem.name, flush=True); return
    print("BUILD_START", stem.name, flush=True)
    with log.open("xb") as stream:
        outcome = subprocess.run(evidence["command"], cwd=root, stdout=stream, stderr=subprocess.STDOUT,
                                 env=dict(os.environ, LC_ALL="C"), check=False)
    with status.open("x") as stream:
        stream.write(str(outcome.returncode) + "\n")
    save_same_or_new(meta, dict(evidence, exit_code=outcome.returncode, log_sha256=digest(log)))
    require(outcome.returncode == 0, "build failed, logs retained: " + stem.name)


def build_all(root, versions, prepared, label):
    lock = (root / "final-targets-build.lock").open("a")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    vectors = {}
    for version in versions:
        work = root / "versions" / version
        for relative, expected in prepared[version]["inputs_sha256"].items():
            require(digest(root / relative) == expected, "prepared input changed: " + relative)
        vectors[version] = {}
        for target, (source_dir, build_dir) in TARGETS.items():
            source, build = work / source_dir, work / build_dir
            compile_task(root,label,version,target+"-configure",["cmake","-S",source,"-B",build,"-DCMAKE_BUILD_TYPE=Release"],prepared[version]["source_sha256"])
            compile_task(root,label,version,target+"-build",["cmake","--build",build,"-j2"],prepared[version]["source_sha256"])
            require(os.access(build / target, os.X_OK), "missing built executable " + str(build/target))
            vectors[version][target] = flags(build / "CMakeFiles" / (target+".dir") / "flags.make")
    original = verify_flags(vectors)
    for version in versions:
        work = root / "versions" / version
        for relative, expected in prepared[version]["inputs_sha256"].items():
            require(digest(root / relative) == expected, "input changed during compile: " + relative)
        value = dict(version=version, source_sha256=prepared[version]["source_sha256"],
                     prepared_manifest_sha256=digest(work / "final-targets-prepared.json"),
                     targets=TARGETS, all_target_flags_equal=True, flags=original,
                     architectures=sorted(ARCHITECTURES), GPU_executed=False,
                     snapshots={str((work/build/target).relative_to(root)):digest(work/build/target) for target,(_,build) in TARGETS.items()})
        save_same_or_new(work / "final-targets-built.json", value)
    print("FINAL_TARGETS_BUILT flags_identical=1 architectures="+",".join(sorted(ARCHITECTURES))+" GPU_executed=False")


def selftest():
    with tempfile.TemporaryDirectory(prefix="frontier-final-build-fixture-") as directory:
        root=Path(directory); (root/"package/测试代码").mkdir(parents=True); (root/"package/数据集").mkdir()
        (root/"control").mkdir(); (root/"candidates").mkdir(); (root/"validation").mkdir()
        (root/"control/CMakeLists.txt").write_bytes((ROOT/"control/CMakeLists.txt").read_bytes())
        for name in ("ns_spmm.h","test_spmm.hip","run_all.sh"):
            (root/"package/测试代码"/name).write_text(name+" fixture\n")
        for target in TARGETS:
            if target!="test_spmm": (root/"validation"/(target+".hip")).write_text(target+" fixture\n")
        for version in ("current_control","trial"):
            (root/"candidates"/(version+".hip")).write_text(version+" fixture\n")
        prepared=prepare_all(root,["current_control","trial"])
        assert len(prepared)==2
        for version in prepared:
            work=root/"versions"/version
            assert (work/"cold-src/test_spmm.hip").is_file()
            assert (work/"frontier_validate-src/stage3_validate.hip").is_file()
            assert (work/"frontier_deep_validate-src/stage3_validate.hip").is_file()
            assert (work/"frontier_deep_validate-src/frontier_deep_validate.hip").is_file()
            assert (work/"frontier_deep_validate-src/test_spmm.hip").is_file()
            assert (work/"frontier_partial_validate-src/stage3_validate.hip").is_file()
            assert (work/"frontier_partial_validate-src/frontier_partial_validate.hip").is_file()
            assert (work/"frontier_partial_validate-src/test_spmm.hip").is_file()
            assert not (work/"cold-build").exists()
        sample={"HIP_FLAGS":"-O3 -DNDEBUG " + " ".join("--offload-arch="+a for a in sorted(ARCHITECTURES))}
        verify_flags({v:{target:dict(sample) for target in TARGETS} for v in prepared})
        try: verify_flags({"bad":{target:{"HIP_FLAGS":"-O3 --offload-arch=gfx906"} for target in TARGETS}})
        except RuntimeError: pass
        else: raise AssertionError("architecture mismatch accepted")
        try: verify_flags({"missing":{target:dict(sample) for target in TARGETS if target != "frontier_partial_validate"}})
        except RuntimeError: pass
        else: raise AssertionError("missing partial target accepted")
    print("SELFTEST_PASS eight targets; original six-string CMake adaptation; cold/deep/partial/evaluator/include dependencies; same four-architecture flag gate; no build/GPU/holdout")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("versions",nargs="*")
    parser.add_argument("--build",action="store_true",help="explicitly configure/build; default prepares sources only")
    parser.add_argument("--label",default="final-targets",help="unique immutable compile-log label")
    parser.add_argument("--selftest",action="store_true")
    args=parser.parse_args()
    if args.selftest: selftest(); return
    require(bool(args.versions) and len(args.versions)==len(set(args.versions)),"supply distinct version names")
    for name in [args.label,*args.versions]: require(bool(re.fullmatch(r"[A-Za-z0-9_-]+",name)),"invalid label/version")
    prepared=prepare_all(ROOT,args.versions)
    if args.build: build_all(ROOT,args.versions,prepared,args.label)
    else: print("FINAL_TARGETS_PREPARED versions="+",".join(args.versions)+" configure_build_GPU_executed=False")


if __name__=="__main__":
    main()
