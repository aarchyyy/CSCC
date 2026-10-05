# Frontier round 20261004-052536

本轮对照是已正式验证的 deep composite，SHA 55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0。正式文件在新候选完成全部资格验证之前保持原样。参考审计见 reference-review.md；该目录中的结论只作假设，错误proxy不作否定证据。

## 冻结与执行

protocol.json 在首个性能测量前冻结；16个 tuning、12个新 holdout 的 spec / bin SHA 已存 data/manifest.json。holdout 在选型冻结前不运行。public 为原始6 bin，加原 run_all 内置与多模式共18测试。原 header/test/CMake/脚本由清单校验，同一release、多架构编译标志用于control和candidate。

执行路径：/root/private_data/cscc-p2-frontier-round-20261004-052536。原 scnet SSH，经 dcu-run 自动发现当前Pod；未重新安装DTK、未创建新实例。bootstrap包上传后仅创建此隔离目录。所有GPU任务由单个runner逐项串行，原始log/command/exit独占写入。源文件、输出二进制和实际flags都保留。

Screen为50次，不构成最终提升证据。流程：compile → 原111 static/56 dynamic/90 offset → frontier 324 shared-B gates → deep312 → partial216（从S07起）→ numeric14 → public18 → public6和tuning16正确性及50次screen。先测fullcols小/宽独立消融、完整tile行guard、sharedB p8/p16(只N128..256)、raw-stage p4/p8；连续行Rows4/2为补充OFAT。每个变体维持原p顺序，不做全局排序、不跨调用缓存、不读取hostCSR、不改接口。

候选若通过screen，冻结组合和guard后，必须进行6组ABBA×200、独立新holdout、既有回归和dynamic、cold-start；最终按等case几何平均与逐case回归评估，不能将一次测量或probe带宽当硬件上限。任何正式更新必须对应已资格验证的准确source SHA，并保留本轮control与此前deep交付包。

## 当前状态

2026-10-05续接：S08–S11已完成，S11原始包取回并完成实际ELF独立核验。shared-B、wavepair均未获得可靠的泛化保护；numeric p8重复显示孤立长行收益，但原p8空行诊断慢11%–15%，fresh更差。emptyfast恢复空行速度却留下混合短行退化；shortfast调优初筛1.094583x，ft09/ft11为1.802/2.347x，mixed513仍约慢7.7%，因此仅作为资格候选。

本次自动发现Pod baseline-858b58dd9b-n9vh7，Z200SM_80、0%使用、24W、edge47/junction49°C，隔离实验目录仍在。八目标构建正在执行，选型依据已写 selection-q01-before-holdout.json；尚未访问两组新留出的GPU/性能。q01完成6对×200、全部动态/冷启动/回归/留出后再决定是否保留正式版，另外复核已暴露的4个barrier诊断。以下旧阶段描述保留作历史记录，不代表当前状态。

q01冻结与运行已启动：`logs/final-build-q01-20261005.log`、`logs/final-freeze-q01-20261005.log`均exit0。冻结源、8目标、数据和协议后运行166 core任务（22门禁+144计时），另有7轮前状态；现已通过两侧所有22门禁并进入第一配对轮，两组留出由此暴露。最终目录为`final-paired/q01-shortfast-20261005`。不能以首次门禁通过视为性能合格；其后若改guard/源，这两组只能作回归。

S03–S07初筛已完成，正式源仍为55363c42。S01构建缺依赖、S02 AppleDouble计数失败、S03/S07后置分析命令失败均保留；这些失败不当作性能结果。S07六个版本的全部实卡门禁通过，包括新partial216；修正分析调用后已按原raw记录汇总，未重新挑测。S05/S06原始记录及actual binary由独立审计核验，保留短行退化与S06 longtail大回退。

同SSH在2026-10-04晚曾暂时无Pod，用户恢复后自动发现baseline-858b58dd9b-vl4dj，49°C/23W/0%、DTK25.04/dcc24.10，控制SHA一致，未创建实例或重置环境。S07包及six-target runner已在原隔离目录。最终工具八目标和CPU故障夹具在tools/selftests/，尚无最终选型/留出性能访问。

S07减小共享LDS的两个版本仍有约11%–13%短行退化，half版本实际共享结构退化更大；单纯给原kernel预留8448B LDS的诊断版短行一次初筛接近持平，不能把共享退化单因归结LDS。下一步独立测试物理wave64两行间完整CI验证+shuffle原始B的新机制，与长行raw-stage p8和LDS诊断对照；只有经过最终6对×200/动态/全新留出验收的准确SHA才可换版。


## 2026-10-05 最终冻结与交付

正式source55363c42保持，q01未晋升。core六pair×200、233冻结字节/173triplet/13176原值独立PASS；已预定aux六pair×200在两个empty持续退化，保留全部48值和empty513两个严重pair。RESULTS.md、decision.json、acceptance-review-independent.md为最终判断。源/数据20保护文件核验不变。原DCU全新提交目录18/18，源码、flags/defines及实际test_spmm ELF与q01control逐字节一致。

独立工具修正分别处理public/正式两CMA来源以及aux未flush尾标签；只新增CPU解析，失败记录与raw不改。完整镜像在final-paired/q01-shortfast-20261005/artifacts；core本地复算independent-final-review-local.json，aux最新审计independent-paired-results-final.json。最终研究留出均已暴露，不能再调guard。

交付 ../../final-delivery-20261005/submission的可移植README/build.sh/verify_public.py/reproduce_pairs.py，14页report.pdf；ZIP在../../交付包/problem-2-final-20261005.zip。学习与答辩在final-delivery的study。冻结后不进行额外GPU实验；可移植复现会在新输出目录记录完整证据。
