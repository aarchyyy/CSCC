# 第二题：基于海光 DCU 的动态稀疏矩阵乘（SpMM）深度优化

## 2026-11-18：全区间零溢出单核自适应融合封板版（`2228806f`）

- **最新封板交付目录**：[`../P2融合交付_20261118/`](../P2融合交付_20261118/)
  - 标准源码提交包：[`../P2融合交付_20261118/P2融合优化标准源码包_20261118.zip`](../P2融合交付_20261118/P2融合优化标准源码包_20261118.zip)
  - 完整归档包（含公开数据集与证据）：[`../P2融合交付_20261118/P2融合完整版_20261118.zip`](../P2融合交付_20261118/P2融合完整版_20261118.zip)
  - 正式 PDF 技术报告（4 页）：[`../P2融合交付_20261118/交付包/3_技术报告/report.pdf`](../P2融合交付_20261118/交付包/3_技术报告/report.pdf)（同源 Markdown：[`P2深度优化技术报告_20261118.md`](../P2融合交付_20261118/交付包/3_技术报告/P2深度优化技术报告_20261118.md)）
- **参赛源码**：[`第二题/测试代码/solution_template.hip`](第二题/测试代码/solution_template.hip)（SHA256：`2228806fb444bf03a8f63e196d85be856e850932633f1766f9ff49dc5d5a454a`）
- **核心突破（`BW / gfx936` 空闲卡 6 轮 × 200 次正逆序交替计时 + `Z200 / gfx906` 双架构零溢出核验）**：
  1. **三级编译期寻址 `dense_f4_ptr<AddrMode>` 与 `vector4_fast_p4` 标量统一性保护**：利用 `pow2` 位移 / `idx32` 32 位字节步长消除 64 位乘法，保护 AMDGPU Uniformity 触发 `2 × s_load_dwordx16` 并将 `csr_large_final` 压至 **47 VGPR / 80 SGPR**（跨越 `gfx936` 每 CU 20 waves 占用率台阶，30 个核函数实例全零溢出）；
  2. **单核三模态 `csr_large_final`（`M >= 640, N <= 256`）**：零主从同步分流双四行 BSR K-Split（`block_1024` 降至 **`42.69 us`**，较 11-12 版 `724010a9` 提速 **`1.4839x`**，算力 **`3,208.21 GFLOP/s`**）、8-Wave `FP64` 重尾拆分（`longtail_1024` 降至 **`23.97 us`**，较官方朴素核 **`64.75x`**，最大误差 `0`）与均匀流式路径；
  3. **中行数双模态核 `csr_mid_4wave_2row_vector4` 与宽/窄/小行数全区间重构**：公开动态 8 帧 8/8 全部正向提速（GM **`1.0395x`**），公开静态 6 算例较 `724010a9` 几何平均 **`1.1977x`**（`397.19 -> 358.85 us`；`run_all.sh` 相对同机朴素核总耗时 `5.215 -> 0.364 ms`，GM **`12.21x`**），未见分布 `holdout` 12 算例 GM **`1.8081x`**，`shape_probe` 64 形状 GM **`2.0213x`**；
  4. **门禁与边界**：官方 18/18 公开正确性 PASS + 9 套独立对抗验证全 PASS + 缺失数据负向检查退出码 `2` + 双架构 `-Wall -Wextra -Werror` 零警告。
- **学习与模拟答辩材料（已全面同步至 2026-11-18 封板版）**：详见 [`study/README.md`](study/README.md)、[`study/学习路径.md`](study/学习路径.md)、[`study/模拟答辩.md`](study/模拟答辩.md) 及 [`../模拟答辩_20261118/`](../模拟答辩_20261118/)。

---

## 历史阶段归档（以下为早期迭代记录，仅供演进溯源）
## 2026-11-07：1107 Round 5 满占用与突发流水终极交付版

- **最新正式交付目录**：[`../1107最终交付包/261107最终P2交付包/`](../1107最终交付包/261107最终P2交付包/)（严格合规提交压缩包：[`P2_20261107_submission.zip`](../1107最终交付包/P2_20261107_submission.zip)）
- **正式解题源码**：[`第二题/测试代码/solution_template.hip`](第二题/测试代码/solution_template.hip)
- **源码 SHA256**：`34809c8fef30fbe2954c7dd1196bc4784b592c8b2beea57a684692c05c5688df`
- **Round 5 终极突破**：
  1. **`vector4_original_p4` Burst Unroll-16 突发加载流水（29 VGPRs, 0 Spill）**：以 4×4 方式每组连续发射 4 条独立 `load_float4_Cg` 指令隐藏 350 周期 HBM2 读取延迟，使 `uniform_1024x1024x256_d50.bin` 延迟从 `0.501 ms` 暴降至 **`0.440 ms`（提速 12.2%，算力跃升至 610.03 GFLOP/s，4.79x）**，`longtail_1024` 压至 **`0.117 ms`（16.08x）**，`block_1024` 压至 **`0.102 ms`（10.42x，1344.74 GFLOP/s）**；
  2. **`csr_wave64_scalar_dual4_full` 针对 $N=512$ 的 24-VGPR 100% 满占用零分支成对加载特化**：彻底消除 `j0 < N` 和 `j1 < N` 边界判断，复用标量行基址 `row_ptr = B + c * 512` 并利用硬件立即数偏移 `offset:1024` 发射成对加载，严格保持 **24 VGPRs（0 Spill，10 waves/SIMD = 100% 理论最高占用率）**，使 `extreme_2048` 压至 **`0.080 ms`（6.19x）**，`uniform_2048` 压至 **`0.680 ms`（6.97x，631.45 GFLOP/s）**；
  3. **官方 6 组静态算例总耗时合计**：从 `1.508 ms` 进一步压降至 **`1.431 ms`（相对官方基线 10.367 ms 达 7.24x 综合加速）**！
  4. **全量门禁**：官方公开测试 **18/18 项 100% PASS**；Stage3 工业级压力门禁 **370/370 项 100% PASS**；`wmh01`~`wmh24` 防过拟合留出集 **24/24 PASS**（7 组盲测配对几何平均 **+14.1%**）。
- **学习与答辩材料**：详见 [`study/README.md`](study/README.md)、[`study/学习路径.md`](study/学习路径.md) 与 [`study/模拟答辩.md`](study/模拟答辩.md)。

---

## deepseek 2026-10-22：midwidth 窗口重新验证

对当前冻结源 `2fe7a85` 的 `32≤M≤512 && 256<N<512` 窗口做了隔离 A/B：A 为原源，B 为同源去窗口版（仅删 10 行分派）。按 R5 冻结协议用 `matched_bench` 跑 public6 + holdout24、6 对 ×200：

- public5 GM **1.000923**、unchanged8 **1.000979**、target16 **1.539784**、holdout24 **1.333874**，四项门槛全过；无 case 六对全部 delay>10%。
- R5 的 unchanged8=0.961563 未复现；wmh16 N508 中位 0.995155、有一对 0.464593，raw 保留。
- 结论：保留窗口；最终包已更新为 `P2_20261022`，新增 2fe7a85 报告、Stage3 与 midwidth 证据；旧 `2610221800` 归档。完整证据见 [FULL_RESULT](experiments/midwidth-revalidate-20261022/FULL_RESULT.md)。

## 2026-10-21 当前最新正式版本与优化进展

截至 2026-10-21，第二题算子已完成全面深度重构与流水线优化，并针对复赛/隐藏数据集（尤其是大语言模型超宽维度 $N \ge 1024$）集成了 4 向量流流水内核 `csr_wave64_scalar_quad4`、流水化标量回退算子以及循环展开优化后的融合掩码接口 `ns_spmm_fused_mask`。

- **解题源码路径**：[`problem-2/第二题/测试代码/solution_template.hip`](第二题/测试代码/solution_template.hip)
- **源码 SHA256**：`2fe7a85ae88b85499b0e877dc63907af5b1491e169f11d9f17986de6fad697bd`
- **保护文件校验**：CMakeLists.txt、ns_spmm.h、test_spmm.hip、run_all.sh 及 14 项官方数据集严格冻结未改。
- **环境**：海光 DCU Z200SM_80（gfx906，64 CU，4096-bit HBM2）、DTK 25.04（dcc 24.10 / Clang 15.0）、CMake 3.26.3。

---

## 核心架构与优化手段

1. **超宽矩阵 Quad4 内核（$N \ge 1024$）完整集成与实测加速**：
   - 针对大语言模型（LLM）推理与超宽图神经网络算子中常见的 $N \in \{1024, 2048, 4096\}$ 场景，引入 4 向量流流水内核 `csr_wave64_scalar_quad4`。
   - 每个线程负责 4 个独立的 `float4` 向量（单线程处理 16 个输出列），Block 尺寸 $(64, 4)$ 单块覆盖 $N$ 方向 1024 列。
   - **元数据重用倍增**：将 Wave 级 CSR 标量元数据加载（`val[p]` 与 `ci[p]` 通过 `readfirstlane` 广播）平摊至 4 个密集矩阵向量读取中，将标量索引开销再减半。
   - **真实 DCU 实测性能对比**（对比 Dual4）：
     - $M=1024, N=1024$：由 0.3103 ms $\rightarrow$ **0.2509 ms**（**1.24x 加速 / 耗时减少 24%**）。
     - $M=1024, N=2048$：由 0.6860 ms $\rightarrow$ **0.5613 ms**（**1.22x 加速 / 耗时减少 22%**）。
     - $M=1024, N=4096$：由 1.3299 ms $\rightarrow$ **1.2087 ms**（**1.10x 加速 / 耗时减少 10%**）。

2. **Wave64 标量化元数据广播（readfirstlane CSR Scalarization）**：
   - 传统 SpMM 中，线程束内每个线程各自通过向量指令（VMEM）计算行偏移与列索引，导致高昂的地址算术和访存冗余。
   - 本方案利用 `__builtin_amdgcn_readfirstlane` 在 wave64 内将已知同一行的 CSR 元数据（`rp`、`ci`、`val`）提升为标量，利用 SMEM 单发射广播至全部 64 线程，大幅降低 VMEM 压力。
   - 在真实非均匀稀疏数据集（如 `uniform_2048` 与 `extreme_2048`）上，Wave64 标量化较传统向量化 `dual4` 算子带来了 **1.60x ~ 1.61x** 的显著端到端提速。

3. **分步交织流水载入与累加（Interleaved Dense Load-Accumulate Pipeline）**：
   - 在 4 路循环展开（Unroll-4）中，打破“先集中载入全部向量、后集中累加”的模式，改为单步“基址计算 $\rightarrow$ `float4` 载入 $\rightarrow$ `v_fmac` 累加”紧密交织。
   - 消除跨指令多组稠密加载寄存器的同时驻留，标量回退分支 `csr_register_tile<2>` 同步消除 `dense0..3` 临时数组，避免寄存器溢出与不必要的栈溢出（0 spill）。

4. **选做融合掩码接口循环展开与不变量外提重构（`kernel_fused_mask_vector4`）**：
   - 消除内层 `while (m != 0u)` 按位遍历中的 `valid4` 条件判断，完全静态化展开热路径。
   - DCU 实机测试带来 **5% ~ 11% 稳定端到端提速**（$M=2048, N=512$ 单次算子执行节约 0.5 ms）。

5. **单发射 FMAC 流水线重构（Single-Issue `v_fmac_f32_e32`）**：
   - 将主循环与 tail 中的成对/多重加法重构为连续单元素累加，强制编译器生成紧凑的 4 字节 `v_fmac_f32_e32` 指令，彻底消除 VALU 临时加法指令与暂存寄存器。
   - 机器码尺寸缩减 44%（1148 B $\rightarrow$ 644 B），VGPR 大幅下降至硬件最高占用率区间（最高达 10 waves/EU 理论满载 Occupancy）。

6. **Non-Temporal 流式写回（`store_nt` with `slc`）**：
   - 输出矩阵 $C$ 采用 `__builtin_nontemporal_store`，生成带 `slc`（System Level Coherent）标记的 `global_store_dwordx4`，写回时绕过 L2 Cache 分配，将硬件完整的 8MB L2 Cache 空间完全留给稠密矩阵 $B$ 的数据复用。

---

## 硬件全量验证结果

在真实 DCU 0（Z200SM_80）上通过全部验证门禁：

### 1. 官方全量测试（`run_all.sh`，Run ID: `20261021T155156Z-36376e4176a4`，50 次迭代）
- **正确性**：**18/18 PASS**，最大绝对误差 $< 9.5 \times 10^{-6}$，退出码 `0`。
- **基准性能与加速比（对比官方 naive baseline）**：
  - `longtail_1024x1024x256_d5.bin`：**0.125 ms**（**15.38x** 加速比）
  - `block_1024x1024x256_d25.bin`：**0.130 ms**（**8.23x** 加速比）
  - `extreme_2048x2048x512_d1pct.bin`：**0.082 ms**（**6.07x** 加速比）
  - `uniform_2048x2048x512_d10.bin`：**0.682 ms**（**6.97x** 加速比，有效带宽打满物理 HBM2）
  - `uniform_1024x1024x256_d50.bin`：**0.500 ms**（**4.21x** 加速比）
  - `misaligned_250x130x40_d30.bin`：**0.012 ms**（**2.79x** 加速比，逼近 12 µs 内核发射延迟极限）

### 2. Stage3 工业级全集校验（`stage3_validate.hip`）
- 111 个极端/边界静态算例（含全 0 CSR、单非零元、65539 超长行、fp32 符号消除等）：**全部 PASS**
- 56 帧同地址动态流测试（行长突变、指针复用）：**全部 PASS**
- 90 组未对齐偏移探测（$B/C$ 在非 16 字节对齐的各种模 16 偏移探测）：**全部 PASS**
- 非默认流与并发独立流探测（4 轮延迟依赖 + 8 轮双流并发调度）：**全部 PASS**

---

## 运行与验证指引

在本地 Mac 通过专用测试工具一键运行（连接新环境 `scnet-new`）：

```bash
# 运行官方公开全量测试与基准评测
problem-2/tools/new-account/p2-test-new --iters 50

# 运行干跑检查（只读校验，不写快照）
problem-2/tools/new-account/sync-second-new --dry-run

# 仅同步当前正式解题文件
problem-2/tools/new-account/sync-second-new
```

---

## 历史档案索引

- [任务 3：系统设计（选做/加分）专项技术报告](TASK3_SYSTEM_DESIGN.md)
- [操作手册（RUNBOOK）](RUNBOOK.md)
- [最新交接记录（HANDOFF）](HANDOFF.md)
- [2026-10-17 验收记录](FINAL_HANDOFF_20261017.md)
- [2026-10-16 阶段交付包](交付包/problem-2-final-20261016/README.md)
- [2026-10-05 历史交付报告](final-delivery-20261005/submission/README.md)
- [新账号迁移与操作手册](migration/20261008/RUNBOOK.md)
