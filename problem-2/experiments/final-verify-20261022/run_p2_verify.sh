#!/usr/bin/env bash
# P2 final verification: 3x official public run_all.sh + Stage3 full suite.
# Reads the frozen workspace, writes only to a new directory.
set -euo pipefail

BASE=/root/private_data/p2-final-verify-20261022
WS=/root/private_data/p2-workspace-20261008
SRC="$WS/source-snapshots/2fe7a85ae88b85499b0e877dc63907af5b1491e169f11d9f17986de6fad697bd/solution_template.hip"
OFF="$WS/reference/测试代码"
DATA="$WS/reference/数据集"
STAGE3="$WS/experiments/aligned-heavy-round-20261016-1830/validation/stage3_validate.hip"
LOCK="$WS/.p2-test.lock"

if [[ -e "$BASE" ]]; then
    echo "ERROR: $BASE already exists; refusing to overwrite" >&2
    exit 1
fi
mkdir -p "$BASE/official/测试代码" "$BASE/stage3"
exec > >(tee -a "$BASE/verify.log") 2>&1
trap 'sync 2>/dev/null || true' EXIT

echo "P2_FINAL_VERIFY_START $(date -u +%FT%TZ)"
echo "BASE=$BASE"
echo "HOST=$(hostname)"
[[ -f "$SRC" ]] || { echo "ERROR: source missing"; exit 1; }
[[ -d "$OFF" ]] || { echo "ERROR: official code missing"; exit 1; }
[[ -d "$DATA" ]] || { echo "ERROR: data missing"; exit 1; }
[[ -f "$STAGE3" ]] || { echo "ERROR: stage3 validator missing"; exit 1; }

check_sha() {
    local file=$1 expected=$2 actual
    actual=$(sha256sum "$file" | awk '{print $1}')
    [[ "$actual" == "$expected" ]] || {
        echo "ERROR: SHA mismatch $file"; echo "  actual=$actual"; echo "  expect=$expected"; exit 1;
    }
    echo "SHA_OK $(basename "$file") $actual"
}
check_sha "$SRC" 2fe7a85ae88b85499b0e877dc63907af5b1491e169f11d9f17986de6fad697bd
check_sha "$OFF/CMakeLists.txt" 16854971592e6722b1649be6b0289bb1d16dc45b116767b82a87d232ab62bd1a
check_sha "$OFF/ns_spmm.h" 4408483f08a7f928b860cf7d72c9126ba8e6646aa555944fb514d5774262e51d
check_sha "$OFF/test_spmm.hip" 55836285e19014db9b88190a81b72cb7b712f8646610637ec6b67e330d94c965
check_sha "$OFF/run_all.sh" 9f78e1efc05e670a8efa37a3eb37a6c899946dc23a06163fc9d3ee153bd51b7b

cp -a "$OFF/." "$BASE/official/测试代码/"
cp "$SRC" "$BASE/official/测试代码/solution_template.hip"
ln -s "$DATA" "$BASE/official/数据集"
find "$BASE/official/测试代码" -type d -name __pycache__ -prune -exec rm -rf {} + 2>/dev/null || true

for key in TOKEN_SEMANTICS MAX_BATCH_SIZE MAX_BATCH_TOKENS BATCH_REPLAY BATCH_REPLAY_RTOL \
           BATCH_REPLAY_LOG PREFIX_GRAPH PREFIX_GRAPH_LANES PREFIX_GRAPH_CAPACITY \
           PREFIX_CLEAR_KV PREFIX_PREFILL_GRAPH; do
    unset "$key" 2>/dev/null || true
done
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PYTHONUNBUFFERED=1
{
    echo "DATE_UTC=$(date -u +%FT%TZ)"
    echo "HOST=$(hostname)"
    hipcc --version | head -3
    cmake --version | head -1
    python3 - <<'PY'
import torch
print("torch", torch.__version__)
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

run_official() {
    local n=$1 log="$BASE/official/run-$1.log" build="$BASE/official/build-$1" rc
    echo "P2_OFFICIAL_START run-$n $(date -u +%FT%TZ)"
    wait_idle || { echo "OFFICIAL_IDLE_FAIL run-$n"; exit 1; }
    record_smi "$BASE/official/run-$n-smi-before.txt"
    set +e
    ( cd "$BASE/official/测试代码" && BENCH_ITERS=50 BUILD_DIR="$build" bash run_all.sh ) > "$log" 2>&1
    rc=$?
    set -e
    echo "$rc" > "$BASE/official/run-$n.exit"
    record_smi "$BASE/official/run-$n-smi-after.txt"
    echo "P2_OFFICIAL_END run-$n rc=$rc $(date -u +%FT%TZ)"
    if [[ $rc -ne 0 ]]; then echo "OFFICIAL_FAILED run-$n"; tail -120 "$log"; exit 1; fi
    grep -q "ALL PUBLIC TESTS PASSED" "$log" || { echo "OFFICIAL_MARKER_MISSING run-$n"; tail -80 "$log"; exit 1; }
    python3 - "$log" "$BASE/official/run-$n.json" <<'PY'
import json, re, sys
log = open(sys.argv[1], encoding="utf-8", errors="replace").read()
case = None
rows = []
for line in log.splitlines():
    m = re.match(r"----- (.+?) -----", line.strip())
    if m:
        case = m.group(1)
    m = re.search(r"ns_spmm=([\d.]+) ms\s+baseline=([\d.]+) ms\s+加速比=([\d.]+)x", line)
    if m and case:
        rows.append({"case": case, "ns_spmm_ms": float(m.group(1)),
                     "baseline_ms": float(m.group(2)), "speedup": float(m.group(3))})
passed = log.count("正确性: PASS")
out = {"all_public_passed": "ALL PUBLIC TESTS PASSED" in log,
       "correctness_pass_lines": passed, "benchmarks": rows}
json.dump(out, open(sys.argv[2], "w"), ensure_ascii=False, indent=2)
print("OFFICIAL_JSON", sys.argv[2], "pass_lines", passed, "benchmarks", len(rows))
assert len(rows) == 6, rows
print("OFFICIAL_BENCH", json.dumps(rows, ensure_ascii=False))
PY
}

run_stage3() {
    local dir="$BASE/stage3" rc
    echo "P2_STAGE3_START $(date -u +%FT%TZ)"
    wait_idle || { echo "STAGE3_IDLE_FAIL"; exit 1; }
    record_smi "$dir/smi-before.txt"
    cp "$OFF/ns_spmm.h" "$dir/ns_spmm.h"
    cp "$SRC" "$dir/solution_template.hip"
    cp "$STAGE3" "$dir/stage3_validate.hip"
    set +e
    ( cd "$dir" && hipcc -O3 -std=c++17 --offload-arch=gfx906 -I. solution_template.hip stage3_validate.hip -o validator ) > "$dir/compile.log" 2>&1
    rc=$?
    set -e
    echo "$rc" > "$dir/compile.exit"
    echo "P2_STAGE3_COMPILE rc=$rc $(date -u +%FT%TZ)"
    if [[ $rc -ne 0 ]]; then echo "STAGE3_COMPILE_FAILED"; tail -80 "$dir/compile.log"; exit 1; fi
    set +e
    ( cd "$dir" && ./validator ) > "$dir/run.log" 2>&1
    rc=$?
    set -e
    echo "$rc" > "$dir/run.exit"
    record_smi "$dir/smi-after.txt"
    echo "P2_STAGE3_END rc=$rc $(date -u +%FT%TZ)"
    if [[ $rc -ne 0 ]]; then echo "STAGE3_RUN_FAILED"; tail -120 "$dir/run.log"; exit 1; fi
    grep -q "VALIDATION_PASS" "$dir/run.log" || { echo "STAGE3_MARKER_MISSING"; tail -80 "$dir/run.log"; exit 1; }
    grep "VALIDATION_PASS" "$dir/run.log" | tail -1
    echo "STAGE3_PASS_LINES $(grep -c '^PASS ' "$dir/run.log" || true)"
}

run_official 1
run_official 2
run_official 3
run_stage3

python3 - "$BASE" <<'PY'
import json, sys
from pathlib import Path
base = Path(sys.argv[1])
runs = []
for n in (1, 2, 3):
    runs.append(json.loads((base / f"official/run-{n}.json").read_text()))
summary = {
    "official_runs": runs,
    "stage3": {
        "validation_pass": "VALIDATION_PASS" in (base / "stage3/run.log").read_text(errors="replace"),
        "run_exit": (base / "stage3/run.exit").read_text().strip(),
    },
}
(base / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
print("P2_SUMMARY", json.dumps(summary, ensure_ascii=False))
PY

echo "P2_FINAL_VERIFY_DONE $(date -u +%FT%TZ)"
