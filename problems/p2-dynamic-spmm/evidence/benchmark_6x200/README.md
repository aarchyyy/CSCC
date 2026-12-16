# P2 `6×200` 交替精密基准与泛化对照完整复现包

本目录补齐报告中 **口径 A（`6 轮 × 200 次`正逆序交替对比，每轮 200 次取平均、对 6 轮结果取中位数）** 与 `Holdout-12`/`Shape-64` 对比的全部固定控制版源码、精密计时驱动、相对路径编排与统计脚本：

- `bench_precise.hip`：GPU Event 精密交替基准驱动源码
- `control_724010a9.hip`（SHA256 `724010a9a401b15c6ee79488cacf253571a77052dc732cc99c6cc3f468efd94e`）：2026-11-12 控制基线源码
- `control_a3bb85f7.hip`（SHA256 `a3bb85f7e830c5ccf2cfee2858f0116f46a971ea0d85003ac459f2c68378eee3`）：2026-11-14 控制版本源码
- `run_6x200_repro.sh`：相对路径一键复现脚本（支持 `--recompute-only` 离线校验 `evidence/results/` 299 份日志；实卡重跑时将归档 `asm-metrics.historical.json` 复制并标注 `asm_summary_provenance`，不将其伪装成当次新反汇编产物）
- `analyze_final.py`：确定性指标与逻辑带宽统计脚本（默认读取 `../results/` 与核验 `../final_summary_20261118.json`；支持带空格目录与缺失朴素项硬断言报错）
- `final_gate_20261118.sh`：BW 实机验收原始门禁脚本归档
