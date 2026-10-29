#!/usr/bin/env bash
# 一键编译脚本：使用 hipcc 编译自研 Exact-RoPE / Fused RMSNorm / KV 更新算子
set -euo pipefail

KERNEL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET_DIR="${1:-$KERNEL_DIR/..}"
TARGET_DIR="$(cd "$TARGET_DIR" && pwd)"
OUTPUT_SO="$TARGET_DIR/rope_exact.so"

HIPCC="${HIPCC:-/opt/dtk/bin/hipcc}"
if ! command -v "$HIPCC" >/dev/null 2>&1; then
    if command -v hipcc >/dev/null 2>&1; then
        HIPCC="hipcc"
    fi
fi

echo "==> 检查 HIP 编译器: $HIPCC"
if command -v "$HIPCC" >/dev/null 2>&1; then
    echo "==> 开始编译 rope_exact.hip -> $OUTPUT_SO ..."
    "$HIPCC" -O3 -shared -fPIC -fno-fast-math -ffp-contract=off \
        --offload-arch=gfx906:sramecc+:xnack- \
        "$KERNEL_DIR/rope_exact.hip" \
        -o "$OUTPUT_SO"
    echo "==> 编译成功: $OUTPUT_SO"
else
    if [[ -f "$OUTPUT_SO" ]]; then
        echo "==> 未找到 hipcc 编译器，检测到预编译目标文件已存在: $OUTPUT_SO，跳过编译"
    else
        echo "[ERROR] 未找到 hipcc 编译器且缺少预编译动态库 $OUTPUT_SO" >&2
        exit 1
    fi
fi
