#!/usr/bin/env bash
set -euo pipefail
S="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
P="$(cd "$S/.." && pwd)"
BUILD_DIR="${BUILD_DIR:-$P/build}"
HIPCC="${HIPCC:-$(command -v hipcc 2>/dev/null || echo /opt/dtk/bin/hipcc)}"
AUTO_ARCH="$(rocminfo 2>/dev/null | awk '/^[[:space:]]*Name:[[:space:]]*gfx/{print $2; exit}' || true)"
ARCH="${ARCH:-${AUTO_ARCH:-gfx906}}"

mkdir -p "$BUILD_DIR"
suites=(
    stage3_validate
    dynamic
    extended
    fused_mask_probe
    holdout
    heavy_tail_probe
    boundary_probe
    shape_probe
    adv_probe
)
for name in "${suites[@]}"; do
    "$HIPCC" -O3 -DNDEBUG -std=c++17 --offload-arch="$ARCH" \
        -I"$P/src" -I"$P/validation" \
        "$P/src/solution_template.hip" "$P/validation/$name.hip" -o "$BUILD_DIR/$name"
    "$BUILD_DIR/$name"
done
printf '%s\n' 'INDEPENDENT_VALIDATION_PASS'
