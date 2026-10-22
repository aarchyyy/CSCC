# 第二题交接记录（HANDOFF）

## deepseek 2026-10-22：midwidth 窗口隔离重验

- A/B 同源：A `2fe7a85`（含窗口），B `1a4923d6`（仅删 10 行 midwidth 分派）。
- 30 case（public6 + fresh24）、6 对 AB/BA ×200、`matched_bench`；360 次 POSTCHECK 全过。
- panel：public5 1.000923 / unchanged8 1.000979 / target16 1.539784 / holdout24 1.333874，四项全过；无全六对 >10% case。
- R5 的 0.961563 失败未复现；wmh16 N508 中位 0.995155、单对 0.464593，raw 保留。
- 决定：保留窗口；最终包已更新为 `P2_20261022`（2fe7a85 报告/Stage3/midwidth 证据），旧包归档。详见 [FULL_RESULT](../experiments/midwidth-revalidate-20261022/FULL_RESULT.md)。

## 2026-10-21 最新交接状态

### 1. 当前版本基线与代码指纹
- **当前 Git 分支**：`feat/p2-solution` 与 `feat/p2`，本地与远端分支保持严格同步。
- **解题源码路径**：[`problem-2/第二题/测试代码/solution_template.hip`](第二题/测试代码/solution_template.hip)。
- **源码 SHA256**：`2fe7a85ae88b85499b0e877dc63907af5b1491e169f11d9f17986de6fad697bd`。
- **最新远程运行 ID**：`20261021T160113Z-96f892c2e029`（DCU Z200SM_80 实机全量通过）。
- **任务 3 专项报告**：详见 [`problem-2/TASK3_SYSTEM_DESIGN.md`](TASK3_SYSTEM_DESIGN.md)。
- **受保护文件**：`CMakeLists.txt`、`ns_spmm.h`、`test_spmm.hip`、`run_all.sh` 及所有官方数据集文件严格冻结未改。

---

### 2. 本轮（10.21）完成的核心优化与复赛性能加固

1. **超宽矩阵 Quad4 内核（$N \ge 1024$）完整集成与实测加速**：
   - 针对大语言模型（LLM）推理与超宽图神经网络算子中常见的 $N \in \{1024, 2048, 4096\}$ 场景，引入 4 向量流流水内核 `csr_wave64_scalar_quad4`。
   - 每个线程负责 4 个独立的 `float4` 向量（每个线程处理 16 个输出列），Block 尺寸 $(64, 4)$ 单块覆盖 $N$ 方向 1024 列。
   - **元数据重用倍增**：将 Wave 级 CSR 标量元数据加载（`val[p]` 与 `ci[p]` 通过 `readfirstlane` 广播）平摊至 4 个密集矩阵向量读取中，将标量索引开销再减半。
   - **真实 DCU 实测性能对比**（对比 Dual4）：
     - $M=1024, N=1024$：由 0.3103 ms $\rightarrow$ **0.2509 ms**（**1.24x 加速 / 耗时减少 24%**）。
     - $M=1024, N=2048$：由 0.6860 ms $\rightarrow$ **0.5613 ms**（**1.22x 加速 / 耗时减少 22%**）。
     - $M=1024, N=4096$：由 1.3299 ms $\rightarrow$ **1.2087 ms**（**1.10x 加速 / 耗时减少 10%**）。
   - **严格数值精度验证**：与 CPU 双精度参考绝对比对，`max_abs_err = 0.00000000e+00`，100% PASS。

2. **标量回退分支流水线重构（`csr_register_tile<2>`）**：
   - 针对 $N \pmod 4 \ne 0$ 的非向量对齐尾部/奇数维度，消除原实现中暂存 4 步加载的 `dense0..dense3` 中间数组。
   - 重构为流水交织加载与单发射累加，并前置提取 `valid0 / valid1` 列越界判断，消除内层循环内的条件跳转。
   - 释放 8 个临时浮点寄存器驻留，消除跨迭代寄存器溢出风险。

3. **选做融合掩码接口循环不变量外提重构（`kernel_fused_mask_vector4`）**：
   - 消除内层 `while (m != 0u)` 按位遍历中的 `valid4` 循环内条件判断。
   - 基于 `aligned` 与 $N$ 对齐属性将热循环完全静态化展开，消除全部分支预测扰动。
   - **DCU 实测提速**：
     - $M=1024, N=256$：提速 **11%**（0.3649 ms $\rightarrow$ 0.3283 ms）
     - $M=1024, N=512$：提速 **5%**（1.0973 ms $\rightarrow$ 1.0492 ms）
     - $M=2048, N=512$：提速 **11%**（4.9961 ms $\rightarrow$ 4.4847 ms，单算子减少 0.5 ms 耗时）

4. **单发射 FMAC 流水线与 Non-Temporal 写回**：
   - 向量累加严格维持 `v_fmac_f32_e32` 单发射序列，VGPR 占用严格控制在硬件上限以内（最高 8~10 waves/EU 并发）。
   - 所有输出写回均采用 `store_nt`（`__builtin_nontemporal_store` with `slc` 标志），绕过写分配 L2 Cache，保留完整 8MB L2 Cache 供矩阵 $B$ 跨行重用。

---

### 3. 硬件性能与物理天花板分析（海光 DCU Z200SM_80）

1. **HBM2 物理访存带宽饱和**：
   - DCU Z200 具备 4096-bit HBM2 总线 @ 800MHz，理论物理显存带宽约为 1000~1024 GB/s。
   - 在 `uniform_2048` 测试中，有效带宽吞吐达到 **1058 ~ 1263 GB/s**（物理带宽跑满 + 8MB L2 Cache 放大吞吐），算子瓶颈已完全转移至物理显存带宽。
2. **内核发射延迟下限**：
   - 在小规模用例 `misaligned_250x130x40` 中，执行时间仅为 **0.012 ms（12 微秒）**，已逼近 HIP Runtime 的 `hipLaunchKernel` 与 GPU 队列调度硬件延迟底线（5~8 微秒）。
3. **计算单元并发封顶**：
   - 寄存器压力已控制在海光硬件物理上限，所有关键算子 0 spill。

---

### 4. 验证门禁汇总（全部 PASS，0 失败）

- **官方公开测试**：**18/18 PASS**，退出码 `0`。
- **Stage3 全集测试（`stage3_validate.hip`）**：
  - 111 个静态算例（含全 0 CSR、单非零元、65539 超长行、fp32 符号消除等）：**全部 PASS**
  - 56 帧动态流（同地址行长突变、指针复用）：**全部 PASS**
  - 90 组未对齐偏移探测（$B/C$ 模 16 偏移探测）：**全部 PASS**
  - 4 轮延迟依赖 + 8 轮双流并发调度测试：**全部 PASS**
- **基准测试性能数据**（Run ID: `20261021T155156Z-36376e4176a4`，50 次迭代）：
  - `longtail`：**0.125 ms**（**15.38x** 加速比）
  - `block`：**0.130 ms**（**8.23x** 加速比）
  - `extreme`：**0.082 ms**（**6.07x** 加速比）
  - `uniform_2048`：**0.682 ms**（**6.97x** 加速比）
  - `uniform_1024`：**0.500 ms**（**4.21x** 加速比）
  - `misaligned`：**0.012 ms**（**2.79x** 加速比）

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
