# 第二题当前最佳：安全预载、双 float4 与 CSR 合作读取

2026-10-05已完成最终收敛与提交冻结，正式源码仍55363c42…。新增长行候选在完整六轮和新留出有局部收益，但空行正常路径持续退化，因此未换版。参赛包为 [problem-2-final-20261005.zip](交付包/problem-2-final-20261005.zip)，[复现说明](final-delivery-20261005/submission/README.md)、[最终取舍](experiments/frontier-round-20261004-052536/RESULTS.md)、[模拟答辩](final-delivery-20261005/study/模拟答辩.md)、[学习路径](final-delivery-20261005/study/学习路径.md)已完成。包内report.pdf为14页技术报告。以下记录正式组合相对p4的历史晋升，指标分母与frontier不同。

2026-10-04。正式版本已由 p4 升级为 `composite_r2p4_dual4_coop`。以本轮开始时已经优化的 p4 为控制，六轮独立进程配对×200，公开主指标 **1.04362×**、全新12项留出 **1.61016×**。原公开单文件入口 **1.04437×**，随机文件顺序 **1.04457×**；这些口径分别保存，均不是官方评分。

源码 SHA256：`55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0`。正式 source、本地 best、冻结候选和真实 DCU 编译 source 完全相同。CMake SHA `16854971592e6722b1649be6b0289bb1d16dc45b116767b82a87d232ab62bd1a`，相对本轮 p4 未变，Release/O3、四架构、双方相同 flags、无 fast-math。header、evaluator、run_all、生成器和14公开bin均冻结，另外19个保护文件未变。

详细证据见 [最终结果](experiments/deep-round-20261003-103108/RESULTS.md)、[结构化结果](experiments/deep-round-20261003-103108/results.json)、[独立验收](experiments/deep-round-20261003-103108/independent-final-acceptance.md)、[复现与回滚](experiments/deep-round-20261003-103108/RUNBOOK.md)。

## 实际代码变化

线程组织仍为 Group32×Rows8、256线程，所有输出保留原 CSR p 累加顺序、fp32、size_t 和传入 stream。

- 对齐且 N≤256、N%4==0：保留原 vector4+p4。
- 其他小 N fallback：保持原32-strided Regs2布局，独立预载4项CSR与对应B，再按原顺序累计；尾部逐项处理。
- 对齐且 N>256、N%4==0：每lane两组float4，256列tile，p1；两组分别检查完整列块，B/C必须16字节对齐。
- 其他宽 N fallback：32 lane合作读一块32项ci/value，用width32 shuffle逐项广播；Regs8按原p顺序读取B并累加。物理wave64内两个逻辑行组隔离，输出尾lane仍参加交换。

一次调用一个kernel，无host输入内容读取、跨调用缓存、额外分配、分类、全局scratch或格式转换。`ns_spmm_fused_mask`仍为原模板no-op，选做接口未实现。

## 性能与代价

公开固定顺序precision的六个case，双方六次进程延迟中位数（μs）；括号为同轮速度比中位数，不能直接由两侧时间中位数重建：

- block N256：117.0366→117.0589（0.99932×）。
- extreme N512：134.2169→115.0281（1.16641×）。
- longtail N256：161.2881→162.8329（0.98745×，配对口径约慢1.27%）。
- N40：11.3896→11.4088（0.99600×）。
- uniform N256：576.0971→575.9919（1.00018×）。
- uniform N512：1007.0706→893.6842（1.12679×）。

两个改动的N512路径几何平均1.14643×；未改四项0.99573×，不会把N40历史18μs读数混入当前比较。公开主指标各轮1.03967–1.04763×，新留出各轮1.60433–1.62027×。新调优16项1.35811×、旧回归28项1.63542×，分别汇总，不能按样本数制造官方权重。

动态公开8帧完整serial call+wait **1.00187×**，基本持平；扩展56帧 **1.65826×**。每帧3次×6对独立进程，所有实际输出均验证。唯一event退化是M9/K43/N260/空CSR帧（0.78358×、4/6慢>5%），原值保留；随后serial未持续退化。为防止第二调用掩盖第一调用，另冻结六对×200的首次完整调用专项：相同四个N260动态输入更新后直接第一次ns+wait，无event，9600次检查全部通过；空帧1.06516×、无持续5%退化。专项输入历史/error API边界与原56帧不同，未确定event现象原因，不宣称所有口径均更快。

首次调用仍有波动：N40首次配对0.92185×（两侧约2–11ms，3/6慢>5%），N512首次0.98371×，没有首调提速证据。N512的200次稳态完整调用1.09884×，六pair均为正收益。runtime/stream初始化、分配、外部H2D/dirtyC、首次和稳态分开，不把外部准备移入/移出算子内部。

## 正确性与被拒绝方案

双方公开原run_all各六次 **18/18**。最终各侧111静态、56同地址更新、90偏移、四组stream、14项新增数值压力、16调优/12新留出/28旧回归全部通过；finite、dirty/repeated C、guards、CPU double→fp32参考均检查。源/二进制/flags/数据在每任务及各轮前后核验；独立解析120计时进程、12门禁和12696原始观测，与原汇总一致。

本轮18份独立诊断/候选及消融见 [实验台账](experiments/deep-round-20261003-103108/stage-ledger.md)。无条件相邻四标量在密行明显变慢；宽标量p2/p4有12%–22%公开退化；双float4滚动p2不如p1稳健；LDS未证明比shuffle更值得默认。splitodd局部长行3.9–7.4×，但真实抵消/溢出输入四项失败（误差1或NaN/Inf），已拒绝。队友分支此前审计完成，本轮不整体合并或cherry-pick。

## 环境、证据边界与复现

真实设备Z200SM_80/gfx906、wave64、64CU；DTK25.04、dcc24.10/clang15、CMake3.26.3。最终Pod自动发现为baseline-858b58dd9b-t5ccf，前期screen曾用其它重新部署Pod，阶段边界保留；最后GPU空闲0%、49°C、25W。性能任务在自己的队列内串行，不能据此证明绝无外部任务。

实际计时四架构ELF与gfx906两个code object保留。新Regs2p4/dual4/coop的VGPR/SGPR分别34/26、31/20、26/44，固定LDS/private/spill0；静态资源不是动态occupancy证明。现有rocprof单指标校准完成，但FetchSize绝对读量映射未解决，不能据此声称HBM流量下降；有效FLOP和逻辑B字节分列。

在已有兼容DTK/DCU上保留原14个公开bin（不要重生成后当原数据）：

```bash
cd problem-2/第二题/测试代码
BENCH_ITERS=200 bash run_all.sh
```

回滚本轮p4：

```bash
cp problem-2/experiments/deep-round-20261003-103108/control/solution_template.hip \
   problem-2/第二题/测试代码/solution_template.hip
```

回滚source SHA `9ce92a56bc4fe9202508806f60088de052849bd2d506d3fa1f5125014d956f38`，原CMake及旧README/HANDOFF也在control。源码交付包 [ns-spmm-source-20261004-deep.zip](交付包/ns-spmm-source-20261004-deep.zip) 不含bin数据、ELF、原始log或凭据；完整raw证据留在实验目录。

本轮按DEEP prompt的“经独立留出/动态/公平实卡验收的稳定改进并完成合理组合”收敛，不沿用旧三候选/全局5%停止规则。未知官方权重、隐藏集和排名；其他卡、全成本rocSPARSE、在线结构复用和融合未验证，不能宣称硬件上限或获奖概率。任何进一步调参需新留出，本轮12项已暴露。

此前p4相对旧vector4约1.30–1.41×是历史口径，见旧轮 `teammate-audit/20261003/reproduction/`；上一轮Group64/宽预载拒绝见 `experiments/next-round-20261003-085852/`，不能与当前p4→新组合倍数直接相乘。
