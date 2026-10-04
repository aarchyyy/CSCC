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

echo "=== 编译 hwprobe4 ==="
hipcc -O3 -std=c++17 --offload-arch=gfx906 hwprobe4.hip solution_template.hip -I"$TD" -o hwprobe4 2>&1 | grep -E "error" | head -30
if [ ! -x hwprobe4 ]; then echo BUILD_FAILED; exit 1; fi
echo OK
echo

echo "=== 运行 ==="
./hwprobe4 "$DS" 2>&1

echo
echo "=== 寄存器占用（解释 dual4 展开为何变慢） ==="
rm -rf regs4 && mkdir -p regs4 && cd regs4
cp ../hwprobe4.hip .
cp "$TD/ns_spmm.h" .
hipcc -O3 -std=c++17 --offload-arch=gfx906 -c --save-temps hwprobe4.hip -o st.o 2>&1 | grep -E "error" | head -5
for f in *.s; do
  [ -f "$f" ] || continue
  echo "--- $f ---"
  echo "[names]";  grep -oE "\.name: *[A-Za-z0-9_<>]+" "$f" | cut -d: -f2 | head -40
  echo "[VGPR]";    grep -oE "\.?(vgpr)_count: *[0-9]+" "$f" | grep -oE "[0-9]+" | head -40
  echo "[SGPR]";    grep -oE "\.?(sgpr)_count: *[0-9]+" "$f" | grep -oE "[0-9]+" | head -40
done
'
echo "EXIT=$?"
