#!/usr/bin/env bash
set -euo pipefail
TASK_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "$TASK_ROOT/logs" "$TASK_ROOT/bin"
exec > >(tee "$TASK_ROOT/logs/baseline-default.log") 2>&1
trap 'status=$?; printf "%s\n" "$status" > "$TASK_ROOT/logs/baseline-default.exit"' EXIT
date -u
printf 'ENVIRONMENT\n'
hipcc --version
cmake --version
rocm-smi
printf 'EXISTING CMAKE (read only; not used)\n'
cat /work/home/scnros34z4/第二题/测试代码/CMakeLists.txt
python3 "$TASK_ROOT/tools/check_manifest.py" "$TASK_ROOT/package" "$TASK_ROOT/source-manifest.json"
printf 'DEVICE PROBE\n'
hipcc -std=c++17 "$TASK_ROOT/tools/device_probe.hip" -o "$TASK_ROOT/bin/device_probe"
"$TASK_ROOT/bin/device_probe"
printf 'ORIGINAL PUBLIC ENTRY\n'
cd "$TASK_ROOT/package/测试代码"
bash run_all.sh
printf 'BUILD FLAGS\n'
find build -name '*flags*' -type f -exec cat {} \;
python3 "$TASK_ROOT/tools/check_manifest.py" "$TASK_ROOT/package" "$TASK_ROOT/source-manifest.json"
