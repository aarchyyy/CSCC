# 先导杯第二题（动态稀疏矩阵乘 SpMM）最终交付包

- **交付名称**：`P2_20261022`
- **源码 SHA256**：`2fe7a85ae88b85499b0e877dc63907af5b1491e169f11d9f17986de6fad697bd`
- **交付时间**：2026-10-22
- **目标硬件**：海光 DCU Z200SM_80（GCN5 / gfx906，64 CU，HBM2 4096-bit）
- **软件环境**：DTK 25.04，hipcc (Clang 15.0.0)

---

## 一、提交结构（严格 1–5 项）

```text
P2_20261022/
├── 1_源代码/                       # 第 1 项
│   ├── solution_template.hip       # 参赛主算子（2fe7a85）
│   ├── ns_spmm.h
│   └── test_spmm.hip
├── 2_编译脚本/                     # 第 2 项
│   └── Makefile
├── 3_技术报告/                     # 第 3 项
│   └── report.pdf                  # 4 页，含基准结果
├── 4_复现说明/                     # 第 4 项
│   └── README.md
└── 5_性能建模与系统设计/            # 第 5 项（可选）
    ├── 性能建模与系统设计_Task3.md
    └── stage3_validate.hip
```

本文件位于 `4_复现说明/`，即模板第 4 项；提交 ZIP 根为 `1/2/3/4/5`，不另设根 README。

`supporting/` 是外部复现/证据材料，不属于提交 ZIP：包含数据集、benchmark JSON、Stage3/midwidth 证据、`report.md`、历史 d429 报告、官方 `run_all`/`CMakeLists` 参考。

## 二、方案

- **Wave64 CSR 标量化广播**：`readfirstlane` 将同 wave 的行号、`val[p]`、`ci[p]` 提升为标量，减少 VMEM 与地址算术。
- **Dual4 / Quad4**：对齐 `N≤256` 或 `N≥512` 走 wave64 vector4；`N≥1024` 走 4 向量流 `quad4`；中宽 `256<N<512` 走 tile256 窗口。
- **流式写回**：输出 C 使用 `store_nt`（`slc`），避免写分配污染 L2，把 L2 留给矩阵 B 复用。
- **融合掩码**：`ns_spmm_fused_mask` 的 vector4 与标量回退。
- **数值安全**：长尾/孤立重行使用受误差界保护的 FP64 分段归约；其余路径保持原 FP32 累加顺序。

## 三、验证结果

### 1. 官方公开测试

- **18/18 PASS**，`ALL PUBLIC TESTS PASSED`，退出码 0；
- 4 内置 + 6 静态 + 8 动态全部通过；最大绝对误差在 `1e-6 ~ 1e-7` 量级。

### 2. 静态基准（50 次，6 项）

| 用例 | Baseline (ms) | 本方案 (ms) | 加速比 | 吞吐 (GFLOP/s) |
|---|---:|---:|---:|---:|
| block | 1.065 | 0.130 | 8.25x | 1057.47 |
| extreme | 0.498 | 0.081 | 6.14x | 531.62 |
| longtail | 1.935 | 0.125 | 15.43x | 213.97 |
| misaligned | 0.033 | 0.012 | 2.72x | 64.61 |
| uniform_1024 | 2.103 | 0.499 | 4.23x | 538.10 |
| uniform_2048 | 4.758 | 0.682 | 6.97x | 629.90 |
| **合计** | **10.392** | **1.529** | **6.80x** | — |

峰值 **15.43x（longtail）**。

### 3. Stage3 与 midwidth 重验

- Stage3：`VALIDATION_PASS static_cases=111 dynamic_frames=56`，90 组偏移与 stream 探测通过。
- midwidth 隔离 A/B（当前源 vs 同源去窗口，6 对 ×200）：public5 **1.000923**、unchanged8 **1.000979**、target16 **1.539784**、holdout24 **1.333874**，四项门槛全过；`wmh16_n508_mixed` 中位 0.995155、单对 0.464593，raw 保留。
- 结论：保留 midwidth 窗口；不是“全局最优/唯一可行”的证明，只是在已测面板上更稳的整包选择。

## 四、复现

从包根执行：

```bash
cd 2_编译脚本
make
```

`Makefile` 从 `1_源代码` 编译出 `test_spmm`。完整 18/18 与 6 项基准需要官方数据；本包的 supporting 提供了 `run_all.sh` + `5_评测数据集`，用于外部复现，不进入 submission ZIP：

```bash
cd supporting
bash run_all.sh
```

## 五、边界

- 技术报告：`3_技术报告/report.pdf`；基准 JSON：`supporting/6_基准对比结果/benchmark_results.json`（支持材料，不随 submission ZIP）。
- 验证证据：`supporting/7_验证证据/README.md`（支持材料，不随 submission ZIP）。
- d429 旧报告在 `supporting/historical/`，仅历史留存。
- `1058–1263 GB/s` 是 L2 放大后的**有效带宽**，不是 `rocprof` 计数器；隐藏数据分布未知，N=4096 的 quad4 相对 dual4 约 1.10x。
- “逼近物理极限/唯一可行”不是本包结论；本包是**在已测面板上最佳已验证**。

---

## 更新记录

- deepseek 2026-10-22：提交根严格 1–5；`Makefile` 作为唯一编译脚本；基准结果写入 `report.pdf`；数据集/证据/历史/CMake/run_all 移入 `supporting/`。
