# 第二题交接：p4_prefetch已更新为默认最佳

2026-10-03。当前正式 `第二题/测试代码/solution_template.hip` SHA256 **9ce92a56bc4fe9202508806f60088de052849bd2d506d3fa1f5125014d956f38**，与本轮真实DCU源码相同。CMake默认Release，双方同flags，无fast-math。只改CSR向量路径四项预载，保留原加法顺序、对齐guard、stream和Regs2/8 fallback；无新状态/分配/统计/原子。

三轮×200旧→新ms：block .185→.117；extreme .134→.134；longtail .332→.161；N40 .021→.012；uniform256 .782→.576；uniform5121.007→1.008。原入口几何平均相对旧最佳1.406×、相对naive5.155×，非官方评分。独立入口相对旧最佳1.298×；N40收益仅1.095×，两入口差异未定位，不混用。

公开18/18与55静态+6公开静态、9对齐偏移、16同地址动态+8公开帧、有限值/C覆盖/guards/超长抵消/非默认及双stream全部通过。公开动态event新20.80–21.12μs、serial call+wait新36.45–36.87μs；输入H2D在外，事件API与同帧重调口径分开。N512单次wall波动后三轮复核无持续显著退化。

设备Z200SM_80/gfx906/wave64/64CU，DTK25.04、dcc24.10/clang15、CMake3.26.3。远程container `/root/private_data/cscc-p2-audit-repro-20261003-01`、host `/work/home/scnros34z4/cscc-p2-audit-repro-20261003-01`；最佳 `versions/p4_prefetch/测试代码/`，控制 `versions/vector4/测试代码/`。连接自动发现Pod，不固定历史名称，不安装新组件，不并发其他GPU性能任务。结束已确认GPU空闲。

用户后续授权自行决定baseline是否更新，验证后仅更新solution；19个其他保护文件不变。旧vector4源码a5d59706...、配置和文档在 `teammate-audit/20261003/reproduction/previous-best/`；首轮原模板/六候选/旧最佳记录在 `experiments/20261003-113747/`，不覆盖。

本轮三候选：无旋转split、旋转split、p4。切分长尾约快2×但block明显退化；旋转额外收益未证实，p4已低成本达到相近长尾速度，故不收split。参考队友6400fb独立载入思路，未整体合并/cherry-pick。队友20项清单、9个diff与测试漏检实证已留档；不再审新vllm-test分支。WARP64/U8/WPB缺实卡响应面，A2无kernel，先跳过。

复现/同步/回滚命令见README。证据根 `teammate-audit/20261003/reproduction/`：results、run-config、原始logs和命令/exit、remote-logs、best/previous-best/candidates与扩展harness。源码包 `交付包/ns-spmm-source-20261003-p4.zip`；复制冻结14数据文件后可走原CMake/run_all。公开数据/header/test/run_all/生成器不改、不重生成。

fused mask仍no-op；其他卡、官方隐藏集、进程/module冷启动未验证，无官方分数推断。按prompt本轮已完整结束，不无限搜索、不写正式PDF。下一轮若明确继续，以p4作基准，先独立测试Group64/固定256线程组织，预计可能改善wave分支组织但小N可退化，尚无收益证据。
