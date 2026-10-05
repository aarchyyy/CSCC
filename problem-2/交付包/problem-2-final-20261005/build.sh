#!/usr/bin/env bash
# Build an isolated copy with the byte-identical public CMake configuration.
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec python3 "$SCRIPT_DIR/scripts/repro_common.py" build "$@"
