#!/usr/bin/env bash
# P2 Wave64 Round 3 (P2-R3-Opt-1 strided dual4/quad4 + P2-R3-Opt-2 compact vector4 fallback + P2-R3-Opt-3 VGPR tail loop cleanup) Automated Evaluation Harness
# Evaluates candidate.hip vs control.hip (2fe7a85...) on DCU
set -euo pipefail

BASE=/root/private_data/p2-round3-20261024
cd "$BASE"
WS=/root/private_data/p2-workspace-20261008
OFF="$WS/reference/测试代码"
DATA="$WS/reference/数据集"
R5="$WS/experiments/midwidth-window-round-20261017"
CASES_DIR=/root/private_data/p2-midwidth-feasibility-20261022/cases_full
STAGE3="$WS/experiments/aligned-heavy-round-20261016-1830/validation/stage3_validate.hip"
LOCK="$WS/.p2-test.lock"

echo "=== [1/6] Environment & SHA Pre-flight Check ==="
echo "DATE_UTC=$(date -u +%FT%TZ)"
echo "HOST=$(hostname)"
echo "BASE=$BASE"

check_sha() {
    local file=$1 expected=$2 actual
    actual=$(sha256sum "$file" | awk '{print $1}')
    [[ "$actual" == "$expected" ]] || {
        echo "ERROR: SHA mismatch $file"; echo "  actual=$actual"; echo "  expect=$expected"; exit 1;
    }
    echo "SHA_OK $(basename "$file") $actual"
}

mkdir -p "$BASE/sources" "$BASE/official" "$BASE/stage3" "$BASE/matched" "$BASE/results"
exec > >(tee -a "$BASE/eval.log") 2>&1
trap 'sync 2>/dev/null || true' EXIT

check_sha "$BASE/sources/control.hip" 2fe7a85ae88b85499b0e877dc63907af5b1491e169f11d9f17986de6fad697bd
check_sha "$BASE/sources/candidate.hip" 6ce3bd5981299b1e14712bf65c375b7fcd69d626c5cccb4889d6a0dec6d2adcd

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

echo "=== [2/6] Official Public Test (18/18 Correctness + 6 Static Benchmarks) ==="
wait_idle
cp -a "$OFF/." "$BASE/official/测试代码/"
cp "$BASE/sources/candidate.hip" "$BASE/official/测试代码/solution_template.hip"
[[ -e "$BASE/official/数据集" ]] || ln -s "$DATA" "$BASE/official/数据集"

( cd "$BASE/official/测试代码" && BENCH_ITERS=50 BUILD_DIR="$BASE/official/build" bash run_all.sh ) > "$BASE/official/run_all.log" 2>&1
grep -q "ALL PUBLIC TESTS PASSED" "$BASE/official/run_all.log" || {
    echo "ERROR: Official test did not pass!"
    tail -100 "$BASE/official/run_all.log"
    exit 1
}
echo "OFFICIAL_ALL_PUBLIC_TESTS_PASSED"

echo "=== [3/6] Stage3 Stress Validation (370 Comprehensive Items) ==="
wait_idle
cp "$OFF/ns_spmm.h" "$BASE/stage3/ns_spmm.h"
cp "$BASE/sources/candidate.hip" "$BASE/stage3/solution_template.hip"
cp "$STAGE3" "$BASE/stage3/stage3_validate.hip"

( cd "$BASE/stage3" && hipcc -O3 -std=c++17 --offload-arch=gfx906 -I. solution_template.hip stage3_validate.hip -o validator ) > "$BASE/stage3/compile.log" 2>&1
( cd "$BASE/stage3" && ./validator ) > "$BASE/stage3/run.log" 2>&1
grep -q "VALIDATION_PASS" "$BASE/stage3/run.log" || {
    echo "ERROR: Stage3 validation failed!"
    tail -100 "$BASE/stage3/run.log"
    exit 1
}
STAGE3_PASS_COUNT=$(grep -c '^PASS ' "$BASE/stage3/run.log" || true)
echo "STAGE3_VALIDATION_PASS count=$STAGE3_PASS_COUNT"

echo "=== [4/6] Build R5 Matched Benchmark for candidate & control ==="
for v in candidate control; do
    mkdir -p "$BASE/matched/$v/src"
    cp "$OFF/ns_spmm.h" "$OFF/test_spmm.hip" "$BASE/matched/$v/src/"
    cp "$BASE/sources/$v.hip" "$BASE/matched/$v/src/solution_template.hip"
    cp "$R5/validation/matched_bench.hip" "$BASE/matched/$v/src/"
    sed 's/test_spmm/matched_bench/g' "$OFF/CMakeLists.txt" > "$BASE/matched/$v/src/CMakeLists.txt"
    (
        cd "$BASE/matched/$v"
        cmake -S src -B build > build.log 2>&1
        cmake --build build -j2 >> build.log 2>&1
    )
    [[ -x "$BASE/matched/$v/build/matched_bench" ]] || {
        echo "ERROR: matched build failed for $v"
        tail -80 "$BASE/matched/$v/build.log"
        exit 1
    }
    echo "MATCHED_BUILD_OK $v"
done

echo "=== [5/6] Run Matched Pairs on Target Cases ==="
python3 - "$BASE" "$CASES_DIR" <<'PY'
import subprocess, re, json, sys
from pathlib import Path

base = Path(sys.argv[1])
cases_dir = Path(sys.argv[2])
cand = base / "matched/candidate/build/matched_bench"
ctrl = base / "matched/control/build/matched_bench"

cases = [
    ("wmh20_n260_uniform.bin", cases_dir / "wmh20_n260_uniform.bin"),
    ("wmh21_n320_uniform.bin", cases_dir / "wmh21_n320_uniform.bin"),
    ("wmh22_n384_longtail.bin", cases_dir / "wmh22_n384_longtail.bin"),
    ("misaligned_250x130x40_d30.bin", Path("/root/private_data/p2-workspace-20261008/reference/数据集/misaligned_250x130x40_d30.bin")),
    ("longtail_1024x1024x256_d5.bin", Path("/root/private_data/p2-workspace-20261008/reference/数据集/longtail_1024x1024x256_d5.bin")),
    ("block_1024x1024x256_d25.bin", Path("/root/private_data/p2-workspace-20261008/reference/数据集/block_1024x1024x256_d25.bin")),
    ("uniform_1024x1024x256_d50.bin", Path("/root/private_data/p2-workspace-20261008/reference/数据集/uniform_1024x1024x256_d50.bin"))
]

def run_bench(bin_path, path):
    out = subprocess.check_output([str(bin_path), "200", str(path)], text=True)
    m = re.search(r"PRECISION\s+(\{.*?\})", out)
    if m:
        return float(json.loads(m.group(1))["candidate_ms"])
    return None

header = "%-32s %-14s %-14s %-10s" % ("CASE", "CONTROL (ms)", "CANDIDATE (ms)", "SPEEDUP")
print("=" * len(header))
print(header)
print("-" * len(header))

summary = {"cases": {}}
speedups = []
for name, path in cases:
    if not path.is_file():
        print(f"Skipping missing case: {path}")
        continue
    cand_times = []
    ctrl_times = []
    # 6 rounds of AB/BA alternating paired measurement (200 iters per run)
    for r in range(6):
        if r % 2 == 0:
            t_cand = run_bench(cand, path)
            t_ctrl = run_bench(ctrl, path)
        else:
            t_ctrl = run_bench(ctrl, path)
            t_cand = run_bench(cand, path)
        if t_cand and t_ctrl:
            cand_times.append(t_cand)
            ctrl_times.append(t_ctrl)
    med_ctrl = sorted(ctrl_times)[len(ctrl_times)//2]
    med_cand = sorted(cand_times)[len(cand_times)//2]
    speedup = med_ctrl / med_cand if med_cand > 0 else 0
    speedups.append(speedup)
    row = "%-32s %-14.4f %-14.4f %-10.3fx" % (name, med_ctrl, med_cand, speedup)
    print(row)
    summary["cases"][name] = {
        "control_ms": med_ctrl,
        "candidate_ms": med_cand,
        "speedup": speedup
    }

import math
geomean = math.exp(sum(math.log(s) for s in speedups) / len(speedups)) if speedups else 1.0
summary["geometric_mean_speedup"] = geomean
print("-" * len(header))
print("%-32s %-14s %-14s %-10.3fx" % ("GEOMETRIC MEAN", "-", "-", geomean))
print("=" * len(header))
(base / "results/matched_summary.json").write_text(json.dumps(summary, indent=2))
print("P2_ROUND2_EVALUATION_SUCCESS")
PY

echo "P2_EVAL_ALL_COMPLETE $(date -u +%FT%TZ)"
