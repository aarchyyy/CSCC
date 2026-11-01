# P1 新口径最终正确性验证（2026-10-22）

## 结论

在官方 10-16 更新后的 **standard 语义 / schema2 参考**下，RoPE 融合标准候选（`adapted`）通过了：

- **44 项正确性门禁全部 PASS**，A 组 10/10，`runner_closed=True`，`sources_data_reference_unchanged=True`；
- **3 轮完整 `evaluate.py` 均 10/10**，B 批量 10，C3×256 无 OOM，退出码 0；
- 三轮中位：**TTFT 40.917 ms / TPOT 29.431 ms / Prefill 256.615 tok/s / Decode 49.442 tok/s**；
- 相对 10-17 同包 baseline（50.904 / 48.442 / 206.269 / 20.608）的参考加速比：**1.244x / 1.646x / 1.244x / 2.399x**。

这是**同一个 RoPE 融合优化**适配新口径后的候选，不是原始 baseline。若官方最终以新口径为准，这套七文件就是应提交的版本。

## 范围与约束

- 只读既有审计包 `p1-update-audit-20261016-v1`；未修改生产目录、旧交付包、旧验证 JSON 或旧日志。
- 新证据全部写入新目录 `p1-new-standard-20261022/evidence/`（本地副本见 `evidence/`）。
- 运行前后核对：旧审计包最近 30 分钟 **0 个文件变更**；gate 自身也报告 `sources_data_reference_unchanged=True`。
- 全程持有 `/root/private_data/p2-workspace-20261008/.p2-test.lock`，GPU 串行独占。

## 版本身份

| 文件 | SHA256 |
|---|---|
| `submission.py` | `6921871189594600b66753d8d6c0704c182ff5c50c9374b191254cb8ff305a00` |
| `native_027.py` | `2b5836cdca6cce370b1df0fe6bb440f927d80fac94e060eb08cd0b6bf4f62483` |
| `candidate_support.py` | `41832356328ec8d0b9313e74eafeb5a7643f68cdd0e524c8b5382d945fefba37` |
| `eval/evaluate.py` | `e9c68a178f77965a6065513f9805fb31d14172f1186295cbfec45668cee7d695` |
| `data/dataset_A_reference.json` | `56a0a5c96551101edda47d62e100234357f045b68116a891468371a7916a9844` |

入口 SHA 与旧口径生产版相同，**不能只看 `submission.py` 区分版本**；必须整套七文件一起换。

## 三轮结果

| 轮次 | TTFT (ms) | TPOT (ms) | Prefill (tok/s) | Decode (tok/s) | A | OOM |
|---|---:|---:|---:|---:|---:|---|
| 1 | 39.791 | 28.470 | 263.881 | 49.442 | 10/10 | false |
| 2 | 42.526 | 30.885 | 246.910 | 49.471 | 10/10 | false |
| 3 | 40.917 | 29.431 | 256.615 | 48.310 | 10/10 | false |
| **中位** | **40.917** | **29.431** | **256.615** | **49.442** | — | — |
| 极差/中位 | 6.68% | 8.20% | 6.61% | 2.35% | — | — |

TTFT/TPOT/Prefill 的轮间波动比 10-17 报告更大（当时分别为 3.64% / 0.76% / 3.56%），但三轮方向和量级一致，中位仍落在原证据附近。Decode 波动 2.35%，最稳定。

## 与 10-17 证据对比

| 指标 | 10-17 候选中位 | 本次中位 | 变化 |
|---|---:|---:|---:|
| TTFT | 42.592 ms | 40.917 ms | -3.93% |
| TPOT | 31.323 ms | 29.431 ms | -6.04% |
| Prefill | 246.526 tok/s | 256.615 tok/s | +4.09% |
| Decode | 48.420 tok/s | 49.442 tok/s | +2.11% |

本次没有重跑 baseline；上表加速比使用 10-17 同包 baseline，属于**跨时段参考**，不是同场配对，也不构成官方排名。

## 优化路径评估（P1）

1. **Gate-Up concat（唯一仍为正期望的候选）**：旧口径实测 Decode 52.03 vs 50.34，TPOT 26.62 vs 27.57；代价是 +1.43 GB 显存、TTFT +1.3 ms。按评分权重（Decode 45%、Prefill 25%、TTFT 15%、TPOT 15%）粗算，净收益约 +1.5% 性能分（归一化前），不是免费提升；且需要把它适配到标准首 token/127 步路径，再跑 14 项门槛 + 3 轮。显存余量不足时不建议。
2. **标准语义新增开销**：本次 TTFT/TPOT 相对旧口径生产的差异主要来自首 token 语义、TPOT 分母和评测包不同，不是明显的代码退化；没有找到低风险、可单独归因的优化点。
3. **已关闭路径**：Fused RMSNorm（1-ULP，9/10）、PLD（短 prompt 0 命中）、vLLM/FlashAttention（gfx906 不支持）、三路并发（Decode -13.22%）、真实 batch4（20.04 tok/s，低于 Graph）。
4. **结论**：P1 在当前新口径下已通过严格正确性验证，性能也落在既有证据范围内；在没有明确显存预算和 Decode 权重收益前，不建议为了 Gate-Up 承担额外风险。

## 证据

- [门禁 JSON](evidence/gate-adapted.json)、[门禁日志](evidence/gate-adapted.log)
- [三轮汇总](evidence/summary.json)、[完整运行日志](evidence/verify.log)
- 单轮：[round-1](evidence/runs/round-1/results.json)、[round-2](evidence/runs/round-2/results.json)、[round-3](evidence/runs/round-3/results.json)
- 身份清单：[SHA256SUMS](evidence/SHA256SUMS)
- 历史对照：[10-17 新版验证报告](../update-audit-20261016/delivery-standard-rope-20261017/validation-report.md)、[优化极限分析](../../OPTIMIZATION_CEILING_ANALYSIS.md)

## 下一步

1. P2：Stage3 全集 + 官方 18/18 复跑；不修改 `2fe7a85`，全部在新目录执行。
2. P2 待决风险：当前源码含 10-17 被拒的 midwidth 窗口（`32≤M≤512 && 256<N<512`），官方 18 项不覆盖该区间；需决定“保留/移除/重验”，任何实验都在新文件里做。
3. P1：如决定走 Gate-Up，另建候选目录，先 14 项门槛，再三轮配对；不直接改生产七文件。
