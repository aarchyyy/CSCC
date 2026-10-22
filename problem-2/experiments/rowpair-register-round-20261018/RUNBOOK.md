# 两行寄存器复用 B 研究轮（2026-10-18）

结论：**否决 31ad995f，保留 d429；停止当前 row-pair merge 候选。** block 与 longtail 在两种计时方式中均持续大幅变慢，uniform N256 的微小收益不足以保留。本轮没有新增可提交收益，未打开新留出，未修改正式源码、旧分数或 Oct16 ZIP。

## 源码与改动

control 为 `control/solution_template.hip`，SHA `d429c2634b07251ef19c70bd63a21531747ac7d10024f625937c112065b77acc`；candidate 为 `candidates/rowpair_register_merge.hip`，SHA `31ad995f200e0e5076ff41e1c0d347d7a650b798f8c57879f1c800b8bd618b11`。

新增 `csr_rowpair_register_merge`，B/C 16B对齐且128≤N≤256、N为4倍数时走该核。block(64,4)，每个wave管两行、CTA管八行；按两行当前列游标归并，相同列只取一次B float4，分别更新两行。各行内部保持原p次序；检测到未排序列便丢弃暂存累加，按原p4分别重算两行。没有新增共享内存、barrier、原子、scratch或第二次kernel，但源码性质不是资源/性能测量。本轮未提取rowpair实际ISA，不能虚构VGPR/SGPR或唯一退化原因。

## 实卡证据

本次使用scnet-new、新账号Pod `cgrp-rd5juhy3-7655ddb6f5-pk2lt`，全局锁串行保护。恢复runtime/control证据在相邻 timing-round 的 `logs/20261018T050826Z-5bf3fc01-runtime-gate/` 与 `20261018T050844Z-23054800-official-solution_template/`。这是测量时环境记录，不保证后续仍有Pod。

- 官方候选：`logs/20261018T052901Z-ffd2d003-official-rowpair_register_merge/summary.json`，退出0、18/18正确性、6项性能和最终成功标记。
- 配对构建：`logs/20261018T053120Z-c7e5d005-diagnostic-build-ab/`，实际配对ELF `2626d79e825594ed345b7c1bc0adb377461ca206aa2f588342fe5d13b27b13b2`。
- A/B测量：`logs/20261018T053243Z-19a6d706-diagnostic-measure-ab/`；natural、queued各1进程，8例×6轮×4 batch，共384个batch，每个200次完整调用。finite/guard/官方double参考容差全部通过。
- 独立核验：`reviews/ab-independent.json` 与 `.md`，保留逐轮、相邻配对及每个batch的event/enqueue/wall/CPU/cgroup原值，未删点。

A/B>1才表示候选更快。block中位数为natural **0.498224×**、queued **0.489264×**，候选延迟增加约 **100.71%/104.39%**；longtail为 **0.419159×/0.414268×**，延迟增加约 **138.57%/141.39%**。四组各6轮全部慢。uniform N256仅 **1.003560×/1.005768×**；N512和小N保护例基本持平。官方baseline分母与配对d429分母不同，不混合计算。

## 决定与边界

归并游标、分支/重算成本、两行耦合及并行度变化可能抵消B复用，但没有profiler/实际rowpair ISA证据分离原因；实测已足够否决当前候选，不必为解释扩大参数扫描。

决定和证据哈希在 `reviews/research-decision.json`。所有诊断输入均为已暴露公开/历史样本，不是新holdout；本轮未完成扩展静态、动态、offset/stream或新的最终资格验收。官方通过与384个正确batch各有范围，不能提升为隐藏正确性或竞赛胜率。保留正式d429，原始源码、日志及此前冻结结果不动。
