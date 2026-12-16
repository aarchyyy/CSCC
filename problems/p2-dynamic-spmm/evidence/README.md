# P2（动态稀疏矩阵乘 NS-SpMM 优化）独立实验结果数据说明

- **硬件与环境**：海光 DCU BW（`gfx936`，80 CU，Wavefront=64），DTK 25.04 / `clang 15.0.0`；`Z200 (gfx906)` 仅完成 `-Werror` 交叉编译与 30 核静态 ASM 验证，未上物理 Z200 实卡计时。
- **目录内容**（位于 [`problems/p2-dynamic-spmm/evidence/`](./)）：
  - [`results_summary.csv`](results_summary.csv)（UTF-8-SIG 编码，原 `P2_实验结果汇总.csv`），严格分表列示 **6×200 交替中位**（对比 11-12/11-14 控制版）与 **官方 `scripts/run_all.sh` 50 次均值**（对比朴素基线，朴素核仅计时未跑正确性）；
  - [`final_summary_20261118.json`](final_summary_20261118.json)（全量聚合 JSON 摘要）；
  - [`benchmark_6x200/`](benchmark_6x200/)（`6×200` 与 `Holdout-12`/`Shape-64` 完整复现材料：`bench_precise.hip`、`control_724010a9.hip`、`control_a3bb85f7.hip`、`run_6x200_repro.sh`、`analyze_final.py`、`final_gate_20261118.sh`）；
  - [`results/`](results/)（完整归档 `299` 份纯文本原始日志、`.exit`、汇编统计 `asm-metrics.json` 及 `.sha256` 锚点，其中 `.sha256` 原件保留 BW 测试机路径以保证不可篡改溯源，文件哈希与当前 `src/`、`scripts/`、`validation/` 及控制版源码逐字节一致）；
  - [`adversarial_boundaries/`](adversarial_boundaries/)（1 组 `N=1` 标量 PASS 与 3 组揭示已知数值边界的自建极端反例日志及生成脚本）；
  - [`counterexample_ablation/`](counterexample_ablation/)（封板后开展的 `ctrl_21c851e8` vs `cand_targeted` vs `cand_global` 三方 BW 实卡消融实测 JSON：`phase1_9suites.json`、`phase1_adv_isa.json`、`bench_public_4x200.json`、`bench_gen_3r.json`，分析报告见 [`../docs/counterexample-fp64-ablation.md`](../docs/counterexample-fp64-ablation.md)）。
- **带宽与寄存器口径说明**：`Stream BW` 按假设无缓存每行流式请求估算，反映寄存器复用与 L1/L2 聚合吞吐效应，非 DRAM 物理实测；`Unique-B BW` 为去重字节估算；30 个核在双架构上汇总 `max_vgpr_spill=0`、`max_private_segment_bytes=0`、`max_sgpr_lane_spill=6`（`asm-metrics.json` 未单列逐核 SGPR lane spill 字段）。
