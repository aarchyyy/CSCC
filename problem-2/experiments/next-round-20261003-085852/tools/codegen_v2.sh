#!/usr/bin/env bash
# Static compilation only. Preserve v1 failure; optional inspectors never block metadata.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VERSION="${1:?version}"
[[ "$VERSION" =~ ^[A-Za-z0-9_-]+$ ]] || { echo 'Invalid version name' >&2; exit 2; }
WORK="$ROOT/versions/$VERSION/测试代码"
SOURCE="$WORK/solution_template.hip"
OUT="$ROOT/codegen-v2/$VERSION"
test -f "$SOURCE"
test -f "$WORK/ns_spmm.h"
test ! -e "$OUT"
mkdir -p "$OUT"
exec > >(tee "$OUT/compile.log") 2>&1
trap 'status=$?; printf "%s\n" "$status" > "$OUT/compile.exit"' EXIT
date -u
printf 'STATIC_COMPILATION_ONLY VERSION %s\n' "$VERSION"
sha256sum "$SOURCE" "$WORK/ns_spmm.h" "$WORK/CMakeLists.txt" > "$OUT/source-sha256.txt"
cat "$OUT/source-sha256.txt"
HIPCC="$(command -v hipcc)"
"$HIPCC" --version
FLAGS=(-O3 -DNDEBUG -std=gnu++17 --offload-arch=gfx906
       -mllvm -amdgpu-early-inline-all=true -mllvm -amdgpu-function-calls=false)
printf '%s\n' "${FLAGS[@]}" > "$OUT/frontend-flags.txt"
run() { printf 'COMMAND'; printf ' %q' "$@"; printf '\n'; "$@"; }
run "$HIPCC" "${FLAGS[@]}" -I "$WORK" --genco "$SOURCE" -o "$OUT/solution-gfx906.co"
run "$HIPCC" "${FLAGS[@]}" -I "$WORK" --genco -S "$SOURCE" -o "$OUT/solution-gfx906.s"
BUNDLER="$(command -v clang-offload-bundler || true)"
if [ -n "$BUNDLER" ]; then
    "$BUNDLER" --version > "$OUT/bundler-version.txt" 2>&1 || true
    # Older DTK uses plural -inputs/-outputs; all commands and failures retained.
    if run "$BUNDLER" -type=o -list -inputs="$OUT/solution-gfx906.co" > "$OUT/bundle-targets.txt" 2> "$OUT/bundle-list.stderr"; then
        TARGET="$(awk '/gfx906/ && /amdgcn/ {print $0; exit}' "$OUT/bundle-targets.txt")"
        if [ -n "$TARGET" ]; then
            if run "$BUNDLER" -type=o -unbundle -targets="$TARGET" -inputs="$OUT/solution-gfx906.co" -outputs="$OUT/unbundled-gfx906.co" > "$OUT/bundle-extract.log" 2>&1; then
                printf 'UNBUNDLED_TARGET %s\n' "$TARGET"
            else
                printf 'Bundler extraction failed; retain raw codeobject/assembly.\n' >> "$OUT/limitations.txt"
            fi
        fi
    else
        printf 'Bundler list failed; retain raw codeobject/assembly.\n' >> "$OUT/limitations.txt"
    fi
else
    printf 'Existing clang-offload-bundler unavailable.\n' >> "$OUT/limitations.txt"
fi
# Use binary header only to choose a valid ELF for auxiliary inspection.
OBJECT="$OUT/solution-gfx906.co"
if [ -s "$OUT/unbundled-gfx906.co" ]; then OBJECT="$OUT/unbundled-gfx906.co"; fi
ELF=0
if python3 - "$OBJECT" <<'PY'
from pathlib import Path
import sys
raise SystemExit(0 if Path(sys.argv[1]).read_bytes()[:4] == b'\x7fELF' else 1)
PY
then ELF=1; else printf 'Object inspector input is not ELF; use assembly metadata.\n' >> "$OUT/limitations.txt"; fi
OBJDUMP="$(command -v llvm-objdump || true)"
READELF="$(command -v llvm-readelf || true)"
READOBJ="$(command -v llvm-readobj || true)"
if [ -n "$OBJDUMP" ] && [ "$ELF" = 1 ]; then
    "$OBJDUMP" --version > "$OUT/objdump-version.txt" 2>&1 || true
    if ! run "$OBJDUMP" --disassemble --mcpu=gfx906 "$OBJECT" > "$OUT/disassembly.txt" 2> "$OUT/disassembly.stderr"; then
        printf 'Existing llvm-objdump disassembly failed.\n' >> "$OUT/limitations.txt"
    fi
    if ! run "$OBJDUMP" --syms "$OBJECT" > "$OUT/symbols.txt" 2> "$OUT/symbols.stderr"; then
        printf 'Existing llvm-objdump symbol dump failed.\n' >> "$OUT/limitations.txt"
    fi
else
    printf 'Object disassembly unavailable; compiler assembly retained.\n' >> "$OUT/limitations.txt"
fi
if [ -n "$READELF" ] && [ "$ELF" = 1 ]; then
    "$READELF" --version > "$OUT/readelf-version.txt" 2>&1 || true
    if ! run "$READELF" --file-header --section-headers --notes --wide "$OBJECT" > "$OUT/readelf.txt" 2> "$OUT/readelf.stderr"; then
        printf 'Existing llvm-readelf failed.\n' >> "$OUT/limitations.txt"
    fi
else
    printf 'Existing llvm-readelf inspection unavailable.\n' >> "$OUT/limitations.txt"
fi
if [ -n "$READOBJ" ] && [ "$ELF" = 1 ]; then
    "$READOBJ" --version > "$OUT/readobj-version.txt" 2>&1 || true
    if ! run "$READOBJ" --notes "$OBJECT" > "$OUT/readobj-notes.txt" 2> "$OUT/readobj.stderr"; then
        printf 'Existing llvm-readobj notes failed.\n' >> "$OUT/limitations.txt"
    fi
else
    printf 'Existing llvm-readobj notes unavailable.\n' >> "$OUT/limitations.txt"
fi
# DTK may bundle text assembly; metadata parser scans all device sections directly.
if ! run python3 "$ROOT/tools/summarize_codegen.py" "$OUT"; then
    printf 'Compiler .s metadata parsing failed; retained raw output.\n' >> "$OUT/limitations.txt"
fi
sha256sum -c "$OUT/source-sha256.txt"
sha256sum "$OUT/solution-gfx906.co" "$OUT/solution-gfx906.s" > "$OUT/output-sha256.txt"
if [ -f "$OUT/limitations.txt" ]; then cat "$OUT/limitations.txt"; fi
printf 'CODEGEN_COMPLETE %s\n' "$VERSION"
