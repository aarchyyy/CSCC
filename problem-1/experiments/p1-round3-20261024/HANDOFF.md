# P1 Round 3 状态交接文档 (HANDOFF)

## 1. 状态快照
- 实验目录：`problem-1/experiments/p1-round3-20261024/`
- 代码改动：
  - `candidate/rope_exact.hip`: 添加 `add_rmsnorm_exact_1536_f16` 与跨步 `kv_update_repeat6_f16`；
  - `candidate/rope_exact.py`: 适配 12-argument strided kv_update，绑定 `add_rmsnorm_exact_1536_f16`，更新 `forward_mlp` 适配 `_packed_gate_up`；
  - `candidate/native_027.py`: `ExactPrefixCache` 预分配 12 头并调用 strided update，`generate_encoded` 采用 `CHUNK = 16` 批量 Replay；
  - `candidate/candidate_support.py`: `FROZEN_SHA` 更新为 `1534289f1afd20b762f3cfd8f992ad083ccf97f28c3382382e753a5924cd3059`，安装 DecoderLayer Fused Add-Norm 补丁、RoPE 预计算查表补丁、权重 0 显存打包；
  - `run_eval.sh`: 目标路径指向 `/root/private_data/p1-round3-20261024`，集成自动构建。

## 2. 评测结果与实测收益
- 门禁状态：44/44 PASS (`ADAPTED_ALL_CORRECTNESS_GATES_PASS`), 10/10 tokens 100% matched
- TTFT: 35.30 ms (提速 10.3% vs 交付基准 38.94 ms, 提速 50.7% vs 开源基线 53.20 ms)
- TPOT: 22.05 ms (提速 25.9% vs 交付基准 27.77 ms, 提速 182.9% vs 开源基线 62.38 ms)
- Decode 吞吐: 57.02 tokens/s (提升 +11.0% vs 交付基准 51.36 tok/s, 3.56x vs 开源基线 16.03 tok/s)
- 产物归档：`results/matched_summary.json`

## 3. 远端存储同步路径
本地 `problem-1/experiments/p1-round3-20261024/` -> 远端 `wh-login02:/work/home/scnuz0kitg/p1-round3-20261024/`
映射到容器内部 `/root/private_data/p1-round3-20261024/`。
