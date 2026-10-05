#!/usr/bin/env python3
"""Independent raw-log frontier screen audit; no imports from screen analyzers.

Only one explicit label/cohort and its public6/tuning16 logs are examined. The
comparison report supplies no timing inputs; all ratios are recomputed from raw
PRECISION lines. No holdout, remote command, GPU or candidate mutation occurs.
"""
import argparse
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import re
import struct

CONTROL = "current_control"
ROOT = Path(__file__).resolve().parents[1]
PHASES = [target+suffix for target in ("original", "precision_bench", "stage3_validate", "frontier_validate") for suffix in ("-configure", "-build")] + [
    "suite111-dynamic56-offset90", "frontier324", "numerical14", "public18-original",
    "public6-gate", "public6-precision50", "tuning16-gate", "tuning16-precision50"]


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def json_read(path):
    def reject(value):
        raise ValueError("nonfinite JSON literal " + value)
    return json.loads(path.read_text(), parse_constant=reject)


def same(a, b):
    return isinstance(a, (float, int)) and isinstance(b, (float, int)) and math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-15)


def gm(values):
    return math.exp(math.fsum(math.log(value) for value in values) / len(values))


def task(logdir, version, label, phase, expected_source):
    prefix = logdir / (version+"-"+label+"-"+phase)
    log, code, command = (prefix.with_suffix(extension) for extension in (".log", ".exit", ".command.json"))
    require(all(p.is_file() for p in (log, code, command)), "missing triplet: " + prefix.name)
    meta = json_read(command)
    require(code.read_text().strip() == "0" and meta["exit_code"] == 0, "nonzero exit: " + prefix.name)
    require((meta["version"], meta["label"], meta["phase"]) == (version, label, phase), "task identity mismatch")
    require(meta["log_sha256"] == sha(log), "log SHA mismatch: " + prefix.name)
    if phase not in PHASES[:8]:
        require(meta["source_sha256"] == expected_source, "source SHA mismatch: " + prefix.name)
    require(datetime.fromisoformat(meta["finished_utc"]) >= datetime.fromisoformat(meta["started_utc"]), "task timestamp inversion")
    return log.read_text(), meta, dict(log=log.name, log_sha256=sha(log), command_sha256=sha(command), exit_sha256=sha(code), exit_code=0)


def fields(line):
    return {key: value for token in line.split() if "=" in token for key, value in [token.split("=", 1)]}


def gate_cases(text, wanted):
    actual = {}
    for line in text.splitlines():
        if line.startswith("PASS case="):
            row = fields(line); filename = row["case"]
            require(filename not in actual, "duplicate gate case: " + filename)
            require(filename in wanted, "unexpected gate case: " + filename)
            shape = tuple(int(row[key]) for key in ("M", "K", "N", "nnz"))
            require(shape == wanted[filename]["dimensions"], "gate shape mismatch: " + filename)
            error, tolerance = float(row["max_error"]), float(row["tolerance"])
            require(math.isfinite(error) and math.isfinite(tolerance) and 0 <= error <= tolerance, "nonfinite/failed gate: " + filename)
            actual[filename] = dict(dimensions=shape, max_error=error, tolerance=tolerance)
    require(set(actual) == set(wanted), "gate case coverage mismatch")
    require(f"VALIDATION_PASS static_cases={len(wanted)} dynamic_frames=0 default_suite=0" in text, "gate final marker missing")
    require("PASS checker_selftest:" in text and not any(line.startswith(("FAIL ", "HIP ERROR")) for line in text.splitlines()), "gate checker/failure marker")
    return actual


def expected_cases(root):
    # Read physical static files and the tuning manifest only; never holdout.
    statistics_path = root.parent / "dataset-stats.json"
    if not statistics_path.is_file(): statistics_path = root / "reference-public-stats.json"
    require(statistics_path.is_file(), "public statistics missing")
    public = [x for x in json_read(statistics_path)["files"] if PurePosixPath(x["file"]).parent == PurePosixPath(".")]
    tuning = json_read(root / "data/tuning/manifest.json")["cases"]
    panels = {}
    for panel, entries in (("public6", public), ("tuning16", tuning)):
        require(len(entries) == (6 if panel == "public6" else 16), "expected panel count differs")
        records = {}
        for entry in entries:
            filename = PurePosixPath(entry["file"]).name
            p = root / ("package/数据集" if panel == "public6" else "data/tuning") / filename
            if not p.is_file() and panel == "public6": p = root.parent.parent / "第二题/数据集" / filename
            require(p.is_file() and sha(p) == entry["sha256"], "physical dataset SHA mismatch: " + filename)
            with p.open("rb") as stream: header = struct.unpack("<IIqqqq", stream.read(40))
            require(header[:2] == (0x5053534E, 1), "bad physical header")
            require(header[2:] == tuple(entry[k] for k in ("M", "K", "N", "nnz")), "metadata/header mismatch")
            records[filename] = dict(case_id=entry.get("id", filename[:-4]), dimensions=header[2:], dataset_sha256=sha(p))
        panels[panel] = records
    return panels


def parse_precision(text, meta, expected, panel):
    result = {}
    order = []
    for line in text.splitlines():
        if not line.startswith("PRECISION "): continue
        row = json.loads(line.partition(" ")[2]); p = PurePosixPath(row["file"]); filename = p.name
        require(filename in expected and filename not in result, "unexpected/duplicate precision case")
        require(type(row["iters"]) is int and row["iters"] == 50, "iteration mismatch")
        for key in ("candidate_ms", "baseline_ms", "speedup", "gflops"):
            require(isinstance(row[key], (int, float)) and math.isfinite(row[key]) and row[key] > 0, "nonfinite/invalid precision field")
        folder = "package/数据集" if panel == "public6" else "data/tuning"
        require(p == PurePosixPath(meta["cwd"]) / folder / filename, "dataset path outside declared cohort/panel")
        require(math.isclose(row["baseline_ms"]/row["candidate_ms"], row["speedup"], rel_tol=2e-9), "naive speedup inconsistency")
        result[filename] = row; order.append(row["file"])
    require(set(result) == set(expected), "precision panel case coverage mismatch")
    require(meta["files"] == order and meta["command"][1:] == ["50", *order], "precision command/path/order mismatch")
    require(bool(re.fullmatch(r"[0-9a-f]{64}", meta["binary_sha256"])), "invalid recorded precision binary SHA")
    return result


def audit(root, label, reference):
    logdir = root / "logs"; expected = expected_cases(root)
    versions = sorted({p.name.removesuffix("-"+label+"-completed.json") for p in logdir.glob("*-"+label+"-completed.json")} |
                      {p.name.removesuffix("-"+label+"-public6-precision50.log") for p in logdir.glob("*-"+label+"-public6-precision50.log")} |
                      {r["version"] for r in reference["results"]})
    require(CONTROL in versions and reference["label"] == label, "cohort/control/label mismatch")
    protocol = json_read(root / "protocol.json"); require(protocol["baseline"] == CONTROL, "unexpected control")
    gathered, provenance, flags = {}, {}, {}
    for version in versions:
        expected_source = sha(root / "candidates" / (version+".hip"))
        if version == CONTROL: require(expected_source == protocol["baseline_sha256"], "baseline SHA mismatch")
        completed_path = logdir / f"{version}-{label}-completed.json"; completed = json_read(completed_path)
        require(completed["source_sha256"] == expected_source and completed["all_success"] is True and completed["holdout_untouched"] is True, "completed marker invalid")
        flags[version] = completed["flags"]
        raw, metadata, certificates = {}, {}, []
        for phase in PHASES:
            text, meta, certificate = task(logdir, version, label, phase, expected_source)
            raw[phase] = text; metadata[phase] = meta; certificates.append(certificate)
        require("VALIDATION_PASS static_cases=111 dynamic_frames=56 default_suite=1" in raw["suite111-dynamic56-offset90"] and
                "PASS alignment_probes cases=90" in raw["suite111-dynamic56-offset90"] and
                "PASS same_address_dynamic frames=56" in raw["suite111-dynamic56-offset90"], "stage3 suite marker/count missing")
        frontier = raw["frontier324"]
        require("FRONTIER_VALIDATION_PASS static_cases=76 static_launches=228 dynamic_suites=12 dynamic_frames=96 total_checked_launches=324 original_stage3_separate=1" in frontier, "frontier marker/count mismatch")
        require(sum(line.startswith("PASS case=") for line in frontier.splitlines()) == 76 and
                sum(line.startswith("PASS frontier_dynamic_frame=") for line in frontier.splitlines()) == 96 and
                sum(line.startswith("PASS frontier_same_address_dynamic ") for line in frontier.splitlines()) == 12, "frontier individual coverage differs")
        require("VALIDATION_PASS static_cases=14 dynamic_frames=0 default_suite=0" in raw["numerical14"] and
                sum(line.startswith("PASS case=") for line in raw["numerical14"].splitlines()) == 14, "numerical gate count missing")
        for line in raw["numerical14"].splitlines():
            if line.startswith("PASS case="):
                row=fields(line); error=float(row["max_error"]); tolerance=float(row["tolerance"])
                require(math.isfinite(error) and math.isfinite(tolerance) and 0 <= error <= tolerance, "numerical gate nonfinite/failed")
        original = raw["public18-original"]
        correct = [tuple(map(int, x)) for x in re.findall(r"正确性汇总: (\d+)/(\d+) 通过", original)]
        require(sum(a for a,b in correct) == sum(b for a,b in correct) == 18 and "ALL PUBLIC TESTS PASSED" in original, "original18 correctness missing")
        require("正确性: FAIL" not in original, "original correctness failure")
        gathered[version] = {}
        for panel in expected:
            precision = parse_precision(raw[panel+"-precision50"], metadata[panel+"-precision50"], expected[panel], panel)
            gates = gate_cases(raw[panel+"-gate"], expected[panel])
            gate_command = metadata[panel+"-gate"]["command"]
            require(gate_command[1::2] == ["--dataset"] * len(expected[panel]) and gate_command[2::2] == [r["file"] for r in precision.values()], "gate command paths/order mismatch")
            gathered[version][panel] = dict(rows=precision, gates=gates, metadata=metadata[panel+"-precision50"])
        require(metadata["public6-precision50"]["binary_sha256"] == metadata["tuning16-precision50"]["binary_sha256"], "precision executable changed between panels")
        provenance[version] = dict(source_sha256=expected_source, recorded_precision_binary_sha256=metadata["public6-precision50"]["binary_sha256"],
                                   physical_binary_rehashed=False, gate_binary_SHA_recorded=False,
                                   completed_marker_sha256=sha(completed_path), tasks=certificates)
    require(all(value == flags[CONTROL] for value in flags.values()), "different original flags across variants")
    require(set(re.findall(r"--offload-arch=(gfx\d+)", " ".join(flags[CONTROL].values()))) == {"gfx906","gfx926","gfx928","gfx936"}, "architecture flags differ")
    results = []
    matches = []
    require(set(versions) == {r["version"] for r in reference["results"]}, "reference version coverage differs")
    reference_versions = {r["version"]: r for r in reference["results"]}
    for version in versions:
        panels = {}
        for panel, desired in expected.items():
            candidate = gathered[version][panel]; control = gathered[CONTROL][panel]
            rows = []
            reference_panel = reference_versions[version]["panels"][panel]
            reference_cases = {r["file_name"]: r for r in reference_panel["cases"]}
            for filename in sorted(desired):
                a, b = control["rows"][filename], candidate["rows"][filename]
                require(a["file"] == b["file"] and a["iters"] == b["iters"] == 50, "paired path/iteration mismatch")
                ratio = a["candidate_ms"] / b["candidate_ms"]
                row = dict(desired[filename], file_name=filename, path=a["file"], control_ms=a["candidate_ms"], candidate_ms=b["candidate_ms"],
                           speedup_vs_control=ratio, latency_change_percent=(1/ratio-1)*100,
                           independent_gate=candidate["gates"][filename])
                rows.append(row)
                other=reference_cases[filename]
                require(all(same(row[k],other[k]) for k in ("control_ms","candidate_ms","speedup_vs_control")), "reference per-case timing/ratio mismatch")
                matches.append(dict(version=version,panel=panel,file_name=filename,match=True))
            value = gm([row["speedup_vs_control"] for row in rows])
            require(same(value, reference_panel["equal_case_geomean"]), "reference panel GM mismatch")
            worst=min(rows,key=lambda row:row["speedup_vs_control"])
            panels[panel]=dict(case_count=len(rows), equal_case_geomean=value, worst_case=worst,
                               cases_over_5pct_latency_regression=[row["file_name"] for row in rows if row["speedup_vs_control"] < 1/1.05],
                               cases=rows, started_utc=candidate["metadata"]["started_utc"],
                               minutes_after_control=(datetime.fromisoformat(candidate["metadata"]["started_utc"])-datetime.fromisoformat(control["metadata"]["started_utc"])).total_seconds()/60)
        mechanisms={prefix:[row for row in panels["tuning16"]["cases"] if row["case_id"].startswith(prefix)][0] for prefix in ("ft11_","ft12_","ft14_")}
        results.append(dict(version=version,correctness_and_log_audit_pass=True,panels=panels,mechanism_cases=mechanisms,provenance=provenance[version]))
    return dict(schema_version=1,audit="independent raw PRECISION + separate correctness/source/log provenance audit",label=label,
                version_count=len(versions),candidate_count_excluding_control=len(versions)-1,passed_candidates_excluding_control=len(versions)-1,
                audited_task_triplets=len(PHASES)*len(versions), audited_case_pairs=len(matches),
                reference_comparison_all_match=True, reference_label=reference["label"], reference_type=reference["report_type"],
                ratio_definition="same label full path: control candidate_ms / candidate candidate_ms; naive baseline_ms excluded", flags=flags[CONTROL],
                limitations=["one ordered 50-iteration screening process per variant/panel; not balanced final pairs or significance", "recorded precision EXE SHA agrees across panels; executable files not downloaded/rehashed", "screen gate metadata records source SHA, not gate executable SHA; final snapshot is still required"],
                holdout_read=False,results=results,case_comparison=matches)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,default=ROOT)
    parser.add_argument("--label",required=True)
    parser.add_argument("--compare",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    require(not args.output.exists(), "refusing overwrite audit output")
    value=audit(args.root.resolve(),args.label,json_read(args.compare))
    value["reference_file_sha256"]=sha(args.compare)
    with args.output.open("x",encoding="utf-8") as stream: json.dump(value,stream,indent=2,ensure_ascii=False,allow_nan=False); stream.write("\n")
    print("INDEPENDENT_SCREEN_PASS",args.label,"candidates",value["passed_candidates_excluding_control"],"tasks",value["audited_task_triplets"],"case_pairs",value["audited_case_pairs"],"reference_all_match",value["reference_comparison_all_match"])
    for row in value["results"]:
        print(row["version"], "public6",row["panels"]["public6"]["equal_case_geomean"],"tuning16",row["panels"]["tuning16"]["equal_case_geomean"])


if __name__=="__main__": main()
