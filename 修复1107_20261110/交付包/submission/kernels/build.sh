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
    OFFLOAD_ARCH="${OFFLOAD_ARCH:-$(python3 -c 'import torch; print(torch.cuda.get_device_properties(0).gcnArchName if torch.cuda.is_available() else "gfx936:sramecc+:xnack-")' 2>/dev/null || echo "gfx936:sramecc+:xnack-")}"
    echo "==> 开始编译 rope_exact.hip (arch=$OFFLOAD_ARCH) -> $OUTPUT_SO ..."
    "$HIPCC" -O3 -shared -fPIC -fno-fast-math -ffp-contract=off \
        "--offload-arch=$OFFLOAD_ARCH" \
        "$KERNEL_DIR/rope_exact.hip" \
        -o "$OUTPUT_SO"
    python3 - "$KERNEL_DIR/rope_exact.hip" "$OUTPUT_SO" "$TARGET_DIR/rope_exact.build.json" "$HIPCC" "$OFFLOAD_ARCH" <<'PY'
import hashlib, json, sys
from pathlib import Path
src, lib, out_json, hipcc, arch = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4], sys.argv[5]
meta = {
    "command": [hipcc, "-O3", "-shared", "-fPIC", "-fno-fast-math", "-ffp-contract=off", f"--offload-arch={arch}", "kernels/rope_exact.hip", "-o", "rope_exact.so"],
    "source_sha256": hashlib.sha256(src.read_bytes()).hexdigest(),
    "library_sha256": hashlib.sha256(lib.read_bytes()).hexdigest(),
    "arch": arch,
}
out_json.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
PY
    echo "==> 编译成功: $OUTPUT_SO"
else
    if [[ -f "$OUTPUT_SO" ]]; then
        echo "==> 未找到 hipcc 编译器，检测到预编译目标文件已存在: $OUTPUT_SO，跳过编译"
    else
        echo "[ERROR] 未找到 hipcc 编译器且缺少预编译动态库 $OUTPUT_SO" >&2
        exit 1
    fi
fi
