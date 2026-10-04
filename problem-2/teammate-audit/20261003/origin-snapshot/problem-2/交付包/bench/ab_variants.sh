#!/usr/bin/env bash
# ab_variants.sh — 用同一批数据量出各编译开关的收益/代价
#
# 目的：把"猜瓶颈"换成"量瓶颈"。远程序轮昂贵，所以一轮之内把
#       候选变体全部编出来、全部跑一遍，直接得到响应面。
#
# 用法：
#   bash ab_variants.sh
#   ITERS=50 bash ab_variants.sh
#   VARIANTS="默认:;不切分:-DNS_SPMM_SPLIT_MODE=1" bash ab_variants.sh
#   WITH_DYNAMIC=1 bash ab_variants.sh        # 把 8 个动态帧也纳入
#
# 每个变体都会先过一遍正确性（在第一个数据集上），
# 结果不对的变体直接标 INVALID —— 否则加速比没有意义。

set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PKG="$(cd "$HERE/.." && pwd)"
ROOT="$(cd "$PKG/.." && pwd)"

IMPL="${IMPL:-$PKG/submission/solution_template.hip}"
TEST_DIR="${TEST_DIR:-$ROOT/测试代码}"
DATA_DIR="${DATA_DIR:-$ROOT/数据集}"
HIPCC="${HIPCC:-hipcc}"
ITERS="${ITERS:-50}"
BUILD="${BUILD:-$HERE/_build_ab}"
ARCH_ARG=""
[[ -n "${ARCH:-}" ]] && ARCH_ARG="--offload-arch=$ARCH"

# 变体表：名字:附加编译选项，变体之间用 ; 分隔（不要用空格 —— 选项本身含空格）
# 变体由探针数据定，不是拍脑袋：
#   WARP64 —— 探针实测本卡 warpSize=64，而默认按 32 lane 分组，
#             于是一个硬件 wavefront 被劈成两半、跨两行（分支发散）。
#   U8     —— 真实内核实测 685 GB/s 已高于未展开的 gather 微基准 584 GB/s，
#             说明"展开造独立载入"比"减少总流量"更早见效；加深展开是廉价试探。
#   WPB16  —— 占用率。
#   切分   —— 量出切分路径在均匀行长数据上的净代价（上一轮的推断未获数据支持）。
VARIANTS="${VARIANTS:-默认:;WARP64:-DNS_SPMM_WARP=64;WARP64+U8:-DNS_SPMM_WARP=64 -DNS_SPMM_UNROLL=8;U8:-DNS_SPMM_UNROLL=8;WPB16:-DNS_SPMM_WPB=16;不切分:-DNS_SPMM_SPLIT_MODE=1;强制切分:-DNS_SPMM_SPLIT_MODE=2}"

[[ -f "$IMPL" ]] || { echo "[FATAL] 找不到实现: $IMPL" >&2; exit 2; }
mkdir -p "$BUILD"

# ---- 数据集清单 --------------------------------------------------------------
FILES=()
for f in "$DATA_DIR"/*.bin; do [[ -e "$f" ]] && FILES+=("$f"); done
if [[ "${WITH_DYNAMIC:-0}" == "1" ]]; then
  for f in "$DATA_DIR"/dynamic/*.bin; do [[ -e "$f" ]] && FILES+=("$f"); done
fi
if (( ${#FILES[@]} == 0 )); then
  echo "[FATAL] $DATA_DIR 下没有 .bin，先跑 run_all.sh 生成数据集" >&2
  exit 2
fi

echo "################ A/B 变体实测 ################"
date
echo "IMPL=$IMPL"
echo "ITERS=$ITERS   数据集=${#FILES[@]} 个"
echo

LABELS=()
declare -A RESULT       # RESULT["$variant|$case"] = 加速比
declare -A THROUGHPUT   # 同上，吞吐

IFS=';' read -r -a SPECS <<< "$VARIANTS"
for spec in ${SPECS[@]+"${SPECS[@]}"}; do
  # 无冒号的条目视为"只有名字、无附加选项"
  if [[ "$spec" == *:* ]]; then name="${spec%%:*}"; flags="${spec#*:}"; else name="$spec"; flags=""; fi
  bin="$BUILD/spmm_$name"
  printf '>>> 编译变体 %-14s %s\n' "$name" "$flags"

  if ! $HIPCC $ARCH_ARG -O3 -std=c++17 -I"$TEST_DIR" $flags \
        "$IMPL" "$TEST_DIR/test_spmm.hip" -o "$bin" 2>"$BUILD/$name.log"; then
    LABELS+=("$name (编译失败)"); continue
  fi

  # 先验正确性：拿第一个数据集当哨兵。结果不对就整段跳过 —— 否则加速比没有意义
  verdict="$("$bin" --correctness-only "${FILES[0]}" 2>&1 | grep -E '正确性:' | head -1)"
  if [[ "$verdict" != *PASS* ]]; then
    echo "    [正确性未通过] ${verdict:-无输出} —— 该变体结果不可信，跳过"
    LABELS+=("$name (FAIL)"); continue
  fi
  echo "    正确性 ok"
  LABELS+=("$name")

  for f in "${FILES[@]}"; do
    case_name="$(basename "$f" .bin)"
    out="$("$bin" --bench --iters "$ITERS" "$f" 2>&1 | grep -E '性能:' | head -1)"
    r="$(sed -n 's/.*加速比=\([0-9.]*\)x.*/\1/p' <<<"$out")"
    t="$(sed -n 's/.*吞吐=\([0-9.]*\) GFLOP.*/\1/p' <<<"$out")"
    RESULT["$name|$case_name"]="${r:-NA}"
    THROUGHPUT["$name|$case_name"]="${t:-NA}"
  done
done

# ---- 打印表格 ----------------------------------------------------------------
echo
echo "################ 加速比矩阵（相对官方朴素基线）################"
printf '%-32s' "数据集"
for L in "${LABELS[@]}"; do printf '%14s' "$L"; done
echo

for f in "${FILES[@]}"; do
  case_name="$(basename "$f" .bin)"
  printf '%-32s' "$case_name"
  for L in "${LABELS[@]}"; do
    base="${L%% *}"                    # 去掉 " (编译失败)" 之类的后缀
    printf '%14s' "${RESULT["$base|$case_name"]:-—}"
  done
  echo
done

echo
echo "################ 吞吐矩阵（GFLOP/s）################"
printf '%-32s' "数据集"
for L in "${LABELS[@]}"; do printf '%14s' "$L"; done
echo
for f in "${FILES[@]}"; do
  case_name="$(basename "$f" .bin)"
  printf '%-32s' "$case_name"
  for L in "${LABELS[@]}"; do
    base="${L%% *}"
    printf '%14s' "${THROUGHPUT["$base|$case_name"]:-—}"
  done
  echo
done

echo
echo "变体含义：默认=WARP32/WPB8/U4/按 M 启发式切分"
echo "          WARP64=逻辑 lane 分组宽度改 64（对齐本卡实测 warpSize=64）"
echo "          U8=内循环展开深度 8（默认 4）｜WPB16=每 block 16 个 warp（默认 8）"
echo "          不切分/强制切分=关掉/强制行切分"
echo "注意：每个变体都先过了正确性哨兵，标 FAIL/编译失败的变体其数字不可比"
echo "DONE"
