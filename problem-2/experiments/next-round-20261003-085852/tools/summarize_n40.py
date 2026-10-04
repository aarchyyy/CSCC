"""Summarize only the bounded N40 probe's own logs; retain every measurement."""
from pathlib import Path
import json
import re
import statistics
import sys

root = Path(__file__).resolve().parents[1]
records = []
if len(sys.argv) == 3 and sys.argv[1] == "--combined":
    logfiles = [Path(sys.argv[2]).resolve()]
    combined = True
elif len(sys.argv) == 1:
    logfiles = sorted((root / "logs").glob("*-n40-r[0-9]*.log"))
    combined = False
else:
    raise SystemExit("usage: summarize_n40.py [--combined COMPLETED_ROOT_LOG]")
for logfile in logfiles:
    if combined:
        commandfile = logfile.with_suffix(".command.json")
        if not commandfile.is_file() or json.loads(commandfile.read_text()).get("exit_code") != 0:
            raise SystemExit(f"missing or failed diagnostic command status: {commandfile}")
        version = round_number = None
    else:
        identity = re.fullmatch(r"(.+)-n40-r([1-9][0-9]*)\.log", logfile.name)
        if not identity:
            continue
        exitfile = logfile.with_suffix(".exit")
        if not exitfile.is_file() or exitfile.read_text().strip() != "0":
            raise SystemExit(f"missing or failed diagnostic exit status: {exitfile}")
        version, round_number = identity.groups()
    mode = None
    modes_seen = {}
    for line in logfile.read_text().splitlines():
        if combined and line.startswith("N40 VERSION="):
            identity = re.fullmatch(r"N40 VERSION=(\S+) ROUND=([1-9][0-9]*) ITERS=(\d+)", line)
            if not identity:
                raise SystemExit(f"malformed diagnostic round header: {line}")
            version, round_number, _ = identity.groups()
        elif line.startswith("N40_MODE "):
            mode = line[len("N40_MODE "):]
        elif line.startswith("N40_DIAGNOSTIC "):
            measurement = json.loads(line[len("N40_DIAGNOSTIC "):])
            if Path(measurement["file"]).name != "misaligned_250x130x40_d30.bin":
                continue
            seen = modes_seen.setdefault((version, round_number), set())
            if mode in seen or mode is None or version is None:
                raise SystemExit(f"duplicate or unlabelled N40 measurement: {logfile}")
            seen.add(mode)
            records.append({"version": version, "round": int(round_number),
                            "mode": mode, "log": str(logfile.relative_to(root)),
                            **measurement})
    expected = {"single-no-correct", "single-pre-correct",
                "multi-no-correct", "multi-pre-correct"}
    if not modes_seen or any(seen != expected for seen in modes_seen.values()):
        raise SystemExit(f"incomplete N40 diagnostic modes: {logfile}")

if not records:
    raise SystemExit("no completed N40 measurements")

def describe(values):
    return {"median": statistics.median(values), "min": min(values),
            "max": max(values), "count": len(values)}

summary = []
for version in sorted({r["version"] for r in records}):
    modes = {}
    for mode in sorted({r["mode"] for r in records if r["version"] == version}):
        subset = [r for r in records if r["version"] == version and r["mode"] == mode]
        modes[mode] = {"candidate_ms": describe([r["candidate_ms"] for r in subset]),
                       "baseline_ms": describe([r["baseline_ms"] for r in subset]),
                       "speedup": describe([r["speedup"] for r in subset])}
    median = lambda mode: modes[mode]["candidate_ms"]["median"]
    summary.append({"version": version, "modes": modes,
                    "single_over_multi_no_correct": median("single-no-correct") / median("multi-no-correct"),
                    "single_over_multi_pre_correct": median("single-pre-correct") / median("multi-pre-correct"),
                    "no_over_pre_single": median("single-no-correct") / median("single-pre-correct"),
                    "no_over_pre_multi": median("multi-no-correct") / median("multi-pre-correct")})
result = {"scope": "Independent wrapper with unchanged evaluator run_bench; modes remain separate.",
          "records": records, "summary": summary,
          "failed_pre_timing_attempt": {"log": "logs/n40-diagnostic.log", "exit_code": 1,
              "reason": "Initial CMake structure guard expected7 string occurrences instead of actual6; no timing produced. Corrected guard, logs retained, fresh rounds4-6 used."}}
output = root / "n40-results.json"
if output.exists():
    raise SystemExit(f"refusing to overwrite {output}")
output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
print(json.dumps(summary, indent=2, ensure_ascii=False))
