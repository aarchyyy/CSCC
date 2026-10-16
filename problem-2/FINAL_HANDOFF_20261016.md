# 第二题最终冻结交接（2026-10-16）

正式源码已晋级为d429：`d429c2634b07251ef19c70bd63a21531747ac7d10024f625937c112065b77acc`。原553仍存于`experiments/wide-dispatch-round-20261012/control/solution_template.hip`，Oct5 ZIP未改。不自动commit/push/merge。

交付：`交付包/problem-2-final-20261016.zip`，SHA256 `722c843085a401da15e69c6df66d745e73bfd9ef86560fb1116f8b19c9a4bb51`。解压工作副本为`交付包/problem-2-final-20261016/`；报告16页已全页视觉检查。验收回执在同目录外的`problem-2-final-20261016-验收回执.json`，它绑定最终ZIP而不构造自引用校验。

公开去未改N40五例GM1.237529×（六对范围1.235040..1.240107），新20留出GM1.462884×。完整公开六例原始GM1.295398×，N40明显时序波动不能归因优化。保留block+3.55%、N40冷首+9.59%与serial wall+3.49%的代价；未知hidden评分和获奖概率不作估算。

主六对×200、312 timing/postcheck与48进程辅助验收来自上午sf7fd的同实例冻结批次。新lrzm2已实际HIP分配/释放PASS；最终ZIP在新实例全新解压、独立编译并通过两版各18正确性+6性能。新实例的公开复现没有拼入旧六对成绩。

核心原始记录：`experiments/wide-dispatch-round-20261012/reviews/final-paired-independent.json`、`final-auxiliary-independent.json`、`final-delivery-decision.json`、`final-zip-remote-review.json`、`formal-source-promotion.json`。旧421被拒绝，禁止回头改旧freeze或拿旧holdout当新鲜输入。

只用`scnet-new`新账号与`tools/new-account`；旧共享账号不可用。官方evaluator/header/CMake/run_all/14数据不改；新实例仍须先核对实际运行时。今后若继续性能工作，另建独立轮，以当前d429为控制，先声明协议后开新留出，不改这份封存ZIP。

学习与答辩见交付目录`study/`。选做fused-mask仍未实现，不宣称额外加分。
