#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"
VERSION=composite_r2p4_dual4_coop
bash tools/build_check_stage3.sh "$VERSION" coop-composition 50
LOG="$ROOT/logs/$VERSION-numerical-full.log"; test ! -e "$LOG"
if "$ROOT/versions/$VERSION/stage3_validate-build/stage3_validate" $(for FILE in "$ROOT/numerics"/*.bin; do printf -- '--dataset %s ' "$FILE"; done) > "$LOG" 2>&1; then
 printf '0\n' > "${LOG%.log}.exit"
else
 status=$?; printf '%s\n' "$status" > "${LOG%.log}.exit"; cat "$LOG"; exit "$status"
fi
cat "$LOG"
for PANEL in tuning regression-tuning regression-holdout diagnostics/tails diagnostics/wide; do
 LABEL="${PANEL//\//-}"
 bash tools/panel.sh "$VERSION" "$PANEL" "coop-composition-$LABEL" 50
done
bash tools/extract_actual.sh "$VERSION"
printf 'COOP_COMPOSITION_SCREEN_COMPLETE; holdout not opened\n'
