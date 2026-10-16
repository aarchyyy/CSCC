#!/usr/bin/env python3
"""Independently validate matched qualification logs, never execute a command.

Reads the exact saved command payload and frozen manifests; validates every
process and postcheck before calculating paired ratios. This tool intentionally
rejects incomplete evidence. combination_screen remains a separate scope.
"""
import argparse
import ast
import base64
import hashlib
import json
import math
from pathlib import Path
import re
import shlex
import statistics

ROUND = Path(__file__).resolve().parents[1]
P2 = ROUND.parents[1]
CONTROL_SHA = "55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0"
REMOTE_ROOT = "/root/private_data/p2-workspace-20261008"
MODE = {"mode": "matched_ns_only_event_v1", "warmups": 5, "caller_stream": 0,
        "output_offset_bytes": 16, "guard_floats_each_end": 4,
        "naive_baseline_timed": False}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pairs_no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "Duplicate JSON field: " + key)
        result[key] = value
    return result


def strict_json(text):
    def reject_constant(value):
        raise ValueError("Nonfinite JSON constant: " + value)
    return json.loads(text, object_pairs_hook=pairs_no_duplicates, parse_constant=reject_constant)


def read_json(path):
    return strict_json(path.read_text())


def finite_number(value, nonnegative=False, positive=False):
    return (type(value) in (int, float) and math.isfinite(value)
            and (not nonnegative or value >= 0) and (not positive or value > 0))


def hash_value(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value) is not None


def load_payload(path):
    command = shlex.split((path.parent / "command.sh").read_text())
    require(command[:2] == ["python3", "-c"] and len(command) == 3,
            "Unexpected saved command layout")
    tree = ast.parse(command[2])
    assignment = tree.body[0]
    require(isinstance(assignment, ast.Assign) and len(assignment.targets) == 1
            and isinstance(assignment.targets[0], ast.Name)
            and assignment.targets[0].id == "payload", "Missing original literal payload")
    return ast.literal_eval(assignment.value)


def expected_inventory(panels):
    inventory = []
    reference = read_json(ROUND / "reference-manifest.json")["manifest"]["files"]
    for panel in panels:
        if panel == "public":
            for entry in reference:
                path = entry["path"]
                if (path.startswith("reference/数据集/") and path.endswith(".bin")
                        and "/dynamic/" not in path):
                    inventory.append(dict(panel=panel, file=Path(path).name,
                                          sha256=entry["sha256"], relative=path))
        else:
            manifest = read_json(ROUND / "data" / panel / "manifest.json")
            for entry in manifest["cases"]:
                inventory.append(dict(panel=panel, file=entry["file"], sha256=entry["sha256"],
                                      relative="experiments/" + ROUND.name + "/data/" + panel + "/" + entry["file"]))
    return inventory


def validate_payload(payload, require_acceptance):
    versions = payload["versions"]
    require(isinstance(versions, list) and len(versions) == 2
            and versions[0] == "current_control" and len(set(versions)) == 2
            and all(isinstance(v, str) and re.fullmatch("[a-zA-Z0-9_]+", v) for v in versions),
            "Expected exactly control followed by one ordinary candidate version")
    require(type(payload["rounds"]) is int and 1 <= payload["rounds"] <= 100,
            "Invalid process-pair count")
    require(type(payload["iters"]) is int and 1 <= payload["iters"] <= 1000000,
            "Invalid iteration count")
    panels = payload["panels"]
    require(isinstance(panels, list) and panels and len(set(panels)) == len(panels)
            and all(p in ("public", "tuning", "holdout") for p in panels), "Invalid panels")
    require(payload["cases"] == expected_inventory(panels), "Expected complete frozen case inventory differs")
    require(len({x["file"] for x in payload["cases"]}) == len(payload["cases"]), "Duplicate case filename")
    reference = read_json(ROUND / "reference-manifest.json")
    require(payload["manifest_sha256"] == reference["manifest_sha256"], "Reference manifest mismatch")
    require(set(payload["sources"]) == set(versions), "Source version inventory differs")
    for version in versions:
        source = ROUND / ("control/solution_template.hip" if version == "current_control"
                          else "candidates/" + version + ".hip")
        require(hash_value(payload["sources"][version]) and source.is_file()
                and sha(source.read_bytes()) == payload["sources"][version], "Frozen source mismatch: " + version)
    require(payload["sources"]["current_control"] == CONTROL_SHA, "Control is not frozen 553")
    validator = payload["validator"]
    wrapper = base64.b64decode(validator["content"], validate=True)
    require(sha(wrapper) == validator["sha256"]
            and sha((ROUND / "validation/matched_bench.hip").read_bytes()) == validator["sha256"],
            "Matched wrapper hash mismatch")
    require(payload["scope"] in ("combination_screen", "final_acceptance"), "Unrecognized scope")
    if require_acceptance:
        require(payload["scope"] == "final_acceptance", "Screen is not final acceptance")
    if payload["scope"] == "final_acceptance":
        require(payload["rounds"] == 6 and payload["iters"] == 200
                and panels == ["public", "holdout"], "Final acceptance requires six pairs x200 public+holdout")
        frozen = payload["freeze"]
        require(isinstance(frozen, dict) and hash_value(frozen["sha256"]), "Missing acceptance freeze")
        raw = base64.b64decode(frozen["content"], validate=True)
        require(sha(raw) == frozen["sha256"]
                and (ROUND / "acceptance-freeze.json").read_bytes() == raw, "Freeze hash or bytes mismatch")
        declaration = strict_json(raw.decode())
        require(declaration["frozen"] is True and declaration["candidates"] == payload["sources"], "Freeze source mismatch")
        protocol = declaration["protocol"]
        require(protocol["pairs"] == 6 and protocol["iters"] == 200 and protocol["panels"] == panels,
                "Freeze measurement plan differs")
        require(declaration.get("validator_sha256") == validator["sha256"]
                and protocol.get("mode") == MODE["mode"], "Freeze must bind wrapper SHA and timing mode")
        holdout = read_json(ROUND / "data/holdout/manifest.json")
        require(holdout["acceptance_freeze"]["sha256"] == frozen["sha256"], "Holdout was generated under another freeze")
    else:
        require(payload["freeze"] is None, "Screen unexpectedly supplies a promotion freeze")
    return versions


def validate_receipt(receipt, version, payload):
    required = {"version", "source_sha256", "official_sha256", "validator_sha256",
                "binary_sha256", "flags", "flags_sha256", "compile_flags_sha256", "cmake_sha256"}
    require(set(receipt) == required, "Unexpected matched receipt fields")
    require(receipt["version"] == version and receipt["source_sha256"] == payload["sources"][version]
            and receipt["validator_sha256"] == payload["validator"]["sha256"], "Receipt binding mismatch")
    require(all(hash_value(receipt[k]) for k in required if k.endswith("sha256")), "Malformed receipt hash")
    require(isinstance(receipt["flags"], str) and sha(receipt["flags"].encode()) == receipt["flags_sha256"], "Flags text/hash mismatch")
    wrapper_directory = payload["remote"] + "/versions/" + version + "/matched_bench-src"
    normalized_flags = receipt["flags"].replace(wrapper_directory, "<MATCHED_SOURCE_DIR>")
    require(sha(normalized_flags.encode()) == receipt["compile_flags_sha256"],
            "Compile flags normalization is not exact matched-source-directory replacement")
    expected_cmake = (P2 / "第二题/测试代码/CMakeLists.txt").read_text().replace("test_spmm", "matched_bench")
    require(sha(expected_cmake.encode()) == receipt["cmake_sha256"], "Matched CMake differs from frozen evaluator recipe")


def recorded_build_receipts():
    receipts = {}
    for folder in sorted((ROUND / "logs").glob("*-matched-build")):
        exit_path = folder / "exit-code.txt"
        if not exit_path.exists() or exit_path.read_text().strip() != "0":
            continue
        text = (folder / "run.log").read_text()
        if text.splitlines().count("MATCHED_BUILD_PASS") != 1:
            continue
        for line in text.splitlines():
            if line.startswith("MATCHED_BUILD_RECEIPT "):
                item = strict_json(line[len("MATCHED_BUILD_RECEIPT "):])
                if "compile_flags_sha256" not in item:
                    continue  # Historical v1 receipt is retained, not reused for v2 qualification.
                previous = receipts.setdefault(item["version"], item)
                require(previous == item, "Contradictory matched build receipts for one version")
    return receipts


def audit(path, require_acceptance=False, builds=None):
    require((path.parent / "exit-code.txt").read_text().strip() == "0", "Nonzero or incomplete orchestrator exit")
    payload = load_payload(path)
    versions = validate_payload(payload, require_acceptance)
    inventory = payload["cases"]
    expected_paths = [REMOTE_ROOT + "/" + x["relative"] for x in inventory]
    case_metadata = dict(zip(expected_paths, inventory))
    expected_sequence = [(pair, version, position) for pair in range(payload["rounds"])
                         for position, version in enumerate(versions if pair % 2 == 0 else list(reversed(versions)))]
    builds = recorded_build_receipts() if builds is None else builds
    receipts, rows, posts, process_order = {}, {}, {}, []
    active = None
    plan_seen = pass_seen = False
    expected_plan = {k: payload[k] for k in ("versions", "sources", "rounds", "iters", "panels", "cases", "scope")}
    for lineno, line in enumerate(path.read_text().splitlines(), 1):
        label, sep, raw = line.partition(" ")
        if label == "QUALIFICATION_PLAN":
            require(not plan_seen and not process_order and not active, "Repeated or late plan marker")
            require(strict_json(raw) == expected_plan, "Printed plan differs from exact saved command")
            plan_seen = True
        elif label == "QUALIFY_PROCESS_BEGIN":
            require(plan_seen and active is None and not pass_seen, "Process begin outside valid schedule")
            record = strict_json(raw)
            require(set(record) == {"pair", "version", "order", "receipt"}, "Unexpected process begin fields")
            identity = (record["pair"], record["version"], record["order"])
            require(type(record["pair"]) is int and type(record["order"]) is int
                    and len(process_order) < len(expected_sequence)
                    and identity == expected_sequence[len(process_order)], "AB/BA process order mismatch")
            version = record["version"]
            validate_receipt(record["receipt"], version, payload)
            require(record["receipt"] == builds.get(version), "Runtime receipt differs from completed build evidence")
            if version in receipts:
                require(receipts[version] == record["receipt"], "Receipt changed between pairs")
            receipts[version] = record["receipt"]
            process_order.append(identity)
            active = dict(pair=record["pair"], version=version, mode=False, command=False,
                          completed=False, file_index=0, pending=None)
        elif label == "COMMAND" and active is not None:
            require(not active["command"] and not active["mode"], "Duplicate or late matched process command")
            command = strict_json(raw)
            expected_command = ["timeout", "1800", payload["remote"] + "/versions/" + active["version"]
                                + "/matched_bench-build/matched_bench", str(payload["iters"])] + expected_paths
            require(command == expected_command, "Actual process argv differs from frozen inventory/mode")
            active["command"] = True
        elif label == "MATCHED_MODE":
            require(active is not None and active["command"] and not active["mode"]
                    and active["file_index"] == 0, "Repeated or misplaced matched mode")
            mode = strict_json(raw)
            require(mode == MODE and type(mode["naive_baseline_timed"]) is bool,
                    "Wrong wrapper timing mode")
            active["mode"] = True
        elif label == "MATCHED_POSTCHECK":
            require(active is not None and active["mode"] and not active["completed"]
                    and active["pending"] is None and active["file_index"] < len(expected_paths),
                    "Unexpected postcheck")
            record = strict_json(raw)
            require(set(record) == {"file", "finite", "guards", "max_error", "reference_norm", "tolerance", "pass"},
                    "Unexpected postcheck fields")
            require(record["file"] == expected_paths[active["file_index"]], "Missing, duplicate, or reordered postcheck case")
            require(all(record[k] is True for k in ("finite", "guards", "pass")), "Failed finite/guard/pass gate")
            require(all(finite_number(record[k], nonnegative=True) for k in ("max_error", "reference_norm", "tolerance")),
                    "Invalid postcheck numeric quantity")
            expected_tolerance = 1e-3 + 1e-4 * record["reference_norm"]
            # The wrapper prints 12 significant digits. This checks the formula's
            # serialization error only; the actual error must still be <= printed tol.
            require(math.isclose(record["tolerance"], expected_tolerance, rel_tol=1e-11, abs_tol=5e-16),
                    "Postcheck tolerance is not the original formula")
            require(record["max_error"] <= record["tolerance"], "Postcheck error exceeds original tolerance")
            active["pending"] = record
        elif label == "PRECISION":
            require(active is not None and active["pending"] is not None and not active["completed"],
                    "Timing row is not bound to a successful postcheck")
            row = strict_json(raw)
            require(set(row) == {"file", "iters", "candidate_ms", "baseline_ms", "speedup", "gflops", "mode"},
                    "Unexpected matched precision fields")
            require(row["file"] == active["pending"]["file"] and type(row["iters"]) is int
                    and row["iters"] == payload["iters"] and row["mode"] == MODE["mode"]
                    and row["baseline_ms"] is None and row["speedup"] is None,
                    "Mixed scope, wrong iters, or mismatched timing/postcheck")
            require(finite_number(row["candidate_ms"], positive=True)
                    and finite_number(row["gflops"], nonnegative=True), "Invalid timing throughput")
            key = (active["pair"], active["version"], row["file"])
            require(key not in rows, "Duplicate timing row")
            rows[key], posts[key] = row, active["pending"]
            active["pending"] = None
            active["file_index"] += 1
        elif line == "MATCHED_ALL_DATASETS_PASSED":
            require(active is not None and active["mode"] and not active["completed"]
                    and active["pending"] is None and active["file_index"] == len(expected_paths),
                    "Early, repeated, or incomplete wrapper success marker")
            active["completed"] = True
        elif label == "QUALIFY_PROCESS_END":
            require(active is not None and active["completed"], "Process ended without complete wrapper success")
            record = strict_json(raw)
            require(set(record) == {"pair", "version", "exit_code"}
                    and record["pair"] == active["pair"] and record["version"] == active["version"]
                    and type(record["exit_code"]) is int and record["exit_code"] == 0, "Process exit or identity mismatch")
            active = None
        elif line == "QUALIFICATION_PASS":
            require(plan_seen and active is None and not pass_seen
                    and process_order == expected_sequence, "Incomplete, duplicate, or early final success marker")
            pass_seen = True
        elif label.startswith(("QUALIFY_", "QUALIFICATION_", "MATCHED_")):
            raise ValueError("Unexpected/failure qualification marker at line " + str(lineno))
    require(plan_seen and pass_seen and active is None and process_order == expected_sequence, "Incomplete qualification")
    expected_keys = {(pair, version, file) for pair in range(payload["rounds"])
                     for version in versions for file in expected_paths}
    require(set(rows) == expected_keys == set(posts), "Incomplete exact timing/postcheck matrix")
    require(len({r["compile_flags_sha256"] for r in receipts.values()}) == 1
            and len({r["cmake_sha256"] for r in receipts.values()}) == 1, "Comparison build flags or CMake differ")
    if payload["scope"] == "final_acceptance":
        declaration = strict_json(base64.b64decode(payload["freeze"]["content"]).decode())
        require(declaration.get("binaries") == {v: r["binary_sha256"] for v, r in receipts.items()},
                "Matched ELF identities differ from pre-holdout freeze")
        require(declaration.get("flags_sha256") == {v: r["flags_sha256"] for v, r in receipts.items()}
                and declaration.get("compile_flags_sha256") == next(iter(receipts.values()))["compile_flags_sha256"]
                and declaration.get("matched_cmake_sha256") == next(iter(receipts.values()))["cmake_sha256"],
                "Freeze must bind per-version raw flags, exact normalized flags and matched CMake")
    per_case = {}
    control, candidate = versions
    for file in expected_paths:
        ratios = [rows[pair, control, file]["candidate_ms"] / rows[pair, candidate, file]["candidate_ms"]
                  for pair in range(payload["rounds"])]
        median = statistics.median(ratios)
        meta = case_metadata[file]
        per_case[meta["file"]] = dict(panel=meta["panel"], raw_speedups=ratios,
                                     speedup_median=median, median_delay_percent=100 * (1 / median - 1),
                                     slower_pairs=sum(x < 1 for x in ratios),
                                     delay_gt5_percent_pairs=sum(x < 1 / 1.05 for x in ratios),
                                     control_ms=[rows[p, control, file]["candidate_ms"] for p in range(payload["rounds"])],
                                     candidate_ms=[rows[p, candidate, file]["candidate_ms"] for p in range(payload["rounds"])])
    panel_reports = {}
    for panel in payload["panels"]:
        subset = {file: item for file, item in per_case.items() if item["panel"] == panel}
        worst = max(subset, key=lambda file: subset[file]["median_delay_percent"])
        panel_reports[panel] = dict(case_count=len(subset), equal_case_gm=math.exp(statistics.mean(
            math.log(item["speedup_median"]) for item in subset.values())),
                                  worst_case=worst, worst_median_delay_percent=subset[worst]["median_delay_percent"])
    return dict(status="MATCHED_EVIDENCE_PASS", scope=payload["scope"], log=str(path),
                log_sha256=sha(path.read_bytes()), command_sha256=sha((path.parent / "command.sh").read_bytes()),
                iterations=payload["iters"], pairs=payload["rounds"], process_count=len(process_order),
                row_count=len(rows), receipts=receipts, panels=panel_reports, cases=per_case,
                raw_rows=[dict(pair=key[0], version=key[1], **row, postcheck=posts[key]) for key, row in rows.items()],
                limitations="Recorded execution evidence; no independent live GPU rehash, no official rank/hidden-score inference")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("logs", nargs="+", type=Path)
    parser.add_argument("--require-acceptance", action="store_true")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    report = {"panels": [audit(path, args.require_acceptance) for path in args.logs]}
    if args.out:
        args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    for panel in report["panels"]:
        print(panel["scope"], "rows", panel["row_count"], "processes", panel["process_count"], panel["panels"])


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, SyntaxError, json.JSONDecodeError) as error:
        raise SystemExit("MATCHED_EVIDENCE_FAIL " + str(error))
