#!/usr/bin/env bash
set -euo pipefail
TEAM_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# 自动探测官方评测器目录 (若未显式预设 CONTEST_CODE_DIR)
if [[ -z "${CONTEST_CODE_DIR:-}" ]]; then
    for candidate in \
        "/root/第一题_4/code" \
        "/root/private_data/第一题_4/code" \
        "/work/home/[REDACTED_USER]/第一题_4/code" \
        "$TEAM_ROOT/../../第一题_4/code" \
        "$TEAM_ROOT/../第一题_4/code" \
        "/root/private_data/第一题_3/code" \
        "/work/home/[REDACTED_USER]/第一题_3/code" \
        "$TEAM_ROOT/../../第一题_3/code" \
        "$TEAM_ROOT/../第一题_3/code" \
        "$TEAM_ROOT/code" \
        "/root/private_data/第一题/(小)第一题/code"; do
        if [[ -f "$candidate/run.sh" ]]; then
            CONTEST_CODE_DIR="$candidate"
            break
        fi
    done
fi

: "${CONTEST_CODE_DIR:?请由组委会设置完整评测code目录}"
CONTEST_CODE_DIR="$(cd "$CONTEST_CODE_DIR" && pwd)"
[[ -f "$CONTEST_CODE_DIR/run.sh" ]] || { echo '缺少官方run.sh' >&2; exit 2; }
[[ -f "$TEAM_ROOT/submission/submission.py" ]] || { echo '缺少提交入口' >&2; exit 2; }
cd "$TEAM_ROOT"

# 若有自研内核，在此调用实际构建脚本
if [[ -f "$TEAM_ROOT/submission/kernels/build.sh" ]]; then
    bash "$TEAM_ROOT/submission/kernels/build.sh" "$TEAM_ROOT/submission"
fi

# 设置本队模块搜索路径；模块命名不要与官方contest/eval/baseline等模块冲突。
export PYTHONPATH="$TEAM_ROOT/submission${PYTHONPATH:+:$PYTHONPATH}"

# 若参数中包含 --quick 且未指定 --reference-dir，自动补齐官方参考目录 data
RUN_ARGS=("$@")
if [[ " ${RUN_ARGS[*]:-} " =~ " --quick " ]] && [[ ! " ${RUN_ARGS[*]:-} " =~ " --reference-dir " ]]; then
    RUN_ARGS+=(--reference-dir data)
fi

if [[ ${#RUN_ARGS[@]} -gt 0 ]]; then
    exec bash "$CONTEST_CODE_DIR/run.sh" --submission "$TEAM_ROOT/submission" "${RUN_ARGS[@]}"
else
    exec bash "$CONTEST_CODE_DIR/run.sh" --formal --submission "$TEAM_ROOT/submission"
fi
