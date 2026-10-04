#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VERSION="${1:?version}"; LABEL="${2:?label}"; GROUP="${3:?group}"; FILE="${4:?bin}"; FILTER="${5:-csr_register_tile}"
case "$GROUP" in Fetch_VALU) METRICS='FetchSize VALUUtilization';; Cache_Stall) METRICS='L2CacheHit MemUnitStalled';; *) exit 2;; esac
OUT="$ROOT/profiling/$VERSION-$LABEL-$GROUP"; test ! -e "$OUT"; mkdir -p "$OUT"
exec > >(tee "$OUT/run.log") 2>&1
trap 'status=$?; printf "%s\n" "$status" > "$OUT/run.exit"' EXIT
EXE="$ROOT/versions/$VERSION/precision_bench-build/precision_bench"
sha256sum "$EXE" "$ROOT/versions/$VERSION/测试代码/solution_template.hip" "$FILE" > "$OUT/inputs-sha256.txt"
cat "$OUT/inputs-sha256.txt"; date -u; rocm-smi
printf 'pmc : %s\ngpu: 0\nkernel: %s\n' "$METRICS" "$FILTER" > "$OUT/input.txt"
printf 'PROFILE_GROUP %s VERSION %s FILE %s scope=instrumented_only\n' "$GROUP" "$VERSION" "$FILE"
cd "$OUT"
/opt/dtk/rocprofiler/bin/rocprof -i "$OUT/input.txt" -o "$OUT/results.csv" "$EXE" 2 "$FILE"
sha256sum -c "$OUT/inputs-sha256.txt"
printf 'PROFILE_GROUP_COMPLETE\n'
