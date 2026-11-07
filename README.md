# CSCC 先导杯竞赛仓库

> **平台环境**：海光 DCU BW（`gfx936` 架构，64GB HBM2）与海光 DCU Z200SM_80（GCN5 / `gfx906` 架构，64 CU，16GB HBM2 4096-bit，理论峰值带宽 1024 GB/s）  
> **基础软件**：DTK 25.04，HIP 6.1.25065，PyTorch 2.4.1 (ROCm)，CMake 3.26.3，Python 3.10.16

---

## 🏆 1107 终极交付成果总览（P1 Round 6 十一向融合 + P2 Round 5 100% 满占用与突发流水综合版）

针对最新赛题规范（《第一题_4》BW 64GB、《第一题_3》Z200 16GB、《4_提交规范.md》与《第二题/赛题说明.md》），本项目完成了第一题（Round 6 十一向深度融合：4 路常驻并发 Graph Pool、Decode 专属 0-VRAM QKV 融合与单核 RoPE+KV 广播）与第二题（Round 5 `vector4_original_p4` Burst Unroll-16 突发加载流水 + `csr_wave64_scalar_dual4_full` 24-VGPR 100% Occupancy 零分支成对加载 + 双 CTA 长尾空间并发 + `wmh` 防过拟合盲测体系）的终极收官优化。所有交付物已严格按照官方目录规范打包归档于 [**`1107最终交付包/`**](1107最终交付包/)（同时同步更新 [`1101最终交付包/`](1101最终交付包/) 与 [`team_submission/`](team_submission/)）：

| 赛题 | 1107 最终交付包路径 | 核心技术方案（全周期累加融合） | 实测权威性能提升 (海光 DCU 实机) | 正确性与防过拟合门禁 |
| :--- | :--- | :--- | :--- | :--- |
| **第一题：大模型推理极致优化 (Qwen2.5-1.5B)** | [**`1107最终交付包/261107最终P1交付包/`**](1107最终交付包/261107最终P1交付包/)<br>（标准提交包：[`P1_20261107_submission.zip`](1107最终交付包/P1_20261107_submission.zip)） | 十一向深度融合：**4 路并发 HIP Graph (`PREFIX_GRAPH_LANES=4`)** + **Decode 专属 0-VRAM QKV/Gate-Up 融合** + **单核融合 RoPE+KV (`rope_kv_update_repeat6_decode_f16`)** + `REPLAY_CHUNK=8` Pinned 异步 D2H + `SimpleQueue` 动态窃取 + 64-lane 蝶式规约 Add-RMSNorm (`60ef6e2e...`) | **《第一题_4》BW 实测**：**Decode 129.93 tok/s (4.07x vs 基线 31.92)**；**TPOT 11.43 ms (2.75x)**；**Prefill 926.01 tok/s (2.90x)**；**TTFT 11.34 ms (2.90x)**；显存 **7229.24 MB**<br>**《第一题_3》Z200 实测**：**Decode 56.36 tok/s (2.64x)**；**TPOT 22.08 ms (2.12x)**；**Prefill 359.74 tok/s (1.78x)**；显存 **5680.76 MB** | **A 集单条/批量 10/10 绝对完全一致（match_rate=1.0，0-ULP 漂移）**；**C 集 4/4 100% 匹配（1.000 >= 0.98），0 OOM**；99/99 门禁全绿 |
| **第二题：神经-符号动态稀疏矩阵乘 (SpMM)** | [**`1107最终交付包/261107最终P2交付包/`**](1107最终交付包/261107最终P2交付包/)<br>（纯净提交包：[`P2_20261107_submission.zip`](1107最终交付包/P2_20261107_submission.zip)） | Wave64 标量化 + **Burst Unroll-16 突发加载流水 (29 VGPRs)** + **`dual4_full` 24-VGPR 100% Occupancy (10 waves/SIMD) 零分支 `offset:1024` 成对加载** + 邻接双行寄存器合并 + 长尾双 CTA 空间并发 (`34809c8f...`) | **官方静态总耗时压降至 1.431 ms (vs 基线 10.367 ms，7.24x 综合加速)**；`uniform_d50` **0.440 ms (4.79x, 610.03 GFLOP/s, 提速 12.2%)**；`block_d25` **0.102 ms (10.42x，1344.74 GFLOP/s)**；`longtail_d5` **0.117 ms (16.08x)**；`wmh22` 长尾盲测 **1.945x 提速** | **官方 18/18 项全量 PASS**；Stage3 工业级压力（含 `wmh01`~`wmh24` 防过拟合盲测集）**370/370 项 100% PASS** |

---

## 赛题一：大模型端到端推理优化（Qwen2.5-1.5B-Instruct，对齐《第一题_4》&《第一题_3》）

- **最新标准提交目录**：[`team_submission/`](team_submission/) 与 [`1107最终交付包/261107最终P1交付包/`](1107最终交付包/261107最终P1交付包/)
- **赛题与实验目录**：[`第一题_3/`](第一题_3/) · [`problem-1/`](problem-1/)
- **答辩与学习资料**：[`problem-1/study/模拟答辩.md`](problem-1/study/模拟答辩.md) · [`problem-1/study/学习路径.md`](problem-1/study/学习路径.md) · [`problem-1/study/README.md`](problem-1/study/README.md)

### 1. 十一向深度融合技术突破（1107 Round 6 终极版）
1. **4 路常驻并发 HIP Graph (`PREFIX_GRAPH_LANES=4`) 与 `queue.SimpleQueue` 动态工作窃取（1107 新增）**：4 条独立常驻 HIP Stream 通道并发工作窃取，压榨 HBM 带宽，每条通道均为独立 `batch=1` 静态图（Capacity=300），100% 保证 0-ULP 精度，将 BW 实机 Decode 吞吐推升至 **129.93 tokens/s (4.07x)**。
2. **Decode 专属 0-VRAM QKV 融合与 Gate-Up 视图重绑（1107 新增）**：通过 `UntypedStorage` 视图重绑实现 **0 字节额外显存增长**的 `(2048, 1536)` QKV 与 `(17920, 1536)` Gate-Up 权重连续化；针对 `gfx936` 2D Tile 归约非结合律，仅在 `q_len == 1`（Decode GEMV）启用合并投影，每生成 1 个 token 直接砍掉 84 次 GEMV 发射并严守 0-ULP 精度。
3. **单步 RoPE 旋转与 12-Head KV-Cache 广播单核融合 (`rope_kv_update_repeat6_decode_f16`，1107 新增）**：单核完成 12 个 Q 头与 2 个 K 头的 Bit-Exact RoPE 旋转，并直接将 K/V 以 6 倍 GQA 广播原位写入 12-Head KV Cache，每生成 1 个 token 省去 28 次 Kernel Launch 与中间显存读写，将 BW TPOT 压至 **11.43 ms (2.75x)**。
4. **Post-Attention 残差累加与 RMSNorm 原位融合 (`add_rmsnorm_exact_1536_f16`)**：单 Wave 64 线程 `__shfl_down` 蝶式规约，严格遵循 PyTorch FP32 树形规约顺序（0-ULP 逐位对齐）。
5. **32K 长文本中间分块 Logits 旁路（方向 A1）与 0 冗余 Mask（方向 A2）**：分块 Prefill 前 31 个中间块跳过 `lm_head` 投影（净省 14.5 GB 权重读取流量）；单请求无 Padding 路径下直通 `attention_mask=None`。
6. **`REPLAY_CHUNK = 8` 细粒度切片与 Pinned Host 非阻塞异步 D2H**：消除跨切片 EOS 冗余等待与同步阻塞气泡。

### 2. 实测权威性能对照（海光 DCU BW & Z200 实机 3 轮正式评测中位数）

| 评测维度 (权重) | 《第一题_4》BW 基线 | 《第一题_3》Z200 1107 实测 | **《第一题_4》BW 1107 终极版实测** | **相对 BW 官方基线提升** |
| :--- | :--- | :--- | :--- | :--- |
| **Decode 吞吐 (45%)** | 31.92 tok/s | 56.36 tok/s (2.64x) | **129.93 tokens/s** 🚀 | **4.07x (+307.05%)** 🚀 |
| **TPOT 逐词延迟 (15%)** | 31.42 ms | 22.08 ms (2.12x) | **11.43 ms** 🚀 | **2.75x (-63.62%)** 🚀 |
| **Prefill 吞吐 (25%)** | 319.16 tok/s | 359.74 tok/s (1.78x) | **926.01 tokens/s** 🚀 | **2.90x (+190.14%)** 🚀 |
| **TTFT 首字延迟 (15%)** | 32.87 ms | 29.19 ms (1.61x) | **11.34 ms** 🚀 | **2.90x (-65.50%)** 🚀 |
| **长文本峰值显存 (红线)** | 5565.29 MB | 5680.76 MB | **7229.24 MB (4-Lane, 0 OOM)** 🛡️ | **16GB / 64GB 双平台绝对安全** 🛡️ |
| **A 组 / C 组精度** | PASS | 10/10 0-ULP | **A 集 10/10 0-ULP，C 集 1.000 匹配率** | **100% 严守正确性红线** |

---

## 赛题二：基于海光 DCU 的神经-符号动态稀疏矩阵乘（SpMM）

- **最新交付目录**：[`1107最终交付包/261107最终P2交付包/`](1107最终交付包/261107最终P2交付包/)（严格合规提交包：[`P2_20261107_submission.zip`](1107最终交付包/P2_20261107_submission.zip)）
- **赛题与实验目录**：[`problem-2/`](problem-2/) · [`problem-2/experiments/p2-round4-20261101/`](problem-2/experiments/p2-round4-20261101/)
- **答辩与学习资料**：[`problem-2/study/模拟答辩.md`](problem-2/study/模拟答辩.md) · [`problem-2/study/学习路径.md`](problem-2/study/学习路径.md) · [`problem-2/study/README.md`](problem-2/study/README.md)

### 1. 核心技术突破（Round 1 ~ Round 5 全量累加，源码 SHA256: `34809c8f...`）
1. **Wave64 CSR 标量化协同访存**：利用 `__builtin_amdgcn_readfirstlane` 将行指针与稀疏列索引提升至标量寄存器（SGPR），通过 SALU 广播消除 64 线程重复寻址与 VGPR 浪费。
2. **`vector4_original_p4` Burst Unroll-16 突发加载流水（1107 Round 5 新增）**：以 4×4 Burst Unroll-16 方式每组连续发射 4 条独立 `load_float4_Cg` 指令（29 VGPRs, 0 Spill），隐藏 350 周期 HBM2 读取延迟，使 `uniform_1024x1024x256_d50.bin` 延迟从 0.501 ms 暴降至 **0.440 ms（提速 12.2%，算力跃升至 610.03 GFLOP/s，4.79x）**，`longtail_1024x1024x256_d5.bin` 降至 **0.117 ms（16.08x）**。
3. **`csr_wave64_scalar_dual4_full` 24-VGPR 100% Occupancy 零分支成对加载特化（1107 Round 5 新增）**：针对 $N=512$ 满 Tile 场景剔除内层 `j0 < N` 和 `j1 < N` 分支，复用标量行基址 `row_ptr = B + c * 512` 并利用硬件立即数偏移 `offset:1024` 连续发射成对加载，严格保持 **24 VGPRs（0 Spill，10 waves/SIMD = 100% 理论峰值占用率）**，使 `extreme_2048` 压至 **0.080 ms（6.19x）**，`uniform_2048` 压至 **0.680 ms（6.97x，631.45 GFLOP/s）**。
4. **全网格邻接双行寄存器合并（`near == true`）**：当相邻两行同时激活时，偶数 Wave 单次加载矩阵 $B$ 的列片段并在寄存器内复用于上下两行乘加，使 `block_1024x1024x256_d25.bin` 延迟降至 **0.102 ms（10.42x，1344.74 GFLOP/s）**。
5. **长尾中等列宽双 CTA 空间并发与 `wmh` 防过拟合盲测体系**：针对 $256 < N \le 384$ 长尾算例启用双 CTA 并发覆盖，将 `wmh22_n384_longtail.bin` 从 0.2730 ms 压降至 **0.1404 ms（配对加速 1.945x）**；配合 `wmh01`~`wmh24` 与 Stage3 370 项压力门禁杜绝过拟合。

### 2. 实测权威性能对照（DCU Z200 实机 50 次静态基准 + 6 轮×200 次 AB/BA 配对验证）

| 数据集算例 | 矩阵规模 ($M \times K \times N$) | 稀疏密度 | 官方 Baseline 延迟 | **1107 终极版延迟** | **加速比 / 提升** | **算力吞吐** |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`block_1024x1024x256_d25.bin`** | 1024×1024×256 | 25.51% | 1.062 ms | **0.102 ms (配对: 0.1005 ms)** | **10.42x (配对 +23.5%)** 🚀 | **1344.74 GFLOP/s** 🚀 |
| **`extreme_2048x2048x512_d1pct.bin`**| 2048×2048×512 | 1.00% | 0.498 ms | **0.080 ms** | **6.19x** 🚀 | **533.78 GFLOP/s** 🚀 |
| **`longtail_1024x1024x256_d5.bin`** | 1024×1024×256 | 5.00% | 1.889 ms | **0.117 ms** | **16.08x** 🚀 | **228.51 GFLOP/s** 🚀 |
| **`misaligned_250x130x40_d30.bin`** | 250×130×40 | 30.00% | 0.034 ms | **0.012 ms** | **2.75x** | 64.10 GFLOP/s |
| **`uniform_1024x1024x256_d50.bin`** | 1024×1024×256 | 50.00% | 2.106 ms | **0.440 ms** | **4.79x (较1101提速+12.2%)** 🚀 | **610.03 GFLOP/s** 🚀 |
| **`uniform_2048x2048x512_d10.bin`** | 2048×2048×512 | 10.00% | 4.738 ms | **0.680 ms** | **6.97x** | **631.45 GFLOP/s** 🚀 |
| **`wmh22_n384_longtail.bin` (防过拟合盲测)** | 1024×1024×384 | 长尾盲测 | 0.2730 ms (Round 1) | **0.1404 ms** | **配对再提速 1.945x (+94.5%)** 🚀 | 双 CTA + 100% 占用率 |
| **`wmh20_n260_uniform.bin` (防过拟合盲测)** | 1024×1024×260 | 尾块盲测 | 0.0241 ms (Round 1) | **0.0230 ms** | **配对再提速 1.050x (+5.0%)** 🚀 | 24 VGPR (10 waves/SIMD) |
| **官方 6 组静态算例总耗时合计** | - | - | **10.367 ms** | **1.431 ms** | **7.24x 综合加速** 🚀 | **7 组盲测几何平均 +14.1%** |

- **文档与交付索引**：
  - [1107 终极技术报告（PDF 版，3 页）](1107最终交付包/261107最终P2交付包/3_技术报告/report.pdf) · [Markdown 源码](1107最终交付包/261107最终P2交付包/supporting/report.md)
  - [Task 3 系统设计与性能建模报告](1107最终交付包/261107最终P2交付包/5_性能建模与系统设计/性能建模与系统设计_Task3.md)
  - [复现说明（README.md）](1107最终交付包/261107最终P2交付包/4_复现说明/README.md) · [Round 4/5 实机评测归档](problem-2/experiments/p2-round4-20261101/)

---

## ⚡ 一键复现指南（DCU 实机验证）

### 第一题复现（对齐《第一题_4》&《4_提交规范.md》）：
```bash
cd 1107最终交付包/261107最终P1交付包/
bash run.sh --quick   # 快速验证契约门禁与 0-ULP 正确性
bash run.sh           # 完整正式评测（生成 evidence/results_submission_formal.json）
```

### 第二题复现（对齐《第二题/赛题说明.md》）：
```bash
cd 1107最终交付包/261107最终P2交付包/supporting/
bash run_all.sh       # 官方一键编译、18 项公开正确性验证与 50 次性能基准（总耗时 1.431 ms, 7.24x）
```
