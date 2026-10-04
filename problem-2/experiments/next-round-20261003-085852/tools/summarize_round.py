#!/usr/bin/env python3
"""Read retained logs; keep public, precision, custom and wall scopes separate.

Default output is results-draft.json. Partial logs are supported and explicitly
labelled incomplete. --include-holdout is required to parse acceptance results.
No evaluator, candidate, dataset or remote state is changed by this script.
"""

import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import re
import statistics


NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?"
CASE = re.compile(r"^\[case\] (.*?)\s+M=(\d+) K=(\d+) N=(\d+) nnz=(\d+)")
PERFORMANCE = re.compile(r"性能:\s+ns_spmm=(" + NUMBER + r") ms\s+baseline=(" + NUMBER +
                         r") ms\s+加速比=(" + NUMBER + r")x\s+吞吐=(" + NUMBER + r")")
SHA = re.compile(r"^([0-9a-f]{64})\s+\*?(\S+)")
VERSION_PATH = re.compile(r"/versions/([^/]+)/")


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fields(text):
    output = {}
    for token in text.split():
        if "=" not in token:
            continue
        key, value = token.split("=", 1)
        try:
            value = int(value)
        except ValueError:
            try:
                value = float(value)
            except ValueError:
                pass
        output[key] = value
    return output


def stage_round(label, explicit_round=None):
    label = str(label or "screen")
    if explicit_round is not None:
        return "final", str(explicit_round).removeprefix("r")
    match = re.search(r"(?:final[-_])?(?:r|round[-_]?)(\d+)", label)
    if "final" in label or match:
        return "final", match[1] if match else label
    if "supplement" in label or "wall" in label or "dynamic" in label:
        return "supplement", label
    # A retrieved screen-tuning log mirrors the tuning portion of an outer
    # screening log; the panel suffix is not a separate process-round label.
    if label.startswith("screen"):
        label = re.sub(r"-(?:tuning|holdout)$", "", label)
    return "screen", label


def infer_context(path, metadata, versions):
    version = next((v for v in sorted(versions, key=len, reverse=True)
                    if path.stem.startswith(v + "-")), None)
    label = path.stem[len(version) + 1:] if version else path.stem
    if not version:
        command = metadata.get("command", "")
        command = "\n".join(command) if isinstance(command, list) else str(command)
        invocations = re.findall(r"(?:screen|panel|final_round|supplement)\.sh\s+(\S+)\s+(\S+)", command)
        if len({v for v, _ in invocations}) == 1:
            version, label = invocations[0]
    stage, round_id = stage_round(label)
    # Combined logs may have a descriptive filename rather than a round label.
    if not version and "final" not in path.stem and stage == "screen":
        round_id = "screen"
    return dict(version=version, stage=stage, round=round_id, label=label,
                panel="public", iters=None)


def metric_panel(file, public_names, include_holdout, explicit=None):
    name = Path(str(file)).name
    if "/holdout/" in str(file) or name.startswith("h") and re.match(r"h\d\d_", name):
        return "holdout" if include_holdout else None
    if "/tuning/" in str(file) or re.match(r"t\d\d_", name):
        return "tuning"
    if name in public_names:
        return "public"
    if explicit in ("tuning", "holdout"):
        return explicit if explicit != "holdout" or include_holdout else None
    return "extended"


def read_log(path, root, versions, public_names, include_holdout):
    metadata_path = path.with_suffix(".command.json")
    metadata = json.loads(metadata_path.read_text()) if metadata_path.exists() else {}
    if not metadata:
        exit_path = path.with_suffix(".exit")
        if exit_path.exists():
            try:
                metadata["exit_code"] = int(exit_path.read_text().strip())
            except ValueError:
                pass
    context = infer_context(path, metadata, versions)
    output = dict(path=str(path.relative_to(root)), metadata=metadata,
                  log_sha256=sha256(path), completed="exit_code" in metadata,
                  measurements=[], sha_records=[], public_pass_markers=[],
                  validation_summaries=[], failures=[], parse_warnings=[], skipped_holdout_records=0)
    current_case = None
    with path.open(errors="replace") as stream:
        for line_no, line in enumerate(stream, 1):
            line = line.strip()
            match = re.match(r"VERSION (\S+) LABEL (\S+) ITERS (\d+)", line)
            if match:
                version, label, iters = match.groups()
                stage, round_id = stage_round(label)
                context.update(version=version, label=label, stage=stage, round=round_id,
                               panel="public", iters=int(iters))
            match = re.match(r"FINAL_CORRECTNESS_GATE VERSION=(\S+)", line)
            if match:
                context.update(version=match[1], stage="final", round="correctness-gate",
                               label="final-correctness-gate", panel="extended", iters=None)
            if line.startswith(("FINAL ", "ACCEPTANCE ", "PANEL ", "SUPPLEMENT ", "WALL_CHECK ")):
                tags = fields(line)
                if "VERSION" in tags:
                    context["version"] = str(tags["VERSION"])
                if "LABEL" in tags or "ROUND" in tags:
                    stage, round_id = stage_round(tags.get("LABEL", line.split()[0].lower()),
                                                  tags.get("ROUND"))
                    context.update(stage=stage, round=round_id,
                                   label=str(tags.get("LABEL", context["label"])))
                if "ITERS" in tags:
                    context["iters"] = int(tags["ITERS"])
                if "PANEL" in tags:
                    context["panel"] = str(tags["PANEL"])
            match = SHA.match(line)
            if match:
                digest, source_path = match.groups()
                version_match = VERSION_PATH.search(source_path)
                if version_match:
                    context["version"] = version_match[1]
                output["sha_records"].append(dict(sha256=digest, path=source_path,
                                                  version=context["version"], line=line_no))
            if line == "PUBLIC_PRECISION_PANEL":
                context["panel"] = "public"
            if line == "DEFAULT_SUPPLEMENT_PANEL":
                context["panel"] = "extended"
            if line == "PUBLIC_SUPPLEMENT_PANEL":
                context["panel"] = "public"
            if line.startswith("CUSTOM_PRECISION_PANEL "):
                context["panel"] = line.split()[-1]
            provenance = dict(version=context["version"], stage=context["stage"],
                              round=context["round"], label=context["label"],
                              log=output["path"], line=line_no)
            if line == "ALL PUBLIC TESTS PASSED":
                output["public_pass_markers"].append(provenance)
            if line.startswith("VALIDATION_PASS "):
                if context["panel"] != "holdout" or include_holdout:
                    output["validation_summaries"].append({**provenance, **fields(line)})
            if line.startswith(("FAIL ", "VALIDATION_FAIL")) or "正确性: FAIL" in line:
                if context["panel"] != "holdout" or include_holdout:
                    output["failures"].append({**provenance, "text": line})
            match = CASE.match(line)
            if match:
                file, M, K, N, nnz = match.groups()
                current_case = dict(file=Path(file).name, M=int(M), K=int(K), N=int(N), nnz=int(nnz))
            match = PERFORMANCE.search(line)
            if match and current_case:
                output["measurements"].append({**provenance, **current_case, "kind": "public_rounded",
                    "panel": "public", "iters": context["iters"], "candidate_ms": float(match[1]),
                    "naive_ms": float(match[2]), "speedup_vs_naive": float(match[3]), "gflops": float(match[4])})
            if line.startswith("PRECISION "):
                # A streaming log can end in the middle of this JSON line.
                if context["panel"] == "holdout" and not include_holdout:
                    output["skipped_holdout_records"] += 1
                    continue
                try:
                    row = json.loads(line[len("PRECISION "):])
                except json.JSONDecodeError:
                    output["parse_warnings"].append(dict(line=line_no, reason="incomplete PRECISION JSON"))
                    continue
                panel = metric_panel(row["file"], public_names, include_holdout, context["panel"])
                if panel is None:
                    output["skipped_holdout_records"] += 1
                    continue
                # The absolute public path can disambiguate a resumed outer log.
                version_match = VERSION_PATH.search(row["file"])
                if version_match:
                    provenance["version"] = context["version"] = version_match[1]
                row["file"] = Path(row["file"]).name
                output["measurements"].append({**provenance, **row, "kind": "precision", "panel": panel,
                                               "naive_ms": row["baseline_ms"], "speedup_vs_naive": row["speedup"]})
            if line.startswith(("TIMING_STATIC ", "TIMING_DYNAMIC ")):
                if context["panel"] == "holdout" and not include_holdout:
                    output["skipped_holdout_records"] += 1
                    continue
                row = fields(line)
                if "case" not in row:
                    output["parse_warnings"].append(dict(line=line_no, reason="incomplete TIMING row"))
                    continue
                kind = line.split()[0].lower()
                panel = metric_panel(row["case"], public_names, include_holdout)
                if panel is None:
                    output["skipped_holdout_records"] += 1
                    continue
                if kind == "timing_dynamic":
                    panel = "dynamic_public" if str(row["case"]).startswith("frame_") else "dynamic_extended"
                row["file"] = str(row["case"])
                output["measurements"].append({**provenance, **row, "kind": kind, "panel": panel})
    return output


def stats(values):
    values = [float(value) for value in values]
    return dict(median=statistics.median(values), min=min(values), max=max(values),
                count=len(values), range_fraction_of_median=(max(values) - min(values)) / statistics.median(values)
                if statistics.median(values) else None)


def geomean(values):
    return math.exp(statistics.mean(math.log(v) for v in values)) if values else None


def aggregate_measurements(logs):
    unique = {}
    unresolved = []
    for log in logs:
        for row in log["measurements"]:
            if not row["version"]:
                unresolved.append(row)
                continue
            # Outer stdout and retrieved per-invocation logs can duplicate the
            # same measurements. Exclude provenance from duplicate detection.
            identity = json.dumps({k: v for k, v in row.items() if k not in ("log", "line", "label")}, sort_keys=True)
            if identity in unique:
                unique[identity]["origins"].append(dict(log=row["log"], line=row["line"]))
            else:
                unique[identity] = {**row, "origins": [dict(log=row["log"], line=row["line"])]}
    grouped = defaultdict(list)
    for row in unique.values():
        grouped[(row["stage"], row["version"], row["kind"], row["panel"])].append(row)
    output = {}
    for (stage, version, kind, panel), rows in sorted(grouped.items()):
        panel_key = "public_rounded" if kind == "public_rounded" else f"{panel}_{kind}"
        cases = []
        for file in sorted({row["file"] for row in rows}):
            case_rows = [row for row in rows if row["file"] == file]
            numeric_keys = [key for key in ("candidate_ms", "naive_ms", "speedup_vs_naive", "gflops",
                "event_us", "batch_call_wait_wall_us", "instrumented_call_wait_wall_us", "serial_call_wait_wall_us")
                if all(isinstance(row.get(key), (int, float)) for row in case_rows)]
            cases.append(dict(file=file, rounds=case_rows,
                              independent_process_rounds=sorted({row["round"] for row in case_rows}),
                              metrics={key: stats([row[key] for row in case_rows]) for key in numeric_keys}))
        expected = {"public_rounded": 6, "public_precision": 6, "tuning_precision": 20,
                    "holdout_precision": 8}.get(panel_key)
        value = dict(case_count=len(cases), expected_case_count=expected,
                     complete_panel=expected is None or len(cases) == expected, cases=cases,
                     independent_process_rounds=sorted({row["round"] for row in rows}))
        if cases and "speedup_vs_naive" in cases[0]["metrics"]:
            value["geomean_median_speedup_vs_naive"] = geomean(
                [case["metrics"]["speedup_vs_naive"]["median"] for case in cases])
        output.setdefault(stage, {}).setdefault(version, {})[panel_key] = value
    return output, unresolved


def comparisons(panels, control_version):
    result = {}
    for stage, versions in panels.items():
        control = versions.get(control_version, {})
        for version, metrics in versions.items():
            if version == control_version:
                continue
            for panel_key, candidate in metrics.items():
                reference = control.get(panel_key)
                if not reference:
                    continue
                control_cases = {row["file"]: row for row in reference["cases"]}
                candidate_cases = {row["file"]: row for row in candidate["cases"]}
                shared = sorted(control_cases.keys() & candidate_cases.keys())
                if not shared:
                    continue
                timing_fields = [key for key in ("candidate_ms", "event_us", "batch_call_wait_wall_us",
                    "instrumented_call_wait_wall_us", "serial_call_wait_wall_us")
                    if key in candidate_cases[shared[0]]["metrics"]]
                relative = {}
                for key in timing_fields:
                    rows = []
                    for file in shared:
                        a = control_cases[file]["metrics"][key]
                        b = candidate_cases[file]["metrics"][key]
                        gain = a["median"] / b["median"]
                        control_round_ids = control_cases[file]["independent_process_rounds"]
                        candidate_round_ids = candidate_cases[file]["independent_process_rounds"]
                        paired_rounds = []
                        for round_id in sorted(set(control_round_ids) & set(candidate_round_ids)):
                            round_control = stats([row[key] for row in control_cases[file]["rounds"] if row["round"] == round_id])
                            round_candidate = stats([row[key] for row in candidate_cases[file]["rounds"] if row["round"] == round_id])
                            paired_rounds.append(dict(round=round_id, control=round_control, candidate=round_candidate,
                                speedup_vs_p4=round_control["median"] / round_candidate["median"],
                                candidate_time_change_percent=100 * (round_candidate["median"] / round_control["median"] - 1)))
                        rows.append(dict(file=file, control=a, candidate=b, speedup_vs_p4=gain,
                                         candidate_time_change_percent=100 * (b["median"] / a["median"] - 1),
                                         slower_over_5_percent=b["median"] > 1.05 * a["median"],
                                         persistent_regression_over_5_percent=(len(paired_rounds) >= 3 and
                                             all(round["candidate_time_change_percent"] > 5 for round in paired_rounds)),
                                         paired_process_rounds=paired_rounds,
                                         control_process_rounds=control_round_ids,
                                         candidate_process_rounds=candidate_round_ids))
                    round_gains = {}
                    for round_id in sorted({round["round"] for row in rows for round in row["paired_process_rounds"]}):
                        round_values = [round["speedup_vs_p4"] for row in rows for round in row["paired_process_rounds"]
                                        if round["round"] == round_id]
                        round_gains[round_id] = dict(geomean_speedup_vs_p4=geomean(round_values), case_count=len(round_values),
                                                    complete=len(round_values) == len(shared))
                    relative[key] = dict(geomean_speedup_vs_p4=geomean([row["speedup_vs_p4"] for row in rows]),
                        worst_speedup_vs_p4=min(row["speedup_vs_p4"] for row in rows),
                        regressions_over_5_percent=[row["file"] for row in rows if row["slower_over_5_percent"]],
                        persistent_regressions_over_5_percent=[row["file"] for row in rows if row["persistent_regression_over_5_percent"]],
                        paired_process_round_geomeans=round_gains, cases=rows)
                result.setdefault(stage, {}).setdefault(version, {})[panel_key] = dict(
                    complete=reference["complete_panel"] and candidate["complete_panel"] and
                             control_cases.keys() == candidate_cases.keys(),
                    common_case_count=len(shared), missing_candidate_cases=sorted(control_cases.keys() - candidate_cases.keys()),
                    missing_control_cases=sorted(candidate_cases.keys() - control_cases.keys()), metrics=relative)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--control", default="p4_control")
    parser.add_argument("--include-holdout", action="store_true",
                        help="explicit permission to parse final acceptance-only holdout results")
    arguments = parser.parse_args()
    root = arguments.root.resolve()
    versions = {path.stem for path in (root / "candidates").glob("*.hip")}
    versions.add(arguments.control)
    public_names = {Path(path).name for path in json.loads((root / "source-manifest.json").read_text())
                    if str(path).endswith(".bin") and "dynamic/" not in str(path)}
    logs = []
    skipped_logs = []
    for directory in (root / "logs", root / "remote-logs"):
        if not directory.exists():
            continue
        for path in sorted(directory.glob("*.log")):
            if not arguments.include_holdout and "holdout" in path.stem:
                skipped_logs.append(str(path.relative_to(root)))
                continue
            # Dedicated N40 wrappers have a separate parser and timing scope.
            if "n40" in path.stem or "preflight" in path.stem:
                continue
            logs.append(read_log(path, root, versions, public_names, arguments.include_holdout))
    panels, unresolved = aggregate_measurements(logs)
    comparison = comparisons(panels, arguments.control)
    result = dict(schema_version=1, status="draft", control_version=arguments.control,
        note="Engineering comparisons, not official score. All panels and timing scopes remain separate; ratios use median times.",
        timing_scope=dict(public_rounded="unchanged public executable, file-specific bench-only processes; 5 warmup calls",
                          precision="independent executable; same-process files; correctness before each bench; 5 warmup calls",
                          event="H2D, process/module startup outside timed event; ns_spmm required call work inside",
                          serial_call_wait="independent poisoned repeat of each call plus synchronization; H2D outside; no event APIs inside"),
        holdout_results_included=arguments.include_holdout, skipped_holdout_logs=skipped_logs,
        source_sha256={path.stem: sha256(path) for path in sorted((root / "candidates").glob("*.hip"))},
        logs=logs, panels=panels, comparisons=comparison, unresolved_version_measurements=unresolved)
    output = arguments.output or root / "results-draft.json"
    if output.name == "results.json":
        raise SystemExit("refusing to overwrite root-owned final results.json; choose a draft filename")
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    compact = {}
    for stage, versions in comparison.items():
        for version, panel_values in versions.items():
            for panel, values in panel_values.items():
                compact.setdefault(stage, {}).setdefault(version, {})[panel] = {
                    "complete": values["complete"], "cases": values["common_case_count"],
                    "metrics": {key: {"geomean_speedup_vs_p4": item["geomean_speedup_vs_p4"],
                                      "regressions_over_5_percent": item["regressions_over_5_percent"]}
                                for key, item in values["metrics"].items()}}
    print(json.dumps({"output": str(output), "comparisons": compact,
                      "log_count": len(logs), "unresolved_version_measurements": len(unresolved),
                      "holdout_results_included": arguments.include_holdout}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
