# 第二题：基于海光 DCU 的动态稀疏矩阵乘（SpMM）深度优化

## 2026-10-21 当前最新正式版本与优化进展

截至 2026-10-21，第二题算子已完成全面深度重构与流水线优化，并已推送到远端分支 `feat/p2` 和 `feat/p2-solution`（commit `9ff1d15`，基于主分支最新 commit `e3affe3` 快进合并）。

- **解题源码路径**：[`problem-2/第二题/测试代码/solution_template.hip`](第二题/测试代码/solution_template.hip)
- **源码 SHA256**：`132a9b8c15a93b46c37358a9576fa722f5e9947fa8d036c6f0a8654bb12dc0ef`
- **保护文件校验**：CMakeLists.txt、ns_spmm.h、test_spmm.hip、run_all.sh 及 14 项官方数据集严格冻结未改。
- **环境**：海光 DCU Z200SM_80（gfx906，64 CU，4096-bit HBM2）、DTK 25.04（dcc 24.10 / Clang 15.0）、CMake 3.26.3。

---

## 核心架构与优化手段

1. **Wave64 标量化元数据广播（readfirstlane CSR Scalarization）**：
   - 传统 SpMM 中，线程束内每个线程各自通过向量指令（VMEM）计算行偏移与列索引，导致高昂的地址算术和访存冗余。
   - 本方案利用 `__builtin_amdgcn_readfirstlane` 在 wave64 内将已知同一行的 CSR 元数据（`rp`、`ci`、`val`）提升为标量，利用 SMEM 单发射广播至全部 64 线程，大幅降低 VMEM 压力。
   - 在真实非均匀稀疏数据集（如 `uniform_2048` 与 `extreme_2048`）上，Wave64 标量化较传统向量化 `dual4` 算子带来了 **1.60x ~ 1.61x** 的显著端到端提速。

2. **单发射 FMAC 流水线重构（Single-Issue `v_fmac_f32_e32`）**：
   - 将主循环与 tail 中的成对/多重加法重构为连续单元素累加，强制编译器生成紧凑的 4 字节 `v_fmac_f32_e32` 指令，彻底消除 VALU 临时加法指令与暂存寄存器。
   - 机器码尺寸缩减 44%（1148 B $\rightarrow$ 644 B），VGPR 大幅下降至硬件最高占用率区间（最高达 10 waves/EU 理论满载 Occupancy）。

3. **分步交织流水载入与累加（Interleaved Dense Load-Accumulate Pipeline）**：
   - 在 4 路循环展开（Unroll-4）中，打破“先集中载入全部向量、后集中累加”的模式，改为单步“基址计算 $\rightarrow$ `float4` 载入 $\rightarrow$ `v_fmac` 累加”紧密交织。
   - 消除跨指令多组稠密加载寄存器的同时驻留，避免寄存器溢出与不必要的栈溢出（0 spill）。

4. **Non-Temporal 流式写回（`store_nt` with `slc`）**：
   - 输出矩阵 $C$ 采用 `__builtin_nontemporal_store`，生成带 `slc`（System Level Coherent）标记的 `global_store_dwordx4`，写回时绕过 L2 Cache 分配，将硬件完整的 8MB L2 Cache 空间完全留给稠密矩阵 $B$ 的数据复用。

5. **选做融合掩码接口完整实现（`ns_spmm_fused_mask`）**：
   - 基于 Wave64 `readfirstlane` 掩码字广播与 `__builtin_ctz` 前导零位步进，完成高性能 `kernel_fused_mask_vector4` 与边界标量分支，并通过了含奇数维度的 7 组全尺度精度测试。

---

## 硬件全量验证结果

在真实 DCU 0（Z200SM_80）上通过全部验证门禁：

### 1. 官方全量测试（`run_all.sh`）
- **正确性**：**18/18 PASS**，最大绝对误差 $< 9.5 \times 10^{-6}$，退出码 `0`。
- **基准性能与加速比（对比官方 naive baseline）**：
  - `longtail_1024x1024x256_d5.bin`：**0.125 ms**（**15.4x** 加速比）
  - `block_1024x1024x256_d25.bin`：**0.132 ms**（**8.11x** 加速比）
  - `extreme_2048x2048x512_d1pct.bin`：**0.080 ms**（**6.17x** 加速比）
  - `uniform_2048x2048x512_d10.bin`：**0.681 ms**（**6.98x** 加速比，有效带宽打满物理 HBM2）
  - `uniform_1024x1024x256_d50.bin`：**0.496 ms**（**4.24x** 加速比）
  - `misaligned_250x130x40_d30.bin`：**0.012 ms**（**2.77x** 加速比，逼近 12 µs 内核发射延迟极限）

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

- [2026-10-17 验收记录](FINAL_HANDOFF_20261017.md)
- [2026-10-16 阶段交付包](交付包/problem-2-final-20261016/README.md)
- [2026-10-05 历史交付报告](final-delivery-20261005/submission/README.md)
- [新账号迁移与操作手册](migration/20261008/RUNBOOK.md)
