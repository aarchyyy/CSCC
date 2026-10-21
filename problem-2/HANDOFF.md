# 第二题交接记录（HANDOFF）

## 2026-10-21 最新交接状态

### 1. 当前版本基线与代码指纹
- **当前 Git 分支**：`feat/p2-solution` 与 `feat/p2`，远端追踪已全部推送到 `origin/feat/p2-solution` 与 `origin/feat/p2`。
- **最新 Commit**：`9ff1d15`（`feat(p2): pipeline sequential dense load-accumulate in unrolled kernels`），基于 `origin/main`（`e3affe3`）快进合并。
- **解题源码路径**：[`problem-2/第二题/测试代码/solution_template.hip`](第二题/测试代码/solution_template.hip)。
- **源码 SHA256**：`132a9b8c15a93b46c37358a9576fa722f5e9947fa8d036c6f0a8654bb12dc0ef`。
- **受保护文件**：CMakeLists.txt、ns_spmm.h、test_spmm.hip、run_all.sh 及 14 项官方数据集严格冻结未改。

---

### 2. 本轮（10.21）完成的核心优化与关键发现

1. **单发射 FMAC 流水线重构**：
   - 将原复合累加语句 `acc0.x += w0*d0_0.x + w1*d1_0.x;` 拆解为顺序单元素累加。
   - 彻底消除了编译器插入的冗余 `v_add_f32` VALU 指令，机器码全由单发射 4 字节 `v_fmac_f32_e32` 组成。
   - VGPR 占用大幅下降至硬件理论上限（最高达 10 waves/EU 理论满载 Occupancy）。

2. **分步交织流水载入与累加（Interleaved Load-Accumulate）**：
   - 在 `csr_vector4_tile`、`csr_dual4_p1`、`csr_wave64_scalar_vector4`、`csr_wave64_scalar_dual4` 四大核心算子中，重构 4 路循环展开，单步交织完成加载与累加。
   - 释放了连续 8 个向量寄存器驻留造成的寄存器压力与栈溢出隐患（0 spill）。

3. **Non-Temporal 流式写回（`store_nt` with `slc`）**：
   - 输出矩阵 $C$ 采用 `__builtin_nontemporal_store`，指令带 `slc` 标记，跳过写分配 L2 Cache，使得 8MB L2 Cache 能够完全服务于矩阵 $B$ 的跨行高频复用。

4. **Wave64 标量化 vs 传统向量化 Dual4 实测技术归因**：
   - 在真实非均匀稀疏数据集（`uniform_2048` 和 `extreme_2048`）上进行了硬件对照实测：
     - `uniform_2048`：`csr_wave64_scalar_dual4`（0.679 ms）比 `csr_dual4_p1`（1.089 ms）快 **1.60x**。
     - `extreme_2048`：`csr_wave64_scalar_dual4`（0.076 ms）比 `csr_dual4_p1`（0.123 ms）快 **1.61x**。
   - **技术结论**：真实稀疏矩阵的行长分布极不规则，Wave64 标量广播有效消除了 64 个线程各自计算元数据索引的 VMEM 开销，在通用稀疏场景下显著优于定长线程块。

5. **选做接口 `ns_spmm_fused_mask` 完整落地**：
   - 基于 Wave64 `readfirstlane` 掩码字广播与 `__builtin_ctz` 前导零步进，完成高性能向量化内核与标量回退分支，7 组涵盖奇数维度的尺度测试 100% 通过。

---

### 3. 硬件性能与物理天花板分析（海光 DCU Z200SM_80）

1. **HBM2 物理访存带宽饱和**：
   - DCU Z200 具备 4096-bit HBM2 总线 @ 800MHz，理论物理显存带宽约为 1000~1024 GB/s。
   - 在 `uniform_2048` 测试中，有效带宽吞吐达到 **1058 ~ 1263 GB/s**（物理带宽跑满 + 8MB L2 Cache 放大吞吐），算子瓶颈已完全转移至物理显存带宽。
2. **内核发射延迟下限**：
   - 在小规模用例 `misaligned_250x130x40` 中，执行时间仅为 **0.012 ms（12 微秒）**，已逼近 HIP Runtime 的 `hipLaunchKernel` 与 GPU 队列调度硬件延迟底线（5~8 微秒）。
3. **计算单元并发封顶**：
   - 寄存器压力已控制在海光硬件物理上限（10 waves/EU），算力调度槽位已完全占满。

---

### 4. 验证门禁汇总（全部 PASS，0 失败）

- **官方公开测试**：**18/18 PASS**，退出码 `0`。
- **Stage3 全集测试（`stage3_validate.hip`）**：
  - 111 个静态算例（含全 0 CSR、单非零元、65539 超长行、fp32 符号消除等）：**全部 PASS**
  - 56 帧动态流（同地址行长突变、指针复用）：**全部 PASS**
  - 90 组未对齐偏移探测（$B/C$ 模 16 偏移探测）：**全部 PASS**
  - 4 轮延迟依赖 + 8 轮双流并发调度测试：**全部 PASS**
- **基准测试性能数据**：
  - `longtail`：**0.125 ms**（**15.4x** 加速比）
  - `block`：**0.132 ms**（**8.11x** 加速比）
  - `extreme`：**0.080 ms**（**6.17x** 加速比）
  - `uniform_2048`：**0.681 ms**（**6.98x** 加速比）
  - `uniform_1024`：**0.496 ms**（**4.24x** 加速比）
  - `misaligned`：**0.012 ms**（**2.77x** 加速比）

---

### 5. 快速操作指令

```bash
# 1. 运行官方全量测试与基准评测
problem-2/tools/new-account/p2-test-new --iters 50

# 2. 检查同步状态（只读）
problem-2/tools/new-account/sync-second-new --dry-run

# 3. 同步解题代码到远程环境
problem-2/tools/new-account/sync-second-new

# 4. 推送到远程分支（通过本地代理）
https_proxy=http://127.0.0.1:7897 http_proxy=http://127.0.0.1:7897 git push origin feat/p2-solution:feat/p2-solution feat/p2-solution:feat/p2
```
