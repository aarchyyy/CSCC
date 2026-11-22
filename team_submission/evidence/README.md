# 第一题交付凭证索引（20261122-v4.2）

- `cross_thread_and_portability_gate.json`：CPU 槽位隔离（`[0, 1]`）、审计原版 `p1_thread_gpu.py`（`[4,4,4]`）、7 组真 Qwen 跨线程/`FAST_BATCH_DECODE=0`/`width>64`/`W=10->batch=6` 矩阵、合规环境变量拦截与 `run.sh` 净化、`gfx906`/`gfx926`/`gfx928` 交叉编译、非 `gfx936` 模拟降级（数据集 A 单/批 `10/10`）、直接入口自动 JIT、`FUSED_QKV=0` 短预填充安全回退（默认与显式图）及多实例全局补丁引用计数/幂等关闭 7 项验证。
- `ultimate_full3.json`：当前 `submission/` 源码与动态库哈希绑定的官方 `run_once` 三轮练习评测结果（`practice_policy.json=0.98`）。
- `paired_ultimate.json`：同一内存模型对象上 `13deb1b` 对照与当前版本的 8 轮 `ABBA BAAB` 配对测试及与未打补丁 HF `M=1` 的 B 集对比记录。
- `production_fault.json`：固定步 20 次重放一致性、UVA `logits_reduce` 向量化边界及 18 项真实 GPU 图捕获 `lm_head` `NaN`/`Inf` 停机测试。
- `ultimate_edge_gate.json`：512 组（256 Prefill + 256 Decode）真实权重多幅值边界激活逐位与非有限掩码检查。
- `team_submission_smoke.json` / `team_submission_smoke.log` / `smoke_verification.json`：独立暂存目录实际执行 `run.sh` 重编译后的三轮完整评测输出、日志与退出码（`0`）校验。
- `negative_cli_checks.json`：`run.sh` 对非法参数（`--quick`、`--out`、`--prepare-reference`、缺失参数 `--policy`）、正式 `null` 策略及污染环境变量净化的 6 项校验。
- `phase6_profile_v4.json` 及 `phase0..phase4`：算子剖析与基础分阶段验证数据。
- `history/da1a345_v41_20261118/`、`history/70b0e6e_v3_20261118/` 与 `history/13deb1b_20261115/`：前期迭代历史归档，仅供演进溯源，不作为当前版本验收凭据。
