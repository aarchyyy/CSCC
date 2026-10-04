#!/usr/bin/env python3
"""Freeze, execute serially and summarize six fair process pairs (stdlib only).

Run freeze/run on the prepared DCU root. Summarize also works on copied outputs.
Every process has an immutable log, command metadata, .exit and output SHA.
This tool never builds/promotes candidates or chooses a guard from held-out data.
"""
import argparse
import collections
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import random
import re
import statistics
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1]
CONTROL = "p4_control"
ROUNDS = 6
ITERS = 200
SEED = 6304061203
PRIMARY = "geomean_of_per_case_median_paired_speedups_public_fixed_precision"
SAFE = re.compile(r"^[A-Za-z0-9_-]+$")


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def digest(path):
    with Path(path).open("rb") as stream:
        h = hashlib.sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def encoded(value):
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def save_new(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        stream.write(encoded(value))


def read_json(path):
    return json.loads(Path(path).read_text())


def label_path(name):
    require(bool(SAFE.fullmatch(name)), "invalid unique output label")
    return ROOT / "final-paired" / name


def build_flags(path):
    values = {}
    for line in Path(path).read_text().splitlines():
        if " = " in line:
            key, value = line.split(" = ", 1)
            if key.endswith("_FLAGS") or key.endswith("_DEFINES"):
                values[key] = value
    require(bool(values), f"no flags in {path}")
    return values


def expected_hashes(base, mapping):
    for relative, expected in mapping.items():
        require(digest(base / relative) == expected, f"frozen data SHA mismatch: {base / relative}")


def dataset_paths(directory):
    # macOS tar can include hidden AppleDouble ._foo.bin metadata sidecars.
    # They are not datasets. Enforce exact intended counts and SHA below.
    return sorted(set(p for p in directory.glob("*.bin") if not p.name.startswith("._")))


def snapshot_versions(versions):
    files, flag_vectors = {}, {}
    targets = {
        "test_spmm": ("测试代码/build", "测试代码"),
        "precision_bench": ("precision_bench-build", "precision_bench-src"),
        "stage3_validate": ("stage3_validate-build", "stage3_validate-src"),
        "stage3_dynamic_bench": ("stage3_dynamic_bench-build", "stage3_dynamic_bench-src"),
        "probe_cold_call": ("cold-build", "cold-src"),
    }
    stage4 = [(ROOT / "versions" / v / "stage4_validate-build/stage4_validate").exists() for v in versions]
    require(not any(stage4) or all(stage4), "stage4 available only for one side; build both before freeze")
    if all(stage4):
        targets["stage4_validate"] = ("stage4_validate-build", "stage4_validate-src")
    for version in versions:
        work = ROOT / "versions" / version
        for name in ("solution_template.hip", "ns_spmm.h", "test_spmm.hip", "run_all.sh", "CMakeLists.txt"):
            path = work / "测试代码" / name
            files[str(path.relative_to(ROOT))] = digest(path)
            if name in ("ns_spmm.h", "test_spmm.hip", "run_all.sh"):
                require(digest(path) == digest(ROOT / "package/测试代码" / name), f"protected evaluator/interface/script differs: {version}/{name}")
        require(digest(work / "测试代码/solution_template.hip") == digest(ROOT / "candidates" / (version + ".hip")),
                f"version source differs from candidate: {version}")
        for target, (build, source) in targets.items():
            binary = work / build / target
            flags = work / build / "CMakeFiles" / (target + ".dir") / "flags.make"
            require(os.access(binary, os.X_OK), f"not built executable: {binary}")
            for path in (binary, flags, work / source / "CMakeLists.txt"):
                files[str(path.relative_to(ROOT))] = digest(path)
            flag_vectors[(version, target)] = build_flags(flags)
    for target in targets:
        require(flag_vectors[(versions[0], target)] == flag_vectors[(versions[1], target)],
                f"control/winner flag mismatch for {target}")
    require((ROOT / "versions" / versions[0] / "测试代码/CMakeLists.txt").read_bytes() ==
            (ROOT / "versions" / versions[1] / "测试代码/CMakeLists.txt").read_bytes(), "CMake differs")
    for filename in ("precision_bench.hip", "stage3_validate.hip", "stage3_dynamic_bench.hip", "probe_cold_call.hip"):
        path = ROOT / "validation" / filename
        files[str(path.relative_to(ROOT))] = digest(path)
    if all(stage4):
        files["validation/stage4_validate.hip"] = digest(ROOT / "validation/stage4_validate.hip")
    for filename in ("protocol.json", "tools/final_paired.py", "tools/check_manifest.py"):
        files[filename] = digest(ROOT / filename)
    return files, "stage4_validate" if all(stage4) else "stage3_validate"


def freeze(args):
    selection = read_json(args.selection)
    winner = selection["winner_version"]
    require(bool(SAFE.fullmatch(winner)) and winner != CONTROL, "invalid winner version")
    require(selection.get("dispatch_frozen") is True and
            selection.get("holdout_not_used_for_selection") is True, "selection/guard must be frozen before holdout")
    require(isinstance(selection.get("guard_summary"), str) and selection["guard_summary"].strip(), "missing frozen guard rationale")
    require(selection.get("primary_metric", PRIMARY) == PRIMARY, "primary metric differs from fixed protocol")
    protocol = read_json(ROOT / "protocol.json")
    require(selection["control_sha256"] == protocol["control_sha256"] == digest(ROOT / "candidates/p4_control.hip"), "control SHA differs")
    require(selection["winner_sha256"] == digest(ROOT / "candidates" / (winner + ".hip")), "winner SHA differs")
    # Hash verification is permitted before opening holdout performance.
    expected_hashes(ROOT / "package", read_json(ROOT / "source-manifest.json"))
    expected_hashes(ROOT / "data", read_json(ROOT / "data/sha256-manifest.json"))
    expected_hashes(ROOT / "regression-data", read_json(ROOT / "regression-sha256-manifest.json"))
    public = dataset_paths(ROOT / "package/数据集")
    public_dynamic = dataset_paths(ROOT / "package/数据集/dynamic")
    tuning = dataset_paths(ROOT / "data/tuning")
    holdout = dataset_paths(ROOT / "data/holdout")
    regression = dataset_paths(ROOT / "regression-data/tuning") + dataset_paths(ROOT / "regression-data/holdout")
    numerical = dataset_paths(ROOT / "numerics")
    require(len(numerical) == 14, "additional numerical-pressure coverage differs")
    for name, entry in read_json(ROOT / "numerics/manifest.json").items():
        require(digest(ROOT / "numerics" / name) == entry["sha256"], "numerical-pressure SHA differs")
    require(tuple(map(len, (public, public_dynamic, tuning, holdout, regression))) == (6, 8, 16, 12, 28), "panel counts differ")
    cold = [next(p for p in public if p.name == "misaligned_250x130x40_d30.bin"),
            next(p for p in public if p.name == "uniform_2048x2048x512_d10.bin")]
    versions = [CONTROL, winner]
    snapshots, gate_target = snapshot_versions(versions)
    widths = {p.name: struct.unpack("<iiqqqq", p.open("rb").read(40))[4] for p in public}
    secondary_groups = {
        "public_changed_width512": [p.name for p in public if widths[p.name] == 512],
        "public_unchanged_width_le256": [p.name for p in public if widths[p.name] <= 256],
        "public_N40_separate": [p.name for p in public if widths[p.name] == 40],
    }
    require(tuple(map(len,secondary_groups.values())) == (2,4,1), "public secondary group shapes differ")
    data_hashes = {str(p.relative_to(ROOT)): digest(p) for p in public + public_dynamic + tuning + holdout + regression + numerical}
    out = label_path(args.name)
    require(not out.exists(), f"refusing overwrite existing output: {out}")
    out.mkdir(parents=True)
    tasks = []

    def task(version, panel, kind, round_id, command, files=None, cwd=None, count=None):
        tasks.append(dict(id=f"r{round_id:02d}-{panel}-{version}", version=version, panel=panel,
                          kind=kind, round=round_id, command=[str(c) for c in command],
                          cwd=str(cwd or ROOT), files=[str(p) for p in files or []],
                          expected_cases=count if count is not None else len(files or [])))

    # Entire finite/guard/stream suite and custom panel gates once before timing.
    for version in versions:
        work = ROOT / "versions" / version
        exe = work / "stage3_validate-build/stage3_validate"
        task(version, "suite111-dynamic56-offset90", "gate", 0, [exe])
        if gate_target == "stage4_validate":
            task(version, "extra-stage4", "gate", 0, [work / "stage4_validate-build/stage4_validate"])
        for panel, files in (("public6-gate", public), ("tuning16-gate", tuning),
                             ("holdout12-gate", holdout), ("regression28-gate", regression),
                             ("numerical14-gate", numerical)):
            task(version, panel, "gate", 0, [exe] + [item for p in files for item in ("--dataset", p)], files)
    for round_id in range(1, ROUNDS + 1):
        order = versions if round_id % 2 else list(reversed(versions))
        panel_sets = [("public-fixed", public), ("public-random", public),
                      ("tuning16", tuning), ("holdout12", holdout), ("regression28", regression)]
        # Same deterministic order for both sides of each pair, saved now.
        for panel_index, (panel, original_files) in enumerate(panel_sets):
            files = list(original_files)
            if panel != "public-fixed":
                random.Random(SEED + round_id * 101 + panel_index).shuffle(files)
            for version in order:
                exe = ROOT / "versions" / version / "precision_bench-build/precision_bench"
                task(version, panel, "precision", round_id, [exe, str(ITERS)] + files, files)
        for version in order:
            work = ROOT / "versions" / version
            task(version, "public-original-single", "original", round_id,
                 ["bash", work / "测试代码/run_all.sh"], public, work / "测试代码")
        for panel in ("dynamic-public8", "dynamic-stage3-56"):
            for version in order:
                work = ROOT / "versions" / version
                if panel == "dynamic-public8":
                    command = [work / "stage3_validate-build/stage3_validate", "--dynamic-dir",
                               ROOT / "package/数据集/dynamic", "--timing", "--dynamic-repeats", "3"]
                    count = 8
                else:
                    command = [work / "stage3_dynamic_bench-build/stage3_dynamic_bench"]
                    count = 56
                task(version, panel, "dynamic", round_id, command, count=count)
        for cold_index, file in enumerate(cold):
            for version in order:
                exe = ROOT / "versions" / version / "cold-build/probe_cold_call"
                task(version, "cold-N40" if cold_index == 0 else "cold-uniformN512", "cold",
                     round_id, [exe, file], [file])
    plan = dict(schema_version=1, created_utc=datetime.now(timezone.utc).isoformat(),
                execution_root=str(ROOT), control=CONTROL, winner=winner, selection=selection,
                selection_file_sha256=digest(args.selection), protocol_sha256=digest(ROOT / "protocol.json"),
                rounds=ROUNDS, iters=ITERS, process_order="AB BA AB BA AB BA within each panel",
                primary_metric=PRIMARY, primary_panel="public-fixed",
                secondary_groups=secondary_groups,
                secondary_policy="width512 pair, unchanged4 including N40, and N40 alone for fixed/random/original;never replace public6 primary",
                N40_policy="only same-round paired data;never mix foundation/stage history or precision/random/single scopes",
                correctness_gate_target="stage3_validate", extra_correctness_gate="stage4_validate" if gate_target == "stage4_validate" else None,
                independent_acceptance_panel="holdout12", data_weights="none; all custom panels separate, no official weights",
                metrics_policy="median of six paired ratios percase, then equal-case geomean; ratio of median latencies also separately retained",
                dynamic_scope="3 frame repeats per process x6 independentprocess pairs;18 measurements/frame/side, not200 independent samples",
                cold_scope="N40 and uniformN512 each newprocess perround;runtime/alloc/H2D andfirst and200serialsteady separately",
                reproducible_regression_flag="median paired ratio<1/1.05 and >=4/6 pairs exceed5% latency regression; flag for review not automatic promotion",
                snapshots=snapshots, data_sha256=data_hashes, tasks=tasks)
    save_new(out / "selection-before-holdout.json", selection)
    save_new(out / "plan.json", plan)
    (out / "plan.sha256").write_text(digest(out / "plan.json") + "\n")
    print(f"FROZEN {out} tasks={len(tasks)} timing_processes={sum(t['round']>0 for t in tasks)} holdout_performance_not_run")


def load_plan(name):
    out = label_path(name)
    require(digest(out / "plan.json") == (out / "plan.sha256").read_text().strip(), "plan mutated")
    return out, read_json(out / "plan.json")


def verify_snapshot(plan, data=False):
    for relative, expected in plan["snapshots"].items():
        require(digest(ROOT / relative) == expected, f"source/binary/flags changed since freeze: {relative}")
    if data:
        expected_hashes(ROOT, plan["data_sha256"])


def execute_process(out, task):
    log = out / (task["id"] + ".log")
    exit_path = out / (task["id"] + ".exit")
    meta_path = out / (task["id"] + ".command.json")
    if log.exists() or exit_path.exists() or meta_path.exists():
        require(log.is_file() and exit_path.is_file() and meta_path.is_file(), f"partial artifacts; refuse overwrite {task['id']}")
        meta = read_json(meta_path)
        require(exit_path.read_text().strip() == "0" and meta.get("exit_code") == 0 and
                meta.get("log_sha256") == digest(log), f"failed/tampered task; refuse overwrite {task['id']}")
        require(meta.get("command") == task["command"] and meta.get("cwd") == task["cwd"], "task provenance differs")
        print("SKIP_COMPLETE", task["id"], flush=True)
        return
    meta = dict(task, started_utc=datetime.now(timezone.utc).isoformat(),
                environment_overrides={"LC_ALL": "C", "BENCH_ITERS": str(ITERS)})
    save_new(meta_path, meta)
    env = os.environ.copy(); env.update(meta["environment_overrides"])
    print("START", task["id"], flush=True)
    with log.open("xb") as stream:
        stream.write((f"VERSION {task['version']} PANEL {task['panel']} LABEL final-r{task['round']} ITERS {ITERS}\n").encode())
        stream.flush()
        try:
            result = subprocess.run(task["command"], cwd=task["cwd"], env=env,
                                    stdout=stream, stderr=subprocess.STDOUT, check=False)
            status = result.returncode
        except OSError as error:
            stream.write(("EXEC_ERROR " + str(error) + "\n").encode()); status = 127
    with exit_path.open("x") as stream:
        stream.write(str(status) + "\n")
    meta.update(exit_code=status, finished_utc=datetime.now(timezone.utc).isoformat(), log_sha256=digest(log))
    # Only this just-created metadata is finalized; existing evidence is not overwritten.
    meta_path.write_text(encoded(meta))
    print("END", task["id"], "exit", status, flush=True)
    require(status == 0, f"task failed; all logs retained: {task['id']}")


def run(args):
    out, plan = load_plan(args.name)
    require(plan["execution_root"] == str(ROOT), "run must occur in the frozen DCU root")
    lock = (ROOT / "final-paired.lock").open("a")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    verify_snapshot(plan, data=True)
    last_round = None
    for task in plan["tasks"]:
        if task["round"] != last_round:
            verify_snapshot(plan, data=True)
            last_round = task["round"]
            state = dict(id=f"r{last_round:02d}-state-before", version="environment", panel="environment",
                         kind="state", round=last_round, command=["rocm-smi"], cwd=str(ROOT), files=[], expected_cases=0)
            execute_process(out, state)
        verify_snapshot(plan)
        execute_process(out, task)
    verify_snapshot(plan, data=True)
    summarize(args)


def geometric(values):
    return math.exp(statistics.mean(math.log(v) for v in values)) if values else None


def stats(values):
    values = list(values)
    median = statistics.median(values)
    return dict(raw=values, median=median, minimum=min(values), maximum=max(values),
                mean=statistics.mean(values), population_stdev=statistics.pstdev(values),
                coefficient_of_variation=statistics.pstdev(values) / statistics.mean(values),
                relative_range=(max(values)-min(values))/median)


def observations(out, task):
    log = out / (task["id"] + ".log")
    meta = read_json(out / (task["id"] + ".command.json"))
    require((out / (task["id"] + ".exit")).read_text().strip() == "0" and meta["exit_code"] == 0,
            f"incomplete/failed {task['id']}")
    require(meta["log_sha256"] == digest(log), "log changed")
    rows = []
    current = None
    for line_number, line in enumerate(log.read_text().splitlines(), 1):
        metrics = []
        if task["kind"] == "precision" and line.startswith("PRECISION "):
            raw = json.loads(line[len("PRECISION "):]); require(raw["iters"] == ITERS, "iters changed")
            metrics = [(Path(raw["file"]).name, "precision_event_batch", raw["candidate_ms"] * 1000, raw)]
        elif task["kind"] == "original":
            match = re.match(r"\[case\] (.*?)\s+M=", line)
            if match: current = Path(match.group(1)).name
            match = re.search(r"性能: ns_spmm=([\d.eE+-]+) ms", line)
            if match:
                require(current is not None, "public case missing")
                metrics = [(current, "original_single_file_rounded_event_batch", float(match.group(1))*1000, {})]
        elif task["kind"] == "dynamic" and line.startswith("TIMING_DYNAMIC "):
            match = re.fullmatch(r"TIMING_DYNAMIC repeat=(\d+) frame=(\d+) case=(.*?) nnz=(\d+) event_us=([\d.eE+-]+) instrumented_call_wait_wall_us=([\d.eE+-]+) serial_call_wait_wall_us=([\d.eE+-]+)", line)
            require(match is not None, "dynamic parse failure")
            repeat, frame, case, nnz, event, wall, serial = match.groups()
            raw = dict(repeat=int(repeat), frame=int(frame), nnz=int(nnz))
            metrics = [(case, scope, float(value), raw) for scope,value in
                       (("dynamic_event", event), ("dynamic_instrumented_wall", wall), ("dynamic_serial_call_wait", serial))]
        elif task["kind"] == "cold":
            if line.startswith("FIRST_CALL "):
                raw = json.loads(line[len("FIRST_CALL "):])
                require(raw.get("finite") is True and raw.get("guards") is True, "cold first output check missing")
                metrics = [(Path(task["files"][0]).name, "first_call_wait", raw["call_wait_us"], raw)]
            elif line.startswith("STEADY_CALL "):
                raw = json.loads(line[len("STEADY_CALL "):])
                require(raw.get("finite") is True and raw.get("guards") is True, "cold steady output check missing")
                metrics = [(Path(task["files"][0]).name, "cold_probe_steady_serial_call_wait", raw["call_wait_us"], raw)]
            elif line.startswith("COLD_PREPARATION "):
                raw = json.loads(line[len("COLD_PREPARATION "):])
                metrics = [(Path(task["files"][0]).name, name, raw[name], raw) for name in
                           ("runtime_and_stream_init_us", "device_allocation_us", "external_H2D_and_dirty_C_us")]
        for case, scope, value, raw in metrics:
            require(math.isfinite(value) and value > 0, f"invalid timing {task['id']}:{line_number}")
            rows.append(dict(version=task["version"], panel=task["panel"], round=task["round"],
                             case=case, scope=scope, value_us=value, details=raw,
                             log=log.name, log_sha256=meta["log_sha256"], line=line_number))
    if task["kind"] in ("precision", "original"):
        require(len(rows) == task["expected_cases"] and {r["case"] for r in rows} == {Path(p).name for p in task["files"]}, "static panel coverage differs")
    elif task["kind"] == "dynamic":
        require(len(rows) == task["expected_cases"] * 3 * 3, "dynamic coverage differs")
        require(len({r["case"] for r in rows}) == task["expected_cases"], "dynamic frame count differs")
        require(f"dynamic_frames={task['expected_cases']}" in log.read_text() and "VALIDATION_PASS" in log.read_text(), "dynamic validation success missing")
    elif task["kind"] == "cold":
        require(sum(r["scope"] == "first_call_wait" for r in rows) == 1 and
                sum(r["scope"] == "cold_probe_steady_serial_call_wait" for r in rows) == 200,
                "cold call coverage differs")
        summary_line=next((line for line in log.read_text().splitlines() if line.startswith("COLD_SUMMARY ")),None)
        require(summary_line is not None and json.loads(summary_line[len("COLD_SUMMARY "):]).get("pass") is True,
                "cold validation summary missing")
    else:
        text = log.read_text(); require("VALIDATION_PASS" in text, "gate success missing")
        if task["panel"] == "suite111-dynamic56-offset90":
            require("static_cases=111 dynamic_frames=56 default_suite=1" in text, "stage3 full suite counts differ")
        elif task["files"]:
            require(f"static_cases={task['expected_cases']} dynamic_frames=0 default_suite=0" in text, "custom correctness counts differ")
    return rows


def summarize(args):
    out, plan = load_plan(args.name)
    rows = []
    for task in plan["tasks"]:
        rows += observations(out, task)
    grouped = collections.defaultdict(list)
    for row in rows:
        grouped[(row["panel"],row["scope"],row["case"],row["round"],row["version"])].append(row["value_us"])
    keys = sorted({(r["panel"], r["scope"], r["case"]) for r in rows})
    cases = []
    for panel,scope,case in keys:
        control_values, winner_values, ratios = [], [], []
        for round_id in range(1, ROUNDS+1):
            a = statistics.median(grouped[(panel,scope,case,round_id,plan["control"])])
            b = statistics.median(grouped[(panel,scope,case,round_id,plan["winner"])])
            control_values.append(a);winner_values.append(b);ratios.append(a/b)
        cases.append(dict(panel=panel,scope=scope,case=case,control_process_medians_us=stats(control_values),
                          winner_process_medians_us=stats(winner_values),paired_speedups=stats(ratios),
                          geometric_paired_speedup=geometric(ratios),
                          ratio_of_median_latencies=statistics.median(control_values)/statistics.median(winner_values),
                          worst_pair_speedup=min(ratios),
                          pairs_over_5pct_latency_regression=sum(v < 1/1.05 for v in ratios),
                          reproducible_regression_flag=statistics.median(ratios) < 1/1.05 and sum(v < 1/1.05 for v in ratios)>=4))
    panels = []
    for panel,scope in sorted({(r["panel"],r["scope"]) for r in rows}):
        members=[c for c in cases if c["panel"]==panel and c["scope"]==scope]
        per_round=[geometric(c["paired_speedups"]["raw"][i] for c in members) for i in range(ROUNDS)]
        panels.append(dict(panel=panel,scope=scope,cases=len(members),
                           geomean_of_case_median_paired_speedups=geometric(c["paired_speedups"]["median"] for c in members),
                           geomean_of_ratios_of_median_latencies=geometric(c["ratio_of_median_latencies"] for c in members),
                           paired_round_geomeans=stats(per_round),
                           worst_case_median_paired_speedup=min(c["paired_speedups"]["median"] for c in members),
                           worst_single_pair_speedup=min(c["worst_pair_speedup"] for c in members),
                           reproducible_regressions=[c["case"] for c in members if c["reproducible_regression_flag"]]))
    primary=next(p for p in panels if p["panel"]=="public-fixed" and p["scope"]=="precision_event_batch")
    holdout=next(p for p in panels if p["panel"]=="holdout12" and p["scope"]=="precision_event_batch")
    secondary=[]
    for panel,scope in (("public-fixed","precision_event_batch"),("public-random","precision_event_batch"),
                        ("public-original-single","original_single_file_rounded_event_batch")):
        for group,names in plan["secondary_groups"].items():
            members=[c for c in cases if c["panel"]==panel and c["scope"]==scope and c["case"] in names]
            require(len(members)==len(names), "secondary group coverage differs")
            secondary.append(dict(panel=panel,scope=scope,group=group,cases=names,
                                  geomean_of_case_median_paired_speedups=geometric(c["paired_speedups"]["median"] for c in members),
                                  paired_round_geomeans=[geometric(c["paired_speedups"]["raw"][i] for c in members) for i in range(ROUNDS)]))
    result=dict(schema_version=1,plan_sha256=digest(out/"plan.json"),selection=plan["selection"],
                primary_metric=plan["primary_metric"],primary=primary,independent_holdout=holdout,
                promotion="not automatic; review allscope/worstcase/dynamic/correctness first",secondary=secondary,
                panels=panels,cases=cases,raw_observations=rows)
    target=out/"paired-results.json"
    if target.exists(): require(target.read_text()==encoded(result), "refuse overwrite different summary")
    else: save_new(target,result)
    print("FINAL_PAIRED_COMPLETE", "primary", primary["geomean_of_case_median_paired_speedups"],
          "holdout",holdout["geomean_of_case_median_paired_speedups"],"raw",len(rows),"result",target)


def main():
    parser=argparse.ArgumentParser()
    sub=parser.add_subparsers(dest="mode",required=True)
    p=sub.add_parser("freeze");p.add_argument("--selection",type=Path,required=True);p.add_argument("--name",required=True)
    for name in ("run","summarize"):
        p=sub.add_parser(name);p.add_argument("--name",required=True)
    args=parser.parse_args()
    try: {"freeze":freeze,"run":run,"summarize":summarize}[args.mode](args)
    except (OSError,ValueError,RuntimeError,KeyError,StopIteration) as error:
        raise SystemExit("FINAL_PAIRED_FAIL: "+str(error))


if __name__=="__main__":
    main()
