# 第一题推理优化交付报告（20261114，队列冲突消除与精确融合）

## 方法与接口

依据《第一题_4》，加载评测器传入的 `Qwen/Qwen2.5-1.5B-Instruct`（revision `989aa7980e4cf806f80c7fef2b1adb7bc71aa306`）本地原始 FP16 权重，使用 `SDPA MATH`、原文 tokenizer 编码与纯 `argmax`。首 token 来自 Prefill 末位；遇到 EOS 后终止生成，否则执行规定的 256 输出预算。默认 `QUANTIZATION=none`（不量化、不改权重）；源码中保留的 `W8A16Linear`（`QUANTIZATION=int8`/`w8a16`）仅作备用钩子，启用时为 INT8 存储并在前向前反量化为 FP16 矩阵乘，默认路径不激活。

在保留 `fdc8638` 验证过的单 token `gate_up_gemv_silu`（`mlp_gemv_probe.hip`）、Packed QKV 权重布局与 Decode `run_logits_reduce`（`logits_reduce.hip`）的基础上，本版本新增四项保持数值语义的设计：

1. **硬件 AQL 队列碰撞消除与波次均衡调度**（`native_027.py`）：
   - 原 `ExactPrefixGraphPool` 在每个通道工作线程内部交错申请 `lane_stream` 与临时 `side` 流，触发 `GPU_MAX_HW_QUEUES=4` 硬件队列混叠，导致 `(Lane 0, Lane 2)` 与 `(Lane 1, Lane 3)` 并发串行化（`13.0s` vs `14.3s` 双峰抖动）。
   - `ExactPrefixGraphPool.__init__` 现连续预分配 `pre_streams`，`ExactPrefixGraph.capture` 与 `PrefillGraphBank.capture` 直接复用非默认当前通道流；批调度在 `ExactPrefixGraphPool.generate_encoded` 与 `_next_work` 中采用按 `pos % active` 轮转的每通道 `deque` 与加锁尾部窃取。
2. **图内固定内存 D2H 拷贝与 Prefill 路径统一**（`native_027.py`）：
   - `ExactPrefixGraph._step` 及 `ExactPrefixGraph`/`PrefillGraphBank.generate_encoded` 在 CUDAGraph 内直接捕获 `host_step_result.copy_(step_results[pos], non_blocking=True)`，仍严格维持 `REPLAY_CHUNK=1` 逐帧同步检查 `finite` 并立即在下一轮前向之前拦截非有限 logits，无 EOS 后 Decode 过冲。
   - 统一将 `logits_reduce.hip`（`position_mode=1`）接入 `PrefillGraphBank._step` 与 `ExactPrefixGraph` eager prefill 尾部，单次 D2H 传回 `(first_tok, prefill_fin)`，并缓存 `PrefillGraphBank.host_np[width]` 避免重复 Host/Device 临时张量分配。
3. **Decode 单 token Q/K RoPE + KV Cache Repeat6 写回融合**（`rope_exact.hip`、`rope_exact.py`、`native_027.py`、`candidate_support.py`）：
   - `rope_kv_update_repeat6_f16_kernel`（对外 `rope_kv_update_repeat6_f16`）按原 `apply_rope` 与 `update_kv_cache12` 的相同 FP16 运算顺序计算 Q/K 旋转编码并写入 `out_q` 及 StaticCache `repeat=6` 展开后的 KV 存储区。默认开关 `FUSED_ROPE_KV=1`，`patched_sdpa_forward` 在 `bsz == 1, q_len == 1` 调用 `ExactPrefixCache.update_from_qkv`。
4. **跨层 Post-MLP `Add + Next RMSNorm` 融合**（`candidate_support.py`、`rope_exact.hip`）：
   - `prepare_model` 为 `model.model.layers[0..27]` 配置 `_next_layernorm`（末层连接 `model.model.norm`）与线程局部 `_cross_norm_tls`；默认开关 `FUSED_CROSS_NORM=1` 下，`patched_decoder_forward` 调用 `operator.forward_add_rmsnorm(next_norm, residual, hidden_states)`（底层 `add_rmsnorm_exact_1536_f16`）将残差相加与下一层 `input_layernorm` 合并执行，`patched_rmsnorm` 经 `weakref`、形状与连续性校验后复用缓存输出。

## 环境与构建

实测设备为海光 `BW` DCU（`gfx936:sramecc+:xnack-`，显存 `68702699520 B`），Linux `5.10.134-17.1.3.sga8.x86_64`，DTK `25.04`，HIP `6.1.25065`，Python `3.10.16`，PyTorch `2.4.1`，Transformers `4.46.3`，tokenizers `0.20.3`。模型权重 SHA256 与官方下载校验一致，详细指纹记录于 `evidence/exact_fusion_full3.json`。

`run.sh` 仅接受 `--formal` 与 `--policy <路径>` 参数，自动拒绝 `--quick`、`--out` 等越权开关（实测退出码 `2`），执行 `submission/kernels/build.sh` 与 `submission/kernels/build_mlp.sh`（使用 `-O3 -fno-fast-math -ffp-contract=off --offload-arch=gfx936:sramecc+:xnack-`）构建 `rope_exact.so` 与 `mlp_gemv.so` 后调用外部受保护官方评测目录。`logits_reduce.hip` 在 `candidate_support.construct` 中于图捕获前按同编译参数编译至临时目录。`submission/candidate_support.py` 在初始化阶段校验 `FROZEN_SHA` 与 `rope_exact.build.json` / `mlp_gemv.build.json` 的源码与动态库 SHA256。

模型加载与四通道图池捕获在请求计时外完成（`exact_fusion_full3.json` 记录 `initialization_s = 306.66 s`）；`C` 进程 PyTorch 峰值已分配显存中位数为 `5797.78 MiB`（不含全部外部运行时分配）。

## 正确性与边界验证

- **单元测试与 0-ULP 对照**：独立测试显示 `rope_kv_update_repeat6_f16` 在 `past_len=0,1,17,63` 下与拆分手写路径 `0-ULP` 逐位一致；真实 `Qwen2.5-1.5B-Instruct` 前向（`width=1,17,64`，含 Cross-Norm 与 Fused RoPE-KV）logits 与 KV Cache `0-ULP` 逐位一致；固定单步 `ABBA BAAB` 8 轮对比 `step_results` 与图内拷贝 `host_step_result` 均逐位一致。
- **对抗性非有限 logits 注入**（`evidence/production_fault.json`）：通过测试专用 `lm_head` forward hook 分别在 `prefill (target=1)`、`first_decode (target=2)`、`third_decode (target=4)` 注入 `NaN` 与 `Inf`，`ExactPrefixGraph`（6/6 用例）与 `PrefillGraphBank`（6/6 用例）共 12 项注入全部在下一轮前向之前抛出 `FloatingPointError`（`observed_forwards == target_forward`）。
- **三轮 `practice_policy.json` 全量门禁**（`evidence/exact_fusion_full3.json`）：调用未修改的官方 `eval.evaluate.run_once` 与 `final_status`（`formal=True`，配合练习策略 `min_position_match_rate = 0.98`）。三轮全部 `PASS`，每轮 `A` 单条 `10/10 exact`、`A` 批量 `10/10 exact`、`C` 长上下文 4/4 位置匹配率均 `1.0`、`kv_cache_oom = False`。注：**官方 `config/evaluation_policy.json` 仍为 `null`，上述结果为练习策略下自测通过，不替代正式赛阈值验收，亦不保证任意未测输入均无浮点边界差异**（历史 `mlp_gemv_probe.hip` 相对更早期纯 PyTorch 基线存在已知 B 序列分叉，详见 `evidence/history/history_mlp_paired_b_20261111.json`）。

## 性能与配对对照

### 独立三轮练习全量实测（`evidence/exact_fusion_full3.json`）

- `decode_tokens_per_sec`：`242.4774 / 242.4557 / 242.5394`，中位数 **242.48 tok/s**
- `tpot_ms`：`7.4181 / 7.4578 / 7.5081`，中位数 **7.4578 ms**
- `ttft_ms`：`11.1488 / 11.1324 / 11.2549`，中位数 **11.1488 ms**
- `prefill_tokens_per_sec`：`941.8080 / 943.1891 / 932.9298`，中位数 **941.81 tok/s**
- 补充 6 轮连续 `B_batch`（`evidence/verify_candidate_b_batch.json`）：耗时稳定在 `10.5298s ~ 10.5729s`（吞吐 `242.13 ~ 243.12 tok/s`，中位数 `242.81 tok/s`），未出现 `fdc8638` 的 `14.24s` 队列序列化长尾。

### 同模型 8 轮 `ABBA BAAB` 配对对照（候选 vs `fdc8638`，`evidence/paired_exact_fusion.json`）

在同一已加载模型与相同权重上，先后捕获候选 4 通道图池与 `fdc8638` 对照 4 通道图池，按 `ABBA BAAB` 交替执行 8 轮完整 256 预算 `B` 单条与批量请求。全部 8 轮在内存中逐 token 比对完全一致（`seq_matches_first_control = True`、`batch_matches_first_control = True`、`seq_matches_batch = True`），四轮中位数如下：

- `decode_tokens_per_sec`：对照 **178.75 tok/s**（`178.63..196.77`） vs 候选 **241.21 tok/s**（`241.10..241.30`），提升 **+34.94%**
- `batch_wall_s`：对照 **14.3214s**（`13.0101..14.3313`） vs 候选 **10.6132s**（`10.6093..10.6180`），下降 **-25.89%**
- `tpot_ms`：对照 **7.9895 ms**（`7.9536..8.0989`） vs 候选 **7.6661 ms**（`7.6225..7.7057`），下降 **-4.05%**
- `ttft_ms`：对照 **11.5099 ms**（`11.4715..11.6443`） vs 候选 **11.3395 ms**（`11.2955..11.3927`），下降 **-1.48%**
- `prefill_tokens_per_sec`：对照 **912.26 tok/s** vs 候选 **925.98 tok/s**，提升 **+1.50%**

## 凭证与复现

`evidence/` 保存 `exact_fusion_full3.json`、`paired_exact_fusion.json`、`production_fault.json`、`verify_candidate_b_batch.json`、`diag_batch_jitter.json`、`team_submission_smoke.json`、`logits_reduce_probe.json`、`subnormal_probe.json`、`test-source-manifest.json`、`verification.json`、`package_validation.json`、`manifest.json` 及 `evidence/history/`。

实测主文件 SHA256：
- `submission/native_027.py`: `bf99db331cf8f828651d0d19479c057affdf66b85edc4df125938470513eb6ae`
- `submission/candidate_support.py`: `96a454de6cd43615b600b3f2ae8b56f1d08b4c7b51e8c735d11fbf188cc07669`
- `submission/rope_exact.py`: `94205caaf40f54ab93f6fe11eaa2520f7bfcfb40ff256bf3a00d443e67ddc7f2`
- `submission/rope_exact.hip` / `kernels/rope_exact.hip`: `74d56830512517f66cab4891a0c5bdcfe26e2f8a6261a0f9a7c5e6789d0b9f77`
- `submission/rope_exact.so`: `42d720225ab49285c17a3a6274fa99e127bd003f66cc584dfaa93fb85bb771f1`
- `submission/logits_reduce.hip`: `11be3e992b1d05ef5e47e2645d37b69b06d33edce66627f92c3600189e66f814`
- `submission/mlp_gemv_probe.hip`: `6a4e633186282a6f9c7658ebea5dfeeeddcea57129d919a82baaa935a5367403`

```bash
export CONTEST_CODE_DIR=/组委会提供的完整评测工作目录/code
export MODEL_PATH=/组委会指定的模型目录/Qwen2.5-1.5B-Instruct
cd team_submission
bash run.sh --formal --policy "$CONTEST_CODE_DIR/config/practice_policy.json"
```

已通过 `run.sh --formal --policy "$CONTEST_CODE_DIR/config/practice_policy.json"` 端到端复测（`evidence/team_submission_smoke.json`，SHA256 `6bb2816718cd569e5bdcfb5f7ba8178e5b54186b90af796004e2ac7e825eb3cb`）：`run.sh` 重新编译生成的 `rope_exact.so` / `mlp_gemv.so` 及 `.build.json` 哈希与预编译库完全一致；完整 3 轮 `status=PASS`（每轮 `A` 单/批量 `10/10 exact`、`C` 匹配率 `1.0`、`kv_cache_oom=False`），中位数：`decode_tokens_per_sec = 242.54 tok/s`、`tpot_ms = 7.4549 ms`、`ttft_ms = 11.2406 ms`、`prefill_tokens_per_sec = 934.11 tok/s`、`c_process_peak_allocated_mb = 5797.78 MiB`。

正式阈值下发后，由组委会使用正式 `evaluation_policy.json` 复测。无 `--policy` 时使用官方默认正式规则（`null` 将拒绝运行，不应自行改阈值或生成参考）。
