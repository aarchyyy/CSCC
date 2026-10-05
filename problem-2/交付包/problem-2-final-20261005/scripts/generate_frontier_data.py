#!/usr/bin/env python3
"""Frozen stdlib frontier data: 16 tuning cases and 12 unopened holdouts.

No public artifacts are changed. Structural validation is local and does not
invoke the GPU, benchmarks, or a candidate. Existing outputs are never replaced.
"""
import argparse
from array import array
import hashlib
import json
import math
from pathlib import Path
import statistics
import struct

from data_common import StableRNG, build_rows, case, little_endian_bytes, percentile


def sha(data):
    return hashlib.sha256(data).hexdigest()


def save_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False)
        stream.write("\n")


def specifications():
    tuning = [
        ("ft01_n256_dense", 1024, 1024, 256, "uniform", dict(degree=512)),
        ("ft02_n512_dense", 1024, 2048, 512, "uniform", dict(degree=205)),
        ("ft03_n256_short", 769, 513, 256, "uniform", dict(degree=5)),
        ("ft04_n512_short", 1033, 769, 512, "uniform", dict(degree=7)),
        ("ft05_n768_dense", 513, 1031, 768, "uniform", dict(degree=173)),
        ("ft06_n128_dense", 593, 773, 128, "uniform", dict(degree=181)),
        ("ft07_n256_multitier", 617, 769, 256, "multitier", {}),
        ("ft08_n63_dense", 523, 601, 63, "uniform", dict(degree=157)),
        ("ft09_n257_multitier", 643, 641, 257, "multitier", {}),
        ("ft10_n513_multitier", 557, 769, 513, "multitier", {}),
        ("ft11_n777_isolated", 145, 389, 777, "isolated", dict(short_degree=3, long_degree=16387)),
        ("ft12_n256_shared_r8", 520, 769, 256, "shared_r8", dict(degree=96, mode="exact")),
        ("ft13_n512_shared_r8", 776, 1031, 512, "shared_r8", dict(degree=173, mode="exact")),
        ("ft14_n512_prefix4_negative", 776, 1031, 512, "shared_r8", dict(degree=173, mode="prefix4_fifth_mismatch")),
        ("ft15_n384_shared_duplicates", 257, 389, 384, "shared_r8", dict(degree=160, mode="duplicate_unsorted")),
        ("ft16_n260_empty_short", 73, 43, 260, "mixed_short_empty", dict(degrees=[0, 1, 2, 4, 5, 7, 8])),
    ]
    holdout = [
        ("fh01_n512_dense", 1697, 1289, 512, "uniform", dict(degree=187)),
        ("fh02_n1024_short", 1057, 997, 1024, "uniform", dict(degree=13)),
        ("fh03_n192_dense", 811, 887, 192, "uniform", dict(degree=203)),
        ("fh04_n256_dense", 1177, 1297, 256, "uniform", dict(degree=461)),
        ("fh05_n131_multitier", 683, 919, 131, "multitier", {}),
        ("fh06_n511_dense", 971, 1187, 511, "uniform", dict(degree=163)),
        ("fh07_n1027_isolated", 163, 521, 1027, "isolated", dict(short_degree=5, long_degree=32771)),
        ("fh08_n320_shared_r8", 713, 887, 320, "shared_r8", dict(degree=145, mode="exact")),
        ("fh09_n768_shared_r8", 901, 941, 768, "shared_r8", dict(degree=211, mode="exact")),
        ("fh10_n768_prefix4_negative", 901, 941, 768, "shared_r8", dict(degree=211, mode="prefix4_fifth_mismatch")),
        ("fh11_n512_shared_duplicates", 579, 641, 512, "shared_r8", dict(degree=198, mode="duplicate_unsorted")),
        ("fh12_n259_empty_short", 131, 67, 259, "mixed_short_empty", dict(degrees=[0, 1, 2, 3, 4, 7, 11])),
    ]
    specs = []
    for panel, definitions, seed0 in (("tuning", tuning, 6404045101), ("holdout", holdout, 9404048201)):
        for index, (name, M, K, N, pattern, parameters) in enumerate(definitions):
            item = case(name, panel, M, K, N, pattern, seed0 + index, **parameters)
            item.update(dense_seed=(seed0 + index) ^ 0x3A715629,
                        values_seed=(seed0 + index) ^ 0x68D24137,
                        columns_seed=(seed0 + index) ^ 0x174BC9E5,
                        milestone="frontier-2", holdout_policy="generate only; selection/guard/timing protocol frozen before GPU or latency access")
            specs.append(item)
    # The negative differs ONLY in each nonleader row's fifth column index.
    for negative, positive in (("ft14_n512_prefix4_negative", "ft13_n512_shared_r8"),
                               ("fh10_n768_prefix4_negative", "fh09_n768_shared_r8")):
        a = next(s for s in specs if s["id"] == negative)
        b = next(s for s in specs if s["id"] == positive)
        for key in ("dense_seed", "values_seed", "columns_seed"):
            a[key] = b[key]
        a["matched_positive"] = positive
        b["matched_negative"] = negative
    return specs


def custom_rows(spec):
    M, K = spec["M"], spec["K"]
    parameters = spec["parameters"]
    column_rng = StableRNG(spec["columns_seed"])
    weight_rng = StableRNG(spec["values_seed"])
    rp, ci, values = array("i", [0]), array("i"), array("f")
    row_columns = []
    if spec["pattern"] == "shared_r8":
        degree, mode = parameters["degree"], parameters["mode"]
        if mode not in ("exact", "prefix4_fifth_mismatch", "duplicate_unsorted"):
            raise ValueError(mode)
        for start in range(0, M, 8):
            if mode == "duplicate_unsorted":
                assert degree % 2 == 0
                unique = column_rng.sample(K, degree // 2)
                columns = unique + unique
                column_rng.shuffle(columns)
                # Guaranteed unsorted, without changing the duplicate multiset.
                if not any(a > b for a, b in zip(columns, columns[1:])):
                    columns.reverse()
            else:
                columns = column_rng.sample(K, degree)
            for lane in range(min(8, M - start)):
                row = list(columns)
                if mode == "prefix4_fifth_mismatch":
                    row[4] = (columns[4] + lane) % K
                row_columns.append(row)
    else:
        assert spec["pattern"] == "mixed_short_empty"
        degrees = list(parameters["degrees"])
        assert degrees[0] == 0 and max(degrees) <= K
        # Every physical R8 group receives empty and nonempty rows; keep the
        # first row empty and the final partial row group deliberately short.
        row_columns = [column_rng.sample(K, degrees[row % len(degrees)]) for row in range(M)]
    for columns in row_columns:
        ci.extend(columns)
        values.extend(weight_rng.signed_value() for _ in columns)
        rp.append(len(ci))
    details = dict(duplicate_column_rows=sum(len(set(row)) != len(row) for row in row_columns),
                   unsorted_column_rows=sum(any(a > b for a, b in zip(row, row[1:])) for row in row_columns))
    if spec["pattern"] == "shared_r8":
        mode = parameters["mode"]
        matched_groups = mismatch_groups = 0
        for start in range(0, M, 8):
            rows = row_columns[start:start + 8]
            exact = all(row == rows[0] for row in rows)
            matched_groups += exact
            mismatch_groups += not exact
            if mode == "prefix4_fifth_mismatch":
                assert all(row[:4] == rows[0][:4] for row in rows)
                assert all(row[4] != rows[0][4] for row in rows[1:])
            else:
                assert exact
            weight_rows = [values[rp[i]:rp[i + 1]] for i in range(start, min(start + 8, M))]
            assert all(row != weight_rows[0] for row in weight_rows[1:])
        details.update(row_group=8, full_shared_column_groups=matched_groups,
                       mismatched_column_groups=mismatch_groups,
                       per_row_weights_differ=True, CSR_order_preserved=True,
                       first4_match_but_fifth_differs=(mode == "prefix4_fifth_mismatch"))
        if mode == "duplicate_unsorted":
            assert details["duplicate_column_rows"] == M
            assert details["unsorted_column_rows"] == M
    return rp, ci, values, details


def generate_csr(spec):
    if spec["pattern"] in ("shared_r8", "mixed_short_empty"):
        return custom_rows(spec)
    rp, ci, values, _, details = build_rows(spec, StableRNG(spec["seed"]))
    return rp, ci, values, details


def row_statistics(rp):
    degrees = [end - begin for begin, end in zip(rp, rp[1:])]
    ordered = sorted(degrees)
    return dict(min=min(degrees), max=max(degrees), mean=statistics.mean(degrees),
                median=statistics.median(degrees), p90=percentile(ordered, .90),
                p95=percentile(ordered, .95), p99=percentile(ordered, .99),
                empty=sum(degree == 0 for degree in degrees),
                population_stdev=statistics.pstdev(degrees),
                multiset_sha256=sha(little_endian_bytes(array("i", ordered))))


def write_case(outdir, spec, rp, ci, values, dense, details):
    M, K, N = spec["M"], spec["K"], spec["N"]
    assert rp.typecode == ci.typecode == "i" and values.typecode == dense.typecode == "f"
    assert len(rp) == M + 1 and rp[0] == 0 and rp[-1] == len(ci) == len(values)
    assert all(0 <= begin <= end <= len(ci) for begin, end in zip(rp, rp[1:]))
    assert len(dense) == K * N and all(0 <= column < K for column in ci)
    assert all(math.isfinite(value) for value in values) and all(math.isfinite(value) for value in dense)
    # Data-only sparse spot checks; never call an implementation or time it.
    reference_spots = []
    for row in sorted({0, min(M - 1, 7), M - 1, max(range(M), key=lambda r: rp[r + 1] - rp[r])}):
        for column in sorted({0, N - 1}):
            reference = sum(float(values[p]) * float(dense[ci[p] * N + column]) for p in range(rp[row], rp[row + 1]))
            assert math.isfinite(reference)
            reference_spots.append(dict(row=row, column=column, double_reference=reference))
    pieces = [little_endian_bytes(part) for part in (rp, ci, values, dense)]
    path = outdir / spec["file"]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(struct.pack("<iiqqqq", 0x5053534E, 1, M, K, N, len(ci)))
        for piece in pieces:
            stream.write(piece)
    record = dict(spec)
    record.update(nnz=len(ci), bytes=path.stat().st_size, sha256=sha(path.read_bytes()),
                  row_ptr_sha256=sha(pieces[0]), col_idx_sha256=sha(pieces[1]),
                  values_sha256=sha(pieces[2]), B_sha256=sha(pieces[3]),
                  allocated_B_bytes=4 * K * N, allocated_C_bytes=4 * M * N,
                  logical_B_bytes=4 * len(ci) * N,
                  ideal_distinct_B_row_bytes=4 * len(set(ci)) * N,
                  effective_flops=2 * len(ci) * N, row_stats=row_statistics(rp),
                  pattern_details=details, data_only_double_reference_spots=reference_spots,
                  local_CSR_format_and_finite_validation="PASS")
    print(f"GENERATED {record['file']} nnz={record['nnz']} bytes={record['bytes']} sha256={record['sha256']}", flush=True)
    return record


NOTES = """# Frontier data frozen before candidate measurements

Sixteen tuning and twelve new holdout cases. Only generation, format/finite/CSR
validation and deterministic reference spot checks have been performed locally;
no GPU execution or latency access. Holdout is acceptance-only: freeze candidate,
all guards and the complete timing plan before executing any holdout candidate.
The deep-round 16 tuning plus 12 exposed holdouts are now regression data only.
The prior 28 cases are also regression data, never a new independent holdout.

Shared-R8 cases have identical entire ordered column-index sequences across each
group of up to eight rows, but independently generated weights for every row.
Duplicate cases share a deliberately unsorted repeated column sequence; do not
sort, deduplicate, reuse a neighbor's weights, or change fp32 p addition order.
Negative pairs preserve rp, values and B exactly, and preserve every row's first
four columns; each nonleader row changes only its fifth ci to a different valid
column. Full-row equality is necessary before cross-row dense-value reuse.
Incomplete R8 groups (M not divisible by eight) occur in tuning and holdout.

## Shared-B same-address dynamic plan for the validation author

Use ft13_n512_shared_r8 / ft14_n512_prefix4_negative, both M776/K1031/N512,
degree173, and exactly equal nnz/allocation capacity. Allocate rp/ci/values/B/C
once and keep every device address unchanged. On the caller's nondefault stream:

1. Upload the exact-match frame, distinct per-row weights and its B; poison C;
   call the candidate and check every element against that frame's original-p
   reference plus finite values and both output guards.
2. At the same addresses replace ci only with the fifth-column mismatch frame;
   keep rp/weights/B unchanged, poison C with another finite sentinel, call and
   verify. A guard based on cached structure or only four-column prefixes fails.
3. Restore exact ci, update every row's weights independently, update B values,
   poison C, call and verify; common column structure does not permit weight or
   output caching. Keep updates and compute ordered on the passed stream.
4. Change only the last CSR term of a nonleader row (different valid ci), keeping
   the entire earlier prefix identical; verify fallback correctness. Also probe
   equal-length rows where the ordered multiset differs only by a swap of two
   terms: sharing must never silently change p accumulation order.
5. Restore exact structure with new values, and repeat match/mismatch cycles.
   Separately use ft15_n384_shared_duplicates for duplicate/unsorted semantics.

The plan is data/reference guidance, not a GPU execution result. Measure the first
direct ns_spmm+streamwait after each update separately from event-instrumented
and same-frame repeated timings; H2D/poison outside the operator window, internal
guard/classification/reuse costs inside. Check each timed output. Re-run with
independent streams and B/C +4/+8/+12 byte offsets. Newly sealed fh09/fh10 are
not available as tuning or dynamic diagnostics before final selection freeze.

## Rebuild

Run `python3 scripts/generate_frontier_data.py --outdir NEW_EMPTY_DIRECTORY`.
The generator refuses to overwrite any populated directory. Binary format is
the frozen little-endian NS-SPMM v1 format. Standard library only; integer RNG
and bounded sampling are specified in scripts/data_common.py. Manifest records
actual CSR statistics, SHA and reference spots; no official scoring assumptions.
"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--outdir", type=Path, default=Path(__file__).resolve().parent.parent / "data")
    args = parser.parse_args()
    outdir = args.outdir.resolve()
    if outdir.exists() and any(outdir.iterdir()):
        raise SystemExit(f"refusing to overwrite existing output: {outdir}")
    outdir.mkdir(parents=True, exist_ok=True)
    scripts = {path.name: sha(path.read_bytes()) for path in (Path(__file__), Path(__file__).with_name("data_common.py"))}
    specs = specifications()
    assert len(specs) == 28 and sum(s["panel"] == "tuning" for s in specs) == 16
    frozen = dict(schema_version=1, generator_scripts_sha256=scripts,
                  format="little endian int32 magic/version; int64 M,K,N,nnz; int32 row_ptr,col_idx; fp32 values,B",
                  rng="xorshift64* shifts12,25,27 multiplier2685821657736338717; unbiased bounded integer sampling; explicit partial Fisher-Yates",
                  baseline_sha256="55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0",
                  prior_holdout_policy="all previously exposed holdouts are regression only",
                  holdout_policy="12 fresh cases; generate only, no GPU/latency access until new candidate+guards+timing plan frozen",
                  cases=specs)
    save_json(outdir / "spec.json", frozen)
    with (outdir / "NOTES.md").open("x", encoding="utf-8") as stream:
        stream.write(NOTES)
    records, buffers = [], {}
    for spec in specs:
        rp, ci, values, details = generate_csr(spec)
        dense_rng = StableRNG(spec["dense_seed"])
        dense = array("f", (dense_rng.signed_value() for _ in range(spec["K"] * spec["N"])))
        if "matched_negative" in spec or "matched_positive" in spec:
            buffers[spec["id"]] = (rp, ci, values, dense)
        records.append(write_case(outdir, spec, rp, ci, values, dense, details))
    pair_checks = []
    for spec in specs:
        if "matched_positive" not in spec:
            continue
        positive = buffers[spec["matched_positive"]]
        negative = buffers[spec["id"]]
        assert positive[0] == negative[0] and positive[2] == negative[2] and positive[3] == negative[3]
        changed = [p for p, (a, b) in enumerate(zip(positive[1], negative[1])) if a != b]
        expected = [negative[0][row] + 4 for row in range(spec["M"]) if row % 8]
        assert changed == expected
        pair_checks.append(dict(positive=spec["matched_positive"], negative=spec["id"],
                                same_rp_values_B=True, changed_terms=len(changed),
                                only_nonleader_fifth_column_changed=True, first4_preserved=True))
    total = sum(record["bytes"] for record in records)
    assert total < 150 * 1024 * 1024
    manifest = dict(schema_version=1, generator_scripts_sha256=scripts,
                    spec_sha256=sha((outdir / "spec.json").read_bytes()),
                    total_bin_bytes=total, case_count=28, tuning_count=16, holdout_count=12,
                    holdout_state="sealed_generated_no_GPU_or_latency_access", cases=records)
    save_json(outdir / "manifest.json", manifest)
    save_json(outdir / "invariant-checks.json", dict(local_format_CSR_finite_validation="PASS", shared_negative_pairs=pair_checks))
    for panel in ("tuning", "holdout"):
        panel_records = [record for record in records if record["panel"] == panel]
        save_json(outdir / panel / "manifest.json", dict(case_count=len(panel_records), cases=panel_records))
        with (outdir / panel / "files.txt").open("x", encoding="utf-8") as stream:
            stream.writelines(record["file"] + "\n" for record in panel_records)
    save_json(outdir / "sha256-manifest.json", {str(path.relative_to(outdir)): sha(path.read_bytes()) for path in sorted(outdir.rglob("*")) if path.is_file()})
    print(f"FROZEN cases=28 tuning=16 holdout=12 bytes={total}; generation only, no GPU/latency access", flush=True)


if __name__ == "__main__":
    main()
