# CSCC 先导杯竞赛仓库

## 第一题：Qwen2.5-1.5B-Instruct 推理优化（20261118-v4.1，0-ULP 合并LDS矩阵核、融合归约归一化与UVA直写）

- **最新交付目录**：[`team_submission/`](team_submission/)、[`team_submission/report.md`](team_submission/report.md)，标准归档包 [`P1终极融合交付_20261118.zip`](P1终极融合交付_20261118.zip)。在 16 槽位 2-Head KV 缓存、单图位置无关解码与 `B=1..16` 共享权重批解码架构上，进一步完成零溢出 4-Chunk 合并 LDS `v_mmac` 解码/短 Prefill MLP（`M=2..32`）、192-WG Split-4 `o_proj`、跨算子融合 `postgsu_add_rmsnorm_exact_1536_kernel`（每步解码省去 56 次核发射）、零溢出合并 LDS `lm_head_lds_k128_lb3_kernel` 以及图内 H2D + UVA 锁页主机直写。
- **独立三轮练习评测中位数**（[`team_submission/evidence/ultimate_full3.json`](team_submission/evidence/ultimate_full3.json)）：TTFT **5.6565 ms**（较 v3 `70b0e6e` 再降 22.87%）、Prefill **1856.28 tok/s**（较 v3 +29.64%）、Decode **1883.18 tok/s**（较 v3 +63.52%）、TPOT **4.4863 ms**（较 v3 再降 1.96%）；全图池初始化约 **70.76 s**，长上下文 `C` 进程 PyTorch 峰值已分配显存中位数 **5916.64 MiB**。
- **同模型 8 轮 `ABBA BAAB` 配对测试**（[`team_submission/evidence/paired_ultimate.json`](team_submission/evidence/paired_ultimate.json)，同一内存模型交替运行未修改 `13deb1b` 对照与本版）：TTFT **10.9069 → 5.8248 ms（−46.60%）**，Prefill **962.70 → 1802.64 tok/s（+87.25%，1.872x）**，TPOT **7.5678 → 4.6461 ms（−38.61%）**，Decode **241.72 → 1826.14 tok/s（+655.48%，7.555x，批墙钟 10.5907 → 1.4019 s）**；本版单/批 10/10 一致且 4 轮输出哈希完全确定。
- **实际 `run.sh` 从头重编译三轮复测与防御门禁**（[`team_submission/evidence/smoke_verification.json`](team_submission/evidence/smoke_verification.json)）：退出码 `0`，TTFT **5.6432 ms**、Prefill **1860.64 tok/s**、Decode **1881.89 tok/s**、TPOT **4.4787 ms**。累计六轮官方练习评测 `A` 单/批各 `10/10 exact`、`C` 四条（8K–32K）`position_match_rate` 均为 `1.0` 且无 OOM；通过 18 项真实 GPU 图捕获 `lm_head` `NaN`/`Inf` 立即停机检查、512 组真实权重边界激活校验及 5 项 CLI 负向参数拦截检查。
- **合规与边界说明**：保持原始 FP16 权重（`QUANTIZATION=none`）、`SDPBackend.MATH`、`TOKEN_SEMANTICS=standard`、`REPLAY_CHUNK=1` 及每次前向 `isfinite` 检查；预留 `W8A16Linear`（INT8 存储 + FP16 动态反量化）默认关闭。正式 `evaluation_policy.json` 的 C 阈值仍为 `null`，以上为 `practice_policy.json`（`0.98`）练习策略下的自测通过，不等同正式比赛最终验收；历史 `70b0e6e`（v3）、`13deb1b` 与 `c384103` 凭证归档于 `team_submission/evidence/history/`。详见 [`problem-1/experiments/20261118-v4-apex/README.md`](problem-1/experiments/20261118-v4-apex/README.md)。

复现：

```bash
export CONTEST_CODE_DIR=/组委会提供的完整评测工作目录/code
export MODEL_PATH=/组委会指定的模型目录/Qwen2.5-1.5B-Instruct
cd team_submission
bash run.sh --formal --policy "$CONTEST_CODE_DIR/config/practice_policy.json"
```
---

## 赛题二：基于海光 DCU 的动态稀疏矩阵乘（SpMM）

- **最新交付目录**：[`P2融合交付_20261112/`](P2融合交付_20261112/)
  - 标准提交包：[`P2融合交付_20261112/P2融合标准源码包_20261112.zip`](P2融合交付_20261112/P2融合标准源码包_20261112.zip)
  - 完整归档包：[`P2融合交付_20261112/P2融合完整版_20261112.zip`](P2融合交付_20261112/P2融合完整版_20261112.zip)
  - 技术报告：[`P2融合交付_20261112/交付包/3_技术报告/report.pdf`](P2融合交付_20261112/交付包/3_技术报告/report.pdf)（4 页，绑定当前源码 SHA256 与本轮实测）
  - 交付说明：[`P2融合交付_20261112/交付说明.md`](P2融合交付_20261112/交付说明.md)
- **源码 SHA256**：`724010a9a401b15c6ee79488cacf253571a77052dc732cc99c6cc3f468efd94e`
- **测试环境**：海光 DCU BW 实例（Hygon `gfx936`，64 GiB 显存），DTK / ROCm，`-O3 -std=c++17 -DNDEBUG`

### 1. 实机性能对比（最新交付版 vs Baseline）

测试基于官方评测测试器 `test_spmm.hip` 与 6 个公开评测数据集。为确保严谨，下表同时列出**赛题目标硬件 Z200SM_80（`gfx906`）上的官方原始朴素基准**与**本次 BW 实例（`gfx936`）上的同机实测基准**（对应实测日志 [`P2融合交付_20261112/验证/validation/results/public.log`](P2融合交付_20261112/验证/validation/results/public.log)）：

| 评测算例 | 矩阵规模 ($M \times K \times N$) | 稀疏密度 | Z200 官方基线 (gfx906) | BW 实测基线 (spmm_naive) | 最新交付版 (BW gfx936) | BW 同机加速比 | 算力吞吐 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `block_1024x1024x256_d25.bin` | 1024×1024×256 | 25.51% | 1.062 ms | 0.861 ms | **0.066 ms** | **13.03x** 🚀 | 2073.82 GFLOP/s |
| `extreme_2048x2048x512_d1pct.bin`| 2048×2048×512 | 1.00% | 0.498 ms | 0.143 ms | **0.023 ms** | **6.12x** 🚀 | 1836.10 GFLOP/s |
| `longtail_1024x1024x256_d5.bin` | 1024×1024×256 | 5.00% | 1.889 ms | 1.617 ms | **0.030 ms** | **53.81x** 🚀 | 893.30 GFLOP/s |
| `misaligned_250x130x40_d30.bin` | 250×130×40 | 30.00% | 0.034 ms | 0.029 ms | **0.010 ms** | **2.77x** | 75.39 GFLOP/s |
| `uniform_1024x1024x256_d50.bin` | 1024×1024×256 | 50.00% | 2.106 ms | 1.347 ms | **0.111 ms** | **12.17x** 🚀 | 2425.25 GFLOP/s |
| `uniform_2048x2048x512_d10.bin` | 2048×2048×512 | 10.00% | 4.738 ms | 1.229 ms | **0.166 ms** | **7.41x** 🚀 | 2587.98 GFLOP/s |
| **公开六个静态算例总耗时合计** | - | - | **10.367 ms** | **5.226 ms** | **0.406 ms** | **12.87x 综合加速** 🚀 | **几何平均 10.12x** |

> **基准口径辨析**：
> 1. **Z200 官方基线**（总时延 10.367 ms）：为赛题组在官方目标硬件 Z200SM_80（`gfx906`，16GB HBM2）上运行朴素实现 `spmm_naive` 测得的标准基线；
> 2. **BW 实测基线**（总时延 5.226 ms）：为在海光 DCU BW 实例（`gfx936`，64GB HBM2）上同一测试脚本内运行相同 `spmm_naive` 测得的数据（BW 显存带宽与主频更高，朴素核耗时相应更短）；
> 3. **最新交付版收益**：在 BW 同机环境下，交付版将 6 算例总耗时压缩至 **0.406 ms**（同机加速 **12.87x**）；在与上一版高性能修订版（`38235757`）的六轮 200 迭代配对测试中，长尾算例耗时进一步压降至 0.1114 ms（提速 **2.904x**），公开六项等权几何平均加速比为 **1.224x**。

### 2. 主要成果与核心架构

1. **聚簇重行四 wave 协作与局部 double 累加**：在线识别超长重行并启用四个 wave 分段协作，局部以 double 累加并在共享内存归并后转为 float 输出，兼顾数值鲁棒性并消除全局双精度重算的显存与调度开销。
2. **三路重行加载流水**：重行主循环提前读取三个稠密向量，按原项次序累加并处理尾项，有效掩盖 HBM 访存延迟。
3. **自适应多尺度向量化访存**：按输入维度与指针对齐选择 float4 向量化访存、双向量与宽列分块路径，保留非对齐安全回退机制。
4. **选做掩码接口 $K=0$ 边界保护**：在 `ns_spmm_fused_mask` 选做接口中针对 $K=0$ 边界增加异步置零防御。

> **说明与边界**：
> - 算子主体采用 HIP/C++ 实现，未调用第三方高性能 SpMM/GEMM 库；分派依据输入形状、指针对齐及当前 CSR 结构；源码未读取评测文件名、识别随机种子或硬编码输出答案。
> - 源码已通过 gfx906 编译检查，并在 BW/gfx936 上完成算子正确性与性能测试。
> - 正确性参考依据官方评测器的 double CPU 实现与给定容差。普通路径主要采用 FP32 累加；聚簇重行协作分支采用局部 double 累加。在公开测试集上通过给定容差验证；人工构造的大动态范围相消输入可能超过该容差。

### 3. 一键复现命令

```bash
cd P2融合交付_20261112/交付包/2_编译脚本
ARCH=gfx936 HIPCC=hipcc bash run_all.sh   # 运行 18 项公开正确性验证及性能基准
ARCH=gfx936 HIPCC=hipcc bash verify.sh    # 运行 Stage3、动态切换、扩展重行及掩码探针独立验证
```
