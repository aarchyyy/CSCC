#!/usr/bin/env bash
# Reproduce the exact tail-filter/pass-word logic, without GPU or edited sources.
set -uo pipefail
fake_builtin() {
  printf '  正确性: FAIL  (max_abs_err=1)\n'
  printf '  正确性: FAIL  (max_abs_err=1)\n'
  printf '  正确性: FAIL  (max_abs_err=1)\n'
  printf '  正确性: PASS  (max_abs_err=0)\n'
  printf '正确性汇总: 1/4 通过\n'
  return 1
}
out="$(fake_builtin 2>&1 | grep -E '正确性:' | tail -1)"
original_pipeline_status=$?
verdict=FAIL
if [[ "$out" == *PASS* ]]; then verdict=PASS; fi
printf 'original_pipeline_status=%d filtered_verdict=%s retained_line=%s\n' \
  "$original_pipeline_status" "$verdict" "$out"
# Their wrappers discard this failure status and continue to count the word PASS.
exit 0
