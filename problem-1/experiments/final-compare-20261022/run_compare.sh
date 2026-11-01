#!/usr/bin/env bash
# P1 legacy vs standard, final comparison, isolated from production.
# Runs on the DCU container; holds the shared P2 lock for the whole run.
set -euo pipefail

BASE=/root/private_data/p1-compare-20261022/run
LEGACY_SRC=/root/private_data/p1-accepted-20261011-rope-69218711/submission
LEGACY_PKG=/root/private_data/p1-final-validation-20261011-v2
STD_SRC=/root/private_data/p1-update-audit-20261016-v1/adapted
STD_PKG=/root/private_data/p1-update-audit-20261016-v1
MODEL_PARENT="/root/private_data/第一题/(小)第一题/code/models"
MODEL="$MODEL_PARENT/Qwen2.5-1.5B-Instruct"
LOCK=/root/private_data/p2-workspace-20261008/.p2-test.lock

if [[ -e "$BASE" ]]; then
    echo "ERROR: $BASE already exists; refusing to overwrite" >&2
    exit 1
fi
mkdir -p "$BASE/legacy" "$BASE/standard" "$BASE/runs"
exec > >(tee -a "$BASE/compare.log") 2>&1
trap 'sync 2>/dev/null || true' EXIT

echo "P1_COMPARE_START $(date -u +%FT%TZ)"
echo "BASE=$BASE"
echo "HOST=$(hostname)"
echo "MODEL=$MODEL"
[[ -f "$MODEL/config.json" ]] || { echo "ERROR: model config missing"; exit 1; }

# ---------------------------------------------------------------- isolation
mkdir -p "$BASE/legacy/submission" "$BASE/standard/submission"
ln -s "$MODEL_PARENT" "$BASE/legacy/models"
ln -s "$MODEL_PARENT" "$BASE/standard/models"
cp -a "$LEGACY_PKG/eval" "$BASE/legacy/eval"
cp -a "$LEGACY_PKG/data" "$BASE/legacy/data"
cp -a "$LEGACY_PKG/baseline" "$BASE/legacy/baseline"
cp -a "$LEGACY_SRC/." "$BASE/legacy/submission/"
cp -a "$STD_PKG/eval" "$BASE/standard/eval"
cp -a "$STD_PKG/data" "$BASE/standard/data"
cp -a "$STD_PKG/baseline" "$BASE/standard/baseline"
cp -a "$STD_SRC/." "$BASE/standard/submission/"
find "$BASE" -type d -name __pycache__ -prune -exec rm -rf {} + 2>/dev/null || true

# ---------------------------------------------------------------- identities
check_sha() {
    local file=$1 expected=$2 actual
    actual=$(sha256sum "$file" | awk '{print $1}')
    [[ "$actual" == "$expected" ]] || {
        echo "ERROR: SHA mismatch $file"; echo "  actual=$actual"; echo "  expect=$expected"; exit 1;
    }
    echo "SHA_OK $(basename "$file") $actual"
}
check_sha "$BASE/legacy/submission/submission.py" 6921871189594600b66753d8d6c0704c182ff5c50c9374b191254cb8ff305a00
check_sha "$BASE/legacy/submission/native_027.py" 027d859684cdba2de8f8987db06493953cae4fc1391c66162eb44879d0788369
check_sha "$BASE/legacy/submission/candidate_support.py" ef6f661dd107d72f28fbc3fe345acc8a154577026e50c019374e105519fbdf17
check_sha "$BASE/legacy/eval/evaluate.py" 86079230af8203c0fcc31023f4df9f292c3aa3a273d6ca8403ea0847a06c5298
check_sha "$BASE/legacy/data/dataset_A_reference.json" 07a3eab380ee4f31ac9ea7e4acc10b29f7bb552fe9da71950ee83c4fba535088
check_sha "$BASE/standard/submission/submission.py" 6921871189594600b66753d8d6c0704c182ff5c50c9374b191254cb8ff305a00
check_sha "$BASE/standard/submission/native_027.py" 2b5836cdca6cce370b1df0fe6bb440f927d80fac94e060eb08cd0b6bf4f62483
check_sha "$BASE/standard/submission/candidate_support.py" 41832356328ec8d0b9313e74eafeb5a7643f68cdd0e524c8b5382d945fefba37
check_sha "$BASE/standard/eval/evaluate.py" e9c68a178f77965a6065513f9805fb31d14172f1186295cbfec45668cee7d695
check_sha "$BASE/standard/data/dataset_A_reference.json" 56a0a5c96551101edda47d62e100234357f045b68116a891468371a7916a9844

( cd "$BASE" && find legacy standard -type f -print0 | sort -z | xargs -0 sha256sum ) > "$BASE/SHA256SUMS"
cat > "$BASE/protocol.json" <<'JSON'
{
  "purpose": "P1 legacy 69218711 vs standard candidate, isolated final comparison",
  "production_untouched": true,
  "sequence": ["legacy-1", "standard-1", "standard-2", "legacy-2", "legacy-3", "standard-3"],
  "gates": ["gate_updated.py --mode adapted", "gate_updated.py --mode frozen-legacy"],
  "legacy_package": "old evaluator 86079230 + schema1 reference 07a3eab3",
  "standard_package": "updated evaluator e9c68a17 + schema2 reference 56a0a5c9",
  "shared_lock": "/root/private_data/p2-workspace-20261008/.p2-test.lock",
  "note": "TPOT denominator and first-token semantics differ between packages; absolute metrics are descriptive, not a cross-package official score."
}
JSON

# ---------------------------------------------------------------- environment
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

# ---------------------------------------------------------------- GPU lock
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
record_smi() {
    rocm-smi --showuse --showmeminfo vram --showclocks > "$1" 2>&1 || true
}

# ---------------------------------------------------------------- gates
run_gate() {
    local mode=$1 out="$BASE/runs/gate-$mode.json" log="$BASE/runs/gate-$mode.log" rc
    echo "GATE_START $mode $(date -u +%FT%TZ)"
    wait_idle || { echo "GATE_IDLE_FAIL $mode"; return 1; }
    record_smi "$BASE/runs/gate-$mode-smi-before.txt"
    set +e
    ( cd "$STD_PKG" && python3 -u gate_updated.py --mode "$mode" --model "$MODEL" --out "$out" ) > "$log" 2>&1
    rc=$?
    set -e
    echo "$rc" > "$BASE/runs/gate-$mode.exit"
    record_smi "$BASE/runs/gate-$mode-smi-after.txt"
    echo "GATE_END $mode rc=$rc $(date -u +%FT%TZ)"
    if [[ $rc -ne 0 ]]; then
        echo "GATE_FAILED $mode"; tail -80 "$log"; return 1
    fi
    python3 - "$out" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
print("GATE_JSON", d.get("mode"), d.get("status"), "checks", len(d.get("checks", [])),
      "A", d.get("A_correctness"), "runner_closed", d.get("runner_closed"))
PY
}

# ---------------------------------------------------------------- evaluations
run_eval() {
    local label=$1 pkg=$2 dir="$BASE/runs/$1" rc
    mkdir -p "$dir"
    echo "EVAL_START $label $(date -u +%FT%TZ)"
    wait_idle || { echo "EVAL_IDLE_FAIL $label"; return 1; }
    record_smi "$dir/smi-before.txt"
    set +e
    ( cd "$BASE/$pkg" && python3 -u eval/evaluate.py --submission submission \
        --model models/Qwen2.5-1.5B-Instruct --out "$dir/results.json" ) > "$dir/run.log" 2>&1
    rc=$?
    set -e
    echo "$rc" > "$dir/exit-code.txt"
    record_smi "$dir/smi-after.txt"
    echo "EVAL_END $label rc=$rc $(date -u +%FT%TZ)"
    if [[ $rc -ne 0 ]]; then
        echo "EVAL_FAILED $label"; tail -100 "$dir/run.log"; return 1
    fi
    python3 - "$dir/results.json" "$label" <<'PY'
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

echo "P1_COMPARE_PHASE gates $(date -u +%FT%TZ)"
run_gate adapted
run_gate frozen-legacy

echo "P1_COMPARE_PHASE evals $(date -u +%FT%TZ)"
run_eval legacy-1 legacy
run_eval standard-1 standard
run_eval standard-2 standard
run_eval legacy-2 legacy
run_eval legacy-3 legacy
run_eval standard-3 standard

echo "P1_COMPARE_DONE $(date -u +%FT%TZ)"
