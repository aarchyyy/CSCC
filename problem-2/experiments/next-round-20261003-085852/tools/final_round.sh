#!/usr/bin/env bash
set -euo pipefail
TASK_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VERSION="${1:?version}"
ROUND="${2:?round}"
WORK="$TASK_ROOT/versions/$VERSION"
if [ -e "$TASK_ROOT/logs/$VERSION-final-r$ROUND.log" ]; then
    echo 'Refusing to overwrite an existing final log; choose a new round label.' >&2
    exit 2
fi
exec > >(tee "$TASK_ROOT/logs/$VERSION-final-r$ROUND.log") 2>&1
trap 'status=$?; printf "%s\n" "$status" > "$TASK_ROOT/logs/$VERSION-final-r$ROUND.exit"' EXIT
date -u
rocm-smi
printf 'FINAL VERSION=%s ROUND=%s ITERS=200\n' "$VERSION" "$ROUND"
sha256sum "$WORK/测试代码/solution_template.hip" "$WORK/测试代码/CMakeLists.txt"
python3 "$TASK_ROOT/tools/check_manifest.py" "$WORK" "$TASK_ROOT/source-manifest.json" --allow-solution --allow-cmake
cd "$WORK/测试代码"
BENCH_ITERS=200 bash run_all.sh
python3 "$TASK_ROOT/tools/prepare_precision.py" "$VERSION"
cmake -S "$WORK/precision-src" -B "$WORK/precision-build"
cmake --build "$WORK/precision-build" -j2
cat "$WORK/precision-build/CMakeFiles/precision_bench.dir/flags.make"
sha256sum "$WORK/precision-build/precision_bench" "$WORK/测试代码/build/test_spmm"
"$WORK/precision-build/precision_bench" 200 "$WORK/数据集"/*.bin
python3 "$TASK_ROOT/tools/check_manifest.py" "$TASK_ROOT/package" "$TASK_ROOT/source-manifest.json"
