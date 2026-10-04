#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
python3 tools/check_manifest.py data data/sha256-manifest.json
python3 tools/check_manifest.py regression-data regression-sha256-manifest.json
bash tools/panel.sh p4_control tuning phase2-control-tuning 50
bash tools/panel.sh p4_control regression-tuning phase2-control-reg-tuning 50
bash tools/panel.sh p4_control regression-holdout phase2-control-reg-holdout 50
# Execute only after stage1 evidence review; holdout is deliberately absent.
for VERSION in adj4_p1 adj4_p2 adj4_p4 dual4_p1 dual4_rollp2 dual4_csrp2; do
 bash tools/build_check.sh "$VERSION" phase2 50
 bash tools/panel.sh "$VERSION" tuning phase2-tuning 50
 bash tools/panel.sh "$VERSION" regression-tuning phase2-reg-tuning 50
 bash tools/panel.sh "$VERSION" regression-holdout phase2-reg-holdout 50
 bash tools/panel.sh "$VERSION" diagnostics/tails phase2-tails 50
 if [[ "$VERSION" == dual4* ]]; then bash tools/panel.sh "$VERSION" diagnostics/wide phase2-wide 50; fi
 if bash tools/extract_actual.sh "$VERSION"; then :; else printf 'AUXILIARY_EXTRACTION_UNAVAILABLE %s\n' "$VERSION"; fi
done
printf 'PHASE2_SCREEN_COMPLETE; no promotion or holdout opening performed\n'
