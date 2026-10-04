#!/usr/bin/env bash
# No GPU work. Restore only first-measurement bytes with full proof beforehand.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VERSIONS=("$@")
if [ "${#VERSIONS[@]}" -eq 0 ]; then
  for directory in "$ROOT"/codegen-actual/*; do
    [ -d "$directory" ] || continue
    version="$(basename "$directory")"
    [[ "$version" == *-verified ]] && continue
    [ -f "$directory/input-sha256.txt" ] && [ -f "$directory/test_spmm.actual" ] || continue
    VERSIONS+=("$version")
  done
fi
test "${#VERSIONS[@]}" -gt 0
for version in "${VERSIONS[@]}"; do
  [[ "$version" =~ ^[A-Za-z0-9_-]+$ ]] || exit 2
  test ! -e "$ROOT/codegen-actual/$version-verified"
  python3 "$ROOT/tools/verify_recovery.py" preflight "$ROOT" "$version"
done
for version in "${VERSIONS[@]}"; do
  printf 'RECOVER_EXTRACTION_BEGIN %s\n' "$version"
  python3 "$ROOT/tools/verify_recovery.py" preflight "$ROOT" "$version"
  # extract_actual creates a fresh verified directory; old evidence is untouched.
  bash "$ROOT/tools/extract_actual.sh" "$version" \
    "$ROOT/codegen-actual/$version/test_spmm.actual" verified
  python3 "$ROOT/tools/verify_recovery.py" finalize "$ROOT" "$version" \
    > "$ROOT/codegen-actual/$version-verified/recovery.log"
  sha256sum -c "$ROOT/codegen-actual/$version/input-sha256.txt"
  cat "$ROOT/codegen-actual/$version-verified/recovery.log"
  printf 'RECOVER_EXTRACTION_COMPLETE %s\n' "$version"
done
