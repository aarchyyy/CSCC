#!/usr/bin/env bash
# Static gfx906 compilation only: never launches a GPU kernel.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VERSION="${1:?version}"
[[ "$VERSION" =~ ^[A-Za-z0-9_-]+$ ]] || { echo 'Invalid version name' >&2; exit 2; }
WORK="$ROOT/versions/$VERSION/测试代码"
SOURCE="$WORK/solution_template.hip"
OUT="$ROOT/codegen/$VERSION"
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
# --genco is the documented HIP device code-object compilation interface.
# The only architecture difference from the measured multiarch CMake build is
# retaining just its gfx906 image for easier inspection; frontend flags match.
run "$HIPCC" "${FLAGS[@]}" -I "$WORK" --genco "$SOURCE" -o "$OUT/solution-gfx906.co"
run "$HIPCC" "${FLAGS[@]}" -I "$WORK" --genco -S "$SOURCE" -o "$OUT/solution-gfx906.s"
OBJDUMP="$(command -v llvm-objdump || true)"
READELF="$(command -v llvm-readelf || true)"
READOBJ="$(command -v llvm-readobj || true)"
if [ -n "$OBJDUMP" ]; then
    "$OBJDUMP" --version > "$OUT/objdump-version.txt"
    run "$OBJDUMP" --disassemble --mcpu=gfx906 "$OUT/solution-gfx906.co" > "$OUT/disassembly.txt"
    run "$OBJDUMP" --syms "$OUT/solution-gfx906.co" > "$OUT/symbols.txt"
else
    printf 'Existing llvm-objdump unavailable; raw compiler assembly retained.\n' > "$OUT/objdump-unavailable.txt"
fi
if [ -n "$READELF" ]; then
    "$READELF" --version > "$OUT/readelf-version.txt"
    run "$READELF" --file-header --section-headers --notes --wide "$OUT/solution-gfx906.co" > "$OUT/readelf.txt"
else
    printf 'Existing llvm-readelf unavailable.\n' > "$OUT/readelf-unavailable.txt"
fi
if [ -n "$READOBJ" ]; then
    "$READOBJ" --version > "$OUT/readobj-version.txt"
    run "$READOBJ" --notes "$OUT/solution-gfx906.co" > "$OUT/readobj-notes.txt"
else
    printf 'Existing llvm-readobj unavailable; compiler metadata retained.\n' > "$OUT/readobj-unavailable.txt"
fi
run python3 "$ROOT/tools/summarize_codegen.py" "$OUT"
sha256sum -c "$OUT/source-sha256.txt"
sha256sum "$OUT/solution-gfx906.co" "$OUT/solution-gfx906.s" > "$OUT/output-sha256.txt"
printf 'CODEGEN_COMPLETE %s\n' "$VERSION"
