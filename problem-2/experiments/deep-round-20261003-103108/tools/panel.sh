#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VERSION="${1:?version}"; PANEL="${2:?panel}"; LABEL="${3:?label}"; ITERS="${4:-50}"
[[ "$PANEL" != *..* ]]
WORK="$ROOT/versions/$VERSION"; LOG="$ROOT/logs/$VERSION-$LABEL.log"
test ! -e "$LOG"
exec > >(tee "$LOG") 2>&1
trap 'status=$?; printf "%s\n" "$status" > "${LOG%.log}.exit"' EXIT
date -u; rocm-smi
printf 'VERSION %s PANEL %s ITERS %s\n' "$VERSION" "$PANEL" "$ITERS"
cmp "$WORK/测试代码/solution_template.hip" "$ROOT/candidates/$VERSION.hip"
sha256sum "$WORK/测试代码/solution_template.hip"
DATA_DIR="$ROOT/data/$PANEL"
if [[ "$PANEL" == regression-tuning || "$PANEL" == regression-holdout ]]; then DATA_DIR="$ROOT/regression-data/${PANEL#regression-}"; fi
args=(); for file in "$DATA_DIR"/*.bin; do args+=(--dataset "$file"); done
"$WORK/deep_validate-build/deep_validate" "${args[@]}"
printf 'CUSTOM_PRECISION_PANEL %s\n' "$PANEL"
"$WORK/precision_bench-build/precision_bench" "$ITERS" "$DATA_DIR"/*.bin
