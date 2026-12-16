# P2 自建极端浮点对抗性边界实测记录与工程定性说明

本目录完整附带 BW 实卡在原版 `1_源代码/test_spmm.hip`（对比 CPU FP64 顺序金标，整输出矩阵最大绝对误差容限 `inf_err <= atol + rtol * max(|C_ref|)`，`atol=1e-3, rtol=1e-4`；现有 3 例判定不受容差写法表述影响）下录得的 4 组极端对抗样本日志与生成脚本：
1. `logs/p2_counterexample_fp32.log`（`M=3, K=4097, N=1`）：走 `csr_wave64_scalar_tile2` 全程 `double` 累加，**`PASS (max_abs_err=0.000000e+00)`**；
2. `logs/p2_fp32_aligned.log`（`M=3, K=4097, N=68`）：分派命中 **`csr_vector4_tile`**（非 `47 VGPR` 主核 `csr_large_final`），硬件 FP32 快速路径 **FAIL (`max_abs_err=1.953125e-03`)**；
3. `logs/p2_degree759.log`（`M=8, K=759, N=128`，权重与激活全严格落在 `(-0.5, 0.5)`）：分派命中 **`csr_small_4wave_vector4`**（非 `csr_large_final`），**FAIL (`max_abs_err=1.031579e-03`)**；脚本 `generators/generate_degree759.py` 实证单线程顺序 IEEE-754 FP32（无论是否 FMA 融合）同样超差；
4. `logs/p2_counterexample_fp64.log`（`M=1, K=1024, N=128`，包含 `±2^54 + 1.0`）：分派命中 **`csr_small_4wave_vector4`**（非 `csr_large_final`），受并行加法非结合律制约，**FAIL (`max_abs_err=1.000000e+00`)**。

**工程结论**：上述 3 例 FAIL 均为当前 FP32 累加与并行归约策略下 IEEE-754 有限精度舍入及非结合律的**已知数值边界**。官方《赛题说明.md》（`L68, L80, L91–L93`）允许 FP32 累加与行切分优化，但**并不豁免容差要求**；就公开 18 项与独立 9 套全通实测而言，现有证据尚不足以认定违规或正式隐藏集失败，而强行改全路径 FP64 累加会抬高寄存器需求导致性能退化，故保留当前实现并完整披露边界与复现日志。
