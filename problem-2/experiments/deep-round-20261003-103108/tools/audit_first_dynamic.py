#!/usr/bin/env python3
"""Read-only independent audit of n260-first6 (no runner import or execution)."""
import argparse
from collections import defaultdict
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path
import re
import statistics

ROOT = Path(__file__).resolve().parents[1]
NUMBER = r"([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)"
FRAME = re.compile(r"^FIRST_DYNAMIC_FRAME frame=(\d+) case=(\S+) M=(\d+) K=(\d+) N=(\d+) nnz=(\d+)$")
ROW = re.compile(r"^FIRST_DYNAMIC repeat=(\d+) frame=(\d+) case=(\S+) nnz=(\d+) "
                 r"call_wait_us=" + NUMBER + r" finite=([01]) guards=([01]) max_error=" +
                 NUMBER + r" tolerance=" + NUMBER + r"$")
EXPECTED_PROTOCOL = {
    "source_frames": "56", "selected_frames": "4", "repeats": "200", "warmup": "5",
    "source_order": "frozen_original", "allocation_capacities": "all56",
    "nondefault_nonblocking_stream": "1",
    "scope": "first_ns_spmm_plus_passed_stream_wait_after_external_upload_poison_sync",
    "no_HIP_events": "1", "external_prepare_and_validation_outside": "1",
}
EXPECTED_END = {"selected_frames": "4", "repeats": "200", "measured_calls": "800",
                "finite": "1", "guards": "1", "reference": "1", "no_dropped_observations": "1"}
SIDES = ["p4_control", "composite_r2p4_dual4_coop"]
SOURCE_SHAS = ["9ce92a56bc4fe9202508806f60088de052849bd2d506d3fa1f5125014d956f38",
               "55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0"]
FRAME_NAMES = [f"deep_dynamic_N260_{i}" for i in range(4)]
FRAME_NNZ = [0, 341, 16505, 506]


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def moments(values):
    values = list(values)
    avg = math.fsum(values) / len(values)
    deviation = math.sqrt(math.fsum((v - avg) ** 2 for v in values) / len(values))
    middle = statistics.median(values)
    return dict(raw=values, median=middle, mean=avg, minimum=min(values), maximum=max(values),
                population_stdev=deviation, coefficient_of_variation=deviation / avg,
                relative_range=(max(values) - min(values)) / middle)


def flags(path):
    vector = {}
    for line in Path(path).read_text().splitlines():
        if " = " in line:
            key, value = line.split(" = ", 1)
            if key.endswith(("_FLAGS", "_DEFINES")):
                vector[key] = value
    need(bool(vector), "empty build flags")
    return vector


def single_fields(lines, prefix):
    selected = [s for s in lines if s.startswith(prefix + " ")]
    need(len(selected) == 1, prefix + " missing/duplicated")
    pairs = [part.split("=", 1) for part in selected[0][len(prefix) + 1:].split()]
    need(all(len(p) == 2 for p in pairs), prefix + " malformed")
    need(len({p[0] for p in pairs}) == len(pairs), prefix + " repeated field")
    return dict(pairs)


def parse(lines, task):
    context = task["id"]
    need(single_fields(lines, "FIRST_DYNAMIC_PROTOCOL") == EXPECTED_PROTOCOL, context + ": timing boundary differs")
    headers = [FRAME.fullmatch(s) for s in lines if s.startswith("FIRST_DYNAMIC_FRAME ")]
    need(len(headers) == 4 and all(headers), context + ": frame headers missing/malformed")
    frame_rows = [tuple(m.groups()) for m in headers]
    expected = [(str(36 + i), FRAME_NAMES[i], "9", "43", "260", str(FRAME_NNZ[i])) for i in range(4)]
    need(frame_rows == expected, context + ": frozen frame/header order differs")
    need(single_fields(lines, "FIRST_DYNAMIC_WARMUP") == {
        "frame": "36", "calls": "5", "finite": "1", "guards": "1", "reference": "1"},
        context + ": warmup contract differs")
    rows, coverage = [], set()
    ordered = []
    for line_number, line in enumerate(lines, 1):
        if not line.startswith("FIRST_DYNAMIC "):
            continue
        m = ROW.fullmatch(line)
        need(m is not None, context + ": malformed measurement")
        repeat, frame, case, nnz, elapsed, finite, guards, error, tolerance = m.groups()
        repeat, frame, nnz = int(repeat), int(frame), int(nnz)
        need((repeat, frame) not in coverage, context + ": duplicate repeat/frame")
        coverage.add((repeat, frame)); ordered.append((repeat, frame))
        need(frame in range(36, 40) and case == FRAME_NAMES[frame - 36] and nnz == FRAME_NNZ[frame - 36],
             context + ": wrong frame/content identity")
        elapsed, error, tolerance = float(elapsed), float(error), float(tolerance)
        need(math.isfinite(elapsed) and elapsed > 0, context + ": invalid elapsed value")
        need(finite == guards == "1" and math.isfinite(error) and math.isfinite(tolerance) and
             tolerance > 0 and 0 <= error <= tolerance, context + ": output correctness failed/unrecorded")
        rows.append(dict(round=task["round"], version=task["version"], repeat=repeat, frame=frame,
                         case=case, nnz=nnz, call_wait_us=elapsed, max_error=error, tolerance=tolerance,
                         finite=True, guards=True, log=task["id"] + ".log", line=line_number))
    required = [(repeat, frame) for repeat in range(200) for frame in range(36, 40)]
    need(ordered == required and coverage == set(required), context + ": 200x4 coverage/order differs")
    need(single_fields(lines, "FIRST_DYNAMIC_PASS") == EXPECTED_END, context + ": success counts differ")
    return rows


def audit(directory, original_directory, artifacts, frozen_root):
    need(digest(directory / "plan.json") == (directory / "plan.sha256").read_text().strip(), "diagnostic plan SHA differs")
    plan = read(directory / "plan.json")
    original_sha = digest(original_directory / "plan.json")
    need(original_sha == (original_directory / "plan.sha256").read_text().strip(), "original final plan mutated")
    need(original_sha == plan["original_final_plan_sha256"], "diagnostic is not anchored to original final plan")
    original = read(original_directory / "plan.json")
    protocol = plan["protocol"]
    need([protocol["control"], protocol["winner"]] == SIDES == [original["control"], original["winner"]], "versions differ")
    need([protocol["control_sha256"], protocol["winner_sha256"]] == SOURCE_SHAS, "candidate changed")
    need(protocol["process_pairs"] == 6 and protocol["frame_repeats_per_process"] == 200 and
         protocol["frames"] == FRAME_NAMES and protocol["order"] == "AB BA AB BA AB BA", "frozen diagnostic metric/coverage differs")
    local_protocol = read(frozen_root / "first-dynamic-protocol.json")
    need(local_protocol == protocol, "protocol copy differs from frozen plan")
    hash_checks = []
    for relative in ("first-dynamic-protocol.json", "validation/probe_dynamic_first.hip",
                     "validation/stage3_validate.hip", "tools/prepare_first_dynamic.py", "tools/run_first_dynamic.py"):
        need(digest(frozen_root / relative) == plan["snapshots"][relative], "frozen harness/runner SHA differs: " + relative)
        hash_checks.append(relative)
    need(plan["snapshots"]["validation/stage3_validate.hip"] == original["snapshots"]["validation/stage3_validate.hip"],
         "original CPU checker/frame generator changed")
    checked_flags = {}
    generated_cmakes = []
    provenance_checks = []
    for side, expected_sha in zip(SIDES, SOURCE_SHAS):
        prefix = f"versions/{side}/"
        source = prefix + "测试代码/solution_template.hip"
        need(plan["snapshots"][source] == expected_sha == original["snapshots"][source], "source not original final winner/control")
        need(digest(frozen_root / "candidates" / (side + ".hip")) == expected_sha, "local candidate source SHA differs")
        tested_cmake = prefix + "测试代码/CMakeLists.txt"
        need(plan["snapshots"][tested_cmake] == original["snapshots"][tested_cmake], "original CMake changed")
        cmake = prefix + "first_dynamic-src/CMakeLists.txt"
        manifest = prefix + "first_dynamic-src/first-dynamic-provenance.json"
        probe_flags = prefix + "first_dynamic-build/CMakeFiles/probe_dynamic_first.dir/flags.make"
        test_flags = prefix + "测试代码/build/CMakeFiles/test_spmm.dir/flags.make"
        for relative in (cmake, manifest, probe_flags):
            need(digest(artifacts / relative) == plan["snapshots"][relative], "copied diagnostic artifact SHA differs: " + relative)
            hash_checks.append(relative)
        need(digest(artifacts / test_flags) == original["snapshots"][test_flags], "copied original flags SHA differs")
        hash_checks.append(test_flags)
        f_probe, f_test = flags(artifacts / probe_flags), flags(artifacts / test_flags)
        need(f_probe == f_test == plan["flags"], "flags vector differs between diagnostic/original/plan")
        checked_flags[side] = f_probe
        generated = (artifacts / cmake).read_text()
        need(generated.count("probe_dynamic_first") == 6, "generated target transformation differs")
        restored = generated.replace("probe_dynamic_first", "test_spmm")
        need(hashlib.sha256(restored.encode()).hexdigest() == original["snapshots"][tested_cmake],
             "CMake transformation did more than replace six target strings")
        generated_cmakes.append(generated)
        provenance = read(artifacts / manifest)
        need(provenance["version"] == side and provenance["target"] == "probe_dynamic_first" and
             provenance["CMake_original_sha256"] == original["snapshots"][tested_cmake] and
             provenance["CMake_generated_sha256"] == plan["snapshots"][cmake] and
             provenance["frozen_final_plan_sha256_if_available"] == original_sha, "preparation provenance mismatch")
        expected_inputs = {"solution_template.hip": expected_sha,
            "ns_spmm.h": original["snapshots"][prefix + "测试代码/ns_spmm.h"],
            "stage3_validate.hip": plan["snapshots"]["validation/stage3_validate.hip"],
            "probe_dynamic_first.hip": plan["snapshots"]["validation/probe_dynamic_first.hip"]}
        need(provenance["inputs_sha256"] == expected_inputs, "preparation included changed source/header/reference")
        provenance_checks.append(dict(version=side, manifest_sha256=plan["snapshots"][manifest], inputs=expected_inputs))
    need(checked_flags[SIDES[0]] == checked_flags[SIDES[1]], "control/winner flags unequal")
    need(generated_cmakes[0] == generated_cmakes[1], "control/winner generated CMake unequal")
    tasks = plan["tasks"]
    need(len(tasks) == 12 and len({t["id"] for t in tasks}) == 12, "six process pairs incomplete/duplicated")
    for r in range(1, 7):
        pair = tasks[(r - 1) * 2:r * 2]
        need([t["round"] for t in pair] == [r, r] and [t["version"] for t in pair] == (SIDES if r % 2 else SIDES[::-1]),
             "AB/BA order or rounds differ")
        for t in pair:
            need(t["id"] == f"r{r:02d}-{t['version']}", "wrong task ID")
            expected_command = str(Path(t["cwd"]) / "versions" / t["version"] / "first_dynamic-build/probe_dynamic_first")
            need(t["command"] == [expected_command] and t["cwd"] == original["execution_root"], "task command/cwd differs")
    all_rows, processes = [], []
    prior_finish = datetime.fromisoformat(plan["created_utc"])
    for t in tasks:
        log = directory / (t["id"] + ".log")
        meta = read(directory / (t["id"] + ".command.json"))
        need((directory / (t["id"] + ".exit")).read_text().strip() == "0" and meta["exit_code"] == 0, "failed/incomplete process " + t["id"])
        need(meta["log_sha256"] == digest(log), "log SHA mismatch " + t["id"])
        need(all(meta[k] == v for k, v in t.items()), "command provenance mismatch " + t["id"])
        start, finish = [datetime.fromisoformat(meta[k]) for k in ("started_utc", "finished_utc")]
        need(prior_finish <= start <= finish, "processes overlap/out of frozen order")
        prior_finish = finish
        rows = parse(log.read_text().splitlines(), t)
        need(len(rows) == 800, "not800 raw calls")
        all_rows.extend(rows)
        processes.append(dict(id=t["id"], round=t["round"], version=t["version"], observed_calls=len(rows),
            log_sha256=meta["log_sha256"], started_utc=meta["started_utc"], finished_utc=meta["finished_utc"]))
    completed = read(directory / "completed.json")
    need(completed["processes"] == 12 and completed["all_exit_zero"] is True and
         completed["source_and_flags_unchanged"] is True and completed["expected_values"] == 9600, "completion assertion differs")
    need(datetime.fromisoformat(completed["completed_utc"]) >= prior_finish, "completion timestamp precedes final task")
    grouped = defaultdict(list)
    for row in all_rows:
        grouped[(row["frame"], row["round"], row["version"])].append(row["call_wait_us"])
    frames = []
    for frame, case, nnz in zip(range(36, 40), FRAME_NAMES, FRAME_NNZ):
        control, candidate, paired, raw_processes = [], [], [], []
        for r in range(1, 7):
            a, b = grouped[(frame, r, SIDES[0])], grouped[(frame, r, SIDES[1])]
            need(len(a) == len(b) == 200, "frame-specific sample count differs")
            aa, bb = statistics.median(a), statistics.median(b)
            control.append(aa); candidate.append(bb); paired.append(aa / bb)
            raw_processes.append(dict(round=r, control=moments(a), winner=moments(b)))
        slow = sum(value < 1 / 1.05 for value in paired)
        flag = statistics.median(paired) < 1 / 1.05 and slow >= 4
        frames.append(dict(frame=frame, case=case, nnz=nnz, scope="first_after_update_direct_ns_plus_passed_wait",
            control_process_medians_us=moments(control), winner_process_medians_us=moments(candidate),
            paired_speedups=moments(paired), ratio_of_median_latencies=statistics.median(control) / statistics.median(candidate),
            pairs_over_5pct_latency_regression=slow, persistent_regression_flag=flag, per_round_raw_processes=raw_processes))
    need(len(all_rows) == 9600 and all(sum(p["version"] == side for p in processes) == 6 for side in SIDES), "side total differs")
    return dict(schema_version=1, independently_recomputed=True, no_commands_executed=True,
        auditor_sha256=digest(__file__), plan_sha256=digest(directory / "plan.json"),
        original_final_plan_sha256=original_sha, protocol=protocol, checked_flags=checked_flags,
        copied_artifacts_SHA_verified=hash_checks, provenance_checked=provenance_checks,
        processes=processes, raw_calls=9600, calls_per_side=4800, measured_instances_per_process=800,
        frames=frames, persistent_complete_call_regression_found=any(f["persistent_regression_flag"] for f in frames),
        diagnostic_review_rule_pass=not any(f["persistent_regression_flag"] for f in frames),
        original_event_flag_unchanged=True, original_primary_holdout_unchanged=True, raw_observations=all_rows,
        limitations=["Diagnostic measures direct ns_spmm+wait; original serial included two DeviceBuffers.launch HIP error queries.",
            "One five-call N260-first-frame warmup differs from original all56 timing first-frame N65 warmup.",
            "Only four selected N260 frames are cycled; original all56 predecessor/history is not reproduced.",
            "A pass cannot identify event fluctuation cause or prove absence of every context-sensitive regression.",
            "Binary hashes are frozen runner snapshots, not physically rehashed by this copied textual-artifact audit.",
            "No automatic promotion; retain original six-round event flag and all original results."])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--directory", type=Path, required=True)
    p.add_argument("--original-directory", type=Path, default=ROOT / "final-paired/qualified-coop6")
    p.add_argument("--artifact-root", type=Path, help="copied versions/... flags/CMake/provenance; default DIRECTORY/artifacts")
    p.add_argument("--frozen-root", type=Path, default=ROOT, help="original local frozen source/protocol root")
    p.add_argument("--output", type=Path, default=ROOT / "first-dynamic-independent.json")
    args = p.parse_args()
    try:
        result = audit(args.directory, args.original_directory, args.artifact_root or args.directory / "artifacts", args.frozen_root)
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, ensure_ascii=False, indent=2, allow_nan=False); stream.write("\n")
        print("FIRST_DYNAMIC_INDEPENDENT_PASS raw_calls", result["raw_calls"],
              "diagnostic_rule_pass", result["diagnostic_review_rule_pass"])
        for f in result["frames"]:
            print(f["case"], "paired_median", f["paired_speedups"]["median"],
                  "ratios", f["paired_speedups"]["raw"], "persistent_flag", f["persistent_regression_flag"])
    except (OSError, ValueError, KeyError, TypeError, StopIteration) as error:
        raise SystemExit("FIRST_DYNAMIC_INDEPENDENT_FAIL: " + str(error))


if __name__ == "__main__":
    main()
