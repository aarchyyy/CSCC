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

ROUNDS = tuple(range(1, 7))
PRECISION = "precision_event_batch"
ORIGINAL = "original_single_file_rounded_event_batch"
PRIMARY = "geomean_of_per_case_median_paired_speedups_public_fixed_precision"
TIMING_PANELS = {
    "public-fixed": ("precision", 6), "public-random": ("precision", 6),
    "tuning16": ("precision", 16), "holdout12": ("precision", 12),
    "regression28": ("precision", 28), "public-original-single": ("original", 6),
    "dynamic-public8": ("dynamic", 8), "dynamic-stage3-56": ("dynamic", 56),
    "cold-N40": ("cold", 1), "cold-uniformN512": ("cold", 1),
}
GATE_COUNTS = {"public6-gate": 6, "tuning16-gate": 16, "holdout12-gate": 12,
               "regression28-gate": 28, "numerical14-gate": 14}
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


def validate_plan(directory):
    plan_path = directory / "plan.json"
    ensure(sha(plan_path) == (directory / "plan.sha256").read_text().strip(), "frozen plan SHA differs")
    plan = load(plan_path)
    ensure(plan["rounds"] == 6 and plan["iters"] == 200, "six rounds x200 not frozen")
    ensure(plan["primary_metric"] == PRIMARY and plan["primary_panel"] == "public-fixed", "primary metric changed")
    ensure(plan["independent_acceptance_panel"] == "holdout12", "independent holdout scope changed")
    ensure(plan["control"] == "p4_control" and plan["winner"] != plan["control"], "invalid pair")
    selection = load(directory / "selection-before-holdout.json")
    ensure(selection == plan["selection"], "selection copy differs from frozen plan")
    ensure(selection["dispatch_frozen"] is True and selection["holdout_not_used_for_selection"] is True,
           "frozen-before-holdout declaration missing")
    ensure(selection["winner_version"] == plan["winner"] and selection["primary_metric"] == PRIMARY,
           "selection winner/metric differs")
    for key in ("control_sha256", "winner_sha256"):
        ensure(re.fullmatch(r"[0-9a-f]{64}", selection[key]) is not None, "invalid source SHA")
    ensure(selection["control_sha256"] == "9ce92a56bc4fe9202508806f60088de052849bd2d506d3fa1f5125014d956f38",
           "control no longer audited p4_control")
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
    ensure(len(plan["data_sha256"]) == 84, "frozen input count differs: public6+dynamic8+tuning16+holdout12+regression28+numerical14")
    tasks = plan["tasks"]
    ensure(len({t["id"] for t in tasks}) == len(tasks), "duplicate task ID")
    timing = [t for t in tasks if t["round"] > 0]
    ensure(len(timing) == 120, "timing count differs from 10 panels x6 pairs")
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
                if kind == "cold":
                    ensure(t["command"][1:] == t["files"], "cold args differ")
    ensure({t["round"] for t in timing} == set(ROUNDS), "round range differs")
    ensure({t["panel"] for t in timing} == set(TIMING_PANELS), "unknown timing scope")
    ensure([t["round"] for t in tasks] == sorted(t["round"] for t in tasks), "rounds interleaved")
    gates = [t for t in tasks if t["round"] == 0]
    expected_gates = set(GATE_COUNTS) | {"suite111-dynamic56-offset90"} | ({"extra-stage4"} if extra else set())
    ensure(len(gates) == 2 * len(expected_gates), "correctness process count differs")
    for version in (plan["control"], plan["winner"]):
        subset = [t for t in gates if t["version"] == version]
        ensure({t["panel"] for t in subset} == expected_gates, "required gate absent")
        for t in subset:
            ensure(t["kind"] == "gate", "r0 task is not gate")
            if t["panel"] in GATE_COUNTS:
                ensure(t["expected_cases"] == GATE_COUNTS[t["panel"]] == len(t["files"]), "gate count differs")
                ensure(t["command"][1:] == [x for p in t["files"] for x in ("--dataset", p)], "gate args differ")
                ensure(all(str(Path(p).relative_to(root)) in plan["data_sha256"] for p in t["files"]), "gate input not SHA-frozen")
    groups = plan["secondary_groups"]
    ensure(set(groups) == {"public_changed_width512", "public_unchanged_width_le256", "public_N40_separate"}, "secondary groups changed")
    ensure(tuple(map(len, (groups["public_changed_width512"], groups["public_unchanged_width_le256"], groups["public_N40_separate"]))) == (2, 4, 1), "secondary counts differ")
    ensure(set(groups["public_changed_width512"]).isdisjoint(groups["public_unchanged_width_le256"]), "changed/unchanged overlap")
    ensure(set(groups["public_changed_width512"] + groups["public_unchanged_width_le256"]) == {Path(p).name for p in fixed}, "secondary groups do not partition public6")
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


def parse_log(lines, task):
    """Return (case, scope, value_us, within-process ID, source line)."""
    kind, name = task["kind"], task["id"]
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
        if task["panel"] == "suite111-dynamic56-offset90":
            pass_summary(lines, (111, 56, 1), name)
            # Alignment and stream probes also print PASS case. Count the
            # static phase before its first dynamic frame, not the whole log.
            dynamic_start = next((i for i, s in enumerate(lines) if s.startswith("PASS dynamic_frame=")), len(lines))
            ensure(sum(s.startswith("PASS case=") for s in lines[:dynamic_start]) == 111, name + ": static correctness records incomplete")
            ensure(sum(s.startswith("PASS dynamic_frame=") for s in lines) == 56, name + ": dynamic correctness records incomplete")
            ensure(sum(s.startswith("PASS alignment_probe N=") for s in lines) == 90, name + ": offset correctness records incomplete")
            ensure(any(s.startswith("PASS alignment_probes cases=90") for s in lines), name + ": offset summary missing")
            for tag in ("PASS delayed_nondefault_stream_dependency", "PASS two_independent_nondefault_streams", "PASS default_stream"):
                ensure(sum(s.startswith(tag + " ") for s in lines) == 4, name + ": stream probes incomplete")
        elif task["panel"] in GATE_COUNTS:
            pass_summary(lines, (task["expected_cases"], 0, 0), name)
            checked = [re.match(r"PASS case=(.*?) M=", s).group(1) for s in lines if s.startswith("PASS case=")]
            ensure(checked == [Path(p).name for p in task["files"]], name + ": custom correctness file coverage differs")
        else:
            ensure(task["panel"] == "extra-stage4" and sum(s.startswith("VALIDATION_PASS ") for s in lines) == 1, name + ": stage4 success missing")
    else:
        raise ValueError(name + ": unexpected task kind")
    return rows


def recalculate(directory):
    plan = validate_plan(directory)
    values = defaultdict(list)
    details, chronology, task_evidence = [], [], []
    prior_finish = datetime.fromisoformat(plan["created_utc"])
    dynamic_identity = {}
    for task in plan["tasks"]:
        lines, meta, start, finish = evidence(directory, task)
        ensure(start >= prior_finish, task["id"] + ": tasks overlap/out of frozen order")
        prior_finish = finish
        parsed = parse_log(lines, task)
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
    # State-before commands are outside plan.tasks but also immutable artifacts.
    for r in (0,) + ROUNDS:
        state = dict(id=f"r{r:02d}-state-before", version="environment", panel="environment", kind="state",
                     round=r, command=["rocm-smi"], cwd=plan["execution_root"], files=[], expected_cases=0)
        evidence(directory, state)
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
    ensure(len(details) == 12696 and len(cases) == 276 and len(panels) == 22, "raw value/case/scope totals differ")
    round_ledger = []
    for r in ROUNDS:
        own = [t for t in chronology if t["task"].startswith(f"r{r:02d}-")]
        ensure(len(own) == 20, f"r{r}: not twenty timing processes")
        round_ledger.append(dict(round=r, version_order="AB" if r % 2 else "BA",
            process_count=len(own), first_start=own[0]["start"], last_finish=own[-1]["finish"],
            complete_panels=list(TIMING_PANELS)))
    return dict(schema_version=1, independently_recomputed=True, no_commands_executed=True,
                auditor_sha256=sha(__file__), plan_sha256=sha(directory / "plan.json"),
                selection=plan["selection"], rounds=list(ROUNDS), iters=200, timing_processes=120,
                correctness_processes=sum(t["kind"] == "gate" for t in plan["tasks"]), environment_records=7,
                primary_metric=PRIMARY,
                primary=next(p for p in panels if p["panel"] == "public-fixed" and p["scope"] == PRECISION),
                independent_holdout=next(p for p in panels if p["panel"] == "holdout12" and p["scope"] == PRECISION),
                panels=panels, cases=cases, secondary=secondary,
                task_evidence=task_evidence, chronological_tasks=chronology, round_ledger=round_ledger, raw_observations=details,
                limitations=["Log timestamps prove only this queue's serialization, not absence of external GPU work.",
                    "Binary/data SHA verification belongs to frozen run; copied binaries/data are not raw-log audit inputs.",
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
    for key in ("primary", "independent_holdout", "panels", "cases", "secondary"):
        compare(result[key], ref[key], key)
    ensure(len(ref["raw_observations"]) == len(result["raw_observations"]), "reference raw value count differs")
    result["frozen_summary_comparison"] = dict(reference_sha256=sha(reference_path),
        numeric_tolerance="rel2e-12,abs1e-10; independently fsum computed", matched=not diffs, differences=diffs)
    ensure(not diffs, "frozen summary disagrees: " + "; ".join(diffs[:8]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True, help="exact qualified-coop6 directory; all raw artifacts required")
    parser.add_argument("--compare-summary", type=Path, help="optional paired-results.json, read AFTER raw recomputation")
    parser.add_argument("--output", type=Path, help="new JSON output; exclusive creation, refuses overwrite")
    args = parser.parse_args()
    try:
        result = recalculate(args.directory)
        if args.compare_summary:
            compare_summary(result, args.compare_summary)
        text = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
        if args.output:
            with args.output.open("x", encoding="utf-8") as stream:
                stream.write(text)
            print("INDEPENDENT_AUDIT_PASS", "primary", result["primary"]["geomean_of_case_median_paired_speedups"],
                  "holdout", result["independent_holdout"]["geomean_of_case_median_paired_speedups"],
                  "raw", len(result["raw_observations"]), "output", args.output)
        else:
            print(text, end="")
    except (OSError, ValueError, KeyError, TypeError, StopIteration) as error:
        raise SystemExit("INDEPENDENT_AUDIT_FAIL: " + str(error))


if __name__ == "__main__":
    main()
