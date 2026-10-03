#!/usr/bin/env bash
# CPU-only negative controls against the untouched teammate contract checker.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SNAPSHOT="$(cd "$HERE/../../origin-snapshot/problem-2" && pwd)"
REPRO_BUILD="${REPRO_BUILD:-/tmp/peer-contract-repro}"
CXX="${CXX:-clang++}"
mkdir -p "$REPRO_BUILD"
for control in all_nan skip_empty_fused; do
  "$CXX" -std=c++17 -O2 -x c++ \
    -I"$SNAPSHOT/仿真/include" -I"$SNAPSHOT/测试代码" \
    "$SNAPSHOT/交付包/test/test_contract.hip" "$HERE/$control.cpp" \
    -o "$REPRO_BUILD/$control"
  set +e
  "$REPRO_BUILD/$control" > "$HERE/$control.log" 2>&1
  status=$?
  set -e
  printf 'negative_control=%s actual_exit=%d expected_rejection_exit_nonzero=1\n' "$control" "$status"
  tail -1 "$HERE/$control.log"
done
