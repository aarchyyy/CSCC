#!/usr/bin/env python3
"""Read completed version sublogs; summarize measurement scopes independently.

This is a reporting tool, not selection/dispatch logic. Run_remote container logs
are excluded even when their wrapper exit code is zero: only VERSION sublogs
with their own .exit=0 may contribute observations. Raw values/provenance remain.
"""
import argparse
import collections
import hashlib
import json
import math
import re
import statistics
from pathlib import Path

CONTROL = "p4_control"


def geometric(values):
    values = list(values)
    return math.exp(statistics.mean(math.log(x) for x in values)) if values else None


def relative(path, root):
    try:
        return str(path.relative_to(root))
    except ValueError:
        return str(path)


def panel_name(value):
    return {
        "diagnostics/tails": "tails", "diagnostics/wide": "wide",
        "public": "public_multi", "public-precision": "public_multi",
        "public-single": "public_single",
    }.get(value, value)


def load_metadata(root):
    result = {}
    manifest_sources = []
    for path in [root / "data/manifest.json", root / "regression-data/manifest.json",
                 root / "regression-data/tuning/manifest.json",
                 root / "regression-data/holdout/manifest.json"]:
        if not path.is_file():
            continue
        data = json.loads(path.read_text())
        manifest_sources.append({"file": relative(path, root),
                                 "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
        entries = data.get("cases", [])
        for case in entries:
            if "file" not in case:
                continue
            name = Path(case["file"]).name
            value = dict(case)
            value["metadata_source"] = relative(path, root)
            if name in result and result[name].get("sha256") != value.get("sha256"):
                raise ValueError(f"ambiguous metadata basename {name}")
            result[name] = value
    public = root.parent / "dataset-stats.json"
    # The normal root is experiments/RUN; support portable fixture/export layout.
    if not public.is_file():
        public = root / "public-dataset-stats.json"
    if public.is_file():
        data = json.loads(public.read_text())
        manifest_sources.append({"file": str(public),
                                 "sha256": hashlib.sha256(public.read_bytes()).hexdigest()})
        for case in data.get("files", []):
            value = {k: case[k] for k in ("file", "sha256", "M", "K", "N", "nnz") if k in case}
            if all(k in value for k in ("M", "K", "N", "nnz")):
                value.update(effective_flops=2 * value["nnz"] * value["N"],
                             logical_B_bytes=4 * value["nnz"] * value["N"],
                             allocated_B_bytes=4 * value["K"] * value["N"],
                             allocated_C_bytes=4 * value["M"] * value["N"])
            value["id"] = Path(case["file"]).stem
            value["panel"] = "public"
            value["metadata_source"] = str(public)
            result.setdefault(Path(case["file"]).name, value)
    return result, manifest_sources


def enrich(record, metadata):
    case = metadata.get(record["file_name"], {})
    record["case_id"] = case.get("id", Path(record["file_name"]).stem)
    record["dataset_sha256"] = case.get("sha256")
    record["dataset_metadata_source"] = case.get("metadata_source")
    for key in ("M", "K", "N", "nnz", "pattern", "seed", "matched_group", "matched_family",
                "logical_B_bytes", "ideal_distinct_B_row_bytes", "allocated_B_bytes",
                "allocated_C_bytes", "effective_flops", "row_stats"):
        if key in case:
            record[key] = case[key]
    if "effective_flops" in case:
        record["effective_gflops_from_manifest"] = case["effective_flops"] / (record["candidate_ms"] * 1e6)
    return record


def parse_log(path, root, metadata):
    lines = path.read_text(errors="replace").splitlines()
    headers = [line for line in lines if line.startswith("VERSION ")]
    if len(headers) != 1:
        return [], f"requires exactly one VERSION header; found {len(headers)}"
    tokens = headers[0].split()
    fields = dict(zip(tokens[::2], tokens[1::2]))
    version = fields.get("VERSION")
    if not version:
        return [], "missing version"
    label = fields.get("LABEL", path.stem.removeprefix(version + "-"))
    round_match = re.search(r"(?:^|[-_])(?:r|round)(\d+)(?:$|[-_])", label)
    round_id = int(round_match.group(1)) if round_match else None
    header_iters = int(fields["ITERS"]) if "ITERS" in fields else None
    panel = panel_name(fields.get("PANEL", "unknown"))
    original_file = None
    section_index = 0
    file_index = 0
    records = []
    source = relative(path, root)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    for line_number, line in enumerate(lines, 1):
        if line == "PUBLIC_PRECISION_PANEL":
            panel, section_index, file_index = "public_multi", section_index + 1, 0
        elif line.startswith("CUSTOM_PRECISION_PANEL "):
            panel = panel_name(line.split(" ", 1)[1])
            section_index, file_index = section_index + 1, 0
        elif line in ("UNCHANGED_PUBLIC_ENTRY", "PUBLIC_SINGLE_PANEL", "ORIGINAL_PUBLIC_SINGLE_PANEL"):
            panel, section_index, file_index = "public_single", section_index + 1, 0
        elif line.startswith("PANEL "):
            panel = panel_name(line.split()[1])
            section_index, file_index = section_index + 1, 0
        case_match = re.match(r"\[case\] (.*?)\s+M=", line)
        if case_match:
            original_file = case_match.group(1)
        payload = None
        scope = None
        if line.startswith("PRECISION "):
            payload = json.loads(line[len("PRECISION "):])
            scope = "precision_multi_file"
            if panel == "unknown":
                raise ValueError(f"PRECISION without panel in {source}:{line_number}")
        elif panel == "public_single" and "性能: ns_spmm=" in line:
            match = re.search(r"ns_spmm=([\d.eE+-]+) ms\s+baseline=([\d.eE+-]+) ms.*?加速比=([\d.eE+-]+)x.*?吞吐=([\d.eE+-]+) GFLOP/s", line)
            if not match or not original_file:
                raise ValueError(f"cannot parse public performance line in {source}:{line_number}")
            candidate, naive, speedup, gflops = map(float, match.groups())
            payload = {"file": original_file, "iters": header_iters,
                       "candidate_ms": candidate, "baseline_ms": naive,
                       "speedup": speedup, "gflops": gflops}
            scope = "original_public_single_file"
        if payload is None:
            continue
        candidate = float(payload["candidate_ms"])
        naive = float(payload["baseline_ms"])
        iters = payload.get("iters", header_iters)
        if not math.isfinite(candidate) or candidate <= 0 or not math.isfinite(naive) or naive <= 0:
            raise ValueError(f"invalid timing in {source}:{line_number}")
        if not isinstance(iters, int) or iters <= 0:
            raise ValueError(f"invalid/missing iters in {source}:{line_number}")
        record = {"observation_id": f"{source}:{line_number}", "version": version,
                  "panel": panel, "scope": scope, "label": label, "round": round_id,
                  "iters": iters, "source_log": source, "source_log_sha256": digest,
                  "source_line": line_number, "section_index": section_index,
                  "file_index": file_index, "file": payload["file"],
                  "file_name": Path(payload["file"]).name,
                  "candidate_ms": candidate, "candidate_us": candidate * 1000,
                  "naive_ms": naive, "reported_speedup_vs_naive": payload.get("speedup"),
                  "reported_gflops": payload.get("gflops"),
                  "time_print_resolution_ms": 0.001 if scope == "original_public_single_file" else None,
                  "raw_payload": payload}
        records.append(enrich(record, metadata))
        file_index += 1
    return records, None


def summarize(root):
    metadata, manifests = load_metadata(root)
    observations, accepted, excluded = [], [], []
    seen_content = set()
    log_paths = sorted(set(root.glob("logs/*.log")) | set(root.glob("remote-logs/*.log")))
    for path in log_paths:
        source = relative(path, root)
        if path.with_suffix(".command.json").is_file():
            excluded.append({"log": source, "reason": "outer run_remote command log"})
            continue
        exit_file = path.with_suffix(".exit")
        if not exit_file.is_file():
            excluded.append({"log": source, "reason": "missing version sublog .exit"})
            continue
        if exit_file.read_text().strip() != "0":
            excluded.append({"log": source, "reason": "version sublog exit was not zero"})
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        # Downloading the same child log to both directories is a duplicate.
        # Equal bytes under distinct independent run labels remain observations.
        identity = (path.name, digest)
        if identity in seen_content:
            excluded.append({"log": source, "reason": "duplicate completed log content"})
            continue
        try:
            records, error = parse_log(path, root, metadata)
        except (ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
            excluded.append({"log": source, "reason": str(exc)})
            continue
        if error:
            excluded.append({"log": source, "reason": error})
            continue
        seen_content.add(identity)
        accepted.append({"log": source, "sha256": digest, "exit": 0,
                         "observation_count": len(records)})
        observations.extend(records)
    groups = collections.defaultdict(list)
    for value in observations:
        key = (value["panel"], value["scope"], value["iters"], value["file_name"], value["version"])
        groups[key].append(value)
    case_summaries, paired_ratios = [], []
    for key, values in sorted(groups.items()):
        panel, scope, iters, file_name, version = key
        controls = groups.get((panel, scope, iters, file_name, CONTROL), [])
        median_us = statistics.median(v["candidate_us"] for v in values)
        control_median = statistics.median(v["candidate_us"] for v in controls) if controls else None
        entry = {"panel": panel, "scope": scope, "iters": iters, "file_name": file_name,
                 "case_id": values[0]["case_id"], "version": version, "count": len(values),
                 "candidate_median_us": median_us,
                 "candidate_min_us": min(v["candidate_us"] for v in values),
                 "candidate_max_us": max(v["candidate_us"] for v in values),
                 "candidate_all_us": [v["candidate_us"] for v in values],
                 "observation_ids": [v["observation_id"] for v in values],
                 "control_median_us": control_median,
                 "control_observation_ids": [v["observation_id"] for v in controls],
                 "speedup_vs_control_ratio_of_medians": control_median / median_us if controls else None}
        for field in ("M", "K", "N", "nnz", "effective_flops", "matched_group", "matched_family"):
            if field in values[0]:
                entry[field] = values[0][field]
        case_summaries.append(entry)
        if version == CONTROL:
            continue
        for value in values:
            exact_controls = [c for c in controls if value["round"] is not None and c["round"] == value["round"]]
            if exact_controls:
                paired_ratios.append({"panel": panel, "scope": scope, "iters": iters,
                                      "file_name": file_name, "version": version, "round": value["round"],
                                      "candidate_observation_id": value["observation_id"],
                                      "control_observation_ids": [c["observation_id"] for c in exact_controls],
                                      "speedup": statistics.median(c["candidate_us"] for c in exact_controls) / value["candidate_us"],
                                      "pairing": "same parsed round, file, panel, scope, iters; control round median if repeated"})
    panel_groups = collections.defaultdict(list)
    for entry in case_summaries:
        panel_groups[(entry["panel"], entry["scope"], entry["iters"], entry["version"])].append(entry)
    panel_summaries = []
    for key, entries in sorted(panel_groups.items()):
        panel, scope, iters, version = key
        valid = [e for e in entries if e["speedup_vs_control_ratio_of_medians"] is not None]
        pairs = [p for p in paired_ratios if (p["panel"], p["scope"], p["iters"], p["version"]) == key]
        by_round = collections.defaultdict(list)
        for pair in pairs:
            by_round[pair["round"]].append(pair)
        panel_summaries.append({"panel": panel, "scope": scope, "iters": iters, "version": version,
                                "case_count": len(entries), "matched_control_case_count": len(valid),
                                "geomean_speedup_vs_control_case_medians": geometric(e["speedup_vs_control_ratio_of_medians"] for e in valid),
                                "worst_case_speedup_vs_control": min((e["speedup_vs_control_ratio_of_medians"] for e in valid), default=None),
                                "paired_rounds": [{"round": round_id, "case_count": len(items),
                                                   "geomean_speedup": geometric(i["speedup"] for i in items),
                                                   "paired_case_records": items}
                                                  for round_id, items in sorted(by_round.items())],
                                "unmatched_files": [e["file_name"] for e in entries if e not in valid]})
    tails, wide = collections.defaultdict(list), collections.defaultdict(list)
    for case in case_summaries:
        if case["panel"] == "tails" and "matched_group" in case:
            tails[(case["matched_group"], case["scope"], case["iters"])].append(case)
        if case["panel"] == "wide" and "matched_family" in case:
            wide[(case["matched_family"], case["scope"], case["iters"])].append(case)
    def matched_panels(mapping, name):
        result = []
        for (family, scope, iters), entries in sorted(mapping.items()):
            versions = collections.defaultdict(list)
            for entry in entries:
                versions[entry["version"]].append(entry)
            result.append({name: family, "scope": scope, "iters": iters,
                           "versions": {version: sorted(items, key=lambda x: (x.get("N", 0), x["file_name"]))
                                        for version, items in sorted(versions.items())}})
        return result
    return {"schema_version": 1, "control": CONTROL, "root": str(root),
            "status": "has_completed_version_measurements" if observations else "no_completed_version_measurements",
            "measurement_rules": ["Only VERSION sublogs with their own .exit=0 are accepted; run_remote outer logs are excluded.",
                                  "Public single-file rounded output and public multi-file precision are separate panels/scopes.",
                                  "Control comparison uses identical file, panel, scope and iteration count; medians retain every accepted round.",
                                  "Paired ratios additionally require equal parsed round; screening medians alone are not final acceptance.",
                                  "Panel geometric means are unweighted descriptive metrics; they are not an official scoring formula.",
                                  "Effective GFLOP/s uses manifest effective_flops / measured time. Logical B demand, ideal distinct-row bytes and allocated bytes are not measured HBM traffic.",
                                  "No candidate selection, guard decision, noise significance or causal attribution is performed by this tool."],
            "manifest_sources": manifests, "accepted_logs": accepted, "excluded_logs": excluded,
            "observations": observations, "case_summaries": case_summaries,
            "panel_summaries": panel_summaries, "paired_case_ratios": paired_ratios,
            "tail_triplets": matched_panels(tails, "matched_group"),
            "wide_families": matched_panels(wide, "matched_family")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    result = summarize(root)
    output = args.output or root / "screen-summary.json"
    output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(f"{output}: {len(result['observations'])} observations, {len(result['accepted_logs'])} completed version sublogs, {len(result['excluded_logs'])} excluded logs")
    for panel in result["panel_summaries"]:
        print(panel["panel"], panel["version"], "iters", panel["iters"], "matched_cases", panel["matched_control_case_count"],
              "geom", panel["geomean_speedup_vs_control_case_medians"])


if __name__ == "__main__":
    main()
