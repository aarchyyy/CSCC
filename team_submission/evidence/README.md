# 第一题交付凭证索引（20261118）

- `ultimate_full3.json`：当前 `submission/` 源码与动态库哈希绑定的官方 `run_once` 三轮练习评测结果（`practice_policy.json=0.98`）。
- `paired_ultimate.json`：同一内存模型对象上 `13deb1b` 对照与当前版本的 8 轮 `ABBA BAAB` 配对测试及 B 序列哈希比对。
- `production_fault.json`：固定步 20 次重放一致性、`logits_reduce` 向量化边界及 18 项真实 GPU 图捕获 `lm_head` `NaN`/`Inf` 停机测试。
- `ultimate_edge_gate.json`：512 组（256 Prefill + 256 Decode）真实权重多幅值边界激活逐位与非有限掩码检查。
- `team_submission_smoke.json` / `team_submission_smoke.log` / `smoke_verification.json`：独立暂存目录实际执行 `run.sh` 重编译后的三轮完整评测输出、日志与退出码（`0`）校验。
- `negative_cli_checks.json`：`run.sh` 对非法参数（`--quick`、`--out`、`--prepare-reference`、缺失参数 `--policy`）及正式 `null` 策略的拒绝退出校验。
- `phase0_profile.json` .. `phase6_profile_v3.json`：Tensile 选核探针、组件 0-ULP 验证及全模型内核耗时剖析数据。
- `history/13deb1b_20261115/`：上一版（`13deb1b`）及 `c384103` 历史归档证据，仅供演进溯源，不作为当前版本验收凭据。
