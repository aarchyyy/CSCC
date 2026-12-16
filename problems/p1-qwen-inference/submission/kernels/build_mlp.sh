#!/usr/bin/env bash
set -euo pipefail
TARGET_DIR="$(cd "${1:-$(dirname "$0")/..}" && pwd)"
HIPCC="${HIPCC:-/opt/dtk/bin/hipcc}"
if ! command -v "$HIPCC" >/dev/null 2>&1 && command -v hipcc >/dev/null 2>&1; then
    HIPCC="hipcc"
fi
command -v "$HIPCC" >/dev/null || { echo 'MLP HIP compiler unavailable' >&2; exit 1; }
ARCH="${OFFLOAD_ARCH:-$(python3 -c 'import torch; print(torch.cuda.get_device_properties(0).gcnArchName)')}"
SOURCE="$TARGET_DIR/mlp_gemv_probe.hip"
LIBRARY="$TARGET_DIR/mlp_gemv.so"
"$HIPCC" -O3 -shared -fPIC -fno-fast-math -ffp-contract=off "--offload-arch=$ARCH" "$SOURCE" -o "$LIBRARY"
python3 - "$SOURCE" "$LIBRARY" "$TARGET_DIR/mlp_gemv.build.json" "$ARCH" <<'PY'
import hashlib, json, sys
from pathlib import Path
source, library, out = map(Path, sys.argv[1:4])
digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
out.write_text(json.dumps({'source_sha256': digest(source), 'library_sha256': digest(library),
                           'arch': sys.argv[4]}, indent=2) + '\n')
PY
echo "MLP GEMV built: $LIBRARY ($ARCH)"
