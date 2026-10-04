#!/usr/bin/env bash
set -euo pipefail
TASK_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VERSION="${1:?version}"
LABEL="${2:-supplement}"
WORK="$TASK_ROOT/versions/$VERSION"
if [ -e "$TASK_ROOT/logs/$VERSION-$LABEL.log" ]; then
    echo 'Refusing to overwrite an existing supplement log; choose a new label.' >&2
    exit 2
fi
exec > >(tee "$TASK_ROOT/logs/$VERSION-$LABEL.log") 2>&1
trap 'status=$?; printf "%s\n" "$status" > "$TASK_ROOT/logs/$VERSION-$LABEL.exit"' EXIT
date -u
rocm-smi
cd "$WORK/测试代码"
sha256sum solution_template.hip CMakeLists.txt "$TASK_ROOT/validation/validate_spmm.hip"
hipcc -O3 -std=c++17 --offload-arch=gfx906 -I. \
    solution_template.hip "$TASK_ROOT/validation/validate_spmm.hip" -o build/validate_spmm
./build/validate_spmm --timing --iters 200 --dynamic-repeats 3
args=(--timing --iters 200 --dynamic-repeats 3 --dynamic-dir "$WORK/数据集/dynamic")
for file in "$WORK/数据集"/*.bin; do args+=(--dataset "$file"); done
./build/validate_spmm "${args[@]}"
python3 "$TASK_ROOT/tools/check_manifest.py" "$WORK" "$TASK_ROOT/source-manifest.json" --allow-solution --allow-cmake
