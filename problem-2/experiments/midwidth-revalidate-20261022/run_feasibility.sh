#!/usr/bin/env bash
# Midwidth feasibility: current source with window vs same source without the window.
# Reads official code and R5 cases; writes only to the new feasibility directory.
set -euo pipefail

BASE=/root/private_data/p2-midwidth-feasibility-20261022
OFF=/root/private_data/p2-workspace-20261008/reference/测试代码
LOCK=/root/private_data/p2-workspace-20261008/.p2-test.lock
CASES=(wmh01_n260_mixed wmh11_n384_longtail wmh19_n508_mixed \
       wmh23_n40_uniform wmh24_n127_mixed et_dt03_n256_dense_sorted)

mkdir -p "$BASE/results"
exec > >(tee -a "$BASE/feasibility.log") 2>&1
trap 'sync 2>/dev/null || true' EXIT

echo "P2_MIDWIDTH_FEASIBILITY_START $(date -u +%FT%TZ)"
echo "BASE=$BASE"
echo "HOST=$(hostname)"

check_sha() {
    local file=$1 expected=$2 actual
    actual=$(sha256sum "$file" | awk '{print $1}')
    [[ "$actual" == "$expected" ]] || {
        echo "ERROR: SHA mismatch $file"; echo "  actual=$actual"; echo "  expect=$expected"; exit 1;
    }
    echo "SHA_OK $(basename "$file") $actual"
}
check_sha "$BASE/sources/candidate.hip" 2fe7a85ae88b85499b0e877dc63907af5b1491e169f11d9f17986de6fad697bd
check_sha "$BASE/sources/control.hip" 1a4923d6f8c9d815860239c49220e7ddc2b9fb5d026c550492bd2fd60e01f7ff
for f in "${CASES[@]}"; do
    [[ -f "$BASE/cases/$f.bin" ]] || { echo "ERROR: missing case $f"; exit 1; }
done

echo "=== build candidate/control"
for v in candidate control; do
    mkdir -p "$BASE/$v"
    cp "$OFF/CMakeLists.txt" "$OFF/ns_spmm.h" "$OFF/test_spmm.hip" "$BASE/$v/"
    cp "$BASE/sources/$v.hip" "$BASE/$v/solution_template.hip"
    cmake -S "$BASE/$v" -B "$BASE/$v/build" > "$BASE/$v/build.log" 2>&1
    cmake --build "$BASE/$v/build" -j2 >> "$BASE/$v/build.log" 2>&1
    [[ -x "$BASE/$v/build/test_spmm" ]] || { echo "ERROR: build failed $v"; tail -60 "$BASE/$v/build.log"; exit 1; }
    echo "BUILD_OK $v"
done

exec 9>"$LOCK"
if ! flock -w 3600 9; then
    echo "ERROR: could not acquire GPU lock" >&2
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
for i in $(seq 1 30); do idle_check && break; echo "GPU_BUSY $i/30"; sleep 10; done
idle_check || { echo "ERROR: GPU busy"; exit 1; }
rocm-smi --showuse --showmeminfo vram --showclocks > "$BASE/results/smi-before.txt" 2>&1 || true

echo "=== correctness"
for case in "${CASES[@]}"; do
    for v in candidate control; do
        set +e
        "$BASE/$v/build/test_spmm" --correctness-only "$BASE/cases/$case.bin" \
            > "$BASE/results/$case.$v.correct.log" 2>&1
        rc=$?
        set -e
        echo "CORRECTNESS $case $v rc=$rc"
        [[ $rc -eq 0 ]] || { echo "ERROR: correctness failed $case $v"; tail -40 "$BASE/results/$case.$v.correct.log"; exit 1; }
        grep -q "正确性: PASS" "$BASE/results/$case.$v.correct.log" || { echo "ERROR: no PASS marker $case $v"; tail -40 "$BASE/results/$case.$v.correct.log"; exit 1; }
    done
done

echo "=== paired benches (C K C K C K, 200 iters)"
for case in "${CASES[@]}"; do
    i=0
    for v in candidate control candidate control candidate control; do
        i=$((i + 1))
        "$BASE/$v/build/test_spmm" --bench "$BASE/cases/$case.bin" --iters 200 \
            > "$BASE/results/$case.$i.$v.log" 2>&1
        echo "BENCH $case $i $v"
    done
done

python3 - "$BASE" "${CASES[@]}" <<'PY'
import json, re, statistics, sys
from pathlib import Path
base = Path(sys.argv[1])
cases = sys.argv[2:]
out = {"cases": {}, "note": "feasibility only: 3 alternating pairs, 200 iters, not the full R5 protocol"}
for case in cases:
    vals = {"candidate": [], "control": []}
    seq = ["candidate", "control", "candidate", "control", "candidate", "control"]
    for i, v in enumerate(seq, 1):
        log = (base / f"results/{case}.{i}.{v}.log").read_text(errors="replace")
        m = re.search(r"ns_spmm=([0-9.]+) ms", log)
        assert m, (case, i, v, log[-500:])
        vals[v].append(float(m.group(1)))
    pairs = list(zip(vals["candidate"], vals["control"]))
    ratios = [k / c for c, k in pairs]  # control/candidate; >1 means candidate faster
    out["cases"][case] = {
        "candidate_ms": vals["candidate"],
        "control_ms": vals["control"],
        "ratios_control_over_candidate": ratios,
        "median_ratio": statistics.median(ratios),
    }
(base / "results/summary.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n")
print("CASE".ljust(32), "median control/candidate", "ratios")
for case, row in out["cases"].items():
    print(case.ljust(32), f"{row['median_ratio']:.6f}", [round(x, 6) for x in row["ratios_control_over_candidate"]])
PY

rocm-smi --showuse --showmeminfo vram --showclocks > "$BASE/results/smi-after.txt" 2>&1 || true
echo "P2_MIDWIDTH_FEASIBILITY_DONE $(date -u +%FT%TZ)"
