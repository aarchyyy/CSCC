#!/usr/bin/env bash
set -euo pipefail

# 相对路径 6×200 + Holdout-12 + Shape-64 三版本对比复现脚本（位于 problems/p2-dynamic-spmm/，全相对路径兼容）
# 用法1（离线从 evidence/results 299 份原始日志复算统计摘要，无需 DCU/数据集）:
#   bash problems/p2-dynamic-spmm/evidence/benchmark_6x200/run_6x200_repro.sh --recompute-only
# 用法2（DCU 实卡完整复跑 6×200 交替计时 + Holdout/Shape + 统计汇总）:
#   DATA_DIR=/path/to/datasets HIPCC=hipcc bash problems/p2-dynamic-spmm/evidence/benchmark_6x200/run_6x200_repro.sh

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PKG_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

if [[ "${1:-}" == "--recompute-only" ]]; then
    exec python3 "$SCRIPT_DIR/analyze_final.py" --check
fi

DATA_DIR="${DATA_DIR:-}"
if [[ -z "$DATA_DIR" || ! -d "$DATA_DIR" ]]; then
    echo "ERROR: 请传入官方评测数据集目录 DATA_DIR=/path/to/datasets（或使用 --recompute-only 离线复算日志）" >&2
    exit 2
fi

HIPCC="${HIPCC:-hipcc}"
if [[ -z "${ARCH:-}" ]]; then
    if command -v rocm_agent_enumerator >/dev/null 2>&1; then
        ARCH="$(rocm_agent_enumerator -t GPU | grep -m1 -oE 'gfx[0-9a-z]+' || true)"
    fi
    ARCH="${ARCH:-gfx936}"
fi

OUT_DIR="${OUT_DIR:-$PKG_ROOT/.repro_6x200_out}"
RES="$OUT_DIR/results"
BLD="$OUT_DIR/build"
mkdir -p "$RES" "$BLD"

cp -f "$PKG_ROOT/evidence/results/asm-metrics.json" "$RES/asm-metrics.historical.json"
echo "[INFO] 已将归档历史汇编统计复制到 $RES/asm-metrics.historical.json（本次实卡基准未重新反汇编，摘要将显式标注 asm_summary_provenance）。"
sha256sum "$PKG_ROOT/src/"* "$PKG_ROOT/scripts/"* "$PKG_ROOT/validation/"* "$SCRIPT_DIR/control_724010a9.hip" "$SCRIPT_DIR/control_a3bb85f7.hip" "$SCRIPT_DIR/bench_precise.hip" > "$RES/source-pre.sha256"

echo "[1/4] 运行公开 18 项正确性 + 50 次基准..."
DATA_DIR="$DATA_DIR" BUILD_DIR="$BLD/public" BENCH_ITERS=50 HIPCC="$HIPCC" ARCH="$ARCH" bash "$PKG_ROOT/scripts/run_all.sh" > "$RES/public.log" 2>&1

echo "[2/4] 编译 c724010 / ca3bb85 / candidate 三版本基准与泛化探针..."
for mode in c724010 ca3bb85 candidate; do
    case "$mode" in
        c724010)   src="$SCRIPT_DIR/control_724010a9.hip" ;;
        ca3bb85)   src="$SCRIPT_DIR/control_a3bb85f7.hip" ;;
        candidate) src="$PKG_ROOT/src/solution_template.hip" ;;
    esac
    "$HIPCC" -O3 -DNDEBUG -std=c++17 --offload-arch="$ARCH" -I"$PKG_ROOT/src" "$src" "$SCRIPT_DIR/bench_precise.hip" -o "$BLD/bench-$mode"
    "$HIPCC" -O3 -DNDEBUG -std=c++17 --offload-arch="$ARCH" -I"$PKG_ROOT/src" -I"$PKG_ROOT/validation" "$src" "$PKG_ROOT/validation/holdout.hip" -o "$BLD/holdout-$mode"
    "$HIPCC" -O3 -DNDEBUG -std=c++17 --offload-arch="$ARCH" -I"$PKG_ROOT/src" -I"$PKG_ROOT/validation" "$src" "$PKG_ROOT/validation/shape_probe.hip" -o "$BLD/shape-$mode"
done

echo "[3/4] 执行 6 轮 × 200 次（每轮平均）正逆序交替精密计时与 3 轮 Holdout/Shape 采样..."
for round in 1 2 3 4 5 6; do
    if (( round % 2 == 1 )); then modes=(c724010 ca3bb85 candidate); else modes=(candidate ca3bb85 c724010); fi
    for f in "$DATA_DIR"/*.bin "$DATA_DIR"/dynamic/*.bin; do
        name=$(basename "$f" .bin)
        for mode in "${modes[@]}"; do
            "$BLD/bench-$mode" --bench "$f" --iters 200 > "$RES/bench-$round-$mode-$name.log" 2>&1
        done
    done
done
for round in 1 2 3; do
    if (( round % 2 == 1 )); then modes=(c724010 ca3bb85 candidate); else modes=(candidate ca3bb85 c724010); fi
    for mode in "${modes[@]}"; do
        "$BLD/holdout-$mode" > "$RES/holdout-$round-$mode.log" 2>&1
        "$BLD/shape-$mode" > "$RES/shape-$round-$mode.log" 2>&1
    done
done

sha256sum "$PKG_ROOT/src/"* "$PKG_ROOT/scripts/"* "$PKG_ROOT/validation/"* "$SCRIPT_DIR/control_724010a9.hip" "$SCRIPT_DIR/control_a3bb85f7.hip" "$SCRIPT_DIR/bench_precise.hip" > "$RES/source-post.sha256"
echo "[4/4] 汇总计算 final_summary_repro.json..."
RESULTS_DIR="$RES" OUT_JSON="$OUT_DIR/final_summary_repro.json" ASM_METRICS_FILE="$RES/asm-metrics.historical.json" ASM_METRICS_IS_HISTORICAL=1 python3 "$SCRIPT_DIR/analyze_final.py"
echo "REPRO_6X200_DONE: $OUT_DIR/final_summary_repro.json (asm_summary 标注为归档历史汇编统计)"
