#!/bin/bash
set -u
KC=/work/home/scnuz0kitg/.kube/20078-k8s1/account-1501687613687808-95ca83b5/config
NS=account-1501687613687808-95ca83b5
POD=cgrp-pb390dgk-6f4c766c76-9j4lz
export KUBECONFIG="$KC"
AD=/work/home/scnuz0kitg/p2_analysis
TD=/work/home/scnuz0kitg/第二题/测试代码
DD=/work/home/scnuz0kitg/第二题/数据集

cp "$TD/solution_template.hip" "$AD/solution_template.hip"
mkdir -p "$AD"

kubectl exec "$POD" -c xiandaobei -n "$NS" -- /bin/bash -lc '
AD=/work/home/scnuz0kitg/p2_analysis
TD=/work/home/scnuz0kitg/第二题/测试代码
DD=/work/home/scnuz0kitg/第二题/数据集
cd "$AD" || exit 1
echo "=== 编译 ==="
hipcc -O3 -std=c++17 --offload-arch=gfx906 hwprobe.hip solution_template.hip -I"$TD" -o hwprobe 2>&1 | tail -15
if [ ! -x hwprobe ]; then echo "BUILD_FAILED"; exit 1; fi
echo "OK: $(ls -la hwprobe | awk "{print \$5}") bytes"
echo
echo "=== 运行 ==="
./hwprobe "$DD"/block_1024x1024x256_d25.bin \
          "$DD"/extreme_2048x2048x512_d1pct.bin \
          "$DD"/longtail_1024x1024x256_d5.bin \
          "$DD"/misaligned_250x130x40_d30.bin \
          "$DD"/uniform_1024x1024x256_d50.bin \
          "$DD"/uniform_2048x2048x512_d10.bin 2>&1
'
echo "EXIT=$?"
