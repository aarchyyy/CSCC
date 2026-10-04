#!/usr/bin/env python3
"""CPU-only split trigger analysis directly from frozen bin row_ptr.

Never reads holdout data/results or pattern/seed fields from manifests.
"""
from pathlib import Path
import collections
import hashlib
import json
import struct

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "split-rowptr-analysis.json"
assert not OUTPUT.exists(), "refuse to overwrite evidence"


def analyze(path):
    raw = path.read_bytes()
    magic, version, M, K, N, nnz = struct.unpack_from("<IIqqqq", raw)
    assert magic == 0x5053534E and version == 1
    assert min(M, K, N, nnz) >= 0 and max(M, K, N, nnz) <= 2147483647
    assert len(raw) == 40 + 4 * (M + 1) + 8 * nnz + 4 * K * N
    rp_raw = raw[40:40 + 4 * (M + 1)]
    rp = struct.unpack(f"<{M + 1}i", rp_raw)
    assert rp[0] == 0 and rp[-1] == nnz
    lengths = [rp[r + 1] - rp[r] for r in range(M)]
    assert min(lengths, default=0) >= 0
    blocks = []
    for start in range(0, M, 8):
        valid = lengths[start:start + 8]
        padded = valid + [0] * (8 - len(valid))
        ordered = sorted(padded, reverse=True)
        maximum, second = ordered[:2]
        owner = padded.index(maximum)
        trigger = maximum >= 1024 and maximum >= 4 * second
        parts = [(maximum * (s + 1) // 8) - (maximum * s // 8) for s in range(8)]
        short_then_segment = [((padded[s] if s != owner else 0) + parts[s]) for s in range(8)]
        blocks.append({
            "block": start // 8, "start_row": start, "valid_rows": len(valid),
            "lengths": valid, "max": maximum, "second": second,
            "max_positions": [start + s for s, length in enumerate(valid) if length == maximum],
            "owner_row": start + owner, "owner_y": owner, "trigger": trigger,
            "reject_reason": None if trigger else ("max<1024" if maximum < 1024 else "max<4*second"),
            "segments": parts if trigger else None,
            "logical_max_p_chain_before": maximum,
            "logical_short_then_segment_max_after": max(short_then_segment) if trigger else maximum,
        })
    max_length = max(lengths, default=0)
    triggers = [block for block in blocks if block["trigger"]]
    long_rows = [r for r, length in enumerate(lengths) if length >= 1024]
    split_rows = [block["owner_row"] for block in triggers]
    maximum_rows = [r for r, length in enumerate(lengths) if max_length and length == max_length]
    return {
        "file": str(path.relative_to(ROOT)), "sha256": hashlib.sha256(raw).hexdigest(),
        "row_ptr_sha256": hashlib.sha256(rp_raw).hexdigest(),
        "M": M, "K": K, "N": N, "nnz": nnz,
        "row_length_counts": dict(sorted(collections.Counter(lengths).items())),
        "row_lengths": lengths, "block_count": len(blocks),
        "trigger_block_count": len(triggers), "trigger_blocks": [b["block"] for b in triggers],
        "split_rows": split_rows, "split_nnz": sum(lengths[r] for r in split_rows),
        "split_nnz_fraction": sum(lengths[r] for r in split_rows) / nnz if nnz else 0,
        "rows_ge1024": long_rows, "rows_ge1024_not_split": sorted(set(long_rows) - set(split_rows)),
        "max_length": max_length, "global_max_rows": maximum_rows,
        "global_max_rows_split": sorted(set(maximum_rows) & set(split_rows)),
        "global_max_rows_not_split": sorted(set(maximum_rows) - set(split_rows)),
        "logical_max_p_chain_before": max((b["logical_max_p_chain_before"] for b in blocks), default=0),
        "logical_max_short_then_segment_after": max((b["logical_short_then_segment_max_after"] for b in blocks), default=0),
        "logical_sum_block_max_before": sum(b["logical_max_p_chain_before"] for b in blocks),
        "logical_sum_block_short_then_segment_after": sum(b["logical_short_then_segment_max_after"] for b in blocks),
        "blocks": blocks,
    }


paths = []
for panel in ("tuning", "diagnostics/tails", "diagnostics/wide"):
    paths.extend(sorted((ROOT / "data" / panel).glob("*.bin")))
result = {
    "scope": "CPU only; tuning + tails/wide diagnostics; no holdout reads",
    "predicate": "max>=1024 and max>=4*second, rows partitioned in physical groups of eight",
    "critical_chain_model": "source-level p-work proxy only; no latency/cache/occupancy inference",
    "cases": {path.stem: analyze(path) for path in paths},
}
OUTPUT.write_text(json.dumps(result, indent=2) + "\n")
keys = [f"tail512_multitier_s{seed}_n{N}" for seed in (1, 2) for N in (511, 512, 513)]
keys += ["mt10_n257_multitier", "mt16_n777_isolated"]
for key in keys:
    row = result["cases"][key]
    print(json.dumps({"case": key, **{k: row[k] for k in (
        "M", "N", "nnz", "row_length_counts", "trigger_block_count", "block_count",
        "trigger_blocks", "split_rows", "max_length", "global_max_rows", "global_max_rows_not_split",
        "logical_max_p_chain_before", "logical_max_short_then_segment_after", "split_nnz_fraction")}}))
