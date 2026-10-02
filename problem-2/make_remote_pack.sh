#!/usr/bin/env bash
# make_remote_pack.sh —— 打出"上传给远程 DCU 容器"的包
#
# 为什么要有这个脚本：远程轮次昂贵，而每轮要传的文件是固定的一组。
# 手敲文件列表迟早会漏一个（漏了 test_spmm.hip 就会在远程编译失败，
# 白白烧掉一轮）。这里把清单固化下来，并在打包后立刻回读校验。
#
# 用法：
#   bash make_remote_pack.sh
#   PACK=/tmp/x.tar.gz bash make_remote_pack.sh
#
# 注意：包内是相对路径（不含顶层目录），远程需解压进 ~/problem-2 之类的目录。
# 数据集 *.bin 不打进去 —— 体积大且由 generate_dataset.py --seed 0 确定性重建，
# run_all.sh 会在远程就地重生成。

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"     # problem-2/
PACK="${PACK:-$(cd "$HERE/.." && pwd)/ns_spmm_remote.tar.gz}"

FILES=(
  "交付包/Makefile"
  "交付包/submission/solution_template.hip"
  "交付包/test/test_contract.hip"
  "交付包/bench/run_all.sh"
  "交付包/bench/probe_device.hip"
  "交付包/bench/ab_variants.sh"
  "测试代码/ns_spmm.h"
  "测试代码/test_spmm.hip"
  "数据集/generate_dataset.py"
)

missing=0
for f in "${FILES[@]}"; do
  [[ -f "$HERE/$f" ]] || { echo "[FATAL] 缺文件: $f" >&2; missing=1; }
done
(( missing == 0 )) || exit 2

# 提交物里不得出现可执行文件/编译产物：打包前先确认清单里没有被误加进来的东西
tar czf "$PACK" -C "$HERE" "${FILES[@]}"

echo "已生成 $PACK ($(du -h "$PACK" | cut -f1))"
echo "包内清单（${#FILES[@]} 个文件，回读校验）："
tar tzf "$PACK" | sed 's/^/  /'

# 回读校验：打包成功不等于内容对。逐个比对大小，抓"同名但被截断/替换"的情况。
bad=0
while IFS= read -r entry; do
  [[ -f "$HERE/$entry" ]] || continue
  if ! tar xzf "$PACK" -O "$entry" 2>/dev/null | cmp -s - "$HERE/$entry"; then
    echo "[FATAL] 回读不一致: $entry" >&2
    bad=1
  fi
done < <(tar tzf "$PACK")
(( bad == 0 )) || exit 1
echo "回读校验通过：包内内容与工作区逐个字节一致"
