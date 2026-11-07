#!/usr/bin/env bash
# 一键编译与全量评测脚本：编译 1_源代码，运行内置测试与数据集评测。
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PKG_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
SRC_DIR="$PKG_ROOT/1_源代码"
BUILD_DIR="${BUILD_DIR:-$SCRIPT_DIR}"
BENCH_ITERS="${BENCH_ITERS:-50}"

# 寻找 hipcc 编译器
HIPCC="${HIPCC:-/opt/dtk/bin/hipcc}"
if ! command -v "$HIPCC" >/dev/null 2>&1; then
    if command -v hipcc >/dev/null 2>&1; then
        HIPCC="hipcc"
    else
        echo "[FAIL] 未找到 hipcc 编译器，请使用海光 DCU + DTK 环境。" >&2
        exit 2
    fi
fi

echo "===== 1/4 环境检查 ====="
echo "hipcc : $(command -v "$HIPCC")"
"$HIPCC" --version | head -n 4

echo "===== 2/4 编译算子 ====="
"$HIPCC" -O3 -DNDEBUG -std=c++17 --offload-arch=gfx906 -I"$SRC_DIR" \
  "$SRC_DIR/test_spmm.hip" "$SRC_DIR/solution_template.hip" \
  -o "$BUILD_DIR/test_spmm"

EXE="$BUILD_DIR/test_spmm"
[[ -x "$EXE" ]] || { echo "[FAIL] 未生成可执行文件 $EXE" >&2; exit 2; }
echo "[OK] 编译完成: $EXE"

# 自动定位评测数据集
DATA_DIR=""
for candidate in \
    "$PKG_ROOT/supporting/5_评测数据集" \
    "/root/private_data/1101最终交付包/261101最终P2交付包/supporting/5_评测数据集" \
    "/root/private_data/第二题/测试代码/数据集" \
    "/work/home/scnuz0kitg/第二题/测试代码/数据集"; do
    if [[ -d "$candidate" ]]; then
        DATA_DIR="$candidate"
        break
    fi
done

echo "===== 3/4 正确性验证 ====="
echo "--- 内置基础用例 (4/4) ---"
"$EXE" --correctness-only

if [[ -n "$DATA_DIR" && -d "$DATA_DIR" ]]; then
    echo "--- 数据集用例正确性验证 (DATA_DIR=$DATA_DIR) ---"
    for file in "$DATA_DIR"/*.bin "$DATA_DIR"/dynamic/*.bin; do
        if [[ -f "$file" ]]; then
            echo "----- $(basename "$file") -----"
            "$EXE" --correctness-only "$file"
        fi
    done
fi

echo "===== 4/4 性能基准评测 ====="
if [[ -n "$DATA_DIR" && -d "$DATA_DIR" ]]; then
    echo "--- 静态数据集 50 次迭代性能基准 ---"
    for file in "$DATA_DIR"/*.bin; do
        if [[ -f "$file" ]]; then
            echo "----- $(basename "$file") -----"
            "$EXE" --bench "$file" --iters "$BENCH_ITERS"
        fi
    done
else
    echo "--- 内置用例基准评测 ---"
    "$EXE"
fi

echo "=========================================="
echo "ALL PUBLIC TESTS PASSED (全量测试顺利通过)"
echo "=========================================="
