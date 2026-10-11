set -euo pipefail
test "$(id -un)" = scnuz0kitg
test "$HOME" = /work/home/scnuz0kitg
NS=account-1501687613687808-95ca83b5
KC="$HOME/.kube/20078-k8s1/$NS/config"
mapfile -t PODS < <(kubectl --kubeconfig="$KC" get pods -n "$NS" --no-headers -o custom-columns=NAME:.metadata.name,PHASE:.status.phase | awk '$1 ~ /^cgrp-pb390dgk-/ && $2 == "Running" {print $1}')
test "${#PODS[@]}" -eq 1
printf 'LOGIN_USER=%s LOGIN_HOST=%s POD=%s\n' "$(id -un)" "$(hostname)" "${PODS[0]}"
ls -ld "$HOME/CSCC" "$HOME/CSCC/CSCC.tar.gz"
df -h "$HOME/CSCC"
kubectl --kubeconfig="$KC" get pod -n "$NS" "${PODS[0]}" -o 'jsonpath={range .spec.containers[*]}CONTAINER={.name} IMAGE={.image}{"\n"}{range .volumeMounts[*]}MOUNT={.mountPath} VOLUME={.name}{"\n"}{end}{end}'
kubectl --kubeconfig="$KC" exec -n "$NS" -c xiandaobei "${PODS[0]}" -- bash -lc '
set -euo pipefail
hostname; whoami; pwd
for c in hipcc cmake python3; do command -v "$c"; done
hipcc --version
cmake --version
python3 --version
python3 -c "import json,torch; print(json.dumps(dict(torch=torch.__version__,hip=torch.version.hip,available=torch.cuda.is_available(),devices=torch.cuda.device_count(),device=torch.cuda.get_device_name(0),properties=str(torch.cuda.get_device_properties(0))),ensure_ascii=False)); assert torch.cuda.is_available()"
ls -ld /root/private_data/CSCC /root/private_data/CSCC/CSCC.tar.gz
df -h /root/private_data/CSCC
command -v rocm-smi >/dev/null && rocm-smi --showproductname --showuse --showmeminfo vram || true
'
PROBE=$(mktemp "$HOME/CSCC/.p2-mount-probe.XXXXXX")
TOKEN="p2-public-mount-check-$(date +%s)-$$"
trap 'rm -f -- "$PROBE"' EXIT
printf '%s\n' "$TOKEN" > "$PROBE"
CONTAINER_PROBE="/root/private_data/CSCC/${PROBE##*/}"
READBACK=$(kubectl --kubeconfig="$KC" exec -n "$NS" -c xiandaobei "${PODS[0]}" -- cat "$CONTAINER_PROBE")
test "$READBACK" = "$TOKEN"
printf 'MOUNT_PROBE=PASS %s -> %s\n' "$PROBE" "$CONTAINER_PROBE"
