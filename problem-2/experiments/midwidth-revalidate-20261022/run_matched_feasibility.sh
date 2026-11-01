#!/usr/bin/env bash
# Midwidth feasibility, high-precision R5 matched_bench variant.
set -euo pipefail

BASE=/root/private_data/p2-midwidth-feasibility-20261022
OFF=/root/private_data/p2-workspace-20261008/reference/测试代码
R5=/root/private_data/p2-workspace-20261008/experiments/midwidth-window-round-20261017
LOCK=/root/private_data/p2-workspace-20261008/.p2-test.lock
CASES=(wmh01_n260_mixed wmh11_n384_longtail wmh19_n508_mixed \
       wmh23_n40_uniform wmh24_n127_mixed et_dt03_n256_dense_sorted)

exec > >(tee -a "$BASE/matched_feasibility.log") 2>&1
trap 'sync 2>/dev/null || true' EXIT
echo "P2_MIDWIDTH_MATCHED_FEASIBILITY_START $(date -u +%FT%TZ)"

for v in candidate control; do
    mkdir -p "$BASE/$v/matched-src"
    cp "$BASE/$v/solution_template.hip" "$BASE/$v/ns_spmm.h" "$BASE/$v/test_spmm.hip" "$BASE/$v/matched-src/"
    cp "$R5/validation/matched_bench.hip" "$BASE/$v/matched-src/"
    sed 's/test_spmm/matched_bench/g' "$BASE/$v/CMakeLists.txt" > "$BASE/$v/matched-src/CMakeLists.txt"
    cmake -S "$BASE/$v/matched-src" -B "$BASE/$v/matched-build" > "$BASE/$v/matched-build.log" 2>&1
    cmake --build "$BASE/$v/matched-build" -j2 >> "$BASE/$v/matched-build.log" 2>&1
    [[ -x "$BASE/$v/matched-build/matched_bench" ]] || { echo "ERROR: matched build failed $v"; tail -80 "$BASE/$v/matched-build.log"; exit 1; }
    echo "MATCHED_BUILD_OK $v"
done

exec 9>"$LOCK"
if ! flock -w 3600 9; then echo "ERROR: lock timeout" >&2; exit 1; fi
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

for case in "${CASES[@]}"; do
    i=0
    for v in candidate control candidate control candidate control; do
        i=$((i + 1))
        "$BASE/$v/matched-build/matched_bench" 200 "$BASE/cases/$case.bin" \
            > "$BASE/results/matched.$case.$i.$v.log" 2>&1
        echo "MATCHED_BENCH $case $i $v"
    done
done

python3 - "$BASE" "${CASES[@]}" <<'PY'
import json, re, statistics, sys
from pathlib import Path
base = Path(sys.argv[1])
cases = sys.argv[2:]
out = {"cases": {}, "note": "high-precision feasibility: 3 alternating pairs, 200 iters"}
for case in cases:
    vals = {"candidate": [], "control": []}
    for i, v in enumerate(["candidate", "control", "candidate", "control", "candidate", "control"], 1):
        log = (base / f"results/matched.{case}.{i}.{v}.log").read_text(errors="replace")
        m = re.search(r"PRECISION (\{.*?\})", log)
        assert m, (case, i, v, log[-800:])
        data = json.loads(m.group(1))
        assert data.get("pass") is True, (case, i, v, data)
        vals[v].append(float(data["candidate_ms"]))
    pairs = list(zip(vals["candidate"], vals["control"]))
    ratios = [k / c for c, k in pairs]
    out["cases"][case] = {"candidate_ms": vals["candidate"], "control_ms": vals["control"],
                          "ratios_control_over_candidate": ratios,
                          "median_ratio": statistics.median(ratios)}
(base / "results/matched_summary.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n")
print("CASE".ljust(32), "median control/candidate", "ratios")
for case, row in out["cases"].items():
    print(case.ljust(32), f"{row['median_ratio']:.6f}", [round(x, 6) for x in row["ratios_control_over_candidate"]])
PY

echo "P2_MIDWIDTH_MATCHED_FEASIBILITY_DONE $(date -u +%FT%TZ)"
