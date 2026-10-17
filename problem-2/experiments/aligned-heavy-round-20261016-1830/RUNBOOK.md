# d429 后续独立优化轮（2026-10-16）

控制为正式d429，封存Oct16 ZIP不改。仅scnet-new新账号，使用动态runner；编译与GPU串行并持有.p2-test.lock。官方evaluator/header/CMake/run_all/14数据不改。migration HANDOFF当前缺失，沿现有AGENTS、migration RUNBOOK与FINAL_HANDOFF边界。

方向一：aligned 256<N<512用wholewave vector4、tile256，区别于已拒绝tile512 dual4。
方向二：aligned N128..256重行的带FP64误差保护并行；独立候选，不直接放宽旧孤立重行阈值。

先实际runtime分配/释放、当前d429官方18+6；再每候选官方正确性、扩展static/dynamic/offset/stream与新路径数值压力；通过后matched ns-only event筛选。已有22+20数据全部暴露，只作tuning，不称fresh holdout。

筛选两对AB/BA×200，全public6+tuning42，保留全部结果并分开未改N40。明显收益候选标准：目标分布稳定>=1.20x或有广泛稳定收益；public5不能持续显著退化。midwidth允许public近持平，必须在目标中宽面板广泛收益且不依赖单一shape；heavy候选应改善public longtail及独立重行面板，不能只有合成孤立长行收益。任何数值/stream/越界失败拒绝。

筛选后仅对值得继续的候选制定不可变最终协议和新留出规格；先冻结source/guard/flags/ELF/protocol，再生成新seed holdout，6对AB/BA×200，公开、目标分布和全新holdout分别审查；动态/冷启动独立验收。晋级要求public5至少不退化(>=0.99x)、新holdout等case GM>=1.05x、目标类>=1.20x且无全部六对持续>10%的无解释回退；目标和组合权重事先声明，不删不利case。若只是小收益或广泛回退就保留d429，写明停止理由，不改旧freeze/ZIP/成绩。

## 2026-10-17 续作记录

Oct16当前lrzm2实测完成：d429官方18/18+6，control/midwidth/s4/s2各扩展111static+56dynamic+offset/stream；三候选分别完成2对AB/BA×200 public6+exposed42，逐项PRE/POST/finite/guard。中宽target7几何平均2.083924x，public5 0.998534x，仍只是screen，不是新正式成绩。

s4候选5ff08ee在公开longtail约2.136x，但block0.496x(+101.8%延迟)，拒绝晋级。s2候选86f23612在公开longtail约1.016x、block约0.802x(+24.7%延迟)、public5约0.977x，也拒绝。数值压力正/负审查与原因见reviews，不把局部收益抵消重大回退。

2026-10-17北京时间01:32重新runtime gate返回69。独立SSH只读查询此新账号namespace全部Pod，实际NAMESPACE_POD_COUNT 0；SSH查询exit0不等于DCU ready。已向用户请求恢复原实例，不新建收费容器。恢复前只整理本地证据/冻结前工具，不执行GPU测试，不把旧环境当新环境。

下一步只验midwidth_tile256（bba1c261...），新fresh24规格16target+8unchanged，旧42完全暴露；先补齐fresh generator/严格final parser/aux工具并冻结，后生成fresh。真实恢复后必须重新allocation/free、同实例设备身份和官方18+6，再6对×200 public6+fresh24及冷/动态独立验收；最终每case回退审查。source和Oct16 ZIP仍d429/722c8430，不自动promote。
