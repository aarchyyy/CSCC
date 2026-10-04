#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
for pair in 'package /root/private_data/cscc-problem2-20261003-113747/package' 'regression-data /root/private_data/cscc-p2-next-round-20261003-085852/custom-data'; do
 read -r name target <<< "$pair"
 test -d "$target"
 if [ -L "$name" ]; then test "$(readlink "$name")" = "$target"; else test ! -e "$name"; ln -s "$target" "$name"; fi
done
python3 tools/check_manifest.py package source-manifest.json
python3 tools/check_manifest.py data data/sha256-manifest.json
python3 tools/check_manifest.py regression-data regression-sha256-manifest.json
if [ ! -d machine-tools ]; then bash tools/discover_machine_tools.sh; fi
