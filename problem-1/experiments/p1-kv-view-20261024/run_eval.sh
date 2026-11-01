#!/usr/bin/env bash
# P1-1 KV Cache Zero-Copy View & Prefill Host Buffer Automated Evaluation Harness
# Evaluates candidate (KV-View) vs baseline control (2b5836cd...) on DCU
set -euo pipefail

BASE=/root/private_data/p1-kv-view-20261024
AUDIT=/root/private_data/p1-update-audit-20261016-v1
LOCK=/root/private_data/p2-workspace-20261008/.p2-test.lock

echo "=== [1/5] Environment & Pre-flight SHA Check ==="
echo "DATE_UTC=$(date -u +%FT%TZ)"
echo "HOST=$(hostname)"
echo "BASE=$BASE"

mkdir -p "$BASE/logs" "$BASE/results" "$BASE/runs"
exec > >(tee -a "$BASE/eval.log") 2>&1
trap 'sync 2>/dev/null || true' EXIT

# Verify candidate SHA
NATIVE_SHA=$(sha256sum "$BASE/candidate/native_027.py" | awk '{print $1}')
echo "NATIVE_027_SHA: $NATIVE_SHA"
grep -q "FROZEN_SHA = '$NATIVE_SHA'" "$BASE/candidate/candidate_support.py" || {
    echo "ERROR: FROZEN_SHA in candidate_support.py does not match native_027.py SHA ($NATIVE_SHA)!"
    exit 1
}
echo "FROZEN_SHA_MATCHED_OK"

# Clean environment variables
for key in TOKEN_SEMANTICS MAX_BATCH_SIZE MAX_BATCH_TOKENS BATCH_REPLAY \
           BATCH_REPLAY_RTOL BATCH_REPLAY_LOG PREFIX_GRAPH PREFIX_GRAPH_LANES \
           PREFIX_GRAPH_CAPACITY PREFIX_CLEAR_KV PREFIX_PREFILL_GRAPH; do
    unset "$key" 2>/dev/null || true
done
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PYTHONUNBUFFERED=1

# Acquire GPU lock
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

echo "=== [2/5] Setup Isolated Candidate and Control Packages ==="
[[ -d "$AUDIT/models" ]] || { echo "ERROR: $AUDIT/models missing"; exit 1; }
[[ -d "$AUDIT/data" ]] || { echo "ERROR: $AUDIT/data missing"; exit 1; }
[[ -d "$AUDIT/eval" ]] || { echo "ERROR: $AUDIT/eval missing"; exit 1; }
[[ -d "$AUDIT/baseline" ]] || { echo "ERROR: $AUDIT/baseline missing"; exit 1; }

for pkg in candidate_pkg control_pkg; do
    mkdir -p "$BASE/$pkg/submission"
    ln -sfn "$AUDIT/models" "$BASE/$pkg/models"
    ln -sfn "$AUDIT/data" "$BASE/$pkg/data"
    ln -sfn "$AUDIT/eval" "$BASE/$pkg/eval"
    ln -sfn "$AUDIT/baseline" "$BASE/$pkg/baseline"
done

cp -a "$BASE/candidate/." "$BASE/candidate_pkg/submission/"
cp -a "$AUDIT/adapted/." "$BASE/control_pkg/submission/"

# Link for gate testing
ln -sfn "$BASE/candidate" "$BASE/adapted"
ln -sfn "$AUDIT/models" "$BASE/models"
ln -sfn "$AUDIT/data" "$BASE/data"
ln -sfn "$AUDIT/eval" "$BASE/eval"
ln -sfn "$AUDIT/baseline" "$BASE/baseline"
mkdir -p "$BASE/evidence"
cp "$AUDIT/gate_updated.py" "$BASE/gate_updated.py"

echo "=== [3/5] DCU 44-Gate Test on Candidate (Zero-Copy KV View) ==="
if [[ -f "$BASE/logs/gate_candidate.log" ]] && grep -q "ADAPTED_ALL_CORRECTNESS_GATES_PASS" "$BASE/logs/gate_candidate.log"; then
    echo "CANDIDATE_44_GATES_PASSED_OK (cached)"
else
    wait_idle
    python3 -u "$BASE/gate_updated.py" --mode adapted > "$BASE/logs/gate_candidate.log" 2>&1
    grep -q "ADAPTED_ALL_CORRECTNESS_GATES_PASS" "$BASE/logs/gate_candidate.log" || {
        echo "ERROR: 44-gate test failed on candidate!"
        tail -100 "$BASE/logs/gate_candidate.log"
        exit 1
    }
    echo "CANDIDATE_44_GATES_PASSED_OK"
fi

echo "=== [4/5] 3-Round Alternating Matched evaluate.py (Candidate vs Control) ==="
MODEL="models/Qwen2.5-1.5B-Instruct"

run_single_eval() {
    local label="$1"
    local pkg="$2"
    local out_json="$BASE/results/${label}.json"
    local log_file="$BASE/logs/${label}.log"
    echo "EVAL_START $label ($pkg) $(date -u +%FT%TZ)"
    wait_idle
    ( cd "$BASE/$pkg" && python3 -u eval/evaluate.py --submission submission \
        --model "$MODEL" --out "$out_json" ) > "$log_file" 2>&1
    
    python3 - "$out_json" "$label" <<'PY'
import json, sys
data = json.load(open(sys.argv[1]))
c, p = data['correctness'], data['performance']
assert c['matched'] == 10 and c['total'] == 10 and c['match_rate'] == 1.0, f"Match rate failed: {c}"
assert data.get('kv_cache_oom', False) is False, "KV cache OOM detected!"
print(f"VERIFIED {sys.argv[2]}: 10/10 PASS, TTFT={p['ttft_ms']:.2f}ms, TPOT={p['tpot_ms']:.2f}ms, Prefill={p['prefill_tokens_per_sec']:.2f} tok/s, Decode={p['decode_tokens_per_sec']:.2f} tok/s")
PY
}

run_single_eval "candidate_1" "candidate_pkg"
run_single_eval "control_1"   "control_pkg"
run_single_eval "control_2"   "control_pkg"
run_single_eval "candidate_2" "candidate_pkg"
run_single_eval "candidate_3" "candidate_pkg"
run_single_eval "control_3"   "control_pkg"

echo "=== [5/5] Analyze Matched Pairs Performance & Summary ==="
python3 - "$BASE" <<'PY'
import json, statistics, sys
from pathlib import Path

base = Path(sys.argv[1])
metrics = ['ttft_ms', 'tpot_ms', 'prefill_tokens_per_sec', 'decode_tokens_per_sec']
cand_res = {m: [] for m in metrics}
ctrl_res = {m: [] for m in metrics}

for i in (1, 2, 3):
    cand_data = json.load(open(base / f"results/candidate_{i}.json"))['performance']
    ctrl_data = json.load(open(base / f"results/control_{i}.json"))['performance']
    for m in metrics:
        cand_res[m].append(cand_data[m])
        ctrl_res[m].append(ctrl_data[m])

cand_med = {m: statistics.median(cand_res[m]) for m in metrics}
ctrl_med = {m: statistics.median(ctrl_res[m]) for m in metrics}

# Speedup / improvement ratios
# TTFT & TPOT: lower is better -> ctrl / cand
# Prefill & Decode tokens/s: higher is better -> cand / ctrl
ttft_ratio = ctrl_med['ttft_ms'] / cand_med['ttft_ms']
tpot_ratio = ctrl_med['tpot_ms'] / cand_med['tpot_ms']
pref_ratio = cand_med['prefill_tokens_per_sec'] / ctrl_med['prefill_tokens_per_sec']
deco_ratio = cand_med['decode_tokens_per_sec'] / ctrl_med['decode_tokens_per_sec']

print("=" * 80)
print(f"{'METRIC':<28} {'CONTROL (median)':<18} {'CANDIDATE (median)':<18} {'RATIO / SPEEDUP':<16}")
print("-" * 80)
print(f"{'TTFT (ms)':<28} {ctrl_med['ttft_ms']:<18.2f} {cand_med['ttft_ms']:<18.2f} {ttft_ratio:<16.4f}x")
print(f"{'TPOT (ms)':<28} {ctrl_med['tpot_ms']:<18.2f} {cand_med['tpot_ms']:<18.2f} {tpot_ratio:<16.4f}x")
print(f"{'Prefill (tokens/s)':<28} {ctrl_med['prefill_tokens_per_sec']:<18.2f} {cand_med['prefill_tokens_per_sec']:<18.2f} {pref_ratio:<16.4f}x")
print(f"{'Decode (tokens/s)':<28} {ctrl_med['decode_tokens_per_sec']:<18.2f} {cand_med['decode_tokens_per_sec']:<18.2f} {deco_ratio:<16.4f}x")
print("=" * 80)

summary = {
    'control_median': ctrl_med,
    'candidate_median': cand_med,
    'speedup': {
        'ttft': ttft_ratio,
        'tpot': tpot_ratio,
        'prefill': pref_ratio,
        'decode': deco_ratio
    }
}
open(base / "results/matched_summary.json", "w").write(json.dumps(summary, indent=2))
print("P1_EVALUATION_SUCCESS")
PY

echo "P1_EVAL_ALL_COMPLETE $(date -u +%FT%TZ)"
