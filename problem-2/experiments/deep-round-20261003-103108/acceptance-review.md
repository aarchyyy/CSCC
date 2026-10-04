# 安全组合的最终验收审查

支持将**冻结的 exact winner** `composite_r2p4_dual4_coop` 晋升：源码 SHA `55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0`。比较对象是已优化的 `p4_control`（SHA `9ce92a56bc4fe9202508806f60088de052849bd2d506d3fa1f5125014d956f38`），不是最初题目模板或队友的整套代码。未发现尚需修改该冻结源码的具体正确性问题；公共主指标和冻结后新 holdout 均持续改善。首次更新后完整调用的专项补测通过预先固定的 veto。接受同时要求交付材料保留**原 dynamic event 空 N260 帧的实测退化**和**cold 首调用没有证明改善、存在较大波动**；不能写成全部 case/scope 加速，也不能说已经识别或消除抖动原因。

此文是本地只读审查与 derived 结论，不改正式源码、guard、冻结 harness、数据或主指标。原 [acceptance-review-draft.md](acceptance-review-draft.md) 保留其当时状态。方案/覆盖率/文件 SHA 的独立审计由另一审查执行；本审查直接读取实际 raw、重新计算配对值，检查源码、实际 ELF 及换版风险。

## 证据身份与正确性

[最终 plan](final-paired/qualified-coop6/plan.json) SHA 为 `af45d690cad9f8c86691af74b6a2c01992a95efe629546ff7f7d694e826998f6`；候选、control、CMake、harness 和 data 在新 holdout 性能开启前冻结。静态性能是六个独立配对进程轮次，每进程200次，AB/BA交替；200次迭代不是200个独立进程。动态原协议是每进程三次 frame repeat，不能沿用命令标记的 ITERS 200 称为每帧200次。cold 的200次是另外的 serial steady scope。

两侧 r00 gate 实际日志均 exit0：111 static、56 same-address dynamic、90个 B/C 相对16字节偏移组合、非默认流依赖/两独立流/default stream，及 public6、tuning16、新 holdout12、旧 regression28、numerical14。分别见 [control gate](final-paired/qualified-coop6/r00-suite111-dynamic56-offset90-p4_control.log)、[candidate gate](final-paired/qualified-coop6/r00-suite111-dynamic56-offset90-composite_r2p4_dual4_coop.log) 和 [candidate numerical14](final-paired/qualified-coop6/r00-numerical14-gate-composite_r2p4_dual4_coop.log)。原公开单文件流程每轮的4个内置输入、6个 public bin、8个 dynamic bin共18项通过；它和 public6 精确性能口径分列。

本地独立从120条实际性能子日志读取 PRECISION、原单文件 rounded、动态三种边界及 cold 各原值；重算全部276个 case/scope 的六轮配对 ratio、中位数及22个 panel 几何均值，与 [paired-results.json](final-paired/qualified-coop6/paired-results.json) 在1e-12内一致。计数器/初筛50次结果不混入最终。没有删除慢轮或极值。

## 实际代码与 ELF 支持的机制

[最终源码](candidates/composite_r2p4_dual4_coop.hip) 实际保留原小 aligned multiple-of-four 的 vector4+p4；小 scalar fallback 换为32-strided Regs2+p4，预先读四项CSR及dense，仍按 p0/p1/p2/p3累加；宽 aligned multiple-of-four 使用 dual4_p1，每 lane 两组完整 float4、tile256；其它宽输入用 Regs8 与 width32 的合作CSR读取，所有输出仍按原CSR顺序累加。它只按 M/N、N%4 和 B/C base alignment 分派，无数据身份、地址/内容缓存、host读取CSR、跨调用状态、预处理、分配或额外kernel；使用调用者stream。

M/N<=0在指针访问前返回；地址乘法用size_t；vector guard同时保证B/C 16B对齐和行stride是四的倍数，j0/j1分别检查，所以已发起的float4均完整；Regs2的end-p>=4保护四项preload；coop的同一width32所有lane（包括输出tail）参与shfl，M尾行begin=end=0，每个有效输出唯一写入。空CSR行写0。针对合法CSR/有限输入契约没有发现具体越界、跨行广播、竞争、流错误或求和顺序改动。所测数值正确性是证据，仍不是对任意输入/调度的形式证明。

[实际计时 ELF](codegen-actual/composite_r2p4_dual4_coop/resource-summary.json) 的完整 `test_spmm.actual` SHA 为 `ee2fa36d735f5035ed93f967b9cc4a0a147cb835ba311909266caa5c7da68583`，与最终plan中的原公开二进制相同。源码SHA、完整exe、原`.hip_fatbin`字节、bounded bundle的两个gfx906 CO与输入/输出SHA相符，extract.exit0；不是重新编译一个用于展示的单架构对象。四条路径的VGPR/SGPR分别为vector4 33/22、Regs2+p4 34/26、dual4 31/20、coop 26/44；LDS固定量、private segment及spill字段均0。coop的两条`ds_bpermute_b32`与ci/value交换相符，不表示分配LDS。见 [ISA](codegen-actual/composite_r2p4_dual4_coop/actual-gfx906-0.disassembly.txt)。

这些是资源与静态指令证据，不能从VGPR或静态wait次数直接推出动态occupancy、等待周期、cache命中或完整HBM流量。宽dual4增加每次CSR读取所覆盖输出并减少输出tile数量，合作fallback把CSR读取变为组内连续读取/广播，代码支持其可能收益；最终速度证明来自未profile的配对实测。长行仍逐p累加，coop没有解决单行依赖链。

splitodd拒绝仍有效：真实DCU的跨4096分段取消输入丢失1，有限原顺序输入在局部分段中溢出为NaN/Inf；四条失败日志保留，见 [numerical-order-review.md](numerical-order-review.md)。不能用它的局部7倍性能抵消正确性失败，不能移植其默认分段求和。

## 公共主指标、新 holdout 与回归

冻结主指标是public-fixed六case各六轮配对speedup中位数的无权几何均值，实测 **1.043620535×**；六轮panel geomean范围 **1.039672151–1.047625972×**，全部正收益。public-random为 **1.044568180×**；原单文件rounded为 **1.044373451×**，单独使用其较低精度数据，未混入主指标。它们支持公共约4.4%的相对提升，不代表未知官方权重下的最终得分承诺。

公共真实改动路径的两个N512分别为：uniform配对中位数 **1.126793652×**，进程延迟中位数1007.071→893.684 us；extreme **1.166411581×**，134.217→115.028 us。两项所有六轮均改善；预先固定的N512 secondary group为1.146431492×。原aligned N<=256四项仍调用原vector4+p4：block .999317619×、uniform 1.000182625×、longtail **.987454318×**、N40 **.996000642×**。longtail是public最差case，161.288→162.833 us，最差pair .967719090×；存在约1.25%的中位数退化，不应称公共每case都改善。

N40文件名的“misaligned”不能代替实际pointer判定。该公共输入N=40且分配B/C aligned，仍走未改vector4路径。public precision为11.390→11.409 us；原单文件六轮都round为12 us（ratio1），两种口径不得相混，也不能归因宽优化。

新 holdout12是在选型/guard冻结后才开启，geomean **1.610160486×**；六轮1.604325584–1.620265580×，最差case `mh03_n96_block` 为 **.996148203×**（37.059→37.224 us、最差pair .993059701×），没有持续>5%退化。宽fallback在新shape中也有独立收益：N259短行1.076296722×、N769 block1.061920198×、N1027 isolated1.032432693×；不能把它们与宽aligned dual4的数倍收益混称一个机制。

tuning16 geomean1.358112382×，最差N40 block .999050412×；旧已暴露regression28为1.635419018×，最差`h01_n32_dense_newshape` .986327156×，同样是未改小vector路径。旧regression只作回归，不称独立holdout。全部静态panel无“中位数慢>5%且≥4/6轮慢>5%”flag，仍保留上述较小损失和其它单轮极值，见 [全部case原始汇总](final-paired/qualified-coop6/paired-results.json)。

## 原动态完整调用与必须保留的 event 代价

dynamic-public8全部是M512/K512/N128/nnz13107，走未改小vector路径；event、instrumented wall、serial call+wait三个geomean分别为 **.999519123 / .995616251 / 1.001865497×**，最差case中位数分别为frame06 .996183221×、frame02 .986132425×、frame05 .995620561×，没有持续>5%flag。它证明内容更新/同址调用正确，没有证明此组加速。

dynamic-stage3-56三个geomean分别为 **1.762806974 / 1.641702894 / 1.658261299×**。原完整serial最差frame是`dynamic_8` **.986368601×**，无持续>5%flag；不能由panel geomean推出每帧加速。

原最终唯一持续flag为 `deep_dynamic_N260_0` 的 **dynamic_event .783581140×**，4/6轮慢>5%，最差pair .569536415×。该帧是M9/K43/N260/nnz0，aligned wide dual4写零路径，不是合作CSR kernel。原六轮event进程中位数A(us)为 `[15.520,16.160,15.200,13.760,26.720,13.920]`，B为 `[17.280,16.000,22.720,24.160,11.840,21.120]`；延迟总体中位数15.36→19.20 us。配对中位数与两侧延迟中位数之比是不同统计量，不替换或挑选较好者。同帧instrumented wall配对中位数 **.899851959×**（38.12→41.45 us、3/6轮慢>5%）；原第二次serial中位数 **1.010294559×**，仅1/6轮慢>5%。来源为每轮 [control dynamic](final-paired/qualified-coop6/r01-dynamic-stage3-56-p4_control.log)、[candidate dynamic](final-paired/qualified-coop6/r01-dynamic-stage3-56-composite_r2p4_dual4_coop.log) 及其r02–r06对应子日志。

边界差异在 [冻结time_dynamic](validation/stage3_validate.hip) 可直接看见：先外部upload/poison/wait，再事件包围第一次调用；collect/ref/guard后重新poison/wait，随后测第二次serial调用。故原serial不证明新输入后的第一次无event调用也无损失。原event退化不能宣告为“已证伪”或“只是噪声”；已有同阶段R05控制多短帧共同变慢等现象不足以确认成因。

## 冻结后的首次更新完整调用诊断

为补齐上述边界，测前固定了 [first-dynamic-protocol](first-dynamic-protocol.json)，时间2026-10-04T04:55:52.689016+00:00；[诊断plan](first-dynamic-paired/n260-first6/plan.json) SHA `3cd8f70d7243ded2ea56adaf53f410108e949ffe35f520ac74e6a20063c2882f`，引用原最终plan，不改变其主指标。仅已知N260的四个原始帧36–39，原顺序、全部56帧容量和同址buffers；六对AB/BA进程，每帧200次，最初只对首帧做一次五call warmup，无逐帧operator warmup。

[独立wrapper](validation/probe_dynamic_first.hip) 在每次upload/poison/wait和hipGetLastError之后启动clock，区间内直接 `ns_spmm + hipStreamSynchronize`，结束后才做error/collect/CPUref/finite/guards。没有HIPevent，没有已更新输入上的先前operator调用；runtime、allocation、CPUref、upload/poison、检查和stdout均外部。相同flags和四架构在 [retrieved artifacts](first-dynamic-paired/n260-first6/artifacts/versions/composite_r2p4_dual4_coop/first_dynamic-build/CMakeFiles/probe_dynamic_first.dir/flags.make) 保留：-O3/-DNDEBUG/gnu++17及gfx906/926/928/936、原inline/function-calls开关。其error API边界与冻结serial不同，不能合并原值或用诊断替换原event。

独立读完12条原子日志全部 **9,600条raw**，每个进程的repeat0..199×frame36..39完整唯一，全部有限、reference容差内、前后guard通过，12个exit0，无丢样。四帧以每进程200值中位数计算，再取六个同轮A/B配对ratio中位数：

- frame36空CSR，nnz0：**1.065160077×**。A六轮中位数us `[34.160,41.860,33.735,35.245,34.170,35.530]`，B `[32.570,32.525,34.385,32.765,32.400,32.510]`；ratio `[1.048818,1.287010,.981096,1.075691,1.054630,1.092894]`。只有r03稍慢，最差.981096408×，**0/6轮慢>5%**。
- frame37，nnz341：**4.147212106×**，最差pair4.079697777×；A各轮319.116–327.050 us，B76.756–78.355 us。
- frame38，nnz16505：**5.134994394×**，最差5.112802391×；A32,542.320–32,620.550 us，B6,326.360–6,364.870 us。
- frame39，nnz506：**3.975386053×**，最差3.950299885×；A342.261–343.546 us，B86.000–86.700 us。

原值来源是 [r01 control](first-dynamic-paired/n260-first6/r01-p4_control.log)、[r01 candidate](first-dynamic-paired/n260-first6/r01-composite_r2p4_dual4_coop.log) 及r02–r06对应日志；全部200值保留，包括空帧候选单call最大95.13 us等极值。测前规则“任何帧中位数<1/1.05且≥4/6轮慢>5%则阻止晋升”未触发。它为**预热进程中每次更新后的首次无event完整调用**提供独立正证据，消除了原第二次serial的这一覆盖缺口；不是全新未预热进程的首launch证明，不是独立holdout，不改变候选/guard，更不解释原event退化原因。

## Cold、初始化与尾延迟限制

cold每轮是新进程，runtime/stream、allocation、外部H2D+dirtyC、第一次call+wait、五warmup、200steady串行call+wait分开。两侧每次first/warmup/steady均检查reference、finite和guards。它没有清除driver/filesystem cache；static HIP注册可发生于main前，所以不称完全冷硬件的全程序启动测量。

N40原路径未改，但first配对中位数为 **.921853858×**，A/B进程延迟中位数2.887349/3.138255 ms；最差pair **.259229966×**，3/6轮慢>5%。R03候选first9.954343 ms，而对应control2.580464 ms；R06反向比4.241×。steady为 **.986883181×**，最差pair .824139306×，1/6轮慢>5%；不能写“冷启动无退化”。runtime、allocation、H2D的配对中位数分别 **1.046086502 / .998542931 / .986650168×**。R03候选runtime143.214313 ms、allocation21.408459 ms、H2D3.662005 ms、steady37.615 us也共同较高，见 [R03 candidate cold](final-paired/qualified-coop6/r03-cold-N40-composite_r2p4_dual4_coop.log)。共同波动及未改kernel意味着不能将整段差异仅归因kernel，但也不能当作已证明可忽略。

uniformN512首次call配对中位数 **.983706644×**，3.490725→3.549515 ms，最差pair .892397119×、1/6轮慢>5%；没有首调用加速证据。runtime/allocation/H2D分别 **.983746188 / 1.002126452 / .988120745×**。steady **1.098842602×**，所有六轮1.089664727–1.101260278×，与event batch的1.12679×同方向但幅度不同。所有200值留存：候选R01有单call6.069579 ms尖峰，controlR06有5.016797 ms；不能承诺绝对最大延迟或抹去尖峰。即使保留尖峰，六轮candidate的200call均值均更小，仍不等于任何场景首调用/尾延迟改善。

## 晋升边界与未证实的归因

审查支持 exact winner 在当前gfx906/Z200SM_80与DTK25.04/dcc24.10、相同Release/四架构flags下替换p4_control，保留可回退p4源码和全部raw。依据是实际代码安全边界、完整正确性gate、公共六轮稳定正收益、冻结后holdout稳定正收益、动态完整调用无持续大损失，以及测前规则的首次更新专项通过；不是自动按geomean覆盖坏case。

保留的具体代价是原空N260 event退化、公共longtail约1.25%下降、未改小路径/动态公开近1×、cold首次调用无改善及大的单轮/单call波动。若应用只看这种短空帧device event、每次全新进程first launch或最坏尾延迟，本轮证据不保证收益。新holdout不再用于guard调参。尚未在其它gfx926/928/936实卡验证，编入其对象不能替代实卡正确性和速度证明；未实现optional fused-mask是继承接口状态，不构成该SpMM优化的新增能力。

[counter-calibration-evidence.md](counter-calibration-evidence.md) 的边界继续成立：FetchSize读校准仅logical约1/4，不能乘4宣称完整DRAM/HBM；M2048 dual报告Fetch反而约多14.16%，不能说N512速度提高源于读流量减少。VALUUtilization是活跃ALU lane比例，100%不是GPU compute-bound证明；L2近50%不能作B cache命中结论；旧group多指标缺字段/VALU0/异常CacheStall弃作因果。实际ELF资源、逻辑GFLOPs或ideal字节也不能提升这些因果声明。

交接中的`run-config.json`旧current_pod/holdout_state/phase1字段、旧source-only候选manifest、旧“recovery pending”说明应注明历史时点，与final_pod/最终status分开。旧extract.exit1因提取工具改写原ELF的失败保留，verified recovery关系和冻结后actual SHA是现行证据。不能删旧失败，不能把旧已暴露holdout改名为本次独立holdout。以上限制不会要求修改已通过的 exact winner，却必须随交付一起表达。
