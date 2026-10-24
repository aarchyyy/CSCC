#!/usr/bin/env bash
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
HIPCC=/opt/dtk/bin/hipcc
ARCH="gfx906:sramecc+:xnack-"
SRC="$HERE/rope_exact.hip"
SO="$HERE/rope_exact.so"
BUILD_JSON="$HERE/rope_exact.build.json"

echo "Compiling $SRC -> $SO ..."
"$HIPCC" -O3 -shared -fPIC -fno-fast-math -ffp-contract=off "--offload-arch=$ARCH" "$SRC" -o "$SO"

SRC_SHA=$(sha256sum "$SRC" | awk '{print $1}')
SO_SHA=$(sha256sum "$SO" | awk '{print $1}')

cat <<EOF > "$BUILD_JSON"
{
  "command": [
    "$HIPCC",
    "-O3",
    "-shared",
    "-fPIC",
    "-fno-fast-math",
    "-ffp-contract=off",
    "--offload-arch=$ARCH",
    "$SRC",
    "-o",
    "$SO"
  ],
  "source_sha256": "$SRC_SHA",
  "library_sha256": "$SO_SHA",
  "arch": "$ARCH"
}
EOF
echo "Built $SO (SHA: $SO_SHA) successfully."
