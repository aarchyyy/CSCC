#!/usr/bin/env bash
# run_local.sh —— 本地 CPU 仿真一键正确性验证
#
# 用 g++ 编译官方 test_spmm.hip（一字不改）与参赛实现，在 CPU 上跑全部用例。
# 只做正确性；性能数值在仿真下无意义（见设计文档 §5）。
#
# 用法：
#   bash run_local.sh                          # 用 测试代码/solution_template.hip
#   IMPL=/path/to/ns_spmm_impl.hip bash run_local.sh
#   SKIP_BUILTIN=1 bash run_local.sh           # 跳过较慢的内置合成用例
#
# 编译产物默认落在 E 盘，避免占用紧张的 C 盘。

set -uo pipefail

SIM_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
P2_DIR="$(cd "$SIM_DIR/.." && pwd)"
TEST_DIR="$P2_DIR/测试代码"
DATA_DIR="$P2_DIR/数据集"
EDGE_DIR="$SIM_DIR/edge_data"
BUILD_DIR="${BUILD_DIR:-e:/ns_spmm_build}"

IMPL="${IMPL:-$TEST_DIR/solution_template.hip}"
CXX="${CXX:-g++}"
CXXFLAGS="${CXXFLAGS:--std=c++17 -O2}"

mkdir -p "$BUILD_DIR"

if [[ ! -f "$IMPL" ]]; then
  echo "[FAIL] 找不到实现文件: $IMPL" >&2
  exit 2
fi

echo "===== 0/4 环境 ====="
echo "编译器  : $($CXX --version | head -1)"
echo "实现文件: $IMPL"
echo "构建目录: $BUILD_DIR"

# ---------------------------------------------------------------------------
echo "===== 1/4 mock 自检 ====="
$CXX $CXXFLAGS -x c++ -I"$SIM_DIR/include" \
     "$SIM_DIR/mock_selftest.cpp" -o "$BUILD_DIR/mock_selftest.exe" || {
  echo "[FAIL] mock 自检编译失败" >&2; exit 2; }
"$BUILD_DIR/mock_selftest.exe" || {
  echo "[FAIL] mock 自检未通过 —— 仿真结果不可信，先修 harness" >&2; exit 2; }

# ---------------------------------------------------------------------------
echo "===== 2/4 编译官方评测程序 + 参赛实现 ====="
$CXX $CXXFLAGS -x c++ -I"$SIM_DIR/include" -I"$TEST_DIR" \
     "$IMPL" "$TEST_DIR/test_spmm.hip" -o "$BUILD_DIR/test_spmm_local.exe" || {
  echo "[FAIL] 编译失败" >&2; exit 2; }
EXE="$BUILD_DIR/test_spmm_local.exe"
echo "已生成 $EXE"

# ---------------------------------------------------------------------------
PASS=0
FAIL=0
FAILED_CASES=()

run_case() {           # run_case <显示名> <数据文件|"">
  local label="$1" file="$2"
  local out
  if [[ -n "$file" ]]; then
    out="$("$EXE" --correctness-only "$file" 2>&1 | grep -E '正确性:' | head -1)"
  else
    out="$("$EXE" --correctness-only 2>&1 | grep -E '正确性:' | tail -1)"
  fi
  local verdict="NO-OUTPUT"
  if [[ "$out" == *PASS* ]]; then verdict="PASS"; PASS=$((PASS+1))
  else verdict="FAIL"; FAIL=$((FAIL+1)); FAILED_CASES+=("$label"); fi
  printf '  %-34s %s\n' "$label" "$(echo "$out" | sed 's/^ *//')"
  [[ "$verdict" == "PASS" ]] || printf '  %-34s ^^^ %s\n' "" "$verdict"
}

echo "===== 3/4 正确性 ====="
if [[ "${SKIP_BUILTIN:-0}" != "1" ]]; then
  echo "-- 内置合成用例（4 个）--"
  run_case "builtin(uniform_50pct/extreme/longtail/misaligned)" ""
fi

echo "-- 公开静态数据集（6 个）--"
for f in "$DATA_DIR"/*.bin; do
  [[ -e "$f" ]] || continue
  run_case "$(basename "$f" .bin)" "$f"
done

echo "-- 动态稀疏帧（8 个）--"
for f in "$DATA_DIR"/dynamic/*.bin; do
  [[ -e "$f" ]] || continue
  run_case "$(basename "$f" .bin)" "$f"
done

echo "-- 边界用例（本地生成）--"
if [[ ! -d "$EDGE_DIR" || -z "$(ls -A "$EDGE_DIR" 2>/dev/null)" ]]; then
  echo "  (edge_data 为空，自动生成)"
  python "$SIM_DIR/gen_edge_cases.py" >/dev/null 2>&1 || true
fi
for f in "$EDGE_DIR"/*.bin; do
  [[ -e "$f" ]] || continue
  run_case "$(basename "$f" .bin)" "$f"
done

# ---------------------------------------------------------------------------
echo "===== 4/4 汇总 ====="
echo "PASS=$PASS  FAIL=$FAIL  实现=$IMPL"
if (( FAIL > 0 )); then
  echo "失败用例:"
  for c in "${FAILED_CASES[@]}"; do echo "  - $c"; done
  echo "LOCAL CORRECTNESS FAILED"
  exit 1
fi
echo "LOCAL CORRECTNESS PASSED"
exit 0
