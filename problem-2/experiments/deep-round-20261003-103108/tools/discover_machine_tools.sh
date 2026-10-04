#!/usr/bin/env bash
# No GPU work, no installation, no device reset. Inventory existing capabilities.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/machine-tools"
test ! -e "$OUT"; mkdir "$OUT"
exec > >(tee "$OUT/discovery.log") 2>&1
trap 'status=$?; printf "%s\n" "$status" > "$OUT/discovery.exit"' EXIT
date -u
for name in rocprof rocprofv2 rocprofv3 roctracer rocprofiler-compute rocprof-compute \
    clang-offload-bundler llvm-objcopy llvm-objdump llvm-readobj llvm-readelf; do
  printf 'PATH_TOOL %s ' "$name"
  command -v "$name" || true
done
for prefix in /opt/dtk /opt/rocm; do
  if [ -d "$prefix" ]; then
    find "$prefix" -maxdepth 5 -type f \( \
      -name '*rocprof*' -o -name '*roctracer*' -o -name '*metrics*.xml' \
      -o -name '*gfx*counter*.xml' -o -name '*counter*.yaml' \
      -o -name 'librocsparse*' -o -name '*rocsparse*' -o -name '*occupancy*.h' \
      -o -name '*occupancy*.hpp' \) -print
  fi
done | sort > "$OUT/existing-tool-files.txt"
cat "$OUT/existing-tool-files.txt"
for name in rocprof rocprofv2 rocprofv3; do
  tool="$(command -v "$name" || true)"
  if [ -z "$tool" ]; then
    for path in "/opt/dtk/bin/$name" "/opt/dtk/rocprofiler/bin/$name" "/opt/rocm/bin/$name"; do
      if [ -x "$path" ]; then tool="$path"; break; fi
    done
  fi
  if [ -n "$tool" ]; then
    printf 'DISCOVERED_PROFILER %s\n' "$tool"
    "$tool" --help > "$OUT/$name-help.txt" 2>&1 || true
  fi
done
printf 'DISCOVERY_COMPLETE no_gpu_work\n'
