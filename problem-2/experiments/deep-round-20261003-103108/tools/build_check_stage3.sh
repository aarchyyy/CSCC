#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VERSION="${1:?version}"; LABEL="${2:-check}"; ITERS="${3:-50}"
WORK="$ROOT/versions/$VERSION"; LOG="$ROOT/logs/$VERSION-$LABEL.log"
test ! -e "$LOG"; mkdir -p "$WORK/测试代码" "$ROOT/logs"
exec > >(tee "$LOG") 2>&1
trap 'status=$?; printf "%s\n" "$status" > "${LOG%.log}.exit"' EXIT
date -u; rocm-smi
printf 'VERSION %s LABEL %s ITERS %s\n' "$VERSION" "$LABEL" "$ITERS"
if [ -e "$WORK/测试代码/solution_template.hip" ]; then cmp "$WORK/测试代码/solution_template.hip" "$ROOT/candidates/$VERSION.hip"; fi
if [ ! -e "$WORK/数据集" ]; then ln -s "$ROOT/package/数据集" "$WORK/数据集"; fi
for file in ns_spmm.h test_spmm.hip run_all.sh; do cp "$ROOT/package/测试代码/$file" "$WORK/测试代码/$file"; done
cp "$ROOT/candidates/$VERSION.hip" "$WORK/测试代码/solution_template.hip"
cp "$ROOT/candidates/CMakeLists.txt" "$WORK/测试代码/CMakeLists.txt"
python3 "$ROOT/tools/check_manifest.py" "$WORK" "$ROOT/source-manifest.json" --allow-solution --allow-cmake
sha256sum "$WORK/测试代码/solution_template.hip" "$WORK/测试代码/CMakeLists.txt"
cmake -S "$WORK/测试代码" -B "$WORK/测试代码/build" -DCMAKE_BUILD_TYPE=Release
cmake --build "$WORK/测试代码/build" -j2
cat "$WORK/测试代码/build/CMakeFiles/test_spmm.dir/flags.make"
printf 'PUBLIC18_CORRECTNESS\n'
"$WORK/测试代码/build/test_spmm" --correctness-only
for file in "$WORK/数据集"/*.bin "$WORK/数据集"/dynamic/*.bin; do "$WORK/测试代码/build/test_spmm" --correctness-only "$file"; done
for name in deep_validate precision_bench offset_bench dynamic_bench deep_dynamic_bench stage3_validate; do
 python3 "$ROOT/tools/prepare_wrapper.py" "$VERSION" "$name"
 cmake -S "$WORK/$name-src" -B "$WORK/$name-build" -DCMAKE_BUILD_TYPE=Release
 cmake --build "$WORK/$name-build" -j2
 cat "$WORK/$name-build/CMakeFiles/$name.dir/flags.make"
done
printf 'STAGE3_CORRECTNESS_111_STATIC_56_DYNAMIC_90_OFFSET\n'
timeout 180 "$WORK/stage3_validate-build/stage3_validate"
printf 'UNCHANGED_PUBLIC_ENTRY\n'
(cd "$WORK/测试代码" && BENCH_ITERS="$ITERS" bash run_all.sh)
printf 'PUBLIC_PRECISION_PANEL\n'
"$WORK/precision_bench-build/precision_bench" "$ITERS" "$WORK/数据集"/*.bin
python3 "$ROOT/tools/check_manifest.py" "$WORK" "$ROOT/source-manifest.json" --allow-solution --allow-cmake
