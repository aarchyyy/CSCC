#!/usr/bin/env bash
set -euo pipefail
TASK_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VERSION="${1:?version}"
ROUND="${2:?round}"
ITERS="${3:-200}"
WORK="$TASK_ROOT/versions/$VERSION"
LOG="$TASK_ROOT/logs/$VERSION-n40-r$ROUND.log"
[[ "$VERSION" =~ ^[A-Za-z0-9_-]+$ && "$ROUND" =~ ^[1-9][0-9]*$ && "$ITERS" =~ ^[1-9][0-9]*$ ]]
if [[ -e "$LOG" || -e "${LOG%.log}.exit" ]]; then
    echo 'Refusing to overwrite an existing N40 diagnostic round.' >&2
    exit 2
fi
mkdir -p "$TASK_ROOT/logs"
exec > >(tee "$LOG") 2>&1
trap 'status=$?; printf "%s\n" "$status" > "${LOG%.log}.exit"' EXIT
date -u
printf 'N40 VERSION=%s ROUND=%s ITERS=%s\n' "$VERSION" "$ROUND" "$ITERS"
sha256sum "$WORK/测试代码/solution_template.hip" "$WORK/测试代码/CMakeLists.txt" "$WORK/测试代码/test_spmm.hip" "$TASK_ROOT/validation/n40_diagnostic.hip"
python3 "$TASK_ROOT/tools/prepare_n40.py" "$VERSION"
cmake -S "$WORK/n40-src" -B "$WORK/n40-build" -DCMAKE_BUILD_TYPE=Release
cmake --build "$WORK/n40-build" -j2
cat "$WORK/n40-build/CMakeFiles/n40_diagnostic.dir/flags.make"
EXE="$WORK/n40-build/n40_diagnostic"
sha256sum "$EXE"
N40="$WORK/数据集/misaligned_250x130x40_d30.bin"
FILES=("$WORK/数据集"/*.bin)
[[ -f "$N40" && ${#FILES[@]} -eq 6 ]]
# Rotate preparation and file-count order across process rounds to avoid a
# fixed first/last mode. Every invocation is a separate process, same binary.
if (( ROUND % 2 == 1 )); then
    MODES=(single-no-correct multi-pre-correct single-pre-correct multi-no-correct)
else
    MODES=(multi-no-correct single-pre-correct multi-pre-correct single-no-correct)
fi
for mode in "${MODES[@]}"; do
    printf 'N40_MODE %s\n' "$mode"
    if [[ "$mode" == *-pre-correct ]]; then
        preparation=--pre-correct
    else
        preparation=--no-correct
    fi
    if [[ "$mode" == single-* ]]; then
        "$EXE" --iters "$ITERS" "$preparation" "$N40"
    else
        "$EXE" --iters "$ITERS" "$preparation" "${FILES[@]}"
    fi
done
