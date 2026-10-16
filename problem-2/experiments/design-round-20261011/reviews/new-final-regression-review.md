# 本轮最终配对中的 N320 退化审查

2026-10-12，本地只读审查源码、冻结协议、输入清单、实际 matched ELF 的保存信息及本轮配对日志。未连接远程，未运行实验，未修改源码、guard、freeze 或压缩包。

建议：**本冻结候选421不应自动晋升；当前建议明确拒绝promotion，保持553正式版。** 这不是判定候选错误或否认已测收益，而是本轮已发现持续超过冻结审查标记的重大退化，当前证据不足以为其可接受性提供依据。若后续明确选择承担这项代价，必须把它作为公开的性能取舍单独记录，不能只写“GM达标所以最终接纳”。

## 实测事实

`reviews/final-paired-independent.json` 的本轮结果来自 `logs/20261012T054303Z-6b8795a7-qualification/run.log`，SHA256 `1c1593b7fcbdbfd41cdb2f2185e16ee5ff8e72c7f25a212512fa3ef8cdaf2c07`。实际final_acceptance为6对、每次200 iterations、12个独立进程、216个timing rows及对应postchecks。

公开6例等权GM为1.1946230823，holdout12例为1.7944565554。这些指标达标不消除逐例审查要求。dh09的control/candidate六个比值为0.890849、0.880683、0.874271、0.888750、0.868627、0.886881；按冻结的比值中位数再换算，candidate延迟为13.1500458%。六对分别慢12.252%、13.548%、14.381%、12.518%、15.124%、12.755%，全部超过10%。AB与BA顺序均出现，不能把它当成某一单次启动或单侧先运行的偶发值。

两侧该例全部postcheck通过；这是性能退化。候选正确性通过不代表速度单调优于控制。

输入 `dh09_n320_midwidth.bin` SHA256为 `fe91337f6b7bae40be5a925b3a8b1a70606296e1338b6660da68c72d6c1a0252`：M193、K587、N320、nnz19879，每行degree103，CV=0、sorted、无孤立重行。B的实际分配大小751360 bytes。正式/control SHA仍为55363c42…，候选421258f8…，freeze cd31af0a…，本次读取得到的完整SHA与冻结记录相同。

## 可由源码确认的映射变化

冻结matched wrapper用HIP分配B/C，C在allocation base后偏移16 bytes；在其对齐分配契约下，N320满足N%4==0及B/C16B对齐的分派条件。以下是依据固定wrapper和源码的路径判断，未通过GPU kernel trace独立观测。

- 控制 `control/solution_template.hip:190,240,270`：`csr_dual4_p1`，block=(32,8)，N tile=256，j0=tile*256+lane*4，j1=j0+128。M193/N320对应grid=(25,2)，共50个CTA、200个已发射物理wave。物理wave64覆盖两个逻辑32-lane行组。
- 候选 `candidates/wave64_fp64_guarded.hip:487,562`：`csr_wave64_scalar_dual4`，block=(64,4)，N tile=512，j0=tile*512+lane*4，j1=j0+256；readfirstlane把行号带入整个wave一致的CSR元数据路径。对应grid=(49,1)，共49个CTA、196个已发射物理wave，一个wave处理一行。
- 两侧均保持原p顺序、FP32双float4、p1；输出算术量相同。该路径不进入FP64重行kernel，不使用其18464B LDS，因此不能把本例退化归因于FP64分段、误差guard、重算或LDS资源税。

N320的关键区别在第二个float4：候选每个有效wave仅lane0..15的j1<320，其他48个lane只处理第一个float4。源码 `if(valid1)` 的两个分支在同一wave内具有不同有效lane集合。控制tile0的有效lane全部valid1=true；tile1只有逻辑组内前16个lane的j0有效，存活lane全部valid1=false。控制把两种工作放在两个不同CTA/N tile中，候选把它们合在每个wave中。

不能泛称“候选的并行度减半”：总CTA为50与49，按wave64计算的launch容量为200与196个wave，数量接近。一个wave的行数减少与N方向tile数减少同时发生。两侧每行总列覆盖容量也都是512：控制两个256 tile、候选一个512 tile；320/512的总列填充率相同，差别是有效lane和分支如何分布到每个wave。仅凭少一个CTA或总列填充率无法解释13%的差异。

## 可能原因及证据边界

**有源码和机器码依据的推断：** N320使候选的第二向量明显不满，改变了wave内的有效lane利用率和分支执行结构；degree103且所有行完全等长，控制的两个半wave行组不存在行长不同造成的循环尾部浪费。候选的CSR标量载入收益可能不足以覆盖该宽度下的分支、向量指令发射及调度成本。较小M也使“增加每行列覆盖”不能直接带来大量额外CTA层级并行收益。

保存的实际matched ISA显示控制dual4有173条静态指令、31VGPR/20SGPR；候选whole-wave dual4有155条、22VGPR/24SGPR，两者LDS/private均为0、wavefront64。候选确实有`v_readfirstlane_b32`及`s_load_dword`元数据指令；两者静态FMA指令计数均为12，源码的双向量/单向量分支仍需依据实际有效lane条件理解。

**未证明：** 当前没有本例的动态wave指令计数、branch efficiency、cache/带宽、stall或occupancy profiling，不能声称某一个因素已经被定位为13.15%退化的唯一原因。较少VGPR与较少静态指令也不能推导“运行必然更快”或“occupancy必然提高”。源码/ISA分析解释了为何不应预期所有N>256输入均受益，但不等同于已验证的因果实验。

## 接纳建议与冻结边界

freeze要求完整公开GM、去掉未改N40的敏感性指标和fresh holdout GM均达标，同时明确规定“material >10% sustained delay needs explicit rejection or code-grounded justification”。dh09已触发这一条件。代码解释说明退化可能来自哪一条机制，不自动说明这项代价符合用户最终目标。

目前没有冻结前声明的生产/赛事输入分布或逐例可接受损失预算，无法据此证明N320/小M/均匀中等行度的代价可以接受。不能用未知hidden权重、长行7倍收益、跨case毫秒求和或等权GM来取消这个已测回退。也不能从一例推导所有N320或所有256<N<512都会慢13%；目前确认的是这个完整输入及本轮六对。

因此建议：完成剩余辅助/包验证并保存真实成果，但把421保持为“完成主协议测量、有重大持续退化的研究候选”，当前明确拒绝正式晋升。若以后采用另一项明确的工作负载目标来接受这一取舍，需要单独记录该目标及已接受的退化范围；不能称其为未知赛事总体收益的保证。

该holdout已经暴露，不得在此freeze下据dh09修改N320分派、tile、source或guard后沿用其成绩。新的设计只能进入新的独立研究轮次，保留本轮失败/退化记录，并使用新的冻结与未参与调参的独立验收数据。当前正式553和旧final继续保留。
