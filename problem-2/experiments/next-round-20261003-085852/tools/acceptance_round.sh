#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VERSION="${1:?version}"
ROUND="${2:?numeric round}"
WORK="$ROOT/versions/$VERSION"
LOG="$ROOT/logs/$VERSION-acceptance-r$ROUND.log"
test ! -e "$LOG"
exec > >(tee "$LOG") 2>&1
trap 'status=$?; printf "%s\n" "$status" > "${LOG%.log}.exit"' EXIT
printf 'ACCEPTANCE VERSION=%s ROUND=%s ITERS=200\n' "$VERSION" "$ROUND"
date -u
rocm-smi
sha256sum "$WORK/测试代码/solution_template.hip" "$WORK/测试代码/CMakeLists.txt" "$ROOT/validation/next_validate.hip"
python3 "$ROOT/tools/check_manifest.py" "$WORK" "$ROOT/source-manifest.json" --allow-solution --allow-cmake
python3 "$ROOT/tools/check_manifest.py" "$ROOT/custom-data" "$ROOT/custom-data/sha256-manifest.json"
cd "$WORK/测试代码"
BENCH_ITERS=200 bash run_all.sh
printf 'PUBLIC_PRECISION_PANEL\n'
"$WORK/precision-build/precision_bench" 200 "$WORK/数据集"/*.bin
for panel in tuning holdout; do
    printf 'CUSTOM_PRECISION_PANEL %s\n' "$panel"
    "$WORK/precision-build/precision_bench" 200 "$ROOT/custom-data/$panel"/*.bin
done
printf 'DEFAULT_SUPPLEMENT_PANEL\n'
./build/dynamic_bench
printf 'PUBLIC_SUPPLEMENT_PANEL\n'
args=(--timing --iters 200 --dynamic-repeats 3 --dynamic-dir "$WORK/数据集/dynamic")
for file in "$WORK/数据集"/*.bin; do args+=(--dataset "$file"); done
./build/validate_next "${args[@]}"
python3 "$ROOT/tools/check_manifest.py" "$ROOT/package" "$ROOT/source-manifest.json"
