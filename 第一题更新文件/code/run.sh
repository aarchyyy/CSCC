#!/usr/bin/env bash
# 一键跑通「基线 + 评测」流程
# 用法：bash run.sh [--quick] [--submission <目录>] [--model <本地模型路径或模型ID>]
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"
BUNDLED_MODEL="$SCRIPT_DIR/models/Qwen2.5-1.5B-Instruct"

SUBMISSION="baseline"
MODEL="${MODEL:-}"
PYTHON="${PYTHON:-python3}"
QUICK=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --submission) SUBMISSION="$2"; shift 2 ;;
    --model)      MODEL="$2";      shift 2 ;;
    --quick)      QUICK=1;          shift ;;
    *) echo "未知参数: $1"; exit 1 ;;
  esac
done

if [[ -z "$MODEL" ]]; then
  for candidate in \
    "$BUNDLED_MODEL" \
    "$HOME/Qwen2.5-1.5B-Instruct" \
    "$SCRIPT_DIR/../models/Qwen2.5-1.5B-Instruct" \
    "/public/SothisAI/learning_center/models/Qwen2.5-1.5B-Instruct"; do
    if [[ -s "$candidate/config.json" ]]; then
      MODEL="$candidate"
      break
    fi
  done
fi

MODEL="${MODEL:-Qwen/Qwen2.5-1.5B-Instruct}"

if [[ ! -s "$BUNDLED_MODEL/config.json" \
      && -d "$SCRIPT_DIR/models" ]]; then
  echo "[WARN] 随包 models/ 中未找到赛题规定的 Qwen2.5-1.5B-Instruct。" >&2
  echo "       其他规模模型不能替代固定的 1.5B 主模型。" >&2
fi

if [[ "$MODEL" == /* || "$MODEL" == ./* || "$MODEL" == ../* ]]; then
  if [[ ! -s "$MODEL/config.json" ]]; then
    echo "[FAIL] 本地模型不存在或缺少 config.json: $MODEL" >&2
    exit 2
  fi
fi

export HF_HOME="${HF_HOME:-/tmp/hf_cache_${USER:-student}}"
export XDG_CACHE_HOME="${XDG_CACHE_HOME:-/tmp/xdg_cache_${USER:-student}}"
export XDG_CONFIG_HOME="${XDG_CONFIG_HOME:-/tmp/xdg_config_${USER:-student}}"
export MIOPEN_USER_DB_PATH="${MIOPEN_USER_DB_PATH:-/tmp/miopen_${USER:-student}}"
mkdir -p "$HF_HOME" "$XDG_CACHE_HOME" "$XDG_CONFIG_HOME" "$MIOPEN_USER_DB_PATH"

if [[ -d "$MODEL" ]]; then
  export HF_HUB_OFFLINE=1
  export TRANSFORMERS_OFFLINE=1
fi

echo "==> 模型: $MODEL"
if [[ "$MODEL" == "$BUNDLED_MODEL" ]]; then
  echo "==> 模型来源: 随包预置 code/models/Qwen2.5-1.5B-Instruct"
fi
echo "==> 提交: $SUBMISSION"
if [[ "$QUICK" -eq 1 ]]; then
  echo "==> 模式: QUICK（教程快速验证，非正式性能评分）"
else
  echo "==> 模式: FULL（完整评测）"
fi

if [[ -d "$MODEL" ]]; then
  "$PYTHON" check_env.py --model "$MODEL"
fi

# 若评测数据不存在则生成
if [[ ! -f data/dataset_B_throughput.jsonl ]]; then
  echo "==> 生成评测数据集"
  "$PYTHON" data/generate_data.py
fi

# baseline 每次在当前设备上用标准 HF generate 重建本地参考，
# 避免复用其他 DCU 型号或软件环境生成的旧文件。
if [[ "$SUBMISSION" == "baseline" ]]; then
  echo "==> 用当前模型与环境生成正确性参考答案"
  "$PYTHON" eval/evaluate.py --submission baseline --dump-reference --model "$MODEL"
elif [[ ! -f data/dataset_A_reference.json ]]; then
  echo "[FAIL] 缺少 data/dataset_A_reference.json，请先运行 baseline。" >&2
  exit 2
fi

SUBMISSION_TAG="$(basename "$SUBMISSION")"
if [[ "$QUICK" -eq 1 ]]; then
  OUT="results_${SUBMISSION_TAG}_quick.json"
else
  OUT="results_${SUBMISSION_TAG}.json"
fi

echo "==> 运行评测"
EVAL_ARGS=()
if [[ "$QUICK" -eq 1 ]]; then
  EVAL_ARGS+=(
    --seq-limit 5
    --batch-limit 10
    --long-limit 2
    --long-new-tokens 64
  )
fi
"$PYTHON" eval/evaluate.py \
  --submission "$SUBMISSION" \
  --model "$MODEL" \
  --out "$OUT" \
  "${EVAL_ARGS[@]}"

echo "==> 完成，结果见 $OUT"
