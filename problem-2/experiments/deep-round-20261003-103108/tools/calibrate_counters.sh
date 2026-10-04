#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"
OUT="$ROOT/profiling/calibration-v1-single"; test ! -e "$OUT"; mkdir -p "$OUT"
exec > >(tee "$OUT/build-and-summary.log") 2>&1
trap 'status=$?; printf "%s\n" "$status" > "$OUT/build-and-summary.exit"' EXIT
python3 tools/prepare_counter_calibration.py p4_control
cmake -S versions/p4_control/calibrate-src -B versions/p4_control/calibrate-build -DCMAKE_BUILD_TYPE=Release
cmake --build versions/p4_control/calibrate-build -j2
cat versions/p4_control/calibrate-build/CMakeFiles/counter_calibrate.dir/flags.make
EXE="$ROOT/versions/p4_control/calibrate-build/counter_calibrate"
sha256sum "$EXE" "$ROOT/validation/counter_calibrate.hip" > "$OUT/inputs-sha256.txt"
for size in 64 256; do
 "$EXE" "$size" > "$OUT/unprofiled-$size.log" 2>&1
 printf '0\n' > "$OUT/unprofiled-$size.exit"
done
for metric in FetchSize WriteSize L2CacheHit VALUUtilization; do
 for size in 64 256; do
  dir="$OUT/$metric-$size"; mkdir "$dir"
  printf 'pmc : %s\ngpu: 0\nkernel: counter_stream_copy\n' "$metric" > "$dir/input.txt"
  date -u; rocm-smi
  if (cd "$dir"; /opt/dtk/rocprofiler/bin/rocprof -i "$dir/input.txt" -o "$dir/results.csv" "$EXE" "$size") > "$dir/run.log" 2>&1; then
   printf '0\n' > "$dir/run.exit"
  else
   status=$?; printf '%s\n' "$status" > "$dir/run.exit"
   printf 'CALIBRATION_METRIC_UNAVAILABLE metric=%s size=%s status=%s\n' "$metric" "$size" "$status"
  fi
 done
done
sha256sum -c "$OUT/inputs-sha256.txt"
printf 'COUNTER_CALIBRATION_SAMPLING_COMPLETE\n'
