#!/bin/bash
set -u
KC=/work/home/scnuz0kitg/.kube/20078-k8s1/account-1501687613687808-95ca83b5/config
NS=account-1501687613687808-95ca83b5
POD=cgrp-pb390dgk-6f4c766c76-9j4lz
export KUBECONFIG="$KC"
AD=/work/home/scnuz0kitg/p2_analysis
TD=/work/home/scnuz0kitg/第二题/测试代码

kubectl exec "$POD" -c xiandaobei -n "$NS" -- /bin/bash -lc '
AD=/work/home/scnuz0kitg/p2_analysis
TD=/work/home/scnuz0kitg/第二题/测试代码
cd "$AD" || exit 1

echo "=== 编译 hwprobe2 ==="
hipcc -O3 -std=c++17 --offload-arch=gfx906 hwprobe2.hip solution_template.hip -I"$TD" -o hwprobe2 2>&1 | grep -E "error|Error" | head -20
if [ ! -x hwprobe2 ]; then echo "BUILD_FAILED"; exit 1; fi
echo OK

echo
echo "=== 运行 ==="
./hwprobe2 2>&1

echo
echo "=== 寄存器占用（决定每 CU 能放几个块） ==="
rm -rf regs && mkdir -p regs && cd regs
cp "$TD/solution_template.hip" .
cp "$TD/ns_spmm.h" .
hipcc -O3 -std=c++17 --offload-arch=gfx906 -c --save-temps solution_template.hip -o st.o 2>&1 | grep -E "error" | head -5
ls -la
for f in *.s; do
  [ -f "$f" ] || continue
  echo "--- $f ---"
  grep -oE "\.?(vgpr|sgpr)_count: *[0-9]+" "$f" | head -20
  grep -oE "\.name: *[A-Za-z0-9_<>]+" "$f" | head -20
done
'
echo "EXIT=$?"
