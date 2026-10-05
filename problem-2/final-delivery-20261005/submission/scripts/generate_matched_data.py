#!/usr/bin/env python3
"""Predeclared matched diagnostics and a fresh architecture acceptance panel.

Public data is untouched. Outputs and specifications never overwrite files.
All bytes are generated with stdlib and explicitly specified integer RNG.
"""
import argparse
from array import array
import hashlib
import json
from pathlib import Path
import statistics
import struct

from data_common import StableRNG, build_rows, case, little_endian_bytes, percentile


def sha(data):
    return hashlib.sha256(data).hexdigest()


def save_json(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(content, stream, indent=2, ensure_ascii=False)
        stream.write("\n")


def row_stats(rp):
    degrees = [b-a for a, b in zip(rp, rp[1:])]
    ordered = sorted(degrees)
    return dict(min=min(degrees), max=max(degrees), mean=statistics.mean(degrees),
                median=statistics.median(degrees), p90=percentile(ordered, .90),
                p95=percentile(ordered, .95), p99=percentile(ordered, .99),
                empty=sum(x == 0 for x in degrees),
                population_stdev=statistics.pstdev(degrees),
                multiset_sha256=sha(little_endian_bytes(array("i", ordered))))


def csr_for(spec):
    rng = StableRNG(spec["seed"])
    rp, ci, values, degrees, details = build_rows(spec, rng)
    return rp, ci, values, details


def dense_for(K, N, seed):
    rng = StableRNG(seed)
    return array("f", (rng.signed_value() for _ in range(K*N)))


def write_case(outdir, spec, rp, ci, values, dense, details=None):
    M, K, N = spec["M"], spec["K"], spec["N"]
    assert len(rp) == M+1 and rp[-1] == len(ci) == len(values)
    assert len(dense) == K*N and all(0 <= c < K for c in ci)
    assert all(a <= b for a, b in zip(rp, rp[1:]))
    csr = b"".join(little_endian_bytes(a) for a in (rp, ci, values))
    bbytes = little_endian_bytes(dense)
    path = outdir/spec["file"]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(struct.pack("<iiqqqq", 0x5053534E, 1, M, K, N, len(ci)))
        stream.write(csr)
        stream.write(bbytes)
    record = dict(spec)
    record.update(nnz=len(ci), bytes=path.stat().st_size,
                  sha256=sha(path.read_bytes()), csr_sha256=sha(csr),
                  row_ptr_sha256=sha(little_endian_bytes(rp)),
                  col_idx_sha256=sha(little_endian_bytes(ci)),
                  values_sha256=sha(little_endian_bytes(values)),
                  B_sha256=sha(bbytes), logical_B_bytes=4*len(ci)*N,
                  ideal_distinct_B_row_bytes=4*len(set(ci))*N,
                  allocated_B_bytes=4*K*N, allocated_C_bytes=4*M*N,
                  effective_flops=2*len(ci)*N, row_stats=row_stats(rp),
                  pattern_details=details or {})
    print(f"GENERATED {record['file']} nnz={record['nnz']} bytes={record['bytes']} sha256={record['sha256']}", flush=True)
    return record


def tails_specs():
    specs = []
    for center in (128, 256, 512):
        M, K = 384, 512
        for pattern, degree in (("short", 8), ("dense", 192), ("multitier", None)):
            for replicate in (1, 2):
                seed = 630100000 + center*100 + {"short": 10, "dense": 20, "multitier": 30}[pattern] + replicate
                group = f"tail{center}_{pattern}_s{replicate}"
                for N in (center-1, center, center+1):
                    params = dict(degree=degree) if degree is not None else {}
                    s = case(f"{group}_n{N}", "diagnostics/tails", M, K, N,
                             "multitier" if pattern == "multitier" else "uniform", seed, **params)
                    s.update(matched_group=group, matched_family="tail_stride_path", dense_seed=seed ^ 0x72612345,
                             dense_source_N=center+1, csr_shared_with_triplet=True,
                             B_common_prefix=center-1)
                    specs.append(s)
    return specs


def generate_tails(outdir, specs):
    records, assertions = [], []
    groups = {}
    for spec in specs:
        groups.setdefault(spec["matched_group"], []).append(spec)
    for group, group_specs in groups.items():
        rp, ci, values, details = csr_for(group_specs[0])
        K, sourceN = group_specs[0]["K"], group_specs[0]["dense_source_N"]
        source = dense_for(K, sourceN, group_specs[0]["dense_seed"])
        commonN = min(s["N"] for s in group_specs)
        commonbytes = b"".join(little_endian_bytes(source[k*sourceN:k*sourceN+commonN]) for k in range(K))
        triplet = []
        for spec in group_specs:
            N = spec["N"]
            dense = array("f")
            for k in range(K):
                dense.extend(source[k*sourceN:k*sourceN+N])
            prefix = b"".join(little_endian_bytes(dense[k*N:k*N+commonN]) for k in range(K))
            assert prefix == commonbytes, group
            record = write_case(outdir, spec, rp, ci, values, dense, details)
            record["B_common_prefix_sha256"] = sha(prefix)
            triplet.append(record)
        assert len({r["csr_sha256"] for r in triplet}) == 1
        assert len({r["B_common_prefix_sha256"] for r in triplet}) == 1
        assertions.append(dict(group=group, csr_equal=True, B_prefix_equal=True,
                               common_prefix_N=commonN, csr_sha256=triplet[0]["csr_sha256"],
                               B_prefix_sha256=sha(commonbytes), files=[r["file"] for r in triplet]))
        records.extend(triplet)
    return records, assertions


def wide_specs():
    specs = []
    for M in (512, 1024, 2048):
        s = case(f"wide_M{M}_K2048_d205", "diagnostics/wide", M, 2048, 512, "uniform", 630200001, degree=205)
        s.update(matched_family="M_ofat", dense_seed=630200101, csr_source_M=2048)
        specs.append(s)
    for K in (512, 1024, 2048, 4096):
        s = case(f"wide_M1024_K{K}_d128", "diagnostics/wide", 1024, K, 512, "uniform", 630200002, degree=128)
        s.update(matched_family="K_ofat", dense_seed=630200102, normalized_column_draws=True,
                 K_note="Fixed row lengths, values and normalized draws. Columns spread over K; active working set intentionally changes.")
        specs.append(s)
    for degree in (8, 32, 128, 256):
        s = case(f"wide_degree_M1024_K1024_d{degree}", "diagnostics/wide", 1024, 1024, 512, "uniform", 630200003, degree=degree)
        s.update(matched_family="degree_ofat", dense_seed=630200102,
                 degree128_reference="diagnostics/wide/wide_degree_M1024_K1024_d128.bin",
                 degree_note="All four degrees use prefixes of a common 256-term row stream, with identical B.")
        specs.append(s)
    for order in ("scattered", "interleaved", "grouped"):
        s = case(f"wide_multitier_{order}", "diagnostics/wide", 768, 1024, 512, "multitier", 630200004)
        s.update(matched_family="row_order", dense_seed=630200104, row_order=order,
                 row_note="Full CSR row relocation including each row's original p-order. C rows permute correspondingly.")
        specs.append(s)
    for relabel in ("identity", "global_random"):
        s = case(f"wide_locality_{relabel}", "diagnostics/wide", 768, 1024, 512, "block", 630200005, block=16, kept_blocks=8)
        s.update(matched_family="column_relabel", dense_seed=630200105, relabel=relabel, relabel_seed=630200205,
                 relabel_note="ci'[p]=permutation(ci[p]); B'[permutation(k),j]=B[k,j], preserving every row p order and every scalar product.")
        specs.append(s)
    return specs


def remap_rows(rp, ci, values, order):
    newrp, newci, newvalues = array("i", [0]), array("i"), array("f")
    for oldrow in order:
        begin, end = rp[oldrow], rp[oldrow+1]
        newci.extend(ci[begin:end]); newvalues.extend(values[begin:end]); newrp.append(len(newci))
    return newrp, newci, newvalues


def generate_wide(outdir, specs):
    records, checks = [], []
    Mbase = dict(specs[0]); Mbase["M"] = 2048
    Mrp, Mci, Mvalues, Mdetails = csr_for(Mbase)
    baseB = dense_for(2048, 512, 630200101)
    # K sweep shares value stream and normalized integer draws; this isolates
    # active-column spread rather than merely allocating extra untouched rows.
    rng_columns, rng_values = StableRNG(630200002), StableRNG(630200302)
    col_draws = [rng_columns.u64() for _ in range(1024*128)]
    Kvalues = array("f", (rng_values.signed_value() for _ in col_draws))
    Krp = array("i", range(0, 1024*128+1, 128))
    Kdense = dense_for(4096, 512, 630200102)
    Dbase = dict(specs[7]); Dbase["parameters"] = dict(degree=256)
    Drp, Dci, Dvalues, Ddetails = csr_for(Dbase)
    orderbase = next(s for s in specs if s["matched_family"] == "row_order")
    Orp, Oci, Ovalues, Odetails = csr_for(orderbase)
    Odense = dense_for(orderbase["K"], 512, orderbase["dense_seed"])
    degrees = [b-a for a,b in zip(Orp, Orp[1:])]
    ascending = sorted(range(orderbase["M"]), key=lambda i: (degrees[i], i))
    interleaved, low, high = [], 0, orderbase["M"]-1
    while low <= high:
        interleaved.append(ascending[low]); low += 1
        if low <= high:
            interleaved.append(ascending[high]); high -= 1
    relabelbase = next(s for s in specs if s["matched_family"] == "column_relabel")
    Lrp, Lci, Lvalues, Ldetails = csr_for(relabelbase)
    Ldense = dense_for(relabelbase["K"], 512, relabelbase["dense_seed"])
    permutation = list(range(relabelbase["K"])); StableRNG(relabelbase["relabel_seed"]).shuffle(permutation)
    relocatedB = array("f", [0.0])*(relabelbase["K"]*512)
    for oldk, newk in enumerate(permutation):
        relocatedB[newk*512:(newk+1)*512] = Ldense[oldk*512:(oldk+1)*512]
    # Verify full B-row byte equality and each p-address correspondence, not
    # a floating point reduction which could hide row-order mistakes.
    assert all(relocatedB[newk*512:(newk+1)*512] == Ldense[oldk*512:(oldk+1)*512]
               for oldk, newk in enumerate(permutation))
    for spec in specs:
        family, M, K = spec["matched_family"], spec["M"], spec["K"]
        if family == "M_ofat":
            rp, ci, values = Mrp[:M+1], Mci[:Mrp[M]], Mvalues[:Mrp[M]]
            dense, details = baseB, Mdetails
        elif family == "K_ofat":
            rp, ci, values = Krp, array("i", ((draw*K) >> 64 for draw in col_draws)), Kvalues
            dense, details = Kdense[:K*512], dict(column_draws_sha256=sha(b"".join(struct.pack("<Q",d) for d in col_draws)),
                                                        duplicate_column_rows=sum(len(set(ci[128*i:128*(i+1)])) != 128 for i in range(M)))
        elif family == "degree_ofat":
            d = spec["parameters"]["degree"]
            rp, ci, values = array("i", [0]), array("i"), array("f")
            for i in range(M):
                begin = Drp[i]
                ci.extend(Dci[begin:begin+d]); values.extend(Dvalues[begin:begin+d]); rp.append(len(ci))
            dense, details = Kdense[:1024*512], Ddetails
        elif family == "row_order":
            order = {"scattered": list(range(M)), "interleaved": interleaved, "grouped": ascending}[spec["row_order"]]
            rp, ci, values = remap_rows(Orp, Oci, Ovalues, order)
            dense, details = Odense, dict(Odetails, original_row_order=order,
                                         row_permutation_sha256=sha(little_endian_bytes(array("i", order))))
            for newrow, oldrow in enumerate(order):
                assert ci[rp[newrow]:rp[newrow+1]] == Oci[Orp[oldrow]:Orp[oldrow+1]]
                assert values[rp[newrow]:rp[newrow+1]] == Ovalues[Orp[oldrow]:Orp[oldrow+1]]
        elif family == "column_relabel":
            rp, values = Lrp, Lvalues
            ci = Lci if spec["relabel"] == "identity" else array("i", (permutation[c] for c in Lci))
            dense = Ldense if spec["relabel"] == "identity" else relocatedB
            details = dict(Ldetails, permutation_sha256=sha(little_endian_bytes(array("i", permutation))))
            if spec["relabel"] != "identity":
                assert all(newc == permutation[oldc] for oldc, newc in zip(Lci, ci))
        else:
            raise ValueError(family)
        records.append(write_case(outdir, spec, rp, ci, values, dense, details))
    for family in ("M_ofat", "K_ofat", "degree_ofat", "row_order", "column_relabel"):
        members = [r for r in records if r["matched_family"] == family]
        if family in ("M_ofat", "degree_ofat", "row_order"):
            assert len({r["B_sha256"] for r in members}) == 1
        if family == "row_order":
            assert len({r["row_stats"]["multiset_sha256"] for r in members}) == 1
        if family in ("K_ofat", "column_relabel"):
            assert len({r["values_sha256"] for r in members}) == 1
        checks.append(dict(family=family, invariants_verified=True, files=[r["file"] for r in members]))
    checks.append(dict(family="column_relabel", every_B_row_equality_verified=True,
                       every_ci_permutation_verified=True, math_and_p_order_preserved=True))
    return records, checks


def milestone_specs():
    tuning = [
        ("mt01_n31_short", 701, 383, 31, "uniform", dict(degree=9)),
        ("mt02_n32_dense", 523, 601, 32, "uniform", dict(degree=205)),
        ("mt03_n40_block", 529, 641, 40, "block", dict(block=16, kept_blocks=9)),
        ("mt04_n65_short", 1033, 773, 65, "uniform", dict(degree=7)),
        ("mt05_n127_dense", 593, 769, 127, "uniform", dict(degree=173)),
        ("mt06_n128_multitier", 811, 1031, 128, "multitier", {}),
        ("mt07_n129_block", 517, 521, 129, "block", dict(block=16, kept_blocks=11)),
        ("mt08_n255_dense", 727, 641, 255, "uniform", dict(degree=181)),
        ("mt09_n256_short", 1537, 997, 256, "uniform", dict(degree=11)),
        ("mt10_n257_multitier", 617, 769, 257, "multitier", {}),
        ("mt11_n384_dense", 897, 641, 384, "uniform", dict(degree=173)),
        ("mt12_n512_dense", 1536, 601, 512, "uniform", dict(degree=181)),
        ("mt13_n513_block", 643, 641, 513, "block", dict(block=16, kept_blocks=13)),
        ("mt14_n768_short", 1153, 521, 768, "uniform", dict(degree=13)),
        ("mt15_n1024_multitier", 419, 521, 1024, "multitier", {}),
        ("mt16_n777_isolated", 137, 389, 777, "isolated", dict(short_degree=3, long_degree=8195)),
    ]
    holdout = [
        ("mh01_n24_short", 863, 467, 24, "uniform", dict(degree=5)),
        ("mh02_n63_dense", 677, 887, 63, "uniform", dict(degree=149)),
        ("mh03_n96_block", 713, 941, 96, "block", dict(block=16, kept_blocks=10)),
        ("mh04_n131_multitier", 941, 1187, 131, "multitier", {}),
        ("mh05_n192_dense", 757, 1291, 192, "uniform", dict(degree=211)),
        ("mh06_n259_short", 1709, 1129, 259, "uniform", dict(degree=17)),
        ("mh07_n320_block", 683, 769, 320, "block", dict(block=16, kept_blocks=17)),
        ("mh08_n511_dense", 1693, 601, 511, "uniform", dict(degree=157)),
        ("mh09_n640_multitier", 587, 521, 640, "multitier", {}),
        ("mh10_n769_block", 557, 521, 769, "block", dict(block=16, kept_blocks=19)),
        ("mh11_n1152_short", 947, 521, 1152, "uniform", dict(degree=15)),
        ("mh12_n1027_isolated", 157, 389, 1027, "isolated", dict(short_degree=5, long_degree=12291)),
    ]
    specs = []
    for panel, definitions, seed0 in (("tuning", tuning, 630300100), ("holdout", holdout, 830900400)):
        for i, (name, M, K, N, pattern, params) in enumerate(definitions):
            s = case(name, panel, M, K, N, pattern, seed0+i, **params)
            s.update(dense_seed=(seed0+i) ^ 0x35781249,
                     milestone="architecture-1", holdout_policy="acceptance-only; candidate/guard/protocol frozen before any performance access")
            specs.append(s)
    return specs


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--outdir", type=Path, default=Path(__file__).resolve().parent.parent/"data")
    args = parser.parse_args()
    outdir = args.outdir.resolve()
    if outdir.exists() and any(outdir.iterdir()):
        raise SystemExit(f"refusing to overwrite existing output: {outdir}")
    outdir.mkdir(parents=True, exist_ok=True)
    ts, ws, ms = tails_specs(), wide_specs(), milestone_specs()
    scripts = {p.name: sha(p.read_bytes()) for p in (Path(__file__), Path(__file__).with_name("data_common.py"))}
    frozen = dict(schema_version=1, generator_scripts_sha256=scripts,
                  format="little endian int32 magic/version; int64 M,K,N,nnz; int32 row_ptr,col_idx; fp32 values,B",
                  rng="xorshift64* shifts12,25,27 multiplier2685821657736338717; explicit rejection bounded selection/Fisher-Yates",
                  prior_28_policy="all previously exposed cases are regression/diagnostic only",
                  holdout_policy="12 new seeds and shapes sealed for architecture-1 final acceptance; do not benchmark during tuning",
                  cases=ts+ws+ms)
    save_json(outdir/"spec.json", frozen)
    records, assertions = generate_tails(outdir, ts)
    save_json(outdir/"diagnostics/tails/manifest.json", dict(case_count=len(records), cases=records))
    save_json(outdir/"diagnostics/tails/invariant-checks.json", assertions)
    with (outdir/"diagnostics/tails/files.txt").open("x") as stream:
        stream.writelines(r["file"]+"\n" for r in records)
    print("TAILS_READY correctness_assertions=PASS cases=54", flush=True)
    wr, checks = generate_wide(outdir, ws)
    save_json(outdir/"diagnostics/wide/manifest.json", dict(case_count=len(wr), cases=wr))
    save_json(outdir/"diagnostics/wide/invariant-checks.json", checks)
    records += wr
    for spec in ms:
        rp, ci, values, details = csr_for(spec)
        records.append(write_case(outdir, spec, rp, ci, values, dense_for(spec["K"], spec["N"], spec["dense_seed"]), details))
    total = sum(r["bytes"] for r in records)
    assert total < 150*1024*1024, total
    manifest = dict(schema_version=1, generator_scripts_sha256=scripts,
                    spec_sha256=sha((outdir/"spec.json").read_bytes()),
                    total_bin_bytes=total, case_count=len(records),
                    tails_count=len(ts), wide_count=len(ws), tuning_count=16, holdout_count=12,
                    holdout_state="sealed_generated_no_performance_access", cases=records)
    save_json(outdir/"manifest.json", manifest)
    for panel in ("diagnostics/wide", "tuning", "holdout"):
        panel_records = [r for r in records if r["panel"] == panel]
        save_json(outdir/panel/"manifest.json", dict(case_count=len(panel_records), cases=panel_records)) if panel != "diagnostics/wide" else None
        with (outdir/panel/"files.txt").open("x", encoding="utf-8") as stream:
            stream.writelines(r["file"]+"\n" for r in panel_records)
    save_json(outdir/"sha256-manifest.json", {str(p.relative_to(outdir)): sha(p.read_bytes()) for p in sorted(outdir.rglob("*")) if p.is_file()})
    print(f"FROZEN cases={len(records)} tails={len(ts)} wide={len(ws)} tuning=16 holdout=12 bytes={total}", flush=True)


if __name__ == "__main__":
    main()
