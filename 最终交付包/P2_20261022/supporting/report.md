# 先导杯第二题最终技术报告（2fe7a85）

- **交付版本**：`2fe7a85ae88b85499b0e877dc63907af5b1491e169f11d9f17986de6fad697bd`
- **交付日期**：2026-10-22
- **目标硬件**：海光 DCU Z200SM_80（GCN5 / gfx906，64 CU，HBM2 4096-bit）
- **软件环境**：DTK 25.04，hipcc (Clang 15.0.0)，CMake 3.26.3

## 摘要

本交付实现动态 CSR SpMM：`C[M,N] = A[M,K] × B[K,N]`。核心是 Wave64 行级标量化广播、Dual4/Quad4 向量流水、Non-Temporal 写回、融合掩码接口，以及长尾行的 FP64 安全回退。

官方公开测试 **18/18 PASS**；6 项静态基准合计由 **10.392 ms 降至 1.529 ms（6.80x）**；Stage3 **111 静态 + 56 动态** 全过；midwidth 窗口隔离重验四项门槛全过。

本报告只对上述已测面板负责：**“逼近带宽墙”有实测支撑，“100% 物理极限/唯一可行”不是本报告的结论**。

## 1. 版本与验证范围

| 文件 | SHA256 |
|---|---|
| `solution_template.hip` | `2fe7a85ae88b85499b0e877dc63907af5b1491e169f11d9f17986de6fad697bd` |
| `CMakeLists.txt` | `16854971592e6722b1649be6b0289bb1d16dc45b116767b82a87d232ab62bd1a` |
| `ns_spmm.h` | `4408483f08a7f928b860cf7d72c9126ba8e6646aa555944fb514d5774262e51d` |
| `test_spmm.hip` | `55836285e19014db9b88190a81b72cb7b712f8646610637ec6b67e330d94c965` |
| `run_all.sh`（官方） | `9f78e1efc05e670a8efa37a3eb37a6c899946dc23a06163fc9d3ee153bd51b7b` |

验证边界：

- 官方 18 项公开测试（4 内置 + 6 静态 + 8 动态），2026-10-22 连续 3 次通过。
- Stage3：111 静态、56 动态、90 组未对齐偏移、延迟依赖/非默认流/双流。
- midwidth：当前源 vs 同源去窗口的 6 对 ×200 隔离 A/B。
- 隐藏数据分布、官方排名与硬件计数器不在本报告范围内。

## 2. 算法与实现

### 2.1 CSR 标量化广播

同一 wave 内多线程处理同一行时，行号通过 `__builtin_amdgcn_readfirstlane` 提升为标量；`val[p]`、`ci[p]` 也只由标量通道读取并经 SMEM/标量寄存器广播。这样每 64 个 lane 共享一份 CSR 元数据，减少 VMEM 流量与地址算术。

### 2.2 Dual4 / Quad4

- 对齐且 `N≤256` 或 `N≥512`：wave64 vector4，每线程 1 个 `float4`。
- 对齐且 `N≥1024`：`quad4`，每线程 4 个独立 `float4`（16 个输出列），把一份 CSR 元数据平摊到 4 次稠密读取。
- 中宽 `256<N<512`：tile256 窗口，使用已有的 wave64 vector4 256 列布局。
- 其余：Dual4、register tile、wide scalar 或 FP64 安全路径。

10-21 实测（相对 Dual4）：`N=1024` 1.24x、`N=2048` 1.22x、`N=4096` 1.10x。

### 2.3 写回与缓存

输出 C 使用 `store_nt`（`slc`）非临时写回，避免写分配污染 8 MB L2；L2 留给矩阵 B 的跨行复用。

### 2.4 融合掩码

`ns_spmm_fused_mask` 提供 vector4 与标量两条路径；vector4 路径把 `valid4` 分支移出热循环，标量路径按位 `ctz` 步进。

### 2.5 数值安全

长尾/孤立重行使用受误差界保护的 FP64 分段归约；非重行保持原 FP32 CSR 顺序。该回退只处理 CTA 内孤立重行，不是全局负载均衡。

## 3. 正确性

### 3.1 官方公开测试

- 18/18 PASS，`ALL PUBLIC TESTS PASSED`，退出码 0。
- 3 次复跑一致；最大绝对误差在 `1e-6 ~ 1e-7` 量级。

### 3.2 Stage3

- `VALIDATION_PASS static_cases=111 dynamic_frames=56`，退出码 0。
- 覆盖 111 静态、56 动态、90 组 B/C 模 16 偏移、延迟依赖、非默认流与双流。
- 运行日志见 `supporting/7_验证证据/stage3_run.log`。

### 3.3 midwidth 隔离重验

- A：当前源 `2fe7a85`；B：同源仅删除 10 行 midwidth 分派。
- `matched_bench` 6 对 AB/BA ×200，30 case（public 6 + fresh 24）。

| panel | n | GM | 门槛 | 结果 |
|---|---:|---:|---:|---|
| public5 | 5 | 1.000923 | ≥0.99 | PASS |
| unchanged8 | 8 | 1.000979 | ≥0.99 | PASS |
| target16 | 16 | 1.539784 | ≥1.20 | PASS |
| holdout24 | 24 | 1.333874 | ≥1.05 | PASS |

- 无 case 六对全部 delay>10%。
- `wmh16_n508_mixed` 中位 0.995155，其中一对 0.464593；未触发全六对规则，raw 保留，不剔除。
- 结论：保留窗口；这是当前源上的重验结果，不是 10-17 R5 结论的简单翻转。

## 4. 性能

| 用例 | Baseline (ms) | 本方案 (ms) | 加速比 | 吞吐 (GFLOP/s) |
|---|---:|---:|---:|---:|
| block | 1.065 | 0.130 | 8.25x | 1057.47 |
| extreme | 0.498 | 0.081 | 6.14x | 531.62 |
| longtail | 1.935 | 0.125 | 15.43x | 213.97 |
| misaligned | 0.033 | 0.012 | 2.72x | 64.61 |
| uniform_1024 | 2.103 | 0.499 | 4.23x | 538.10 |
| uniform_2048 | 4.758 | 0.682 | 6.97x | 629.90 |
| **合计** | **10.392** | **1.529** | **6.80x** | — |

6 项合计由 **10.392 ms 降至 1.529 ms（6.80x）**，峰值 **15.43x（longtail）**。

### 4.1 带宽/延迟解释

- `uniform_2048` 0.682 ms 对应约 **1058–1263 GB/s** 的有效带宽（含 L2 放大）；这支持“该用例接近带宽墙”，但不是 `rocprof` 计数器实测的 HBM 利用率。
- `misaligned` 12 µs 已接近内核发射/队列调度下界；这是小例的**延迟下界**，不是所有 shape 的物理极限。
- 因此本报告使用“逼近/接近”而非“100% 物理极限”；没有硬件计数器时不宣称“唯一可行”。

## 5. 风险与边界

1. **隐藏分布未知**：公开 6 项 N≤512；`quad4` 主要面向 N≥1024 的隐藏场景，N=4096 只有约 1.10x，仍有 tiling/更多向量流的探索空间。
2. **midwidth**：窗口在已测面板通过，但 `wmh16` 存在单对异常；隐藏集若以 N508 类为主，收益有限。
3. **计时噪声**：微秒级 case 不能用官方 `--bench` 的 3 位小数判定；本报告使用 `matched_bench` 的 12 位小数与 guards。
4. **历史报告**：`supporting/historical/report-d429.md` 是 d429 旧版，仅历史留存；当前结论以本报告和 `supporting/6_基准对比结果/benchmark_results.json` 为准。
5. **重复性**：本报告引用 10-22 的 18/18 ×3、Stage3 与 midwidth 重验；未重新训练、未改官方数据。

## 6. 复现

```bash
cd 2_编译脚本
make
```

`Makefile` 从 `1_源代码` 编译出 `test_spmm`。完整 18/18 与 6 项基准使用 `supporting/run_all.sh` + `supporting/5_评测数据集`（外部复现材料，不进入 submission ZIP）；`supporting/run_all_official.sh` 是官方原始脚本参考，`supporting/CMakeLists.txt` 是官方 CMake 参考。

## 7. 证据索引

- `supporting/6_基准对比结果/benchmark_results.json`：6 项基准与合计。
- `supporting/7_验证证据/stage3_run.log`：Stage3 原始日志。
- `supporting/7_验证证据/midwidth_revalidation.md` / `midwidth_full_raw.json`：midwidth 重验摘要与 raw。
- `supporting/7_验证证据/official_18x3_summary.json`：三次官方运行汇总。
- `1_源代码/`：当前源码；`2_编译脚本/Makefile`：构建。
