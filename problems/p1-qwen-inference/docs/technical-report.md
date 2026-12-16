# 第一题（Qwen2.5-1.5B-Instruct 大模型推理优化）技术报告（v4.2）

- **交付源码**：`submission/`（18 个运行时文件与 `run.sh`，严格对应 `CSCC` Git `11430e4`）
- **实测环境**：海光 DCU `BW (gfx936:sramecc+:xnack-)`，80 CUs / 64 GiB HBM2e，DTK 25.04 / HIP `6.1.25065-67a0480ca`，Python 3.10.16，PyTorch `2.4.1+das.opt1.dtk2504`，Transformers `4.46.3`
- **合规边界前置声明**：本报告中的通过结论均基于组委会 `practice_policy.json`（阈值 `0.98`，`policy_sha256=938c72c6715b2c3b...`；本地仓库副本仅 `note` 字段文本略有差异）；官方正式 `evaluation_policy.json` 中 `min_position_match_rate` 仍为 `null`，正式评测成绩须以组委会官方环境与正式阈值复测为准。

---

## 1. 原理介绍与性能瓶颈分析

自回归大语言模型（LLM）推理分为 **Prefill（首字生成前的并行提示编码，计算-访存过渡区）** 与 **Decode（逐 token 自回归生成，典型访存受限 GEMV）** 两个阶段。针对 `Qwen2.5-1.5B-Instruct`（28 层 Transformer、`hidden_size = 1536`、`intermediate_size = 8960`、Grouped-Query Attention `12` 查询头 : `2` 键值头、`vocab_size = 151,936`），在原生 FP16 权重（不量化、不剪枝、严格保留贪心 `argmax` 与 `EOS = 151645`）约束下，原始 PyTorch/HuggingFace 推理存在四类核心物理瓶颈：

1. **Decode 阶段权重搬运受限与 Roofline 算术强度极低**：
   单步解码参与计算的 FP16 权重（含 QKV 偏置与 RMSNorm）精确总量为 **`3,087,428,608 B`（`3.0874 GB` / `2,944.40 MiB`）**：其中 28 层 MLP `Gate+Up` 占 `1.5414 GB`（`1,541,406,720 B`）、`Down` 占 `0.7707 GB`（`770,703,360 B`）、`lm_head` 占 `0.4667 GB`（`466,747,392 B`）、28 层 `QKV` 权重占 `0.1762 GB`（含 `114,688 B` 偏置为 `0.1763 GB`）、`O_proj` 占 `0.1321 GB`（`132,120,576 B`）及 57 处 `RMSNorm` `175,104 B`。在批大小 $B$ 下，单步计算量约 $2B \cdot (W/2) = B \cdot W$ FLOPs，算术强度 $I(B) \approx B\text{ FLOP/Byte}$。当 $B=1$ 时极度受限于权重读取效率；将 $B=10$ 批内序列权重读取摊销，可将单步独立前向图稳态耗时从 `4.450 ms` 仅微增至 `5.088 ms`。
2. **自研图缓存从 12 头展开收敛至 2 头（`6.00x` 池空间压缩）**：
   上游 Transformers `4.46.3` 的 `Qwen2SdpaAttention` 本身先按原生 2 个 KV 头写入 `DynamicCache` 更新缓存，再在注意力计算阶段调用 `repeat_kv` 展开为 12 头；早期自研静态图解码路径曾预分配 12 头展开缓存（`key_cache12`，单槽 512 token 占 `84.00 MiB`），本版退回自研 2 头槽位缓存后单槽仅需 **`14.00 MiB`（对比口径：旧版自研 12 头静态图缓存 `key_cache12` -> 本版自研 2 头槽位缓存，空间压缩 `6.00x`）**，16 槽共享池合计 `224.00 MiB`；对于 `C` 集 32,512 token 长序列，2-Head `DynamicCache` KV 仅占 `889.00 MiB`，结合 `PREFILL_CHUNK_SIZE=1024` 分块可将全流程峰值已分配显存压制在 **`5916.64 MiB`**（`0 OOM`）。
3. **Eager Python 调度与零散核发射延迟**：
   28 层解码在未融合 Eager 下需触发海量小矩阵 GEMV、RoPE 旋转、KV 拷贝、残差归一化与词表规约，CPU 发射气泡与显存中间写回严重拉高 TPOT（初始基线 `TPOT = 31.4165 ms`、`Decode = 31.92 tok/s`）。
4. **剖析与带宽口径透明声明**：
   报告与 `evidence/phase6_profile_v4.json` 中各算子耗时取自 **`torch.profiler` 3 步 Eager 剖析均值**（全步 GPU 内核累加 `B=1` 为 `4.264 ms`、`B=10` 为 `4.841 ms`）；据此折算的“**等效权重带宽 = 权重字节 / profiled 耗时**”（如 `lm_head` `404.1 us -> 1155.2 GB/s`、`Gate+Up` `1509.0 us -> 1021.5 GB/s`、`Down` `901.7 us -> 854.8 GB/s`）受 L2 命中与多步重叠影响，简化 Roofline 模型自身不足以单独证明 `v_mmac`（FP16 输入 / FP32 累加）指令级全过程严格处于 HBM 受限区。此外，`graph_nosync_ms`（`B=1` `4.450 ms`、`B=10` `5.088 ms`）测量固定位置 `pos=128` 独立 `runner.model(...)` 前向图，而生产端到端 `TPOT = 4.4487 ms` 包含 UVA 归约及每步轻同步，两者处于同一量级。

---

## 2. 优化方法与三路自适应融合架构

本方案通过 `submission/submission.py:create_runner` 加载本地原生 FP16 `Qwen2.5-1.5B-Instruct` 权重（revision `989aa7980e4cf806f80c7fef2b1adb7bc71aa306`，`model.safetensors` SHA256 `dd924a11b4c220f385b51ffa522daea7c9f3d850e31b162bb5661df483c6d3ee`）。在 `run.sh` 与 `submission/candidate_support.py:409-414`（`construct` 起始于 `401` 行）强制锁定 `QUANTIZATION=none`、`TOKEN_SEMANTICS=standard`、`FAST_SDPA=0`、`REPLAY_CHUNK=1`：不使用量化、不改写权重、不截断输入、不套用聊天模板。源码中保留的 `W8A16Linear`（`submission/candidate_support.py:627`）与 `gate_up_gemv_silu_single_dpp_kernel`（`submission/smallwidth_qkv.hip:1751`，`DECODE_B1_DPP` 默认 `0`）均未启用。

![P1 三路自适应路由与全链路融合架构](figures/p1_arch_routing.png)

### 2.1 请求长度三路确定性路由（`submission/native_027.py`）
在默认 `max_new_tokens=256`、`PREFIX_GRAPH_CAPACITY=512` 下，按 `input_len` 严格分流三条轨迹：
1. **超短上下文全图极速轨（`input_len = 1..64`，总长 `<= 512`）**：
   由 `PrefillGraphBank`（`native_027.py:460`）捕获静态 Prefill 图：经 `smallwidth_qkv.py:176, 294, 345` 分派，`M=2..32` 时注意力与 MLP 全走 0-ULP 合并 LDS `v_mmac` 核；`M=33..64` 时 **QKV/注意力保持融合，MLP 回退原生 rocBLAS Tensile（`aten::mm`）**。随后进入位置无关单图解码；单条在构造线程走 `caller_lane`（`host_slot = 0`），批量进入 `_run_batched_wave`（`native_027.py:1010`）动态 `B=1..16` 批解码池。每步解码图写入 UVA 锁页主机缓冲后仍在宿主执行轻量 `sync()` / `sync_batch()`（`native_027.py:648, 1105`）读回 `[token, finite]` 以即时拦截 `NaN`/`Inf` 与提前 `EOS`。
2. **中短上下文即席 Prefill + 图解码轨（`input_len = 65..257`，`input_len + 255 <= 512`）**：
   经 `ExactPrefixGraph.eager_prefill_into_slot`（`native_027.py:327`）即席填充对应 2-Head KV 槽位，无缝衔接 512 容量静态 HIP Graph 解码。
3. **长上下文分块安全轨（`input_len > 257` 或 `input_len + 255 > 512`，含 `C` 集 8K–32.5K）**：
   由 `_generate_chunk`（`native_027.py:1454`）基于 2-Head `DynamicCache` 与 `PREFILL_CHUNK_SIZE=1024` 分块预填充（强制 `SDPBackend.MATH`、单请求 `attention_mask=None`），将后续多 token 分块构建的 4D 因果掩码 **Query 轴长度上界锁在 `<= 1024`**（Key 轴随历史 `kv_len` 增长），避免 $O(L^2)$ 内存分配；所有分块与解码步均设为 `num_logits_to_keep=1` 并调用 `require_finite_logits`（`native_027.py:22`）。

### 2.2 自研 HIP 核体系与 v4.2 三项工程加固
- **自研 HIP 融合算子群**（`.hip` 与 v4.1 逐字节一致）：XOR-Swizzle 合并 LDS `v_mmac` 解码 MLP（`smallwidth_qkv.hip:833,934,1152,1238`）；`M=2..32` 短 Prefill 注意力与 MLP（`smallwidth_qkv.hip:79,254,1050,1319`，经 `candidate_support.py:160,245` 挂接）；`fused_qkv_rope_kv2_m1batch_slot_kernel`（`smallwidth_qkv.hip:450`）与 `sdpa_decode_h12_512t_prefetch_kernel`（`:573`）直写 2-Head KV 槽；`o_proj_split4_lds_k96_kernel`（`:1413`）配对 `postgsu_add_rmsnorm_exact_1536_kernel`（`:1546`，匹配 `kernels/rope_exact.hip:271`）完成 **56 处二合一融合（GSU 归约 + 残差 + RMSNorm）**；`lm_head_lds_k128_lb3_kernel`（`:1658`，由 `candidate_support.py:747` 挂接）接入 `logits_reduce.hip`（`:69,99,130,170`）图内归约并 UVA 直写锁页缓冲；单核 RoPE 查表（`kernels/rope_exact.hip:418`，`candidate_support.py:721`）。
- **v4.2 系统级加固（与 v4.1 处于同量级）**：(1) `ExactPrefixGraphPool._worker`（`native_027.py:971`）按 `slot = 0 if self.clear_kv else lane_index` 隔离跨线程/异步槽位，将跨线程并发与 `FAST_BATCH_DECODE=0` 由 `0/4` 串台恢复为 `100%`；(2) `SmallQKV`（`smallwidth_qkv.py:28,176,345`）在非 `gfx936` 或 `FUSED_QKV=0` 置 `enabled=False` 自动平滑退回便携路径，并在直接调用 `create_runner`（`candidate_support.py:516`）时自动 JIT `.hip`；(3) `run.sh` 净化环境变量并强校 CLI 白名单，`_active_ctx_for_thread()`（`candidate_support.py:33`）仅读线程局部 `_THREAD_CTX`（`L25`），多实例关闭引用计数保证外部原生 `qwen.repeat_kv` 保持 `24` 头（`before=during=after=24`）。
- **上游开源代码与许可证声明**：`submission/candidate_support.py:patched_sdpa_forward`（`L160–242`）在单 token 非融合回退、缓存更新与 `scaled_dot_product_attention` 调用逻辑上沿用参考自上游 `huggingface/transformers` `v4.46.3`（`transformers/models/qwen2/modeling_qwen2.py` 中 `Qwen2SdpaAttention.forward`），其上游源码采用 **Apache-2.0** 许可证；其余自研 HIP 核与 C++/Python 胶水实现均为本队独立编写，未引用官方 `baseline`/`contest` 模块。

---

## 3. 实验步骤、多阶段演进与算子剖析

### 3.1 完整实验复现步骤（BW 实卡已验证）
1. **一键合规构建与三轮完整评测**：使用由组委会提供**可写结果文件（`results_submission_formal.json`）的独立评测工作副本** `CONTEST_CODE_DIR`（其中官方评测脚本、策略规则、原始模型 `MODEL_PATH` 与 `A`/`C` 参考保持受保护只读），在 `team_submission/` 下执行：
   `bash run.sh --formal --policy "$CONTEST_CODE_DIR/config/practice_policy.json"`。`run.sh` 自动清洗实验环境变量、通过 `kernels/build.sh` 与 `kernels/build_mlp.sh` 重新编译 `rope_exact.so` 与 `mlp_gemv.so`（与包内预编译产物逐字节一致），随后初始化加载 `logits_reduce.so`/`smallwidth_qkv.so` 并调用官方 `eval` 完成三轮全量评测（完整输出见 `evidence/team_submission_smoke.log`，结果见 `evidence/smoke_verification.json`，退出码 `0`）。
2. **七项专项验证门禁实测**：在开发仓库验证目录运行独立 3 轮门禁、同内存模型 8 轮 `ABBA BAAB` 配对门禁、流对齐 `torch.profiler` 剖析、512 组真权重多幅值边界、18 点真实图捕获 `lm_head` 非有限值注入、7 项跨线程/非 `gfx936`/多实例隔离矩阵以及 6 项负向 CLI 拦截；全部输出 JSON 均已随本提交包收录于 `evidence/`。

### 3.2 多阶段性能演进与同模型配对对照

![P1 多阶段端到端性能演进对比](figures/p1_evolution_bars.png)

| 版本 / 测试口径 | TTFT (ms) | Prefill (tok/s) | TPOT (ms) | Decode 批吞吐 (tok/s) | 说明与证据来源 |
| :--- | ---: | ---: | ---: | ---: | :--- |
| 官方 `BaselineRunner`（BW 历史 3 轮，C=0.95） | 32.8583 | 319.55 | 31.4165 | 31.92 | 历史跨时段对照（官方发布包历史存档 `第一题_4/code/results_baseline_formal.json`，SHA256 `e17ccbcbc590567f...`，非学生提交包内文件） |
| `13deb1b` 对照（同模型配对 4 轮中位） | 10.8377 | 968.85 | 7.4464 | 241.61 | 4-Lane 单请求图池 + 小宽原生 QKV（`evidence/paired_ultimate.json`） |
| `70b0e6e`（v3，独立 3 轮练习中位） | 7.3333 | 1431.82 | 4.5760 | 1151.67 | + 2-Head 16-Slot KV + 单图解码（`evidence/history_refs/70b0e6e_v3_ultimate_full3.json`） |
| `da1a345`（v4.1，独立 3 轮练习中位） | 5.6565 | 1856.28 | 4.4863 | 1883.18 | 合并 LDS `v_mmac` + 融合 Norm + UVA（`evidence/history_refs/da1a345_v41_ultimate_full3.json`） |
| **本版（同模型配对 4 轮中位）** | **5.7867** | **1814.52** | **4.6117** | **1843.89** | 相对 `13deb1b`：**TTFT -46.61%、Prefill +87.29%、TPOT -38.07%、Decode 7.632x** |
| **本版（独立 3 轮练习中位）** | **5.6389** | **1862.06** | **4.4487** | **1903.92** | `evidence/ultimate_full3.json`（与 v4.1 处于同量级；较 v3 Decode +65.32%） |
| **本版（`run.sh` 重编译 3 轮中位）** | **5.6356** | **1863.16** | **4.4482** | **1902.68** | `evidence/smoke_verification.json`（exit `0`，产物逐字节一致） |

注：`evidence/paired_ultimate.json` 在代码层绑定 `11430e4` 当前交付文件（其 JSON 内部 `kind` 字段延续 `same_model_paired_candidate_v4_1_vs_13deb1b_control` 命名），批墙钟从 `10.5956 s` 降至 `1.3884 s`。不同日期独立跑分间受热态与调度微扰影响，跨版本比较请以同场 8 轮 `ABBA BAAB` 配对数据为严格依据。

![P1 同模型 8 轮配对加速与 Eager 算子耗时剖析](figures/p1_paired_profile.png)

### 3.3 Eager 3 步算子剖析与负向消融（`evidence/phase6_profile_v4.json`）

| 算子模块（28 层合计，除非注明） | `decode_b1` (us/step) | `decode_b10` (us/step) | 核函数实现与口径说明 |
| :--- | ---: | ---: | :--- |
| MLP `Gate+Up+SiLU` (`1.5414 GB`) | 1509.0 | 1603.1 | `gu_mmac_sw_only_k128_lb4_kernel` / `gu_mmac_lds_k128_lb4_kernel`（B=1 等效 1021.5 GB/s） |
| MLP `Down_proj` (`GSU=8`, `0.7707 GB`) | 901.7 | 1157.7 | `down_split8_lds_dbuf_kernel` / `down_split8_lds_k160_lb4_kernel`（B=1 等效 854.8 GB/s） |
| 融合 `QKV + RoPE + Slot KV` | 474.6 | 561.3 | `fused_qkv_rope_kv2_m1batch_slot_kernel`（单核写入 2-Head KV 槽） |
| GQA2 解码注意力 (`SDPA`) | 399.9 | 512.1 | `sdpa_decode_h12_512t_prefetch_kernel`（14 MiB/槽） |
| 词表投影 `lm_head`（1 次, `0.4667 GB`） | 404.1 | 420.0 | `lm_head_lds_k128_lb3_kernel`（B=1 等效 1155.2 GB/s） |
| 注意力 `o_proj` (`GSU=4`, `0.1321 GB`) | 247.4 | 254.5 | `o_proj_split4_lds_k96_kernel`（192-WG Split-4） |
| 融合 `PostGSU + Add + RMSNorm`（56 次） | 305.1 | 305.4 | `postgsu_add_rmsnorm_exact_1536_kernel<8/4, 256>`（56 处二合一融合） |
| **独立固定 pos=128 纯模型图 (`graph_nosync_ms`)** | **4450.3** (`4.450 ms`) | **5088.4** (`5.088 ms`) | 流对齐事件 `4.451` / `5.019 ms`；`prefill_m10` `5.503` / `5.537 ms`（与端到端 4.4487 ms 处于同量级） |

**负向消融与拒绝接入记录**：(1) **`GSU=2` Split-K `gate_up`**：在开发期探索试验（脚本保留于开发仓库，本提交包未附原始失败日志）中因改写 `K=1536` FP32 累加次序未通过 `A` 集精确一致门槛，故予以剔除；(2) **FlashAttention 后端替换**：全开仅 `7/10 exact`（`evidence/history_refs/13deb1b_20261115_flash_gate.json`），仅 Prefill 开启为 `9/10 exact`（`evidence/history_refs/13deb1b_20261115_flash_prefill_only_gate.json`），均拒绝接入并保留精确 `SDPBackend.MATH`；(3) **`M=33..64` 自研 Prefill MLP 与 `FAST_PREFILL_O`**：前者速度不及原生 rocBLAS Tensile，后者保持关闭。

---

## 4. 实验结果截图、门禁全集与适用边界

### 4.1 实机构建、三轮练习自测与多维门禁截图

![P1 run.sh 编译与三轮完整评测实机日志截图](figures/p1_term_smoke_env.png)

![P1 七项门禁测试与哈希锁定汇总截图](figures/p1_term_gates_summary.png)

1. **三轮独立练习自测 & `run.sh` 冒烟**（`evidence/ultimate_full3.json`、`evidence/smoke_verification.json`）：连续 `3 + 3` 轮 `A_single` 与 `A_batch` 均 `10/10 exact`（`exact_match_rate = 1.0`），长上下文 `C` 四条最低逐位匹配率 `1.0`，`0 OOM`；`evidence/negative_cli_checks.json` 6/6 项异常传参及 `null` 正式策略均以退出码 `2` 拦截。
2. **原生 HuggingFace `M=1` 对比（B 集 10 条）**（`evidence/paired_ultimate.json`）：候选单条与批量自身达成 `10/10` 完全一致、4 轮确定性 `4/4`；相对同权重未打补丁原生 HF `M=1`（`DynamicCache` + 未融合逐算子），整序列完全一致 **`8/10`**、平均逐位匹配率 **`88.91%`**、最低单条逐位匹配率 **`21.09%`**（高于对照 `13deb1b` 的 `7/10`、`80.16%`，最低同为 `21.09%`；提示在极端临界步长序列上仍可能因浮点结合律分叉产生前缀偏离，B 集在赛题中不计入规则硬阈值）。
3. **跨线程、可移植性与多实例隔离**（`evidence/cross_thread_and_portability_gate.json`）：CPU 槽位断言 `[0, 1]`、跨线程实卡矩阵（7 组真 Qwen，含 `W=10 -> batch=6` 复位）全通过；`gfx906`/`926`/`928` 交叉编译通过且模拟降级通过 A 集单/批 `10/10`；`FUSED_QKV=0` 与多实例关闭/外部 `repeat_kv`（`before=during=after=24`）全通过；`evidence/ultimate_edge_gate.json`（512 组）与 `evidence/production_fault.json`（18 点注入）全通过。

### 4.2 已知限制与适用边界
1. **正式规则阈值尚未公布**：`evaluation_policy.json` 的 `min_position_match_rate` 为 `null`，上述所有通过结果仅证明达到 `practice_policy.json`（`0.98`）练习策略要求，不构成正式比赛已通过验收之声明。
2. **物理卡型覆盖**：全部真实 GPU 实测与性能指标均采自海光 `BW (gfx936)`；`gfx906`/`gfx926`/`gfx928` 仅完成了交叉编译与 BW 上的软件模拟降级/JIT 校验，未在物理 Z200/K100/Z100 节点跑分或复测 32K `C` 集显存上界。

---

## 5. 独立结果数据目录（`evidence/`）与复现入口

本提交包已将全部实验结果数据集中存放于 `evidence/` 目录下（随提交目录自包含，无需外部路径）：
- **汇总 CSV 与导读**：`evidence/P1_实验结果汇总.csv`（UTF-8-SIG 全维度数据汇总表）、`evidence/README.md`、`evidence/manifest.json`（覆盖当前包内全部文件的 SHA256 锁定清单）
- **13 份终版 BW 实测 JSON/log**：`evidence/ultimate_full3.json`、`evidence/paired_ultimate.json`、`evidence/smoke_verification.json`、`evidence/team_submission_smoke.json`、`evidence/team_submission_smoke.log`、`evidence/phase6_profile_v4.json`、`evidence/cross_thread_and_portability_gate.json`、`evidence/ultimate_edge_gate.json`、`evidence/production_fault.json`、`evidence/negative_cli_checks.json`、`evidence/package_validation.json`、`evidence/test-source-manifest.json`、`evidence/smoke_sources_before.json`
- **报告引用历史参考（4 份）**：`evidence/history_refs/13deb1b_20261115_flash_gate.json`、`evidence/history_refs/13deb1b_20261115_flash_prefill_only_gate.json`、`evidence/history_refs/70b0e6e_v3_ultimate_full3.json`、`evidence/history_refs/da1a345_v41_ultimate_full3.json`

```bash
export CONTEST_CODE_DIR=/组委会可写结果独立评测工作副本/code
export MODEL_PATH=/组委会模型目录/Qwen2.5-1.5B-Instruct
cd team_submission
bash run.sh --formal --policy "$CONTEST_CODE_DIR/config/practice_policy.json"   # 练习策略自测
bash run.sh                                                                    # 官方阈值填入后的正式入口
```
