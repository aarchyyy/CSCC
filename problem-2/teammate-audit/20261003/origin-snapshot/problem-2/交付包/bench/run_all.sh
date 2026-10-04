#!/usr/bin/env bash
# run_all.sh — 远程 DCU 单轮验证：硬件探针 → 正确性 → 性能 → 接口契约
#
# 目标：一条命令跑完，输出可直接整段贴回，无需人工挑选。
#
# 用法：
#   bash run_all.sh
#   ITERS=200 bash run_all.sh
#
# 路径默认按"交付包/ 与 测试代码/、数据集/ 同级"推断，可用环境变量覆盖：
#   IMPL      参赛实现文件
#   TEST_DIR  含 test_spmm.hip / ns_spmm.h 的目录
#   DATA_DIR  含 *.bin 与 dynamic/*.bin 的目录
#   HIPCC     HIP 编译器（默认 hipcc）
#   ITERS     基准迭代次数（默认 100）
#   ARCH      可选，如 gfx906，传给 hipcc --offload-arch

set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PKG="$(cd "$HERE/.." && pwd)"          # 交付包/
ROOT="$(cd "$PKG/.." && pwd)"          # problem-2/

IMPL="${IMPL:-$PKG/submission/solution_template.hip}"
HIPCC="${HIPCC:-hipcc}"
ITERS="${ITERS:-100}"
BUILD="${BUILD:-$HERE/_build}"
ARCH_ARG=""   # 用普通字符串而非数组：bash < 4.4 在 set -u 下展开空数组会报 unbound variable
[[ -n "${ARCH:-}" ]] && ARCH_ARG="--offload-arch=$ARCH"

# 路径搜索只在"调用者没有显式指定"时才做 —— 显式给的路径即使此刻还不存在
# （例如空的 DATA_DIR，正等着下面就地生成）也必须原样尊重，不能被悄悄换掉。
if [[ -z "${TEST_DIR:-}" ]]; then
  TEST_DIR="$ROOT/测试代码"
  if [[ ! -f "$TEST_DIR/test_spmm.hip" ]]; then
    for c in "$ROOT" "$PKG" "$PWD" "$PWD/.." "$PWD/../.."; do
      if [[ -f "$c/测试代码/test_spmm.hip" ]]; then TEST_DIR="$c/测试代码"; break; fi
      if [[ -f "$c/test_spmm.hip" ]];        then TEST_DIR="$c";          break; fi
    done
  fi
fi
if [[ -z "${DATA_DIR:-}" ]]; then
  DATA_DIR="$ROOT/数据集"
  if [[ ! -d "$DATA_DIR" ]]; then
    for c in "$ROOT" "$PKG" "$PWD" "$PWD/.."; do
      if [[ -d "$c/数据集" ]]; then DATA_DIR="$c/数据集"; break; fi
      if [[ -d "$c/data" ]]; then DATA_DIR="$c/data";    break; fi
    done
  fi
fi

mkdir -p "$BUILD"

# 公开数据集是按 seed=0 确定性生成的，不入库；远程首次运行需要就地重生成，
# 否则正确性一节会静默退化成只有 builtin(4)，白跑一轮。
GEN="$ROOT/数据集/generate_dataset.py"
if [[ -z "$(ls -A "$DATA_DIR"/*.bin 2>/dev/null)" ]]; then
  echo "[INFO] $DATA_DIR 下没有 .bin，尝试用 seed=0 重新生成"
  # 逐个试，以"真的跑通"为准：光看 python3 存不存在不够
  # （可能是个没有 numpy 的残废解释器，Windows 上还可能是商店占位程序）
  if [[ -f "$GEN" ]]; then
    GEN_OK=0
    for c in python3 python; do
      command -v "$c" >/dev/null 2>&1 || continue
      # 必须写进脚本真正要读的 $DATA_DIR，而不是硬编码的 数据集/
      if "$c" "$GEN" --outdir "$DATA_DIR" --seed 0 >/dev/null 2>&1; then GEN_OK=1; break; fi
    done
    if [[ $GEN_OK -eq 1 ]]; then
      echo "[INFO] 生成完成: $(ls -1 "$DATA_DIR"/*.bin 2>/dev/null | wc -l) 静态 + $(ls -1 "$DATA_DIR"/dynamic/*.bin 2>/dev/null | wc -l) 动态"
    else
      echo "[WARN] 生成失败（python3/python 均不可用或缺 numpy）—— 将只跑 builtin 用例"
    fi
  else
    echo "[WARN] 找不到 $GEN —— 将只跑 builtin 用例"
  fi
fi

echo "################ 环境 ################"
date
echo "IMPL     = $IMPL"
echo "TEST_DIR = $TEST_DIR"
echo "DATA_DIR = $DATA_DIR"
echo "数据集   = $(ls -1 "$DATA_DIR"/*.bin 2>/dev/null | wc -l) 静态 + $(ls -1 "$DATA_DIR"/dynamic/*.bin 2>/dev/null | wc -l) 动态"
echo "HIPCC    = $HIPCC"
"$HIPCC" --version 2>&1 | head -3
echo

[[ -f "$IMPL" ]]                  || { echo "[FATAL] 找不到实现文件: $IMPL" >&2; exit 2; }
[[ -f "$TEST_DIR/test_spmm.hip" ]] || { echo "[FATAL] 找不到 $TEST_DIR/test_spmm.hip" >&2; exit 2; }

echo "################ 0. 硬件探针 ################"
if "$HIPCC" $ARCH_ARG "$HERE/probe_device.hip" -o "$BUILD/probe" 2>"$BUILD/probe.log"; then
  "$BUILD/probe"
else
  echo "[WARN] 探针编译失败，错误如下："
  tail -20 "$BUILD/probe.log"
fi
echo

echo "################ 1. 编译 ################"
if ! "$HIPCC" $ARCH_ARG -O3 -std=c++17 \
      -I"$TEST_DIR" "$IMPL" "$TEST_DIR/test_spmm.hip" \
      -o "$BUILD/test_spmm" 2>"$BUILD/build.log"; then
  echo "[FATAL] test_spmm 编译失败："
  cat "$BUILD/build.log"
  exit 2
fi
echo "已生成 $BUILD/test_spmm"

CONTRACT_OK=1
if "$HIPCC" $ARCH_ARG -O3 -std=c++17 \
      -I"$TEST_DIR" "$PKG/test/test_contract.hip" "$IMPL" \
      -o "$BUILD/test_contract" 2>"$BUILD/build_contract.log"; then
  echo "已生成 $BUILD/test_contract"
else
  echo "[WARN] 契约测试编译失败："; tail -20 "$BUILD/build_contract.log"; CONTRACT_OK=0
fi
echo

echo "################ 2. 正确性 ################"
PASS=0; FAIL=0; FAILED=()
run_corr() {                     # run_corr <标签> <数据文件|"">
  local label="$1" file="$2" out verdict
  if [[ -n "$file" ]]; then
    out="$("$BUILD/test_spmm" --correctness-only "$file" 2>&1 | grep -E '正确性:' | head -1)"
  else
    out="$("$BUILD/test_spmm" --correctness-only 2>&1 | grep -E '正确性:' | tail -1)"
  fi
  verdict="NO-OUTPUT"
  if [[ "$out" == *PASS* ]]; then verdict="PASS"; PASS=$((PASS+1))
  else verdict="FAIL"; FAIL=$((FAIL+1)); FAILED+=("$label  ::  $out"); fi
  printf '  %-40s %s\n' "$label" "$(echo "$out" | sed 's/^ *//')"
}

run_corr "builtin(4)" ""
for f in "$DATA_DIR"/*.bin;        do [[ -e "$f" ]] && run_corr "$(basename "$f" .bin)" "$f"; done
for f in "$DATA_DIR"/dynamic/*.bin; do [[ -e "$f" ]] && run_corr "dynamic/$(basename "$f" .bin)" "$f"; done
echo "  --> 正确性 PASS=$PASS FAIL=$FAIL"
echo

echo "################ 3. 接口契约 + 掩码融合 ################"
if [[ $CONTRACT_OK -eq 1 ]]; then
  "$BUILD/test_contract" 2>&1 | sed 's/^/  /'
  [[ ${PIPESTATUS[0]} -eq 0 ]] || CONTRACT_OK=0
else
  echo "  (跳过)"
fi
echo

echo "################ 4. 性能（iters=$ITERS）################"
rune_bench() {                   # run_bench <标签> <数据文件|"">
  local label="$1" file="$2" out
  if [[ -n "$file" ]]; then
    out="$("$BUILD/test_spmm" --bench --iters "$ITERS" "$file" 2>&1 | grep -E '性能:' | head -1)"
  else
    out="$("$BUILD/test_spmm" --bench --iters "$ITERS" 2>&1 | grep -E '性能:' | tail -1)"
  fi
  printf '  %-40s %s\n' "$label" "$(echo "$out" | sed 's/^ *//')"
}

rune_bench "builtin(4)" ""
for f in "$DATA_DIR"/*.bin;        do [[ -e "$f" ]] && rune_bench "$(basename "$f" .bin)" "$f"; done
for f in "$DATA_DIR"/dynamic/*.bin; do [[ -e "$f" ]] && rune_bench "dynamic/$(basename "$f" .bin)" "$f"; done
echo

echo "################ 汇总 ################"
echo "正确性: PASS=$PASS FAIL=$FAIL    契约测试: $([[ $CONTRACT_OK -eq 1 ]] && echo PASS || echo FAIL)"
if (( FAIL > 0 )); then
  echo "失败用例（含 max_abs_err）："
  for x in "${FAILED[@]}"; do echo "  - $x"; done
fi
echo "DONE"
(( FAIL == 0 && CONTRACT_OK == 1 ))
