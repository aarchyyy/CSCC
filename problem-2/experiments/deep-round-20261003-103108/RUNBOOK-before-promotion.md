# Deep round 20261003-103108

控制源 SHA：9ce92a56bc4fe9202508806f60088de052849bd2d506d3fa1f5125014d956f38。正式源码位于 problem-2/第二题/测试代码/solution_template.hip，保护清单20文件核验通过。

原实例暂时不存在时只完成本地准备，bootstrap-control.log记录exit1。用户重新部署后原scnet/dcu-run连通。当前Pod baseline-858b58dd9b-hh79m（仍应每次自动发现），Z200SM_80/gfx906/wave64/64CU，DTK25.04/clang15；新preflight确认GPU空闲、既有实验和冻结public包均持久化。

本地根：本目录。容器根：/root/private_data/cscc-p2-deep-round-20261003-103108。NFS主机映射：/work/home/scnros34z4/cscc-p2-deep-round-20261003-103108。tar解包改变了目录owner，因此后续小tar上传到 /work/home/scnros34z4/ 下唯一名字，再由容器在本实验中读取，勿直接覆盖已测源码。

已完成：fresh p4公开18、deep86静态/48动态及偏移/stream；同CSR的54尾部、16wide OFAT；强制标量/合法偏移；旧p2/p4只作诊断；1/2/8同值B副本正反序轮换；4个实际计时multiarch binary的gfx906 ELF提取。完整日志均以.exit=0为成功条件。外层dcu-run日志记录精确命令和UTC/退出码；tools/analyze_panels.py只取完成的版本子日志，避免重复。

当前串行实卡任务：freeze-and-final-paired-sidecars，候选composite_r2p4_dual4_coop（SHA55363c42...）已经选型冻结。双方先过111静态/56动态/90偏移、14新增数值、6公开/16调优/12全新留出/28旧回归correctness门禁，再按final-paired/qualified-coop6/plan.json执行6轮独立配对×200，各scope分开。最终Pod自动发现为baseline-858b58dd9b-t5ccf，重核name Z200SM_80、wave64、DTK25.04/dcc24.10/clang15，GPU空闲，原控制数值通过。不要另启GPU任务。

三个组合初筛完成。最终保留小N stridedRegs2+p4、alignedwide双float4p1、widefallback width32 shuffle CSR，原p顺序/stream/fp32不变。splitodd虽然部分长行3.9–7.4倍，但新数值压力在N257/N777丢失单位与NaN/Inf实证失败，拒绝。两条最长行共同处理曾有机制依据，但同类fp32partial错误未解决，不继续把该算术组合进默认。

两次freeze在任何holdout访问前退出，因为macOS tar生成的._*.bin被Pathlib包含（14真实bin+14隐藏元数据）。第一次误以为重复目录条目，set去重未解决，两个失败保留。最终排除明确AppleDouble侧文件，数量与所有原SHA仍严格核对；COPYFILE_DISABLE=1 tar --no-xattrs用于后续上传。未删除数据、未修改评测或候选、未更改指标/权重。

旧extract_actual.sh缺少llvm-objcopy显式OUTPUT，导致原binary被工具重写，最后SHA检查失败。所有计时发生在提取前，首测副本保存完整；修复后以10份原始副本提取到*-verified，fatbin/code objects逐字节相同，输入SHA通过，原binary恢复。失败原日志不可删除。今后仅使用修复后的工具（显式独立output，双SHA检查）。

现有rocprof已成功采样，但多指标组的缺字段、VALU0及MemUnitStalled>100%不能用作瓶颈证据。单指标流式64/256MiB校准：WriteSize匹配逻辑写，FetchSize随数据量近4倍但仅逻辑读1/4，不能猜倍数校正；L2~50%、VALU100%，定义与范围需保留。SpMM单指标原值在profiling/*-single-M*，未证明DRAM读减少或occupancy变化。profiler时长不进入性能结果。

数据：98个bin、总156702420字节，独立再生成111个文件逐字节一致。70诊断不变量通过。四项pattern_details派生元数据旧值见data-integrity-review.md；分析从CSR重算，不改变冻件。既有28样本是回归集。新holdout无性能访问。

恢复执行前先读取run-config.json、logs/*command.json、最近外层日志；检查是否仍有自己的benchmark进程，勿重复启动。bootstrap/stage1脚本拒绝覆盖证据；已经完成的p4基础不要重跑整个stage1，phase1_remaining.sh已在本轮完成。新的失败重试使用新label并保留旧退出码。

后续：等final-paired任务完成并只读下载final-paired/qualified-coop6的plan、logs、command.json、.exit和paired-results.json。独立重算每case六轮配对原值与各scope，核验所有任务exit0、SHA/flags/冻结guard，重点N40固定/随机/单文件不能混历史高值；动态event/instrumented/serial与first-call分列。满足公平稳定改善和回归保护才保存promotion.json、更新正式solution/README/HANDOFF/源码包。否则保留p4，不用同一holdout继续调参。已完成的阶段不可整轮重跑。
