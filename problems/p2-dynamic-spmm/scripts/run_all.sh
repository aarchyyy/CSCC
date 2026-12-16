#!/usr/bin/env bash
set -euo pipefail
script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
pkg_root="$(cd "$script_dir/.." && pwd)"
src_dir="$pkg_root/src"
data_dir="${DATA_DIR:-$pkg_root/data}"
build_dir="${BUILD_DIR:-$pkg_root/build}"
hipcc="${HIPCC:-$(command -v hipcc 2>/dev/null || echo /opt/dtk/bin/hipcc)}"
auto_arch="$(rocminfo 2>/dev/null | awk '/^[[:space:]]*Name:[[:space:]]*gfx/{print $2; exit}' || true)"
arch="${ARCH:-${auto_arch:-gfx906}}"
iters="${BENCH_ITERS:-50}"

static=(
    block_1024x1024x256_d25.bin
    extreme_2048x2048x512_d1pct.bin
    longtail_1024x1024x256_d5.bin
    misaligned_250x130x40_d30.bin
    uniform_1024x1024x256_d50.bin
    uniform_2048x2048x512_d10.bin
)

for name in "${static[@]}"; do
    [[ -f "$data_dir/$name" ]] || { echo "[FAIL] 缺少数据: $data_dir/$name (请设置 DATA_DIR=/path/to/datasets)" >&2; exit 2; }
done
for i in {0..7}; do
    printf -v name 'frame_%02d.bin' "$i"
    [[ -f "$data_dir/dynamic/$name" ]] || { echo "[FAIL] 缺少动态帧: $data_dir/dynamic/$name" >&2; exit 2; }
done

mkdir -p "$build_dir"
"$hipcc" -O3 -DNDEBUG -std=c++17 --offload-arch="$arch" -I"$src_dir" \
    "$src_dir/test_spmm.hip" "$src_dir/solution_template.hip" -o "$build_dir/test_spmm"

exe="$build_dir/test_spmm"
"$exe" --correctness-only
for name in "${static[@]}"; do
    "$exe" --correctness-only "$data_dir/$name"
done
for i in {0..7}; do
    printf -v name 'frame_%02d.bin' "$i"
    "$exe" --correctness-only "$data_dir/dynamic/$name"
done
for name in "${static[@]}"; do
    "$exe" --bench "$data_dir/$name" --iters "$iters"
done
printf '%s\n' 'ALL PUBLIC TESTS PASSED'
