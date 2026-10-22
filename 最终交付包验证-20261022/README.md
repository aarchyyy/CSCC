# 最终交付包只读审计（2026-10-22）

> **更新后状态（2026-10-22 19:35）**：最终包已重建为 `P1_20261022` / `P2_20261022`；P1 ZIP 已 standard，P2 `report.md`/PDF 已 `2fe7a85`，两包已完成 `SHA256SUMS`、ZIP 与包内自检。以下内容保留为**更新前审计快照**，用于对照修复项。

## 结论

**文件夹内容基本对得上，但文档/证据链有实质错位；ZIP 未更新是预期的“验证完成前不打包”状态，不计为当前内容缺陷。**

打包按你的安排在所有验证完成后进行；下面的“ZIP”列只描述阶段性旧物，最终打包必须从最新文件夹重新生成并复核哈希。

- **P1 文件夹是 standard**（`native_027=2b5836…`、`support=418323…`），`source-manifest`、`results_submission`、`README` 均为 standard；**P1 的旧 ZIP 仍是 legacy**（`027d8596…/ef6f66…`），ZIP 的 README 写 `rope-69218711`。该 ZIP 目前不作为提交物；最终打包时必须重建，**若误用旧 ZIP，新口径下是 0/10**。
- **P1 文件夹的 report.md 仍写 `交付版本 rope-69218711`**，且 `evidence/` 里仍保留旧 legacy 的 `decision.json`、`canonical-acceptance.json`、`input-manifest.json`（combined/ef6f66），与新的 standard 证据混在一起。
- **P2 的源码/README/benchmark 是 2fe7a85**（18/18、6.80x），但 **`3_技术报告/report.md` 写的是 d429**（`交付源码 SHA256: d429…`、公开五例 1.237529×），不是当前交付源码；PDF 生成于 18:05、16 页，未检出 2fe7a85 指纹，需人工确认。
- “逼近物理极限”有模型/有效带宽支撑，但 **没有硬件计数器直接证明**；“唯一可行”在文档与证据中都不成立——它是**当前最佳已验证方案**，不是唯一可行方案。

## 1. 身份矩阵

| 对象 | 文件夹 | ZIP | 判定 |
|---|---|---|---|
| P1 源码 | standard：`2b5836…/418323…` | legacy（旧物） | 文件夹正确；ZIP 待重建 |
| P1 README | `standard-rope-2b5836cd` | `rope-69218711` | 文件夹正确；ZIP 待重建 |
| P1 report.md | 标准指标（49.44/40.92），版本标签仍 `rope-69218711` | legacy 报告 | 文件夹标签待修；ZIP 待重建 |
| P1 source-manifest | standard，7 文件 | legacy，7 文件 | 文件夹正确；ZIP 待重建 |
| P1 evidence | 新 standard 证据 + 旧 legacy 决策/清单 | 旧 legacy | 打包前清理/标注 |
| P2 源码 | `2fe7a85…` | `2fe7a85…` | 一致 |
| P2 README/benchmark | 18/18、6.80x | 同内容（仅末尾换行） | 一致 |
| P2 report.md / PDF | report.md 明确 d429；PDF 18:05/16 页 | 同 zip | **与源码不一致** |

## 2. P1 具体核对

### 2.1 对得上的部分

- `submission/native_027.py = 2b5836cd…`、`candidate_support.py = 418323…`、`submission.py = 69218711…`，与 `source-manifest.json` 一致。
- `results_submission.json`：A 10/10、无 OOM，中位 40.917/29.431/256.615/49.442；`results_baseline.json`：50.904/48.442/206.269/20.608。与 10-17 新口径证据和 10-22 复核一致。
- `README.md` 明确 standard、2b5836/418323、44 项门禁、3 轮中位；`submission/run.sh` 会清除环境变量并校验 standard 的 `source-manifest`。
- `evidence/rope-trial-1..3-results.json` 实际是 standard 三轮结果（team=adapted）；`rope-gates.json` 的状态是 `ADAPTED_ALL_CORRECTNESS_GATES_PASS`；`standard-summary.json`/`standard-verify.log` 是 10-22 的 standard 复核。

### 2.2 对不上的部分

1. **旧 ZIP 是 legacy（预期中的未打包状态）**：ZIP 内 `README` 写 `rope-69218711`，`source-manifest` 的 native/support 是 `027d8596/ef6f66`，report 也是 legacy。当前不作为提交物；最终打包必须从 standard 文件夹重建。**若误用旧 ZIP，新口径 0/10。**
2. **report.md 版本标签旧**：文件夹 report 的正文指标已更新为标准（49.44/40.92、schema2），但“交付版本”仍写 `rope-69218711`，没有写 `standard-rope-2b5836cd`，也没有绑定 `2b5836/418323` 的完整七文件身份。按项目自己的规则“入口 SHA 不能区分版本”，这个标签是不够的。
3. **证据链混合**：
   - 新 standard：`rope-trial-*`、`rope-gates`、`standard-summary`、`standard-verify`、`results_submission`。
   - 旧 legacy：`decision.json`（selected rope、旧指标）、`canonical-acceptance.json`（selected rope）、`input-manifest.json`（combined/ef6f66）、`native-*`/`combined-*` 旧试验。
   - README 只列了新证据，没有解释旧文件；评审若打开 `decision.json`，会看到与当前 standard 冲突的旧结论。
4. **包内带 `submission/__pycache__/*.pyc`（cpython-314）**：与容器 Python 3.10 不匹配，属于打包卫生问题；不在 manifest 中，但会污染提交包。
5. `source-manifest.json` 的 `production_installed` 为 `false`；作为“最终提交包”可接受，但需明确它不是生产目录安装态。

## 3. P2 具体核对

### 3.1 对得上的部分

- `1_源代码/solution_template.hip = 2fe7a85…`，与文件夹、ZIP、README、benchmark 的版本一致。
- `benchmark_results.json`：18/18、6 项 0.130/0.081/0.125/0.012/0.499/0.682，合计 10.392→1.529 ms、6.80x；与 18:00 运行一致，与 10-22 18:15 复核在噪声内一致。
- ZIP 与文件夹的 README/benchmark 只差末尾换行，内容一致。
- 我方 10-22 的 midwidth 隔离重验（public5 1.000923、unchanged8 1.000979、target16 1.539784、holdout24 1.333874）支持当前源保留窗口；官方 18/18 ×3 与 Stage3 111/56 也通过。

### 3.2 对不上的部分

1. **report.md 是 d429，不是 2fe7a85**：
   - 第 3 行“冻结版本 d429”；
   - 第 11 行“交付源码 SHA256: d429…”；
   - 第 419 行“最终源码与证据以包内冻结 d429 及 final JSON 为准”；
   - 公开五例 GM 1.237529×、holdout20 1.462884×，不是包内 README/benchmark 的 6.80x/15.43x。
   - 这是**源版本与报告版本不一致**，不是基线口径差异那么简单。
2. **PDF 需人工确认**：`report.pdf` 生成于 18:05、16 页；字符串检索未检出 `2fe7a85`/`6.80` 文本（PDF 可能压缩），但 `report.md` 明确 d429。至少 MD 与当前源码不一致。
3. **证据链缺失**：
   - 包内没有 Stage3 的运行日志（只有 `stage3_validate.hip` 脚本）；111/56/90/stream 的 PASS 是外部证据。
   - 包内没有 10-22 midwidth 隔离重验记录；当前源含该窗口，但包内报告未覆盖。
   - 没有全包 `SHA256SUMS` 或 source-manifest；README/benchmark 也不写 `2fe7a85`。源身份只能靠文件本身。
4. **Task3 的强断言**：
   - “物理带宽已 100% 跑满”“12 µs 已达到硬件调度物理极限”“任何进一步优化均无法穿透”；
   - 这些是模型/有效带宽/发射延迟推断，不是 `rocprof` 计数器实测；`1058–1263 GB/s` 超过 1024 是 L2 放大后的有效值，不能直接等同于 HBM 物理利用率 100%。
5. **“零开销无分支分发器 / <30 ns”**：源码 `ns_spmm` 仍有 `if/else` 形状分派（`aligned4` 位掩码只是减少对齐分支）；`<30 ns` 没有包内证据。该表述偏宣传。

## 4. “逼近物理极限 / 唯一可行”判断

### P1

- **逼近**：有依据。20.22 ms/token 对 18–20 ms 的 HBM2 模型下限，85%–90% 有效带宽是合理推断；但不是 `rocprof` 计数器实测，属于**模型+实测吞吐**的联合结论。
- **唯一可行**：不成立。Gate-Up concat 是可行替代（旧口径 52.03 vs 50.34 Decode），代价 +1.43 GB、TTFT +1.3 ms；Fused RMSNorm 因 1-ULP 被否；PLD/FA 不适用。当前 standard 是**新口径下最佳已验证**，不是唯一可行。
- 结论：**最佳已验证 = 是；唯一可行 = 否；物理极限 = 合理推断但非计数器证明。**

### P2

- **逼近**：`uniform_2048` 0.682 ms 对应的 1058–1263 GB/s 有效带宽是实测推导，说明该用例已接近带宽墙；12 µs 小例受发射延迟限制也合理。
- **唯一可行**：不成立。N=4096 的 quad4 只有 1.10x，仍有 tiling/更多向量流的探索空间（未验证）；midwidth 窗口是当前集成方案，不是唯一实现；fused mask 是选做接口。
- **100%/物理极限**：Task3 的“100%”是**有效带宽模型**，不是 HBM 计数器；`12 µs` 是**发射延迟下界**，不是所有 shape 的物理极限。
- 结论：**最佳已验证 = 在官方 18/18 + 公开 6 + midwidth 重验的面板上成立；唯一/100% 物理极限 = 过度表述。**

## 5. 最优已验证方案判断

- **P1**：standard 文件夹是当前新口径下**唯一同时通过 44 项门禁 + 3×10/10 + 0 OOM** 的版本；旧 legacy（以及旧 P1 ZIP）在新参考下 0/10，不能算“已验证最优”。Gate-Up 尚未在 standard 下验证，不能声称超过。
- **P2**：`2fe7a85` 是当前**集成度最高、官方 18/18 + 公开 6 + midwidth 重验都通过**的版本；R5 的 62455 在 target 上更高（2.07x）但 unchanged8 失败，当前窗口重验后 target 1.54x、unchanged8 1.0009，属于更稳的整包选择。不能证明它是所有隐藏分布上的全局最优。
- 因此：**“最佳已验证”可以支持；“所有实验记录中绝对最好”不能证明；“唯一可行”不能支持。**

## 6. 必须修 / 打包前清单（按优先级）

1. **打包阶段（不是当前内容缺陷）**：验证全部完成后，从 **standard 文件夹**重新生成 P1 ZIP；确保 ZIP 内 README/report/source-manifest/native/support 全部 standard。旧 ZIP 是 legacy，**不得作为提交物**；若误用，新口径 0/10。
2. **P1 report 版本标签**：把 `rope-69218711` 改为 `standard-rope-2b5836cd`，并列出七文件 SHA 或引用 `source-manifest`；不要只写入口 SHA。
3. **P1 证据清理/标注**：把 `decision.json`、`canonical-acceptance.json`、`input-manifest.json`、`native-*`/`combined-*` 标为历史，或移出 `evidence/`；保留新 standard 四类证据。
4. **P1 打包卫生**：删除 `submission/__pycache__`。
5. **P2 技术报告**：把 `report.md`/PDF 更新到 `2fe7a85`，或明确标注为 d429 历史报告并另附 2fe7a85 最终报告；当前 MD 与交付源码矛盾。
6. **P2 证据链**：加入 Stage3 运行日志、midwidth 10-22 重验摘要、全包 SHA256SUMS；README/benchmark 写明 `2fe7a85`。
7. **P2 表述**：把“100% 物理极限/任何优化无法穿透/零开销无分支 <30 ns”改为“模型/有效带宽推断”或补充计数器证据；否则属于过度宣传。
8. **根 README**：把“权威验证”改为“团队实机验证 + 官方公开测试”，并注明 P1 文件夹/ZIP 的版本边界。

### 打包前最后一步（验证完成后）

- 两题都从**最新文件夹**重新生成 ZIP，不沿用旧 ZIP。
- P1 ZIP 必须是 standard（`2b5836…/418323…`）；P2 源码必须是 `2fe7a85`，且 `report.md`/PDF 已更新。
- 打包后对 ZIP 内 README/report/source-manifest/benchmark 做 SHA 复核；删除 `__pycache__`；记录 ZIP 的 SHA256。
- 只有完成上述步骤后，ZIP 才可作为提交物；当前阶段只审文件夹内容。

## 7. 本次审计边界

- 只读；未修改 `CSCC/最终交付包` 任何文件（审计后 `find -newermt` 应为 0）。
- 未修改两题生产源码；未重新打包最终交付件。ZIP 未更新是预期的“验证完成前不打包”状态，不作为当前内容缺陷；打包阶段按第 6 节清单执行。
- 审计依据：包内 README/report/JSON/源码 SHA、10-22 P1 新口径复核、10-22 P2 官方 18/18+Stage3、10-22 midwidth 隔离重验、10-17/10-21 历史记录。
- “物理极限/唯一可行”是工程判断，不是组委会官方评分或硬件计数器结论。

## 8. 相关证据

- P1 新口径复核：[new-standard-verify-20261022](../problem-1/experiments/new-standard-verify-20261022/README.md)
- P2 官方/Stage3 复核：[final-verify-20261022](../problem-2/experiments/final-verify-20261022/README.md)
- P2 midwidth 重验：[midwidth-revalidate-20261022](../problem-2/experiments/midwidth-revalidate-20261022/FULL_RESULT.md)
- P1 10-17 新口径报告：[validation-report.md](../problem-1/experiments/update-audit-20261016/delivery-standard-rope-20261017/validation-report.md)
- P2 R5 拒绝记录：[FINAL_HANDOFF_20261017.md](../problem-2/FINAL_HANDOFF_20261017.md)
