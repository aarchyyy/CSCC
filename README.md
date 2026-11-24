# CSCC 先导杯竞赛仓库

## 2026-11-23 最终提交封板包

最终独立提交压缩包（**仅压缩各自 `team_submission/` 根目录**，不含外层辅助文档、`.DS_Store`、`._*` 或 `__pycache__`）已归档于 [`最终提交包_261123/`](最终提交包_261123/)：

| 赛题 | 封板压缩包 | 包含文件数 | 体积 | SHA256 | 说明 |
| :--- | :--- | ---: | ---: | :--- | :--- |
| 第一题 (`v4.2`) | [`最终提交包_261123/第一题.zip`](最终提交包_261123/第一题.zip) | 45 | 991,384 B | `99048578c1fb40917d0e788bd6d14f4785f709e62efb66bb4455d6d2d8956825` | 仅打包 P1 `team_submission/`（[`第一题.zip.sha256`](最终提交包_261123/第一题.zip.sha256)） |
| 第二题 (`21c851e8`) | [`最终提交包_261123/第二题.zip`](最终提交包_261123/第二题.zip) | 345 | 2,750,409 B | `33e2bb62d7bcca9cb38001ab6d15e318a6ddc50ccef8cba573befb69162b76a9` | 仅打包 P2 `team_submission/`（[`第二题.zip.sha256`](最终提交包_261123/第二题.zip.sha256)） |

两题运行源码均与提交 `11430e4` 逐字节一致；本次封板主要完成两题独立 `team_submission/` 报告原理/实验截图/结果数据归并、口径校准与离线解压自检，详见 [`最终提交包_261123/README.md`](最终提交包_261123/README.md)。

## 第一题：Qwen2.5-1.5B-Instruct 推理优化（20261122-v4.2，跨线程槽位隔离、跨卡安全降级与全链路融合）

- **最新交付目录**：[`team_submission/`](team_submission/)、[`team_submission/report.md`](team_submission/report.md)，标准归档包 [`P1终极融合交付_20261122.zip`](P1终极融合交付_20261122.zip)（与 [`team_submission.zip`](team_submission.zip) 逐字节一致）。在 `v4.1 (da1a345)` 全套零溢出合并 LDS `v_mmac`、融合 `PostGSU+Add+RMSNorm`、`lm_head` 核及图内 H2D + UVA 主机直写基础上，保持全部 `.hip` 核源码逐字节不变并进一步修复跨线程/`FAST_BATCH_DECODE=0`/`width>64` 共享 KV 槽位冲突、非 `gfx936` 及 `FUSED_QKV=0` 安全降级、直接入口自动 JIT、同进程多实例全局补丁引用计数/幂等关闭、流对齐图剖析计时及正式入口环境变量净化强约束。

### 1. 实机性能对比（20261122-v4.2 vs 官方 Baseline & 前序版本）

测试环境为海光 DCU BW（`gfx936`，80 CUs，64 GiB HBM2e，DTK 25.04）。下表汇集同环境官方 `BaselineRunner`（[`第一题_4/code/results_baseline_formal.json`](第一题_4/code/results_baseline_formal.json) 三轮中位数）、`v3 (70b0e6e)`、`v4.1 (da1a345)` 与本版 `v4.2` 独立三轮练习评测中位数（[`team_submission/evidence/ultimate_full3.json`](team_submission/evidence/ultimate_full3.json)）：

| 核心指标 | 评分权重 | 官方 Baseline (`BW` 三轮中位) | `v3 (70b0e6e)` | `v4.1 (da1a345)` | **最新 `v4.2` (`ultimate_full3`)** | **vs 官方 Baseline** | `run.sh` 重编译三轮中位 |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Decode 批吞吐** | 45% | 31.92 tok/s | 1,151.67 tok/s | 1,883.18 tok/s | **1,903.92 tok/s** | **59.64x (+5864.42%)** | 1,902.68 tok/s |
| **Prefill 吞吐** | 25% | 319.55 tok/s | 1,431.82 tok/s | 1,856.28 tok/s | **1,862.06 tok/s** | **5.83x (+482.70%)** | 1,863.16 tok/s |
| **TTFT（首字延迟）** | 15% | 32.8583 ms | 7.3333 ms | 5.6565 ms | **5.6389 ms** | **5.83x (−82.84%)** | 5.6356 ms |
| **TPOT（逐字延迟）** | 15% | 31.4165 ms | 4.5760 ms | 4.4863 ms | **4.4487 ms** | **7.06x (−85.84%)** | 4.4482 ms |
| **C 集进程峰值已分配显存** | 防 OOM | 5,565.29 MiB | — | 5,916.64 MiB | **5,916.64 MiB**（0 OOM） | 含 16 槽共享池 | — |

- **同模型 8 轮 `ABBA BAAB` 配对消融**（[`team_submission/evidence/paired_ultimate.json`](team_submission/evidence/paired_ultimate.json)，同一内存模型交替运行未修改 `13deb1b` 对照与本版）：TTFT **10.8377 → 5.7867 ms（−46.61%）**，Prefill **968.85 → 1,814.52 tok/s（+87.29%，1.873x）**，TPOT **7.4464 → 4.6117 ms（−38.07%）**，Decode **241.61 → 1,843.89 tok/s（+663.17%，7.632x，批墙钟 10.5956 → 1.3884 s）**；本版单/批 10/10 一致且 4 轮输出哈希完全确定，与未打补丁 HF `M=1` 对比 8/10 一致。
- **跨线程、可移植性与全量门禁**（[`team_submission/evidence/cross_thread_and_portability_gate.json`](team_submission/evidence/cross_thread_and_portability_gate.json)）：全图池初始化约 **71.80 s**；累计六轮官方练习评测（`ultimate_full3` + `smoke_verification` 退出码 `0`）`A` 单/批各 `10/10 exact`、`C` 四条（8K–32K）`position_match_rate` 均为 `1.0` 且无 OOM；通过审计复现脚本 `p1_thread_gpu.py`（`[4, 4, 4]`）、7 组真 Qwen 跨线程/`FAST_BATCH_DECODE=0`/`width>64`/`W=10->batch=6` 矩阵、18 项真实 `lm_head` `NaN`/`Inf` 停机检查、512 组真实权重边界激活校验、6 项 CLI/污染环境拦截检查、`gfx906`/`gfx926`/`gfx928` 交叉编译、模拟非 `gfx936` 降级（A 单/批 `10/10`）与自动 JIT、`FUSED_QKV=0` 默认及显式图短预填充回退（`16/16` 单/批一致）、同进程多 `runner` 全局补丁隔离/幂等 `close()` 与外部未打标 `qwen.repeat_kv` 隔离（`untagged_kv_heads: before=during=after=24`，审计复现脚本 `p1_direct.py` 退出码 `0`），以及捕获流对齐后的 `v4_profile.py` 剖析校验（`decode_b1` `4.450 ms` / `event 4.451 ms`，`decode_b10` `5.088 ms` / `event 5.019 ms`）。
- **合规与边界说明**：`run.sh` 与 `candidate_support.py` 强制锁定原始 FP16 权重（`QUANTIZATION=none`）、`SDPBackend.MATH`（`FAST_SDPA=0`）、`TOKEN_SEMANTICS=standard`、`REPLAY_CHUNK=1` 及每次前向 `isfinite` 检查；预留 `W8A16Linear` 默认关闭。正式 `evaluation_policy.json` 的 C 阈值仍为 `null`，以上 `v4.2` 结果为 `practice_policy.json`（`0.98`）练习策略下的自测通过，不等同正式比赛最终验收；非 `gfx936` 卡型目前完成交叉编译与 BW 模拟降级验证，尚未在物理 Z200/K100/Z100 实体机实测；历史 `da1a345`（v4.1）、`70b0e6e`（v3）、`13deb1b` 与 `c384103` 凭证归档于 `team_submission/evidence/history/`。详见 [`problem-1/experiments/20261122-p1-fix/README.md`](problem-1/experiments/20261122-p1-fix/README.md)。

复现：

```bash
export CONTEST_CODE_DIR=/组委会提供的完整评测工作目录/code
export MODEL_PATH=/组委会指定的模型目录/Qwen2.5-1.5B-Instruct
cd team_submission
bash run.sh --formal --policy "$CONTEST_CODE_DIR/config/practice_policy.json"
```
---

## 赛题二：基于海光 DCU 的动态稀疏矩阵乘（SpMM）（2026-11-18 全区间零溢出融合封板版）

- **最新交付目录**：[`P2融合交付_20261118/`](P2融合交付_20261118/)（前序版本归档于 [`P2融合交付_20261112/`](P2融合交付_20261112/)）
  - 标准提交包（无 `.bin` 数据集与可执行文件）：[`P2融合交付_20261118/P2融合优化标准源码包_20261118.zip`](P2融合交付_20261118/P2融合优化标准源码包_20261118.zip)
  - 完整归档包（含公开数据集、核验脚本与汇总结果；完整原始日志归档于仓库 [`验证/`](P2融合交付_20261118/验证/) 目录）：[`P2融合交付_20261118/P2融合完整版_20261118.zip`](P2融合交付_20261118/P2融合完整版_20261118.zip)
  - 技术报告（符合 `<= 20 页` PDF 提交规范）：[`P2融合交付_20261118/交付包/3_技术报告/report.pdf`](P2融合交付_20261118/交付包/3_技术报告/report.pdf)（4 页，同源 Markdown 见 [`P2深度优化技术报告_20261118.md`](P2融合交付_20261118/交付包/3_技术报告/P2深度优化技术报告_20261118.md)）
  - 交付说明：[`P2融合交付_20261118/交付说明.md`](P2融合交付_20261118/交付说明.md)
- **源码 SHA256**：`21c851e840d6554274b770af511badf783c2b57c1cfbc03cc0d6e52817fca667`（[`solution_template.hip`](P2融合交付_20261118/标准源码包/1_源代码/solution_template.hip)，共 1,983 行）
- **测试环境**：海光 DCU BW 实例（Hygon `gfx936`，80 CUs，64 GiB HBM2e），DTK 25.04 / `hipcc -O3 -std=c++17 -DNDEBUG`；并完成 `Z200 (gfx906)` `-Wall -Wextra -Werror` 交叉编译与 30 个核函数实例零 Scratch 溢出核验。

### 1. 实机性能对比（2026-11-18 最新实机复验封板版 vs 历史融合版 vs 朴素基线）

下表同时给出**目标硬件 Z200SM_80（`gfx906`）历史官方朴素基线**、**BW（`gfx936`）同机 `run_all.sh` 朴素基线**（[`public.log`](P2融合交付_20261118/验证/results/public.log)）以及**空闲 BW 实卡 6 轮 × 200 次独立进程正逆序交替精确计时**（[`final_summary_20261118.json`](P2融合交付_20261118/验证/final_summary_20261118.json)）：

| 评测算例 | 矩阵规模 ($M \times K \times N$) | 稀疏密度 | Z200 官方朴素 (`gfx906`) | BW 同机朴素 (`public.log`) | 11-12 融合版 (`724010a9`) | **11-18 封板版 (`21c851e8`)** | **vs 11-12 版** | **vs BW 朴素** | 实测算力吞吐 |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `block_1024x1024x256_d25.bin` | 1024×1024×256 | 25.51% | 1,062 us | 863 us | 62.89 us | **42.01 us** | **1.4969x** | **20.51x** | 3,260.10 GFLOP/s |
| `extreme_2048x2048x512_d1pct.bin` | 2048×2048×512 | 1.00% | 498 us | 143 us | 21.18 us | **20.01 us** | **1.0588x** | **7.13x** | 2,146.70 GFLOP/s |
| `longtail_1024x1024x256_d5.bin` | 1024×1024×256 | 5.00% | 1,889 us | 1,612 us | 27.09 us | **23.15 us** | **1.1702x** | **69.45x** | 1,159.44 GFLOP/s |
| `misaligned_250x130x40_d30.bin` | 250×130×40 | 30.00% | 34 us | 27 us | 9.36 us | **6.08 us** | **1.5396x** | **4.38x** | 128.28 GFLOP/s |
| `uniform_1024x1024x256_d50.bin` | 1024×1024×256 | 50.00% | 2,106 us | 1,343 us | 109.20 us | **110.23 us** | 0.9906x | **12.17x** | 2,435.15 GFLOP/s |
| `uniform_2048x2048x512_d10.bin` | 2048×2048×512 | 10.00% | 4,738 us | 1,219 us | 163.86 us | **153.68 us** | **1.0662x** | **7.94x** | 2,794.75 GFLOP/s |
| **公开 6 静态算例合计 / 几何平均** | — | — | **10.327 ms** | **5.207 ms** | **393.59 us** | **355.17 us** (`run_all` **0.355 ms**) | **GM 1.2020x** | **GM 12.75x**（总和 **14.66x**） | — |

> **多维评测汇总与基准口径说明**：
> 1. **Z200 官方基线**（六项加总 `10.327 ms`）为赛题组在 Z200SM_80（`gfx906`，16 GiB HBM2）上运行 `spmm_naive` 的历史参考；**BW 同机朴素基线**（合计 `5.207 ms`）为本次在 BW（`gfx936`，64 GiB HBM2e）同一 `run_all.sh` 进程内实测的 `spmm_naive` 耗时（本版同脚本合计 `0.355 ms`，综合耗时比 `14.66x`，等权几何平均 `12.75x`）。
> 2. **相对 11-12 冻结版（`724010a9`）演进收益**：公开 6 静态算例几何平均 **`1.2020x`**（`393.59 -> 355.17 us`）；公开 8 动态帧（`frame_00..07`）8/8 全部加速，几何平均 **`1.0385x`**（`54.06 -> 52.05 us`）；14 项公开算例整体几何平均 **`1.1057x`**；`holdout` 12 组未见分布几何平均 **`1.7943x`**（最高 `6.1467x`）；`shape_probe` 64 组跨维度网格几何平均 **`2.0170x`**（62/64 `>= 1.00x`，最高 `4.7002x`）。

### 2. 核心微架构创新与工程边界

1. **三级编译期寻址 `dense_f4_ptr<AddrMode>`（`L527–L540`）与 AMDGPU 标量统一性保护 `vector4_fast_p4`（`L542–L607`）**：零开销分流 `pow2` 位移、`idx32` 32 位字节步长与 64 位安全回退；保护顶层单行控制流使编译器稳定生成 `2 × s_load_dwordx16` 标量突发预取并将 `csr_large_final` 压至 **47 VGPR / 80 SGPR**（跨越 `gfx936` 每 CU 20 waves 占用率台阶）。
2. **大行数单核三模态 `csr_large_final`（`L1392–L1574`）与中行数双模态 `csr_mid_4wave_2row_vector4`（`L711–L802`）**：零主从同步单核分流双四行 BSR K-Split（`B` 矩阵带宽需求压至 1/4，局部失配自动退回精确尾循环）、8-Wave `FP64` 树归约重行拆分与标量突发均匀路径；中行数按 2 行/CTA 铺满 80 CU 并在重尾帧激活 4-Wave `FP64` 协同。
3. **全区间宽/窄/小行数专用核、高精度标量回退与超大行/掩码接口（`L669–L1983`）**：含 24-VGPR `csr_dual4_full_b2_fast`、`csr_dual4_partial_fast`、`csr_quad4_b2_fast`、`csr_wave64_narrow64_fast`、小行数融合长尾核；`csr_wave64_scalar_tile2`（`L1587–L1664`）全路径采用 `FP64` 累加并通过审计 `fp32_bounded` 标量反例（`max_abs_err=0.000000e+00`）；`ns_spmm`（`L1794`）与 `ns_spmm_fused_mask`（`L1963`）按 `MAX_M_CHUNK = 2^24` Host 行分块并通过 BW `M=2^28, N=K=1` 空 CSR 与跨片实机检验，掩码核改用 `size_t` 消除 `K > INT_MAX - 31` 有符号溢出。
4. **合规与边界说明**：算子纯 HIP/C++17 实现，未调用任何第三方 SpMM/GEMM 库，无文件名/种子特判或跨调用结构缓存；公开 18/18 与独立对抗 9 套件全部 PASS；对齐主路径轻行仍用 FP32 累加、重尾行采用局部 FP64 并行归约（常规 `U(-0.5, 0.5)` 随机分布安全裕量极大；极端位级对抗相消下与官方朴素基线一样受 FP32 舍入约束，重行跨片受 IEEE-754 并行非结合律约束）；运行性能采集自 `BW (gfx936)`，`Z200 (gfx906)` 已通过零警告交叉编译与零溢出汇编核验。

### 3. 一键复现命令

```bash
cd P2融合交付_20261118/交付包/2_编译脚本
HIPCC=hipcc bash run_all.sh   # 自动探测架构，运行 18 项公开正确性验证及性能基准（Z200 可加 ARCH=gfx906）
HIPCC=hipcc bash verify.sh    # 运行 Stage3、动态切换、扩展重行、留出集、形状网格及对抗探针共 9 套独立验证
```

---

## 模拟答辩与源码研习资料（2026-11-23 终版复验同步版）

- **两题最新模拟答辩总库**：[`模拟答辩_20261118/`](模拟答辩_20261118/)（含 P1 v4.2 专场、P2 `21c851e8` 专场、两题考前速查精华版 `.md` 与 `.docx`）
- **分题源码导读与答辩演练**：第一题 [`problem-1/study/`](problem-1/study/) · 第二题 [`problem-2/study/`](problem-2/study/)
