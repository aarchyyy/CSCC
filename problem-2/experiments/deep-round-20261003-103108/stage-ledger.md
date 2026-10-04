# 深度轮实验台账

所有screen为50次，不能当独立验收。比较以当前p4 SHA9ce92a...为基准；stage1/2/3和组合的日志、diff与实际ELF均保留。CMake不变。screen-summary跨阶段混合控制仅是检索索引，选型使用composition-fresh-screen同阶段控制，最终使用逐轮配对。

## 诊断，不是默认候选

强制安全scalar区分vector路径；旧wide预载重跑用于OFAT/工作集/资源诊断，原公开持续退化不改成按N的默认guard。

- diag_force_scalar：`6872d78aa629f9c667fef05b07c8e113f6bc5e5feb86098f2543e39cb82176a5`。
- diag_regs8_p2：`e9c691f0cf612bb65a3b4bca4963f7ec1bb297f395c8704deb9a17f709f49c2a`。
- diag_regs8_p4：`42e619687048ee6fd659042435ddbc43036f51803b8e74fa4a3f379ac7498899`。

## 拒绝无条件相邻四标量

仅small fallback换lane连续4输出、tile128，p1/p2/p4独立；dense约2倍慢，拒绝默认，局部旧尾部收益保留。

- adj4_p1：`703e9da422d9ab751d4fba548476d71331f901832c88ee2f0b7249484d2d07c6`。
- adj4_p2：`d490755f51a70a54f5945f4a5463dad8c4b166a5bd5d4e926f4603120706dac2`。
- adj4_p4：`0cb64b0e493ce74cb42264974fe9a2527778d99b953a2db849ae62bb957c24e2`。

## 宽N双向量Pareto

N>256且N%4==0与B/C16对齐，每lane两float4，tile256；p1最稳默认组件。rollp2公开uniform退化，csrp2局部仍有价值，未作无条件升级。

- dual4_p1：`ccd7b84d6f45ee921055c1fe9159ae529ab203ea9a6fdecb7b022a711a5368de`。
- dual4_rollp2：`3f19f0e2c8e86b45781927bcfb6413df61d474c3a7407f1d4932f61f0b259be2`。
- dual4_csrp2：`c1db8e001a48a06f1f514ddec8c5e5dfe62a17d13c87e1755e1f88c582207a38`。

## small fallback输出布局和预载解耦

只改small非vector fallback，保持32-strided布局，分别2输出p2/p4、4输出p2；regs2p4跨受影响样本最佳，保留原求和顺序。

- regs2_p2：`0c00fa71258dfaae571a3d879cbff49e90571671a284510ce1c28e782d3e6958`。
- regs2_p4：`dd20fb84a40b55a36f264c9ece9076ebfa1eb50a68f0b43dd7833ec028de6e6f`。
- regs4_p2：`98ea7f07be5ab3c5ec6557fb5a867f8095d4be8ae1c123ac82a980ee005a4afe`。

## 合作与长行机制

shuffle/LDS独立CSR读取验证wave64中两个group32隔离。shuffle保留widefallback组件；LDS额外barrier且优势较小保留实验。block split使用当次8行长度max>=1024且max>=4second，局部长行快但公开大退化，同类fp32分段存在数值风险。

- coop_regs_shuffle：`4686a9f0f15e78ce1da57346945caeb2e637c9e21901527d46bc13b784f2c4a4`。
- coop_regs_lds：`fd3be8dbdf1b4500f8cbc6ad92cb352d7ee803fd31665f8d0b4abca30676f4ed`。
- block_split_p8：`962b0bcd83b9c6687b9628b1187636d92dca6dd604f3b531c817ec4ba359f503`。

## 正交组合及数值拒绝

先两个有效组件组合，splitodd仅widefallback也仍在数值压力失败，不以公开18/18掩盖。最终coop组合以原p顺序替代widefallback，6×200独立验收、新留出和N260首次完整调用专项均通过，2026-10-04原样晋升正式。

- composite_r2p4_dual4：`5dc9361e6b133983385e1e9b5b5c9c8a4503c8e62f44c11e82fdfbe5de36f3fc`。
- composite_r2p4_dual4_splitodd：`f9693731c647826c2bde0392dc7e93ce430a8cd4aa59668a700c59d4f06ca35c`。
- composite_r2p4_dual4_coop：`55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0`。

## 开放边界

新的12项holdout已在候选/guard/指标冻结后进入最终门禁与计时；若失败不在同一批上继续调guard。其他卡/真实官方权重排名、全成本rocSPARSE、在线格式和结构复用未开展。本阶段完成合理无状态组合后先按实卡验收收敛，不能把未探索方向称为没有空间。fp32长行分段已明确拒绝，未来需另设计数值安全机制并完整计入成本。
