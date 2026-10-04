#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"
for VERSION in p4_control dual4_p1; do
 FILTER=csr_register_tile
 if [[ "$VERSION" == dual4_p1 ]]; then FILTER=csr_dual4_p1; fi
 for M in 512 2048; do
  FILE="$ROOT/data/diagnostics/wide/wide_M${M}_K2048_d205.bin"
  for METRIC in FetchSize L2CacheHit VALUUtilization; do
   bash tools/profile_once.sh "$VERSION" "single-M$M" "$METRIC" "$FILE" "$FILTER"
  done
 done
done
printf 'SINGLE_METRIC_RESPONSE_COMPLETE\n'
