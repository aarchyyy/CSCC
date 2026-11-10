#!/usr/bin/env bash
# 默认本地调试；--formal读取组委会参考且不自动生成；--prepare-reference仅供组委会。
set -euo pipefail
cd "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON="${PYTHON:-python3}"
MODEL="${MODEL_PATH:-${MODEL:-}}"
SUBMISSION=baseline
QUICK=0
FORMAL=0
PREPARE=0
REFRESH=0
REFERENCE_DIR=""
POLICY="config/evaluation_policy.json"
while [[ $# -gt 0 ]]; do
  case "$1" in
    --model|--submission|--reference-dir|--policy)
      [[ $# -ge 2 && "$2" != --* ]] || { echo "缺少参数值: $1" >&2; exit 2; }
      case "$1" in
        --model) MODEL="$2";;
        --submission) SUBMISSION="$2";;
        --reference-dir) REFERENCE_DIR="$2";;
        --policy) POLICY="$2";;
      esac
      shift 2;;
    --quick) QUICK=1; shift;;
    --formal) FORMAL=1; shift;;
    --prepare-reference) PREPARE=1; shift;;
    --refresh-local-reference) REFRESH=1; shift;;
    --help) echo 'bash run.sh [--model 本地目录] [--submission 目录] [--quick|--formal|--prepare-reference] [--reference-dir 目录] [--policy 配置] [--refresh-local-reference]'; exit 0;;
    *) echo "未知参数: $1" >&2; exit 2;;
  esac
done
if (( QUICK + FORMAL + PREPARE > 1 )); then
  echo '--quick、--formal、--prepare-reference不可同时使用' >&2; exit 2
fi
if (( REFRESH && (FORMAL || PREPARE) )); then
  echo '--refresh-local-reference仅用于本地参考，不能覆盖官方参考' >&2; exit 2
fi
"$PYTHON" -c 'import sys; sys.exit(0 if sys.version_info >= (3,10) else "需要Python 3.10及以上")'
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PYTHONUNBUFFERED=1
RUNTIME="${DCU_RUNTIME:-/tmp/dcu_contest_${UID}}"
export HF_HOME="${HF_HOME:-$RUNTIME/hf}"
export XDG_CACHE_HOME="${XDG_CACHE_HOME:-$RUNTIME/cache}"
export XDG_CONFIG_HOME="${XDG_CONFIG_HOME:-$RUNTIME/config}"
export MIOPEN_USER_DB_PATH="${MIOPEN_USER_DB_PATH:-$RUNTIME/miopen/user-db}"
export MIOPEN_CUSTOM_CACHE_DIR="${MIOPEN_CUSTOM_CACHE_DIR:-$RUNTIME/miopen/cache}"
mkdir -p "$HF_HOME" "$XDG_CACHE_HOME" "$XDG_CONFIG_HOME" "$MIOPEN_USER_DB_PATH" "$MIOPEN_CUSTOM_CACHE_DIR"
MODEL_ARGS=()
[[ -z "$MODEL" ]] || MODEL_ARGS+=(--model "$MODEL")
"$PYTHON" check_env.py "${MODEL_ARGS[@]}"
if [[ -z "$REFERENCE_DIR" ]]; then
  if (( FORMAL || PREPARE )); then REFERENCE_DIR=data
  elif (( QUICK )); then REFERENCE_DIR=data/local_references/quick
  else REFERENCE_DIR=data/local_references/full
  fi
fi
REF_A="$REFERENCE_DIR/dataset_A_reference.json"
REF_C="$REFERENCE_DIR/dataset_C_reference.json"
if (( PREPARE )); then
  [[ ! -e "$REF_A" && ! -e "$REF_C" ]] || { echo '官方参考已存在；请使用新的--reference-dir，防止误覆盖' >&2; exit 2; }
  "$PYTHON" tools/dump_reference.py "${MODEL_ARGS[@]}" --data data/dataset_A_correctness.jsonl --out "$REF_A" --official --env
  "$PYTHON" tools/dump_reference.py "${MODEL_ARGS[@]}" --data data/dataset_C_longcontext.jsonl --out "$REF_C" --official --env
  echo "官方参考生成完成: $REFERENCE_DIR；发布前执行bash run.sh --formal --reference-dir 此目录"
  exit 0
fi
if (( ! FORMAL )) && [[ "$SUBMISSION" == baseline ]]; then
  # 禁止本地调试覆盖标记为official的参考，即使显式请求刷新。
  for ref in "$REF_A" "$REF_C"; do
    if [[ -f "$ref" ]]; then
      "$PYTHON" -c 'import json,sys; r=json.load(open(sys.argv[1],encoding="utf-8")); sys.exit("本地模式不能使用官方参考路径，请改用--formal" if r.get("reference_kind")=="official" else 0)' "$ref"
    fi
  done
  LOCAL_ARGS=()
  (( REFRESH == 0 )) || LOCAL_ARGS+=(--overwrite)
  if [[ ! -f "$REF_A" ]] || (( REFRESH )); then
    "$PYTHON" tools/dump_reference.py "${MODEL_ARGS[@]}" --data data/dataset_A_correctness.jsonl --out "$REF_A" "${LOCAL_ARGS[@]}"
  fi
  (( QUICK == 0 )) || LOCAL_ARGS+=(--limit 2)
  if [[ ! -f "$REF_C" ]] || (( REFRESH )); then
    "$PYTHON" tools/dump_reference.py "${MODEL_ARGS[@]}" --data data/dataset_C_longcontext.jsonl --out "$REF_C" "${LOCAL_ARGS[@]}"
  fi
fi
[[ -f "$REF_A" && -f "$REF_C" ]] || { echo "缺少A/C参考；本地先跑baseline，正式请使用组委会下发参考" >&2; exit 2; }
TAG="$(basename "$SUBMISSION")"
TAG="${TAG%.py}"
MODE=local
EVAL_ARGS=()
if (( QUICK )); then MODE=quick; EVAL_ARGS+=(--quick); fi
if (( FORMAL )); then MODE=formal; EVAL_ARGS+=(--formal); fi
echo "==> 模式: $MODE；提交: $SUBMISSION；A/C均最多生成256 token"
"$PYTHON" eval/evaluate.py "${MODEL_ARGS[@]}" --submission "$SUBMISSION" \
  --ref-a "$REF_A" --ref-c "$REF_C" --policy "$POLICY" \
  --out "results_${TAG}_${MODE}.json" "${EVAL_ARGS[@]}"
