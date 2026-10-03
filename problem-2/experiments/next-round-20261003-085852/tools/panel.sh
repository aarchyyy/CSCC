#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VERSION="${1:?version}"
LABEL="${2:?label}"
PANEL="${3:?tuning or holdout}"
ITERS="${4:-50}"
WORK="$ROOT/versions/$VERSION"
LOG="$ROOT/logs/$VERSION-$LABEL-$PANEL.log"
test ! -e "$LOG"
exec > >(tee "$LOG") 2>&1
trap 'status=$?; printf "%s\n" "$status" > "${LOG%.log}.exit"' EXIT
date -u
rocm-smi
sha256sum "$WORK/测试代码/solution_template.hip" "$WORK/测试代码/CMakeLists.txt"
python3 "$ROOT/tools/check_manifest.py" "$ROOT/custom-data" "$ROOT/custom-data/sha256-manifest.json"
cd "$WORK/测试代码"
hipcc -O3 -std=c++17 --offload-arch=gfx906 -I. solution_template.hip "$ROOT/validation/next_validate.hip" -o build/validate_next
./build/validate_next
args=()
for file in "$ROOT/custom-data/$PANEL"/*.bin; do args+=(--dataset "$file"); done
./build/validate_next "${args[@]}"
python3 "$ROOT/tools/prepare_precision.py" "$VERSION"
cmake -S "$WORK/precision-src" -B "$WORK/precision-build"
cmake --build "$WORK/precision-build" -j2
cat "$WORK/precision-build/CMakeFiles/precision_bench.dir/flags.make"
printf 'PUBLIC_PRECISION_PANEL\n'
"$WORK/precision-build/precision_bench" "$ITERS" "$WORK/数据集"/*.bin
printf 'CUSTOM_PRECISION_PANEL %s\n' "$PANEL"
"$WORK/precision-build/precision_bench" "$ITERS" "$ROOT/custom-data/$PANEL"/*.bin
python3 "$ROOT/tools/check_manifest.py" "$WORK" "$ROOT/source-manifest.json" --allow-solution --allow-cmake
