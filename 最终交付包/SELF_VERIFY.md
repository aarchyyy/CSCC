# 最终交付包自检记录（2026-10-22）

## 1. P1_20261022

- 源码：`submission.py=69218711…`、`native_027.py=2b5836cd…`、`candidate_support.py=418323…`；`source-manifest.json` 七文件 OK。
- 提交包：`submission/` 12 文件；四件必需项齐全；运行依赖与 manifest 按约定保留。
- 证据：`standard-gates.json`（44 项）、`standard-trial-1/2/3`（10/10、无 OOM）、`standard-summary.json`、`standard-verify.log`。
- 包内 `run.sh --quick`：source manifest PASS；baseline 10/10、submission 10/10、无 OOM；Decode 49.457、TPOT 29.749、TTFT 45.177；退出 0。
- `SHA256SUMS`：45 文件 0 FAILED；`submission/` 内无 pycache。
- 完整包 ZIP：`P1_20261022.zip`，SHA256 `daec76f4f6f336ddbbfe686b595f3523c0a305aefeb671d8728de527021de5b0`，根 `P1_20261022/`。
- 提交包 ZIP：`P1_20261022_submission.zip`，SHA256 `3a85bce5ba65617bfae26da1bdfc38bf2d52d339e1c6a5e830e738c47498a2bb`，根 `submission/`；ZIP 内 `native_027.py=2b5836cd…`。

## 2. P2_20261022

- 源码：`1_源代码/solution_template.hip = 2fe7a85…`。
- 提交根：`1_源代码/`、`2_编译脚本/Makefile`、`3_技术报告/report.pdf`、`4_复现说明/README.md`、`5_性能建模与系统设计/`；严格 1–5，无 supporting。
- `report.pdf`：194,495 字节，`%PDF-`，4 页；含 6 项基准表、吞吐列、合计 10.392→1.529 ms / 6.80x。
- 证据：`supporting/7_验证证据/official_18x3_summary.json`、`stage3_run.log`（111/56）、`midwidth_revalidation.md` + `midwidth_full_raw.json`、`self_check.log`。
- 严格布局自检（DCU）：`cd 2_编译脚本 && make` 通过；`cd supporting && bash run_all.sh` → **18/18 PASS**、`ALL PUBLIC TESTS PASSED`、退出 0；基准 0.132/0.081/0.126/0.012/0.500/0.681 ms。
- `SHA256SUMS`：35 文件 0 FAILED；提交根无 ELF、无 supporting。
- 完整包 ZIP：`P2_20261022.zip`，SHA256 `64b376a78a873921ff8ee5a01d688b5fdd412975e861188c50c81679513c16a7`，根 `P2_20261022/`。
- 提交包 ZIP：`P2_20261022_submission.zip`，SHA256 `e9afcb890713cb77424307e089094171a04fbf5b1a3042b0f20ac7299cd29476`，根 `1/2/3/4/5`（8 个文件 + 5 个目录）；ZIP 内源码 `2fe7a85…`。

## 3. 结论与边界

- 两包源码、文档、成绩 JSON、证据、清单和 4 个 ZIP 已完成一致性自检。
- P1 是当前新口径下最佳已验证 standard 包；P2 是官方 18/18 + 公开 6 + Stage3 + midwidth 重验的最佳已验证整包。
- “唯一可行/100% 物理极限”未获硬件计数器证明，不作为结论。
- 旧 `2610221800` 版本在 `archive/`，不作为提交物。
