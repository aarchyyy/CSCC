#!/usr/bin/env bash
# Run the organizer's evaluator from its code root; do not alter its metrics.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CODE_ROOT="$SCRIPT_DIR/.."
MODEL_PATH=""
OUT_DIR=""
MODE="all"
QUICK=0
PYTHON_BIN="${PYTHON:-python3}"

usage() {
  cat <<'HELP'
用法：bash submission/run.sh [--code-root 赛题code目录] [--model 本地模型目录]
       [--submission all|baseline|submission] [--quick] [--out-dir 新结果目录]
默认依次跑baseline和本包submission，各自独立进程；不带--quick使用原评测器完整参数。
结果保存在新建目录，不覆盖包内已有记录。缺少官方数据或参考答案时停止，不重新生成。
HELP
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --code-root|--model|--out-dir|--submission)
      [[ $# -ge 2 && -n "$2" && "$2" != --* ]] || {
        echo "[FAIL] $1 缺少参数" >&2; exit 2;
      }
      case "$1" in
        --code-root) CODE_ROOT="$2" ;;
        --model) MODEL_PATH="$2" ;;
        --out-dir) OUT_DIR="$2" ;;
        --submission) MODE="$2" ;;
      esac
      shift 2 ;;
    --quick) QUICK=1; shift ;;
    --help|-h) usage; exit 0 ;;
    *) echo "[FAIL] 未知参数：$1" >&2; usage >&2; exit 2 ;;
  esac
done
case "$MODE" in all|baseline|submission) ;; *) echo "[FAIL] 不支持的提交选项：$MODE" >&2; exit 2 ;; esac

[[ -d "$CODE_ROOT" ]] || { echo "[FAIL] code目录不存在：$CODE_ROOT" >&2; exit 2; }
CODE_ROOT="$(cd "$CODE_ROOT" && pwd)"
[[ -n "$MODEL_PATH" ]] || MODEL_PATH="$CODE_ROOT/models/Qwen2.5-1.5B-Instruct"
[[ -s "$MODEL_PATH/config.json" ]] || { echo "[FAIL] 缺少本地模型config.json：$MODEL_PATH" >&2; exit 2; }
MODEL_PATH="$(cd "$MODEL_PATH" && pwd)"

for required in check_env.py eval/evaluate.py eval/metrics.py baseline/baseline.py \
  data/dataset_A_correctness.jsonl data/dataset_B_throughput.jsonl \
  data/dataset_C_longcontext.jsonl data/dataset_A_reference.json; do
  [[ -s "$CODE_ROOT/$required" ]] || {
    echo "[FAIL] 缺少官方文件：${CODE_ROOT}/${required}；请补齐组委会提供的文件。" >&2; exit 2;
  }
done

# Match the validated constructor defaults without changing the parent shell.
unset TOKEN_SEMANTICS MAX_BATCH_SIZE MAX_BATCH_TOKENS BATCH_REPLAY \
  BATCH_REPLAY_RTOL BATCH_REPLAY_LOG PREFIX_GRAPH PREFIX_GRAPH_LANES \
  PREFIX_GRAPH_CAPACITY PREFIX_CLEAR_KV PREFIX_PREFILL_GRAPH
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
export HF_HOME="${HF_HOME:-/tmp/hf_cache_${USER:-student}}"
export XDG_CACHE_HOME="${XDG_CACHE_HOME:-/tmp/xdg_cache_${USER:-student}}"
export XDG_CONFIG_HOME="${XDG_CONFIG_HOME:-/tmp/xdg_config_${USER:-student}}"
export MIOPEN_USER_DB_PATH="${MIOPEN_USER_DB_PATH:-/tmp/miopen_${USER:-student}}"
mkdir -p "$HF_HOME" "$XDG_CACHE_HOME" "$XDG_CONFIG_HOME" "$MIOPEN_USER_DB_PATH"

"$PYTHON_BIN" - "$SCRIPT_DIR/submission.py" <<'PY'
import hashlib
import sys
from pathlib import Path
expected = '027d859684cdba2de8f8987db06493953cae4fc1391c66162eb44879d0788369'
actual = hashlib.sha256(Path(sys.argv[1]).read_bytes()).hexdigest()
if actual != expected:
    raise SystemExit('[FAIL] submission.py 与冻结027版本不一致：' + actual)
print('Submission SHA256: ' + actual, flush=True)
PY

if [[ -z "$OUT_DIR" ]]; then
  mkdir -p "$CODE_ROOT/logs"
  OUT_DIR="$(mktemp -d "$CODE_ROOT/logs/delivery-027-XXXXXXXX")"
else
  [[ ! -e "$OUT_DIR" ]] || { echo "[FAIL] 输出目录已存在，避免覆盖：$OUT_DIR" >&2; exit 2; }
  mkdir -p "$OUT_DIR"
fi
OUT_DIR="$(cd "$OUT_DIR" && pwd)"
cd "$CODE_ROOT"
printf 'Evidence directory: %s\n' "$OUT_DIR"
"$PYTHON_BIN" - "$CODE_ROOT" "$SCRIPT_DIR" "$MODEL_PATH" "$OUT_DIR" <<'PY'
import hashlib
import json
import sys
from pathlib import Path
code, submission, model, out = map(Path, sys.argv[1:])
paths = [code / name for name in (
    'check_env.py', 'eval/evaluate.py', 'eval/metrics.py', 'baseline/baseline.py',
    'data/dataset_A_correctness.jsonl', 'data/dataset_B_throughput.jsonl',
    'data/dataset_C_longcontext.jsonl', 'data/dataset_A_reference.json')]
paths += [submission / 'submission.py', submission / 'run.sh', model / 'config.json']
snapshot = {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}
(out / 'source_sha256.json').write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + '\n')
PY
"$PYTHON_BIN" -u check_env.py --model "$MODEL_PATH" 2>&1 | tee "$OUT_DIR/environment.log"

SUFFIX=""
if [[ "$QUICK" -eq 1 ]]; then
  SUFFIX="_quick"
fi
for label in baseline submission; do
  [[ "$MODE" == "all" || "$MODE" == "$label" ]] || continue
  SUBMISSION_PATH="$label"
  [[ "$label" != "submission" ]] || SUBMISSION_PATH="$SCRIPT_DIR"
  EVAL_ARGS=(--submission "$SUBMISSION_PATH" --model "$MODEL_PATH"
    --out "$OUT_DIR/results_${label}${SUFFIX}.json")
  if [[ "$QUICK" -eq 1 ]]; then
    EVAL_ARGS+=(--seq-limit 5 --batch-limit 10 --long-limit 2 --long-new-tokens 64)
  fi
  "$PYTHON_BIN" -u eval/evaluate.py "${EVAL_ARGS[@]}" 2>&1 | tee "$OUT_DIR/${label}.log"
done
printf 'Evaluation completed: %s\n' "$OUT_DIR"
