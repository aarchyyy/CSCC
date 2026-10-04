#!/usr/bin/env bash
set -euo pipefail
TASK_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VERSION="${1:?version}"
LABEL="${2:-screen}"
ITERS="${3:-50}"
WORK="$TASK_ROOT/versions/$VERSION"
if [ -e "$TASK_ROOT/logs/$VERSION-$LABEL.log" ]; then
    echo 'Refusing to overwrite screening evidence; choose a new label.' >&2
    exit 2
fi
if [ -f "$WORK/测试代码/solution_template.hip" ] && \
   ! cmp -s "$WORK/测试代码/solution_template.hip" "$TASK_ROOT/candidates/$VERSION.hip"; then
    echo 'Refusing to replace a measured source version; choose a new version name.' >&2
    exit 2
fi
mkdir -p "$WORK/测试代码" "$TASK_ROOT/logs"
exec > >(tee "$TASK_ROOT/logs/$VERSION-$LABEL.log") 2>&1
trap 'status=$?; printf "%s\n" "$status" > "$TASK_ROOT/logs/$VERSION-$LABEL.exit"' EXIT
date -u
rocm-smi
printf 'VERSION %s LABEL %s ITERS %s\n' "$VERSION" "$LABEL" "$ITERS"
if [ ! -e "$WORK/数据集" ]; then ln -s "$TASK_ROOT/package/数据集" "$WORK/数据集"; fi
for file in ns_spmm.h test_spmm.hip run_all.sh; do
    cp "$TASK_ROOT/package/测试代码/$file" "$WORK/测试代码/$file"
done
cp "$TASK_ROOT/candidates/$VERSION.hip" "$WORK/测试代码/solution_template.hip"
cp "$TASK_ROOT/candidates/CMakeLists.txt" "$WORK/测试代码/CMakeLists.txt"
python3 "$TASK_ROOT/tools/check_manifest.py" "$WORK" "$TASK_ROOT/source-manifest.json" --allow-solution --allow-cmake
sha256sum "$WORK/测试代码/solution_template.hip" "$WORK/测试代码/CMakeLists.txt"
cd "$WORK/测试代码"
cmake -S . -B build
cmake --build build -j2
cat build/CMakeFiles/test_spmm.dir/flags.make
if [ "$VERSION" != baseline-o3 ]; then
    printf 'PUBLIC CORRECTNESS GATE\n'
    ./build/test_spmm --correctness-only
    for file in "$WORK/数据集"/*.bin "$WORK/数据集"/dynamic/*.bin; do
        ./build/test_spmm --correctness-only "$file"
    done
    printf 'INDEPENDENT CORRECTNESS GATE\n'
    sha256sum "$TASK_ROOT/validation/validate_spmm.hip"
    hipcc -O3 -std=c++17 --offload-arch=gfx906 -I. \
        solution_template.hip "$TASK_ROOT/validation/validate_spmm.hip" -o build/validate_spmm
    ./build/validate_spmm
fi
printf 'UNCHANGED PUBLIC ENTRY\n'
BENCH_ITERS="$ITERS" bash run_all.sh
python3 "$TASK_ROOT/tools/check_manifest.py" "$WORK" "$TASK_ROOT/source-manifest.json" --allow-solution --allow-cmake
