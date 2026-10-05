#!/usr/bin/env python3
"""Independent read-only recomputation: exact frozen plan, raw logs and .exit.

Does not import final_paired.py or execute commands. An optional paired-results
comparison is read only AFTER the independent raw-log recomputation.
"""
import argparse
from collections import defaultdict
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path
import re
import statistics
import struct
from collections import Counter

ROOT = Path(__file__).resolve().parents[1]
BASELINE_SHA = "55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0"
# The frozen public template and the established formal Release build have
# different CMake sources. Bind each provenance separately; equality between
# them would incorrectly reject the unchanged formal control and its targets.
FORMAL_CMAKE_SHA = "16854971592e6722b1649be6b0289bb1d16dc45b116767b82a87d232ab62bd1a"
PUBLIC_TEMPLATE_CMAKE_SHA = "335096051f3da93799c3d7e5df7f8733629add7ee0befc62a1f1df1374fc861c"
ARCHES = {"gfx906", "gfx926", "gfx928", "gfx936"}
TARGETS = {"test_spmm": ("测试代码/build", "测试代码"), "precision_bench": ("precision_bench-build", "precision_bench-src"), "stage3_validate": ("stage3_validate-build", "stage3_validate-src"), "stage3_dynamic_bench": ("stage3_dynamic_bench-build", "stage3_dynamic_bench-src"), "frontier_validate": ("frontier_validate-build", "frontier_validate-src"), "frontier_deep_validate": ("frontier_deep_validate-build", "frontier_deep_validate-src"), "frontier_partial_validate": ("frontier_partial_validate-build", "frontier_partial_validate-src"), "probe_cold_call": ("cold-build", "cold-src")}

ROUNDS = tuple(range(1, 7))
PRECISION = "precision_event_batch"
ORIGINAL = "original_single_file_rounded_event_batch"
PRIMARY = "geomean_of_per_case_median_paired_speedups_public_fixed_precision"
TIMING_PANELS = {
    "public-fixed": ("precision", 6), "public-random": ("precision", 6),
    "tuning16": ("precision", 16), "holdout12": ("precision", 12),
    "regression28": ("precision", 28), "previous-deep28": ("precision", 28),
    "secondary-shared12": ("precision", 12), "public-original-single": ("original", 6),
    "dynamic-public8": ("dynamic", 8), "dynamic-stage3-56": ("dynamic", 56),
    "cold-N40": ("cold", 1), "cold-uniformN512": ("cold", 1),
}
GATE_COUNTS = {"public6-gate": 6, "tuning16-gate": 16, "holdout12-gate": 12,
               "regression28-gate": 28, "previous-deep28-gate": 28,
               "secondary-shared12-gate": 12, "numerical14-gate": 14}
FLOAT = r"([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)"
DYNAMIC = re.compile(r"^TIMING_DYNAMIC repeat=(\d+) frame=(\d+) case=(.+?) nnz=(\d+) "
                     r"event_us=" + FLOAT + r" instrumented_call_wait_wall_us=" + FLOAT +
                     r" serial_call_wait_wall_us=" + FLOAT + r"$")
PASS = re.compile(r"^VALIDATION_PASS static_cases=(\d+) dynamic_frames=(\d+) default_suite=([01])$")


def ensure(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def close(a, b):
    return math.isclose(a, b, rel_tol=2e-12, abs_tol=1e-10)


def positive(value, context):
    ensure(isinstance(value, (int, float)) and not isinstance(value, bool), context + ": nonnumeric value")
    ensure(math.isfinite(value) and value > 0, context + ": invalid timing")
    return float(value)


def geo(values):
    values = list(values)
    ensure(bool(values) and all(v > 0 and math.isfinite(v) for v in values), "invalid geometric mean input")
    # Independent from frozen summary's statistics.mean.
    return math.exp(math.fsum(math.log(v) for v in values) / len(values))


def spread(values):
    values = list(values)
    avg = math.fsum(values) / len(values)
    std = math.sqrt(math.fsum((v - avg) ** 2 for v in values) / len(values))
    middle = statistics.median(values)
    return dict(raw=values, median=middle, mean=avg, minimum=min(values), maximum=max(values),
                population_stdev=std, coefficient_of_variation=std / avg,
                relative_range=(max(values) - min(values)) / middle)


def flags(path):
    fields = {}
    for line in Path(path).read_text().splitlines():
        if " = " in line:
            key, value = line.split(" = ", 1)
            if key.endswith(("_FLAGS", "_DEFINES")):
                fields[key] = value
    ensure(bool(fields), "flags missing: " + str(path))
    ensure(set(re.findall(r"--offload-arch=(gfx\d+)", " ".join(fields.values()))) == ARCHES,
           "four architecture flags differ: " + str(path))
    return fields


def verify_frozen_artifacts(directory, plan, artifact_roots):
    """Byte checks only. Never execute a binary or import any frozen runner."""
    roots = [Path(p).resolve() for p in artifact_roots] + [directory / "artifacts", ROOT]
    deep = ROOT.parent / "deep-round-20261003-103108"
    aliases = {"package": deep / "package", "previous-deep-data": deep / "data",
               "regression-data": deep / "regression-data", "numerics": deep / "numerics"}
    checked = {}

    def resolve(relative, expected):
        ensure(not Path(relative).is_absolute() and ".." not in Path(relative).parts, "unsafe frozen relative path")
        ensure(re.fullmatch(r"[0-9a-f]{64}", expected) is not None, "invalid frozen SHA")
        possibilities = [root / relative for root in roots]
        parts = Path(relative).parts
        if parts[0] in aliases:
            possibilities.append(aliases[parts[0]].joinpath(*parts[1:]))
        if relative == "regression-sha256-manifest.json":
            possibilities.append(deep / relative)
        available = [(p, sha(p)) for p in possibilities if p.is_file()]
        matching = [p for p, h in available if h == expected]
        ensure(bool(matching), "missing/mismatched frozen bytes: " + relative +
               (" available=" + str([str(p) for p, _ in available]) if available else ""))
        checked[relative] = dict(path=str(matching[0]), sha256=expected)
        return matching[0]

    for relative, expected in plan["snapshots"].items():
        resolve(relative, expected)
    for relative, expected in plan["data_sha256"].items():
        resolve(relative, expected)
    protocol = load(resolve("protocol.json", plan["protocol_sha256"]))
    ensure(protocol["baseline"] == "current_control" and protocol["baseline_sha256"] == BASELINE_SHA and
           protocol["final_pairs"] == 6 and protocol["final_iters"] == 200,
           "frozen protocol baseline/rounds/iterations differ")
    ensure(protocol["primary_metric"] in (PRIMARY, "public6 eachcase same-round paired median speeds then equalcase geomean"),
           "frozen primary formula differs")
    ensure(plan["snapshots"]["protocol.json"] == plan["protocol_sha256"], "protocol SHA not bound to snapshots")
    targets = dict(TARGETS)
    if plan.get("extra_correctness_gate"):
        targets["stage4_validate"] = ("stage4_validate-build", "stage4_validate-src")
    vectors = []
    for version, expected_source in ((plan["control"], plan["selection"]["control_sha256"]),
                                     (plan["winner"], plan["selection"]["winner_sha256"])):
        prefix = "versions/" + version + "/"
        source = prefix + "测试代码/solution_template.hip"
        ensure(plan["snapshots"][source] == expected_source, "selected source snapshot differs")
        prepared_name, built_name = prefix + "final-targets-prepared.json", prefix + "final-targets-built.json"
        prepared = load(resolve(prepared_name, plan["snapshots"][prepared_name]))
        built = load(resolve(built_name, plan["snapshots"][built_name]))
        ensure(set(prepared["targets"]) == set(built["targets"]) == set(TARGETS), "eight build/preparation targets differ")
        ensure(prepared["source_sha256"] == built["source_sha256"] == expected_source,
               "source differs from prepared/built provenance")
        ensure(built["all_target_flags_equal"] is True and built["architectures"] == sorted(ARCHES),
               "build provenance flags/architectures differ")
        ensure(built["prepared_manifest_sha256"] == sha(resolve(prepared_name, plan["snapshots"][prepared_name])),
               "preparation/build link SHA differs")
        for relative, expected in prepared["inputs_sha256"].items():
            resolve(relative, expected)
        ensure(set(built["snapshots"]) == {prefix + build + "/" + target for target, (build, _) in TARGETS.items()},
               "eight built binary snapshots differ")
        for relative, expected in built["snapshots"].items():
            ensure(plan["snapshots"][relative] == expected, "binary not bound to final plan")
            resolve(relative, expected)
        formal_cmake_name = prefix + "测试代码/CMakeLists.txt"
        ensure(plan["snapshots"][formal_cmake_name] == FORMAL_CMAKE_SHA,
               "original target CMake differs from established formal control CMake")
        ensure(prepared["inputs_sha256"].get(formal_cmake_name) == FORMAL_CMAKE_SHA,
               "prepared original CMake not bound to established formal control CMake")
        original_cmake = resolve(formal_cmake_name, FORMAL_CMAKE_SHA).read_text()
        ensure(original_cmake.count("test_spmm") == 6, "original CMake six-name structure differs")
        for target, (build, source_dir) in targets.items():
            for suffix in (build + "/" + target, build + "/CMakeFiles/" + target + ".dir/flags.make", source_dir + "/CMakeLists.txt"):
                ensure(prefix + suffix in plan["snapshots"], "target source/binary/flags snapshot absent: " + target)
            flag_name = prefix + build + "/CMakeFiles/" + target + ".dir/flags.make"
            vector = flags(resolve(flag_name, plan["snapshots"][flag_name]))
            ensure(vector == built["flags"], "actual target flags differ from built provenance")
            vectors.append(vector)
            cmake_name = prefix + source_dir + "/CMakeLists.txt"
            actual_cmake = resolve(cmake_name, plan["snapshots"][cmake_name]).read_text()
            ensure(actual_cmake == (original_cmake if target == "test_spmm" else original_cmake.replace("test_spmm", target)),
                   "target CMake differs beyond six-name rename")
        for protected in ("ns_spmm.h", "test_spmm.hip", "run_all.sh"):
            manifest = load(resolve("source-manifest.json", plan["data_sha256"]["source-manifest.json"]))
            ensure(plan["snapshots"][prefix + "测试代码/" + protected] == manifest["测试代码/" + protected],
                   "protected evaluator/interface/script differs")
    ensure(all(v == vectors[0] for v in vectors), "target/side compile flags differ")
    # Check the frozen manifest bindings without opening any timing result.
    for manifest, base in (("data/sha256-manifest.json", "data/"), ("shared-holdout/sha256-manifest.json", "shared-holdout/")):
        mapping = load(resolve(manifest, plan["data_sha256"][manifest]))
        ensure(isinstance(mapping, dict), "SHA manifest schema differs")
        for relative, expected in mapping.items():
            ensure(plan["data_sha256"].get(base + relative) == expected, "dataset manifest not bound to plan")
    numerical = load(resolve("numerics/manifest.json", plan["data_sha256"]["numerics/manifest.json"]))
    ensure(len(numerical) == 14, "numerical14 manifest count differs")
    for name, row in numerical.items():
        ensure(plan["data_sha256"].get("numerics/" + name) == row["sha256"], "numeric SHA binding differs")
    public_manifest = load(resolve("source-manifest.json", plan["data_sha256"]["source-manifest.json"]))
    ensure(len(public_manifest) == 20, "original public-package manifest count differs")
    ensure(public_manifest["测试代码/CMakeLists.txt"] == PUBLIC_TEMPLATE_CMAKE_SHA,
           "protected public template CMake SHA differs")
    for name, expected in public_manifest.items():
        resolve("package/" + name, expected)
    previous = load(resolve("previous-deep-data/manifest.json", plan["data_sha256"]["previous-deep-data/manifest.json"]))
    previous_rows = [row for row in previous["cases"] if row["panel"] in ("tuning", "holdout")]
    ensure(Counter(row["panel"] for row in previous_rows) == {"tuning": 16, "holdout": 12}, "previous exposed28 panel count differs")
    for row in previous_rows:
        ensure(plan["data_sha256"].get("previous-deep-data/" + row["file"]) == row["sha256"], "previous panel data binding differs")
    shared_spec = load(resolve("shared-holdout/spec.json", plan["data_sha256"]["shared-holdout/spec.json"]))
    shared_manifest = load(resolve("shared-holdout/manifest.json", plan["data_sha256"]["shared-holdout/manifest.json"]))
    ensure(shared_spec["case_count"] == shared_manifest["case_count"] == 12 and
           shared_spec["role"] == shared_manifest["role"] == "secondary_sealed_mechanism_holdout" and
           shared_spec["primary_holdout_unchanged"] == "data/holdout", "shared secondary provenance differs")
    ensure(shared_manifest["spec_sha256"] == plan["data_sha256"]["shared-holdout/spec.json"] and
           shared_spec["generator_sha256"] == plan["snapshots"]["scripts/generate_shared_holdout.py"] and
           shared_spec["reused_data_common_sha256"] == plan["snapshots"]["scripts/data_common.py"], "shared generator/spec/common binding differs")
    for relative, expected in plan["shared_holdout_provenance"].items():
        ensure((plan["snapshots"] | plan["data_sha256"])[relative] == expected, "shared frozen provenance differs")
    for row in shared_manifest["cases"]:
        ensure(plan["data_sha256"]["shared-holdout/" + row["file"]] == row["sha256"], "shared per-case SHA differs")
    # Dataset dimensions are checked independently against gate logs below.
    dimensions = {}
    for relative, expected in plan["data_sha256"].items():
        if relative.endswith(".bin"):
            path = resolve(relative, expected)
            with path.open("rb") as stream:
                header = stream.read(40)
            ensure(len(header) == 40, "dataset header truncated")
            magic, version, M, K, N, nnz = struct.unpack("<iiqqqq", header)
            ensure(magic == 0x5053534E and version == 1 and min(M, K, N, nnz) >= 0, "dataset header invalid")
            dimensions[str(Path(plan["execution_root"]) / relative)] = (M, K, N, nnz)
    return dict(verified=True, roots=[str(p) for p in roots], checked_files=checked,
                cmake_provenance=dict(formal_sha256=FORMAL_CMAKE_SHA,
                                      public_template_sha256=PUBLIC_TEMPLATE_CMAKE_SHA,
                                      distinct_sources=True, public_package_files=20,
                                      all_target_cmake_renames_and_flags_equal=True),
                selection_copy_sha256=sha(directory / "selection-before-holdout.json"),
                selection_original_file_sha256_declared=plan["selection_file_sha256"], dimensions=dimensions), resolve


def validate_plan(directory):
    plan_path = directory / "plan.json"
    ensure(sha(plan_path) == (directory / "plan.sha256").read_text().strip(), "frozen plan SHA differs")
    plan = load(plan_path)
    ensure(plan["rounds"] == 6 and plan["iters"] == 200, "six rounds x200 not frozen")
    ensure(plan["primary_metric"] == PRIMARY and plan["primary_panel"] == "public-fixed", "primary metric changed")
    ensure(plan["independent_acceptance_panel"] == "holdout12", "independent holdout scope changed")
    ensure(plan["control"] == "current_control" and plan["winner"] != plan["control"], "invalid pair")
    ensure(re.fullmatch(r"[A-Za-z0-9_-]+", plan["winner"]) is not None, "unsafe winner name")
    selection = load(directory / "selection-before-holdout.json")
    ensure(selection == plan["selection"], "selection copy differs from frozen plan")
    ensure(selection["dispatch_frozen"] is True and selection["holdout_not_used_for_selection"] is True,
           "frozen-before-holdout declaration missing")
    ensure(isinstance(selection.get("guard_summary"), str) and selection["guard_summary"].strip(), "guard rationale not frozen")
    ensure(selection["winner_version"] == plan["winner"] and selection.get("primary_metric", PRIMARY) in (PRIMARY, "public6 eachcase same-round paired median speeds then equalcase geomean"),
           "selection winner/metric differs")
    for key in ("control_sha256", "winner_sha256"):
        ensure(re.fullmatch(r"[0-9a-f]{64}", selection[key]) is not None, "invalid source SHA")
    ensure(selection["control_sha256"] == BASELINE_SHA,
           "control no longer audited current_control")
    ensure(plan["correctness_gate_target"] == "stage3_validate", "original strong gate absent")
    extra = plan.get("extra_correctness_gate")
    ensure(extra in (None, "stage4_validate"), "unknown extra gate")
    root = Path(plan["execution_root"])
    for version, source_sha in ((plan["control"], selection["control_sha256"]),
                                (plan["winner"], selection["winner_sha256"])):
        ensure(plan["snapshots"][f"versions/{version}/测试代码/solution_template.hip"] == source_sha,
               "selection source SHA differs from snapshot")
    if extra:
        ensure("validation/stage4_validate.hip" in plan["snapshots"], "stage4 source not snapshotted")
        for v in (plan["control"], plan["winner"]):
            ensure(f"versions/{v}/stage4_validate-build/stage4_validate" in plan["snapshots"], "stage4 binary not frozen")
    for name, digest in plan["data_sha256"].items():
        ensure(not Path(name).name.startswith("._"), "AppleDouble metadata frozen as dataset")
        ensure(re.fullmatch(r"[0-9a-f]{64}", digest) is not None, "invalid dataset SHA")
    ensure(sum(name.endswith(".bin") for name in plan["data_sha256"]) == 124, "frozen binary input count differs")
    ensure(plan["secondary_shared_holdout_panel"] == "secondary-shared12" and plan["known_regression_panels"] == ["regression28", "previous-deep28"], "secondary/known regression panel semantics differ")
    tasks = plan["tasks"]
    ensure(len({t["id"] for t in tasks}) == len(tasks), "duplicate task ID")
    timing = [t for t in tasks if t["round"] > 0]
    ensure(len(timing) == 144, "timing count differs from 12 panels x6 pairs")
    fixed = None
    for r in ROUNDS:
        order = [plan["control"], plan["winner"]] if r % 2 else [plan["winner"], plan["control"]]
        for panel, (kind, count) in TIMING_PANELS.items():
            pair = [t for t in tasks if t["round"] == r and t["panel"] == panel]
            ensure([t["version"] for t in pair] == order, f"unbalanced/missing pair: r{r}/{panel}")
            ensure(all(t["kind"] == kind and t["expected_cases"] == count for t in pair), "panel scope/count differs")
            ensure(pair[0]["files"] == pair[1]["files"], f"pair file orders differ: r{r}/{panel}")
            if panel == "public-fixed":
                ensure(fixed is None or pair[0]["files"] == fixed, "fixed public order changed")
                fixed = pair[0]["files"]
            for t in pair:
                ensure(t["id"] == f"r{r:02d}-{panel}-{t['version']}", "task ID differs from round/panel/version")
                names = [Path(p).name for p in t["files"]]
                ensure(len(names) == len(set(names)) and all(not p.startswith("._") for p in names), "duplicate/sidecar dataset")
                for path in t["files"]:
                    ensure(str(Path(path).relative_to(root)) in plan["data_sha256"], "task input not SHA-frozen")
                if kind in ("precision", "original", "cold"):
                    ensure(len(names) == count, "static input count differs")
                if kind == "precision":
                    ensure(t["command"][1:] == ["200"] + t["files"], "precision args differ")
                    ensure(t["command"][0] == str(root / "versions" / t["version"] / "precision_bench-build/precision_bench"), "precision executable differs")
                if kind == "cold":
                    ensure(t["command"][1:] == t["files"], "cold args differ")
                    ensure(t["command"][0] == str(root / "versions" / t["version"] / "cold-build/probe_cold_call"), "cold executable differs")
                if kind == "original":
                    ensure(t["command"] == ["bash", str(root / "versions" / t["version"] / "测试代码/run_all.sh")] and
                           t["cwd"] == str(root / "versions" / t["version"] / "测试代码"), "original entry/cwd differs")
                if kind == "dynamic":
                    expected_command = ([str(root / "versions" / t["version"] / "stage3_validate-build/stage3_validate"),
                                         "--dynamic-dir", str(root / "package/数据集/dynamic"), "--timing", "--dynamic-repeats", "3"]
                                        if panel == "dynamic-public8" else
                                        [str(root / "versions" / t["version"] / "stage3_dynamic_bench-build/stage3_dynamic_bench")])
                    ensure(t["command"] == expected_command, "dynamic command/repeats differ")
    ensure({t["round"] for t in timing} == set(ROUNDS), "round range differs")
    ensure({t["panel"] for t in timing} == set(TIMING_PANELS), "unknown timing scope")
    ensure([t["round"] for t in tasks] == sorted(t["round"] for t in tasks), "rounds interleaved")
    gates = [t for t in tasks if t["round"] == 0]
    expected_gates = set(GATE_COUNTS) | {"suite111-dynamic56-offset90", "frontier324", "frontier-deep312", "frontier-partial216"} | ({"extra-stage4"} if extra else set())
    ensure(len(gates) == 2 * len(expected_gates), "correctness process count differs")
    ensure(len(tasks) == 166 + (2 if extra else 0), "core task count differs")
    for version in (plan["control"], plan["winner"]):
        subset = [t for t in gates if t["version"] == version]
        ensure({t["panel"] for t in subset} == expected_gates, "required gate absent")
        for t in subset:
            ensure(t["kind"] == "gate", "r0 task is not gate")
            if t["panel"] in GATE_COUNTS:
                ensure(t["expected_cases"] == GATE_COUNTS[t["panel"]] == len(t["files"]), "gate count differs")
                ensure(t["command"][1:] == [x for p in t["files"] for x in ("--dataset", p)], "gate args differ")
                ensure(t["command"][0] == str(root / "versions" / version / "stage3_validate-build/stage3_validate"), "custom gate executable differs")
                ensure(all(str(Path(p).relative_to(root)) in plan["data_sha256"] for p in t["files"]), "gate input not SHA-frozen")
            else:
                target = {"suite111-dynamic56-offset90": "stage3_validate", "frontier324": "frontier_validate",
                          "frontier-deep312": "frontier_deep_validate", "frontier-partial216": "frontier_partial_validate",
                          "extra-stage4": "stage4_validate"}[t["panel"]]
                ensure(t["command"] == [str(root / "versions" / version / (target + "-build") / target)] and
                       t["files"] == [] and t["expected_cases"] == 0, "full-suite gate command/count differs")
    groups = plan["secondary_groups"]
    ensure(set(groups) == {"public_N512_two", "public_Nle256_four", "public_N40_separate"}, "secondary groups changed")
    ensure(tuple(map(len, (groups["public_N512_two"], groups["public_Nle256_four"], groups["public_N40_separate"]))) == (2, 4, 1), "secondary counts differ")
    ensure(set(groups["public_N512_two"]).isdisjoint(groups["public_Nle256_four"]), "changed/unchanged overlap")
    ensure(set(groups["public_N512_two"] + groups["public_Nle256_four"]) == {Path(p).name for p in fixed}, "secondary groups do not partition public6")
    ensure(groups["public_N40_separate"] == ["misaligned_250x130x40_d30.bin"], "N40 group changed")
    return plan


def evidence(directory, task):
    name = task["id"]
    log, exit_file, command_file = [directory / (name + suffix) for suffix in (".log", ".exit", ".command.json")]
    ensure(exit_file.read_text().strip() == "0", name + ": process failed/incomplete")
    meta = load(command_file)
    ensure(meta["exit_code"] == 0 and meta["log_sha256"] == sha(log), name + ": log SHA/exit mismatch")
    for key in ("id", "version", "panel", "kind", "round", "command", "cwd", "files", "expected_cases"):
        ensure(meta[key] == task[key], name + ": provenance mismatch: " + key)
    ensure(meta["environment_overrides"] == {"LC_ALL": "C", "BENCH_ITERS": "200"}, name + ": environment differs")
    begin, end = [datetime.fromisoformat(meta[k]) for k in ("started_utc", "finished_utc")]
    ensure(begin <= end, name + ": timestamps reversed")
    lines = log.read_text(encoding="utf-8").splitlines()
    ensure(lines and lines[0] == f"VERSION {task['version']} PANEL {task['panel']} LABEL final-r{task['round']} ITERS 200", name + ": identity mismatch")
    return lines, meta, begin, end


def pass_summary(lines, expected, name):
    matches = [PASS.fullmatch(line) for line in lines if line.startswith("VALIDATION_PASS ")]
    ensure(len(matches) == 1 and matches[0] is not None, name + ": validation summary missing/duplicate/malformed")
    ensure(tuple(map(int, matches[0].groups())) == expected, name + ": validation counts differ")


STATIC_RECORD = re.compile(r"^PASS case=(\S+) M=(\d+) K=(\d+) N=(\d+) nnz=(\d+) max_error=" + FLOAT + r" tolerance=" + FLOAT + r"$")
FRONTIER_DYNAMIC = re.compile(r"^PASS frontier_dynamic_frame=(\d+) case=(\S+) M=(\d+) K=(\d+) N=(\d+) nnz=(\d+) max_error=" + FLOAT + r" tolerance=" + FLOAT + r" same_addresses=1$")


def correctness_record(line, regex, name):
    match = regex.fullmatch(line)
    ensure(match is not None, name + ": malformed correctness record: " + line)
    error, tolerance = map(float, match.groups()[-2:])
    ensure(math.isfinite(error) and math.isfinite(tolerance) and 0 <= error <= tolerance and tolerance > 0,
           name + ": nonfinite/failed error tolerance")
    return match.groups()


def frontier_gate(lines, panel, name):
    config = {
        "frontier324": ("FRONTIER", 76, 228, 324, (128, 256, 132), (9, 15, 16, 17), "frontier", " original_stage3_separate=1"),
        "frontier-deep312": ("FRONTIER_DEEP", 72, 216, 312, (128, 256, 132, 192), (9, 16, 17), "frontier_deep", " original_stage3_separate=1 original_frontier324_separate=1"),
        "frontier-partial216": ("FRONTIER_PARTIAL", 40, 120, 216, (128, 256), tuple(range(10, 16)), "frontier_partial", " original_stage3_separate=1 original_frontier324_separate=1 original_frontier312_separate=1"),
    }
    marker, static, launches, total, widths, heights, prefix, suffix = config[panel]
    expected_marker = (f"{marker}_VALIDATION_PASS static_cases={static} static_launches={launches} dynamic_suites=12 "
                       f"dynamic_frames=96 total_checked_launches={total}" + suffix)
    ensure(lines.count(expected_marker) == 1 and sum(s.startswith(marker + "_VALIDATION_PASS ") for s in lines) == 1,
           name + ": frontier exact PASS marker/counts missing/duplicate")
    ensure(sum(s.startswith("DEVICE ") and "warpSize=" in s for s in lines) == 1,
           name + ": device execution marker missing (host spec is insufficient)")
    records = [correctness_record(s, STATIC_RECORD, name) for s in lines if s.startswith("PASS case=")]
    names = [r[0] for r in records]
    ensure(len(names) == len(set(names)) == static, name + ": frontier static records missing/duplicate")
    expected_names = set()
    if panel == "frontier324":
        expected_names |= {f"{prefix}_{kind}_M{M}_N{N}" for N in widths for M in heights
                           for kind in ("exact_distinct", "mixed_empty", "all_empty", "K1_duplicates")}
        expected_names |= {f"frontier_chunk_degree{degree}_N{N}" for N in (128, 256)
                           for degree in (1, 3, 4, 5, 7, 8, 9, 15, 16, 17, 31, 32, 33)}
        expected_names |= {f"frontier_ordered_cancel4099_N{N}" for N in (128, 256)}
    else:
        degrees = (63, 64, 65, 127, 128, 129) if panel == "frontier-deep312" else (64, 65, 129)
        expected_names |= {f"{prefix}_exact_distinct_degree{degree}_M{M}_N{N}"
                           for N in widths for M in heights for degree in degrees}
        if panel == "frontier-partial216":
            expected_names |= {f"frontier_partial_order_{kind}16384_M10_N{N}"
                               for N in (128, 256) for kind in ("loss", "overflow")}
    ensure(set(names) == expected_names, name + ": frontier static fixture names differ")
    for fields in records:
        case, M, K, N, nnz = fields[:5]
        shape = re.search(r"_M(\d+)_N(\d+)$", case)
        if shape:
            ensure((M, N) == shape.groups(), name + ": frontier static named shape differs")
        else:
            width = re.search(r"_N(\d+)$", case)
            ensure(width is not None and N == width.group(1) and M == "17", name + ": frontier chunk/cancel shape differs")
        degree = re.search(r"degree(\d+)", case)
        if degree:
            ensure(int(nnz) == int(M) * int(degree.group(1)), name + ": frontier degree/nnz differs")
        ensure(K == ("1" if "K1_duplicates" in case or "_order_loss16384_" in case or "_order_overflow16384_" in case else "23"),
               name + ": frontier K shape differs")
    dynamic = [correctness_record(s, FRONTIER_DYNAMIC, name) for s in lines if s.startswith("PASS frontier_dynamic_frame=")]
    kinds = ("exact", "fifth_mismatch", "last_mismatch", "exact_numbers_refresh", "rp_nnz_changed",
             "restore_exact", "order_swap", "final_exact_refresh")
    expected_dynamic = {(str(frame), f"{prefix}_dynamic_{kind}_M{M}_N{N}", str(M), "23", str(N))
                        for N in widths for M in heights for frame, kind in enumerate(kinds)}
    identities = [r[:5] for r in dynamic]
    ensure(len(identities) == len(set(identities)) == 96 and set(identities) == expected_dynamic,
           name + ": frontier dynamic IDs/shapes missing/duplicate/drifted")
    suites = [s for s in lines if s.startswith("PASS frontier_same_address_dynamic ")]
    expected_suites = {f"PASS frontier_same_address_dynamic frames=8 M={M} N={N} nondefault_stream=1 finite=1 guards=1 double_cpu=1"
                       for N in widths for M in heights}
    ensure(len(suites) == len(set(suites)) == 12 and set(suites) == expected_suites,
           name + ": frontier finite/guard/stream suite coverage differs")


def parse_log(lines, task):
    """Return (case, scope, value_us, within-process ID, source line)."""
    kind, name = task["kind"], task["id"]
    ensure(not any(s.startswith(("FAIL ", "FAIL:", "CHECK_FAILED", "ERROR ")) for s in lines), name + ": failure printed")
    rows = []
    if kind == "precision":
        records = [(i, json.loads(s[10:])) for i, s in enumerate(lines, 1) if s.startswith("PRECISION ")]
        ensure(len(records) == task["expected_cases"], name + ": precision row count differs")
        ensure([r["file"] for _, r in records] == task["files"], name + ": file/order differs from frozen command")
        ensure(len({r["file"] for _, r in records}) == len(records), name + ": duplicate precision case")
        for line, raw in records:
            ensure(raw["iters"] == 200, name + ": iters differ")
            positive(raw["baseline_ms"], name + ": baseline")
            rows.append((Path(raw["file"]).name, PRECISION, positive(raw["candidate_ms"], name) * 1000, 0, line))
    elif kind == "original":
        ensure(lines.count("ALL PUBLIC TESTS PASSED") == 1, name + ": original success missing")
        ensure(any("静态数据性能（200 次）" in s for s in lines), name + ": original iters not 200")
        correctness = [s for s in lines if "正确性汇总:" in s]
        ensure(len(correctness) == 15 and sum("4/4 通过" in s for s in correctness) == 1 and
               sum("1/1 通过" in s for s in correctness) == 14, name + ": original18/18 checks missing")
        current = None
        for i, line in enumerate(lines, 1):
            case = re.match(r"^\[case\] (.+?)\s+M=", line)
            if case:
                current = Path(case.group(1)).name
            timing = re.search(r"性能: ns_spmm=" + FLOAT + r" ms", line)
            if timing:
                ensure(current is not None, name + ": timing has no case")
                rows.append((current, ORIGINAL, positive(float(timing.group(1)), name) * 1000, 0, i))
        ensure(len(rows) == 6 and [r[0] for r in rows] == [Path(p).name for p in task["files"]], name + ": original coverage/order differs")
    elif kind == "dynamic":
        count = task["expected_cases"]
        triples, identities = {}, {}
        for i, line in enumerate(lines, 1):
            if not line.startswith("TIMING_DYNAMIC "):
                continue
            match = DYNAMIC.fullmatch(line)
            ensure(match is not None, name + ": malformed dynamic timing")
            rep, frame, case, nnz, event, wall, serial = match.groups()
            rep, frame, nnz = int(rep), int(frame), int(nnz)
            ensure((rep, frame) not in triples, name + ": duplicate dynamic repeat/frame")
            triples[(rep, frame)] = (case, nnz)
            ensure(frame not in identities or identities[frame] == (case, nnz), name + ": frame identity changed between repeats")
            identities[frame] = (case, nnz)
            for scope, value in (("dynamic_event", event), ("dynamic_instrumented_wall", wall), ("dynamic_serial_call_wait", serial)):
                rows.append((case, scope, positive(float(value), name), rep, i))
        ensure(set(triples) == {(rep, frame) for rep in range(3) for frame in range(count)}, name + ": dynamic IDs incomplete")
        ensure(len({v[0] for v in identities.values()}) == count, name + ": dynamic case names not unique")
        checked = [re.fullmatch(r"PASS dynamic_frame=(\d+) case=(\S+) nnz=(\d+) max_error=" + FLOAT, s)
                   for s in lines if s.startswith("PASS dynamic_frame=")]
        ensure(len(checked) == count and all(m is not None for m in checked), name + ": dynamic correctness records incomplete")
        checked_ids = [int(m.group(1)) for m in checked]
        ensure(checked_ids == list(range(count)), name + ": dynamic correctness IDs duplicate/drifted")
        for m in checked:
            ensure((m.group(2), int(m.group(3))) == identities[int(m.group(1))], name + ": dynamic correctness/timing identity differs")
            error = float(m.group(4))
            ensure(math.isfinite(error) and error >= 0, name + ": dynamic nonfinite error")
        pass_summary(lines, (0, count, 0), name)
    elif kind == "cold":
        case = Path(task["files"][0]).name
        tags = defaultdict(list)
        for i, line in enumerate(lines, 1):
            for tag in ("COLD_PREPARATION", "FIRST_CALL", "WARMUP_CALL", "STEADY_CALL", "COLD_SUMMARY"):
                if line.startswith(tag + " "):
                    tags[tag].append((i, json.loads(line[len(tag) + 1:])))
        ensure(len(tags["COLD_PREPARATION"]) == len(tags["FIRST_CALL"]) == len(tags["COLD_SUMMARY"]) == 1, name + ": cold boundary missing/duplicate")
        prep_line, prep = tags["COLD_PREPARATION"][0]
        ensure(prep["file"] == task["files"][0] and prep["warmup"] == 5 and prep["steady_iterations"] == 200 and
               prep["nondefault_nonblocking_stream"] is True and prep["no_prior_operator_launch"] is True, name + ": first-call contract differs")
        for key in ("runtime_and_stream_init_us", "device_allocation_us", "external_H2D_and_dirty_C_us"):
            rows.append((case, key, positive(prep[key], name), 0, prep_line))
        for tag, expected in (("FIRST_CALL", [0]), ("WARMUP_CALL", list(range(5))), ("STEADY_CALL", list(range(200)))):
            ensure([r["iteration"] for _, r in tags[tag]] == expected, name + ": cold IDs incomplete/repeated")
            for i, raw in tags[tag]:
                ensure(raw["finite"] is True and raw["guards"] is True and math.isfinite(raw["max_abs_error"]) and
                       math.isfinite(raw["tolerance"]) and 0 <= raw["max_abs_error"] <= raw["tolerance"], name + ": finite/guard/error verification missing")
                timing = positive(raw["call_wait_us"], name)
                if tag != "WARMUP_CALL":
                    rows.append((case, "first_call_wait" if tag == "FIRST_CALL" else "cold_probe_steady_serial_call_wait", timing, raw["iteration"], i))
        _, summary = tags["COLD_SUMMARY"][0]
        ensure(summary["pass"] is True and summary["validated_calls"] == 206 and summary["file"] == task["files"][0], name + ": cold summary differs")
        steady = [r["call_wait_us"] for _, r in tags["STEADY_CALL"]]
        expected = {"first_call_wait_us": tags["FIRST_CALL"][0][1]["call_wait_us"],
                    "steady_median_call_wait_us": statistics.median(steady), "steady_mean_call_wait_us": math.fsum(steady) / 200,
                    "steady_min_call_wait_us": min(steady), "steady_max_call_wait_us": max(steady)}
        ensure(all(close(summary[k], v) for k, v in expected.items()), name + ": cold summary differs from raw calls")
    elif kind == "gate":
        if task["panel"] in ("frontier324", "frontier-deep312", "frontier-partial216"):
            frontier_gate(lines, task["panel"], name)
        elif task["panel"] == "suite111-dynamic56-offset90":
            pass_summary(lines, (111, 56, 1), name)
            # Alignment and stream probes also print PASS case. Count the
            # static phase before its first dynamic frame, not the whole log.
            dynamic_start = next((i for i, s in enumerate(lines) if s.startswith("PASS dynamic_frame=")), len(lines))
            ensure(sum(s.startswith("PASS case=") for s in lines[:dynamic_start]) == 111, name + ": static correctness records incomplete")
            static = [correctness_record(s, STATIC_RECORD, name) for s in lines[:dynamic_start] if s.startswith("PASS case=")]
            ensure(len({r[0] for r in static}) == 111, name + ": static correctness names duplicate")
            all_checked = [correctness_record(s, STATIC_RECORD, name) for s in lines if s.startswith("PASS case=")]
            checked_names = Counter(r[0] for r in all_checked)
            expected_names = Counter(r[0] for r in static)
            expected_names.update({f"alignment_probe_N{N}": 15 for N in (4, 40, 128, 260, 384, 516)})
            expected_names.update({f"stream_old_{side}_N{N}": 1 for side, widths in
                                   (("A", (65, 64, 512, 260)), ("B", (33, 40, 777, 516))) for N in widths})
            ensure(checked_names == expected_names, name + ": complete static/offset/stream correctness count differs")
            ensure(sum(s.startswith("PASS dynamic_frame=") for s in lines) == 56, name + ": dynamic correctness records incomplete")
            ensure(sum(s.startswith("PASS alignment_probe N=") for s in lines) == 90, name + ": offset correctness records incomplete")
            ensure(any(s.startswith("PASS alignment_probes cases=90") for s in lines), name + ": offset summary missing")
            for tag in ("PASS delayed_nondefault_stream_dependency", "PASS two_independent_nondefault_streams", "PASS default_stream"):
                ensure(sum(s.startswith(tag + " ") for s in lines) == 4, name + ": stream probes incomplete")
            offsets = [s for s in lines if s.startswith("PASS alignment_probe N=")]
            expected_offsets = {f"PASS alignment_probe N={N} B_mod16={B} C_mod16={C} output_guards_relative_to_shifted_C=1"
                                for N in (4, 40, 128, 260, 384, 516) for B in (0, 4, 8, 12) for C in (0, 4, 8, 12) if B or C}
            ensure(len(offsets) == 90 and set(offsets) == expected_offsets,
                   name + ": alignment guard coverage missing/duplicate")
            dynamic = [re.fullmatch(r"PASS dynamic_frame=(\d+) case=(\S+) nnz=(\d+) max_error=" + FLOAT, s)
                       for s in lines if s.startswith("PASS dynamic_frame=")]
            ensure(all(m is not None for m in dynamic) and [int(m.group(1)) for m in dynamic] == list(range(56)) and
                   len({m.group(2) for m in dynamic}) == 56 and
                   all(math.isfinite(float(m.group(4))) and float(m.group(4)) >= 0 for m in dynamic),
                   name + ": strong dynamic IDs/errors differ")
        elif task["panel"] in GATE_COUNTS:
            pass_summary(lines, (task["expected_cases"], 0, 0), name)
            checked = [correctness_record(s, STATIC_RECORD, name)[0] for s in lines if s.startswith("PASS case=")]
            ensure(checked == [Path(p).name for p in task["files"]], name + ": custom correctness file coverage differs")
        else:
            ensure(task["panel"] == "extra-stage4" and sum(s.startswith("VALIDATION_PASS ") for s in lines) == 1, name + ": stage4 success missing")
    else:
        raise ValueError(name + ": unexpected task kind")
    return rows


def recalculate(directory, artifact_roots=()):
    plan = validate_plan(directory)
    frozen_artifacts, resolver = verify_frozen_artifacts(directory, plan, artifact_roots)
    expected_ids = {t["id"] for t in plan["tasks"]} | {f"r{r:02d}-state-before" for r in (0,) + ROUNDS}
    for suffix in (".log", ".exit", ".command.json"):
        observed = {p.name[:-len(suffix)] for p in directory.glob("r*" + suffix)}
        ensure(observed == expected_ids, "raw triplet missing/extra task artifact: " + suffix)
    values = defaultdict(list)
    details, chronology, task_evidence = [], [], []
    prior_finish = datetime.fromisoformat(plan["created_utc"])
    dynamic_identity = {}
    state_records, last_round = [], None
    for task in plan["tasks"]:
        if task["round"] != last_round:
            last_round = task["round"]
            state = dict(id=f"r{last_round:02d}-state-before", version="environment", panel="environment", kind="state",
                         round=last_round, command=["rocm-smi"], cwd=plan["execution_root"], files=[], expected_cases=0)
            _, state_meta, state_start, state_finish = evidence(directory, state)
            ensure(state_start >= prior_finish, "state process overlaps/out of frozen order")
            prior_finish = state_finish
            state_records.append(dict(id=state["id"], start=state_meta["started_utc"], finish=state_meta["finished_utc"],
                                      log_sha256=state_meta["log_sha256"]))
        lines, meta, start, finish = evidence(directory, task)
        ensure(start >= prior_finish, task["id"] + ": tasks overlap/out of frozen order")
        prior_finish = finish
        parsed = parse_log(lines, task)
        if task["kind"] == "gate" and task["panel"] in GATE_COUNTS:
            correct = [STATIC_RECORD.fullmatch(s).groups() for s in lines if s.startswith("PASS case=")]
            for fields, path in zip(correct, task["files"]):
                ensure(tuple(map(int, fields[1:5])) == tuple(frozen_artifacts["dimensions"][path]),
                       task["id"] + ": correctness dimensions differ from frozen data header")
        for case, scope, value, sample, source_line in parsed:
            key = (task["panel"], scope, case, task["round"], task["version"])
            values[key].append(value)
            details.append(dict(task=task["id"], case=case, scope=scope, round=task["round"],
                                version=task["version"], value_us=value, sample=sample, line=source_line))
        if task["kind"] == "dynamic":
            identity = tuple(DYNAMIC.fullmatch(s).groups()[:4] for s in lines if s.startswith("TIMING_DYNAMIC "))
            panel = task["panel"]
            ensure(panel not in dynamic_identity or dynamic_identity[panel] == identity, task["id"] + ": dynamic identities differ across versions/rounds")
            dynamic_identity[panel] = identity
        task_evidence.append(dict(id=task["id"], kind=task["kind"], round=task["round"],
                                  log_sha256=meta["log_sha256"], parsed_values=len(parsed)))
        chronology.append(dict(task=task["id"], start=meta["started_utc"], finish=meta["finished_utc"]))
    cases = []
    for panel, scope, case in sorted({k[:3] for k in values}):
        control, candidate, paired = [], [], []
        for r in ROUNDS:
            a = values[(panel, scope, case, r, plan["control"])]
            b = values[(panel, scope, case, r, plan["winner"])]
            expected = 3 if panel.startswith("dynamic-") else 200 if scope == "cold_probe_steady_serial_call_wait" else 1
            ensure(len(a) == len(b) == expected, f"r{r}/{panel}/{scope}/{case}: sample count differs")
            aa, bb = statistics.median(a), statistics.median(b)
            control.append(aa); candidate.append(bb); paired.append(aa / bb)
        slow = sum(v < 1 / 1.05 for v in paired)
        cases.append(dict(panel=panel, scope=scope, case=case,
                          control_process_medians_us=spread(control), winner_process_medians_us=spread(candidate),
                          paired_speedups=spread(paired), geometric_paired_speedup=geo(paired),
                          ratio_of_median_latencies=statistics.median(control) / statistics.median(candidate),
                          worst_pair_speedup=min(paired), pairs_over_5pct_latency_regression=slow,
                          reproducible_regression_flag=statistics.median(paired) < 1 / 1.05 and slow >= 4))
    panels = []
    for panel, scope in sorted({(c["panel"], c["scope"]) for c in cases}):
        members = [c for c in cases if (c["panel"], c["scope"]) == (panel, scope)]
        per_round = [geo(c["paired_speedups"]["raw"][i] for c in members) for i in range(6)]
        panels.append(dict(panel=panel, scope=scope, cases=len(members),
                           geomean_of_case_median_paired_speedups=geo(c["paired_speedups"]["median"] for c in members),
                           geomean_of_ratios_of_median_latencies=geo(c["ratio_of_median_latencies"] for c in members),
                           paired_round_geomeans=spread(per_round),
                           worst_case_median_paired_speedup=min(c["paired_speedups"]["median"] for c in members),
                           worst_single_pair_speedup=min(c["worst_pair_speedup"] for c in members),
                           reproducible_regressions=[c["case"] for c in members if c["reproducible_regression_flag"]]))
    secondary = []
    for panel, scope in (("public-fixed", PRECISION), ("public-random", PRECISION), ("public-original-single", ORIGINAL)):
        for group, names in plan["secondary_groups"].items():
            members = [c for c in cases if c["panel"] == panel and c["scope"] == scope and c["case"] in names]
            ensure(len(members) == len(names), "secondary group missing case")
            secondary.append(dict(panel=panel, scope=scope, group=group, cases=names,
                                  geomean_of_case_median_paired_speedups=geo(c["paired_speedups"]["median"] for c in members),
                                  paired_round_geomeans=[geo(c["paired_speedups"]["raw"][i] for c in members) for i in range(6)]))
    ensure(len(details) == 13176 and len(cases) == 316 and len(panels) == 24, "raw value/case/scope totals differ")
    round_ledger = []
    for r in ROUNDS:
        own = [t for t in chronology if t["task"].startswith(f"r{r:02d}-")]
        ensure(len(own) == 24, f"r{r}: not twenty-four timing processes")
        round_ledger.append(dict(round=r, version_order="AB" if r % 2 else "BA",
            process_count=len(own), first_start=own[0]["start"], last_finish=own[-1]["finish"],
            complete_panels=list(TIMING_PANELS)))
    return dict(schema_version=1, independently_recomputed=True, no_commands_executed=True,
                auditor_sha256=sha(__file__), plan_sha256=sha(directory / "plan.json"),
                frozen_artifacts=frozen_artifacts,
                selection=plan["selection"], rounds=list(ROUNDS), iters=200, timing_processes=144,
                correctness_processes=sum(t["kind"] == "gate" for t in plan["tasks"]), environment_records=7,
                state_evidence=state_records,
                primary_metric=PRIMARY,
                primary=next(p for p in panels if p["panel"] == "public-fixed" and p["scope"] == PRECISION),
                independent_holdout=next(p for p in panels if p["panel"] == "holdout12" and p["scope"] == PRECISION),
                secondary_shared_holdout=next(p for p in panels if p["panel"] == "secondary-shared12" and p["scope"] == PRECISION),
                panels=panels, cases=cases, secondary=secondary,
                task_evidence=task_evidence, chronological_tasks=chronology, round_ledger=round_ledger, raw_observations=details,
                limitations=["Log timestamps prove only this queue's serialization, not absence of external GPU work.",
                    "Source/binary/flags/data bytes are verified against the frozen plan; evidence still cannot prove no external GPU work.",
                    "Dynamic has3 repeats/frame/process x6 process pairs, not200 independent measurements.",
                    "Original single-file timings retain evaluator rounding and remain a separate scope."])


def compare_summary(result, reference_path):
    """Read the frozen summary only AFTER independent computation."""
    ref = load(reference_path)
    ensure(ref["plan_sha256"] == result["plan_sha256"] and ref["selection"] == result["selection"], "reference uses different freeze")
    diffs = []
    def compare(a, b, path):
        if isinstance(a, dict):
            for key, value in a.items():
                ensure(key in b, "reference missing " + path + "/" + key)
                compare(value, b[key], path + "/" + key)
        elif isinstance(a, list):
            if len(a) != len(b):
                diffs.append(path + ": list size differs")
            else:
                for i, (x, y) in enumerate(zip(a, b)):
                    compare(x, y, path + "/" + str(i))
        elif isinstance(a, (int, float)) and not isinstance(a, bool):
            if not isinstance(b, (int, float)) or not close(a, b):
                diffs.append(path + f": {a!r} != {b!r}")
        elif a != b:
            diffs.append(path + f": {a!r} != {b!r}")
    for key in ("primary", "independent_holdout", "secondary_shared_holdout", "panels", "cases", "secondary"):
        compare(result[key], ref[key], key)
    ensure(len(ref["raw_observations"]) == len(result["raw_observations"]), "reference raw value count differs")
    result["frozen_summary_comparison"] = dict(reference_sha256=sha(reference_path),
        numeric_tolerance="rel2e-12,abs1e-10; independently fsum computed", matched=not diffs, differences=diffs)
    ensure(not diffs, "frozen summary disagrees: " + "; ".join(diffs[:8]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True, help="exact frontier final directory; all raw artifacts required")
    parser.add_argument("--compare-summary", type=Path, help="optional paired-results.json, read AFTER raw recomputation")
    parser.add_argument("--output", type=Path, help="new JSON output; exclusive creation, refuses overwrite")
    parser.add_argument("--artifact-root", type=Path, action="append", default=[], help="additional mirror root containing frozen ROOT-relative sources/binaries/flags/data; strict SHA check")
    args = parser.parse_args()
    try:
        result = recalculate(args.directory, args.artifact_root)
        if args.compare_summary:
            compare_summary(result, args.compare_summary)
        text = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
        if args.output:
            with args.output.open("x", encoding="utf-8") as stream:
                stream.write(text)
            print("INDEPENDENT_AUDIT_PASS", "primary", result["primary"]["geomean_of_case_median_paired_speedups"],
                  "holdout", result["independent_holdout"]["geomean_of_case_median_paired_speedups"],
                  "secondary_shared12", result["secondary_shared_holdout"]["geomean_of_case_median_paired_speedups"],
                  "raw", len(result["raw_observations"]), "output", args.output)
        else:
            print(text, end="")
    except (OSError, ValueError, KeyError, TypeError, StopIteration) as error:
        raise SystemExit("INDEPENDENT_AUDIT_FAIL: " + str(error))


if __name__ == "__main__":
    main()
