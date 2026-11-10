#!/usr/bin/env bash
set -euo pipefail
cd /root/audit_1107_20261110/remote_bundle
python3 -u hip_operator_finite_probe.py --root /root/audit_1107_20261110/remote_bundle --out hip-operator-finite.json > hip-operator-finite.log 2>&1
