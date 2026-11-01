#!/usr/bin/env bash
# 编译并运行全部公开正确性数据，再运行静态数据性能基准。
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DATA_DIR="$(cd "$SCRIPT_DIR/5_评测数据集" && pwd)"
BUILD_DIR="${BUILD_DIR:-$SCRIPT_DIR/build}"
BENCH_ITERS="${BENCH_ITERS:-50}"

command -v hipcc >/dev/null || {
  echo "[FAIL] 未找到 hipcc，请使用海光 DCU + DTK 环境。" >&2
  exit 2
}
command -v cmake >/dev/null || {
  echo "[FAIL] 未找到 cmake。" >&2
  exit 2
}

echo "===== 1/4 环境 ====="
echo "hipcc : $(command -v hipcc)"
hipcc --version
cmake --version

echo "===== 2/4 编译 ====="
cmake -S "$SCRIPT_DIR" -B "$BUILD_DIR"
cmake --build "$BUILD_DIR" -j"${BUILD_JOBS:-2}"
EXE="$BUILD_DIR/test_spmm"
[[ -x "$EXE" ]] || {
  echo "[FAIL] 未生成 $EXE" >&2
  exit 2
}

echo "===== 3/4 全量正确性 ====="
"$EXE" --correctness-only
for file in "$DATA_DIR"/*.bin "$DATA_DIR"/dynamic/*.bin; do
  echo "----- $(basename "$file") -----"
  "$EXE" --correctness-only "$file"
done

echo "===== 4/4 静态数据性能（${BENCH_ITERS} 次） ====="
for file in "$DATA_DIR"/*.bin; do
  echo "----- $(basename "$file") -----"
  "$EXE" --bench "$file" --iters "$BENCH_ITERS"
done

echo "ALL PUBLIC TESTS PASSED"
