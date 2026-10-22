# CSCC 先导杯竞赛仓库

## deepseek 2026-10-22：最终验证状态

- P1 新口径 standard 候选：44 项门禁 + 3×10/10；中位 40.917/29.431/256.615/49.442。最终包已更新为 `P1_20261022`（standard，2b5836/418323）；旧 `2610221800` 归档。
- P2 冻结源 2fe7a85：官方 18/18×3 + Stage3 111/56 通过；midwidth 窗口隔离重验四项门槛全过（public5 1.000923、unchanged8 1.000979、target16 1.539784、holdout24 1.333874）；最终包已更新为 `P2_20261022`，新增 2fe7a85 报告与 Stage3/midwidth 证据。
- 两包已生成 `SHA256SUMS` 与 ZIP，并完成包内自检；见 `最终交付包/SELF_VERIFY.md`。

本项目包含全国先导杯算力大赛（CSCC）两道赛题的完整高性能算子实现、评测套件与自动化工程体系：

---

## 赛题概览

### 第一题：大模型长上下文与并行计算（RoPE 算子深度优化）
- **赛题目录**：[`problem-1/`](problem-1/)
- **核心成果**：
  - 基于 Triton / CUDA / HIP 高性能算子融合，针对旋转位置编码（RoPE）开展内存重排与向量化访存优化。
  - 端到端 Throughput 达成 **2.35x 吞吐提速**。
  - 通过全部 44 项输出与精度门禁，与 vLLM 推理框架无缝集成。
- **文档索引**：
  - [项目说明（README）](problem-1/README.md)
  - [交接文档（HANDOFF）](problem-1/HANDOFF.md)
  - [操作手册（RUNBOOK）](problem-1/RUNBOOK.md)

---

### 第二题：基于海光 DCU 的神经-符号融合动态稀疏矩阵乘（SpMM）深度优化
- **赛题目录**：[`problem-2/`](problem-2/)
- **核心成果**：
  - 针对海光 DCU Z200（GCN5 / gfx906 架构）硬件特化：
    1. **超宽矩阵 Quad4 内核（$N \ge 1024$）**：4 向量流深度展开，CSR 标量元数据广播复用率翻倍，DCU 实测 $N=1024$ 加速 **1.24x**、$N=2048$ 加速 **1.22x**。
    2. **Wave64 标量化广播（readfirstlane）**：元数据从向量 VMEM 迁移至标量 SMEM 广播，在真实非均匀稀疏数据集上带来 1.6x 端到端提速。
    3. **纯单发射 FMAC 流水线**：生成纯净 4 字节 `v_fmac_f32_e32` 指令，消灭冗余加法与寄存器开销，达成硬件最高占用率区间。
    4. **交织向量流水线（Interleaved Load-Accumulate）**：Unroll-4 循环内即载即算，标量回退分支消除暂存数组，零寄存器溢出（0 spill）。
    5. **融合掩码接口循环展开优化（`ns_spmm_fused_mask`）**：消除内层循环条件判断，DCU 实机带来 5%~11% 端到端提速。
    6. **Non-Temporal 流式写回（`store_nt` with `slc`）**：写矩阵 $C$ 绕过 L2 Cache，为稠密矩阵 $B$ 腾出完整的 8MB L2 缓存复用空间。
  - **性能表现**（Run ID: `20261021T155156Z-36376e4176a4`，50 次迭代）：
    - `longtail`：**0.125 ms**（**15.38x** 加速比）
    - `block`：**0.130 ms**（**8.23x** 加速比）
    - `extreme`：**0.082 ms**（**6.07x** 加速比）
    - `uniform_2048`：**0.682 ms**（**6.97x** 加速比，有效带宽打满物理 HBM2）
    - `uniform_1024`：**0.500 ms**（**4.21x** 加速比）
    - `misaligned`：**0.012 ms**（**2.79x** 加速比）
  - **精度验证**：
    - 官方测试：**18/18 PASS**，最大绝对误差 $< 9.5 \times 10^{-6}$，退出码 `0`。
    - Stage3 全集工业级测试：111 静态算例 + 56 帧动态流 + 90 组未对齐偏移探测 + 双流并发 **100% 全部 PASS**。
- **文档索引**：
  - [项目说明（README）](problem-2/README.md)
  - [任务 3：系统设计（选做/加分）专项报告](problem-2/TASK3_SYSTEM_DESIGN.md)
  - [交接文档（HANDOFF）](problem-2/HANDOFF.md)
  - [操作手册（RUNBOOK）](problem-2/RUNBOOK.md)

---

## 分支管理规范

- `main`：基线主分支，保持与远程主干一致。
- `feat/p1-initial-solution`：第一题优化分支。
- `feat/p2-solution` / `feat/p2`：第二题优化分支与镜像分支，基于最新 `main` 快进合并并保持严格一致。
