#!/bin/bash
set -u
KC=/work/home/scnuz0kitg/.kube/20078-k8s1/account-1501687613687808-95ca83b5/config
NS=account-1501687613687808-95ca83b5
POD=cgrp-pb390dgk-6f4c766c76-9j4lz
export KUBECONFIG="$KC"

kubectl exec "$POD" -c xiandaobei -n "$NS" -- /bin/bash -lc '
AD=/work/home/scnuz0kitg/p2_analysis
TD=/work/home/scnuz0kitg/第二题/测试代码
cd "$AD" || exit 1

echo "=== 编译 hwprobe3 ==="
hipcc -O3 -std=c++17 --offload-arch=gfx906 hwprobe3.hip solution_template.hip -I"$TD" -o hwprobe3 2>&1 | grep -E "error" | head -20
if [ ! -x hwprobe3 ]; then echo BUILD_FAILED; exit 1; fi
echo OK
echo
./hwprobe3 2>&1

echo
echo "=== csr_vector4_tile 反汇编 ==="
OD=$(command -v llvm-objdump || ls /opt/dtk*/llvm/bin/llvm-objdump 2>/dev/null | head -1)
echo "objdump: ${OD:-none}"
if [ -n "${OD:-}" ]; then
  cd regs 2>/dev/null || cd .
  "$OD" -d --mcpu=gfx906 st.o --disassemble-symbols=_ZN12_GLOBAL__N_116csr_vector4_tileEiiPKiS1_PKfS3_Pf 2>/dev/null > v4.asm
  wc -l v4.asm
  echo "--- 助记符直方图 ---"
  grep -oE "^\s+[0-9a-f]+:\s+[0-9a-f ]+\s+\S+" v4.asm | awk "{print \$NF}" | sort | uniq -c | sort -rn | head -25
  echo "--- 前 130 行 ---"
  head -130 v4.asm
fi
'
echo "EXIT=$?"
