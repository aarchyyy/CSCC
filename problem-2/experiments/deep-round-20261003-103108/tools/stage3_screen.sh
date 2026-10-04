#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"
bash tools/build_check_stage3.sh p4_control phase3-control 50
for VERSION in regs2_p2 regs2_p4 regs4_p2 coop_regs_shuffle coop_regs_lds block_split_p8; do
 # Numerical/guard/stream failure rejects candidate and preserves all evidence.
 if ! bash tools/build_check_stage3.sh "$VERSION" phase3 50; then
  printf 'PHASE3_CORRECTNESS_OR_BUILD_REJECT %s\n' "$VERSION"
  continue
 fi
 bash tools/panel.sh "$VERSION" tuning phase3-tuning 50
 bash tools/panel.sh "$VERSION" regression-tuning phase3-reg-tuning 50
 bash tools/panel.sh "$VERSION" regression-holdout phase3-reg-holdout 50
 bash tools/panel.sh "$VERSION" diagnostics/tails phase3-tails 50
 if [[ "$VERSION" == coop* || "$VERSION" == block* ]]; then bash tools/panel.sh "$VERSION" diagnostics/wide phase3-wide 50; fi
 if bash tools/extract_actual.sh "$VERSION"; then :; else printf 'AUXILIARY_EXTRACTION_UNAVAILABLE %s\n' "$VERSION"; fi
done
printf 'PHASE3_SCREEN_COMPLETE; holdout not opened\n'
