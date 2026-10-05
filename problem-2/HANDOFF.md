# 第二题交接：最终冻结正式组合

2026-10-05最终结论：正式source仍55363c42…，不晋升frontier长行候选。q01六pair×200公开0.996460054×、新留出1.066650198×，收益集中于孤立长行2.349146×；补充六轮两empty持续退化+5.81%/+5.24%。全部正确性通过，233冻结文件/173triplet/13176原值独立核验。最终提交副本在原DCU干净构建18/18，实际test_spmm ELF和flags与冻结正式control相同。此次未改正式source或另外19保护文件。

交付入口 `final-delivery-20261005/submission/README.md`、`submission/report.pdf`、`study/模拟答辩.md`、`study/学习路径.md`；可提交ZIP在 `交付包/problem-2-final-20261005.zip`。最终研究判断见 `experiments/frontier-round-20261004-052536/RESULTS.md`、`decision.json`、`acceptance-review-independent.md`。当前已冻结，不继续调已暴露留出；若另开研究，使用新副本与新留出。下文是之前正式晋升的历史完整交接，仍用于解释正式实现和p4回滚。

2026-10-04。当前正式 `第二题/测试代码/solution_template.hip` 已原样替换为 `composite_r2p4_dual4_coop`，SHA **55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0**。本地best、冻结候选和真实DCU编译source相同。CMake SHA **16854971592e6722b1649be6b0289bb1d16dc45b116767b82a87d232ab62bd1a** 未改，另外19个保护文件不变。没有切分支、cherry-pick或合并vllm-test。

优先读取本轮 `experiments/deep-round-20261003-103108/RESULTS.md`、`results.json`、`promotion.json`、`RUNBOOK.md`、`evidence-map.md`、`acceptance-review.md`、`independent-final-acceptance.md`。指针 `experiments/DEEP_ACTIVE_RUN`。正式旧p4 SHA9ce92a...和原配置/旧README/HANDOFF保存在本轮control，不需回退更早的naive/vector4。

实际分派：Group32×Rows8/256线程；aligned B/C16且N%4==0、N≤256原vector4+p4保持；小fallback stridedRegs2+p4；aligned宽N双float4p1/tile256；其余宽N width32合作ci/value读取+Regs8原p累加。所有输出原p次序、fp32、size_t、传入stream、单kernel，无input cache/分类/额外分配/格式转换。输出越界lane不提前退出shuffle；wave64内两组隔离。fused mask原no-op，未实现。

控制/候选六轮独立进程×200、AB BA AB BA AB BA；主指标先每case六个同轮速度比中位，再等caseGM。公开固定precision **1.0436205×**（各轮1.039672–1.047626）、随机 **1.0445682×**、原单文件三位小数入口 **1.0443735×**。两个N512 uniform/extreme为1.126794/1.166412×；未改四项GM0.995726，longtail约慢1.27%，N40三口径0.996001/0.998098/1.000000，不能用历史N40高值归因于新路径。

新16项调优1.358112×，新12项留出 **1.6101605×**，最差mh03 N96配对0.996148×；旧28回归1.635419×。选择/guard/指标在2026-10-04T03:49:06.585416+00:00冻结后才打开新holdout。旧8留出早已暴露仅回归；本轮12项现也已暴露，下一轮调参另建未访问留出，不改本轮选择文件。

两侧门禁：原公开每侧六次run_all各18/18；111静态/56同地址动态/90偏移/四stream组/14新增抵消溢出/6公开/16调优/12新holdout/28旧回归全通过。finite、guards、脏C和重复覆盖、空CSR/K0、重复无序列、超长行、非默认/延迟/双stream均覆盖。最终plan/日志/command/.exit完整，独立审计重算120计时进程、12门禁、7状态、12696原值，与冻结summary一致。

动态公开完整serial1.001865×（基本持平），扩展56帧1.658261×。每帧3repeat×6pair，不是200。唯一event持续flag为空CSR M9/K43/N260帧0.783581×、4/6慢>5%；instrumented wall0.899852×、3/6慢>5%；随后serial1.010294×。未删除不利值。另冻结first-dynamic-protocol，六对×200更新后首次direct ns+streamwait、原四帧/全56容量、9600输出全部核验：空帧1.065160×、最差pair0.981096、无5%flag；其余4.147212/5.134994/3.975386×。专项不含event/error API、循环/预热历史与原56帧不同，不解释原event原因，也不替换原主指标。

cold N40首调2–11ms高波动、配对0.921854×（3/6慢>5%）；N512首调0.983707×，没有首调加速证据。N512的200次steady完整调用1.098843×，六pair全部正收益。runtime/stream init、allocation、external H2D/dirtyC、first和steady各自保留。算子无内部预处理可被移出窗口；应用外部H2D全生命周期不属于本次稳态指标。

十八份诊断/候选见stage-ledger。相邻4标量布局和无条件wide p2/p4失败、dual4滚动p2不稳、LDS优势不足。splitodd虽在孤立长行局部7.4×，真实loss N257/N777误差1、overflow N257/N777 NaN/Inf四项exit1，已因数值失败拒绝默认，不能以公开PASS或外层诊断exit0洗掉。top2排程未实施，调度不能修复同类partial算术。

实际计时原四架构ELF：control EXE6b7434a4...、winner ee2fa36d...；两个gfx906 CO/notes/disassembly/input与source/flags SHA完整。vector4元数据及静态计数与p4一致；Regs2p4 34/26、dual4 31/20、coop26/44，LDS/private/spill0。不是动态occupancy或HBM证明。rocprof单指标64/256MiB校准完成：WriteSize吻合，Fetch约logical1/4映射未明，不乘4；VALU active-lane，L2~50%不归因于B。工具Fetch在M2048双float4反而+14.16%，不声称读量减少。

远程最终Pod baseline-858b58dd9b-t5ccf（每次自动发现），screen曾用hh79m、最早preflight q8vk5。设备Z200SM_80/gfx906/wave64/64CU，DTK25.04/dcc24.10 clang15、CMake3.26.3。容器 `/root/private_data/cscc-p2-deep-round-20261003-103108`，host `/work/home/scnros34z4/cscc-p2-deep-round-20261003-103108`。原scnet/dcu-run连接；只在同卡串行，不装/升级组件、不重置；结束GPU0%/49C/25W，无本任务GPU进程运行。

失败材料保留：早期objcopy未给OUTPUT改写构建binary发生在计时后，冻结初测副本fatbin/CO逐字节恢复proof十项通过，后续修复工具显式独立output、双SHA；两次AppleDouble冻结在任何新holdout访问前失败，最终排除._元数据且实际数量/SHA严格检查。四项说明性dataset metadata旧值未改bin，结构统计从CSR重算。source-manifest验证原package（历史template/CMA），protected-current才是正式p4，最终plan分别锚定两侧源码与flags。

已满足DEEP prompt稳定独立验收+合理组合的收敛条件，不是旧候选预算耗尽。完整原始证据在final-paired/qualified-coop6、first-dynamic-paired/n260-first6、logs/profiling/codegen-actual；源码包 `交付包/ns-spmm-source-20261004-deep.zip` 排除bin/ELF/rawlog/凭据，manifest逐条验证。其他卡、全成本库、在线格式/结构复用、数值安全长行新设计与真实官方权重排名未验证；保留这些研究方向，不宣称达到硬件上限。不写正式PDF。
