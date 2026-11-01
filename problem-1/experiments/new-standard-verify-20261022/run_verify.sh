#!/usr/bin/env bash
# P1 new-standard verification: gate_updated --mode adapted + 3 full evaluator rounds.
# Isolated evidence directory; production package is only read.
set -euo pipefail

BASE=/root/private_data/p1-new-standard-20261022/evidence
PKG=/root/private_data/p1-update-audit-20261016-v1
MODEL="$PKG/models/Qwen2.5-1.5B-Instruct"
LOCK=/root/private_data/p2-workspace-20261008/.p2-test.lock

if [[ -e "$BASE" ]]; then
    echo "ERROR: $BASE already exists; refusing to overwrite" >&2
    exit 1
fi
mkdir -p "$BASE/runs"
exec > >(tee -a "$BASE/verify.log") 2>&1
trap 'sync 2>/dev/null || true' EXIT

echo "P1_NEW_STANDARD_START $(date -u +%FT%TZ)"
echo "BASE=$BASE"
echo "PKG=$PKG"
echo "HOST=$(hostname)"
[[ -f "$MODEL/config.json" ]] || { echo "ERROR: model config missing"; exit 1; }

check_sha() {
    local file=$1 expected=$2 actual
    actual=$(sha256sum "$file" | awk '{print $1}')
    [[ "$actual" == "$expected" ]] || {
        echo "ERROR: SHA mismatch $file"; echo "  actual=$actual"; echo "  expect=$expected"; exit 1;
    }
    echo "SHA_OK $(basename "$file") $actual"
}
check_sha "$PKG/adapted/submission.py" 6921871189594600b66753d8d6c0704c182ff5c50c9374b191254cb8ff305a00
check_sha "$PKG/adapted/native_027.py" 2b5836cdca6cce370b1df0fe6bb440f927d80fac94e060eb08cd0b6bf4f62483
check_sha "$PKG/adapted/candidate_support.py" 41832356328ec8d0b9313e74eafeb5a7643f68cdd0e524c8b5382d945fefba37
check_sha "$PKG/eval/evaluate.py" e9c68a178f77965a6065513f9805fb31d14172f1186295cbfec45668cee7d695
check_sha "$PKG/data/dataset_A_reference.json" 56a0a5c96551101edda47d62e100234357f045b68116a891468371a7916a9844
( cd "$PKG" && find adapted eval data -type f -print0 | sort -z | xargs -0 sha256sum ) > "$BASE/SHA256SUMS"
cat > "$BASE/protocol.json" <<'JSON'
{
  "purpose": "P1 RoPE new-standard final correctness verification",
  "scope": "official updated evaluator e9c68a17 + schema2 reference 56a0a5c9; adapted candidate 2b5836cd/41832356; production untouched",
  "gates": ["gate_updated.py --mode adapted"],
  "evaluations": ["round-1", "round-2", "round-3"],
  "shared_lock": "/root/private_data/p2-workspace-20261008/.p2-test.lock",
  "note": "No legacy runs; official final semantics are standard."
}
JSON

for key in TOKEN_SEMANTICS MAX_BATCH_SIZE MAX_BATCH_TOKENS BATCH_REPLAY BATCH_REPLAY_RTOL \
           BATCH_REPLAY_LOG PREFIX_GRAPH PREFIX_GRAPH_LANES PREFIX_GRAPH_CAPACITY \
           PREFIX_CLEAR_KV PREFIX_PREFILL_GRAPH; do
    unset "$key" 2>/dev/null || true
done
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PYTHONUNBUFFERED=1
{
    echo "DATE_UTC=$(date -u +%FT%TZ)"
    echo "HOST=$(hostname)"
    python3 - <<'PY'
import torch, transformers
print("torch", torch.__version__)
print("transformers", transformers.__version__)
print("hip", torch.version.hip)
print("device", torch.cuda.get_device_name(0) if torch.cuda.is_available() else "no-cuda")
PY
    rocm-smi --showproductname --showuse --showmeminfo vram --showclocks 2>&1 || true
} > "$BASE/environment.txt" 2>&1
cat "$BASE/environment.txt"

exec 9>"$LOCK"
if ! flock -w 7200 9; then
    echo "ERROR: could not acquire GPU lock within 7200s" >&2
    exit 1
fi
echo "LOCK_ACQUIRED $(date -u +%FT%TZ)"

read_smi() { rocm-smi --showuse --showmeminfo vram 2>/dev/null; }
idle_check() {
    local use mem
    use=$(read_smi | sed -n 's/.*DCU use (%):[[:space:]]*\([0-9.]*\).*/\1/p' | head -1)
    mem=$(read_smi | sed -n 's/.*vram Total Used Memory (MiB):[[:space:]]*\([0-9]*\).*/\1/p' | head -1)
    [[ -n "$use" && -n "$mem" ]] || return 1
    awk -v u="$use" -v m="$mem" 'BEGIN { exit !(u <= 5 && m <= 256) }'
}
wait_idle() {
    local i
    for i in $(seq 1 60); do
        if idle_check; then return 0; fi
        echo "GPU_BUSY wait=$i/60 $(date -u +%FT%TZ)"
        sleep 10
    done
    return 1
}
record_smi() { rocm-smi --showuse --showmeminfo vram --showclocks > "$1" 2>&1 || true; }

echo "P1_GATE_START $(date -u +%FT%TZ)"
wait_idle || { echo "GATE_IDLE_FAIL"; exit 1; }
record_smi "$BASE/gate-smi-before.txt"
set +e
( cd "$PKG" && python3 -u gate_updated.py --mode adapted --model "$MODEL" --out "$BASE/gate-adapted.json" ) > "$BASE/gate-adapted.log" 2>&1
rc=$?
set -e
echo "$rc" > "$BASE/gate-adapted.exit"
record_smi "$BASE/gate-smi-after.txt"
echo "P1_GATE_END rc=$rc $(date -u +%FT%TZ)"
if [[ $rc -ne 0 ]]; then echo "GATE_FAILED"; tail -100 "$BASE/gate-adapted.log"; exit 1; fi
python3 - "$BASE/gate-adapted.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
print("GATE_JSON", d.get("mode"), d.get("status"), "checks", len(d.get("checks", [])),
      "A", d.get("A_correctness"), "runner_closed", d.get("runner_closed"),
      "sources_unchanged", d.get("sources_data_reference_unchanged"), flush=True)
assert d.get("status") == "ADAPTED_ALL_CORRECTNESS_GATES_PASS", d.get("status")
assert d.get("runner_closed") is True, d.get("runner_closed")
assert d.get("sources_data_reference_unchanged") is True, d.get("sources_data_reference_unchanged")
PY

run_eval() {
    local n=$1 dir="$BASE/runs/round-$1" rc
    mkdir -p "$dir"
    echo "P1_EVAL_START round-$n $(date -u +%FT%TZ)"
    wait_idle || { echo "EVAL_IDLE_FAIL round-$n"; exit 1; }
    record_smi "$dir/smi-before.txt"
    set +e
    ( cd "$PKG" && python3 -u eval/evaluate.py --submission adapted --model "$MODEL" \
        --out "$dir/results.json" ) > "$dir/run.log" 2>&1
    rc=$?
    set -e
    echo "$rc" > "$dir/exit-code.txt"
    record_smi "$dir/smi-after.txt"
    echo "P1_EVAL_END round-$n rc=$rc $(date -u +%FT%TZ)"
    if [[ $rc -ne 0 ]]; then echo "EVAL_FAILED round-$n"; tail -100 "$dir/run.log"; exit 1; fi
    python3 - "$dir/results.json" "round-$n" <<'PY'
import json, math, sys
r = json.load(open(sys.argv[1]))
c, p = r["correctness"], r["performance"]
assert c["matched"] == 10 and c["total"] == 10 and c["match_rate"] == 1.0, c
assert r["kv_cache_oom"] is False, r
assert p["batch_size"] == 10, p
for key in ("ttft_ms", "tpot_ms", "prefill_tokens_per_sec", "decode_tokens_per_sec"):
    assert isinstance(p[key], (int, float)) and math.isfinite(p[key]) and p[key] > 0, (key, p[key])
print("EVAL_VALID", sys.argv[2], "A=10/10", "batch=10",
      "ttft_ms=%.6f" % p["ttft_ms"], "tpot_ms=%.6f" % p["tpot_ms"],
      "prefill=%.6f" % p["prefill_tokens_per_sec"],
      "decode=%.6f" % p["decode_tokens_per_sec"], flush=True)
PY
}

run_eval 1
run_eval 2
run_eval 3

python3 - "$BASE" <<'PY'
import json, statistics, sys
from pathlib import Path
base = Path(sys.argv[1])
keys = ("ttft_ms", "tpot_ms", "prefill_tokens_per_sec", "decode_tokens_per_sec")
rows = []
for n in (1, 2, 3):
    r = json.loads((base / f"runs/round-{n}/results.json").read_text())
    rows.append(r["performance"])
summary = {"rounds": rows, "medians": {}, "ranges": {}}
for k in keys:
    vals = [float(r[k]) for r in rows]
    summary["medians"][k] = statistics.median(vals)
    summary["ranges"][k] = {"min": min(vals), "max": max(vals),
                            "range_over_median_pct": (max(vals) - min(vals)) / statistics.median(vals) * 100}
(base / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
print("P1_NEW_STANDARD_MEDIANS", json.dumps(summary["medians"], ensure_ascii=False))
print("P1_NEW_STANDARD_RANGES", json.dumps(summary["ranges"], ensure_ascii=False))
PY

echo "P1_NEW_STANDARD_DONE $(date -u +%FT%TZ)"
