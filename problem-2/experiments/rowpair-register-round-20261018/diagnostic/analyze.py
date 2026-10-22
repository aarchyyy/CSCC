#!/usr/bin/env python3
"""Summarize diagnostic JSONL; retain every batch and never rescore acceptance."""
import argparse
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path


def summarize(rows):
    grouped = defaultdict(list)
    for r in rows:
        required = ("mode", "event_mode", "file", "round", "slot", "label", "iters", "event_per_call_ms",
                    "enqueue_ms", "wall_ms", "process_cpu_ms", "cgroup_delta", "pass", "finite", "guards")
        if any(k not in r for k in required) or not all(r[k] for k in ("pass", "finite", "guards")):
            raise ValueError("Incomplete or failed batch")
        if r["event_per_call_ms"] <= 0 or not math.isfinite(r["event_per_call_ms"]):
            raise ValueError("Invalid event duration")
        for field in ("enqueue_ms", "wall_ms", "process_cpu_ms", "actual_delay_ms", "max_error", "reference_norm", "tolerance"):
            if not math.isfinite(r[field]) or r[field] < 0:
                raise ValueError(f"Invalid {field}")
        if r["max_error"] > r["tolerance"]:
            raise ValueError("Failed numerical tolerance")
        if r["event_mode"] == "queued" and (r["delay_cycles"] <= 0 or r["actual_delay_ms"] <= 0):
            raise ValueError("Queued delay not observed")
        grouped[(r["mode"], r["event_mode"], r["file"], r["iters"])].append(r)
    summaries = []
    for key, group in sorted(grouped.items()):
        pairs = defaultdict(dict)
        for r in group:
            if r["slot"] in pairs[r["round"]]:
                raise ValueError("Duplicate batch slot")
            pairs[r["round"]][r["slot"]] = r
        ratios = []
        for number, slots in sorted(pairs.items()):
            if set(slots) != set(range(4)):
                raise ValueError("Incomplete ABBA or BAAB round")
            if "".join(slots[s]["label"] for s in range(4)) != ("ABBA" if number % 2 == 0 else "BAAB"):
                raise ValueError("Unexpected order")
            # Symmetric geometric means of two A and two B batches. Every raw
            # duration remains below; diagnostic ratio is no acceptance metric.
            a = [r["event_per_call_ms"] for r in slots.values() if r["label"] == "A"]
            b = [r["event_per_call_ms"] for r in slots.values() if r["label"] == "B"]
            ratios.append({"round": number, "a_over_b": math.sqrt(a[0] * a[1] / (b[0] * b[1]))})
        measures = {}
        for label in ("A", "B"):
            sub = [r for r in group if r["label"] == label]
            measures[label] = {field: {"median": statistics.median(r[field] for r in sub),
                                       "min": min(r[field] for r in sub),
                                       "max": max(r[field] for r in sub)}
                               for field in ("event_per_call_ms", "enqueue_ms", "wall_ms", "process_cpu_ms", "actual_delay_ms")}
        summaries.append({"mode": key[0], "event_mode": key[1], "file": key[2], "iters": key[3],
                          "batch_count": len(group), "round_count": len(pairs), "round_ratios": ratios,
                          "median_a_over_b": statistics.median(p["a_over_b"] for p in ratios),
                          "measures": measures})
    return {"schema": "p2_same_process_diagnostic_analysis_v1", "diagnostic_only": True,
            "replaces_old_acceptance": False, "summary": summaries, "raw_batches": rows,
            "limits": ["No old acceptance result is changed.",
                       "Cgroup counters can include other processes and descendants.",
                       "Queued delay can alter clocks/cache/scheduling as well as queue readiness.",
                       "Enqueue/wall/cgroup correlation does not uniquely establish a root cause."]}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("logs", type=Path, nargs="+")
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    rows = []
    # A process is expected to emit one DIAG_MODE and the final success marker.
    for log in args.logs:
        text = log.read_text()
        if text.count("DIAG_ALL_PASSED") != 1 or sum(line.startswith("DIAG_MODE ") for line in text.splitlines()) != 1:
            raise SystemExit(f"Missing or duplicate process markers: {log}")
        plan = next(json.loads(line[len("DIAG_MODE "):]) for line in text.splitlines() if line.startswith("DIAG_MODE "))
        process_rows = []
        for line in text.splitlines():
            if line.startswith("DIAG_BATCH "):
                r = json.loads(line[len("DIAG_BATCH "):]); r["log"] = str(log); process_rows.append(r)
        if len(plan["datasets"]) != len(set(plan["datasets"])):
            raise ValueError("Duplicate planned dataset")
        if len(process_rows) != len(plan["datasets"]) * 4 * plan["rounds"]:
            raise ValueError("Wrong batch count")
        for r in process_rows:
            if r["mode"] != plan["mode"] or r["event_mode"] != plan["event_mode"] or r["iters"] != plan["iters"]:
                raise ValueError("Batch disagrees with process plan")
            if r["file"] not in plan["datasets"] or not 0 <= r["round"] < plan["rounds"]:
                raise ValueError("Unplanned file/round")
        rows.extend(process_rows)
    # Keep independent processes separate to prevent same round IDs colliding.
    bylog = defaultdict(list)
    for r in rows: bylog[r["log"]].append(r)
    result = {"schema": "p2_same_process_diagnostic_logs_v1", "diagnostic_only": True,
              "replaces_old_acceptance": False,
              "processes": [{"log": log, **summarize(sub)} for log, sub in bylog.items()]}
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"processes": len(bylog), "batches": len(rows), "output": str(args.output)}))


if __name__ == "__main__":
    main()
