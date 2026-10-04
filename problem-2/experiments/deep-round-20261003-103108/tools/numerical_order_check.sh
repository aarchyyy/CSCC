#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"
for VERSION in p4_control composite_r2p4_dual4 composite_r2p4_dual4_splitodd; do
 for FILE in "$ROOT/numerics"/*.bin; do
  LABEL="${FILE##*/}"; LABEL="${LABEL%.bin}"
  LOG="$ROOT/logs/$VERSION-numerics-$LABEL.log"; test ! -e "$LOG"
  EXE="$ROOT/versions/$VERSION/stage3_validate-build/stage3_validate"
  if "$EXE" --dataset "$FILE" > "$LOG" 2>&1; then
   printf '0\n' > "${LOG%.log}.exit"
  else
   status=$?; printf '%s\n' "$status" > "${LOG%.log}.exit"
  fi
  printf 'NUMERICAL_ORDER version=%s case=%s exit=%s\n' "$VERSION" "$LABEL" "$(cat "${LOG%.log}.exit")"
  tail -n 3 "$LOG"
 done
done
printf 'NUMERICAL_ORDER_CHECK_COMPLETE; rejected results retained; no performance timing\n'
