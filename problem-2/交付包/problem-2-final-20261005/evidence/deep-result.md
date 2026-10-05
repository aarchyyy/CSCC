# 深度轮最终结果：晋升安全三组件组合

2026-10-04。独立审计与首次动态调用专项通过，正式源码已原样替换为冻结组合；p4回滚完整保留。只改solution，另外19个保护文件不变。

当前p4→冻结候选 `composite_r2p4_dual4_coop`，source SHA `55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0`。每个静态面板双方六个独立进程×200，AB/BA平衡；主指标固定为各case同轮控制/候选速度比的六轮中位数，再等case几何平均。所有轮次与不利值保留，不使用官方权重。

## 主指标及不同口径

- dynamic-public8 / dynamic_serial_call_wait：**1.001865×**，最差case配对中位0.995621×；持续5%退化标记0项。
- dynamic-stage3-56 / dynamic_serial_call_wait：**1.658261×**，最差case配对中位0.986369×；持续5%退化标记0项。
- holdout12 / precision_event_batch：**1.610160×**，最差case配对中位0.996148×；持续5%退化标记0项。
- public-fixed / precision_event_batch：**1.043621×**，最差case配对中位0.987454×；持续5%退化标记0项。
- public-original-single / original_single_file_rounded_event_batch：**1.044373×**，最差case配对中位0.987654×；持续5%退化标记0项。
- public-random / precision_event_batch：**1.044568×**，最差case配对中位0.988236×；持续5%退化标记0项。
- regression28 / precision_event_batch：**1.635419×**，最差case配对中位0.986327×；持续5%退化标记0项。
- tuning16 / precision_event_batch：**1.358112×**，最差case配对中位0.999050×；持续5%退化标记0项。

公开主指标逐轮GM：1.047387, 1.039672, 1.043383, 1.043121, 1.047626, 1.042754。新留出逐轮GM：1.613091, 1.606084, 1.604326, 1.607002, 1.616975, 1.620266。逐轮GM中位数不是冻结的主指标。

## 公开逐例

下列时间为各侧六个进程延迟中位数；speedup单列是六个同轮配对ratio中位，不能直接由两侧时间中位重建。单位μs。

- block_1024x1024x256_d25.bin：117.036637→117.058929，配对 **0.999318×**，六pair范围0.991844–1.010839。
- extreme_2048x2048x512_d1pct.bin：134.216949→115.028121，配对 **1.166412×**，六pair范围1.164293–1.168548。
- longtail_1024x1024x256_d5.bin：161.288075→162.832886，配对 **0.987454×**，六pair范围0.967719–1.016791。
- misaligned_250x130x40_d30.bin：11.389598→11.408795，配对 **0.996001×**，六pair范围0.977643–1.009743。
- uniform_1024x1024x256_d50.bin：576.097071→575.991869，配对 **1.000183×**，六pair范围0.997747–1.001572。
- uniform_2048x2048x512_d10.bin：1007.070601→893.684238，配对 **1.126794×**，六pair范围1.125515–1.128452。

两个N512改动路径GM1.146431×；未改四项GM0.995726×，公开longtail约慢1.27%（配对口径），没有掩盖。N40固定0.996001×、随机0.998098×、原单文件1.000000×，不使用历史18μs读数制造改善。

## 独立留出12项

选择在2026-10-04T03:49:06.585416+00:00冻结，之后才打开新留出。旧28项仅回归。

- mh01_n24_short.bin：7.3316→7.1728μs，配对1.014762×，最差pair0.975855×。
- mh02_n63_dense.bin：124.4855→42.7780μs，配对2.908824×，最差pair2.869681×。
- mh03_n96_block.bin：37.0588→37.2244μs，配对0.996148×，最差pair0.993060×。
- mh04_n131_multitier.bin：1585.4812→449.0341μs，配对3.531542×，最差pair3.525852×。
- mh05_n192_dense.bin：116.7723→116.6580μs，配对1.000408×，最差pair0.997381×。
- mh06_n259_short.bin：52.7571→49.0289μs，配对1.076297×，最差pair1.067055×。
- mh07_n320_block.bin：601.0912→140.4507μs，配对4.279731×，最差pair4.273626×。
- mh08_n511_dense.bin：582.8885→522.6080μs，配对1.115346×，最差pair1.107680×。
- mh09_n640_multitier.bin：4559.3424→1098.5123μs，配对4.151555×，最差pair4.130255×。
- mh10_n769_block.bin：721.1105→679.4020μs，配对1.061920×，最差pair1.059982×。
- mh11_n1152_short.bin：104.4975→83.2333μs，配对1.250146×，最差pair1.222545×。
- mh12_n1027_isolated.bin：27766.2001→26894.9347μs，配对1.032433×，最差pair1.031347×。

新留出跨三种修改路径均有收益，最差mh03 N96走原small vector4，仅约慢0.39%；没有持续>5%静态退化。自定义样本数不能替代官方分布。

## 三个实际保留组件

- N≤256且无法走原安全vector4的fallback：保持32-strided Regs2，仅加入p4独立载入与原p消费。
- N>256且N%4==0且B/C16B对齐：每lane两float4、tile256、p1，分别guard两个完整组。
- 其余宽N：width32协作读取32项ci/value并顺序shuffle广播，Regs8按原p累计；输出尾lane继续参加交换。
- 原small aligned vector4+p4源码保持；一个kernel、调用者stream、fp32/size_t、无输入缓存/分类/额外分配/格式转换。

## 正确性、动态与残余风险

两侧门禁均111静态/56同地址动态/90偏移/四组stream、14额外数值、6公开/16调优/12新留出/28旧回归通过；12次原run_all各18/18。独立解析120计时进程、12门禁、7状态记录和12696原值，全日志/命令/退出码/planSHA完整并与原summary一致。动态是每进程3repeat×6pair，每帧18观测，不冒充200个独立样本。

唯一持续event flag为deep_dynamic_N260_0（M9/K43/N260/nnz0）：event配对0.783581×、4/6慢>5%；instrumented wall0.899852×、3/6慢>5%；随后独立serial call+wait1.010294×、1/6慢>5%。两个调用的输入准备/时序不同，不能以第二调用抹掉第一次现象。已预定first-dynamic-protocol.json，以相同四帧/容量测更新后第一次direct ns+streamwait，六pair×200；候选和主指标不动，专项已完成并独立复核：12进程/9600条raw完整，空帧first-call配对1.065160×（0/6慢>5%，最差pair0.981096），其余三帧4.147212/5.134994/3.975386×，无预定持续5%flag。它排除本诊断条件下首次完整调用持续退化，但不是原event现象的原因证明；只循环四个N260帧、warmup首帧与原56帧历史不同，且error API在窗口外，不能与原serial直接合并。原event不利值不改不删。

cold N40首次控制2.044–11.261ms、候选2.390–9.954ms，配对0.921854×，仅3/6慢>5%，未证明首调加速/退化原因；steady32us上下配对0.986883×。N512首次0.983707×也未证明加速；200steady完整调用1113.884→1015.052μs、配对1.098843×、全部六轮1.089665–1.101260×。runtime/init、allocation、外部H2D分别保留，不加入算子稳态。

## 淘汰与机理证据

18份独立诊断/候选源码及diff见stage-ledger.md。无条件相邻4标量使密行接近2倍慢；旧wide p2/p4公开退化12%–22%；dual4滚动p2公开uniform退化；LDS收益较弱且有额外同步；无条件split有显著公开退化。splitodd隔离guard后局部3.9–7.4×仍在抵消输入误差1（容差0.0013）和有限原顺序输入NaN/Inf四项实证失败，完全拒绝默认。top2调度无法修复同类fp32partial数值问题，未继续移植。

实际计时四架构ELF已提取两个gfx906对象。VGPR/SGPR：原vector4 33/22与其完整静态资源/计数相同；新Regs2p4 34/26、dual4 31/20、coop 26/44，LDS/private/spill均0。双float4改变8个逻辑B标量的指令组织；coop有两条ds_bpermute交换，未分配LDS。静态ISA/资源不证明动态occupancy或HBM流量。独立64/256MiB计数校准显示WriteSize吻合，Fetch约logical读1/4且映射未解决；VALU=active-lane，不能当ALU busy。M2048工具Fetch反而+14.16%，不声称读流量下降。

有效工作模型为2*nnz*N FLOP/time，逻辑B需求4*nnz*N byte与理想distinct-row下界均不同于实测HBM；公开有效GFLOP/s已写入results.json。匹配尾部/行序/工作集反应见phase1-evidence.md。

## 证据与复现

原始所有六轮在final-paired/qualified-coop6，独立复算independent-qualified-coop6-compared.json/independent-final-acceptance.md。来源/构建/数据SHA及每case原六值在results.json；屏幕50值另存，不参加最终指标。RUNBOOK.md说明远程串行重放和回滚。早期objcopy改写输入及AppleDouble冻结失败均保留，未更换原计时值。

未知官方权重/隐藏集/排名，其他卡、全成本rocSPARSE、在线格式复用、选做fused mask未验证。合理无状态组合通过后按prompt可收敛，但不称达到硬件上限。

## 换版与收敛

正式source、本地best、冻结候选及实际DCU编译source均为55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0；原CMake16854971592e6722b1649be6b0289bb1d16dc45b116767b82a87d232ab62bd1a保持。同数据/flags/source与原run_all一致，无需通过再次测相同源码制造额外样本。promotion.json保存UTC、旧/新SHA、19保护文件核验和接受的残余代价。

按DEEP prompt第10节“已经获得经独立留出/动态/公平实卡验收的稳定改进并完成合理组合”收敛。本轮不是候选预算用尽而停止。更复杂在线结构复用、全成本库基线和数值安全的长行工作调度仍可研究，但需要新的机制与未暴露留出；本轮留出已打开，不能继续在其上调guard。
