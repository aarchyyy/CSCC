#!/usr/bin/env python3
"""Read-only audit of completed barrier pairs with a buffered trailing header.

The frozen runner's unflushed Python header was written after subprocess stdout.
Accept only that exact, unique final-line identity. Never rewrite raw files,
execute a recorded command, import the frozen runner, or change a frozen plan.
"""
import argparse
from collections import defaultdict
from datetime import datetime
import json
from pathlib import Path
import statistics
import struct

import audit_final_independent as audit

EXPECTED_WINNER = "numeric_long_stage_p8_shortfast"
NAMES = {"bd_empty_n259.bin", "bd_empty_n513.bin", "bd_mixed_n259.bin", "bd_mixed_n513.bin"}
SCOPE = "known exposed barrier4 only; auxiliary; not independent holdout or primary"
RULE = "median6 ratio<1/1.05 and at least4/6 pairs exceed5pct candidate latency regression"


def tail_evidence(directory, task, plan):
    name = task["id"]
    log, status, receipt = [directory / (name + suffix) for suffix in (".log", ".exit", ".command.json")]
    audit.ensure(status.read_text().strip() == "0", name + ": exit missing/failed")
    meta = audit.load(receipt)
    audit.ensure(meta["exit_code"] == 0 and meta["log_sha256"] == audit.sha(log), name + ": log SHA/exit mismatch")
    for key in ("id", "version", "panel", "kind", "round", "command", "cwd", "files", "expected_cases"):
        audit.ensure(meta[key] == task[key], name + ": metadata differs: " + key)
    audit.ensure(meta["environment_overrides"] == {"LC_ALL": "C", "BENCH_ITERS": "200"}, name + ": environment differs")
    binary = str(Path(task["command"][0]).relative_to(Path(plan["execution_root"])))
    audit.ensure(meta["source_sha256"] == plan["source_sha256"][task["version"]], name + ": source receipt differs")
    audit.ensure(meta["binary_sha256"] == plan["snapshots"][binary], name + ": binary receipt differs")
    begin, end = [datetime.fromisoformat(meta[key]) for key in ("started_utc", "finished_utc")]
    audit.ensure(begin.tzinfo is not None and end.tzinfo is not None and begin <= end, name + ": timestamps invalid")
    lines = log.read_text(encoding="utf-8").splitlines()
    header = f"VERSION {task['version']} PANEL {task['panel']} LABEL final-r{task['round']} ITERS 200"
    audit.ensure(lines and lines[-1] == header and sum(line.startswith("VERSION") for line in lines) == 1,
                 name + ": expected one exact VERSION identity at raw log end")
    return lines, meta, begin, end


def verify_aux_plan(directory, core_directory, artifact_roots=()):
    audit.ensure(audit.sha(directory / "plan.json") == (directory / "plan.sha256").read_text().strip(), "aux plan SHA differs")
    plan = audit.load(directory / "plan.json")
    audit.ensure(plan["schema_version"] == 1 and plan["rounds"] == 6 and plan["iters"] == 200 and
                 plan["control"] == "current_control" and plan["winner"] == EXPECTED_WINNER,
                 "aux candidate/protocol differs")
    audit.ensure(plan["scope"] == SCOPE and plan["regression_rule"] == RULE, "aux scope/regression rule differs")
    # The old absolute remote path is an identity claim, not a local read path.
    # Only the explicitly provided core, with exactly the frozen byte SHA, is used.
    audit.ensure(Path(plan["core_plan_file"]).name == "plan.json" and
                 str(Path(plan["core_plan_file"]).parent) == plan["core_directory"], "aux declared core path differs")
    audit.ensure(audit.sha(core_directory / "plan.json") == plan["core_plan_sha256"], "provided core plan SHA differs")
    core = audit.validate_plan(core_directory)
    audit.ensure(core["execution_root"] == plan["execution_root"] and core["selection"] == plan["core_selection"] and
                 core["control"] == plan["control"] and core["winner"] == plan["winner"], "aux/core identity differs")
    audit.ensure(plan["source_sha256"] == {core["control"]: core["selection"]["control_sha256"],
                                           core["winner"]: core["selection"]["winner_sha256"]}, "aux/core source SHA differs")
    expected_snapshots = {p: h for p, h in core["snapshots"].items() if p.startswith(("versions/", "validation/"))}
    extra_tools = {"tools/paired_barrier_diagnostics.py", "tools/audit_final_independent.py"}
    audit.ensure(set(plan["snapshots"]) == set(expected_snapshots) | extra_tools, "aux target/tool snapshot coverage differs")
    audit.ensure(all(plan["snapshots"][p] == h for p, h in expected_snapshots.items()), "aux target snapshots differ from core")
    required_data = {"barrier-diagnostics/" + name for name in NAMES} | {
        "barrier-diagnostics/spec.json", "barrier-diagnostics/manifest.json",
        "barrier-diagnostics/sha256-manifest.json", "scripts/generate_barrier_diagnostics.py"}
    audit.ensure(set(plan["data_sha256"]) == required_data, "aux data/provenance coverage differs")
    _, resolve = audit.verify_frozen_artifacts(core_directory, core, artifact_roots)
    for relative, expected in (plan["snapshots"] | plan["data_sha256"]).items():
        resolve(relative, expected)
    mapping = audit.load(resolve("barrier-diagnostics/sha256-manifest.json", plan["data_sha256"]["barrier-diagnostics/sha256-manifest.json"]))
    audit.ensure(set(mapping) == NAMES and all(plan["data_sha256"]["barrier-diagnostics/" + p] == h for p, h in mapping.items()),
                 "aux dataset SHA manifest binding differs")
    root = Path(plan["execution_root"])
    expected_files = [str(root / "barrier-diagnostics" / name) for name in sorted(NAMES)]
    tasks = plan["tasks"]
    audit.ensure(len(tasks) == 14 and len({t["id"] for t in tasks}) == 14, "aux task IDs/count differ")
    expected_order = []
    for r in range(7):
        versions = [plan["control"], plan["winner"]]
        if r and not r % 2:
            versions.reverse()
        for version in versions:
            kind = "gate" if r == 0 else "precision"
            work = root / "versions" / version
            exe = work / ("stage3_validate-build/stage3_validate" if r == 0 else "precision_bench-build/precision_bench")
            args = [x for p in expected_files for x in ("--dataset", p)] if r == 0 else ["200"] + expected_files
            expected_order.append(dict(id=f"r{r:02d}-known-barrier4-{version}", version=version,
                panel="known-barrier4", kind=kind, round=r, command=[str(exe)] + args,
                cwd=str(root), files=expected_files, expected_cases=4))
    audit.ensure(tasks == expected_order, "aux frozen command/file/ABBA order differs")
    return plan, core, resolve


def recalculate(directory, core_directory, artifact_roots=()):
    directory, core_directory = Path(directory), Path(core_directory)
    plan, core, resolve = verify_aux_plan(directory, core_directory, artifact_roots)
    # Full 173-process core, exact gates, raw values, timestamps and all frozen
    # artifact/data bytes must pass before any auxiliary result is accepted.
    core_result = audit.recalculate(core_directory, artifact_roots)
    audit.ensure(core_result["correctness_processes"] == 22 and core_result["timing_processes"] == 144 and
                 core_result["environment_records"] == 7, "aux adapter requires exact 173-process core scope")
    expected = {t["id"] for t in plan["tasks"]}
    for suffix in (".log", ".exit", ".command.json"):
        audit.ensure({p.name[:-len(suffix)] for p in directory.glob("r*" + suffix)} == expected, "aux missing/extra triplet: " + suffix)
    prior = max(datetime.fromisoformat(plan["created_utc"]),
                datetime.fromisoformat(core_result["chronological_tasks"][-1]["finish"]))
    values, raw, evidence = defaultdict(dict), [], []
    for task in plan["tasks"]:
        lines, meta, begin, end = tail_evidence(directory, task, plan)
        audit.ensure(begin >= prior, task["id"] + ": aux/core process chronology overlaps or is reordered")
        prior = end
        if task["kind"] == "gate":
            audit.pass_summary(lines, (4, 0, 0), task["id"])
            records = [audit.correctness_record(line, audit.STATIC_RECORD, task["id"]) for line in lines if line.startswith("PASS case=")]
            audit.ensure([r[0] for r in records] == [Path(p).name for p in task["files"]], "aux gate case coverage differs")
            for fields, path in zip(records, task["files"]):
                relative = "barrier-diagnostics/" + Path(path).name
                with resolve(relative, plan["data_sha256"][relative]).open("rb") as stream:
                    header = struct.unpack("<iiqqqq", stream.read(40))
                audit.ensure(header[:2] == (0x5053534E, 1) and tuple(map(int, fields[1:5])) == header[2:], "aux gate dimensions differ from bytes")
        else:
            for case, scope, us, sample, line in audit.parse_log(lines, task):
                key = (case, task["round"])
                audit.ensure(task["version"] not in values[key], "duplicate auxiliary paired observation")
                values[key][task["version"]] = us
                raw.append(dict(case=case, round=task["round"], version=task["version"], us=us,
                                line=line, log_sha256=meta["log_sha256"]))
        evidence.append(dict(id=task["id"], log_sha256=meta["log_sha256"], source_sha256=meta["source_sha256"],
                             binary_sha256=meta["binary_sha256"], start=meta["started_utc"], finish=meta["finished_utc"],
                             raw_header_line=len(lines)))
    cases = []
    for case in sorted(NAMES):
        controls, candidates, ratios = [], [], []
        for r in range(1, 7):
            pair = values[(case, r)]
            audit.ensure(set(pair) == {plan["control"], plan["winner"]}, "missing auxiliary pair")
            c, w = pair[plan["control"]], pair[plan["winner"]]
            controls.append(c); candidates.append(w); ratios.append(c / w)
        median, slow = statistics.median(ratios), sum(x < 1 / 1.05 for x in ratios)
        cases.append(dict(case=case, control_us=controls, candidate_us=candidates, paired_ratios=ratios,
                          median_paired_ratio=median, median_latency_change_percent=(1 / median - 1) * 100,
                          worst_pair_ratio=min(ratios), pairs_over5pct=slow,
                          persistent_regression=median < 1 / 1.05 and slow >= 4))
    audit.ensure(len(raw) == 48 and len(cases) == 4, "aux 48-value/four-case coverage differs")
    return dict(schema_version=1, scope=plan["scope"], adapter_sha256=audit.sha(__file__),
                core_auditor_sha256=audit.sha(audit.__file__), plan_sha256=audit.sha(directory / "plan.json"),
                core_plan_sha256=plan["core_plan_sha256"], independently_recomputed_from_raw=True,
                no_commands_executed=True, raw_logs_unchanged=True,
                header_policy="exact unique VERSION at final raw line; no relocated or synthesized lines",
                provided_core_directory=str(core_directory), obsolete_core_plan_file=plan["core_plan_file"],
                core_verified=dict(processes=173, raw_values=len(core_result["raw_observations"]),
                    frozen_artifacts=core_result["frozen_artifacts"], primary=core_result["primary"],
                    independent_holdout=core_result["independent_holdout"]),
                geomean_case_median_paired_ratio=audit.geo(c["median_paired_ratio"] for c in cases),
                paired_round_geomeans=[audit.geo(c["paired_ratios"][r] for c in cases) for r in range(6)],
                cases=cases, raw=raw, task_evidence=evidence,
                promotion="review only; exposed diagnostic never replaces primary or fresh holdout")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", required=True, type=Path)
    parser.add_argument("--core-directory", required=True, type=Path)
    parser.add_argument("--artifact-root", action="append", default=[], type=Path)
    parser.add_argument("--output", required=True, type=Path, help="new JSON; refuses overwrite")
    args = parser.parse_args()
    try:
        result = recalculate(args.directory, args.core_directory, args.artifact_root)
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, ensure_ascii=False, indent=2, allow_nan=False); stream.write("\n")
        print("COMPLETED_BARRIER_AUDIT_PASS", result["geomean_case_median_paired_ratio"], "48raw/14processes", args.output)
    except (OSError, ValueError, KeyError, TypeError, StopIteration) as exc:
        raise SystemExit("COMPLETED_BARRIER_AUDIT_FAIL: " + str(exc))


if __name__ == "__main__":
    main()
