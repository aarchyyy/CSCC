# P1 证据目录

## 当前 standard 证据

- `standard-gates.json`：44 项门禁，状态 `ADAPTED_ALL_CORRECTNESS_GATES_PASS`。
- `standard-trial-1/2/3-results.json`：三轮新口径 `evaluate.py` 原始 JSON，均 A 10/10、无 OOM。
- `standard-summary.json`：三轮中位与极差。
- `standard-verify.log`：2026-10-22 实机完整控制台日志。

## historical-legacy

旧 027/legacy、native、combined 相关的决策、门禁、trials 与归档，仅作历史留存；它们与当前 standard 七文件不对应，**不作为本次提交证据**。

## 当前源身份

见 `../submission/source-manifest.json`；七个文件必须配套使用，入口 SHA 不能单独区分版本。
