#!/usr/bin/env python3
"""Deterministic statistical, Roofline, and hash analyzer for P2 2026-11-18 final validation."""
import json
import math
import re
import statistics
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RES = Path(os.environ.get("RESULTS_DIR", str(ROOT / "results")))

STATIC_META = {
    "block_1024x1024x256_d25":      {"M": 1024, "K": 1024, "N": 256, "nnz": 267520},
    "extreme_2048x2048x512_d1pct":  {"M": 2048, "K": 2048, "N": 512, "nnz": 41943},
    "longtail_1024x1024x256_d5":    {"M": 1024, "K": 1024, "N": 256, "nnz": 52428},
    "misaligned_250x130x40_d30":    {"M": 250,  "K": 130,  "N": 40,  "nnz": 9750},
    "uniform_1024x1024x256_d50":    {"M": 1024, "K": 1024, "N": 256, "nnz": 524288},
    "uniform_2048x2048x512_d10":    {"M": 2048, "K": 2048, "N": 512, "nnz": 419430},
}
DYNAMIC_CASES = [f"frame_{i:02d}" for i in range(8)]
DYNAMIC_META = {c: {"M": 512, "K": 512, "N": 128, "nnz": 13107} for c in DYNAMIC_CASES}

MODES = ["c724010", "ca3bb85", "candidate"]

def geomean(vals):
    return math.exp(sum(math.log(v) for v in vals) / len(vals))

def parse_bench(path: Path):
    txt = path.read_text()
    ms = float(re.search(r"ns_spmm=([\d.]+)\s*ms", txt).group(1))
    base_ms = float(re.search(r"baseline=([\d.]+)\s*ms", txt).group(1))
    return {"median_us": ms * 1000.0, "baseline_us": base_ms * 1000.0}

def parse_probe(path: Path):
    out = {}
    for line in path.read_text().splitlines():
        m = re.search(r"TIMING_STATIC\s+case=(\S+).*?event_us=([\d.]+)", line)
        if m:
            out[m.group(1)] = float(m.group(2))
    return out

def compute_bw_gflops(meta, us):
    M, K, N, nnz = meta["M"], meta["K"], meta["N"], meta["nnz"]
    flops = 2.0 * nnz * N
    gflops = flops / (us * 1e3)
    # Uncached streaming SpMM traffic (CSR + gathered B rows per non-zero + C write):
    stream_bytes = (M + 1) * 4 + nnz * 8 + nnz * N * 4 + M * N * 4
    # Ideal unique-B lower bound (CSR + full unique B + C write):
    unique_bytes = (M + 1) * 4 + nnz * 8 + min(nnz, K) * N * 4 + M * N * 4
    return {
        "flops": int(flops),
        "gflops": round(gflops, 2),
        "stream_bytes": int(stream_bytes),
        "stream_gbps": round(stream_bytes / (us * 1e3), 2),
        "unique_bytes": int(unique_bytes),
        "unique_gbps": round(unique_bytes / (us * 1e3), 2),
    }

def main():
    hashes = {}
    for line in (RES / "source-pre.sha256").read_text().splitlines():
        if line.strip():
            h, p = line.split(None, 1)
            hashes[Path(p).name] = h
    post_txt = (RES / "source-post.sha256").read_text()
    assert post_txt == (RES / "source-pre.sha256").read_text(), "Pre/Post SHA256 mismatch!"

    public_bench = {}
    all_cases = list(STATIC_META.keys()) + DYNAMIC_CASES
    for c in all_cases:
        meta = STATIC_META.get(c) or DYNAMIC_META[c]
        per_mode = {}
        for m in MODES:
            rounds = [parse_bench(RES / f"bench-{r}-{m}-{c}.log")["median_us"] for r in range(1, 7)]
            med = statistics.median(rounds)
            per_mode[m] = {
                "rounds_us": rounds,
                "median_us": round(med, 3),
                "min_round_us": round(min(rounds), 3),
                "max_round_us": round(max(rounds), 3),
                **compute_bw_gflops(meta, med),
            }
        paired_72 = [per_mode["c724010"]["rounds_us"][i] / per_mode["candidate"]["rounds_us"][i] for i in range(6)]
        paired_a3 = [per_mode["ca3bb85"]["rounds_us"][i] / per_mode["candidate"]["rounds_us"][i] for i in range(6)]
        public_bench[c] = {
            "meta": meta,
            "modes": per_mode,
            "speedup_vs_724010a9_med": round(per_mode["c724010"]["median_us"] / per_mode["candidate"]["median_us"], 5),
            "speedup_vs_724010a9_paired_med": round(statistics.median(paired_72), 5),
            "speedup_vs_a3bb85f7_med": round(per_mode["ca3bb85"]["median_us"] / per_mode["candidate"]["median_us"], 5),
            "speedup_vs_a3bb85f7_paired_med": round(statistics.median(paired_a3), 5),
        }

    # Official baseline_naive_kernel timings from public.log
    pub_log = (RES / "public.log").read_text()
    official_naive = {}
    cur_file = None
    for line in pub_log.splitlines():
        mf = re.search(r"\[case\]\s+.+/([^/\s]+)\.bin", line)
        if mf:
            cur_file = mf.group(1)
        mb = re.search(r"ns_spmm=([\d.]+)\s*ms\s+baseline=([\d.]+)\s*ms\s+加速比=([\d.]+)x", line)
        if mb and cur_file:
            official_naive[cur_file] = {
                "submit_ms": float(mb.group(1)),
                "baseline_ms": float(mb.group(2)),
                "reported_speedup": float(mb.group(3)),
            }

    missing_naive = [k for k in STATIC_META.keys() if k not in official_naive]
    assert not missing_naive, f"Failed to parse official naive timings from public.log for: {missing_naive}"

    # Holdout (3 rounds)
    holdout_raw = {m: [parse_probe(RES / f"holdout-{r}-{m}.log") for r in range(1, 4)] for m in MODES}
    holdout_cases = list(holdout_raw["candidate"][0].keys())
    holdout_summary = {}
    for k in holdout_cases:
        m72 = statistics.median(d[k] for d in holdout_raw["c724010"])
        ma3 = statistics.median(d[k] for d in holdout_raw["ca3bb85"])
        mcd = statistics.median(d[k] for d in holdout_raw["candidate"])
        holdout_summary[k] = {
            "c724010_us": round(m72, 3),
            "ca3bb85_us": round(ma3, 3),
            "candidate_us": round(mcd, 3),
            "speedup_vs_724010a9": round(m72 / mcd, 5),
            "speedup_vs_a3bb85f7": round(ma3 / mcd, 5),
        }

    # Shape probe (3 rounds, 64 shapes)
    shape_raw = {m: [parse_probe(RES / f"shape-{r}-{m}.log") for r in range(1, 4)] for m in MODES}
    shape_cases = list(shape_raw["candidate"][0].keys())
    shape_summary = {}
    for k in shape_cases:
        m72 = statistics.median(d[k] for d in shape_raw["c724010"])
        ma3 = statistics.median(d[k] for d in shape_raw["ca3bb85"])
        mcd = statistics.median(d[k] for d in shape_raw["candidate"])
        shape_summary[k] = {
            "c724010_us": round(m72, 3),
            "ca3bb85_us": round(ma3, 3),
            "candidate_us": round(mcd, 3),
            "speedup_vs_724010a9": round(m72 / mcd, 5),
            "speedup_vs_a3bb85f7": round(ma3 / mcd, 5),
        }

    s_keys = list(STATIC_META.keys())
    d_keys = DYNAMIC_CASES
    agg = {
        "static6_gm_vs_724010a9": round(geomean([public_bench[k]["speedup_vs_724010a9_med"] for k in s_keys]), 5),
        "static6_gm_vs_a3bb85f7": round(geomean([public_bench[k]["speedup_vs_a3bb85f7_med"] for k in s_keys]), 5),
        "static6_total_us_724010a9": round(sum(public_bench[k]["modes"]["c724010"]["median_us"] for k in s_keys), 2),
        "static6_total_us_a3bb85f7": round(sum(public_bench[k]["modes"]["ca3bb85"]["median_us"] for k in s_keys), 2),
        "static6_total_us_candidate": round(sum(public_bench[k]["modes"]["candidate"]["median_us"] for k in s_keys), 2),
        "dynamic8_gm_vs_724010a9": round(geomean([public_bench[k]["speedup_vs_724010a9_med"] for k in d_keys]), 5),
        "dynamic8_gm_vs_a3bb85f7": round(geomean([public_bench[k]["speedup_vs_a3bb85f7_med"] for k in d_keys]), 5),
        "dynamic8_total_us_724010a9": round(sum(public_bench[k]["modes"]["c724010"]["median_us"] for k in d_keys), 2),
        "dynamic8_total_us_a3bb85f7": round(sum(public_bench[k]["modes"]["ca3bb85"]["median_us"] for k in d_keys), 2),
        "dynamic8_total_us_candidate": round(sum(public_bench[k]["modes"]["candidate"]["median_us"] for k in d_keys), 2),
        "public14_gm_vs_724010a9": round(geomean([public_bench[k]["speedup_vs_724010a9_med"] for k in all_cases]), 5),
        "public14_gm_vs_a3bb85f7": round(geomean([public_bench[k]["speedup_vs_a3bb85f7_med"] for k in all_cases]), 5),
        "official_static6_gm_vs_naive": round(geomean([official_naive[k]["reported_speedup"] for k in s_keys]), 4) if len(official_naive) == 6 else None,
        "holdout12_gm_vs_724010a9": round(geomean([holdout_summary[k]["speedup_vs_724010a9"] for k in holdout_cases]), 5),
        "holdout12_gm_vs_a3bb85f7": round(geomean([holdout_summary[k]["speedup_vs_a3bb85f7"] for k in holdout_cases]), 5),
        "shape64_gm_vs_724010a9": round(geomean([shape_summary[k]["speedup_vs_724010a9"] for k in shape_cases]), 5),
        "shape64_gm_vs_a3bb85f7": round(geomean([shape_summary[k]["speedup_vs_a3bb85f7"] for k in shape_cases]), 5),
        "shape64_count_gt_1_00_vs_724010a9": sum(1 for k in shape_cases if shape_summary[k]["speedup_vs_724010a9"] >= 1.0),
        "shape64_min_vs_724010a9": round(min(shape_summary[k]["speedup_vs_724010a9"] for k in shape_cases), 4),
        "shape64_max_vs_724010a9": round(max(shape_summary[k]["speedup_vs_724010a9"] for k in shape_cases), 4),
    }

    asm_path = Path(os.environ.get("ASM_METRICS_FILE", str(RES / "asm-metrics.json")))
    asm_metrics = json.loads(asm_path.read_text(encoding="utf-8"))
    summary = {
        "hashes": hashes,
        "aggregates": agg,
        "official_naive": official_naive,
        "public_bench": public_bench,
        "holdout_12": holdout_summary,
        "shape_probe_64": shape_summary,
        "asm_summary": {
            "gfx936_kernel_count": asm_metrics["gfx936"]["kernel_count"],
            "gfx936_max_vgpr_spill": asm_metrics["gfx936"]["max_vgpr_spill"],
            "gfx936_max_private_segment_bytes": asm_metrics["gfx936"]["max_private_segment_bytes"],
            "gfx936_max_sgpr_lane_spill": asm_metrics["gfx936"]["max_sgpr_lane_spill"],
            "gfx906_kernel_count": asm_metrics["gfx906"]["kernel_count"],
            "gfx906_max_vgpr_spill": asm_metrics["gfx906"]["max_vgpr_spill"],
            "gfx906_max_private_segment_bytes": asm_metrics["gfx906"]["max_private_segment_bytes"],
            "gfx906_max_sgpr_lane_spill": asm_metrics["gfx906"]["max_sgpr_lane_spill"],
        },
    }
    if os.environ.get("ASM_METRICS_IS_HISTORICAL") == "1":
        summary["asm_summary_provenance"] = "historical_archived_asm_metrics_not_redisassembled_in_this_run"
    out_path = Path(os.environ.get("OUT_JSON", str(ROOT / "final_summary_20261118.json")))
    if "--check" in sys.argv[1:]:
        expected = json.loads(out_path.read_text(encoding="utf-8"))
        assert summary == expected, "Recomputed summary differs from final_summary_20261118.json!"
        print("ANALYZE_FINAL_RECOMPUTE_MATCH_OK:", out_path)
        return
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False))
    print(json.dumps(agg, indent=2, ensure_ascii=False))
    print("Solution SHA256:", hashes.get("solution_template.hip"))

if __name__ == "__main__":
    main()
