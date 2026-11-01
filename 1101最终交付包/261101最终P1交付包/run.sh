#!/usr/bin/env bash
set -euo pipefail
TEAM_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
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

if [[ $# -gt 0 ]]; then
    exec bash "$CONTEST_CODE_DIR/run.sh" --submission "$TEAM_ROOT/submission" "$@"
else
    exec bash "$CONTEST_CODE_DIR/run.sh" --formal --submission "$TEAM_ROOT/submission"
fi
