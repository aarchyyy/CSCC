# e94dc14f 实际 row-pair ISA 审查

2026-10-18。结论：**两行确实共用同一组 B 寄存器；源码中的四项 B 预载只部分体现为提前发出的 VMEM。near=false 的两行 fallback 串行执行，而且第二行的 p4 被调度成逐项等 B。** 这些是实际机器码的数据流事实，不能单独决定晋级或将性能变化归为唯一原因。

## 身份与资源

实际文件：`logs/20261018T054243Z-12cb35e1-actual-ab-codegen/artifacts/`。配对 ELF 为 `e112b2eff369b4dea5a38a5b2bcb1c784bf9a13bea31be09d6c9b7ae2b3ed2f2`；A=d429，B=e94dc14f，候选完整 SHA `e94dc14f457d5c52848c4cc4cf40bd543ad01159845ef49736429bbf5884e612`。

本地候选源码、build receipt、提取回执、`reviews/ab-independent.json` 的源码/ELF身份一致；flags、compile_commands 与构建回执一致，保存的 asm/notes/symbols 哈希匹配提取子命令 stdout，全部命令退出0。完整逐条片段、回执和哈希在同名 JSON 中。未修改测量源码、ELF或日志。

正式 d429 的 `csr_wave64_scalar_vector4`：SGPR32、VGPR26；新 `csr_rowpair_register_merge`：SGPR56、VGPR28。两者 wave64、最大workgroup256，LDS fixed size、private fixed size、SGPR/VGPR spill均0。不能只凭寄存器数量推断实测 occupancy、驻留波数或唯一瓶颈。

## chunk4 的 B 寄存器确实共享

候选的共享主路径在 `gfx906-01-01.asm` 的 `0x4274..0x4428`。每chunk先核对两行同位置ci，权重分别进入SGPR；B仅发四个逻辑float4 load，更新两条独立acc链：

- d0：`0x4308` 载入 `v12:v15`；`0x4364` 的 row0 `v0,s8,v12` 与 `0x436c` 的 row1 `v4,s4,v12` 直接消费同一个dense寄存器；其余三个分量同样各被两行使用。
- d1：`0x4328` 载入 `v16:v19`；`0x43b8..0x43d4` 分别用row0权重s9、row1权重s5更新两组acc。
- d2：`0x43ac` 重新使用 `v12:v15`；`0x43e4..0x4400` 使用权重s10/s6。
- d3：`0x43d8` 重新使用 `v16:v19`；`0x4408..0x4424` 使用权重s11/s7。

因此“同一B值在寄存器内供两行FMA使用”已经由操作数证明，不只是按opcode数猜测。它减少这条路径的逻辑B load，**不等于已经测得HBM字节减少一半**：baseline可能已有缓存复用，必须区分逻辑访存与外存交易。

## 四项预载没有全部提前兑现

第一项FMA之前，候选只发了d0/d1两次B VMEM；`0x4360` 已等待 `vmcnt(1) lgkmcnt(0)`，消费d0之后才发d2；消费d1之后才发d3。控制版 `gfx906-00-01.asm` 则在 `0x296c/0x2974/0x297c` 发三次B，`0x298c` 等 `vmcnt(2)` 后消费d0，再在 `0x29a0` 发第四次。

候选仍有多项访存重叠，但不能将源码四个float4声明写成“实际四项全并发预取”。候选的两行acc、共享寄存器生命期、地址与权重调度与control不同；静态安排只证明这些差异，不证明哪一个限制了最终速度。

## CSR 与结构检查

rp、ci、val 在所审的 admission/shared/fallback 路径均由SMEM加载进SGPR，权重以scalar操作数进入FMA；B则是VMEM。readfirstlane不是唯一证据，实际地址和load目的寄存器链与源码参数相符。

近邻admission并非免费：`0x3e90..0x4078` 包含多次degree/prefix的scalar load、等待、比较、早退。共享chunk内部，第一行四个ci在 `0x4284` 用一次 `s_load_dwordx4`，另一行却在 `0x428c/0x42a4/0x42b8/0x42cc` 分别单项加载，每项后有lgkm等待和比较分支。即使prefix通过，完整chunk核对仍实际执行；不能把prefix hint当成无条件复用。

## near=false 与两行 fallback

near=false 时 `0x4188` 跳过共享循环到 `0x457c`，进入 `0x4584` 的清零/重算路径。先完成row0的p4及尾项，再在 `0x47cc` 开始row1，不存在两个row fallback的并行执行。

row0 p4在 `0x4688/0x4690/0x4698` 先发三次B，消费首项后在 `0x46d8` 发第四次，仍有类似control的预载。

row1 p4显著不同：`0x4868` 发d0，在 `0x48cc` 等 `vmcnt(0)` 并执行四个FMA；随后才发d1 `0x48ec`，再等0、FMA；d2 `0x4914` 与d3 `0x4930` 同样逐项等待。源码叫p4并不证明两条fallback都保留了四项B并行请求。这个差异与两行串行计算、近邻检查均是确切成本，但不能不经受控测量就分配各自的退化份额。

## 能证明的保序与实测边界

所审共享chunk中，row0每个acc依次消费d0/d1/d2/d3及权重s8/s9/s10/s11，row1消费相同dense顺序及s4/s5/s6/s7；两条acc链互不归约。chunk游标每次推进4项，尾部按1项推进，mismatch丢弃暂存和后按原顺序重算。这个局部数据流支持原p序设计，不能代替全部输入的正确性证明。

绑定的A/B独立审查共有384个batch，finite/guard/参考容差全通过。block natural/queued中位数1.157333×/1.191158×，uniform N256为1.055811×/1.057794×；longtail为0.973537×/0.971866×，两模式各6轮全部慢。所有结果原样保留，不能拿有利例盖掉longtail。

本审查是实际namespace配对ELF，没有动态profiler、缓存计数或实测occupancy；全函数/含分支地址区间的opcode总数不等于某输入的动态指令数。尚不能根据这些数据宣布新holdout通过、正式晋级或硬件瓶颈已被唯一确定。
