#!/bin/bash
set -u
KC=/work/home/scnuz0kitg/.kube/20078-k8s1/account-1501687613687808-95ca83b5/config
NS=account-1501687613687808-95ca83b5
POD=cgrp-pb390dgk-6f4c766c76-9j4lz
export KUBECONFIG="$KC"

kubectl exec "$POD" -c xiandaobei -n "$NS" -- /bin/bash -lc '
AD=/work/home/scnuz0kitg/p2_analysis
TD=/work/home/scnuz0kitg/第二题/测试代码
DS=/work/home/scnuz0kitg/第二题/数据集
cd "$AD" || exit 1

echo "=== 编译 hwprobe5 ==="
hipcc -O3 -std=c++17 --offload-arch=gfx906 hwprobe5.hip solution_template.hip -I"$TD" -o hwprobe5 2>&1 | grep -E "error" | head -30
if [ ! -x hwprobe5 ]; then echo BUILD_FAILED; exit 1; fi
echo OK
echo
./hwprobe5 "$DS" 2>&1
'
echo "EXIT=$?"
