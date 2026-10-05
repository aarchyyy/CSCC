#!/usr/bin/env python3
"""Strict, stdlib-only frontier screening report; never reads holdout or run_all.

Pair only one selected log directory/cohort and one exact label. Ratios are
control candidate_ms / trial candidate_ms; baseline_ms is the naive evaluator
reference and NEVER the promoted control. A complete 6/16-case panel is required
for its equal-case geometric mean. This is screening, not final qualification.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import re
import statistics
import struct
import tempfile

ROOT = Path(__file__).resolve().parents[1]
CONTROL = "current_control"
PANELS = {"public6": 6, "tuning16": 16}
PASS = re.compile(r"^PASS case=(\S+) M=(\d+) K=(\d+) N=(\d+) nnz=(\d+) "
                  r"max_error=(\S+) tolerance=(\S+)$")
SUMMARY = re.compile(r"^VALIDATION_PASS static_cases=(\d+) dynamic_frames=(\d+) default_suite=(\d+)$")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def strict_json(text):
    def reject(value):
        raise ValueError("nonfinite JSON constant: " + value)
    return json.loads(text, parse_constant=reject)


def finite(value, positive=False):
    return (isinstance(value, (int, float)) and not isinstance(value, bool) and
            math.isfinite(value) and (not positive or value > 0))


def safe_name(value):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", value):
        raise ValueError("invalid version/label/cohort name: " + value)
    return value


def load_expected(root, public_stats):
    # Intentionally open only the TUNING manifest, never data/manifest (which
    # contains holdout) or any holdout file/performance artifact.
    tuning_path = root / "data/tuning/manifest.json"
    sources = [{"file": str(p), "sha256": digest(p)} for p in (public_stats, tuning_path)]
    # The real public statistics contain six root-level files PLUS eight
    # dynamic/frame_*.bin entries. This scope is the six static files only.
    public = [item for item in strict_json(public_stats.read_text())["files"]
              if PurePosixPath(item["file"]).parent == PurePosixPath(".")]
    tuning = strict_json(tuning_path.read_text())["cases"]
    expected = {}
    for panel, entries in (("public6", public), ("tuning16", tuning)):
        if len(entries) != PANELS[panel]:
            raise ValueError(f"{panel} metadata count {len(entries)} != {PANELS[panel]}")
        cases = {}
        for item in entries:
            filename = PurePosixPath(item["file"]).name
            if filename.startswith("._") or not filename.endswith(".bin") or filename in cases:
                raise ValueError("invalid/duplicate expected filename: " + filename)
            value = {k: item[k] for k in ("M", "K", "N", "nnz", "sha256")}
            if any(type(value[k]) is not int or value[k] < 0 for k in ("M", "K", "N", "nnz")):
                raise ValueError("invalid dataset dimensions: " + filename)
            if not re.fullmatch(r"[0-9a-f]{64}", value["sha256"]):
                raise ValueError("invalid dataset SHA: " + filename)
            value.update(case_id=item.get("id", filename[:-4]), file_name=filename)
            physical = (root / "data/tuning" / filename) if panel == "tuning16" else root / "package/数据集" / filename
            if panel == "public6" and not physical.is_file():
                physical = root.parent.parent / "第二题/数据集" / filename
            if physical.is_file():
                with physical.open("rb") as stream:
                    header = stream.read(40)
                if len(header) != 40 or struct.unpack("<IIqqqq", header) != (0x5053534E, 1, value["M"], value["K"], value["N"], value["nnz"]):
                    raise ValueError("physical dataset header mismatch: " + str(physical))
                if digest(physical) != value["sha256"]:
                    raise ValueError("physical dataset SHA mismatch: " + str(physical))
                value.update(local_dataset_header_and_SHA_verified=True, local_dataset_path=str(physical))
            else:
                value.update(local_dataset_header_and_SHA_verified=False, local_dataset_path=None)
            cases[filename] = value
        expected[panel] = cases
    return expected, sources


def read_task(logdir, version, label, phase, source_sha, cohort):
    stem = logdir / f"{version}-{label}-{phase}"
    paths = {"log": stem.with_suffix(".log"), "command": stem.with_suffix(".command.json"),
             "exit": stem.with_suffix(".exit")}
    issues = []
    provenance = {key: str(path) for key, path in paths.items()}
    for key, path in paths.items():
        if not path.is_file():
            issues.append("missing_" + key)
    if issues:
        return None, None, issues, provenance
    for key, path in paths.items():
        provenance[key + "_sha256"] = digest(path)
    try:
        exit_code = int(paths["exit"].read_text().strip())
        meta = strict_json(paths["command"].read_text())
        if not isinstance(meta, dict):
            raise ValueError("command metadata must be an object")
    except (ValueError, KeyError, TypeError) as error:
        return None, None, ["invalid_task_metadata: " + str(error)], provenance
    provenance["exit_code"] = exit_code
    if exit_code != 0 or meta.get("exit_code") != 0:
        issues.append("nonzero_task_exit")
    for key, value in (("version", version), ("label", label), ("phase", phase)):
        if meta.get(key) != value:
            issues.append("metadata_" + key + "_mismatch")
    if meta.get("cohort", cohort) != cohort:
        issues.append("metadata_cohort_mismatch")
    if meta.get("source_sha256") != source_sha:
        issues.append("source_SHA_mismatch")
    if meta.get("log_sha256") != provenance["log_sha256"]:
        issues.append("log_SHA_mismatch")
    return paths["log"].read_text(errors="strict"), meta, issues, provenance


def inspect_panel(root, logdir, version, label, panel, expected, source_sha, cohort):
    issues, precision, gates = [], {}, {}
    text, meta, faults, provenance = read_task(logdir, version, label, panel + "-precision50", source_sha, cohort)
    issues.extend("precision:" + fault for fault in faults)
    if text is not None:
        for line_no, line in enumerate(text.splitlines(), 1):
            if not line.startswith("PRECISION "):
                continue
            try:
                row = strict_json(line[len("PRECISION "):])
                filename = PurePosixPath(row["file"]).name
                if filename in precision:
                    raise ValueError("duplicate PRECISION case " + filename)
                if filename not in expected:
                    raise ValueError("unexpected PRECISION case " + filename)
                path = PurePosixPath(row["file"])
                suffix = ("package", "数据集", filename) if panel == "public6" else ("data", "tuning", filename)
                if not path.is_absolute() or ".." in path.parts or tuple(path.parts[-3:]) != suffix:
                    raise ValueError("wrong panel dataset path " + row["file"])
                if type(row["iters"]) is not int or row["iters"] != 50:
                    raise ValueError("expected exactly 50 iterations")
                for field in ("candidate_ms", "baseline_ms", "speedup", "gflops"):
                    if not finite(row[field], positive=(field != "gflops")) or row[field] < 0:
                        raise ValueError("invalid/nonfinite field " + field)
                # Reporter fields are corroboration only; use candidate_ms for
                # both sides of the control/trial pair below.
                if not math.isclose(row["speedup"], row["baseline_ms"] / row["candidate_ms"], rel_tol=2e-9, abs_tol=1e-12):
                    raise ValueError("inconsistent naive speedup field")
                precision[filename] = dict(row, source_line=line_no)
            except (ValueError, KeyError, TypeError) as error:
                issues.append(f"precision_line_{line_no}: {error}")
        files = [value["file"] for value in precision.values()]
        command = meta.get("command", []) if meta else []
        if meta is None or meta.get("files") != files or len(command) < 2 or command[1] != "50" or command[2:] != files:
            issues.append("precision_command_files_or_order_mismatch")
        if meta is None or not re.fullmatch(r"[0-9a-f]{64}", str(meta.get("binary_sha256", ""))):
            issues.append("missing_invalid_precision_binary_SHA")
    gate_text, gate_meta, faults, gate_provenance = read_task(logdir, version, label, panel + "-gate", source_sha, cohort)
    issues.extend("gate:" + fault for fault in faults)
    summaries = []
    if gate_text is not None:
        for line_no, line in enumerate(gate_text.splitlines(), 1):
            match = PASS.fullmatch(line)
            if match:
                filename, M, K, N, nnz, error, tolerance = match.groups()
                if filename in gates or filename not in expected:
                    issues.append("gate_duplicate_or_unexpected_case: " + filename)
                    continue
                try:
                    value = dict(M=int(M), K=int(K), N=int(N), nnz=int(nnz),
                                 max_error=float(error), tolerance=float(tolerance), source_line=line_no)
                except ValueError:
                    issues.append("gate_invalid_numeric_field: " + filename)
                    continue
                dimensions_ok = all(value[k] == expected[filename][k] for k in ("M", "K", "N", "nnz"))
                if not dimensions_ok:
                    issues.append("gate_dimension_mismatch: " + filename)
                numeric_ok = (finite(value["max_error"]) and finite(value["tolerance"]) and
                              value["max_error"] >= 0 and value["tolerance"] >= 0 and
                              value["max_error"] <= value["tolerance"])
                if not numeric_ok:
                    issues.append("gate_nonfinite_or_failed_error: " + filename)
                # JSON remains strict even when a raw gate contains NaN/Inf.
                value.update(raw_max_error=error, raw_tolerance=tolerance,
                             pass_finite_guards_double_cpu=dimensions_ok and numeric_ok)
                for field in ("max_error", "tolerance"):
                    if not finite(value[field]):
                        value[field] = None
                gates[filename] = value
            summary = SUMMARY.fullmatch(line)
            if summary:
                summaries.append(tuple(map(int, summary.groups())))
            if line.startswith(("FAIL ", "HIP ERROR")):
                issues.append("gate_failure_line: " + line)
        if summaries != [(len(expected), 0, 0)]:
            issues.append("gate_validation_summary_mismatch")
        command = gate_meta.get("command", []) if gate_meta else []
        if len(command) != 1 + 2 * len(expected) or command[1::2] != ["--dataset"] * len(expected) or command[2::2] != [value["file"] for value in precision.values()]:
            issues.append("gate_command_dataset_paths_or_order_mismatch")
    missing_precision = sorted(set(expected) - set(precision))
    missing_gate = sorted(set(expected) - set(gates))
    if missing_precision:
        issues.append("missing_precision_cases: " + ",".join(missing_precision))
    if missing_gate:
        issues.append("missing_gate_cases: " + ",".join(missing_gate))
    cases = []
    for filename, info in sorted(expected.items()):
        timing, check = precision.get(filename), gates.get(filename)
        cases.append(dict(info, file=timing.get("file") if timing else None,
                          candidate_ms=timing.get("candidate_ms") if timing else None,
                          naive_ms=timing.get("baseline_ms") if timing else None,
                          precision_record=timing, finite_guarded_double_cpu_gate=check,
                          status="present" if timing and check else "missing"))
    return dict(complete=not issues, issues=issues, missing_precision_cases=missing_precision,
                missing_gate_cases=missing_gate, cases=cases,
                precision_provenance=provenance, gate_provenance=gate_provenance)


def inspect_completion(logdir, version, label, source_sha):
    path = logdir / f"{version}-{label}-completed.json"
    if not path.is_file():
        return None, ["missing_completed_all_gates_marker"]
    try:
        value = strict_json(path.read_text())
        if not isinstance(value, dict):
            raise ValueError("completed metadata must be an object")
        if value.get("source_sha256") != source_sha or value.get("all_success") is not True or value.get("holdout_untouched") is not True or not value.get("flags"):
            return value, ["invalid_completed_all_gates_marker"]
        return value, []
    except (ValueError, TypeError) as error:
        return None, ["invalid_completed_marker: " + str(error)]


def analyze(root, logdir, label, cohort, versions, public_stats):
    protocol = strict_json((root / "protocol.json").read_text())
    expected, metadata = load_expected(root, public_stats)
    all_versions = [CONTROL] + [v for v in versions if v != CONTROL]
    inspected, completions = {}, {}
    for version in all_versions:
        source = root / "candidates" / (version + ".hip")
        sha = digest(source)
        if version == CONTROL and sha != protocol["baseline_sha256"]:
            raise ValueError("current_control does not match frozen protocol baseline SHA")
        inspected[version] = {panel: inspect_panel(root, logdir, version, label, panel, info, sha, cohort)
                              for panel, info in expected.items()}
        completions[version] = inspect_completion(logdir, version, label, sha)
    results = []
    control_completed, control_completion_issues = completions[CONTROL]
    for version in all_versions:
        complete, completion_issues = completions[version]
        qualification_issues = list(completion_issues) + ["control:" + x for x in control_completion_issues]
        if complete and control_completed and complete.get("flags") != control_completed.get("flags"):
            qualification_issues.append("control_candidate_flags_mismatch")
        panels = {}
        for panel in PANELS:
            trial, control = inspected[version][panel], inspected[CONTROL][panel]
            control_cases = {case["file_name"]: case for case in control["cases"]}
            records, pair_issues = [], []
            for value in trial["cases"]:
                other = control_cases[value["file_name"]]
                match = value["status"] == other["status"] == "present" and value["file"] == other["file"]
                if value["file"] is not None and other["file"] is not None and value["file"] != other["file"]:
                    pair_issues.append("control_candidate_path_mismatch: " + value["file_name"])
                # Only a complete, provenance-verified panel on BOTH sides
                # supplies accepted ratios; partial values remain in the JSON.
                accepted = match and trial["complete"] and control["complete"]
                ratio = other["candidate_ms"] / value["candidate_ms"] if accepted else None
                records.append(dict(value, control_ms=other["candidate_ms"],
                                    control_file=other["file"], speedup_vs_control=ratio,
                                    paired_status="accepted" if accepted else "rejected"))
            valid = trial["complete"] and control["complete"] and not pair_issues
            ratios = [r["speedup_vs_control"] for r in records] if valid else []
            worst = min(records, key=lambda r: r["speedup_vs_control"]) if valid else None
            panels[panel] = dict(complete=valid, case_count=len(records), expected_case_count=PANELS[panel],
                                 equal_case_geomean=math.exp(statistics.mean(map(math.log, ratios))) if valid else None,
                                 worst_case={k: worst[k] for k in ("case_id", "file_name", "control_ms", "candidate_ms", "speedup_vs_control")} if worst else None,
                                 issues=trial["issues"] + ["control:" + x for x in control["issues"]] + pair_issues,
                                 cases=records, candidate_provenance=trial["precision_provenance"],
                                 control_provenance=control["precision_provenance"],
                                 candidate_gate_provenance=trial["gate_provenance"], control_gate_provenance=control["gate_provenance"])
        mechanism = {}
        for prefix, name, note in (("ft12_", "shared_exact", "N256 reaches sharedB_p*_n128; exact ordered ci / distinct weights"),
                                   ("ft14_", "late_prefix_mismatch", "N512 does NOT reach the current N128..256 sharedB guard; this timing is not guard evidence"),
                                   ("ft11_", "isolated_long", "N777 reaches numeric_long_stage wide scalar dispatch; source inference, not profiler confirmation")):
            rows = [row for row in panels["tuning16"]["cases"] if row["case_id"].startswith(prefix)]
            mechanism[name] = dict(note=note, case=rows[0] if len(rows) == 1 else None)
        ready = all(panel["complete"] for panel in panels.values()) and not qualification_issues
        results.append(dict(version=version, source_sha256=digest(root / "candidates" / (version + ".hip")),
                            screen_complete_with_recorded_gates=ready, qualification_issues=qualification_issues,
                            panels=panels, mechanism_cases=mechanism))
    return dict(schema_version=1, report_type="screen_only", cohort=cohort, label=label,
                log_directory=str(logdir), control=CONTROL, control_source_sha256=protocol["baseline_sha256"],
                timing_scope="precision_bench multi-file HIP event; 50 iterations; paired identical label/path; no run_all timing",
                ratio_definition="current_control candidate_ms / trial candidate_ms; never naive baseline_ms",
                no_final_winner_or_significance_claim=True, holdout_read=False,
                correctness_scope="separate same-version/label panel gate: nondefault stream, dirty guarded C, finite output, double CPU; precision run_correct alone does not prove finite/guards",
                metadata_sources=metadata, all_screen_entries_complete=all(x["screen_complete_with_recorded_gates"] for x in results),
                results=results)


def selftest():
    with tempfile.TemporaryDirectory(prefix="frontier-screen-fixture-") as directory:
        root = Path(directory); logdir = root / "logs"; logdir.mkdir(); (root / "candidates").mkdir()
        (root / "data/tuning").mkdir(parents=True)
        hashes = {}
        for version in (CONTROL, "trial"):
            path = root / "candidates" / (version + ".hip"); path.write_text(version + " fixture source\n"); hashes[version] = digest(path)
        (root / "protocol.json").write_text(json.dumps({"baseline_sha256": hashes[CONTROL]}))
        public = [dict(file=f"pub{i:02d}.bin", M=9+i, K=23, N=128, nnz=37*(9+i), sha256="a"*64) for i in range(6)]
        tuning = [dict(file=f"tuning/ft{i:02d}_fixture.bin", id=f"ft{i:02d}_fixture", M=17, K=23, N=256, nnz=629, sha256="b"*64) for i in range(1,17)]
        stats = root / "public-stats.json"
        stats.write_text(json.dumps({"files": public + [dict(public[0], file="dynamic/frame_00.bin")]}))
        (root / "data/tuning/manifest.json").write_text(json.dumps({"cases": tuning}))
        for version in (CONTROL, "trial"):
            for panel, cases in (("public6", public), ("tuning16", tuning)):
                paths = ["/remote/cohort/" + ("package/数据集/" if panel=="public6" else "data/tuning/") + PurePosixPath(c["file"]).name for c in cases]
                gate_lines = [f"PASS case={PurePosixPath(c['file']).name} M={c['M']} K={c['K']} N={c['N']} nnz={c['nnz']} max_error=1e-06 tolerance=0.0012" for c in cases]
                gate_lines.append(f"VALIDATION_PASS static_cases={len(cases)} dynamic_frames=0 default_suite=0")
                ms = 2.0 if version==CONTROL else 1.0
                precision_lines = ["PRECISION " + json.dumps(dict(file=p, iters=50, candidate_ms=ms, baseline_ms=8.0, speedup=8.0/ms, gflops=3.0)) for p in paths]
                for phase, lines, command in ((panel+"-gate", gate_lines, ["/exe", *sum((["--dataset", p] for p in paths), [])]),
                                               (panel+"-precision50", precision_lines, ["/exe", "50", *paths])):
                    stem = logdir / f"{version}-r0-{phase}"; log = stem.with_suffix(".log")
                    log.write_text("\n".join(lines)+"\n"); stem.with_suffix(".exit").write_text("0\n")
                    meta = dict(version=version,label="r0",phase=phase,command=command,source_sha256=hashes[version],exit_code=0,log_sha256=digest(log))
                    if phase.endswith("precision50"): meta.update(files=paths,binary_sha256="c"*64)
                    stem.with_suffix(".command.json").write_text(json.dumps(meta))
            (logdir/f"{version}-r0-completed.json").write_text(json.dumps(dict(source_sha256=hashes[version],all_success=True,holdout_untouched=True,flags={"HIP_FLAGS":"-O3"})))
        good = analyze(root, logdir, "r0", "fixture", ["trial"], stats)
        assert good["all_screen_entries_complete"]
        assert all(good["results"][1]["panels"][p]["equal_case_geomean"] == 2.0 for p in PANELS)
        log = logdir/"trial-r0-public6-precision50.log"; lines = log.read_text().splitlines(); log.write_text("\n".join(lines[:-1])+"\n")
        meta_path=log.with_suffix(".command.json"); meta=strict_json(meta_path.read_text()); meta["log_sha256"]=digest(log); meta_path.write_text(json.dumps(meta))
        bad = analyze(root,logdir,"r0","fixture",["trial"],stats)
        panel = bad["results"][1]["panels"]["public6"]
        assert not panel["complete"] and panel["equal_case_geomean"] is None
        assert any("missing_precision_cases" in issue for issue in panel["issues"])
        assert all(row["speedup_vs_control"] is None for row in panel["cases"])
        log.write_text("\n".join(lines)+"\n")
        meta["log_sha256"]=digest(log); meta_path.write_text(json.dumps(meta))
        gate_log=logdir/"trial-r0-public6-gate.log"
        gate_log.write_text(gate_log.read_text().replace("max_error=1e-06", "max_error=nan", 1))
        gate_meta_path=gate_log.with_suffix(".command.json")
        gate_meta=strict_json(gate_meta_path.read_text()); gate_meta["log_sha256"]=digest(gate_log)
        gate_meta_path.write_text(json.dumps(gate_meta))
        nonfinite=analyze(root,logdir,"r0","fixture",["trial"],stats)
        assert not nonfinite["results"][1]["panels"]["public6"]["complete"]
        assert any("gate_nonfinite_or_failed_error" in issue for issue in nonfinite["results"][1]["panels"]["public6"]["issues"])
        json.dumps(nonfinite, allow_nan=False)
    print("SELFTEST_PASS real PRECISION/gate format: complete 6+16 paired GM=2; missing case/NaN gate rejected, GM/ratios withheld; no GPU/holdout")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--logs-dir", type=Path, help="one cohort directory only; defaults to ROOT/logs")
    parser.add_argument("--label", help="exact screen label, e.g. screen01")
    parser.add_argument("--cohort", help="explicit cohort name; defaults to the run directory name")
    parser.add_argument("--versions", nargs="+", help="defaults to protocol screen_order, including current_control")
    parser.add_argument("--public-stats", type=Path, help="defaults to ROOT.parent/dataset-stats.json, then ROOT/reference-public-stats.json")
    parser.add_argument("--output-label", help="write screen-analysis-LABEL.json instead of screen-analysis.json")
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args()
    if args.selftest:
        selftest(); return 0
    if not args.label:
        parser.error("--label is required unless --selftest")
    root = args.root.resolve(); logdir = (args.logs_dir or root/"logs").resolve()
    label = safe_name(args.label); cohort = safe_name(args.cohort or root.name)
    protocol = strict_json((root/"protocol.json").read_text())
    versions = args.versions or protocol["screen_order"]
    if len(versions) != len(set(versions)):
        parser.error("duplicate versions")
    for version in versions: safe_name(version)
    output_name = "screen-analysis" + ("-"+safe_name(args.output_label) if args.output_label else "") + ".json"
    output = root/output_name
    if output.exists():
        parser.error("refusing to overwrite " + str(output) + "; use a new --output-label")
    public_stats = args.public_stats or (root.parent/"dataset-stats.json" if (root.parent/"dataset-stats.json").is_file() else root/"reference-public-stats.json")
    value = analyze(root,logdir,label,cohort,versions,public_stats)
    with output.open("x", encoding="utf-8") as stream:
        json.dump(value,stream,ensure_ascii=False,indent=2,allow_nan=False); stream.write("\n")
    print("SCREEN_ANALYSIS", output, "complete="+str(value["all_screen_entries_complete"]), "holdout_read=False")
    return 0 if value["all_screen_entries_complete"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
