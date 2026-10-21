# CSCC 先导杯竞赛仓库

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
    1. **Wave64 标量化广播（readfirstlane）**：元数据从向量 VMEM 迁移至标量 SMEM 广播，在真实非均匀稀疏数据集上带来 1.6x 端到端提速。
    2. **纯单发射 FMAC 流水线**：生成纯净 4 字节 `v_fmac_f32_e32` 指令，消灭冗余加法与寄存器开销，达成 10 waves/EU 理论满载 Occupancy。
    3. **交织向量流水线（Interleaved Load-Accumulate）**：Unroll-4 循环内即载即算，零寄存器溢出（0 spill）。
    4. **Non-Temporal 流式写回（`store_nt` with `slc`）**：写矩阵 $C$ 绕过 L2 Cache，为稠密矩阵 $B$ 腾出完整的 8MB L2 缓存复用空间。
    5. **融合掩码接口完整实现（`ns_spmm_fused_mask`）**：通过 7 组涵盖奇数维度的尺度与全零/全一掩码测试。
  - **性能表现**：
    - `longtail`：**0.125 ms**（**15.4x** 加速比）
    - `block`：**0.132 ms**（**8.11x** 加速比）
    - `extreme`：**0.080 ms**（**6.17x** 加速比）
    - `uniform_2048`：**0.681 ms**（**6.98x** 加速比，有效带宽打满物理 HBM2）
    - `uniform_1024`：**0.496 ms**（**4.24x** 加速比）
    - `misaligned`：**0.012 ms**（**2.77x** 加速比）
  - **精度验证**：
    - 官方测试：**18/18 PASS**，最大绝对误差 $< 9.5 \times 10^{-6}$，退出码 `0`。
    - Stage3 全集工业级测试：111 静态算例 + 56 帧动态流 + 90 组未对齐偏移探测 + 双流并发 **100% 全部 PASS**。
- **文档索引**：
  - [项目说明（README）](problem-2/README.md)
  - [交接文档（HANDOFF）](problem-2/HANDOFF.md)
  - [操作手册（RUNBOOK）](problem-2/RUNBOOK.md)

---

## 分支管理规范

- `main`：基线主分支，保持与远程主干一致。
- `feat/p1-initial-solution`：第一题优化分支。
- `feat/p2-solution` / `feat/p2`：第二题优化分支与镜像分支，基于最新 `main` 快进合并并保持严格一致。
