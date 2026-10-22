# 动态 CSR SpMM：最终技术报告

## 第二题 · 冻结版本d429 · 独立证据与交付决定

相对正式控制553，预声明剔除未改路径N40的公开五例GM为1.237529×，约23.75%吞吐提升、等效延迟下降19.19%。冻结后新holdout20例GM为1.462884×。这些是同一冻结协议六对AB/BA×200的记录实例结果。

完整公开六例冻结主指标为1.295398×，但N40源码路径未改，六对表观速度比1.013..1.931且时序变化明显，其额外贡献不能归因于本轮内核优化；保留完整值和敏感性值，宣传采用后者。

保留两项设计：对齐128≤N≤256或N≥512时whole-wave64行映射及标量CSR元数据载入；宽标量fallback用受误差界保护的FP64分段归约处理CTA内孤立重行。小N和其他分支保留原有路径。

交付源码 SHA256：d429c2634b07251ef19c70bd63a21531747ac7d10024f625937c112065b77acc

对照源码 SHA256：55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0

验收冻结 SHA256：59190a775fdf61cdfc13ad43263d78903817a433b7eb771eb9359774ec559485

接受实例：88892319-d854-4fde-b474-c5b48af3f5fb；Pod cgrp-rd5juhy3-7655ddb6f5-sf7fd；设备Z200SM_80/gfx906。交付决定时间（UTC）：2026-10-16T09:34:31.376965+00:00。

官方正确性、扩展动态/偏移/stream、数值正负控、边界、辅助作用域及新解压包运行由交付JSON绑定实际日志。隐藏数据分布、官方评分、名次与获奖结果未知；工程交付通过不构成获奖保证。

---

# 1. 计算与数值契约

稀疏矩阵乘稠密矩阵（Sparse Matrix-Dense Matrix Multiplication，SpMM）：C[M,N]=A[M,K]×B[K,N]。压缩稀疏行（Compressed Sparse Row，CSR）中row_ptr[r]..row_ptr[r+1]是行r的非零区间，col_idx[p]是B的行号。

一个输出：C[r,j]=Σ values[p]×B[col_idx[p]×N+j]，p按原CSR顺序消费。B/C为行主序；API前三维为M,N,K，文件头为M,K,N。重复列重复累加，列序可以未排序，空行输出零。

合法输入要求CSR边界和列号有效、数组存储足够，地址乘法先转换size_t。M≤0或N≤0直接返回。有效输出每次覆盖，不能依赖C旧值；动态同地址调用必须重新读取输入。

公开参考按原p顺序double累加后转float；允许max_error≤0.001+0.0001×max_abs(reference)。扩展门禁额外检查finite、dirty-C覆盖和两端哨兵。NaN的比较可能不更新max_error，所以必须独立查finite。

单次调用一个kernel、使用caller stream；无指针缓存、排序或格式转换，无host端读取设备nnz，无scratch分配，无第三方SpMM/GEMM。可选ns_spmm_fused_mask保持模板no-op，未计入成果。

---

# 2. 分派与线程负责的输出

输入条件 / block / N tile / 实现

B/C 16B对齐，N%4=0，128≤N≤256 / 64×4 / 256 / wave64 vector4+p4

同样对齐，N≥512 / 64×4 / 512 / wave64 dual float4+p1

同样对齐，256<N<512 / 32×8 / 256 / 原dual float4+p1

同样对齐，N<128 / 32×8 / 128 / 原small vector4+p4

其余N≤256 / 32×8 / 64 / 原Regs2+p4

其余N>256 / 32×8 / 256 / guarded FP64 / coop fallback

图：whole-wave路径的行与列映射。block含四个wave，各处理一行。

float4的起始j为4倍数；N%4=0与16B基址共同保证向量访问有效。偏移4B走标量，偏移16B仍可对齐。whole-wave dual4第二组独立检查j1<N。N512从原两个列tile变为一个；aligned N260/N320回原32-lane dual4，避免不足一个512列tile的已观察回退。

Group32标量fallback一wave含两行，width32 shuffle隔离行组。M/N尾线程屏蔽无效B/C访问，但仍参与需要的元数据通信和CTA同步。

---

# 3. readfirstlane 的实际 ELF 证据

block.x=64使同wave的threadIdx.y与row_index相同；在输出列mask之前调用__builtin_amdgcn_readfirstlane，向编译器显式表达wave共享行号。CSR的row_ptr、ci和value随后可走标量寄存器与标量读取；B仍按lane的输出列gather。

实际gfx906 kernel / VGPR / SGPR / LDS B / private B / 静态指令

wave64 vector4 / 26 / 32 / 0 / 0 / 147

wave64 dual4 / 22 / 24 / 0 / 0 / 155

guarded FP64 wide8 / 41 / 62 / 18464 / 0 / 2186

ISA来源为reviews/matched-actual-isa.json及绑定的真实提取日志。它提取的是matched完整计时入口，不是单独probe。生成器逐版核对source、normalized flags与binary SHA；本次最终matched ELF与冻结及此前提取对象逐字节相同。

候选 matched ELF：b1c750316ed49c387d6d79caa14c4ceb0d1cf83b3aa63bd27a8ba80dc4c43e0a

control matched ELF：2338674549b16642a4e22fc312f51ef84a695367baf8b45dd573935e3348b686

vector4/dual4实际指令含v_readfirstlane及s_load_dword/x2（vector4还含x4）。仅出现s_load不够，kernarg也通过标量指令载入；地址数据流审计必须区分参数与CSR循环。

静态VGPR/SGPR、LDS与指令证据不直接证明动态occupancy、cache命中或HBM流量。新实现同时改变行组、tile与元数据路径；未做完全隔离三因素的消融，不能把全部收益归因于SGPR。

---

# 4. 孤立重行：分段、同步与回退

宽标量kernel每CTA八行，先统一检查当前CTA总nnz；总数<1024就执行原cooperative路径并在第一处barrier前退出。否则发布八行长度、同步，并选最大行及次大行。

最大行度≥1024且≥4×次大行度才拆分唯一owner。成簇重行往往拒绝；它解决CTA内孤立重行，不是跨CTA全局负载均衡。其他行由原slot按原FP32顺序计算。

第s槽处理[begin+floor(degree×s/8), begin+floor(degree×(s+1)/8))。边界相接、无遗漏，size_t防止中间乘法溢出；M尾槽仍协助owner，不能提前从kernel返回。

各slot累加八个double partial，同时累计绝对乘积量，向LDS发布后第二次同步。owner按固定segment顺序归约并唯一写C；非owner此后退出，没有后续CTA barrier。

LDS为16384B partial+2048B绝对量+32B长度，共18464B，实际ELF notes再次确认。即使guard拒绝，kernel静态LDS和最大寄存器分配仍存在；不能称fallback零开销。aligned路径为另一个kernel且LDS为0。

有限FP32操作数先转double再乘，乘积可精确表示；double加法顺序仍可能改变checker参考。差异界E=4×eps_double×degree×sum_abs，再加双方转float的舍入及次正规项；bound≤0.0005才接受，其他输出按原p顺序double重算。

0.0005小于0.001绝对容差底线。推导依赖合法有限输入、IEEE操作和冻结的不重关联编译配置；不宣称任意有限CSR的所有原FP32回退都满足checker。

---

# 5. 数值反例与正确性门禁

同实例实际门禁 / 库存 / 结果

官方完整入口：control / candidate / 18/18与18/18；各6项性能

扩展套件：control / candidate / 各111 static / 56 dynamic / 90 offset / 4 stream families

guarded 数值正例 / 22/22

ungated 数值负控 / 6次预期FAIL / 16次PASS / exit1

阈值与尾CTA / 24/24

新解压包运行 / 编译及独立审查PASS / 18正确性 / 6性能

真实反例是2^100、-2^100与1跨段分布：无门禁分段结果0，而原p顺序参考1。另有尾行4097、巨大精确double乘积；三类各正反两序，共六次明确FAIL，max_error=1、容差约0.0011，finite与哨兵仍通过。

保留负控exit1及全部22条观察，不能洗成成功；它说明误差保护在可触发反例中确有作用。正例覆盖FP32消失小量/溢出、FP64抵消、未排序重复列、cluster拒绝、尾行与次正规转换。

边界覆盖degree1023/1024/1025，最大/次大比率边缘255/256/257，以及M7/8/9/17。case逐条finite、guard、input unchanged与reference核验。

每项最终数量取自交付JSON，并核对绑定原始日志与保存退出码；控制与候选同实例的独立门禁不能由旧Z100失败、历史Z200结果或parser synthetic自测替代。

---

# 6. 公开六例与 N40 敏感性

图：final event公开六例；N40原样保留但不归因优化，竖线1.0为持平。

公开case / 中位比值 / delay % / 六对范围

Block N256 / 0.96573x / +3.55 / 0.944..0.976

Extreme N512 / 1.46323x / -31.66 / 1.459..1.467

Longtail N256 / 1.33768x / -25.24 / 1.326..1.365

N40 (路径未改) / 1.62796x / -38.57 / 1.013..1.931

Uniform N256 / 1.16766x / -14.36 / 1.167..1.170

Uniform N512 / 1.31504x / -23.96 / 1.314..1.316

保守解释采用预声明的去N40五例GM=1.237529×：吞吐提升23.75%，等效延迟下降19.19%；六个pair GM范围1.235040..1.240107。完整六例GM=1.295398×保留，两项均过冻结1.05门槛。

N40代码路径未变，表观速度比从1.013到1.931；不能把其贡献算成确定的新算法收益，时序波动的具体成因未测明。block六对均慢、中位+3.548%是明确代价；不能因GM通过而隐去。

正delay表示候选更慢。速度比x的吞吐提升是100×(x-1)%，延迟下降是100×(1-1/x)%，不能混用；保留全部pair与独立first/steady wall口径，不删不利轮次、不混入框架naive baseline。

---

# 7. 冻结后新 holdout 二十例（1/2）

冻结后新holdout case / M / K / N / 中位比值 / delay %

dh01_n1027_isolated24773 / 101/431/1027 / 7.3060x / -86.31

dh02_n259_isolated8191 / 107/199/259 / 7.2175x / -86.14

dh03_n192_dense_sorted / 129/1151/192 / 1.2302x / -18.71

dh04_n256_dense_unsorted / 137/1409/256 / 1.2313x / -18.79

dh05_n192_dense_unsorted / 145/1409/192 / 1.2393x / -19.31

dh06_n256_dense_sorted / 153/1151/256 / 1.1772x / -15.05

dh07_n256_clustered701 / 281/1123/256 / 1.2917x / -22.58

dh08_n127_small_scalar / 173/331/127 / 0.9666x / +3.46

dh09_n320_midwidth / 193/587/320 / 0.9990x / +0.10

dh10_n768_wide / 199/269/768 / 1.2434x / -19.57

新holdout等case GM=1.462884×；最差例为dh08_n127_small_scalar.bin，中位delay=+3.46%。source、guard、dispatch及6对×200协议先冻结，再生成新seed输入并首次测量。

旧轮十二例已经用于设计，只能合入exposed tuning22；本页起的二十例使用新独立seed，不能把同名旧文件的成绩复制过来。

---

# 7. 冻结后新 holdout 二十例（2/2）

冻结后新holdout case / M / K / N / 中位比值 / delay %

dh11_n263_isolated1023 / 109/211/263 / 1.0046x / -0.46

dh12_n781_isolated1024 / 117/257/781 / 6.9197x / -85.55

dh13_n288_unsorted / 113/431/288 / 0.9999x / +0.01

dh14_n352_sorted / 211/601/352 / 0.9981x / +0.19

dh15_n384_unsorted / 281/773/384 / 0.9955x / +0.46

dh16_n448_sorted / 139/587/448 / 1.0009x / -0.09

dh17_n480_largeM / 2049/513/480 / 1.0001x / -0.01

dh18_n512_newwide / 273/1021/512 / 1.2354x / -19.05

dh19_n640_sorted / 309/701/640 / 1.0931x / -8.52

dh20_n516_tail / 317/683/516 / 1.1940x / -16.25

新面板含孤立重行、排序/未排序、cluster、小标量、degree1023/1024边界及N288/352/384/448/480/512/640/516；用于核验中宽分派边界的泛化，不代表hidden分布。

输入逐文件SHA与CSR合法性保留；reference元数据按原p显式double相加核对。首次测量后不再改本轮source/guard/dispatch；重测同一面板也不能再次称作未暴露holdout。

---

# 8. 全 case 与每个 pair 的回退审查（1/2）

case (P公开 / H留出) / 中位delay % / 慢pair / 6 / >10% pair / 比值min..max

P Block N256 / +3.55 / 6 / 无 / 0.944..0.976

P Extreme N512 / -31.66 / 0 / 无 / 1.459..1.467

P Longtail N256 / -25.24 / 0 / 无 / 1.326..1.365

P N40 (路径未改) / -38.57 / 0 / 无 / 1.013..1.931

P Uniform N256 / -14.36 / 0 / 无 / 1.167..1.170

P Uniform N512 / -23.96 / 0 / 无 / 1.314..1.316

H dh01_n1027_isolated24773 / -86.31 / 0 / 无 / 7.289..7.371

H dh02_n259_isolated8191 / -86.14 / 0 / 无 / 7.204..7.220

H dh03_n192_dense_sorted / -18.71 / 0 / 无 / 1.219..1.236

H dh04_n256_dense_unsorted / -18.79 / 0 / 无 / 1.223..1.235

H dh05_n192_dense_unsorted / -19.31 / 0 / 无 / 1.233..1.249

H dh06_n256_dense_sorted / -15.05 / 0 / 无 / 1.167..1.201

H dh07_n256_clustered701 / -22.58 / 0 / 无 / 1.255..1.300

每pair delay=100×(candidate/control-1)；表中列出六对中的慢pair与>10%延迟pair，不用总GM掩盖局部退化。完整control/candidate时间和逐pair值保留在独立JSON与raw log。

---

# 8. 全 case 与每个 pair 的回退审查（2/2）

case (P公开 / H留出) / 中位delay % / 慢pair / 6 / >10% pair / 比值min..max

H dh08_n127_small_scalar / +3.46 / 3 / 1,3 / 0.870..1.039

H dh09_n320_midwidth / +0.10 / 4 / 无 / 0.997..1.010

H dh10_n768_wide / -19.57 / 0 / 无 / 1.210..1.261

H dh11_n263_isolated1023 / -0.46 / 0 / 无 / 1.004..1.005

H dh12_n781_isolated1024 / -85.55 / 0 / 无 / 5.764..6.962

H dh13_n288_unsorted / +0.01 / 3 / 无 / 0.996..1.004

H dh14_n352_sorted / +0.19 / 4 / 无 / 0.993..1.010

H dh15_n384_unsorted / +0.46 / 5 / 无 / 0.995..1.009

H dh16_n448_sorted / -0.09 / 2 / 无 / 0.993..1.004

H dh17_n480_largeM / -0.01 / 3 / 无 / 0.997..1.006

H dh18_n512_newwide / -19.05 / 0 / 无 / 1.203..1.269

H dh19_n640_sorted / -8.52 / 0 / 无 / 1.078..1.101

H dh20_n516_tail / -16.25 / 0 / 无 / 1.179..1.200

面向冻结的重复SpMM event主目标，公开去N40五例GM1.237529且6对稳定，fresh20 GM1.462884。保留block+3.55%、N40冷首+9.59%（3对>10%）与serial wall+3.49%的真实代价；N40event异常不归因优化。N127顺序相关、N320近持平，N260动态无pair>10%。不以hidden未知权重掩盖成本；首次调用敏感场景保留553回滚。

N127保留原small-scalar路径：中位delay +3.458%，六对delay%为-3.71, +14.90, -3.49, +11.90, -2.10, +9.68。AB三对改善、BA三对回退，属顺序相关观察，成因未测明；两对>10%仍保留，未当作六对持续退化。

每个曾变慢的event及辅助case均须在交付决定给出明确理由；缺一项就拒绝authoring。已冻结规则拒绝无法解释的六对均>10%回退及持续N260 dynamic帧>10%回退；未知hidden权重不能为持续回退自动辩护。

---

# 9. Cold / serial / dynamic 的独立作用域

独立wall scope / case / 六对中位比值 / >10% pair

first / N40 (路径未改) / 0.91253x / 0,3,5

first / Uniform N512 / 1.12379x / 无

first / dh01_n1027_isolated24773 / 6.31430x / 无

steady / N40 (路径未改) / 0.96625x / 无

steady / Uniform N512 / 1.28569x / 无

steady / dh01_n1027_isolated24773 / 7.06327x / 无

dynamic / deep_dynamic_N260_0 / 1.00358x / 无

dynamic / deep_dynamic_N260_1 / 1.01259x / 无

dynamic / deep_dynamic_N260_2 / 1.00140x / 无

dynamic / deep_dynamic_N260_3 / 1.01882x / 无

三项独立等case GM：first=1.863887×；steady serial=2.062584×；dynamic first=1.009072×。未合入主event指标，未冻结这些scope的性能通过阈值。

N40 cold-first六对均慢，中位速度比0.912532×、延迟+9.585%，pair[0, 3, 5]超过10%；serial-wall六对也均慢，中位延迟+3.492%。这是保留方案的实际代价，不与N40 event表观收益抵消；较大module只是未验证的成因假设。

cold first是新进程首次ns_spmm加requested非默认stream wait，加载、runtime/init、allocation、H2D与检查在外。steady是first后5次warmup及200次serial call+wait的中位数。

dynamic是同地址四个N260更新帧，各200次外部upload/poison/sync后的首次operator+wait，不用HIP events；准备与核验在外。48个进程、冷7416次验证及动态9600次测量验证由原日志解析器完整核对。

N260四帧已恢复原dual4，本轮各帧中位近持平且24个pair均无>10%延迟，旧约41%持续回退未复现；仍保留小幅反向pair。面向冻结的重复event主目标接受量化首调用成本，首次调用敏感场景保留553回滚；不以未知hidden权重或综合GM掩盖成本。

aux ELF未列入acceptance-freeze，而是由成功build bundle与measure逐字节receipt绑定。dynamic日志没有reference_inf；parser检查finite error≤所记录tolerance，不能宣称独立重算非零帧全部global tolerance。requested-stream功能依赖仍由stage3门禁支持。

---

# 10. 同实例环境与复现计时协议

环境字段 / 真实接受实例记录

instance / Pod / 88892319-d854-4fde-b474-c5b48af3f5fb

Pod / cgrp-rd5juhy3-7655ddb6f5-sf7fd

card / target / Z200SM_80

arch / gfx906

wavefront / CU / 64

compute units / 64

DTK / 25.04

HIP library / 6.1.25065

接受证据来自10月16日北京时间08:12至08:41的运行；主测量与辅助测量前后Pod UID、源码和ELF一致。17:25查询时平台已创建另一Pending Pod，未沿用旧就绪结论。归档日志未直接回传UID，其实例关联依据紧邻前检查及唯一Pod路由；归档计时不计入主指标。

两侧受保护相同evaluator/header/CMake，-O3、C++17、gfx906/gfx926/gfx928/gfx936，相同DTK LLVM选项，无fast-math。每版raw flags含不同include目录，规范化仅替换构建源码目录，再校验共同flags SHA。

主指标完整ns_spmm event call：5warmup，default-stream HIP events，C偏移16B及两端哨兵，计时前后完整double参考与finite核验。naive baseline不计时，baseline相关字段为null。

六对AB BA AB BA AB BA；每对两独立进程，两侧固定相同case顺序，每process×200。每case先取六个control/candidate比值中位，再按case等权GM。source、wrapper、matched CMake、flags、actual ELF、data和protected manifest严格绑定。

---

# 11. 失败机制与包内复现

历史筛选机制 (不是final) / 公开screen GM / 处置

CSR NT load / 0.994124x / 无净收益；hint语义与代码生成须分开

N tile分相 / 0.874065x / 额外launch计入；N512回退

ordered p8 / 0.836010x / 依赖/寄存器成本抵消预取

dense-K LDS / 0.663230x / 未排序CSR的游标等待/回退global

broad coop float4 / 1.052861x / 跨case回退，N40波动影响总GM

旧421虽有公开GM 1.194623×与旧留出GM 1.794457×，仍因N320约13%和N260 heavy dynamic约41%的六对持续回退而拒绝。本轮仅以通用宽度条件恢复aligned 256<N<512的原dual4；未改旧轮源码、guard、freeze或成绩。

这些数字由历史screen JSON读取，单独标为筛选证据，未进入最终主指标。失败说明当前具体实现没有净收益，不证明所有预取、共享或dense tile在硬件上不可行。

gather-only改XOR会改变指令、依赖及寄存器，不能称内存地板；same-nnz行均匀化同时改变行边界和cache，不能唯一归因于负载。空kernel的其他测次也不能作为可普遍扣除的launch常数。

实卡新解压运行的是冻结源码source-check ZIP；最终含PDF和文档ZIP另行封装，须校验其代码、验证器和数据与已测源码包逐字一致。先python3 scripts/reproduce.py verify，再./build.sh --out <新目录>；每次结果独立保存。

配对命令：python3 scripts/reproduce.py paired --panel public --data-dir <官方数据目录> --out <新目录> --pairs 6 --iters 200；holdout命令更换--panel holdout并省去--data-dir。gates在独立--out目录重放数值/动态/offset/stream。

public便携命令直接执行原evaluator，逐进程检查18正确性与6性能；框架naive baseline不同于本报告553控制。复现新结果不得拼接到旧screen或本次final六对。

---

# 12. 模拟答辩：十六个代码问题

## 每次抽三问，先回答，再在源码/真实日志中定位

1. C=A×B的形状是什么？文件M,K,N如何变为API M,N,K？

2. 给一行CSR，现场手算C[r,j]；重复列和空行如何处理？

3. N512、lane37的两组float4负责哪些列？为何N260现在走原dual4？

4. N40/124/128/256/257/260及4B偏移各进入哪个dispatch？

5. readfirstlane何时合法？在block(32,8)直接使用会错哪半行？

6. 怎样从actual matched ELF区分kernarg与CSR的s_load？

7. p4预载与多个partial sum有何区别？是否保持更新顺序？

8. 为什么两个FP32数的double精确乘积仍不保证归约安全？

9. difference_bound包含什么？为什么0.0005不依赖全局norm？

10. degree与最大/次大条件选谁？cluster为何通常拒绝？

11. degree1031的八段边界如何写？谁唯一写owner输出？

12. 两处barrier为何不死锁？M/N尾线程能否提前return？

13. 18464B LDS来自哪些数组？guard false能免去静态成本吗？

14. dynamic/offset/非默认stream分别检验哪种失败机制？

15. event / cold-first / serial / dynamic-first各计入什么？

16. 对真实回退如何解释？为何六对GM不能推断hidden评分或获奖？

完整study/模拟答辩.md按16问提供手算、应答要点及追问；最终源码与证据以包内冻结d429及final JSON为准。不得背screen数字冒充最终结果。

最后五分钟：沿aligned N512跟踪ns_spmm→whole-wave；再换非对齐N513孤立重行，走guard、partial、barrier、bound与重算。打开一份raw log解释改善与回退各一项。

---

# 13. 八节点学习路径与结论边界

节点 / 读代码与练习 / 口头通过标准

1 CSR/形状 / ns_spmm.h、loader、cpu_ref；手算两行 / 维度顺序、B/C地址、空行重复列

2 owner/tile / wave64 vector4/dual4与wide scalar / 画M/N尾与每输出唯一owner

3 dispatch / ns_spmm与各launch；改变N及offset / 当场分类全部路径、指出caller stream

4 SGPR/ISA / readfirstlane、actual ELF数据流 / 区分参数/CSR载入、静态/动态证据

5 数值保序 / p4、checker、FP32/FP64反例 / 重现抵消、容差、NaN漏检

6 guarded重行 / select_owner、两barrier、bound / 手算8段、解释LDS成本及double重算

7 动态/stream / 同地址更新、offset、两流依赖 / 说明每门禁检验的失效模式

8 实验/交付 / raw六对、GM、freeze与manifest / 复算一例与GM、解释回退和未知范围

study/学习路径.md每节点包含前置、读代码、手算、动手和口头标准。按读→手算→独立副本练习→口述推进；官方输入、evaluator、冻结源码与交付包作为只读。目标是现场独立解释代码和证据。

本报告证明冻结实现于记录实例/输入面板、指定compiler与计时scope下的工程结果。没有测量动态occupancy、cache hit或完整HBM流量；没有证明硬件理论上限；没有官方hidden形状、权重、分数或对手成绩。

FP64仅用于wide scalar中满足孤立度条件的owner；普通回退仍是原FP32。任意强抵消/非法CSR不在通过门禁所证明的全域保证中。不同card/image/compiler需重新建证据链，不能沿用本次结果。

复现索引：acceptance-freeze.json；evidence/final-paired-independent.json；evidence/final-auxiliary-independent.json；evidence/final-delivery-decision.json；evidence/matched-actual-isa.json；真实run.log/exit-code与全包manifest。

源与guard在新holdout前冻结，最终依据实际六对、全case回退审查和独立门禁作交付决定。旧控制与旧交付保留以供回滚；本报告不把工程目标与获奖保证等同。
