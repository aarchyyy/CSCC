# 第一题交付凭证与独立结果数据索引（20261122-v4.2）

- **硬件与环境**：海光 DCU BW（`gfx936:sramecc+:xnack-`），DTK 25.04 / HIP `6.1.25065`，PyTorch `2.4.1`，Transformers `4.46.3`。
- **结构与口径说明**：本 `evidence/` 目录集中存放当前 `../submission/` 源码（对应原始交付 `11430e4`）的独立结果数据汇总表、**13 份终版 BW 实测 JSON/log**、`manifest.json` 文件哈希清单，以及 `history_refs/` 中 4 份报告引用的历史演进与消融 JSON。
- **核心口径提醒**：
  1. 所有通过结论均基于 `practice_policy.json = 0.98`（`policy_sha256` 见 `ultimate_full3.json`）；官方 `evaluation_policy.json` 仍为 `null`，正式结果以组委会复测为准；
  2. `phase6_profile_v4.json` 分算子耗时为 `torch.profiler` Eager 3 步剖析均值，等效带宽按权重字节/耗时折算；独立固定 `pos=128` 模型图稳态 `4.450 ms` 测量独立 `runner.model(...)` 前向图，端到端 `TPOT = 4.4487 ms` 与其处于同一量级，且生产步仍在 UVA 写回后执行轻同步判定 `finite`/`EOS`；
  3. `paired_ultimate.json` 内部保留 `same_model_paired_candidate_v4_1_vs_13deb1b_control` 字符串标识，其 `binding.sources` 已逐字节绑定 `11430e4` 当前源码；非 `gfx936` 仅完成交叉编译与模拟降级验证。

## 文件与 SHA256 清单

- `evidence/results_summary.csv`（UTF-8-SIG 全维度数据汇总表，原 `P1_实验结果汇总.csv`）: `cad4dd59cd0faea668522c56ac5034d82588d70b19938c251cb45f243e88f494`
- `evidence/manifest.json`（覆盖当前 `problems/p1-qwen-inference/` 规范化归档文件的动态校验清单）

### 13 份终版实测 JSON/log（与 BW 实测逐字节一致）
- `evidence/ultimate_full3.json`: `67c8ae69c959cf62c32d1a6e3fab5a153da4123900ecf009d20b666ff5e362a7`
- `evidence/paired_ultimate.json`: `600a8b649915ab047d8029638b4e82807e461ad7a22d250944843e2c8afefdc8`
- `evidence/smoke_verification.json`: `1aa541c0c177c855bfa51f730f4e52aa973932904d57cdb3b107940a14351c10`
- `evidence/team_submission_smoke.json`: `910daad5bc66658afe15d3483aaaacc0c855be20925cedfb2c12c7a691f11f7a`
- `evidence/team_submission_smoke.log`: `b94a6a23caccf94d2b030185bfd9ff55706c21f5a77e2030b8d51ba78acbe746`
- `evidence/phase6_profile_v4.json`: `4add5544ffb1c2975448afefba70f3374daeda0cc7497092b6a0ede2be1c6461`
- `evidence/cross_thread_and_portability_gate.json`: `5d0ae8d89b6079a8d787c2e727c4b8deaea4f36423037553532344cda816e332`
- `evidence/ultimate_edge_gate.json`: `00f084ec10eb260306832653a22678da528246bea46d9eefe5d71dcce98945e2`
- `evidence/production_fault.json`: `b98b3838b0a3097dcf803a1853feb7c131a9f9117e87811b5a68441961fd1253`
- `evidence/negative_cli_checks.json`: `264a61378fd659cf3c83e122d76418ba14bccdb3f6d7a3538c94ab7f282d5821`
- `evidence/package_validation.json`: `a5c477f7a61aae0ee08e71a58dff1481124e0420b7a42079fdbac3662be4524b`
- `evidence/test-source-manifest.json`: `a0cb7e56085bc6957de365eea9b40215eca8c01c0852d7fa49560a900c519e7e`
- `evidence/smoke_sources_before.json`: `a0cb7e56085bc6957de365eea9b40215eca8c01c0852d7fa49560a900c519e7e`

### 4 份报告引用历史演进与消融参考 JSON
- `evidence/history_refs/13deb1b_20261115_flash_gate.json`: `81b0a98ccf4c5c0a4868acece65785fd93db39e974625f93b932d9b11062c11f`
- `evidence/history_refs/13deb1b_20261115_flash_prefill_only_gate.json`: `8dbf1bb2e1a1f810c685143629cf898277409ef92e479b41b6f8ecb6689dc436`
- `evidence/history_refs/70b0e6e_v3_ultimate_full3.json`: `110c2954d6e8f961cef40c2b7024640173e9bf1282f85555ae870704ef1d1755`
- `evidence/history_refs/da1a345_v41_ultimate_full3.json`: `2506375350659f4adbfe5a05dfaaaed0497be50b61fe8f7526216b7fca7f9f5c`
