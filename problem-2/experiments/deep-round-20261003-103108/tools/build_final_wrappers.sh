#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"
LOG="$ROOT/logs/final-wrapper-build.log"; test ! -e "$LOG"
exec > >(tee "$LOG") 2>&1
trap 'status=$?; printf "%s\n" "$status" > "${LOG%.log}.exit"' EXIT
for VERSION in p4_control composite_r2p4_dual4_coop; do
 WORK="$ROOT/versions/$VERSION"
 cmp "$WORK/测试代码/solution_template.hip" "$ROOT/candidates/$VERSION.hip"
 python3 tools/prepare_final_wrappers.py "$VERSION"
 cmake -S "$WORK/stage3_dynamic_bench-src" -B "$WORK/stage3_dynamic_bench-build" -DCMAKE_BUILD_TYPE=Release
 cmake --build "$WORK/stage3_dynamic_bench-build" -j2
 cmake -S "$WORK/cold-src" -B "$WORK/cold-build" -DCMAKE_BUILD_TYPE=Release
 cmake --build "$WORK/cold-build" -j2
done
printf 'FINAL_WRAPPERS_BUILD_COMPLETE; no holdout performance access\n'
