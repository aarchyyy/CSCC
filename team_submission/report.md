# 第一题推理优化交付报告（20261122-v4.2，跨线程槽位隔离、跨卡安全降级与全链路融合）

## 1. 方法、三路路由与 v4.2 修复要点

本提交通过 `submission/submission.py:create_runner` 加载评测器传入的 `Qwen2.5-1.5B-Instruct` 本地原始 FP16 权重（revision `989aa7980e4cf806f80c7fef2b1adb7bc71aa306`，权重 SHA256 `dd924a11b4c220f385b51ffa522daea7c9f3d850e31b162bb5661df483c6d3ee`）。在 `run.sh` 与 `candidate_support.py:401` 强制锁定 `QUANTIZATION=none`、`TOKEN_SEMANTICS=standard`、`FAST_SDPA=0`、`REPLAY_CHUNK=1`（非标准配置在入口直接清洗或抛出 `ValueError` 拒绝执行）；不量化、不改写权重、不截断输入、不套用聊天模板；保持原始分词器、贪心 `argmax`、首 token 语义及命中 `EOS (151645)` 追加后停止（否则生成满 256 步预算）。源码中保留的 `W8A16Linear`（`candidate_support.py:627`）与 `gate_up_gemv_silu_single_dpp_kernel`（`smallwidth_qkv.hip:1751`，`DECODE_B1_DPP` 默认 `0`）均未启用。

在默认 `max_new_tokens=256`、`PREFIX_GRAPH_CAPACITY=512` 下，系统按请求长度严格分流为**三条执行路径**（所有符号均对应当前 `submission/` 源码行号）：
1. **超短上下文全图极速轨（`input_len = 1..64`，总长度 `<= 512`）**：由 `PrefillGraphBank`（`native_027.py:460`）执行图化 Prefill（其中 `M=2..32` 走 0-ULP 合并 LDS MLP，`M=33..64` 走原生 Tensile），随后进入单图位置无关解码；单条在构造线程走 `caller_lane`（默认 `slot=0`），批量走 `B=1..16` 共享权重批解码池 `_run_batched_wave`（`native_027.py:1010`）。
2. **中短上下文即席 Prefill + 图解码轨（`input_len = 65..257`，`input_len + 255 <= 512`）**：长度超出 64 宽度图池但仍在 512 解码图容量内，经 `ExactPrefixGraph.eager_prefill_into_slot`（`native_027.py:102`）完成即席 Prefill 并写入对应 KV 槽位后，无缝衔接静态图解码。
3. **长上下文分块安全轨（`input_len > 257` 或 `input_len + max_new_tokens - 1 > 512`，含 `C` 集 8K–32.5K）**：由 `_generate_chunk`（`native_027.py:1454`）基于 `DynamicCache` 与 `PREFILL_CHUNK_SIZE=1024`（从 `config/baseline_runtime.json` 对齐读取）分块预填充，强制 `SDPBackend.MATH`，单请求无 Padding 传 `attention_mask=None`。需要说明的是：在 Transformers 4.46.3 中，对于已存在历史 KV 的后续多 token 分块，即便传入 `attention_mask=None`，`Qwen2` 注意力前向仍会在内部分块查询维度创建 4D 因果掩码；`1024` 分块机制的作用在于将每次 4D 掩码与注意力的查询长度上界严格限制在 `<= 1024`，从而避免 $O(L^2)$ 全序列掩码与注意力矩阵物化。每个中间分块与解码步均以 `num_logits_to_keep=1` 执行并调用 `require_finite_logits`（`native_027.py:22`）完成计时区间内 `NaN`/`Inf` 立即检查。

### v4.2 关键系统性修复与既有六项核演进
- **v4.2 修复 1｜跨线程 / `FAST_BATCH_DECODE=0` / `width>64` 共享 KV 槽位隔离（零热路径开销）**：针对旧版 `_worker` 与两处 `generate_encoded` 硬编码 `slot=0` 导致的跨线程/异步批量共享 KV 竞态串台，在 `ExactPrefixGraph`、`PrefillGraphBank` 与 `ExactPrefixGraphPool._worker`（`native_027.py:971`）中显式分配并透传独立槽位 `slot = 0 if self.clear_kv else lane_index`（每条 lane 在初始化及逐位回退图捕获时亦绑定各自 `default_slot`）。默认单线程构造路径中 `caller_lane` 保持 `host_slot == 0`，热路径不增设任何内核、拷贝或同步，也未申请额外显存；跨线程并发与 `FAST_BATCH_DECODE=0` 由原本 `0/4` 串台恢复为 `100%` 逐 token 精确一致。
- **v4.2 修复 2｜非 `gfx936` 与 `FUSED_QKV=0` 安全降级及直接入口自动 JIT**：`SmallQKV`（`smallwidth_qkv.py:28`）检测到设备架构非 `gfx936:sramecc+:xnack-` 或手动设置 `FUSED_QKV=0` 时置 `enabled=False` 并平滑退回便携路径，`supported()`（`smallwidth_qkv.py:176`）与 `decode_attn_supported()`（`smallwidth_qkv.py:345`）同步校验 `FUSED_QKV=='1'` 与打包权重；`_fast_decode_ops_active()`（`native_027.py:27`）与 `BatchedGreedyRunner` 自动收敛至 `ExactRope` + `logits_reduce.hip` + `DynamicCache` 分块轨（或显式 `PREFIX_GRAPH=1` 下的逐位图与预填充图）。同时 `candidate_support.py:401` 在直接调用 `create_runner` 且预编译 `.so` 架构不匹配时自动 JIT 编译 `.hip`；`build_mlp.sh` 亦补齐 `hipcc` PATH 回退。
- **v4.2 修复 3｜正式入口环境净化、强约束与多实例全局补丁引用计数隔离**：`run.sh` 在转发至 `$CONTEST_CODE_DIR/run.sh` 前主动 `unset` 内部实验调优开关，并强制导出 `TOKEN_SEMANTICS=standard`、`QUANTIZATION=none`、`FAST_SDPA=0`、`REPLAY_CHUNK=1`；`candidate_support.py:401` 直接拒绝非合规值。针对同进程多实例生命周期与外部未打标调用隔离，`_install_global_patches_locked` / `_restore_global_patches_locked` / `release_ctx`（`candidate_support.py:357,379,761`）通过 `_GLOBAL_PATCH_LOCK`、`_ACTIVE_CONTEXTS` 引用计数与线程局部上下文路由表保护 `qwen` 全局前向方法，且 `_active_ctx_for_thread()`（`candidate_support.py:33`）严格仅读取线程局部 `_THREAD_CTX`、不回退全局活跃列表——同进程外部未打标 `qwen.repeat_kv` / `qwen.apply_rotary_pos_emb` 调用在运行期间始终保持原生语义（`before = during = after = 24`），关闭先建实例不影响存活实例，最后一个实例幂等 `close()` 后完整恢复原生 `qwen` 属性。
- **既有核心算子与图引擎链路**（所有 `.hip` 内核代码与 `smallwidth_config.json` 保持与 v4.1 逐字节一致）：2-Head 16-Slot 共享 KV 与 `B=1..16` 动态缩容批解码；零溢出 4-Chunk XOR-Swizzle 合并 LDS `v_mmac` 解码 MLP（`smallwidth_qkv.hip:833,934,1152,1238`）；`M=2..32` 短 Prefill 0-ULP 合并 LDS 注意力与 MLP（`smallwidth_qkv.hip:79,254,1050,1319`，由 `patched_sdpa_forward` `candidate_support.py:160` 与 `patched_decoder_forward` `candidate_support.py:245` 分派）；192-WG Split-4 解码 `o_proj`（`smallwidth_qkv.hip:1413`）与融合 `postgsu_add_rmsnorm_exact_1536_kernel`（`smallwidth_qkv.hip:1546`，匹配 `kernels/rope_exact.hip:271`，每步省去 56 次核发射）；零溢出 `lm_head_lds_k128_lb3_kernel`（`smallwidth_qkv.hip:1658`，通过 `fast_lm_head_forward` `candidate_support.py:747` 保留前向 Hook）；图内 H2D 拷入、UVA 锁页主机直写归约（`logits_reduce.hip:69,99,130,170`）与单核 RoPE 查表（`kernels/rope_exact.hip:418`、`candidate_support.py:721`）。

## 2. 环境、依赖与构建声明

- **实测硬件与统一镜像环境**：海光 DCU BW（`gfx936:sramecc+:xnack-`，80 CUs @ 1.50 GHz，8 MiB L2，64 GiB HBM2e，4096-bit @ 1.80 GHz DDR 理论引脚带宽 `1843.2 GB/s`），DTK 25.04 / HIP `6.1.25065-67a0480ca`，Python 3.10.16，PyTorch `2.4.1+das.opt1.dtk2504`，Transformers 4.46.3（完整指纹见 `evidence/ultimate_full3.json`）。
- **依赖与模块导入合规声明（对照《4_提交规范.md》第 1、3 节）**：`submission/` 仅依赖统一容器镜像预装的 `torch`、`transformers`（`Qwen2` 模型类与 `Cache`）、PyTorch CPU 锁页张量桥接的 `numpy`、Python 标准库及 `/opt/dtk/bin/hipcc`（或 `PATH` 中的 `hipcc`），**不安装或升级任何第三方包，亦未导入官方随包的 `baseline`、`contest` 或 `eval` 模块**；所有自定义 Python 模块、JSON 配置与 HIP 内核源码均位于 `submission/` 内并通过 `Path(__file__).resolve().parent` 相对定位。
- **一键构建与资源核验**：`run.sh` 仅接受 `--formal` 与 `--policy <path>`，对 `--quick`、`--out`、`--prepare-reference` 及缺失参数值的 `--policy` 均以退出码 `2` 拒绝，并对污染的实验环境变量实施清洗重置（`evidence/negative_cli_checks.json` 共 6 项校验全通）。`run.sh` 先执行 `kernels/build.sh` 与 `kernels/build_mlp.sh` 生成 `rope_exact.so` 与 `mlp_gemv.so`（与 v4.1 逐字节一致），初始化阶段再按 `-O3 -std=c++17 -fno-fast-math -ffp-contract=off` 编译 `logits_reduce.hip` 与 `smallwidth_qkv.hip`（全图池初始化在请求计时外完成，耗时约 `71.80 s`，`13deb1b` 对照约 `311.33 s`）。长上下文 `C` 进程 PyTorch 峰值已分配显存中位数为 `5916.64 MiB`（不含底层运行时保留显存）。

## 3. 复杂度与 Roofline 带宽模型定量分析

- **空间复杂度与 KV 缓存缩减**：`Qwen2.5-1.5B-Instruct` 单步解码参与计算的 FP16 权重（含 `QKV` 与 `RMSNorm` 参数）精确总量为 `3,087,428,608 B`（**`3.0874 GB`** / `2944.40 MiB`）：其中 28 层 `Gate+Up` `1.5414 GB`（`1,541,406,720 B`）、`Down` `0.7707 GB`（`770,703,360 B`）、`lm_head` `0.4667 GB`（`466,747,392 B`）、28 层 `QKV` 权重 **`0.1762 GB`**（`176,160,768 B`；计入 `114,688 B` 偏置后为 `0.1763 GB` / `176,275,456 B`）、`O_proj` `0.1321 GB`（`132,120,576 B`）及 57 处 `RMSNorm` `175,104 B`。短上下文 KV 缓存从旧版 12 头展开（单槽 512 token 占 `84.00 MiB`）缩减为原始 GQA 2 头存储（单槽 512 token K+V 合计 `14.00 MiB`，压缩 **6.00x**；16 槽共享池总计仅 `224.00 MiB`）；长上下文 `C` 集 32,512 token 在 2 头 `DynamicCache` 下 KV 缓存占 `889.00 MiB`。
- **时间复杂度与 Roofline 定量核算**：设批大小为 $B$、总参数字节数为 $W = 3.0874\text{ GB}$。单步解码浮点乘加量约 $2 B (W/2) = B \cdot W$ FLOPs，算术强度 $I(B) \approx B\text{ FLOP/Byte}$。在 `gfx936`（FP32 VALU 峰值 `15,360 GFLOP/s`、理论引脚带宽 `1,843.2 GB/s`）上，$B=1$ 完全受限于 HBM 权重读取带宽；$B=10$ 将权重读取分摊至 10 条序列（单步稳态图耗时仅从 `4.450 ms` 微增至 `5.088 ms`）。各关键算子与整步实测权重带宽利用率如下（`evidence/phase6_profile_v4.json`）：
  - `lm_head_lds_k128_lb3_kernel`（`0.4667 GB`）：`B=1` 耗时 `404.1 us`，实测权重带宽 **`1155.2 GB/s`**（引脚峰值的 `62.7%`）；
  - 28 层 `Gate+Up+SiLU`（`1.5414 GB`）：`B=1` 耗时 `1509.0 us`（**`1021.5 GB/s`**），`B=10` 耗时 `1603.1 us`（**`961.5 GB/s`**）；
  - 28 层 `Down_proj`（`0.7707 GB`）：`B=1` 耗时 `901.7 us`（**`854.8 GB/s`**），`B=10` 耗时 `1157.7 us`；
  - `v4_profile.py` 严格对齐捕获流 `s` 测量独立模型前向图稳态单步（不含 `logits_reduce` 与宿主循环，固定位置 `128`）：`decode_b1 = 4.450 ms`（事件 `4.451 ms`、逐帧同步 `4.463 ms`，等效全权重带宽 **`693.8 GB/s`**，GPU 核耗时加和 `4.264 ms`），`decode_b10 = 5.088 ms`（事件 `5.019 ms`、逐帧同步 `5.029 ms`，等效权重带宽 **`606.8 GB/s`**）；生产解码图已将 `logits_reduce` 与 UVA 主机直写一并纳入图内，独立三轮端到端单条 `TPOT = 4.4487 ms`（等效权重带宽 **`694.0 GB/s`**），与独立模型前向图稳态口径处于同一量级（差值在跨进程运行波动与实际序列长度差异范围内，表明宿主同步/UVA 读取/EOS 判定间隙极低）。

## 4. 实验、递进消融与算子剖析

### 4.1 多阶段演进与同场配对对照

| 版本 / 测试口径 | TTFT (ms) | Prefill (tok/s) | TPOT (ms) | Decode 批吞吐 (tok/s) | 说明与证据来源 |
| :--- | ---: | ---: | ---: | ---: | :--- |
| 官方 `BaselineRunner`（BW 历史 3 轮中位） | 32.8583 | 319.55 | 31.4165 | 31.92 | 跨时段参考（`第一题_4/code/results_baseline_formal.json`） |
| `13deb1b` 对照（同模型配对 4 轮中位） | 10.8377 | 968.85 | 7.4464 | 241.61 | 4-Lane 单请求图池 + 小宽原生 QKV（`evidence/paired_ultimate.json`） |
| `70b0e6e`（v3，独立 3 轮中位） | 7.3333 | 1431.82 | 4.5760 | 1151.67 | + 2-Head 16-Slot KV + 单图解码 + SIMT 批解码（`history/70b0e6e_v3_20261118/`） |
| `da1a345`（v4.1，独立 3 轮中位） | 5.6565 | 1856.28 | 4.4863 | 1883.18 | 全套合并 LDS `v_mmac` + 融合归一化 + UVA（`history/da1a345_v41_20261118/`） |
| **本版 v4.2（同模型配对 4 轮中位）** | **5.7867** | **1814.52** | **4.6117** | **1843.89** | 相对同模型 `13deb1b`：**TTFT −46.61%、Prefill +87.29%、TPOT −38.07%、Decode 7.632x** |
| **本版 v4.2（独立 3 轮练习中位）** | **5.6389** | **1862.06** | **4.4487** | **1903.92** | `evidence/ultimate_full3.json`（较 v3：TTFT −23.11%、Decode +65.32%；相对 v4.1 零损失） |
| **本版 v4.2（`run.sh` 重编译 3 轮中位）** | **5.6356** | **1863.16** | **4.4482** | **1902.68** | `evidence/smoke_verification.json`（退出码 `0`，重编译产物字节一致） |

注：同模型 8 轮 `ABBA BAAB` 配对测试同时驻留两套图池（批墙钟时间 `10.5956 s -> 1.3884 s`），显存与缓存占用高于独立运行，两套口径分开列示；官方 `BaselineRunner` 数据来自同一 BW 环境的早期独立基线运行，仅作数量级背景对照。

### 4.2 图内单步算子耗时分解（`evidence/phase6_profile_v4.json`）

| 算子模块（28 层合计，除非注明 1 次） | `decode_b1` (us/step) | `decode_b10` (us/step) | 关键实现核函数 |
| :--- | ---: | ---: | :--- |
| MLP `Gate+Up+SiLU` | 1509.0 | 1603.1 | `gu_mmac_sw_only_k128_lb4_kernel` / `gu_mmac_lds_k128_lb4_kernel` |
| MLP `Down_proj` (`GSU=8`) | 901.7 | 1157.7 | `down_split8_lds_dbuf_kernel` / `down_split8_lds_k160_lb4_kernel` |
| 融合 `QKV + RoPE + Slot KV` | 474.6 | 561.3 | `fused_qkv_rope_kv2_m1batch_slot_kernel` |
| GQA2 解码注意力 (`SDPA`) | 399.9 | 512.1 | `sdpa_decode_h12_512t_prefetch_kernel` |
| 词表投影 `lm_head`（1 次） | 404.1 | 420.0 | `lm_head_lds_k128_lb3_kernel` |
| 注意力 `o_proj` (`GSU=4`) | 247.4 | 254.5 | `o_proj_split4_lds_k96_kernel` |
| 融合 `PostGSU + Add + RMSNorm`（56 次） | 305.1 | 305.4 | `postgsu_add_rmsnorm_exact_1536_kernel<8/4, 256>` |
| **HIP Graph 纯模型稳态单步（`graph_nosync_ms` / `graph_event_ms`）** | **4450.3** (`4.450` / `4.451 ms`) | **5088.4** (`5.088` / `5.019 ms`) | `prefill_m10` 为 `5.503` / `5.537 ms`（逐帧同步 `5.535 ms`）；纯 GPU 核求和 `4.264`/`4.841 ms` |

### 4.3 负向消融与拒绝接入记录（探索与证伪）

- **`GSU=2` Split-K `gate_up`（`phase8c`）**：改变了 `K=1536` 维 FP32 累加树结合次序，在官方 `A` 集第 6 条第 109 步发生 1-ULP 翻转导致 `9/10 exact`，立即剔除。
- **FlashAttention 后端替换（`history/13deb1b_20261115/evidence/flash_gate.json`）**：全量开启仅 `7/10 exact`，仅 Prefill 开启仍为 `9/10 exact`，拒绝接入。
- **短 Prefill `M=33..64` 自定义 MLP 与 `FAST_PREFILL_O`**：`M > 32` 时 rocBLAS Tensile 更快，故保留原 Tensile 路径；`FAST_PREFILL_O` 保持 `0`。

## 5. 正确性、跨线程并发、可移植性与适用边界

- **官方练习策略全量三轮评测**（`evidence/ultimate_full3.json`）：调用未修改的官方 `eval.evaluate.run_once` 与 `final_status`（`practice_policy.json = 0.98`），三轮中每轮 `A_single` 与 `A_batch` 均为 `10/10 exact`（`exact_match_rate = 1.0`），长上下文 `C` 四条（8K–32K）`exact_match_rate` 与 `minimum_observed_position_match_rate` 均为 `1.0`，`kv_cache_oom = False`。
- **独立 `run.sh` 重编译三轮冒烟与 6 项负向 CLI/环境校验**（`evidence/team_submission_smoke.json`、`evidence/smoke_verification.json`、`evidence/negative_cli_checks.json`）：退出码 `0`，重编译 `.so` 逐字节一致，另三轮 A/C 全部 `1.0`；拒绝 `--quick`/`--out`/`--prepare-reference`/缺失 `--policy` 参数及正式 `null` 策略，并在污染环境变量下验证 `run.sh` 正确清洗复位。
- **跨线程、多形态批量、非 `gfx936` 可移植性及边界隔离门禁**（`evidence/cross_thread_and_portability_gate.json`）：(1) CPU AST 槽位隔离断言通过（2 线程分写槽 `0, 1`）；(2) 审计复现脚本 `p1_thread_gpu.py` 原样运行退出码 `0`（`matches_per_trial = [4, 4, 4]`）；(3) 7 组真 Qwen 实机对照矩阵全部 100% 匹配（含跨线程 `batch=4` 三轮 `4/4`、`batch=1` `4/4`、同线程 `FAST_BATCH_DECODE=0` `4/4`、`width>64` 跨线程 `2/2`、`W=10` 波次污染 `host_slot=[8,9,6,7]` 后紧接跨线程 `batch=6` 偷取并复位为 `[0,1,2,3]` `6/6`）；(4) 5 项非合规环境变量直接调用 `create_runner` 抛出 `ValueError`，Mock `CONTEST_CODE_DIR` 确认 `run.sh` 净化环境变量；(5) `rope_exact.hip`、`mlp_gemv_probe.hip` 与 `logits_reduce.hip` 在 `gfx906`/`gfx926`/`gfx928` 上全部交叉编译成功，模拟架构不匹配（`SmallQKV.enabled=False`）默认路径通过官方 `A` 集单/批各 `10/10 exact`，显式 `PREFIX_GRAPH=1` 逐位图回退跨线程 `4/4`，直接入口跨架构自动 JIT `4/4`；(6) `FUSED_QKV=0` 在默认环境及显式 `PREFIX_GRAPH=1` 预填充图下短预填充单条/2 条批量输出均与 `FUSED_QKV=1` 逐 token 一致（`small_qkv_enabled=False`）；(7) 同进程双 `runner` 关闭先建实例后存活实例单/批输出保持精确一致，全部关闭后恢复全部 `qwen` 全局方法且二次 `close()` 幂等，且运行前后与存活期间未打标外部 `qwen.repeat_kv` 均保持原生输出（`untagged_kv_heads = {"before": 24, "during": 24, "after": 24}`；审计复现脚本 `p1_direct.py` 在 `FUSED_QKV=0` 下亦实测退出码 `0`）。
- **原生 HuggingFace `M=1` 序列自洽与对比分析**（`evidence/paired_ultimate.json`）：本版在 8 轮配对测试中候选自身单条与批量达成 `10/10` 完全一致且 4 轮自身确定性为 `4/4`；与同一内存模型完全未打补丁的原生 HuggingFace `Qwen2` `M=1`（`DynamicCache` + 未融合逐算子 `RMSNorm`/`RoPE`）256 步生成对比，整序列一致数为 `8/10`（平均逐位匹配率 `88.91%`，高于旧 `13deb1b` SIMT 对照的 `7/10` 与 `80.16%`）。
- **18 点真实 `lm_head` 非有限值注入与 512 组真实权重边界激活校验**（`evidence/production_fault.json`、`evidence/ultimate_edge_gate.json`）：均全部 `PASS`。
- **已知限制与未覆盖边界声明**：(1) 官方正式 `evaluation_policy.json` 中 `min_position_match_rate` 仍为 `null`，上述 `PASS` 均为 `practice_policy.json`（`0.98`）练习策略自测通过，不等同正式赛事最终验收；(2) 所有真实 GPU 运行与性能数据均采集自海光 `BW (gfx936)`，非 `gfx936` 卡型（`gfx906`/`gfx926`/`gfx928`）目前仅验证了交叉编译通过及 BW 实机上的软件模拟降级/自动 JIT 路径，尚未在物理 Z200/K100/Z100 实体机跑分或复测 32K C 集显存边界。

## 6. 复现步骤与凭证索引

```bash
export CONTEST_CODE_DIR=/组委会提供的完整评测工作目录/code
export MODEL_PATH=/组委会指定的模型目录/Qwen2.5-1.5B-Instruct
cd team_submission
# 练习策略自测（C 阈值 0.98）：
bash run.sh --formal --policy "$CONTEST_CODE_DIR/config/practice_policy.json"
# 组委会填入正式 evaluation_policy.json 阈值后的正式评测入口：
bash run.sh
```

`evidence/` 目录保存当前 v4.2 版本哈希绑定的实测凭证（`cross_thread_and_portability_gate.json`、`ultimate_full3.json`、`paired_ultimate.json`、`production_fault.json`、`ultimate_edge_gate.json`、`team_submission_smoke.json`、`smoke_verification.json`、`negative_cli_checks.json`、`phase6_profile_v4.json`、`manifest.json`）；`evidence/history/` 归档 `da1a345`（v4.1）、`70b0e6e`（v3）、`13deb1b` 与 `c384103` 历史参考，不充当当前版本验收凭据。
