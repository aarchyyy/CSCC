#!/usr/bin/env bash
set -euo pipefail
TEAM_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
: "${CONTEST_CODE_DIR:?请由组委会设置完整评测code目录}"
CONTEST_CODE_DIR="$(cd "$CONTEST_CODE_DIR" && pwd)"
[[ -f "$CONTEST_CODE_DIR/run.sh" ]] || { echo '缺少官方run.sh' >&2; exit 2; }
[[ -f "$TEAM_ROOT/submission/submission.py" ]] || { echo '缺少提交入口' >&2; exit 2; }
ARGS=()
while (($#)); do
    case "$1" in
        --formal) shift ;;
        --policy)
            [[ $# -ge 2 && "$2" != --* ]] || { echo '缺少policy参数值' >&2; exit 2; }
            ARGS+=(--policy "$2"); shift 2 ;;
        *) echo "不允许的参数: $1" >&2; exit 2 ;;
    esac
done
cd "$TEAM_ROOT"
bash "$TEAM_ROOT/submission/kernels/build.sh" "$TEAM_ROOT/submission"
bash "$TEAM_ROOT/submission/kernels/build_mlp.sh" "$TEAM_ROOT/submission"
export PYTHONPATH="$TEAM_ROOT/submission${PYTHONPATH:+:$PYTHONPATH}"
exec bash "$CONTEST_CODE_DIR/run.sh" --formal --submission "$TEAM_ROOT/submission" ${ARGS[@]+"${ARGS[@]}"}
