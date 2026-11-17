# 第一题推理优化交付报告（20261118-v4.1，0-ULP 合并LDS矩阵核、融合归约归一化与UVA直写）

## 实现与接口

本提交加载评测器传入的 `Qwen2.5-1.5B-Instruct` 原始 FP16 权重（revision `989aa7980e4cf806f80c7fef2b1adb7bc71aa306`，权重 SHA256 `dd924a11b4c220f385b51ffa522daea7c9f3d850e31b162bb5661df483c6d3ee`）。默认 `QUANTIZATION=none`，不量化、不改权重、不截断输入、不套用对话模板；保持原分词器、贪心 `argmax`、`TOKEN_SEMANTICS=standard` 首 token 语义、遇到 EOS 追加后终止（否则跑满 256 步输出预算）。长上下文 `C`（8K–32K）保持 `PREFILL_CHUNK_SIZE=1024` 分块 `DynamicCache`、`SDPBackend.MATH` 注意力与每次前向 `require_finite_logits` 检查。源码中保留的 `W8A16Linear`（`candidate_support.py:445`，INT8 权重存储 + FP16 动态反量化）与 `gate_up_gemv_silu_single_dpp_kernel`（`smallwidth_qkv.hip:1751`，`DECODE_B1_DPP` 默认 `0`）默认未启用，不计入本版已启用收益。

在 `13deb1b` 及同日早些时候 `70b0e6e`（v3）基础上，当前 `submission/` 完成六项主干工程演进（所有符号均对应当前仓库实际行号）：

1. **2-Head 16-Slot 共享 KV 缓存、单图位置无关解码与 B=1..16 共享权重批解码**（`native_027.py:27` `ExactPrefixCache`、`native_027.py:94` `ExactPrefixGraph`、`native_027.py:440` `PrefillGraphBank`、`native_027.py:671` `ExactPrefixGraphPool`、`native_027.py:984` `_run_batched_wave`）：以原始 2 个 KV 头维护 `[28, 16, 2, 512, 128]` 槽位缓存，消除 `2->12` 头 `repeat6` 显存写放大；解码核在 GPU 侧读取 `d_positions` 与 `d_slots`，每通道物理解码图由 299 张收敛至 1 张；批量请求经 4 路并行 `PrefillGraphBank` 写入各自槽位后转入 `B=1..16` 共享权重批解码图池，遇到 EOS 时动态紧缩活跃槽位并切换至对应 `cur_b` 图，保持 `REPLAY_CHUNK=1` 无 EOS 后过冲步数。
2. **零溢出 4-Chunk 展开 XOR-Swizzle 64B 合并 LDS `v_mmac` 解码 MLP 核**（`smallwidth_qkv.hip:833` `gu_mmac_sw_only_k128_lb4_kernel`、`smallwidth_qkv.hip:934` `gu_mmac_lds_k128_lb4_kernel`、`smallwidth_qkv.hip:1152` `down_split8_lds_dbuf_kernel`、`smallwidth_qkv.hip:1238` `down_split8_lds_k160_lb4_kernel`、`smallwidth_qkv.hip:1966` `run_decode_mlp_full`）：替代 v3 中 `B=2..16` 耗时 4.33 ms 的 SIMT `gate_up` 向量核，采用 `__builtin_amdgcn_mmac_f32_16x16x16f16` 严格复刻官方 PyTorch `M=1` `F.linear` 的 `GSU=1` / `GSU=8` 累加次序；每外层循环连续发起 4 组 64B 非时态权重读取并以 `col ^ (row & 7)` 消除 LDS Bank 冲突，编译期确认全核 0 寄存器溢出。剖析（`evidence/phase6_profile_v4.json`）显示 28 层 `Gate+Up+SiLU` 在 `B=1` 耗时 `1498.4 us`（权重带宽约 `1028.7 GB/s`），在 `B=10` 耗时 `1599.6 us`（权重带宽约 `963.6 GB/s`）。
3. **短 Prefill（batch=1, M=2..32）全套 0-ULP 合并 LDS MLP 与注意力链路**（`smallwidth_qkv.hip:79` `unified_prefill_qkv_rope_kv2_slot_kernel`、`smallwidth_qkv.hip:254` `sdpa_causal_gqa2_prefill_slot_kernel`、`smallwidth_qkv.hip:1050` `prefill_gu_m32_lds_k64_kernel`、`smallwidth_qkv.hip:1319` `prefill_down_m32_lds_k160_kernel`、`smallwidth_qkv.hip:1801` `run_prefill_attn_full`、`smallwidth_qkv.hip:1866` `run_prefill_mlp_full`）：由 `candidate_support.py:264` `patched_sdpa_forward` 与 `candidate_support.py:329` `patched_decoder_forward` 分发；`M=2..16` 走 128 线程 4-chunk LDS 核，`M=17..32` 走 256 线程 4-wave 共享权重 LDS 核，按 `smallwidth_config.json` 中各宽度 `StaggerU`/`GSU` 参数与官方 PyTorch `F.linear` 逐位对齐；`M=33..64` 因实测 Tensile 更快而保留原 Tensile MLP 路径。
4. **解码 192-WG Split-4 `o_proj` 与跨算子融合 `PostGSU + Residual Add + Exact RMSNorm`**（`smallwidth_qkv.hip:450` `fused_qkv_rope_kv2_m1batch_slot_kernel`、`smallwidth_qkv.hip:573` `sdpa_decode_h12_512t_prefetch_kernel`、`smallwidth_qkv.hip:1413` `o_proj_split4_lds_k96_kernel`、`smallwidth_qkv.hip:1546` `postgsu_add_rmsnorm_exact_1536_kernel`、`smallwidth_qkv.hip:1920` `run_decode_attn_full`）：解码 `o_proj` 采用 192-block `GSU=4` 合并 LDS 核；并将注意力 `o_proj`（`S=4`）与 MLP `down_proj`（`S=8`）的 `PostGSU` FP32 分片归并、残差相加与下一层 `RMSNorm` 融合为单核（匹配 `kernels/rope_exact.hip:271` `add_rmsnorm_exact_1536_kernel` 的 `BW` 线程数与归约树），每步解码省去 56 次内核发射与 56 次全局内存往返，使每层解码算子数收敛至 6 个。
5. **零溢出 4-Chunk 合并 LDS `lm_head` 矩阵核**（`smallwidth_qkv.hip:1658` `lm_head_lds_k128_lb3_kernel`、`smallwidth_qkv.hip:2014` `run_lm_head_k128`、`candidate_support.py:564` `fast_lm_head_forward`）：针对 `M=1..16` 以 `__launch_bounds__(128, 3)` 零溢出实现 `[M, 1536] x [151936, 1536]^T`（4,748 个线程块），通过替换 `model.lm_head.forward` 保留 `nn.Module` 前向 Hook 机制；剖析显示 `B=1` 单步 `lm_head` 耗时 `402.3 us`（权重带宽约 `1160.2 GB/s`）。
6. **图内 H2D 拷入、UVA 锁页主机内存直写与单核 RoPE 查表**（`logits_reduce.hip:69` `stage1_vec4_batch`、`logits_reduce.hip:99` `stage2_batch`、`logits_reduce.hip:130` `run_logits_reduce_batch_uva`、`logits_reduce.hip:170` `run_logits_reduce_uva`、`native_027.py:155`、`native_027.py:848`、`kernels/rope_exact.hip:418` `gather_cos_sin_f16_kernel`、`candidate_support.py:538` `fast_rotary_forward`）：`PrefillGraphBank` 将 `H2D` 输入拷贝纳入 HIP Graph，`stage2_batch` 在完成词表 `argmax` 与全量 `isfinite` 归约后通过 UVA 直接写入锁页主机缓冲区 `host_step_result` / `h_batch_results`，省去独立 `D2H` 拷贝节点并以 `numpy` 零分配读取。

探索但拒绝启用的路径：`phase8c` 验证 `gate_up` 改用 `GSU=2` Split-K 时虽可将单步再降约 160 us，但在官方 `A` 集第 6 条第 109 步因 1-ULP 翻转降至 `9/10 exact`，已立即剔除；短 Prefill `fast_proj_96wg_kernel`（`FAST_PREFILL_O` 默认 `0`）、`M>32` 自定义 MLP 以及前期测试的 FlashAttention 替换均未启用。

## 环境与构建

实测环境为海光 DCU BW（`gfx936:sramecc+:xnack-`，80 CUs，64 GiB HBM2），DTK 25.04 / HIP `6.1.25065-67a0480ca`，Python 3.10.16，PyTorch `2.4.1+das.opt1.dtk2504`，Transformers 4.46.3。完整环境与模型文件指纹记录于 `evidence/ultimate_full3.json`。

`run.sh` 仅接受 `--formal` 与 `--policy <path>`，对 `--quick`、`--out`、`--prepare-reference` 及缺失参数值的 `--policy` 均以退出码 2 拒绝（`evidence/negative_cli_checks.json`）。`run.sh` 先执行 `kernels/build.sh` 与 `kernels/build_mlp.sh` 生成 `rope_exact.so` 与 `mlp_gemv.so`，初始化阶段再将 `logits_reduce.hip` 与 `smallwidth_qkv.hip` 按 `-O3 -std=c++17 -fno-fast-math -ffp-contract=off` 编译（`-Rpass-analysis=kernel-resource-usage` 验证 `smallwidth_qkv.hip` 全部 22 个内核实例 `VGPRs Spill = 0`、`SGPRs Spill = 0`）。全图池在请求计时外完成初始化，耗时约 70.76 s（`13deb1b` 对照初始化约 314.19 s）；图内纯模型同步单步剖析耗时为 `prefill_m10 = 4.029 ms`、`decode_b1 = 3.498 ms`、`decode_b10 = 3.836 ms`；长上下文 `C` 进程 PyTorch 峰值已分配显存中位数为 5916.64 MiB（不含底层运行时保留显存）。

## 正确性与数值边界

- **官方练习策略全量三轮评测**（`evidence/ultimate_full3.json`）：调用未修改的官方 `eval.evaluate.run_once` 与 `final_status`（配合 `practice_policy.json` 阈值 `0.98`），三轮中每轮 `A_single` 与 `A_batch` 均为 `10/10 exact`（`exact_match_rate = 1.0`），长上下文 `C` 四条样本（8K–32K）三轮 `exact_match_rate` 与 `minimum_observed_position_match_rate` 均为 `1.0`，`kv_cache_oom = False`。
- **独立 `run.sh` 重编译三轮冒烟复验**（`evidence/team_submission_smoke.json`、`evidence/smoke_verification.json`）：在独立暂存目录实际执行 `bash run.sh --formal --policy "$CONTEST_CODE_DIR/config/practice_policy.json"`，进程退出码为 `0`，重编译产物与门禁测试动态库逐字节一致，另三轮 `A` 单/批各 `10/10 exact`、`C` 四条 `position_match_rate` 均为 `1.0`。
- **原生 HuggingFace `M=1` 序列自洽与对比分析**（`evidence/paired_ultimate.json`）：本版在 8 轮测试中单条与批量输出达成 `10/10` 完全一致且 4 轮自身确定性为 `4/4`；与同一内存模型完全未打补丁的原生 HuggingFace `Qwen2` `M=1`（`DynamicCache` + 未融合逐算子 `RMSNorm`/`RoPE`）256 步生成对比，整序列完全一致数为 `8/10`（平均逐位匹配率 `88.91%`，高于旧 `13deb1b` SIMT 对照的 `7/10` 与 `80.16%`）。
- **18 点真实 `lm_head` 非有限值注入与 UVA 规约边界验证**（`evidence/production_fault.json`）：通过 `model.lm_head.register_forward_hook` 在 `ExactPrefixGraph`、`PrefillGraphBank` 与 `ExactPrefixGraphPool`（`B=2`）注入 `NaN`/`Inf` 共 18 项，确认替换 `lm_head.forward` 后 Hook 正常生效且 UVA 直写路径在目标前向后立即抛出 `FloatingPointError`；另含 `+0/-0` 最小下标平局保持及单元素 `NaN`/`+Inf`/`-Inf` 检测。
- **512 组真实权重边界激活校验**（`evidence/ultimate_edge_gate.json`）：覆盖 `M=2,3,10,16,17,32,41,64` 短 Prefill（256 组）与 `B=1,2,4,5,8,10,15,16` 解码（256 组），同时核验独立算子、融合 `PostGSU+Add+RMSNorm` 与 `lm_head_lds_k128_lb3_kernel` 对原生 PyTorch `M=1` `F.linear` 的有限值逐位一致性与非有限掩码一致性。
- **合规与适用边界声明**：官方正式 `evaluation_policy.json` 中 `min_position_match_rate` 仍为 `null`（直接不带 `--policy` 执行 `run.sh --formal` 会按规范报错退出），上述 `PASS` 均为 `practice_policy.json`（`0.98`）练习策略自测通过，不等同正式赛事最终验收。算子与配置参数针对 `gfx936` / DTK 25.04 软硬件栈验证，不能外推为未测卡型或任意病态输入的形式化等价证明。

## 性能与同场对照

独立完整三轮练习评测中位数（`evidence/ultimate_full3.json`）及相对同日早些时候 v3（`70b0e6e`，归档于 `evidence/history/70b0e6e_v3_20261118/ultimate_full3.json`）演进对比：
- **TTFT**：**5.6565 ms**（v3 为 7.3333 ms，再降 **22.87%**）
- **Prefill 吞吐**：**1856.28 tok/s**（v3 为 1431.82 tok/s，再升 **+29.64%**）
- **Decode 批吞吐**：**1883.18 tok/s**（v3 为 1151.67 tok/s，再升 **+63.52%**）
- **TPOT**：**4.4863 ms**（v3 为 4.5760 ms，再降 **1.96%**）

同一内存模型对象上交替运行未修改 `13deb1b` 对照（`control`）与本版（`candidate`）共 8 轮 `ABBA BAAB` 配对测试（`evidence/paired_ultimate.json`）；本版 4 轮单条与批量输出 10/10 一致且自身 4/4 完全确定（仅持久化序列哈希与长度）。每组 4 轮中位数对比如下：
- **TTFT**：10.9069 ms [10.8812, 10.9364] → **5.8248 ms** [5.8079, 5.8274]（下降 **46.60%**）
- **Prefill 吞吐**：962.70 → **1802.64 tok/s**（提升 **+87.25%**，1.872x）
- **TPOT**：7.5678 ms [7.5317, 7.5928] → **4.6461 ms** [4.6354, 4.6512]（下降 **38.61%**）
- **Decode 批吞吐**：241.72 → **1826.14 tok/s**（提升 **+655.48%**，**7.555x**；10 条批处理总墙钟时间 10.5907 s → **1.4019 s**）

独立 `run.sh` 入口重编译复测三轮中位数（`evidence/smoke_verification.json`）：TTFT **5.6432 ms**、Prefill **1860.64 tok/s**、Decode **1881.89 tok/s**、TPOT **4.4787 ms**。注：同模型配对测试同时驻留两套图池，显存与缓存占用高于独立运行，两套口径分开列示；超出图池容量（默认 `PREFIX_GRAPH_CAPACITY=512` 或 `M>64`）的请求回退至动态分块路径，短 Prefill 自定义 MLP 仅在 `M=2..32` 启用。

## 复现与凭证

```bash
export CONTEST_CODE_DIR=/组委会提供的完整评测工作目录/code
export MODEL_PATH=/组委会指定的模型目录/Qwen2.5-1.5B-Instruct
cd team_submission
bash run.sh --formal --policy "$CONTEST_CODE_DIR/config/practice_policy.json"
```

`evidence/` 目录保存当前版本哈希绑定的实测凭证（`ultimate_full3.json`、`paired_ultimate.json`、`production_fault.json`、`ultimate_edge_gate.json`、`team_submission_smoke.json`、`smoke_verification.json`、`negative_cli_checks.json`、`phase6_profile_v4.json`）；`evidence/history/` 归档 `70b0e6e`（v3）、`13deb1b` 与 `c384103` 历史参考，不充当当前版本验收凭据。
