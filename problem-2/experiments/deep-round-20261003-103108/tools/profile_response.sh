#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"
# Enumeration intentionally returns 1 in this installed wrapper, but dispatch failures remain real.
/opt/dtk/rocprofiler/bin/rocprof --list-derived > profiling/list-derived.log 2>&1 || test "$?" -eq 1
for VERSION in p4_control diag_regs8_p2 diag_regs8_p4 dual4_p1; do
 FILTER=csr_register_tile
 if [[ "$VERSION" == dual4_p1 ]]; then FILTER=csr_dual4_p1; fi
 for M in 512 2048; do
  FILE="$ROOT/data/diagnostics/wide/wide_M${M}_K2048_d205.bin"
  for GROUP in Fetch_VALU Cache_Stall; do
   if bash tools/profile_group.sh "$VERSION" "M$M" "$GROUP" "$FILE" "$FILTER"; then :; else
    printf 'COUNTER_GROUP_UNAVAILABLE %s M%s %s; see preserved run.exit\n' "$VERSION" "$M" "$GROUP"
   fi
  done
 done
done
printf 'PROFILE_RESPONSE_COMPLETE\n'
