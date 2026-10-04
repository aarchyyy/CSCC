#!/usr/bin/env python3
"""Generate the predeclared custom SpMM panels without third-party packages.

The public generator and its outputs are independent and never touched.
Each case owns a stable xorshift64* stream; spec order cannot change its data.
An existing output is never overwritten. Use a fresh --outdir to reproduce.
"""

import argparse
from array import array
import hashlib
import json
from pathlib import Path
import statistics
import struct
import sys


MASK = (1 << 64) - 1


class StableRNG:
    """Fully specified integer RNG and unbiased bounded integer selection."""

    def __init__(self, seed):
        self.state = seed & MASK
        if self.state == 0:
            raise ValueError("zero xorshift state")

    def u64(self):
        x = self.state
        x ^= x >> 12
        x ^= (x << 25) & MASK
        x ^= x >> 27
        self.state = x & MASK
        return (self.state * 2685821657736338717) & MASK

    def bounded(self, n):
        limit = (1 << 64) - ((1 << 64) % n)
        while True:
            value = self.u64()
            if value < limit:
                return value % n

    def signed_value(self):
        # Random nontrivial fp32 data. Computation in double, serialization to
        # IEEE fp32; no exact-arithmetic assumption is used by the validator.
        value = ((self.u64() >> 11) / float(1 << 53)) - 0.5
        if abs(value) < 0.002:
            value = 0.002 if value >= 0 else -0.002
        return value

    def sample(self, population, count):
        # Partial Fisher-Yates with sparse remapping, explicitly defined here
        # rather than relying on CPython random.sample implementation details.
        remap = {}
        output = []
        for i in range(count):
            j = i + self.bounded(population - i)
            output.append(remap.get(j, j))
            remap[j] = remap.get(i, i)
        return output

    def shuffle(self, values):
        for i in range(len(values) - 1, 0, -1):
            j = self.bounded(i + 1)
            values[i], values[j] = values[j], values[i]


def case(name, panel, M, K, N, pattern, seed, **parameters):
    return dict(id=name, panel=panel, M=M, K=K, N=N, pattern=pattern,
                seed=seed, parameters=parameters, file=f"{panel}/{name}.bin")


def predefined_cases():
    # This selection is fixed before any candidate timing. It is representative,
    # not a Cartesian sweep. Holdouts are acceptance-only, never tuning inputs.
    specs = [
        case("t01_n31_short", "tuning", 512, 257, 31, "uniform", 3101001, degree=7),
        case("t02_n32_short", "tuning", 512, 257, 32, "uniform", 3101002, degree=7),
        case("t03_n33_dense", "tuning", 385, 263, 33, "uniform", 3101003, degree=128),
        case("t04_n127_dense", "tuning", 512, 512, 127, "uniform", 3101004, degree=192),
        case("t05_n128_dense", "tuning", 512, 512, 128, "uniform", 3101005, degree=192),
        case("t06_n129_dense", "tuning", 513, 521, 129, "uniform", 3101006, degree=192),
        case("t07_n255_multitier", "tuning", 769, 1024, 255, "multitier", 3101007),
        case("t08_n256_multitier", "tuning", 769, 1024, 256, "multitier", 3101008),
        case("t09_n257_multitier", "tuning", 769, 1024, 257, "multitier", 3101009),
        case("t10_n384_short", "tuning", 1024, 1024, 384, "uniform", 3101010, degree=8),
        case("t11_n384_dense", "tuning", 512, 768, 384, "uniform", 3101011, degree=192),
        case("t12_n512_dense", "tuning", 768, 1024, 512, "uniform", 3101012, degree=128),
        case("t13_n512_block_complete", "tuning", 512, 512, 512, "block", 3101013, block=16, kept_blocks=8),
        case("t14_n768_multitier", "tuning", 513, 769, 768, "multitier", 3101014),
        case("t15_n1024_dense", "tuning", 384, 768, 1024, "uniform", 3101015, degree=192),
        case("t16_n777_short", "tuning", 769, 513, 777, "uniform", 3101016, degree=8),
        case("t17_n385_block_incomplete", "tuning", 259, 389, 385, "block", 3101017, block=16, kept_blocks=9),
        case("t18_n256_block_complete", "tuning", 512, 512, 256, "block", 3101018, block=16, kept_blocks=8),
        case("t19_n128_isolated_long", "tuning", 129, 257, 128, "isolated", 3101019, short_degree=3, long_degree=16387),
        case("t20_n513_isolated_long", "tuning", 131, 263, 513, "isolated", 3101020, short_degree=3, long_degree=16387),
        case("h01_n32_dense_newshape", "holdout", 647, 389, 32, "uniform", 9712001, degree=128),
        case("h02_n128_block_incomplete", "holdout", 397, 521, 128, "block", 9712002, block=16, kept_blocks=8),
        case("h03_n256_multitier_newshape", "holdout", 911, 641, 256, "multitier", 9712003),
        case("h04_n257_dense_newshape", "holdout", 641, 769, 257, "uniform", 9712004, degree=192),
        case("h05_n512_short_newshape", "holdout", 1009, 769, 512, "uniform", 9712005, degree=9),
        case("h06_n768_block_incomplete", "holdout", 519, 1031, 768, "block", 9712006, block=16, kept_blocks=16),
        case("h07_n1024_isolated_long", "holdout", 139, 521, 1024, "isolated", 9712007, short_degree=5, long_degree=32771),
        case("h08_n1025_multitier_tail", "holdout", 777, 521, 1025, "multitier", 9712008),
    ]
    return specs


def build_rows(spec, rng):
    M, K = spec["M"], spec["K"]
    parameters, pattern = spec["parameters"], spec["pattern"]
    pattern_details = {}
    if pattern == "uniform":
        degrees = [parameters["degree"]] * M
    elif pattern == "multitier":
        # Heavy rows scatter across physical row groups, not just a prefix.
        tier_counts = [round(M * 0.70), round(M * 0.20), round(M * 0.08)]
        tier_counts.append(M - sum(tier_counts))
        tier_degrees = [4, 64, 256, 2049]
        degrees = [d for d, count in zip(tier_degrees, tier_counts) for _ in range(count)]
        rng.shuffle(degrees)
        pattern_details = dict(tier_degrees=tier_degrees, tier_counts=tier_counts,
                               heavy_rows=[i for i, d in enumerate(degrees) if d >= 256])
    elif pattern == "isolated":
        degrees = [parameters["short_degree"]] * M
        long_row = rng.bounded(M)
        degrees[long_row] = parameters["long_degree"]
        pattern_details = dict(isolated_long_row=long_row)
    elif pattern == "block":
        block, keep = parameters["block"], parameters["kept_blocks"]
        k_blocks = (K + block - 1) // block
        row_columns = []
        for group_start in range(0, M, block):
            selected = rng.sample(k_blocks, keep)
            columns = [c for column_block in selected
                       for c in range(column_block * block, min((column_block + 1) * block, K))]
            for _ in range(min(block, M - group_start)):
                row_columns.append(columns)
        degrees = [len(columns) for columns in row_columns]
        pattern_details = dict(row_block_count=(M + block - 1) // block,
                               column_block_count=k_blocks,
                               incomplete_M_block=bool(M % block),
                               incomplete_K_block=bool(K % block))
    else:
        raise ValueError(pattern)

    rp = array("i", [0])
    ci, values = array("i"), array("f")
    duplicate_rows, unsorted_rows = 0, 0
    for i, degree in enumerate(degrees):
        if pattern == "block":
            columns = row_columns[i]
        elif degree <= K:
            columns = rng.sample(K, degree)
        else:
            columns = [rng.bounded(K) for _ in range(degree)]
        ci.extend(columns)
        values.extend(rng.signed_value() for _ in columns)
        rp.append(len(ci))
        duplicate_rows += len(set(columns)) != len(columns)
        unsorted_rows += any(a > b for a, b in zip(columns, columns[1:]))
    pattern_details.update(duplicate_column_rows=duplicate_rows,
                           unsorted_column_rows=unsorted_rows)
    return rp, ci, values, degrees, pattern_details


def little_endian_bytes(values):
    if values.itemsize != 4:
        raise RuntimeError("int and float arrays must use 4-byte items")
    if sys.byteorder != "little":
        values.byteswap()
    return values.tobytes()


def percentile(ordered, fraction):
    return ordered[round((len(ordered) - 1) * fraction)]


def write_case(outdir, spec):
    rng = StableRNG(spec["seed"])
    rp, ci, values, degrees, details = build_rows(spec, rng)
    dense = array("f", (rng.signed_value() for _ in range(spec["K"] * spec["N"])))
    path = outdir / spec["file"]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(struct.pack("<iiqqqq", 0x5053534E, 1, spec["M"], spec["K"], spec["N"], len(ci)))
        for data in (rp, ci, values, dense):
            stream.write(little_endian_bytes(data))
    ordered = sorted(degrees)
    record = dict(spec)
    record.update(nnz=len(ci), density=len(ci) / (spec["M"] * spec["K"]),
                  scalar_reference_products=len(ci) * spec["N"], bytes=path.stat().st_size,
                  sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                  row_stats=dict(min=min(degrees), max=max(degrees), mean=statistics.mean(degrees),
                                 median=statistics.median(degrees), p90=percentile(ordered, 0.90),
                                 p95=percentile(ordered, 0.95), p99=percentile(ordered, 0.99),
                                 empty=sum(d == 0 for d in degrees)),
                  pattern_details=details,
                  value_stats=dict(min=min(values), max=max(values),
                                   min_abs=min(abs(value) for value in values),
                                   negative=sum(value < 0 for value in values)),
                  B_stats=dict(min=min(dense), max=max(dense),
                               min_abs=min(abs(value) for value in dense),
                               negative=sum(value < 0 for value in dense)))
    return record


def write_json(path, content):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(content, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--outdir", type=Path,
                        default=Path(__file__).resolve().parent.parent / "custom-data")
    arguments = parser.parse_args()
    outdir = arguments.outdir.resolve()
    if outdir.exists() and any(outdir.iterdir()):
        raise SystemExit(f"refusing to overwrite existing data directory: {outdir}")
    outdir.mkdir(parents=True, exist_ok=True)
    script_hash = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    specs = predefined_cases()
    frozen_spec = dict(schema_version=1, generator_sha256=script_hash,
                       format="little endian int32 magic/version; int64 M,K,N,nnz; int32 rp,ci; fp32 values,B",
                       rng="xorshift64* shifts 12,25,27 multiplier 2685821657736338717; explicit partial Fisher-Yates",
                       signed_values="uniform [-0.5,0.5), magnitude clamped to at least 0.002, rounded to fp32",
                       selection="representative fixed cases, no Cartesian search; custom nonofficial panels",
                       holdout_policy="eight predeclared acceptance-only cases; do not tune dispatch after observing holdout",
                       cases=specs)
    spec_path = outdir / "spec.json"
    write_json(spec_path, frozen_spec)
    records = []
    for spec in specs:
        record = write_case(outdir, spec)
        records.append(record)
        print(f"{record['file']} M={record['M']} K={record['K']} N={record['N']} "
              f"nnz={record['nnz']} bytes={record['bytes']} sha256={record['sha256']}", flush=True)
    manifest = dict(schema_version=1, generator_sha256=script_hash,
                    spec_sha256=hashlib.sha256(spec_path.read_bytes()).hexdigest(),
                    case_count=len(records), tuning_count=sum(r["panel"] == "tuning" for r in records),
                    holdout_count=sum(r["panel"] == "holdout" for r in records),
                    total_bin_bytes=sum(record["bytes"] for record in records), cases=records)
    write_json(outdir / "manifest.json", manifest)
    for panel in ("tuning", "holdout"):
        with (outdir / f"{panel}-files.txt").open("x", encoding="utf-8") as stream:
            stream.writelines(record["file"] + "\n" for record in records if record["panel"] == panel)
    plain_hashes = {str(path.relative_to(outdir)): hashlib.sha256(path.read_bytes()).hexdigest()
                    for path in sorted(outdir.rglob("*")) if path.is_file()}
    write_json(outdir / "sha256-manifest.json", plain_hashes)
    print(f"FROZEN cases={len(records)} tuning=20 holdout=8 total_bin_bytes={manifest['total_bin_bytes']}")


if __name__ == "__main__":
    main()
