#!/usr/bin/env bash
# Run only in the isolated remote task copy; does not replace any candidate.
set -euo pipefail
TASK_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "$TASK_ROOT/bin" "$TASK_ROOT/logs"
TAG="${1:-negative-controls}"
SUMMARY="$TASK_ROOT/logs/$TAG.log"
if [ -e "$SUMMARY" ]; then
    echo 'Refusing to overwrite negative-control evidence; choose a new tag.' >&2
    exit 2
fi
exec > >(tee "$SUMMARY") 2>&1
trap 'status=$?; printf "%s\n" "$status" > "$TASK_ROOT/logs/$TAG.exit"' EXIT

date -u
printf 'NEGATIVE GPU VALIDATION CONTROLS (expected harness exit=1)\n'
sha256sum "$TASK_ROOT/package/测试代码/ns_spmm.h" \
    "$TASK_ROOT/validation/validate_spmm.hip" \
    "$TASK_ROOT/validation/negative_control.hip"

for mode in 0 1; do
    if [ "$mode" -eq 0 ]; then name=noop; else name=nan; fi
    executable="$TASK_ROOT/bin/$TAG-$name"
    build_log="$TASK_ROOT/logs/$TAG-$name-build.log"
    run_log="$TASK_ROOT/logs/$TAG-$name.log"
    printf 'BUILD negative-%s BAD_MODE=%s\n' "$name" "$mode"
    if hipcc -O3 -std=c++17 --offload-arch=gfx906 -DBAD_MODE="$mode" \
        -I"$TASK_ROOT/package/测试代码" \
        "$TASK_ROOT/validation/negative_control.hip" \
        "$TASK_ROOT/validation/validate_spmm.hip" \
        -o "$executable" > "$build_log" 2>&1; then
        printf '0\n' > "$TASK_ROOT/logs/$TAG-$name-build.exit"
    else
        status=$?
        printf '%s\n' "$status" > "$TASK_ROOT/logs/$TAG-$name-build.exit"
        cat "$build_log"
        printf 'FAIL negative-%s compilation exit=%s\n' "$name" "$status"
        exit "$status"
    fi
    sha256sum "$executable"
    printf 'RUN negative-%s default independent suite\n' "$name"
    if "$executable" > "$run_log" 2>&1; then
        status=0
    else
        status=$?
    fi
    printf '%s\n' "$status" > "$TASK_ROOT/logs/$TAG-$name.exit"
    cat "$run_log"
    if [ "$status" -ne 1 ]; then
        printf 'FAIL negative-%s: expected correctness rejection exit=1, got %s\n' "$name" "$status"
        exit 1
    fi
    # A deliberate corruption must be rejected by the output checker, rather
    # than an unrelated input/device/argument error which also exits with 1.
    if ! python3 - "$run_log" "$mode" <<'PY'
import pathlib
import re
import sys
log = pathlib.Path(sys.argv[1]).read_text()
if not re.search(r"^FAIL case=.*reason=", log, re.MULTILINE):
    print("FAIL negative control: exit=1 without an output-check failure")
    sys.exit(1)
if sys.argv[2] == "1" and "reason=NaN/Inf output or reference" not in log:
    print("FAIL negative-nan: failure did not confirm finite-output rejection")
    sys.exit(1)
PY
    then
        exit 1
    fi
    printf 'PASS negative-%s: deliberate bad GPU output rejected (exit=1)\n' "$name"
done
printf 'NEGATIVE_CONTROLS_PASS controls=2 (noop and NaN; not optimization candidates)\n'
