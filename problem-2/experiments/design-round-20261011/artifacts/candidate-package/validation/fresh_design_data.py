#!/usr/bin/env python3
"""Independent deterministic design-round CSR data, never an official generator.

Freeze specifications first, generate tuning, and leave holdout unopened until
candidate sources, guards and timing protocol have been frozen independently.
All writes are exclusive and restricted to this round's data/ directory.
"""
import argparse
from array import array
import hashlib
import json
import math
from pathlib import Path
import statistics
import struct
import sys

ROUND = Path(__file__).resolve().parents[1]
DATA_ROOT = ROUND / "data"
SPEC_PATH = DATA_ROOT / "design-specifications.json"
MASK64 = (1 << 64) - 1
CONTROL_SHA = "55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0"


class StableRNG:
    """The prior helper's specified xorshift64* semantics; no external imports."""
    def __init__(self, seed):
        self.state = seed & MASK64
        if not self.state:
            raise ValueError("Zero xorshift state")

    def u64(self):
        x = self.state
        x ^= x >> 12
        x ^= (x << 25) & MASK64
        x ^= x >> 27
        self.state = x & MASK64
        return (self.state * 2685821657736338717) & MASK64

    def bounded(self, n):
        if n <= 0:
            raise ValueError("Invalid bounded RNG population")
        limit = (1 << 64) - (1 << 64) % n
        while True:
            value = self.u64()
            if value < limit:
                return value % n

    def signed_value(self):
        value = (self.u64() >> 11) / float(1 << 53) - 0.5
        return (0.002 if value >= 0 else -0.002) if abs(value) < 0.002 else value

    def sample(self, population, count):
        if count < 0 or count > population:
            raise ValueError("Sample count outside population")
        remap, output = {}, []
        for i in range(count):
            j = i + self.bounded(population - i)
            output.append(remap.get(j, j))
            remap[j] = remap.get(i, i)
        return output


def sha(data):
    return hashlib.sha256(data).hexdigest()


def little_endian_bytes(values):
    if values.itemsize != 4:
        raise RuntimeError("Required 32-bit int/float arrays unavailable")
    if sys.byteorder != "little":
        values = array(values.typecode, values)
        values.byteswap()
    return values.tobytes()


def specifications():
    # Dense cases include both orderings at two N and K pairs; they are finite
    # randomized data, not cancellation/overflow numerical stress tests.
    tuning = [
        ("dt01_n128_dense_sorted", 137, 383, 128, "uniform", dict(degree=192, order="sorted")),
        ("dt02_n192_dense_unsorted", 145, 509, 192, "uniform", dict(degree=254, order="unsorted")),
        ("dt03_n256_dense_sorted", 513, 641, 256, "uniform", dict(degree=384, order="sorted")),
        ("dt04_n256_dense_unsorted", 521, 769, 256, "uniform", dict(degree=346, order="unsorted")),
        ("dt05_n256_clustered617", 257, 1027, 256, "clustered", dict(short_degree=21, long_degree=617, heavy_rows=13, order="unsorted")),
        ("dt06_n257_isolated4099", 81, 281, 257, "isolated", dict(short_degree=3, long_degree=4099, heavy_row=37, order="unsorted")),
        ("dt07_n777_isolated16387", 89, 353, 777, "isolated", dict(short_degree=3, long_degree=16387, heavy_row=53, order="unsorted")),
        ("dt08_n511_empty_short", 79, 83, 511, "mixed", dict(degrees=[0, 1, 2, 3, 4, 7, 11], order="unsorted")),
        ("dt09_n259_all_empty", 83, 71, 259, "empty", dict(order="sorted")),
        ("dt10_n512_Bgt4MiB", 257, 2303, 512, "uniform", dict(degree=115, order="unsorted")),
    ]
    holdout = [
        ("dh01_n1027_isolated24773", 101, 431, 1027, "isolated", dict(short_degree=5, long_degree=24773, heavy_row=69, order="unsorted")),
        ("dh02_n259_isolated8191", 107, 199, 259, "isolated", dict(short_degree=4, long_degree=8191, heavy_row=86, order="unsorted")),
        ("dh03_n192_dense_sorted", 129, 1151, 192, "uniform", dict(degree=576, order="sorted")),
        ("dh04_n256_dense_unsorted", 137, 1409, 256, "uniform", dict(degree=634, order="unsorted")),
        ("dh05_n192_dense_unsorted", 145, 1409, 192, "uniform", dict(degree=634, order="unsorted")),
        ("dh06_n256_dense_sorted", 153, 1151, 256, "uniform", dict(degree=576, order="sorted")),
        ("dh07_n256_clustered701", 281, 1123, 256, "clustered", dict(short_degree=17, long_degree=701, heavy_rows=15, order="unsorted")),
        ("dh08_n127_small_scalar", 173, 331, 127, "uniform", dict(degree=67, order="unsorted")),
        ("dh09_n320_midwidth", 193, 587, 320, "uniform", dict(degree=103, order="sorted")),
        ("dh10_n768_wide", 199, 269, 768, "uniform", dict(degree=43, order="unsorted")),
        ("dh11_n263_isolated1023", 109, 211, 263, "isolated", dict(short_degree=3, long_degree=1023, heavy_row=62, order="unsorted")),
        ("dh12_n781_isolated1024", 117, 257, 781, "isolated", dict(short_degree=3, long_degree=1024, heavy_row=77, order="unsorted")),
    ]
    result = []
    for panel, definitions, first_seed in (
            ("tuning", tuning, 20261011001), ("holdout", holdout, 20261011901)):
        for index, (name, M, K, N, pattern, parameters) in enumerate(definitions):
            seed = first_seed + index
            result.append(dict(id=name, panel=panel, file=name + ".bin", M=M, K=K, N=N,
                               pattern=pattern, parameters=parameters, seed=seed,
                               columns_seed=seed ^ 0x5D1353A7,
                               values_seed=seed ^ 0x21C839B5,
                               dense_seed=seed ^ 0x73E40D19))
    return result


def degrees_for(spec):
    M, pattern, parameters = spec["M"], spec["pattern"], spec["parameters"]
    if pattern == "uniform":
        return [parameters["degree"]] * M
    if pattern == "empty":
        return [0] * M
    if pattern == "mixed":
        allowed = parameters["degrees"]
        return [allowed[row % len(allowed)] for row in range(M)]
    degrees = [parameters["short_degree"]] * M
    if pattern == "clustered":
        count = parameters["heavy_rows"]
        if not 0 < count < M:
            raise ValueError("Invalid clustered count")
        degrees[:count] = [parameters["long_degree"]] * count
    elif pattern == "isolated":
        degrees[parameters["heavy_row"]] = parameters["long_degree"]
    else:
        raise ValueError("Unknown CSR pattern " + pattern)
    return degrees


def expected_size(spec):
    return 40 + 4 * (spec["M"] + 1) + 8 * sum(degrees_for(spec)) + 4 * spec["K"] * spec["N"]


def frozen_document():
    specs = specifications()
    return dict(schema=1, generator_sha256=sha(Path(__file__).read_bytes()),
                baseline_source_sha256=CONTROL_SHA,
                format="little-endian NSSP-v1: int32 magic/version; int64 M,K,N,nnz; int32 rp/ci; fp32 values/B",
                rng="xorshift64* shifts12,25,27 multiplier2685821657736338717; rejection bounded selection; sparse partial Fisher-Yates",
                prior_helpers="Only StableRNG integer semantics reused; no official or historical generator imported or called",
                freshness="New 20261011 seeds and changed dimensions/patterns; prior exposed sets are regression only",
                holdout_policy="No holdout data generation/GPU/latency until candidate sources, all guards and complete timing protocol freeze",
                scopes="Independent research data, not official or inferred hidden-test distribution; spot references are not numerical stress coverage",
                expected_panel_bytes={panel: sum(expected_size(spec) for spec in specs if spec["panel"] == panel)
                                      for panel in ("tuning", "holdout")},
                cases=specs)


def exclusive_json(path, value):
    with path.open("x", encoding="utf-8") as output:
        json.dump(value, output, indent=2, ensure_ascii=False, sort_keys=True)
        output.write("\n")


def generate_buffers(spec):
    columns_rng = StableRNG(spec["columns_seed"])
    values_rng = StableRNG(spec["values_seed"])
    dense_rng = StableRNG(spec["dense_seed"])
    rp, ci, values = array("i", [0]), array("i"), array("f")
    duplicate_rows, unsorted_rows = 0, 0
    order = spec["parameters"]["order"]
    degrees = degrees_for(spec)
    for degree in degrees:
        columns = (columns_rng.sample(spec["K"], degree) if degree <= spec["K"]
                   else [columns_rng.bounded(spec["K"]) for _ in range(degree)])
        if order == "sorted":
            columns.sort()
        elif order == "unsorted":
            # Guarantee an inversion for all rows with >=2 distinct columns.
            if len(columns) > 1 and not any(a > b for a, b in zip(columns, columns[1:])):
                columns.reverse()
        else:
            raise ValueError("Unknown column order")
        ci.extend(columns)
        values.extend(values_rng.signed_value() for _ in columns)
        rp.append(len(ci))
        duplicate_rows += len(set(columns)) != len(columns)
        unsorted_rows += any(a > b for a, b in zip(columns, columns[1:]))
    dense = array("f", (dense_rng.signed_value() for _ in range(spec["K"] * spec["N"])))
    details = dict(duplicate_rows=duplicate_rows, unsorted_rows=unsorted_rows,
                   column_order=order, heavy_rows=[row for row, degree in enumerate(degrees) if degree >= 512],
                   every_physical_partial_R8_group=bool(spec["M"] % 8),
                   repeated_columns_allowed=True, row_ptr_tail_equals_actual_nnz=True)
    return rp, ci, values, dense, details


def percentile(ordered, fraction):
    return ordered[int(math.ceil(fraction * len(ordered))) - 1]


def validate_and_encode(spec):
    rp, ci, values, dense, details = generate_buffers(spec)
    M, K, N = spec["M"], spec["K"], spec["N"]
    degrees = [end - begin for begin, end in zip(rp, rp[1:])]
    if len(rp) != M + 1 or rp[0] != 0 or rp[-1] != len(ci) or len(ci) != len(values):
        raise ValueError("CSR length mismatch")
    if len(ci) > 2147483647 or len(dense) != K * N:
        raise ValueError("CSR/B size violation")
    if degrees != degrees_for(spec) or any(not 0 <= column < K for column in ci):
        raise ValueError("CSR degree/column violation")
    if any(not math.isfinite(value) for value in values) or any(not math.isfinite(value) for value in dense):
        raise ValueError("Nonfinite generated input")
    if spec["parameters"]["order"] == "sorted" and details["unsorted_rows"]:
        raise ValueError("Sorted column-order violation")
    spots = []
    rows = {0, min(7, M - 1), M - 1, max(range(M), key=lambda row: degrees[row])}
    if spec["pattern"] == "isolated":
        rows.add(spec["parameters"]["heavy_row"])
    for row in sorted(rows):
        for column in sorted({0, N // 2, N - 1}):
            # Python float is binary64. Each input was already rounded to fp32.
            value = sum(float(values[p]) * float(dense[ci[p] * N + column])
                        for p in range(rp[row], rp[row + 1]))
            if not math.isfinite(value):
                raise ValueError("Nonfinite reference spot")
            spots.append(dict(row=row, column=column, double_reference=value,
                              reference_rounded_fp32=struct.unpack("<f", struct.pack("<f", value))[0]))
    pieces = [little_endian_bytes(part) for part in (rp, ci, values, dense)]
    blob = struct.pack("<iiqqqq", 0x5053534E, 1, M, K, N, len(ci)) + b"".join(pieces)
    if len(blob) != expected_size(spec):
        raise ValueError("Encoded size mismatch")
    ordered = sorted(degrees)
    mean = statistics.mean(degrees)
    stdev = statistics.pstdev(degrees)
    row_stats = dict(min=min(degrees), max=max(degrees), mean=mean,
                     median=statistics.median(degrees), p90=percentile(ordered, .90),
                     p95=percentile(ordered, .95), p99=percentile(ordered, .99),
                     empty=sum(degree == 0 for degree in degrees),
                     population_stdev=stdev, cv=stdev / mean if mean else 0,
                     degree_multiset_sha256=sha(little_endian_bytes(array("i", ordered))))
    record = dict(spec, bytes=len(blob), nnz=len(ci), sha256=sha(blob),
                  row_ptr_sha256=sha(pieces[0]), col_idx_sha256=sha(pieces[1]),
                  values_sha256=sha(pieces[2]), B_sha256=sha(pieces[3]),
                  allocated_B_bytes=4 * K * N, allocated_C_bytes=4 * M * N,
                  logical_B_bytes=4 * len(ci) * N, effective_flops=2 * len(ci) * N,
                  ideal_distinct_B_row_bytes=4 * len(set(ci)) * N,
                  row_stats=row_stats, pattern_details=details,
                  double_reference_spots=spots, local_format_and_finite_validation="PASS")
    return blob, record


def read_specs():
    if not SPEC_PATH.is_file() or SPEC_PATH.is_symlink():
        raise ValueError("Freeze specifications first with --freeze-specs")
    frozen = json.loads(SPEC_PATH.read_text())
    if frozen != frozen_document():
        raise ValueError("Frozen specifications or generator hash differ; refuse to mutate this round")
    return frozen


def safe_output(requested):
    path = requested.resolve()
    root = DATA_ROOT.resolve()
    if not path.is_relative_to(root) or path == root:
        raise ValueError("Output must be a subdirectory of this round's data/")
    if requested.is_symlink() or (path.exists() and (not path.is_dir() or any(path.iterdir()))):
        raise ValueError("Refusing to overwrite populated output or follow a symlink")
    return path


def acceptance_receipt(path):
    if path is None or not path.is_file() or path.is_symlink():
        raise ValueError("Holdout remains closed: provide --acceptance-freeze JSON")
    data = path.read_bytes()
    frozen = json.loads(data)
    # Contents are reviewed by root; this gate ensures an explicit immutable
    # declaration exists, rather than opening holdout with a bare boolean flag.
    if frozen.get("frozen") is not True or not frozen.get("candidates") or not frozen.get("protocol"):
        raise ValueError("Acceptance freeze needs frozen:true, nonempty candidates and protocol")
    return dict(file=path.name, sha256=sha(data), declaration=frozen)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze-specs", action="store_true")
    parser.add_argument("--panel", choices=["tuning", "holdout"])
    parser.add_argument("--out", type=Path)
    parser.add_argument("--acceptance-freeze", type=Path,
                        help="holdout only: JSON with frozen:true, candidates, protocol")
    parser.add_argument("--verify-existing", action="store_true",
                        help="read/regenerate selected existing panel in memory; never overwrite")
    args = parser.parse_args()
    if args.freeze_specs:
        if args.panel or args.out or args.verify_existing or args.acceptance_freeze:
            parser.error("--freeze-specs is exclusive")
        if DATA_ROOT.is_symlink():
            raise ValueError("Refusing symlink data root")
        DATA_ROOT.mkdir(parents=True, exist_ok=True)
        frozen = frozen_document()
        exclusive_json(SPEC_PATH, frozen)
        print(json.dumps(dict(action="SPECIFICATIONS_FROZEN", path=str(SPEC_PATH),
                              sha256=sha(SPEC_PATH.read_bytes()),
                              expected_panel_bytes=frozen["expected_panel_bytes"])), flush=True)
        return
    if not args.panel:
        parser.error("--panel is required for generation or verification")
    frozen = read_specs()
    receipt = acceptance_receipt(args.acceptance_freeze) if args.panel == "holdout" else None
    requested = args.out or DATA_ROOT / args.panel
    if args.verify_existing:
        outdir = requested.resolve()
        if not outdir.is_relative_to(DATA_ROOT.resolve()) or not outdir.is_dir() or requested.is_symlink():
            raise ValueError("Invalid existing panel path")
        manifest = json.loads((outdir / "manifest.json").read_text())
        if manifest["generator_sha256"] != frozen["generator_sha256"] or manifest["panel"] != args.panel:
            raise ValueError("Existing panel manifest provenance mismatch")
    else:
        outdir = safe_output(requested)
        outdir.mkdir(parents=True, exist_ok=True)
    records = []
    specs = [spec for spec in frozen["cases"] if spec["panel"] == args.panel]
    for spec in specs:
        blob, record = validate_and_encode(spec)
        target = outdir / spec["file"]
        if args.verify_existing:
            if target.is_symlink() or target.read_bytes() != blob:
                raise ValueError("Existing case differs from deterministic regeneration: " + spec["id"])
        else:
            with target.open("xb") as output:
                output.write(blob)
        records.append(record)
        print(json.dumps(dict(action="VERIFIED" if args.verify_existing else "GENERATED",
                              panel=args.panel, file=spec["file"], bytes=len(blob), nnz=record["nnz"],
                              sha256=record["sha256"])), flush=True)
    result = dict(schema=1, panel=args.panel, generator_sha256=frozen["generator_sha256"],
                  frozen_specifications_sha256=sha(SPEC_PATH.read_bytes()),
                  baseline_source_sha256=CONTROL_SHA,
                  acceptance_freeze=receipt, data_only=True, measured_on_GPU=False,
                  total_bytes=sum(record["bytes"] for record in records), cases=records)
    if args.verify_existing:
        if manifest != result:
            raise ValueError("Manifest differs from full deterministic regeneration")
    else:
        exclusive_json(outdir / "manifest.json", result)
    print(json.dumps(dict(action="DESIGN_DATA_VERIFIED" if args.verify_existing else "DESIGN_DATA_GENERATED",
                          panel=args.panel, case_count=len(records), total_bytes=result["total_bytes"],
                          manifest_sha256=sha((outdir / "manifest.json").read_bytes())), sort_keys=True), flush=True)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, json.JSONDecodeError) as error:
        raise SystemExit("DESIGN_DATA_FAIL " + str(error))
