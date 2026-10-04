#!/usr/bin/env bash
# Read-only inspection of the actual CMake timed test_spmm executable.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VERSION="${1:?version}"
[[ "$VERSION" =~ ^[A-Za-z0-9_-]+$ ]] || exit 2
WORK="$ROOT/versions/$VERSION/测试代码"
EXE="${2:-$WORK/build/test_spmm}"
SUFFIX="${3:-}"
[[ "$SUFFIX" =~ ^[A-Za-z0-9_-]*$ ]] || exit 2
OUT="$ROOT/codegen-actual/$VERSION${SUFFIX:+-$SUFFIX}"
test -f "$EXE"; test -f "$WORK/solution_template.hip"; test ! -e "$OUT"
mkdir -p "$OUT"
exec > >(tee "$OUT/extract.log") 2>&1
trap 'status=$?; printf "%s\n" "$status" > "$OUT/extract.exit"' EXIT
date -u
printf 'ACTUAL_TIMED_BINARY VERSION %s EXE %s\n' "$VERSION" "$EXE"
run() { printf 'COMMAND'; printf ' %q' "$@"; printf '\n'; "$@"; }
sha256sum "$EXE" "$WORK/solution_template.hip" "$WORK/ns_spmm.h" \
  "$WORK/test_spmm.hip" "$WORK/CMakeLists.txt" > "$OUT/input-sha256.txt"
cat "$OUT/input-sha256.txt"
cp "$EXE" "$OUT/test_spmm.actual"
sha256sum "$OUT/test_spmm.actual" > "$OUT/frozen-copy-sha256.txt"
test "$(awk 'NR == 1 {print $1}' "$OUT/input-sha256.txt")" = \
  "$(awk 'NR == 1 {print $1}' "$OUT/frozen-copy-sha256.txt")"
for pattern in flags.make link.txt build.make; do
  while IFS= read -r path; do
    printf 'BUILD_FILE %s\n' "$path"
    cat "$path"
  done < <(find "$WORK/build/CMakeFiles" -type f -name "$pattern" | sort)
done > "$OUT/actual-build-flags.txt"
find_tool() {
  local name="$1" path
  path="$(command -v "$name" || true)"
  if [ -n "$path" ]; then printf '%s\n' "$path"; return 0; fi
  for path in "/opt/dtk/llvm/bin/$name" "/opt/dtk/bin/$name" "/opt/rocm/llvm/bin/$name"; do
    if [ -x "$path" ]; then printf '%s\n' "$path"; return 0; fi
  done
  return 1
}
OBJCOPY="$(find_tool llvm-objcopy)"
BUNDLER="$(find_tool clang-offload-bundler)"
OBJDUMP="$(find_tool llvm-objdump)"
READOBJ="$(find_tool llvm-readobj)"
READELF="$(find_tool llvm-readelf)"
for tool in "$OBJCOPY" "$BUNDLER" "$OBJDUMP" "$READOBJ" "$READELF"; do
  run "$tool" --version
done > "$OUT/tool-versions.txt" 2>&1
run "$READELF" --section-headers --wide "$OUT/test_spmm.actual" > "$OUT/host-sections.txt"
# LLVM 15: omitting OUTPUT edits INPUT in-place, even with --dump-section.
# https://releases.llvm.org/15.0.0/docs/CommandGuide/llvm-objcopy.html
# Inspect only our frozen copy, and always provide a distinct copy OUTPUT.
# Neither the original EXE nor this byte-for-byte snapshot may be rewritten.
run "$OBJCOPY" --dump-section ".hip_fatbin=$OUT/hip-fatbin.raw" \
  "$OUT/test_spmm.actual" "$OUT/objcopy-copy-output.tmp"
sha256sum -c "$OUT/frozen-copy-sha256.txt"
# Direct listing is useful evidence but a linked section may contain >1 bundle.
run "$BUNDLER" -type=o -list -inputs="$OUT/hip-fatbin.raw" \
  > "$OUT/whole-section-targets.txt" 2> "$OUT/whole-section-list.stderr" || true
run python3 "$ROOT/tools/split_actual_bundle.py" "$OUT/hip-fatbin.raw" "$OUT/bundles" \
  > "$OUT/split-bundles.log"
awk '!/^COMMAND/ {print}' "$OUT/split-bundles.log" > "$OUT/gfx906-targets.txt"
INDEX=0
while read -r BUNDLE TARGET; do
  [ -n "$BUNDLE" ] || continue
  OBJECT="$OUT/actual-gfx906-$INDEX.co"
  run "$BUNDLER" -type=o -list -inputs="$OUT/bundles/$BUNDLE" \
    > "$OUT/bundle-$INDEX-targets.txt" 2> "$OUT/bundle-$INDEX-list.stderr"
  run "$BUNDLER" -type=o -unbundle -targets="$TARGET" \
    -inputs="$OUT/bundles/$BUNDLE" -outputs="$OBJECT" \
    > "$OUT/bundle-$INDEX-extract.log" 2>&1
  python3 - "$OBJECT" <<'PY'
import sys
from pathlib import Path
if Path(sys.argv[1]).read_bytes()[:4] != b'\x7fELF':
    raise SystemExit('unbundled gfx906 object is not ELF; stop inspection')
PY
  run "$OBJDUMP" --disassemble --mcpu=gfx906 "$OBJECT" \
    > "$OUT/actual-gfx906-$INDEX.disassembly.txt" 2> "$OUT/actual-gfx906-$INDEX.disassembly.stderr"
  run "$OBJDUMP" --syms "$OBJECT" > "$OUT/actual-gfx906-$INDEX.symbols.txt"
  run "$READELF" --file-header --section-headers --notes --wide "$OBJECT" \
    > "$OUT/actual-gfx906-$INDEX.readelf.txt"
  run "$READOBJ" --notes "$OBJECT" > "$OUT/actual-gfx906-$INDEX.notes.txt"
  INDEX=$((INDEX + 1))
done < "$OUT/gfx906-targets.txt"
test "$INDEX" -gt 0
run python3 "$ROOT/tools/summarize_actual.py" "$OUT" > "$OUT/summary.log"
sha256sum -c "$OUT/input-sha256.txt"
sha256sum -c "$OUT/frozen-copy-sha256.txt"
sha256sum "$OUT"/*.co "$OUT/test_spmm.actual" "$OUT/hip-fatbin.raw" > "$OUT/output-sha256.txt"
printf 'ACTUAL_EXTRACTION_COMPLETE %s gfx906_objects %s\n' "$VERSION" "$INDEX"
