#!/usr/bin/env bash
# Read-only inspection of the actual CMake timed precision_bench executable.
# No compilation, relinking, target execution, or GPU operation is performed.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VERSION="${1:?version}"
[[ "$VERSION" =~ ^[A-Za-z0-9_-]+$ ]] || exit 2
VERSION_ROOT="$ROOT/versions/$VERSION"
WORK="$VERSION_ROOT/测试代码"
TARGET="precision_bench"
TARGET_SRC="$VERSION_ROOT/$TARGET-src"
TARGET_BUILD="$VERSION_ROOT/$TARGET-build"
EXE="${2:-$TARGET_BUILD/$TARGET}"
SUFFIX="${3:-}"
[[ "$SUFFIX" =~ ^[A-Za-z0-9_-]*$ ]] || exit 2
OUT="$ROOT/codegen-actual/$TARGET-$VERSION${SUFFIX:+-$SUFFIX}"
test -f "$EXE"
test -f "$TARGET_BUILD/$TARGET"
test -f "$WORK/solution_template.hip"
test -f "$TARGET_SRC/CMakeLists.txt"
test -d "$TARGET_BUILD/CMakeFiles/$TARGET.dir"
test ! -e "$OUT"
# mkdir without -p makes a second concurrent extraction refuse the same OUT.
mkdir -p "$(dirname "$OUT")"
mkdir "$OUT"
exec > >(tee "$OUT/extract.log") 2>&1
trap 'status=$?; printf "%s\n" "$status" > "$OUT/extract.exit"' EXIT
date -u
printf 'ACTUAL_PRECISION_TIMED_BINARY VERSION %s TARGET %s EXE %s\n' "$VERSION" "$TARGET" "$EXE"
run() { printf 'COMMAND'; printf ' %q' "$@"; printf '\n'; "$@"; }
sha256sum "$EXE" "$WORK/solution_template.hip" "$WORK/ns_spmm.h" \
  "$WORK/test_spmm.hip" "$WORK/CMakeLists.txt" \
  "$TARGET_SRC/CMakeLists.txt" "$TARGET_SRC/$TARGET.hip" \
  "$TARGET_SRC/solution_template.hip" "$TARGET_SRC/ns_spmm.h" "$TARGET_SRC/test_spmm.hip" \
  "$TARGET_SRC/next_validate.hip" "$TARGET_SRC/deep_validate.hip" \
  > "$OUT/input-sha256.txt"
sha256sum "$TARGET_BUILD/$TARGET" >> "$OUT/input-sha256.txt"
cat "$OUT/input-sha256.txt"
test "$(sha256sum "$EXE" | awk '{print $1}')" = \
  "$(sha256sum "$TARGET_BUILD/$TARGET" | awk '{print $1}')"
# Match actual successful screen receipts by binary and source SHA. Reading
# these hashes is provenance validation, not a new timing or GPU invocation.
python3 - "$ROOT" "$VERSION" "$EXE" "$WORK/solution_template.hip" "$OUT" <<'PY'
import hashlib
import json
import sys
from pathlib import Path
root, version, exe, source, out = sys.argv[1:]
root, exe, source, out = map(Path, (root, exe, source, out))
digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
binary_sha, source_sha = digest(exe), digest(source)
receipts = []
hashes = []
for path in sorted((root / 'logs').glob(version + '-*-precision50.command.json')):
    record = json.loads(path.read_text())
    if record.get('version') != version or record.get('exit_code') != 0:
        continue
    if record.get('binary_sha256') != binary_sha or record.get('source_sha256') != source_sha:
        continue
    # The task JSON itself is written only after the task exits. Preserve its
    # exact bytes and matching exit file without parsing measured latencies.
    exit_path = path.with_name(path.name.removesuffix('.command.json') + '.exit')
    if not exit_path.is_file() or exit_path.read_text().strip() != '0':
        raise SystemExit('matching timed receipt lacks successful exit file: ' + str(path))
    receipts.append({'file': str(path), 'sha256': digest(path),
                     'exit_file': str(exit_path), 'exit_file_sha256': digest(exit_path),
                     'record': record})
    hashes.extend([(digest(path), path), (digest(exit_path), exit_path)])
if not receipts:
    raise SystemExit('no successful precision50 screen receipt matches exact executable and source SHA; refuse timed provenance claim')
(out / 'timed-binary-provenance.json').write_text(json.dumps({
    'target': 'precision_bench', 'version': version,
    'exe_sha256': binary_sha, 'solution_sha256': source_sha,
    'successful_matching_screen_receipts': receipts,
    'boundary': 'Matched recorded executable/source SHA and current exact target build metadata; no rebuild or measured latency parsing.'
}, indent=2) + '\n')
(out / 'receipt-input-sha256.txt').write_text(''.join(str(h) + '  ' + str(p) + '\n' for h, p in hashes))
PY
cp "$EXE" "$OUT/precision_bench.actual"
sha256sum "$OUT/precision_bench.actual" > "$OUT/frozen-copy-sha256.txt"
test "$(awk 'NR == 1 {print $1}' "$OUT/input-sha256.txt")" = \
  "$(awk 'NR == 1 {print $1}' "$OUT/frozen-copy-sha256.txt")"
# Capture the wrapper target's CMake and build files from its real build tree.
# EXE may point at a previously frozen copy, so dirname(EXE) is not provenance.
cp "$TARGET_SRC/CMakeLists.txt" "$OUT/precision_bench.CMakeLists.txt"
test -f "$TARGET_BUILD/CMakeFiles/$TARGET.dir/flags.make"
test -f "$TARGET_BUILD/CMakeFiles/$TARGET.dir/link.txt"
test -f "$TARGET_BUILD/CMakeFiles/$TARGET.dir/build.make"
sha256sum "$TARGET_BUILD/CMakeFiles/$TARGET.dir/flags.make" \
  "$TARGET_BUILD/CMakeFiles/$TARGET.dir/link.txt" \
  "$TARGET_BUILD/CMakeFiles/$TARGET.dir/build.make" \
  > "$OUT/build-input-sha256.txt"
for pattern in flags.make link.txt build.make; do
  path="$TARGET_BUILD/CMakeFiles/$TARGET.dir/$pattern"
  printf 'BUILD_FILE %s\n' "$path"
  cat "$path"
done > "$OUT/actual-precision-build-flags.txt"
if [ -f "$TARGET_BUILD/CMakeCache.txt" ]; then
  sha256sum "$TARGET_BUILD/CMakeCache.txt" >> "$OUT/build-input-sha256.txt"
  cp "$TARGET_BUILD/CMakeCache.txt" "$OUT/precision_bench.CMakeCache.txt"
fi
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
run "$READELF" --section-headers --wide "$OUT/precision_bench.actual" > "$OUT/host-sections.txt"
# LLVM 15: omitting OUTPUT edits INPUT in-place, even with --dump-section.
# https://releases.llvm.org/15.0.0/docs/CommandGuide/llvm-objcopy.html
# Inspect only the frozen copy and always supply a distinct temporary OUTPUT.
# The original EXE and its byte-for-byte snapshot are both checked at the end.
run "$OBJCOPY" --dump-section ".hip_fatbin=$OUT/hip-fatbin.raw" \
  "$OUT/precision_bench.actual" "$OUT/objcopy-copy-output.tmp"
sha256sum -c "$OUT/frozen-copy-sha256.txt"
# A linked section may contain multiple uncompressed CLANG bundles.
run "$BUNDLER" -type=o -list -inputs="$OUT/hip-fatbin.raw" \
  > "$OUT/whole-section-targets.txt" 2> "$OUT/whole-section-list.stderr" || true
run python3 "$ROOT/tools/split_actual_bundle.py" "$OUT/hip-fatbin.raw" "$OUT/bundles" \
  > "$OUT/split-bundles.log"
awk '!/^COMMAND/ {print}' "$OUT/split-bundles.log" > "$OUT/gfx906-targets.txt"
INDEX=0
while read -r BUNDLE TARGET_TRIPLE; do
  [ -n "$BUNDLE" ] || continue
  OBJECT="$OUT/actual-gfx906-$INDEX.co"
  run "$BUNDLER" -type=o -list -inputs="$OUT/bundles/$BUNDLE" \
    > "$OUT/bundle-$INDEX-targets.txt" 2> "$OUT/bundle-$INDEX-list.stderr"
  run "$BUNDLER" -type=o -unbundle -targets="$TARGET_TRIPLE" \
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
sha256sum -c "$OUT/build-input-sha256.txt"
sha256sum -c "$OUT/receipt-input-sha256.txt"
sha256sum -c "$OUT/frozen-copy-sha256.txt"
sha256sum "$OUT"/*.co "$OUT/precision_bench.actual" "$OUT/hip-fatbin.raw" \
  "$OUT/precision_bench.CMakeLists.txt" > "$OUT/output-sha256.txt"
printf 'ACTUAL_PRECISION_EXTRACTION_COMPLETE %s gfx906_objects %s\n' "$VERSION" "$INDEX"
