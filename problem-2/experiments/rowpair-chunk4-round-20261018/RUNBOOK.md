# 同 lane 双行寄存器复用：恢复四项预载

正式 d429 与 Oct16 ZIP 保持冻结。本轮只作为消融，所有输入已暴露，不是新留出。

候选 1ab0 通过本轮官方18/18与6项性能。6轮×200 ABBA/BAAB，natural/queued合计384 batch均通过finite/guard/公开误差检查，身份链由reviews/ab-independent.json独立核验。计时内CPU quota throttle为0，queued提交延迟充分。

block自然口径1.304540×，queued1.323117×，各6/6轮快；longtail仅0.419435×/0.414884×，各6/6轮慢。uniform N256约1.004×，不能掩盖长尾退化。

拒绝作为默认版本，但保留“四项预载+同lane双行共享B”局部机制。下一步已隔离到rowpair-adaptive-round-20261018，只改配对与当次prefix admission，以检验连续重行串行化假设。新版本必须单独验证，不继承本轮成绩。原始日志、构建和源码均保留。
