# 第一题推理优化交付报告（20261118，双头槽位KV、单图解码与共享权重批解码）

## 实现与接口

本提交加载评测器传入的 `Qwen2.5-1.5B-Instruct` 原始 FP16 权重（revision `989aa7980e4cf806f80c7fef2b1adb7bc71aa306`，权重 SHA256 `dd924a11b4c220f385b51ffa522daea7c9f3d850e31b162bb5661df483c6d3ee`）。默认 `QUANTIZATION=none`，不量化、不改权重、不截断输入、不套用对话模板；保持原分词器、贪心 `argmax`、`TOKEN_SEMANTICS=standard` 首 token 语义、遇到 EOS 追加后终止（否则跑满 256 步输出预算）。长上下文 `C`（8K–32K）保持 `PREFILL_CHUNK_SIZE=1024` 分块 `DynamicCache`、`SDPBackend.MATH` 注意力与每次前向 `require_finite_logits` 检查。源码中保留的 `W8A16Linear`（INT8 权重存储 + FP16 动态反量化）默认未启用，不作为本版已启用收益。

在前期 `13deb1b`（4 通道图池、图内异步拷回、融合残差 `add_rmsnorm_exact_1536_kernel` 与词表规约）基础上，本版在 `submission/` 中完成五项主干工程演进（具体行号对应当前提交源码）：

1. **2-Head 16-Slot 共享 KV 缓存与位置无关单图解码**（`native_027.py:27` `ExactPrefixCache`、`native_027.py:94` `ExactPrefixGraph`）：消除原先 `2->12` 头 `repeat6` 显存广播膨胀，按原始 2 个 KV 头存储 `[28, 16, 2, 512, 128]` 槽位化缓存；解码核在 GPU 侧直接读取 `d_positions` 与 `d_slots`，将每条解码通道的物理捕获图数从 299 张收敛为 1 张（`physical_graphs=1`），并在调用线程增加零跨线程调度的 `caller_lane`。
2. **初始短 Prefill（batch=1, M=2..64）单核 QKV+RoPE+KV2 与因果 GQA2 注意力**（`smallwidth_qkv.hip:79` `unified_prefill_qkv_rope_kv2_slot_kernel`、`smallwidth_qkv.hip:254` `sdpa_causal_gqa2_prefill_slot_kernel`、`smallwidth_qkv.hip:1152` `run_prefill_attn_full`）：由 `candidate_support.py:255` `patched_sdpa_forward`（绑定 `Qwen2SdpaAttention.forward`）实际分发，严格对齐 `smallwidth_config.json` 中 `GSU`/`StaggerU` 累加次序与 `SDPBackend.MATH` 预缩放公式，直接写入 2 头槽位缓存并完成因果注意力，随后调用原 `o_proj`。
3. **B=1..16 共享权重批量解码与 EOS 动态槽位紧缩**（`native_027.py:584` `ExactPrefixGraphPool`、`native_027.py:874` `_run_batched_wave`）：批量请求先经 4 通道并行 `PrefillGraphBank` 写入各自 KV 槽位，随后转入共享权重的 `B=1..16` 批量解码图池，每步仅读取一次 3.09 GB 模型权重；当部分请求提前命中 EOS 时，自动紧缩活跃槽位映射 `d_batch_meta` 并切换至更小 `cur_b` 捕获图，保持 `REPLAY_CHUNK=1` 无 EOS 后过冲步数。
4. **解码注意力与 MLP 全 CU 算子升级**（`smallwidth_qkv.hip:450` `fused_qkv_rope_kv2_m1batch_slot_kernel`、`smallwidth_qkv.hip:573` `sdpa_decode_h12_512t_prefetch_kernel`、`smallwidth_qkv.hip:734` `mmac_m1_fast_kernel`、`smallwidth_qkv.hip:827` `down_split8_lds_coalesced_kernel`、`smallwidth_qkv.hip:896` `splitk_part_2tile_sharex_kernel`、`smallwidth_qkv.hip:972` `postgsu_reduce_vec4_kernel`、`smallwidth_qkv.hip:999` `gate_up_gemv_silu_single_dpp_kernel`、`smallwidth_qkv.hip:1047` `gate_up_gemv_silu_batch_dpp_kernel`）：解码注意力按 `dim3(12, bsz)` 512 线程展开并做 PV 双缓冲预取；`gate_up` 采用 `row_shl` DPP（`0x101..0x108`）+ `ds_swizzle`（`0x401f`）精确复刻原 `__shfl_down` 归约树并配合非时态权重读取与 4 路批展开；`down_proj` 采用 384-block `GSU=8` Split-K（`bsz<=4` 走 64B 合并 LDS 路径，`bsz>=5` 走双 tile 共享激活双缓冲路径）加确定性 `postgsu_reduce_vec4_kernel` 归并；`seq_len=1` 解码时锁定 `rmsnorm_decode_1536_f16` / `add_rmsnorm_decode_1536_f16` 使用 `BW=256`，保证 `B=1..16` 与 `M=1` 单条解码逐位一致。
5. **向量化归约、单核 RoPE 查表与批量词表规约**（`kernels/rope_exact.hip:90` `rmsnorm_exact_1536_kernel`、`kernels/rope_exact.hip:186` `silu_mul_vec4_f16_kernel`、`kernels/rope_exact.hip:271` `add_rmsnorm_exact_1536_kernel`、`kernels/rope_exact.hip:418` `gather_cos_sin_f16_kernel`、`candidate_support.py:492` `fast_rotary_forward`、`logits_reduce.hip:69` `stage1_vec4_batch`）：`RMSNorm`/`AddRMSNorm` 缓存首遍 `uint2` 数据驻留寄存器消除二遍全局重读；`rotary_emb` 在初始化阶段预计算 `[33792, 128]` 精确 FP16 表，前向以单核 `rope_gather_cos_sin_f16` 替代原 8 个逐元素/矩阵乘算子；`run_logits_reduce_batch` 支持 `B=1..16` `uint2` 4 元素向量化首级归约并同步完成逐样本 `isfinite` 校验。

探索但拒绝默认启用的路径：短 Prefill 拼接 `_packed_gate_up` 线性层在 `M=2,16,33` 因 `StaggerU` 起始分块差异存在 2–8 ULP 偏差，自定义 `parallel_gate_up_silu_kernel`（`FAST_PREFILL_MLP` 默认 `0`）与 `fast_proj_96wg_kernel`（`FAST_PREFILL_O` 默认 `0`）在 28 层冷 HBM 下慢于 Tensile 原路径，故短 Prefill 的 `o_proj` 与 `MLP` 保持 Tensile 独立线性层加 `silu_mul_vec4_f16_kernel`；前期验证的 FlashAttention 替换（全替换 A 为 7/10 exact、仅短 Prefill 替换 A 为 9/10 exact）继续拒绝启用。

## 环境与构建

实测环境为海光 DCU BW（`gfx936:sramecc+:xnack-`，80 CUs，64 GiB HBM2），DTK 25.04 / HIP `6.1.25065-67a0480ca`，Python 3.10.16，PyTorch `2.4.1+das.opt1.dtk2504`，Transformers 4.46.3。完整环境与模型文件指纹记录于 `evidence/ultimate_full3.json`。

`run.sh` 仅接受 `--formal` 与 `--policy <path>`，对 `--quick`、`--out`、`--prepare-reference` 及缺失参数值的 `--policy` 均以退出码 2 拒绝（详见 `evidence/negative_cli_checks.json`）。`run.sh` 先执行 `kernels/build.sh` 与 `kernels/build_mlp.sh` 生成 `rope_exact.so` 与 `mlp_gemv.so`，初始化阶段再将 `logits_reduce.hip` 与 `smallwidth_qkv.hip` 按 `-O3 -std=c++17 -fno-fast-math -ffp-contract=off` 编译至进程临时目录。全图池（512 容量位置无关单图、4 路 Prefill 图库及 `B=1..16` 批量解码图池，共 341 张物理图）在请求计时外完成初始化，耗时约 71.11 s（`13deb1b` 对照初始化约 313.29 s）；长上下文 `C` 进程 PyTorch 峰值已分配显存中位数为 5905.39 MiB（不含全部底层运行时保留显存）。

## 正确性与数值边界

- **官方练习策略全量三轮评测**（`evidence/ultimate_full3.json`）：调用未修改的官方 `eval.evaluate.run_once` 与 `final_status`（配合 `practice_policy.json` 阈值 `0.98`），三轮中每轮 `A_single` 与 `A_batch` 均为 `10/10 exact`（`exact_match_rate = 1.0`），长上下文 `C` 四条样本（8K–32K）三轮 `exact_match_rate` 与 `minimum_observed_position_match_rate` 均为 `1.0`，`kv_cache_oom = False`。
- **独立 `run.sh` 重编译三轮冒烟复验**（`evidence/team_submission_smoke.json`、`evidence/smoke_verification.json`）：在独立暂存目录实际执行 `bash run.sh --formal --policy "$CONTEST_CODE_DIR/config/practice_policy.json"`，进程退出码为 `0`，重编译产物与门禁测试动态库逐字节一致，另三轮 `A` 单/批各 `10/10 exact`、`C` 四条 `position_match_rate` 均为 `1.0`。
- **18 点真实 `lm_head` 非有限值注入与规约边界验证**（`evidence/production_fault.json`）：覆盖 `ExactPrefixGraph`、`PrefillGraphBank` 与 `ExactPrefixGraphPool`（`B=2` 共享权重批量解码）在 Prefill、首步解码与第 3 步解码的 `NaN`/`Inf` 注入共 18 项，均在目标前向后立即抛出 `FloatingPointError` 且未多跑后续步；另含 `+0/-0` 最小下标平局保持与尾部单元素 `NaN`/`-Inf` 检测。
- **512 组真实权重边界激活校验**（`evidence/ultimate_edge_gate.json`）：覆盖 `M=2,3,10,16,17,32,41,64` 短 Prefill（256 组）与 `B=1,2,4,5,8,10,15,16` 解码（256 组），测试正零、负零、非规格化数、极小值、常规分布、大值交替、近溢出与最大有限值，所有有限输出与参考实现逐位一致，非有限掩码类别与位置一致（不含官方评测输入）。
- **合规与适用边界声明**：官方正式 `evaluation_policy.json` 中 `min_position_match_rate` 仍为 `null`（直接不带 `--policy` 执行 `run.sh --formal` 会按规范报错退出），上述 `PASS` 均为 `practice_policy.json`（`0.98`）练习策略自测通过，不等同正式赛事最终验收。单/批解码继承 `mlp_gemv` 的 FP32 `fmaf` 归约定义，在公开 `A`/`C` 上 `10/10`、`4/4` 匹配且相对 `13deb1b` 在 `B` 上 0 新增分叉，但该数值结论仅代表当前 `gfx936` / DTK 25.04 软硬件栈与已测分布，不能外推为任意未测卡型或任意极端病态输入的形式化等价证明。

## 性能与同场对照

独立完整三轮练习评测中位数（`evidence/ultimate_full3.json`）：
- **TTFT**：7.3333 ms
- **Prefill 吞吐**：1431.82 tok/s
- **Decode 批吞吐**：1151.67 tok/s
- **TPOT**：4.5760 ms

同一内存模型对象上交替运行未修改 `13deb1b` 对照（`control`）与本版（`candidate`）共 8 轮 `ABBA BAAB` 配对测试（`evidence/paired_ultimate.json`）；10 条 `B` 样本单条与批量完整 256 步生成序列在内存中逐 token 比对，8 轮全部一致（`output_identity_passed = True`，仅持久化哈希与长度）。每组 4 轮中位数对比如下：
- **TTFT**：10.9303 ms [10.9044, 11.0359] → **7.4877 ms** [7.4660, 7.5026]（下降 **31.50%**）
- **Prefill 吞吐**：960.63 → **1402.31 tok/s**（提升 **+45.98%**，1.460x）
- **TPOT**：7.5427 ms [7.4983, 7.5809] → **4.7123 ms** [4.7089, 4.7347]（下降 **37.53%**）
- **Decode 批吞吐**：241.66 → **1127.85 tok/s**（提升 **+366.71%**，**4.667x**；10 条批处理总墙钟时间 10.5934 s → **2.2698 s**）

独立 `run.sh` 入口重编译复测三轮中位数（`evidence/smoke_verification.json`）：TTFT **7.3367 ms**、Prefill **1431.16 tok/s**、Decode **1151.72 tok/s**、TPOT **4.5416 ms**。注：同模型配对测试因同时驻留 `13deb1b` 的 1,452 张图池与本版图池，L2/显存占用高于独立运行，两套口径分开报告、不混用；超出图池容量（默认 `PREFIX_GRAPH_CAPACITY=512` 或 `M>64`）的请求按原动态分块路径执行，不承诺对所有长输入均有同等加速幅度。

## 复现与凭证

```bash
export CONTEST_CODE_DIR=/组委会提供的完整评测工作目录/code
export MODEL_PATH=/组委会指定的模型目录/Qwen2.5-1.5B-Instruct
cd team_submission
bash run.sh --formal --policy "$CONTEST_CODE_DIR/config/practice_policy.json"
```

`evidence/` 目录保存本版全部绑定哈希的实测凭证（`ultimate_full3.json`、`paired_ultimate.json`、`production_fault.json`、`ultimate_edge_gate.json`、`team_submission_smoke.json`、`smoke_verification.json`、`negative_cli_checks.json` 及阶段性探针记录）；`evidence/history/13deb1b_20261115/` 归档上一版及更早 `c384103` 历史参考，不充当本版验收依据。
