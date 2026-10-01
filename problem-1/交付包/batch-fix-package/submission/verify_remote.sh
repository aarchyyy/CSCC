#!/usr/bin/env bash
# Run from the remote code/ directory, after uploading this submission folder.
set -euo pipefail
SUB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CODE_DIR="$(cd "$SUB_DIR/.." && pwd)"
cd "$CODE_DIR"
PYTHON="${PYTHON:-python3}"
MODEL="${MODEL:-$CODE_DIR/models/Qwen2.5-1.5B-Instruct}"
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
export TOKEN_SEMANTICS="${TOKEN_SEMANTICS:-legacy_baseline}"
export MAX_BATCH_SIZE="${MAX_BATCH_SIZE:-4}"
export MAX_BATCH_TOKENS="${MAX_BATCH_TOKENS:-4096}"
# Match run.sh's writable cache locations without changing installed packages.
export HF_HOME="${HF_HOME:-/tmp/hf_cache_${USER:-student}}"
export XDG_CACHE_HOME="${XDG_CACHE_HOME:-/tmp/xdg_cache_${USER:-student}}"
export XDG_CONFIG_HOME="${XDG_CONFIG_HOME:-/tmp/xdg_config_${USER:-student}}"
export MIOPEN_USER_DB_PATH="${MIOPEN_USER_DB_PATH:-/tmp/miopen_${USER:-student}}"
mkdir -p "$HF_HOME" "$XDG_CACHE_HOME" "$XDG_CONFIG_HOME" "$MIOPEN_USER_DB_PATH" logs
RUN_DIR="$(mktemp -d "$CODE_DIR/logs/batch-fix-XXXXXXXX")"
printf 'Evidence directory: %s\n' "$RUN_DIR"
for file in results_submission_quick.json results_submission.json; do
  if [[ -f "$file" ]]; then cp -p "$file" "$RUN_DIR/previous_$file"; fi
done
"$PYTHON" "$CODE_DIR/check_env.py" --model "$MODEL" 2>&1 | tee "$RUN_DIR/environment.log"
"$PYTHON" "$SUB_DIR/verify_submission.py" --code-root "$CODE_DIR" --model "$MODEL" \
  --out "$RUN_DIR/correctness.json" 2>&1 | tee "$RUN_DIR/correctness.log"
# This command is reached only if BOTH single and batched outputs passed.
# Use a unique output path; never overwrite previous results.
"$PYTHON" eval/evaluate.py --submission "$SUB_DIR" --model "$MODEL" \
  --seq-limit 5 --batch-limit 10 --long-limit 2 --long-new-tokens 64 \
  --out "$RUN_DIR/results_submission_quick.json" 2>&1 | tee "$RUN_DIR/quick.log"
printf 'Verification completed. Results: %s\n' "$RUN_DIR"
