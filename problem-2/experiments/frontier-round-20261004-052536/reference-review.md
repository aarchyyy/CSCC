# suggestion 访存报告独立审计

审计对象为 `feat/p2-solution` 的 commit `f93a0a3a98ec3645778d13135ef970ea3ec76e8d`，目录 `/path/to/workspace/Desktop/先导杯/CSCC/problem-2/experiments/20261004-mem-mechanism`。已完整只读 README、五个 hwprobe、五个 run script、五个 raw probe 和 ds_stats/raw stats；本地18个目录文件逐字与该分支git blob一致。正式 `第二题/测试代码/solution_template.hip` 的本地SHA确认仍为 `55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0`。只写本临时审计，不改原建议/任何代码，不运行GPU或远程命令。

结论：**该报告值得保留为若干访问响应的参考，不能接受其“补齐所有unknown、现状全局最优、唯一剩余方向”的结论。** 有实际探针实现错误、baseline错位和不完整数值门禁。最有价值的新线索是“连续行组和跨行B共享值得保持”，不是排序重算。建议继续原优化框架，优先测试**原p累加顺序的B staging**与**保持连续行的R2/R4真实kernel响应**；先独立实验，不据此改正式版本或沿用文档给的case开关。

## 保留哪些证据

1. raw/probe1的设备API报告64CU、wave64、L2CacheSize=8388608和64KiB shared/block，与既有机器记录一致。10.27TF/s、683.2GB/s read、646.5GB/s copy、1MiB循环读2228GB/s是特定探针的观测值，可作本机响应参照；后文给出不能升级为硬上限的原因。
2. probe4连续/跨步vector4内核在源码层面只改row表达式，完整body一致（hwprobe4:65/99；共同grid/block :298–299）。所测block出现约0.54×、longtail约1.08×，强烈反对无条件全局跨步映射。该响应同时改变wave内行组合、CTA寿命、cache局部性，不能单独认定B物理读流量变化。N512两例在这里测的是vector4副本，不能称整个正式dual4组合都测过跨步。
3. probe4真实uniform2048的dual4 p2/p4分别0.839×/.814×，与深度轮同类展开负收益方向相符，值得降低重复同一展开的优先级。VGPR31→35→40与变慢共现；未测occupancy/stall，不能证明寄存器导致，更不能宣布所有展开/layout都最优。当前deep-round实验已经比该单case更完整。
4. probe4同数据N256的vector4胜dual4、N512的dual4胜vector4，是这些端点和这两种具体布局的证据；没有覆盖N260/264/384/516或偏移guard，不足以证明阈值256全局最优。保留既有阈值有实际依据，但不是“禁止再研究”的证据。
5. probe3/5访问图改变与每行排序的时间响应支持研究B供数局部性。只支持这些有限构造/内核的响应，不是正式当前SpMM的速度上界；尤其CPU排序成本未计入、算术顺序也改变。

## 必须纠正的实现和数据问题

**probe1/2的dual4 proxy连CT256也错误。** hwprobe2:58写 `j0=(blockIdx.y*32+lane)*4`，每CTA只前进128列；而CT256调用方grid只给两个列CTA（:241）。j1=j0+128不是单独问题，真正遗漏了j0的256 stride。N512、CT256下两个CTA的B float4读覆盖仅0..383，共128列逻辑读重复，384..511完全未读；C只在每组j起点写单float，因此有32个相同C位置被两CTA并发写。这在hwprobe:89及其tile256调用也存在。我用本地整数枚举确认：512次逻辑列读仅384个唯一列，128次proxy store仅96个唯一位置。README:390–393/raw probe2:48–52“CT256的R扫描仍有效”不成立。其R2/4/8/16只能作为错误proxy的响应，不能排除真实SpMM的波量化、CTA形状、尾部浪费。

**probe2仍没有隔离cache容量。** hwprobe2:195–198每K重新调用make_synth，seed随K变化；Fisher–Yates的合法列范围、每行512/K密度、ci/val和B内容都随K改变（:85–103），不是原访问pattern只放大驻留体积。该混杂与此前deep K sweep拒绝“纯容量”的理由相同。raw probe2还有源代码未扫的K65536（源码max32768），K8192精确时间缺失；K16384的0.678ms与879GB/s不匹配，按524288×256×4逻辑字节重算应约791.845GB/s。R块数按M2048/N512/CT256应是2048/1024/512/256，而raw写约2180/1090/545/275。不能使用这些整理后的近似记录定量定位8MiB拐点，需原完整stdout/对应源码和binary身份。

probe2合成长尾因per=min(per,K)少了约一半nnz的问题，README已经承认；认可其弃用，不将它再引用为负载均衡证据。

**probe3“只改变排列顺序”不成立。** :167把每个ci替换为全局p%1024；每行512项时，偶数行固定0..511，奇数行512..1023；随机路径每行使用各自随机列集合。两者全局唯一B行数均1024，不等于相同每行列集合或跨行共享图。这个构造同时改变行内访问顺序、列集合和跨行同步/复用。2.37×不是“全部来自随机性”的隔离值。全0/64列还改变实际工作集和复用。k_v4_sz不读val、只把四个acc求和存单float，不能给正式完整FMA kernel严格地板。U=1的打印时间与GB/s来自两次独立timeit(:204–205)，也不应配成同一测量值。32位/64位一对0.98×只能表示这个简化内核和这个小shape没有可见收益，不能无条件移除正式安全size_t。

**probe5 N512 baseline错位。** sorted/original/bucketed全部调用k_v4（:181/:186/:208），因此1.8981→1.8138ms、净0.965×是vector4家族的结果；当前55363在此shape用dual4，raw自己记录ns_spmm=0.8952ms。它没有测“排序后的当前dual4只涨1.05×/净0.965×”，故不能据此宣布当前N512接近家族上限。README每case现状还混入旧p4_control的1007.1/134.2us，同时标成当前dual4；最终当前candidate实际是893.684/115.028us。表中1007.1us与960GB/s也不是同一次逻辑字节/时间计算。

**GPU bucket未验证正确性。** hwprobe5:183–184唯一D2H/maxdiff检查的是CPU sorted，bucket循环:199–212完全不读输出、不比较、无失败门禁。9.06e-6/4.77e-6不能转用为atomic bucket正确性。bucket内atomicAdd决定不稳定顺序(:120)，每次次序可能不同。probe4/5的maxdiff还会忽略NaN（NaN差不满足d>m），非零误差不让程序失败；数值相等也不证明bitwise（例如+0/-0）。没有CPU double、finite、dirtyC/guards和流门禁，不能通过正式验收。

**“桶数不影响耗时→显存流量主导”不成立。** 实际每次都是k_bucket<1024>(:205)，标称4/16/...1024桶都初始化两个1024项数组，thread0串行前缀也固定扫1024(:104/:112–114)。固定前缀/原子与调度都是混杂。逻辑ci/val访问也约20B/nnz（两读ci+一读val+写ci/val），不是报告下界所用约32B/nnz；更不能以683GB/s除逻辑量得物理显存严格下界。这里“4.4倍待挖空间、1.27×上限”均只是未经支持的成本模型。

**bucket+SpMM净值不是逐调用端到端值。** 先连续50次bucket，后连续200次SpMM，再把两批均值tb+tk相加(:207–208)；没有每次bucket→SpMM完整链路计时，跨kernel/cache顺序不同，也没有工作区allocation/free或接口生命周期的完整成本。独立外部预分配的工作区不能直接等价于没有workspace参数的ns_spmm内部实现。单kernel LDS方向可以避免这个API问题，但它还没有实现/计时。

ds_stats的口径也需收窄：源码只把严格递增行计为sorted，非严格递增但有重复的行不加sorted；重复数只对单调不减行累计，乱序重复列完全漏计（ds_stats.py:46–53）。raw定义却说单调不减和所有行重复列，因此不能据该脚本输出排除合法重复列。上述独立列集合/窗口统计不依赖这段统计。

## 所谓硬常数与旧counter unknown

683.2GB/s只是一个1GiB read kernel、固定grid/batch的逻辑读率；不能把一个可达点当所有访问的物理HBM上限。B等效字节=nnz×N×4是“无复用逻辑字节”，不是已经测出的HBM字节；超过683不构成“完全由L2供数、HBM已排除”的证明。按逻辑吞吐解释复用是合理假说，饱和程度及完整物理读量仍未知。

7.770us对应hwprobe:170/180–181的1536 blocks×256线程empty kernel、2000次event batch；README:420却说50次。正式N40 grid仅32个CTA，一次ns_spmm+wait/首调用还有不同host/runtime边界。大型empty grid可能包含CTA调度成本，单批enqueue也包含CPU供给效应；不能作为所有调用的硬地板，不能计算N40绝对1.47×上界。

小working-set读循环不是纯L2隔离：固定1536×256，n4小于总线程数时活跃线程/CTA随working-set变化，passes=256MiB/size也随之变化(:217–225)，可能改变依赖链、寄存器复用和cache层级。没有提取实际ISA证明每个逻辑pass都执行global load、没有CPU输出核验，也没有分离L1/L2或TLB。可接受working-set响应曲线，不能把1MiB的2228GB/s当独立L2硬件带宽常数。

原deep-round counter-calibration边界保持：FetchSize尺度近4倍但绝对读量仅logical约1/4未解释，不能补乘4；VALUUtilization是active lane比例，非GPU忙碌；L2约50%缺区分力；CSV arch_vgpr与actualELF口径不同；dual4 M2048 Fetch报告反而增加14.16%。此报告没有新的可靠counter采集、动态occupancy/stall测量或原计数单位校准，故没有补齐这些unknown。实际ELF资源在既有原计时binary上提取的证据强于另编同源.s的资源匹配。

## 来源与测量可信度边界

raw文件是会话输出整理/手抄且包含近似、解释、部分缺行；没有原子log/command/exit三件套、exe/data/source SHA、六对ABBA的原值，不是本轮final证据同等级的raw。五个脚本均set-u而无set-e/pipefail，编译后只检查旧exe是否存在，可在compile失败后运行旧binary；run_probe2/4末尾提取还会成为整个远端块的返回值，不能由最终EXIT=0证明GPU计时binary刚编译成功。此处不执行这些脚本。

脚本用hipcc -O3 -std=c++17单gfx906，而正式冻结CMake含-O3/-DNDEBUG/-std=gnu++17、四架构及两个amdgpu mllvm开关。单gfx906本身不证明错误，但“官方exact同编译口径”未经实际flags/ELF核验。小N40 probe的18.6us也与最终正式11.4us有明显口径/环境差；不能取两边数值拼地板或总分。

公开6+8dynamic不走coop/Regs2是正确的局部路由观察；称其“死代码”错误。新holdout的N259/511/769/1027、偏移N260/384/516、原56dynamic和numerical14都使用/保护这些路径，已晋升选择也以它们正确性和泛化为必要条件。主public指标只含6case的无权配对几何均值是我们的冻结代理指标，不是已知官方权重。不能据此关掉合法fallback或只按数据名N40/block屏蔽新机制。

## 独立确认的共享量与两个优先机制

直接读取正式bin重新计算（无GPU）：block SHA `526e73762c66c7a8f01eac3eb0b3dfe30663c0f4714556c13f0c50fe164c73fa`，128个连续8行组全部列集合相同；整组unique-entry复用中位数8×，连续p8窗口平均也8×。uniform1024 SHA `79b24bf242410d2e4edaa7f1e87b2f4e9756b1e5da226dc18602c0bceca65cf2`，整8行集合复用中位数4.015686×，但**原p序p8窗口平均只有1.027799×**。longtail SHA `ac5f096e011df7e53d60af3a0641880453723b117bbe3d93c44ba95384a268d1`，p8窗口1.031124×；热行确是0..50共51行，占59.99847%，最长617/中位22。这些统计以每组各行最短长度前的p8块汇集entry/unique计算，只描述该窗口，不当物理带宽。

**优先机制1：保持原p算术顺序的B staging/去重读取。** report的跨整个k-slice约4×复用不能直接套到短p-window（uniform只有约1.03×），所以不要押注所有dense随机输入有4倍短窗口共享。更有依据的是保持连续行组，块内按ci去重/协同fetch有限B窗口，保留原p索引映射，每输出严格按原p序消费权重×B。它区别于按slice重新累加，也区别于只搬CSR。先考察P8/P16的global-load节省、LDS/同步/搜索成本；block存在8倍窗口重复，是优先观察case，uniform/longtail是负对照。另一种同一机制的探索是当K×column_tile能放入LDS时整块B panel预载，允许多行复用但仍按原CSR顺序读其LDS条目；它可能更适合均匀随机，但付所有K的预载和较小列tile成本，不能预设获利。

验证必须在正式55363作为control、相同flags的完整ns_spmm中计入preload/去重/同步，比较真实public6、结构/随机多seed、row/column重标号、tails/offset、动态/全数值gate。若只对block受益，也只能由每call可证明的一般共享条件在kernel内选择safe路径，不能按case身份切换；新判断开销必须在非共享输入中完整计入。累加不重排则仍用已冻结loss/overflow/cancellation门禁；发生NaN/guard/容差失败即拒绝。

**优先机制2：连续行的真实R2/R4 CTA布局响应。** R扫描未被有效排除。仅对原vector4+p4保持完整FMA、float4 store、每lane输出/原p序，用row=blockIdx.x*R+threadIdx.y，比较R2/R4/R8；宽dual4与scalarfallback先保持现状。它增加longtail热行CTA分布同时保留相邻行列结构，避开报告跨步映射把相距128行塞进同wave的混杂。以51个连续热行、N256两列tile计，R8热CTA约14、R4约26、R2约52，提供可解释的并行响应预期；这不是6.4倍关键路径承诺。R更小也可能削弱跨CTA cache复用、增加CSR读取/调度，应重点观察block、uniform、N40和N128 dynamic，不只longtail。

两机制各做单变量源diff/实际ELF资源及correctness gate，单次50初筛只筛方向，正候选再做六轮同case200配对、完整call+wait/first更新、冻结后新holdout，不能按此已暴露reference数据继续选guard。组合只在独立收益成立后做。无需先投入完整排序/桶化或追加黑盒profiler；当前控制响应与机器码更能回答是否值得移植。

## 放弃或低优先级

不移植报告的slice-order fp32求和；当前deep已有同类跨段loss/overflow真失败，仅随机小误差不能支撑顺序变化。无条件全局跨步映射负收益强，放弃默认。全局不稳定bucket目前没有完整门禁/正式baseline/端到端收益，暂不投入生产实现。32位索引小shape proxy与裸dual4 p2/p4同类实验降低优先级，但不把有限负例当整类技术全局证伪。保留原guard/合法fallback，继续现有验证框架。
