# P2 验证证据

- `official_18x3_summary.json`：2026-10-22 三次官方 `run_all.sh` 汇总；每次 18/18，6 项基准。
- `stage3_run.log`：Stage3 原始日志；`VALIDATION_PASS static_cases=111 dynamic_frames=56`。
- `midwidth_revalidation.md`：当前源 `2fe7a85` vs 同源去窗口的 6 对 ×200 隔离重验摘要。
- `midwidth_full_raw.json`：midwidth 六对原始数据（含 wmh16 单对异常，未剔除）。
- `self_check.log`：包内 `run_all.sh` 在 DCU 上的 18/18 自检与 6 项基准记录。

这些证据对应 `../1_源代码/solution_template.hip` 的 SHA256 `2fe7a85ae88b85499b0e877dc63907af5b1491e169f11d9f17986de6fad697bd`。
