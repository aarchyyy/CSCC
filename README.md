# CSCC 2026 — 海光 DCU 大模型推理与动态稀疏算子优化

[![Offline Verification CI](https://github.com/aarchyyy/CSCC/actions/workflows/ci.yml/badge.svg)](https://github.com/aarchyyy/CSCC/actions/workflows/ci.yml)
![Hardware](https://img.shields.io/badge/Hardware-Hygon_DCU_gfx936%2Fgfx906-0f4c81)
![Stack](https://img.shields.io/badge/Stack-HIP_%C2%B7_C%2B%2B17_%C2%B7_PyTorch-1b7f79)
![License](https://img.shields.io/badge/License-Apache_2.0-blue)

第一届“先导杯”计算科学竞赛（CSCC）参赛成果仓库（已获国赛小队邀请）。项目聚焦**国产海光 DCU（`gfx936` / `gfx906`，Wavefront=64，ROCm/DTK 生态）**下的两项核心底层性能工程挑战：**原生 FP16 大语言模型推理全链路融合优化（Problem 1）** 与 **零主从同步动态稀疏矩阵乘 SpMM 算子优化（Problem 2）**。

> **工程严谨性原则**：仓库内全部 P1/P2 核心源码均与实卡封板交付包逐字节一致（见 [Release `v1.0.0`](https://github.com/aarchyyy/CSCC/releases/tag/v1.0.0)），所有性能指标、寄存器统计、算子符号与行号均可由仓内日志与离线测试套件确定性复算验证，已知合规与数值边界均透明披露。

---

## 核心成果总览

| 赛题方向 | 核心目标与约束 | 实测关键指标（海光 DCU BW `gfx936`） | 正确性与工程验证 | 详情与报告 |
| :--- | :--- | :--- | :--- | :--- |
| **Problem 1**<br>`Qwen2.5-1.5B-Instruct` 推理优化 (`v4.2`) | 强制原始 FP16 权重、标准贪心 `argmax` 语义、计时区间内每步 `NaN/Inf` 校验 | **Decode 批吞吐 `1,903.92 tok/s`**（vs 官方 Baseline **`59.64x`**）<br>**TTFT `5.6389 ms`**（`−82.84%`）· **TPOT `4.4487 ms`**（`−85.84%`）<br>**Prefill `1,862.06 tok/s`**（`5.83x`）· C 集 `32K` 峰值显存 `5,916.64 MiB` | `A` 单/批各 `10/10 exact`、`C` 集 8K–32K `min_pos_match=1.0`、`0 OOM`（练习策略 `0.98`）；跨线程/跨实例/非 `gfx936` 降级门禁全通 | [目录](problems/p1-qwen-inference/) · [Markdown 报告](problems/p1-qwen-inference/docs/technical-report.md) · [PDF](problems/p1-qwen-inference/docs/technical-report.pdf) |
| **Problem 2**<br>零同步动态 SpMM 算子 `ns_spmm` (`21c851e8`) | 零 Host-Device 同步、不缓存跨调用 CSR 拓扑、纯 HIP/C++17 无第三方 GEMM/SpMM 库 | **公开 6 静态合计 `355.17 us`**（vs BW 朴素 `5.207 ms` 几何平均 **`12.75x`**、总和 **`14.66x`**）<br>`block_1024` **`42.01 us`**（`3,260.10 GFLOP/s`）· `longtail_1024` **`69.45x`**<br>泛化：`Holdout-12` GM **`1.7943x`** · `Shape-64` GM **`2.0170x`** | 公开 `18/18` PASS + 独立 `9/9` 验证套件 PASS；`gfx936`/`gfx906` 30 核实例 `0 VGPR spill`；附封板后 FP64 vs 占用率悬崖消融研究 | [目录](problems/p2-dynamic-spmm/) · [Markdown 报告](problems/p2-dynamic-spmm/docs/technical-report.md) · [PDF](problems/p2-dynamic-spmm/docs/technical-report.pdf) |

---

## Problem 1：`Qwen2.5-1.5B-Instruct` 三路自适应路由与全链路 HIP 融合（`v4.2`）

![P1 三路自适应路由与全链路融合架构](problems/p1-qwen-inference/docs/figures/p1_arch_routing.png)

### 架构与底层优化要点
1. **三路自适应执行轨与契约强约束**：通过 [`submission/submission.py`](problems/p1-qwen-inference/submission/submission.py) 与 [`candidate_support.py:construct`](problems/p1-qwen-inference/submission/candidate_support.py#L401-L414) 在入口锁定 `QUANTIZATION=none`、`TOKEN_SEMANTICS=standard`、`FAST_SDPA=0`、`REPLAY_CHUNK=1`，按长度严格分发至：
   - **超短上下文全图极速轨（`1..64`）**：[`PrefillGraphBank`](problems/p1-qwen-inference/submission/native_027.py#L460)（`M=2..32` 走 0-ULP 合并 LDS `v_mmac` 核，`M=33..64` 走融合注意力 + 原生 Tensile MLP）无缝衔接位置无关单图与 [`_run_batched_wave`](problems/p1-qwen-inference/submission/native_027.py#L1010) 动态 `B=1..16` 批解码；
   - **中短上下文即席 Prefill + 图解码轨（`65..257`）**：[`ExactPrefixGraph.eager_prefill_into_slot`](problems/p1-qwen-inference/submission/native_027.py#L327) 填充 2-Head KV 槽后切入 512 容量静态解码图；
   - **长上下文分块安全轨（`>257`，含 `C` 集 8K–32.5K）**：[`_generate_chunk`](problems/p1-qwen-inference/submission/native_027.py#L1454) 以 `PREFILL_CHUNK_SIZE=1024` 锁住 4D 掩码 Query 轴上界并逐块/逐 token 调用 [`require_finite_logits`](problems/p1-qwen-inference/submission/native_027.py#L22)。
2. **自研 HIP 融合算子群与 6.00x KV 池压缩**：
   - 将自研图 KV 缓存从早期的 12 头展开（`84.00 MiB/槽`）收敛至原始 GQA **2-Head 16-Slot 共享池（`14.00 MiB/槽`，压缩 `6.00x`，共 `224.00 MiB`）**；
   - 在 [`smallwidth_qkv.hip`](problems/p1-qwen-inference/submission/smallwidth_qkv.hip)、[`kernels/rope_exact.hip`](problems/p1-qwen-inference/submission/kernels/rope_exact.hip) 与 [`logits_reduce.hip`](problems/p1-qwen-inference/submission/logits_reduce.hip) 实现 XOR-Swizzle 合并 LDS `v_mmac` MLP（[`L833,934,1152,1238`](problems/p1-qwen-inference/submission/smallwidth_qkv.hip#L833)）、2-Head 融合 `QKV+RoPE+KV`（[`L450`](problems/p1-qwen-inference/submission/smallwidth_qkv.hip#L450)）、192-WG Split-4 `o_proj`（[`L1413`](problems/p1-qwen-inference/submission/smallwidth_qkv.hip#L1413)）配对 **56 处二合一 `postgsu_add_rmsnorm_exact_1536_kernel`（[`L1546`](problems/p1-qwen-inference/submission/smallwidth_qkv.hip#L1546)）**、`lm_head_lds_k128_lb3_kernel`（[`L1658`](problems/p1-qwen-inference/submission/smallwidth_qkv.hip#L1658)，Eager 3 步剖析等效权重带宽 `1,155.2 GB/s`）以及图内 UVA 锁页主机直写归约。
3. **v4.2 系统并发与移植性加固**：[`ExactPrefixGraphPool._worker`](problems/p1-qwen-inference/submission/native_027.py#L971) 槽位隔离修复跨线程与 `FAST_BATCH_DECODE=0` 竞态；[`_active_ctx_for_thread`](problems/p1-qwen-inference/submission/candidate_support.py#L33) 线程局部补丁隔离保证外部未打标 `qwen.repeat_kv` 保持原生 `24` 头语义；[`SmallQKV`](problems/p1-qwen-inference/submission/smallwidth_qkv.py#L28) 与直接入口自动 JIT 支持非 `gfx936` 安全降级（`gfx906`/`926`/`928` 完成交叉编译与 BW 模拟降级）。

### 多阶段实测性能演进（`BW / gfx936`）

![P1 多阶段端到端性能演进对比](problems/p1-qwen-inference/docs/figures/p1_evolution_bars.png)

| 版本 / 测试口径 | TTFT (ms) | Prefill (tok/s) | TPOT (ms) | Decode 批吞吐 (tok/s) | 证据来源 |
| :--- | ---: | ---: | ---: | ---: | :--- |
| 官方 `BaselineRunner`（BW 历史 3 轮中位，`C=0.95`） | 32.8583 | 319.55 | 31.4165 | 31.92 | 跨时段参考 |
| `13deb1b` 对照（同模型 `ABBA BAAB` 配对 4 轮中位） | 10.8377 | 968.85 | 7.4464 | 241.61 | [`paired_ultimate.json`](problems/p1-qwen-inference/evidence/paired_ultimate.json) |
| `70b0e6e`（`v3`，独立 3 轮练习中位） | 7.3333 | 1,431.82 | 4.5760 | 1,151.67 | [`70b0e6e_v3_ultimate_full3.json`](problems/p1-qwen-inference/evidence/history_refs/70b0e6e_v3_ultimate_full3.json) |
| `da1a345`（`v4.1`，独立 3 轮练习中位） | 5.6565 | 1,856.28 | 4.4863 | 1,883.18 | [`da1a345_v41_ultimate_full3.json`](problems/p1-qwen-inference/evidence/history_refs/da1a345_v41_ultimate_full3.json) |
| **`v4.2`（同模型配对 4 轮中位 vs `13deb1b`）** | **5.7867** (`−46.61%`) | **1,814.52** (`1.873x`) | **4.6117** (`−38.07%`) | **1,843.89** (`7.632x`) | [`paired_ultimate.json`](problems/p1-qwen-inference/evidence/paired_ultimate.json) |
| **`v4.2`（独立 3 轮练习中位）** | **5.6389** | **1,862.06** | **4.4487** | **1,903.92** | [`ultimate_full3.json`](problems/p1-qwen-inference/evidence/ultimate_full3.json) |
| **`v4.2`（`run.sh` 重编译 3 轮中位）** | **5.6356** | **1,863.16** | **4.4482** | **1,902.68** | [`smoke_verification.json`](problems/p1-qwen-inference/evidence/smoke_verification.json) |

> **合规与边界说明**：所有 `PASS` 均在 `practice_policy.json`（C 集匹配率阈值 `0.98`）下测得，官方 `evaluation_policy.json` 阈值仍为 `null`；非 `gfx936` 卡型目前完成交叉编译与 BW 软件模拟降级验证，未上物理 Z200/K100/Z100 实体机跑分。

---

## Problem 2：面向海光 DCU 的零同步动态稀疏矩阵乘 `ns_spmm`（`21c851e8`）

![P2 Host 零同步静态分发与单核多模态融合架构](problems/p2-dynamic-spmm/docs/figures/p2_arch_dispatch.png)

### 微架构设计与静态汇编核验
1. **Host 零同步静态分发与安全边界**（[`src/solution_template.hip`](problems/p2-dynamic-spmm/src/solution_template.hip)）：
   - [`dense_f4_ptr<AddrMode>`](problems/p2-dynamic-spmm/src/solution_template.hip#L527-L540) 编译期特化 `Mode=2`（`pow2` 左移）、`Mode=1`（`idx32` 32 位字节步长）与 `Mode=0`（64 位安全回退）；
   - [`ns_spmm`](problems/p2-dynamic-spmm/src/solution_template.hip#L1794) 与 [`ns_spmm_fused_mask`](problems/p2-dynamic-spmm/src/solution_template.hip#L1963) 以 `MAX_M_CHUNK = 2^24` 分片（通过 `M = 2^28, N = K = 1` 空 CSR 检验），掩码核改用 `size_t` 防止 `K > INT_MAX - 31` 溢出。
2. **AMDGPU 标量统一性保护与 `47 VGPR` 占用率台阶**（[`vector4_fast_p4`](problems/p2-dynamic-spmm/src/solution_template.hip#L542-L607)）：
   - 保持顶层单行循环（Loop Depth=1）、合并重尾布尔块以规避 `SIAnnotateControlFlow` 分歧降级，稳定触发 **`2 × s_load_dwordx16`** 标量突发预取；
   - `csr_large_final<AddrMode, false>` 压制至 **47 VGPR / 80 SGPR**（跨越 `gfx936` 每 CU 20 waves 占用率台阶），全部 **30 个核函数实例**在 `gfx936` 与 `gfx906` 下实现 **`max_vgpr_spill=0`** 与 **`max_private_segment_bytes=0`**（[`asm-metrics.json`](problems/p2-dynamic-spmm/evidence/results/asm-metrics.json)）。
3. **大行数单核三模态 [`csr_large_final`](problems/p2-dynamic-spmm/src/solution_template.hip#L1392-L1574) 与全区间专精核**：
   - 在 `M=1024, K=1024, N=256` 同尺寸下零主从同步分流 **Dual-4 BSR K-Split**（`block_1024`: `42.01 us`，`3,260.10 GFLOP/s`）、**8-Wave `FP64` 树归约重尾**（`longtail_1024`: `23.15 us`，`69.45x` vs BW 朴素）与 **流式 `s_load_dwordx16` + `store_nt`**（`uniform_1024`: `110.23 us`）；配合 `csr_wave64_narrow64_fast`（`L669`）、`csr_mid_4wave_2row_vector4`（`L711`）、`csr_dual4_full_b2_fast`（`L1045`）、`csr_dual4_partial_fast`（`L1124`）、`csr_quad4_b2_fast`（`L1312`）与全路径 `double` 回退 `csr_wave64_scalar_tile2`（`L1587`）。

### 实卡多维性能表现（`BW / gfx936`）

![P2 公开静态 6 算例性能对比与逻辑带宽参考](problems/p2-dynamic-spmm/docs/figures/p2_static6_perf.png)

| 评测维度 | 11-12 冻结版 (`724010a9`) | 11-14 候选版 (`a3bb85f7`) | **11-18 封板版 (`21c851e8`)** | 对比摘要 |
| :--- | ---: | ---: | ---: | :--- |
| **公开 6 静态算例（6×200 交替中位）** | 393.59 us | 393.75 us | **355.17 us** | vs `724010a9` GM **`1.2020x`** · vs BW 朴素（50 次均值 `5.207 -> 0.355 ms`）GM **`12.75x`**（总和 **`14.66x`**） |
| **公开 8 动态帧（`frame_00..07`）** | 54.06 us | 54.06 us | **52.05 us** | **8/8** 全加速，GM **`1.0385x`**（14 公开算例整体 GM **`1.1057x`**） |
| **自建 `Holdout-12`（3×200）** | — | — | GM **`1.7943x`** (`9/12 >= 1.00x`) | `holdout_N512_P3` `3,597.03 -> 585.20 us`（**`6.1467x`**） |
| **自建 `Shape-64`（3×50）** | — | — | GM **`2.0170x`** (`62/64 >= 1.00x`) | `64/64 PASS`，最高 **`4.7002x`** |

### 工程深度专题：封板后极端反例 FP64 累加 vs VGPR 占用率悬崖消融
针对 [`evidence/adversarial_boundaries/`](problems/p2-dynamic-spmm/evidence/adversarial_boundaries/) 披露的 3 组极端位级对抗反例（FP32 舍入与并行加法非结合律边界），团队在封板后于同台闲置 BW 实卡上追加了 **`ctrl_21c851e8` vs `cand_targeted`（局部路径 FP64）vs `cand_global`（全 CSR 路径 FP64 + 误差界守卫）** 三方对照实验（详见 [`docs/counterexample-fp64-ablation.md`](problems/p2-dynamic-spmm/docs/counterexample-fp64-ablation.md)）：
- **正确性提升**：7 项对抗/放大反例通过率由 `2/7`（`ctrl`）-> `5/7`（`targeted`，放大至 `M=1024` 切入 `csr_large_final` 后重新失败）-> **`7/7`（`global`）**；
- **微架构代价**：全域引入 `FP64` 与幅度守卫使 `csr_large_final` 从 **`47 -> 113 VGPR`**、`csr_dual4_partial_fast` 从 `63 -> 125 VGPR`，跨过占有率悬崖导致 `block_1024` 耗时 **`+42.78%`**、`Holdout-12` 总耗时 **`+49.71%`**、`Shape-64` 总耗时 **`+56.17%`**（`shape_M512_N320_P3` 耗时 **`+101.84%`**）。该组实测明确揭示了“**高速稀疏通道保持 47-VGPR 高并发 + 显式披露 FP32 数值边界**”的设计取舍依据。

---

## 离线一键验证（无需 GPU）

```bash
# 1. 运行全套结构合规、AST 契约、SHA256 证据链、反例消融 Schema 与零敏感信息回归测试
python3 -m unittest discover -s tests -v

# 2. 从 299 份原始 BW 实卡日志离线确定性复算 P2 final_summary_20261118.json
bash problems/p2-dynamic-spmm/evidence/benchmark_6x200/run_6x200_repro.sh --recompute-only
```

---

## 仓库目录结构

```text
CSCC/
├── .github/workflows/ci.yml              # GitHub Actions 离线全量测试与 P2 日志复算 CI
├── LICENSE                               # Apache-2.0 协议及上游 transformers 致谢声明
├── README.md                             # 项目总览与性能/微架构主展板
├── problems/
│   ├── p1-qwen-inference/                # 第一题：Qwen2.5-1.5B-Instruct 推理优化 (v4.2)
│   │   ├── README.md
│   │   ├── run.sh                        # 参赛规范化入口脚本
│   │   ├── submission/                   # 18 个核心运行时源码/HIP 内核与 source-manifest.json
│   │   ├── docs/                         # 技术报告 (Markdown + PDF) 与 5 张架构/实测图
│   │   └── evidence/                     # 13 份终版实测 JSON/log、CSV 汇总与 SHA256 清单
│   └── p2-dynamic-spmm/                  # 第二题：动态稀疏矩阵乘 ns_spmm 优化 (21c851e8)
│       ├── README.md
│       ├── Makefile                      # 独立构建入口
│       ├── src/                          # 核心 HIP 源码 (solution_template.hip, ns_spmm.h, test_spmm.hip)
│       ├── scripts/                      # 公开评测 (run_all.sh) 与独立验证 (verify.sh) 脚本
│       ├── validation/                   # 9 套独立与对抗测试 .hip 源码
│       ├── docs/                         # 技术报告 (Markdown + PDF)、FP64 消融报告与 5 张架构/实测图
│       └── evidence/                     # 299 份原始日志、6x200 复现包、反例边界与消融 JSON
└── tests/                                # 离线自动化单元测试 (P1 合规 + P2 完整性 + 安全扫描)
```

---

## 竞赛封板发布包（GitHub Release [`v1.0.0`](https://github.com/aarchyyy/CSCC/releases/tag/v1.0.0)）

为保持 Git 主分支轻量纯净，竞赛官方双题封板压缩包挂载于 Release `v1.0.0`，其内部分别包含独立运行的原始提交目录且 SHA256 与终版提交逐字节一致：

| 赛题 | Release 资产名 | SHA256 |
| :--- | :--- | :--- |
| 第一题 (`v4.2`) | `cscc-2026-p1-qwen2.5-1.5b-v4.2.zip` | `99048578c1fb40917d0e788bd6d14f4785f709e62efb66bb4455d6d2d8956825` |
| 第二题 (`21c851e8`) | `cscc-2026-p2-dynamic-spmm-21c851e8.zip` | `33e2bb62d7bcca9cb38001ab6d15e318a6ddc50ccef8cba573befb69162b76a9` |

---

## 开源协议与致谢

本项目采用 [Apache License 2.0](LICENSE) 开源协议。其中 [`problems/p1-qwen-inference/submission/candidate_support.py`](problems/p1-qwen-inference/submission/candidate_support.py#L160-L242) 的单 token 非融合回退与缓存更新逻辑适配自 [`huggingface/transformers` v4.46.3](https://github.com/huggingface/transformers/tree/v4.46.3)（Apache-2.0 License），其余 HIP 内核与推理/调度引擎代码均为参赛团队独立实现。
