#!/usr/bin/env python3
"""Independent local-only audit of recorded design-round evidence.

No remote commands, official inputs, candidates, or shared tools are modified.
Expected case/version/iteration sets come from recorded commands and manifests,
not from the observed timing-row union. In-progress screens are reported only.
"""
import ast
import hashlib
import json
import math
from pathlib import Path
import re
import shlex
import statistics
import subprocess
import sys
import tempfile

ROUND = Path(__file__).resolve().parents[1]
EXPECTED_CONTROL = "55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def command_payload(folder):
    command = shlex.split((folder / "command.sh").read_text())
    assert command[:2] == ["python3", "-c"] and len(command) == 3
    tree = ast.parse(command[2])
    assignment = tree.body[0]
    assert isinstance(assignment, ast.Assign)
    assert len(assignment.targets) == 1 and assignment.targets[0].id == "payload"
    return ast.literal_eval(assignment.value)


def source_path(version):
    return ROUND / ("control/solution_template.hip" if version == "current_control"
                    else "candidates/" + version + ".hip")


def expected_files(panel):
    if panel != "public":
        manifest = json.loads((ROUND / "data" / panel / "manifest.json").read_text())
        return [x["file"] for x in manifest["cases"]]
    manifest = json.loads((ROUND / "reference-manifest.json").read_text())["manifest"]
    return sorted(Path(x["path"]).name for x in manifest["files"]
                  if Path(x["path"]).parent.as_posix() == "reference/数据集"
                  and x["path"].endswith(".bin"))


def screen_audit(folder, build_receipts):
    text = (folder / "run.log").read_text()
    payload = command_payload(folder)
    exit_path = folder / "exit-code.txt"
    if not exit_path.exists():
        return {"log": str(folder / "run.log"), "status": "IN_PROGRESS",
                "rows_observed": sum(x.startswith("PRECISION ") for x in text.splitlines())}
    assert int(exit_path.read_text()) == 0, "screen command failed"
    assert text.splitlines().count("SCREEN_PASS") == 1
    versions = payload["versions"]
    assert len(set(versions)) == len(versions) and "current_control" in versions
    assert all(re.fullmatch("[a-zA-Z0-9_]+", v) for v in versions)
    iters, rounds = payload["iters"], payload["rounds"]
    assert iters > 0 and rounds > 0
    panel = payload.get("panel", "public")
    cases = expected_files(panel)
    assert len(set(cases)) == len(cases)
    gates, rows, correctness = {}, {}, {}
    current = None
    correct_version, pending_correct = None, None
    for line in text.splitlines():
        if line.startswith("GATE_VERSION "):
            receipt = json.loads(line[len("GATE_VERSION "):])
            version = receipt["version"]
            assert version in versions and version not in gates
            assert receipt["source_sha256"] == sha(source_path(version))
            assert receipt == build_receipts[version], "gate versus recorded build receipt mismatch"
            gates[version] = receipt
            correct_version = version
        elif line.startswith("COMMAND "):
            args = json.loads(line[len("COMMAND "):])
            if "--correctness-only" in args:
                assert correct_version in gates
                expected_exe = payload["remote"] + "/versions/" + correct_version + "/build/test_spmm"
                assert args[0] == expected_exe and args[1] == "--correctness-only"
                assert len(args) in (2, 3)
                pending_correct = (correct_version, None if len(args) == 2 else args[2])
        elif line.startswith("正确性汇总: "):
            match = re.fullmatch(r"正确性汇总: ([0-9]+)/([0-9]+) 通过", line)
            assert match and pending_correct is not None and pending_correct not in correctness
            passed, total = map(int, match.groups())
            assert passed == total == (4 if pending_correct[1] is None else 1)
            correctness[pending_correct] = total
            pending_correct = None
        elif line.startswith("TIMING_VERSION "):
            current = json.loads(line[len("TIMING_VERSION "):])
            assert current["version"] in versions and current["round"] in range(rounds)
        elif line.startswith("PRECISION "):
            assert current is not None
            item = json.loads(line[len("PRECISION "):])
            case = Path(item["file"]).name
            key = (current["version"], current["round"], case)
            assert key not in rows and case in cases
            assert item["iters"] == iters
            assert math.isfinite(item["candidate_ms"]) and item["candidate_ms"] > 0
            rows[key] = item
    assert set(gates) == set(versions)
    if panel == "public":
        reference = json.loads((ROUND / "reference-manifest.json").read_text())["manifest"]
        datasets = ["/root/private_data/p2-workspace-20261008/" + x["path"]
                    for x in reference["files"] if x["path"].endswith(".bin")]
    else:
        datasets = [payload["remote"] + "/data/" + panel + "/" + c for c in cases]
    expected_correctness = {(v, d) for v in versions for d in [None] + datasets}
    assert set(correctness) == expected_correctness, "complete correctness invocation set mismatch"
    expected = {(v, r, c) for v in versions for r in range(rounds) for c in cases}
    assert set(rows) == expected, "complete expected timing matrix mismatch"
    reports = {}
    for version in versions:
        if version == "current_control":
            continue
        per_case = {}
        for case in cases:
            ratios = [rows["current_control", r, case]["candidate_ms"] /
                      rows[version, r, case]["candidate_ms"] for r in range(rounds)]
            per_case[case] = {"raw_speedups": ratios, "speedup_median": statistics.median(ratios)}
        reports[version] = {"equal_case_gm": math.exp(statistics.mean(
            math.log(x["speedup_median"]) for x in per_case.values())), "cases": per_case}
    return {"log": str(folder / "run.log"), "log_sha256": sha(folder / "run.log"),
            "command_sha256": sha(folder / "command.sh"), "status": "PASS",
            "panel": panel, "iterations": iters, "rounds": rounds,
            "case_count": len(cases), "version_count": len(versions), "row_count": len(rows),
            "correctness_pass_total_reported": sum(correctness.values()),
            "scope": "complete screening matrix and recorded receipts; no live binary rehash",
            "reports": reports}


def analyzer_negative_controls(original):
    lines = original.read_text().splitlines()
    cases = sorted({Path(json.loads(x[len("PRECISION "):])["file"]).name
                    for x in lines if x.startswith("PRECISION ")})
    selected_case = cases[0]
    variants = {"unmodified_control": lines}
    variants["drop_whole_case"] = [x for x in lines if not (
        x.startswith("PRECISION ") and Path(json.loads(x[len("PRECISION "):])["file"]).name == selected_case)]
    dropped_one, single = False, []
    for x in lines:
        if x.startswith("PRECISION ") and not dropped_one:
            dropped_one = True
        else:
            single.append(x)
    variants["drop_single_row"] = single
    variants["drop_screen_marker"] = [x for x in lines if x != "SCREEN_PASS"]
    first_row = next(x for x in lines if x.startswith("PRECISION "))
    duplicate = []
    inserted = False
    for line in lines:
        duplicate.append(line)
        if line == first_row and not inserted:
            duplicate.append(line)
            inserted = True
    variants["duplicate_row"] = duplicate
    variants["nonzero_exit"] = lines
    changed_iters = []
    for x in lines:
        if x.startswith("PRECISION "):
            item = json.loads(x[len("PRECISION "):]); item["iters"] = 0
            x = "PRECISION " + json.dumps(item)
        changed_iters.append(x)
    variants["zero_iterations_in_all_rows"] = changed_iters
    results = {}
    with tempfile.TemporaryDirectory(prefix="p2-evidence-audit-") as tmp:
        for name, content in variants.items():
            folder = Path(tmp) / name
            folder.mkdir()
            log = folder / "run.log"
            log.write_text("\n".join(content) + "\n")
            (folder / "command.sh").write_bytes((original.parent / "command.sh").read_bytes())
            (folder / "exit-code.txt").write_text("1\n" if name == "nonzero_exit" else "0\n")
            p = subprocess.run([sys.executable, str(ROUND / "tools/analyze_screens.py"), str(log)],
                               capture_output=True, text=True)
            results[name] = {"analyzer_exit_code": p.returncode,
                             "accepted_by_current_analyzer": p.returncode == 0}
            assert (p.returncode == 0) == (name == "unmodified_control")
    return results


def main():
    formal = ROUND.parents[1] / "第二题/测试代码/solution_template.hip"
    assert sha(formal) == EXPECTED_CONTROL == sha(ROUND / "control/solution_template.hip")
    receipts = {}
    for log in sorted((ROUND / "logs").glob("*/run.log")):
        for line in log.read_text().splitlines():
            if line.startswith("BUILD_RECEIPT "):
                item = json.loads(line[len("BUILD_RECEIPT "):])
                previous = receipts.setdefault(item["version"], item)
                assert previous == item, "different build receipt for one version"
    screens = []
    for folder in sorted((ROUND / "logs").glob("*-screen")):
        screens.append(screen_audit(folder, receipts))
    completed = [x for x in screens if x["status"] == "PASS"]
    result = {"audit_scope": "local read-only evidence audit; no remote runs",
              "formal_source_sha256": sha(formal), "screens": screens,
              "analyzer_negative_controls": analyzer_negative_controls(Path(completed[0]["log"])),
              "holdout_generated": (ROUND / "data/holdout").exists(),
              "acceptance_freeze_exists": (ROUND / "acceptance-freeze.json").exists(),
              "status": "SCREEN_EVIDENCE_AUDIT_PASS_WITH_HARNESS_LIMITATIONS"}
    out = ROUND / "reviews/acceptance-design-current.json"
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({"status": result["status"], "out": str(out),
                      "completed_screens": len(completed),
                      "in_progress_screens": len(screens)-len(completed),
                      "analyzer_negative_controls": result["analyzer_negative_controls"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
