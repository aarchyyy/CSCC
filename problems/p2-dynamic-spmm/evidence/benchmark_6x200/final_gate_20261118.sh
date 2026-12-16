#!/usr/bin/env bash
set -euo pipefail

B=/public/home/xdzs2026_b0113/p2-opt-20261118
P="$B/交付包"
C="$B/controls"
R="$B/validation/results"
BLD="$B/validation/build"

rm -rf "$R" "$BLD"
mkdir -p "$R" "$BLD"

echo "[1/9] Pre-flight device & hash check..."
rocm-smi --showuse --showmeminfo vram > "$R/device-before.log" 2>&1
hipcc --version > "$R/compiler-version.log" 2>&1
rocminfo 2>/dev/null | grep -E "Name:|Marketing Name:|Compute Unit:|Wavefront Size:|Max Threads Per CU:" | head -n 30 > "$R/rocminfo-head.log" || true

sha256sum "$P/1_源代码/"* "$P/2_编译脚本/"* "$P/5_验证工具/"* "$C/"* > "$R/source-pre.sha256"
[[ $(sha256sum "$P/1_源代码/solution_template.hip" | awk '{print $1}') == "21c851e840d6554274b770af511badf783c2b57c1cfbc03cc0d6e52817fca667" ]] || { echo "Bad solution_template.hip hash"; exit 9; }
[[ $(sha256sum "$C/control_724010a9.hip" | awk '{print $1}') == "724010a9a401b15c6ee79488cacf253571a77052dc732cc99c6cc3f468efd94e" ]] || { echo "Bad control_724010a9 hash"; exit 9; }
[[ $(sha256sum "$C/control_a3bb85f7.hip" | awk '{print $1}') == "a3bb85f7e830c5ccf2cfee2858f0116f46a971ea0d85003ac459f2c68378eee3" ]] || { echo "Bad control_a3bb85f7 hash"; exit 9; }

echo "[2/9] Strict -Wall -Wextra -Werror & cross-arch (gfx936 + gfx906) zero-spill ASM audit..."
hipcc -O3 -DNDEBUG -std=c++17 -Wall -Wextra -Werror --offload-arch=gfx936 -I"$P/1_源代码" -c "$P/1_源代码/solution_template.hip" -o "$BLD/sol_gfx936.o" > "$R/gfx936-compile.log" 2>&1
echo 0 > "$R/gfx936-compile.exit"
hipcc -O3 -DNDEBUG -std=c++17 -Wall -Wextra -Werror --offload-arch=gfx906 -I"$P/1_源代码" -c "$P/1_源代码/solution_template.hip" -o "$BLD/sol_gfx906.o" > "$R/gfx906-compile.log" 2>&1
echo 0 > "$R/gfx906-compile.exit"

hipcc -O3 -DNDEBUG -std=c++17 -Werror=return-type --cuda-device-only --offload-arch=gfx936 -I"$P/1_源代码" -S "$P/1_源代码/solution_template.hip" -o "$BLD/sol_gfx936.s" 2>/dev/null
hipcc -O3 -DNDEBUG -std=c++17 -Werror=return-type --cuda-device-only --offload-arch=gfx906 -I"$P/1_源代码" -S "$P/1_源代码/solution_template.hip" -o "$BLD/sol_gfx906.s" 2>/dev/null

python3 - "$BLD/sol_gfx936.s" "$BLD/sol_gfx906.s" "$R/asm-metrics.json" << 'PYEOF'
import json, re, sys

def parse_asm(path):
    txt = open(path).read()
    vspills = [int(x) for x in re.findall(r"\.vgpr_spill_count:\s*(\d+)", txt)]
    sspills = [int(x) for x in re.findall(r"\.sgpr_spill_count:\s*(\d+)", txt)]
    privs   = [int(x) for x in re.findall(r"\.amdhsa_private_segment_fixed_size\s+(\d+)", txt)]
    meta = {}
    for m in re.finditer(r"\.amdhsa_kernel\s+(\S+)([\s\S]*?)\.end_amdhsa_kernel", txt):
        sym, body = m.group(1), m.group(2)
        vg = re.search(r"\.amdhsa_next_free_vgpr\s+(\d+)", body)
        sg = re.search(r"\.amdhsa_next_free_sgpr\s+(\d+)", body)
        lds = re.search(r"\.amdhsa_group_segment_fixed_size\s+(\d+)", body)
        prv = re.search(r"\.amdhsa_private_segment_fixed_size\s+(\d+)", body)
        meta[sym] = {
            "vgpr": int(vg.group(1)) if vg else -1,
            "sgpr": int(sg.group(1)) if sg else -1,
            "lds_bytes": int(lds.group(1)) if lds else 0,
            "private_bytes": int(prv.group(1)) if prv else 0,
        }
    kernels = {}
    for ch in txt.split(".globl\t")[1:]:
        sym = ch.splitlines()[0].strip().split()[0]
        if sym in meta:
            d = dict(meta[sym])
            d["s_load_dwordx16"] = len(re.findall(r"s_load_dwordx16", ch))
            d["s_load_dwordx8"]  = len(re.findall(r"s_load_dwordx8", ch))
            d["s_load_dwordx4"]  = len(re.findall(r"s_load_dwordx4", ch))
            d["global_load_dwordx4"] = len(re.findall(r"global_load_dwordx4", ch))
            kernels[sym] = d
    return {
        "kernel_count": len(vspills),
        "max_vgpr_spill": max(vspills) if vspills else -1,
        "max_private_segment_bytes": max(privs) if privs else -1,
        "max_sgpr_lane_spill": max(sspills) if sspills else -1,
        "kernels": kernels,
    }

g936 = parse_asm(sys.argv[1])
g906 = parse_asm(sys.argv[2])
assert g936["max_vgpr_spill"] == 0 and g936["max_private_segment_bytes"] == 0, f"gfx936 spill: {g936}"
assert g906["max_vgpr_spill"] == 0 and g906["max_private_segment_bytes"] == 0, f"gfx906 spill: {g906}"
json.dump({"gfx936": g936, "gfx906": g906}, open(sys.argv[3], "w"), indent=2)
print(f"ASM_ZERO_SCRATCH_SPILL_OK gfx936_kernels={g936['kernel_count']} gfx906_kernels={g906['kernel_count']}")
PYEOF

echo "[3/9] Negative CLI contract check (missing DATA_DIR must exit 2)..."
set +e
DATA_DIR="/nonexistent_p2_check_20261118" BUILD_DIR="$BLD/neg" bash "$P/2_编译脚本/run_all.sh" > "$R/negative-missing-data.log" 2>&1
neg_rc=$?
set -e
echo "$neg_rc" > "$R/negative-missing-data.exit"
[[ "$neg_rc" -eq 2 ]] || { echo "Expected exit 2 for missing DATA_DIR, got $neg_rc"; exit 8; }

echo "[4/9] Official run_all.sh (default auto-detected ARCH, 18 correctness + 6 static bench)..."
BUILD_DIR="$BLD/public" BENCH_ITERS=50 bash "$P/2_编译脚本/run_all.sh" > "$R/public.log" 2>&1
echo 0 > "$R/public.exit"
[[ $(grep -c '正确性: PASS' "$R/public.log") -eq 18 ]] || { echo "Public PASS count != 18"; exit 7; }
grep -q 'ALL PUBLIC TESTS PASSED' "$R/public.log"

echo "[5/9] Independent 9-suite verification (verify.sh, zero launch-bounds warnings)..."
BUILD_DIR="$BLD/verify" bash "$P/2_编译脚本/verify.sh" > "$R/independent-9suites.log" 2>&1
echo 0 > "$R/independent-9suites.exit"
grep -q 'INDEPENDENT_VALIDATION_PASS' "$R/independent-9suites.log"
[[ $(grep -ci 'launch bounds' "$R/independent-9suites.log" || true) -eq 0 ]] || { echo "Found launch bounds warning!"; exit 6; }

echo "[6/9] Building independent benchmark & probe binaries for c724010, ca3bb85, candidate..."
for mode in c724010 ca3bb85 candidate; do
    case "$mode" in
        c724010)   src="$C/control_724010a9.hip" ;;
        ca3bb85)   src="$C/control_a3bb85f7.hip" ;;
        candidate) src="$P/1_源代码/solution_template.hip" ;;
    esac
    sha256sum "$src" >> "$R/benchmark-sources.sha256"
    hipcc -O3 -DNDEBUG -std=c++17 --offload-arch=gfx936 -I"$P/1_源代码" "$src" "$C/bench_precise.hip" -o "$BLD/bench-$mode" > "$R/build-bench-$mode.log" 2>&1
    hipcc -O3 -DNDEBUG -std=c++17 --offload-arch=gfx936 -I"$P/1_源代码" -I"$P/5_验证工具" "$src" "$P/5_验证工具/holdout.hip" -o "$BLD/holdout-$mode" > "$R/build-holdout-$mode.log" 2>&1
    hipcc -O3 -DNDEBUG -std=c++17 --offload-arch=gfx936 -I"$P/1_源代码" -I"$P/5_验证工具" "$src" "$P/5_验证工具/shape_probe.hip" -o "$BLD/shape-$mode" > "$R/build-shape-$mode.log" 2>&1
done

echo "[7/9] 6-round x 200-iter alternating bench_precise across 6 static + 8 dynamic cases..."
D="$P/supporting/5_评测数据集"
for round in 1 2 3 4 5 6; do
    if (( round % 2 == 1 )); then
        modes=(c724010 ca3bb85 candidate)
    else
        modes=(candidate ca3bb85 c724010)
    fi
    for f in "$D"/*.bin "$D"/dynamic/*.bin; do
        name=$(basename "$f" .bin)
        for mode in "${modes[@]}"; do
            "$BLD/bench-$mode" --bench "$f" --iters 200 > "$R/bench-$round-$mode-$name.log" 2>&1
        done
    done
    echo "  completed round $round / 6"
done

echo "[8/9] 3-round alternating holdout (12 cases) + 3-round alternating shape_probe (64 shapes)..."
for round in 1 2 3; do
    if (( round % 2 == 1 )); then
        modes=(c724010 ca3bb85 candidate)
    else
        modes=(candidate ca3bb85 c724010)
    fi
    for mode in "${modes[@]}"; do
        "$BLD/holdout-$mode" > "$R/holdout-$round-$mode.log" 2>&1
        grep -q 'HOLDOUT_PASS cases=12' "$R/holdout-$round-$mode.log"
        "$BLD/shape-$mode" > "$R/shape-$round-$mode.log" 2>&1
        grep -q 'SHAPE_PROBE_PASS cases=64' "$R/shape-$round-$mode.log"
    done
    echo "  completed holdout & shape round $round / 3"
done

echo "[9/9] Post-flight hash lock & packaging..."
sha256sum "$P/1_源代码/"* "$P/2_编译脚本/"* "$P/5_验证工具/"* "$C/"* > "$R/source-post.sha256"
diff -u "$R/source-pre.sha256" "$R/source-post.sha256"
rocm-smi --showuse --showmeminfo vram > "$R/device-after.log" 2>&1

tar -C "$B/validation" -czf "$B/final_validation_results.tar.gz" results
echo "FINAL_GATE_20261118_PASS"
