#!/usr/bin/env python3
"""Six same-round A/B process pairs x 200 iterations; case median then equal-case GM.

The original precision reporter's candidate_ms is each version's ns_spmm time.
Its baseline_ms/speedup are retained in raw logs but never used in the comparison.
"""
import argparse
import json
import math
from pathlib import Path
import statistics
import sys
import tempfile

from repro_common import (ROOT, build_target, checked_command, data_inventory,
                          environment_commands, new_output, public_data, require,
                          sha, source_inventory, write_json)

COMPARISONS = {
    "p4-to-final": ("p4_control", "final", ROOT / "references/p4_control.hip", ROOT / "测试代码/solution_template.hip", "generate_matched_data.py"),
    "final-to-longstage": ("final", "longstage_q01", ROOT / "测试代码/solution_template.hip", ROOT / "references/numeric_long_stage_p8_shortfast.hip", "generate_frontier_data.py"),
}
ORDERS = ("AB", "BA", "AB", "BA", "AB", "BA")


def parse_precision(log, files):
    rows = []
    for line in log.splitlines():
        if line.startswith("PRECISION "):
            rows.append(json.loads(line[len("PRECISION "):]))
    require(len(rows) == len(files), "precision record count differs")
    result = {}
    for row, path in zip(rows, files):
        require(Path(row["file"]).resolve() == path.resolve(), "precision record order/file differs")
        require(row["iters"] == 200, "precision reporter iteration count differs")
        value = float(row["candidate_ms"])
        require(math.isfinite(value) and value > 0, "invalid ns_spmm latency")
        require(str(path) not in result, "duplicate precision file")
        result[str(path)] = value
    return result


def run_pairs(out, executables, files, records):
    latencies = {side: {} for side in "AB"}
    for index, order in enumerate(ORDERS, 1):
        for side in order:
            log = checked_command(out, f"r{index:02d}-{side}", [executables[side], 200, *files], records)
            latencies[side][index] = parse_precision(log, files)
    cases = []
    for path in files:
        pairs = []
        for index, order in enumerate(ORDERS, 1):
            reference_ms = latencies["A"][index][str(path)]
            solution_ms = latencies["B"][index][str(path)]
            pairs.append(dict(round=index, process_order=order, reference_ms=reference_ms,
                              solution_ms=solution_ms, paired_speedup=reference_ms / solution_ms))
        case_median = statistics.median(pair["paired_speedup"] for pair in pairs)
        cases.append(dict(file=path.name, path=str(path), pairs=pairs,
                          median_paired_speedup=case_median,
                          slower_than_5_percent_rounds=sum(pair["solution_ms"] > 1.05 * pair["reference_ms"] for pair in pairs)))
    gm = math.exp(statistics.fmean(math.log(case["median_paired_speedup"]) for case in cases))
    return dict(rounds_per_side=6, independent_timing_processes=12, iters_per_case=200,
                orders=list(ORDERS), cases=cases, geomean_of_case_median_paired_speedups=gm,
                metric="median of six same-round reference_version_ns_spmm_ms / solution_version_ns_spmm_ms per case; equal-case geometric mean",
                reporter_baseline_ms_used=False)


def generated_panel(args, out, generator, records):
    base = args.panel_dir.expanduser().resolve()
    if not base.exists() or (base.is_dir() and not any(base.iterdir())):
        checked_command(out, "generate-panel", [sys.executable, ROOT / "scripts" / generator, "--outdir", base], records)
    require((base / "manifest.json").is_file(), "--panel-dir must be an empty/new output or an existing generator output root")
    manifest = json.loads((base / "manifest.json").read_text(encoding="utf-8"))
    expected_scripts = manifest["generator_scripts_sha256"]
    require(expected_scripts.get(generator) == sha(ROOT / "scripts" / generator) and
            expected_scripts.get("data_common.py") == sha(ROOT / "scripts/data_common.py"),
            "panel generator provenance differs from the bundled frozen generator")
    rows = [row for row in manifest["cases"] if row["panel"] == args.panel]
    require(len(rows) == (12 if args.panel == "holdout" else 16), "generated panel case count differs")
    files = []
    for row in rows:
        path = (base / row["file"]).resolve()
        require(base in path.parents, "panel manifest path escapes panel directory")
        require(path.is_file() and sha(path) == row["sha256"], f"panel data hash mismatch: {path}")
        files.append(path)
    files.sort()
    require(len(set(files)) == len(files), "duplicate panel file")
    provenance = {name: sha(base / name) for name in ("manifest.json", "spec.json", "sha256-manifest.json")}
    return base, files, provenance


def selftest():
    """CPU-only independent process fixture; intentionally misleading naive times."""
    with tempfile.TemporaryDirectory(prefix="ns-spmm-pairs-cpu-fixture-") as temp:
        base = Path(temp)
        out = new_output(base / "output", "selftest")
        files = [base / "CPU_fixture_one.bin", base / "CPU_fixture_two.bin"]
        for path in files:
            path.write_bytes(b"CPU fixture only; not an NS-SPMM dataset")
        fixture = '''#!/usr/bin/env python3
import json
from pathlib import Path
import sys
side=Path(__file__).stem
counter=Path(__file__).with_suffix('.counter')
r=int(counter.read_text()) if counter.exists() else 0
counter.write_text(str(r+1))
assert sys.argv[1]=='200' and r<6
for i,f in enumerate(sys.argv[2:]):
    a=([2,8,18,32,50,72] if i==0 else [5,12,21,32,45,60])[r]
    value=a if side=='A' else r+1
    print('PRECISION '+json.dumps(dict(file=f,iters=200,candidate_ms=value,baseline_ms=999 if side=='A' else 0.00001,speedup=99999)))
'''
        executables = {}
        for side in "AB":
            path = base / side
            path.write_text(fixture)
            path.chmod(0o755)
            executables[side] = path
        records = []
        result = run_pairs(out, executables, files, records)
        require(len(records) == 12 and all(row["returncode"] == 0 for row in records), "fixture process count differs")
        require([case["median_paired_speedup"] for case in result["cases"]] == [7.0, 7.5], "same-round median formula differs")
        require(math.isclose(result["geomean_of_case_median_paired_speedups"], math.sqrt(52.5), rel_tol=1e-12), "geometric mean formula differs")
        require([row["stem"] for row in records] == [f"r{i:02d}-{side}" for i, order in enumerate(ORDERS, 1) for side in order], "AB/BA order differs")
        for row in records:
            for artifact in row["artifacts"].values():
                require(sha(out / artifact["path"]) == artifact["sha256"], "command/log/exit hash differs")
        for invalid in (0, float("inf")):
            try:
                parse_precision("PRECISION " + json.dumps(dict(file=str(files[0]), iters=200, candidate_ms=invalid)), [files[0]])
            except RuntimeError:
                pass
            else:
                raise RuntimeError("nonpositive/nonfinite precision record was accepted")
    print("CPU_SELFTEST PASS: 12 independent fixture processes, AB/BA x 6, 200 iterations argument, case medians 7/7.5 then GM sqrt(52.5), naive fields ignored, exact command/log/exit hashes; no HIP/DCU execution")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--comparison", choices=COMPARISONS, default="p4-to-final")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--data-dir", type=Path, help="external official 14-bin directory; compare only its public6 static files")
    group.add_argument("--panel-dir", type=Path, help="new/empty or existing frozen generator root; generate locally if empty, then use --panel")
    parser.add_argument("--panel", choices=("holdout", "tuning"), default="holdout")
    parser.add_argument("--out", type=Path, help="must not exist; default unique temporary directory")
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--selftest", action="store_true", help="CPU fixture only; no GPU, build, official data or generated panel access")
    args = parser.parse_args()
    if args.selftest:
        require(args.data_dir is None and args.panel_dir is None and args.out is None, "--selftest does not accept data/output options")
        selftest()
        return
    require(args.jobs > 0, "--jobs must be positive")
    require(args.data_dir is not None or args.panel_dir is not None, "supply external --data-dir or --panel-dir")
    sources = source_inventory()
    label_a, label_b, source_a, source_b, generator = COMPARISONS[args.comparison]
    out = new_output(args.out, "paired")
    records = []
    result = dict(schema_version=1, comparison=args.comparison, reference_version=label_a,
                  solution_version=label_b, q01_is_reference_only_not_promoted=True,
                  source_sha256=sources, timing_protocol="AB BA AB BA AB BA; independent processes; fixed 200 iterations")
    try:
        if args.panel_dir is None:
            base, files, dynamic = public_data(args.data_dir)
            result["panel"] = "public6"
            result["input_official14_sha256"] = data_inventory(base, files + dynamic)
        else:
            base, files, provenance = generated_panel(args, out, generator, records)
            result.update(panel=args.panel, generator=generator, generated_metadata_sha256=provenance,
                          exposed_panel_policy="historical frozen data reproduced; not a newly independent holdout")
        data = data_inventory(base, files)
        result.update(data_dir=str(base), data=data)
        # Freeze exact source/data/protocol before any candidate execution.
        write_json(out / "run-plan.json", result)
        result["run_plan_sha256"] = sha(out / "run-plan.json")
        environment_commands(out, records)
        executables, builds = {}, {}
        for side, label, source in (("A", label_a, source_a), ("B", label_b, source_b)):
            executable, build = build_target(out, side + "-" + label, source, "precision_bench", records, args.jobs)
            executables[side], builds[side] = executable, build
        require(builds["A"]["flags"]["values"] == builds["B"]["flags"]["values"], "reference and solution compilation flags differ")
        result["builds"] = builds
        # The reporter calls the unchanged run_correct before timing each file
        # in every process. Any correctness failure stops collection.
        result["paired"] = run_pairs(out, executables, files, records)
        require(data_inventory(base, files) == data, "external/generated data changed during run")
        require(source_inventory() == sources, "bundled sources changed during run")
        result["status"] = "PASS"
        print(f"PAIRED {args.comparison} {result['panel']} GM={result['paired']['geomean_of_case_median_paired_speedups']:.12g}\nEVIDENCE {out}")
    except Exception as error:
        result.update(status="FAIL", error=str(error))
        raise
    finally:
        result["commands"] = records
        write_json(out / "paired-evidence.json", result)


if __name__ == "__main__":
    main()
