#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"
for VERSION in p4_control composite_r2p4_dual4 composite_r2p4_dual4_splitodd; do
 if [[ "$VERSION" != p4_control ]]; then
  bash tools/build_check_stage3.sh "$VERSION" composition 50
 else
  bash tools/panel.sh "$VERSION" tuning composition-control-tuning 50
 fi
 if [[ "$VERSION" != p4_control ]]; then bash tools/panel.sh "$VERSION" tuning composition-tuning 50; fi
 bash tools/panel.sh "$VERSION" regression-tuning composition-reg-tuning 50
 bash tools/panel.sh "$VERSION" regression-holdout composition-reg-holdout 50
 bash tools/panel.sh "$VERSION" diagnostics/tails composition-tails 50
 bash tools/panel.sh "$VERSION" diagnostics/wide composition-wide 50
 if [[ "$VERSION" != p4_control ]]; then bash tools/extract_actual.sh "$VERSION"; fi
done
printf 'COMPOSITION_SCREEN_COMPLETE; holdout not opened\n'
