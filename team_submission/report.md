# 第一题推理优化交付报告（20261118-v4.1，0-ULP 合并LDS矩阵核、融合归约归一化与UVA直写）

## 1. 方法与双轨架构

本提交通过 `submission/submission.py:create_runner` 加载评测器传入的 `Qwen2.5-1.5B-Instruct` 本地原始 FP16 权重（revision `989aa7980e4cf806f80c7fef2b1adb7bc71aa306`，权重 SHA256 `dd924a11b4c220f385b51ffa522daea7c9f3d850e31b162bb5661df483c6d3ee`）。默认 `QUANTIZATION=none`，不量化、不改写权重、不截断输入、不套用聊天模板；保持原始分词器、贪心 `argmax`、`TOKEN_SEMANTICS=standard` 首 token 语义、命中 `EOS (151645)` 追加后停止（否则生成满 256 步预算）。源码中保留的 `W8A16Linear`（`candidate_support.py:445`，INT8 权重存储 + FP16 动态反量化）与 `gate_up_gemv_silu_single_dpp_kernel`（`smallwidth_qkv.hip:1751`，`DECODE_B1_DPP` 默认 `0`）默认关闭，不计入本版已启用收益。

系统按 `input_len + max_new_tokens - 1 <= 512`（`PREFIX_GRAPH_CAPACITY=512`）与 `input_len <= 64` 分流为**短上下文静态图极速轨**与**长上下文分块安全轨**：
- **长上下文安全轨（`C` 集 8K–32.5K 及超图容量请求，`native_027.py:1426` `_generate_chunk`）**：采用 `PREFILL_CHUNK_SIZE=1024`（从 `config/baseline_runtime.json` 读取对齐）增量更新 `DynamicCache`，强制 `SDPBackend.MATH`，单请求无 Padding 时传 `attention_mask=None` 避免物化 4D 掩码，每个中间分块与解码步均以 `num_logits_to_keep=1` 执行并调用 `require_finite_logits`（`native_027.py:22`）完成计时区间内的 `NaN`/`Inf` 立即检查。
- **短上下文静态图极速轨（`A`/`B` 集）**：在 `13deb1b` 与同日早些时候 `70b0e6e`（v3）基础上完成六项主干工程演进（所有符号均对应当前仓库 `submission/` 实际行号）：

1. **2-Head 16-Slot 共享 KV 缓存、单图位置无关解码与 B=1..16 共享权重批解码**（`native_027.py:27` `ExactPrefixCache`、`native_027.py:94` `ExactPrefixGraph`、`native_027.py:440` `PrefillGraphBank`、`native_027.py:671` `ExactPrefixGraphPool`、`native_027.py:984` `_run_batched_wave`）：以原始 2 个 KV 头维护 `[28, 16, 2, 512, 128]` K/V 槽位缓存，消除 `2->12` 头 `repeat6` 显存写放大；解码核在 GPU 侧读取 `d_positions` 与 `d_slots`，每通道物理解码图由 299 张收敛至 1 张，单条请求走主线程 `caller_lane` 消除跨线程派发延迟；批量请求经 4 路并行 `PrefillGraphBank` 写入各自槽位后转入 `B=1..16` 共享权重批解码图池，遇到 EOS 时动态紧缩活跃槽位并切换至对应 `cur_b` 图，保持 `REPLAY_CHUNK=1` 无 EOS 后过冲步数。
2. **零溢出 4-Chunk 展开 XOR-Swizzle 64B 合并 LDS `v_mmac` 解码 MLP 核**（`smallwidth_qkv.hip:833` `gu_mmac_sw_only_k128_lb4_kernel`、`smallwidth_qkv.hip:934` `gu_mmac_lds_k128_lb4_kernel`、`smallwidth_qkv.hip:1152` `down_split8_lds_dbuf_kernel`、`smallwidth_qkv.hip:1238` `down_split8_lds_k160_lb4_kernel`、`smallwidth_qkv.hip:1966` `run_decode_mlp_full`）：替代 v3 中 `B=2..16` 耗时 4.33 ms 的 SIMT `gate_up` 向量核，采用 `__builtin_amdgcn_mmac_f32_16x16x16f16` 复刻官方 PyTorch `M=1` `F.linear` 的 `GSU=1` / `GSU=8` 累加次序；每外层循环连续发起 4 组 64B 非时态权重读取并以 `col ^ (row & 7)` 消除 LDS Bank 冲突，编译期确认全核 0 寄存器溢出。剖析（`evidence/phase6_profile_v4.json`）显示 28 层 `Gate+Up+SiLU` 在 `B=1` 耗时 `1498.4 us`（权重带宽约 `1028.7 GB/s`），在 `B=10` 耗时 `1599.6 us`（权重带宽约 `963.6 GB/s`）。
3. **短 Prefill（batch=1, M=2..32）全套 0-ULP 合并 LDS MLP 与注意力链路**（`smallwidth_qkv.hip:79` `unified_prefill_qkv_rope_kv2_slot_kernel`、`smallwidth_qkv.hip:254` `sdpa_causal_gqa2_prefill_slot_kernel`、`smallwidth_qkv.hip:1050` `prefill_gu_m32_lds_k64_kernel`、`smallwidth_qkv.hip:1319` `prefill_down_m32_lds_k160_kernel`、`smallwidth_qkv.hip:1801` `run_prefill_attn_full`、`smallwidth_qkv.hip:1866` `run_prefill_mlp_full`）：由 `candidate_support.py:264` `patched_sdpa_forward`（直接重写 `Qwen2SdpaAttention.forward` 子类入口）与 `candidate_support.py:329` `patched_decoder_forward` 分发；`M=2..16` 走 128 线程 4-chunk LDS 核，`M=17..32` 走 256 线程 4-wave 共享权重 LDS 核，按 `smallwidth_config.json` 中各宽度 `StaggerU`/`GSU` 参数与官方 PyTorch `F.linear` 逐位对齐；`M=33..64` 因实测 Tensile 更快而保留原 Tensile MLP 路径。
4. **解码 192-WG Split-4 `o_proj` 与跨算子融合 `PostGSU + Residual Add + Exact RMSNorm`**（`smallwidth_qkv.hip:450` `fused_qkv_rope_kv2_m1batch_slot_kernel`、`smallwidth_qkv.hip:573` `sdpa_decode_h12_512t_prefetch_kernel`、`smallwidth_qkv.hip:1413` `o_proj_split4_lds_k96_kernel`、`smallwidth_qkv.hip:1546` `postgsu_add_rmsnorm_exact_1536_kernel`、`smallwidth_qkv.hip:1920` `run_decode_attn_full`）：解码 `o_proj` 采用 192-block `GSU=4` 合并 LDS 核；并将注意力 `o_proj`（`S=4`）与 MLP `down_proj`（`S=8`）的 `PostGSU` FP32 分片归并、残差相加与下一层 `RMSNorm` 融合为单核（匹配 `kernels/rope_exact.hip:271` `add_rmsnorm_exact_1536_kernel` 的 `BW` 线程数与归约树），每步解码省去 56 次内核发射与 56 次全局内存往返，使每层解码算子数收敛至 6 个。
5. **零溢出 4-Chunk 合并 LDS `lm_head` 矩阵核**（`smallwidth_qkv.hip:1658` `lm_head_lds_k128_lb3_kernel`、`smallwidth_qkv.hip:2014` `run_lm_head_k128`、`candidate_support.py:564` `fast_lm_head_forward`）：针对 `M=1..16` 以 `__launch_bounds__(128, 3)` 零溢出实现 `[M, 1536] x [151936, 1536]^T`（4,748 个线程块），通过替换 `model.lm_head.forward` 保留 `nn.Module` 前向 Hook 机制；剖析显示 `B=1` 单步 `lm_head` 耗时 `402.3 us`（权重带宽约 `1160.2 GB/s`）。
6. **图内 H2D 拷入、UVA 锁页主机内存直写与单核 RoPE 查表**（`logits_reduce.hip:69` `stage1_vec4_batch`、`logits_reduce.hip:99` `stage2_batch`、`logits_reduce.hip:130` `run_logits_reduce_batch_uva`、`logits_reduce.hip:170` `run_logits_reduce_uva`、`native_027.py:155`、`native_027.py:848`、`kernels/rope_exact.hip:418` `gather_cos_sin_f16_kernel`、`candidate_support.py:538` `fast_rotary_forward`）：`PrefillGraphBank` 将 `H2D` 输入拷贝纳入 HIP Graph，`stage2_batch` 在完成词表 `argmax` 与全量 `isfinite` 归约后通过 UVA 直接写入锁页主机缓冲区 `host_step_result` / `h_batch_results`，省去独立 `D2H` 拷贝节点并以 `numpy` 零分配读取。

## 2. 环境、依赖与构建声明

- **实测硬件与统一镜像环境**：海光 DCU BW（`gfx936:sramecc+:xnack-`，80 CUs @ 1.50 GHz，8 MiB L2，64 GiB HBM2e，4096-bit @ 1.80 GHz DDR 理论引脚带宽 `1843.2 GB/s`），DTK 25.04 / HIP `6.1.25065-67a0480ca`，Python 3.10.16，PyTorch `2.4.1+das.opt1.dtk2504`，Transformers 4.46.3（完整指纹见 `evidence/ultimate_full3.json`）。
- **依赖与模块导入合规声明（对照《4_提交规范.md》第 1、3 节）**：`submission/` 仅依赖统一容器镜像预装的 `torch`、`transformers`（`Qwen2` 模型类与 `Cache`）、PyTorch CPU 锁页张量桥接的 `numpy`、Python 标准库及 `/opt/dtk/bin/hipcc`，**不安装或升级任何第三方包，亦未导入官方随包的 `baseline`、`contest` 或 `eval` 模块**；所有自定义 Python 模块、JSON 配置与 HIP 内核源码均位于 `submission/` 内并通过 `Path(__file__).resolve().parent` 相对定位。
- **一键构建与资源核验**：`run.sh` 仅接受 `--formal` 与 `--policy <path>`，对 `--quick`、`--out`、`--prepare-reference` 及缺失参数值的 `--policy` 均以退出码 `2` 拒绝（`evidence/negative_cli_checks.json`）。`run.sh` 先执行 `kernels/build.sh` 与 `kernels/build_mlp.sh` 生成 `rope_exact.so` 与 `mlp_gemv.so`，初始化阶段再将 `logits_reduce.hip` 与 `smallwidth_qkv.hip` 按 `-O3 -std=c++17 -fno-fast-math -ffp-contract=off` 编译（`-Rpass-analysis=kernel-resource-usage` 验证 `smallwidth_qkv.hip` 全部 22 个内核实例 `VGPRs Spill = 0`、`SGPRs Spill = 0`）。全图池在请求计时外完成初始化，耗时约 `70.76 s`（`13deb1b` 对照约 `314.19 s`）；长上下文 `C` 进程 PyTorch 峰值已分配显存中位数为 `5916.64 MiB`（不含底层运行时保留显存）。

## 3. 复杂度与 Roofline 带宽模型定量分析

- **空间复杂度与 KV 缓存缩减**：`Qwen2.5-1.5B-Instruct` 单步解码参与计算的 FP16 权重总量为 `3,087,428,608 B`（`3.0874 GB` / `2944.40 MiB`：其中 28 层 `Gate+Up` `1.5414 GB`、`Down` `0.7707 GB`、`lm_head` `0.4667 GB`、`QKV` `0.1721 GB`、`O_proj` `0.1321 GB`）。短上下文 KV 缓存从旧版 12 头展开（单槽 512 token 占 `84.00 MiB`）缩减为原始 GQA 2 头存储（单槽 512 token K+V 合计 `14.00 MiB`，压缩 **6.00x**；16 槽共享池总计仅 `224.00 MiB`）；长上下文 `C` 集 32,512 token 在 2 头 `DynamicCache` 下 KV 缓存占 `889.00 MiB`，配合 `1024` 分块避免 $O(L^2)$ 注意力矩阵物化。
- **时间复杂度与 Roofline 定量核算**：设批大小为 $B$、序列长为 $S$、总参数字节数为 $W = 3.0874\text{ GB}$。单步解码浮点乘加量约 $2 B (W/2) = B \cdot W$ FLOPs，算术强度 $I(B) \approx B\text{ FLOP/Byte}$。在 `gfx936`（FP32 VALU 峰值 `15,360 GFLOP/s`、理论引脚带宽 `1,843.2 GB/s`、单核流式实测上限约 `1,300–1,400 GB/s`）上，$B=1$（$I \approx 1.0\text{ FLOP/B}$）完全受限于 HBM 权重读取带宽；$B=10$ 将权重读取分摊至 10 条并发序列（单步全图耗时仅从 `3.498 ms` 微增至 `3.836 ms`），将有效 token 吞吐放大近一个数量级。各关键算子与整步实测权重带宽利用率如下：
  - `lm_head_lds_k128_lb3_kernel`（`0.4667 GB`）：`B=1` 耗时 `402.3 us`，实测权重带宽 **`1160.2 GB/s`**（引脚峰值的 `62.9%`）；
  - 28 层 `Gate+Up+SiLU`（`1.5414 GB`）：`B=1` 耗时 `1498.4 us`（**`1028.7 GB/s`**），`B=10` 耗时 `1599.6 us`（**`963.6 GB/s`**）；
  - 28 层 `Down_proj`（`0.7707 GB`）：`B=1` 耗时 `902.0 us`（**`854.4 GB/s`**），`B=10` 耗时 `1152.6 us`；
  - 图内纯模型同步单步（`3.0874 GB`）：`decode_b1 = 3.498 ms`（等效全权重带宽 **`882.5 GB/s`**），`decode_b10 = 3.836 ms`（等效权重带宽 **`804.8 GB/s`**）；端到端单条 `TPOT = 4.4863 ms`（含图回放、主机检查与分词解码，等效权重带宽 **`688.2 GB/s`**）。

## 4. 实验、递进消融与算子剖析

### 4.1 多阶段演进与同场配对对照

| 版本 / 测试口径 | TTFT (ms) | Prefill (tok/s) | TPOT (ms) | Decode 批吞吐 (tok/s) | 说明与证据来源 |
| :--- | ---: | ---: | ---: | ---: | :--- |
| 官方 `BaselineRunner`（BW 历史 3 轮中位） | 32.8583 | 319.55 | 31.4165 | 31.92 | 跨时段参考（`第一题_4/code/results_baseline_formal.json`） |
| `13deb1b` 对照（同模型配对 4 轮中位） | 10.9069 | 962.70 | 7.5678 | 241.72 | 4-Lane 单请求图池 + 小宽原生 QKV（`evidence/paired_ultimate.json`） |
| `70b0e6e`（v3，独立 3 轮中位） | 7.3333 | 1431.82 | 4.5760 | 1151.67 | + 2-Head 16-Slot KV + 单图解码 + SIMT 批解码（`history/70b0e6e_v3_20261118/`） |
| **本版 v4.1（同模型配对 4 轮中位）** | **5.8248** | **1802.64** | **4.6461** | **1826.14** | 相对同模型 `13deb1b`：**TTFT −46.60%、Prefill +87.25%、TPOT −38.61%、Decode 7.555x** |
| **本版 v4.1（独立 3 轮练习中位）** | **5.6565** | **1856.28** | **4.4863** | **1883.18** | `evidence/ultimate_full3.json`（较 v3：TTFT −22.87%、Decode +63.52%） |
| **本版 v4.1（`run.sh` 重编译 3 轮中位）** | **5.6432** | **1860.64** | **4.4787** | **1881.89** | `evidence/smoke_verification.json`（退出码 `0`，重编译产物字节一致） |

注：同模型 8 轮 `ABBA BAAB` 配对测试同时驻留两套图池（批墙钟时间 `10.5907 s -> 1.4019 s`），显存与缓存占用高于独立运行，两套口径分开列示；官方 `BaselineRunner` 数据来自同一 BW 环境的早期独立基线运行，仅作数量级背景对照，主消融结论以同会话 `paired_ultimate.json` 与 `v3 -> v4.1` 对比为准。

### 4.2 图内单步算子耗时分解（`evidence/phase6_profile_v4.json`）

| 算子模块（28 层合计，除非注明 1 次） | `decode_b1` (us/step) | `decode_b10` (us/step) | 关键实现核函数 |
| :--- | ---: | ---: | :--- |
| MLP `Gate+Up+SiLU` | 1498.4 | 1599.6 | `gu_mmac_sw_only_k128_lb4_kernel` / `gu_mmac_lds_k128_lb4_kernel` |
| MLP `Down_proj` (`GSU=8`) | 902.0 | 1152.6 | `down_split8_lds_dbuf_kernel` / `down_split8_lds_k160_lb4_kernel` |
| 融合 `QKV + RoPE + Slot KV` | 467.5 | 554.7 | `fused_qkv_rope_kv2_m1batch_slot_kernel` |
| GQA2 解码注意力 (`SDPA`) | 402.2 | 512.7 | `sdpa_decode_h12_512t_prefetch_kernel` |
| 词表投影 `lm_head`（1 次） | 402.3 | 419.7 | `lm_head_lds_k128_lb3_kernel` |
| 注意力 `o_proj` (`GSU=4`) | 247.0 | 254.5 | `o_proj_split4_lds_k96_kernel` |
| 融合 `PostGSU + Add + RMSNorm`（56 次） | 340.6 | 339.1 | `postgsu_add_rmsnorm_exact_1536_kernel<8/4, 256>` |
| **HIP Graph 纯模型同步单步总耗时** | **3498.5** (`3.498 ms`) | **3836.3** (`3.836 ms`) | 短 Prefill `prefill_m10` 图同步单步为 `4.029 ms` |

### 4.3 负向消融与拒绝接入记录（探索与证伪）

- **`GSU=2` Split-K `gate_up`（`phase8c`）**：单步虽可再省约 `160 us`，但改变了 `K=1536` 维 FP32 累加树结合次序，在官方 `A` 集第 6 条第 109 步发生 1-ULP 翻转导致 `9/10 exact`，违反 `A` 集严格匹配红线，立即剔除。
- **FlashAttention 后端替换（`history/13deb1b_20261115/evidence/flash_gate.json`）**：全量开启仅 `7/10 exact`，仅 Prefill 开启仍因 1 条样本分叉为 `9/10 exact`，拒绝接入。
- **短 Prefill `M=33..64` 自定义 MLP 与 `FAST_PREFILL_O`**：在 `M > 32` 时 rocBLAS Tensile 分块矩阵核计算效率高于小宽自定义 LDS 核，故仅在 `M=2..32` 启用自定义 Prefill MLP，`M=33..64` 保留原 Tensile 路径；`fast_proj_96wg_kernel`（`FAST_PREFILL_O=0`）亦因收益不显著保持关闭。

## 5. 正确性与数值边界

- **官方练习策略全量三轮评测**（`evidence/ultimate_full3.json`）：调用未修改的官方 `eval.evaluate.run_once` 与 `final_status`（配合 `practice_policy.json` 阈值 `0.98`），三轮中每轮 `A_single` 与 `A_batch` 均为 `10/10 exact`（`exact_match_rate = 1.0`），长上下文 `C` 四条样本（8K–32K）三轮 `exact_match_rate` 与 `minimum_observed_position_match_rate` 均为 `1.0`，`kv_cache_oom = False`。
- **独立 `run.sh` 重编译三轮冒烟复验**（`evidence/team_submission_smoke.json`、`evidence/smoke_verification.json`）：在独立暂存目录实际执行 `bash run.sh --formal --policy "$CONTEST_CODE_DIR/config/practice_policy.json"`，进程退出码为 `0`，重编译产物与门禁测试动态库逐字节一致，另三轮 `A` 单/批各 `10/10 exact`、`C` 四条 `position_match_rate` 均为 `1.0`。
- **原生 HuggingFace `M=1` 序列自洽与对比分析**（`evidence/paired_ultimate.json`）：本版在 8 轮测试中单条与批量输出达成 `10/10` 完全一致且 4 轮自身确定性为 `4/4`；与同一内存模型完全未打补丁的原生 HuggingFace `Qwen2` `M=1`（`DynamicCache` + 未融合逐算子 `RMSNorm`/`RoPE`）256 步生成对比，整序列完全一致数为 `8/10`（平均逐位匹配率 `88.91%`，高于旧 `13deb1b` SIMT 对照的 `7/10` 与 `80.16%`）。
- **18 点真实 `lm_head` 非有限值注入与 UVA 规约边界验证**（`evidence/production_fault.json`）：通过 `model.lm_head.register_forward_hook` 在 `ExactPrefixGraph`、`PrefillGraphBank` 与 `ExactPrefixGraphPool`（`B=2`）注入 `NaN`/`Inf` 共 18 项，确认替换 `lm_head.forward` 后 Hook 正常生效且 UVA 直写路径在目标前向后立即抛出 `FloatingPointError`；另含 `+0/-0` 最小下标平局保持及单元素 `NaN`/`+Inf`/`-Inf` 检测。
- **512 组真实权重边界激活校验**（`evidence/ultimate_edge_gate.json`）：覆盖 `M=2,3,10,16,17,32,41,64` 短 Prefill（256 组）与 `B=1,2,4,5,8,10,15,16` 解码（256 组），同时核验独立算子、融合 `PostGSU+Add+RMSNorm` 与 `lm_head_lds_k128_lb3_kernel` 对原生 PyTorch `M=1` `F.linear` 的有限值逐位一致性与非有限掩码一致性。
- **合规与适用边界声明**：官方正式 `evaluation_policy.json` 中 `min_position_match_rate` 仍为 `null`（直接不带 `--policy` 执行 `run.sh --formal` 会按规范报错退出），上述 `PASS` 均为 `practice_policy.json`（`0.98`）练习策略自测通过，不等同正式赛事最终验收。算子与配置参数针对 `gfx936` / DTK 25.04 软硬件栈验证，不能外推为未测卡型或任意病态输入的形式化等价证明。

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

`evidence/` 目录保存当前版本哈希绑定的实测凭证（`ultimate_full3.json`、`paired_ultimate.json`、`production_fault.json`、`ultimate_edge_gate.json`、`team_submission_smoke.json`、`smoke_verification.json`、`negative_cli_checks.json`、`phase6_profile_v4.json`、`manifest.json`）；`evidence/history/` 归档 `70b0e6e`（v3）、`13deb1b` 与 `c384103` 历史参考，不充当当前版本验收凭据。
