# Metadata full/tail unswitch 研究轮（2026-10-18）

结论：**否决 e6effadf，保留 d429；停止 metadata-roll/unswitch 这一支，不写第三变体。** 本轮没有新增可提交收益，未打开新留出，未修改正式源码、旧分数或 Oct16 ZIP。可达状态只说明测量时的环境，之后使用须重新检查。

## 源码与改动

control 为 `control/solution_template.hip`，SHA `d429c2634b07251ef19c70bd63a21531747ac7d10024f625937c112065b77acc`；candidate 为 `candidates/wave64_dual4_metadata_unswitch.hip`，SHA `e6effadf2cda6ce8ea0eac6eb77e6bd5df90f8b468d0b3a3d434671db993b7af`。

针对相邻 timing-round 中被否决的 a2f226 实际机器码，显式将 valid1 的 full/tail 分支移到 carry1 循环外，保持逐 p 算术次序和原分派。影响 B/C 16B 对齐、N≥512且N为4倍数的 dual4 路径。原 a2 实测与否决记录独立保留，不能用本轮覆盖。

## 实卡证据

本次在 scnet-new、新账号 Pod `cgrp-rd5juhy3-7655ddb6f5-pk2lt` 上持全局锁串行运行。恢复 runtime/control 证据在相邻 `timing-round-20261018/logs/20261018T050826Z-5bf3fc01-runtime-gate/` 与 `20261018T050844Z-23054800-official-solution_template/`。

- 官方候选：`logs/20261018T051829Z-dc1315e1-official-wave64_dual4_metadata_unswitch/summary.json`，退出0、18/18正确性、6项性能和最终成功标记。其官方 baseline 分母与 A/B 的 d429 分母不同，不混合计算。
- 配对构建：`logs/20261018T051942Z-deadb410-diagnostic-build-ab/`。
- A/B：`logs/20261018T052031Z-bf06fbaf-diagnostic-measure-ab/`，natural、queued 各1进程，5例×6轮×4 batch，共240个 batch；每个200次完整调用，finite/guard/官方 double 参考容差全部通过。
- 独立核验：`reviews/ab-independent.json` 与 `.md`。extreme N512 的 A/B 中位数为 natural **0.997542×**、queued **0.998502×**，各6轮全部慢；uniform N512为 **1.000172×/0.999897×**，基本持平。A/B>1才表示候选更快。

## 实际 ISA 与决定

`logs/20261018T052316Z-45c1a284-actual-ab-codegen/artifacts/` 绑定实际配对 ELF `c8f022a1849422c7a3cc257397b67c8a3b72b7d2fa8f71d6dcdfdaa36d63553d`。`reviews/actual-metadata-codegen-review.json` 与 `.md` 核对完整汇编、notes、flags 和身份回执。

full循环外分支确已恢复：两版每项均30条指令，e6不再有a2的每项 EXEC/累加器复制。但full实际调度仍为当前ci SMEM→lgkm等待→ci×N→当前B VMEM→当前weight SMEM→FMA，没有新的 next-ci 跨当前B等待流水。VGPR均22，SGPR24→28，LDS/private/spill均0；不据此声称 occupancy 变化。tail仍有额外搬运，不能说整个kernel与d429相同。

没有稳定正收益，不做后续扩展/最终资格验收，不消耗新holdout，不晋级。正式决定及源码/原始日志哈希索引在 `reviews/research-decision.json`。所有不利测量原样保留；queued不替代官方计时，探索结果不改写R3/R4/R5冻结成绩。
