#!/usr/bin/env bash
# Phase 1 only: old failed variants are mechanism diagnostics, not new winners.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
rocm-smi
hipcc --version; cmake --version
python3 tools/check_manifest.py package source-manifest.json
python3 tools/check_manifest.py data data/sha256-manifest.json
for VERSION in p4_control diag_force_scalar diag_regs8_p2 diag_regs8_p4; do
 if [[ "$VERSION" != p4_control ]]; then
  bash tools/build_check.sh "$VERSION" phase1 50
  bash tools/panel.sh "$VERSION" diagnostics/tails phase1-tails 50
  bash tools/panel.sh "$VERSION" diagnostics/wide phase1-wide 50
 fi
 # Extraction is auxiliary; retain its failure without discarding valid timing.
 if bash tools/extract_actual.sh "$VERSION"; then :; else
  printf 'AUXILIARY_EXTRACTION_UNAVAILABLE %s\n' "$VERSION"
 fi
 if [[ "$VERSION" == p4_control || "$VERSION" == diag_force_scalar ]]; then
  LOG="logs/$VERSION-phase1-offsets.log"; test ! -e "$LOG"
  files=(data/diagnostics/tails/*_dense_*_n128.bin data/diagnostics/tails/*_multitier_*_n128.bin data/diagnostics/tails/*_dense_*_n256.bin data/diagnostics/tails/*_multitier_*_n256.bin)
  { for offsets in '0 0' '1 0' '0 1' '1 1'; do
      read -r bo co <<< "$offsets"
      "versions/$VERSION/offset_bench-build/offset_bench" 50 "$bo" "$co" "${files[@]}"
    done; } > "$LOG" 2>&1
  printf '0\n' > "${LOG%.log}.exit"
 fi
 if [[ "$VERSION" != diag_force_scalar ]]; then
  python3 tools/prepare_rotation.py "$VERSION"
  cmake -S "versions/$VERSION/rotation-src" -B "versions/$VERSION/rotation-build" -DCMAKE_BUILD_TYPE=Release
  cmake --build "versions/$VERSION/rotation-build" -j2
  for order in 1,2,8 8,2,1; do
   LOG="logs/$VERSION-phase1-rotation-${order//,/-}.log"; test ! -e "$LOG"
   "versions/$VERSION/rotation-build/b_rotation_diagnostic" --iters 50 --replicas "$order" \
    package/数据集/uniform_2048x2048x512_d10.bin \
    data/diagnostics/wide/wide_M1024_K2048_d205.bin \
    data/diagnostics/wide/wide_degree_M1024_K1024_d128.bin \
    data/diagnostics/wide/wide_locality_identity.bin > "$LOG" 2>&1
   printf '0\n' > "${LOG%.log}.exit"
  done
 fi
done
printf 'PHASE1_COMPLETE; review measured evidence before phase2\n'
