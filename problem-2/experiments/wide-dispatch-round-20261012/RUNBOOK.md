# 宽度分派独立验收轮

2026-10-16 根据用户明确指令恢复优化。轮名保留 20261012，表示候选与新数据方案在暂停前已建立；本次运行以各日志的实际 UTC 时间为准。

启动时正式源码为 `55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0`，Oct5 final ZIP保持原状。上一轮 `421258f8…` 已拒绝升级：最终配对的 N320 延迟中位数增加13.15%，动态 N260 重帧约增加41%，不能只凭整体几何平均接受。

本轮候选 `d429c2634b07251ef19c70bd63a21531747ac7d10024f625937c112065b77acc` 只改变 host 分派：对齐且 N 为4倍数时，仅 `128≤N≤256` 或 `N≥512` 使用whole-wave；`256<N<512` 使用正式控制版的 dual-float4。所有device正文、FP64数值门禁、stream与其他fallback逐字未变。

## 当前环境与权限

仅使用 `scnet-new` / `scnuz0kitg`，namespace `account-1501687613687808-95ca83b5`。实际runner动态选择 `cgrp-rd5juhy3-` / `container-0`；AGENTS中的xiandaobei是早期容器名称，不应覆盖已经核实的runner。

本次恢复实例 `cgrp-rd5juhy3-7655ddb6f5-sf7fd`，UID `88892319-d854-4fde-b474-c5b48af3f5fb`，节点 `10.20.1.51`。实际 Z200SM_80、gfx906、64CU、DTK25.04、HIP6.1.25065、driver6.2.31。真实HIP分配和释放已经成功，正式控制版重新18/18且6项性能完整。原始证据在本轮logs；这些结果不能代替后续候选验收。

编译与GPU测试必须串行并持有远程 `.p2-test.lock`。官方代码、数据和CMake均受manifest保护，不运行官方生成器，不改SSH/驱动/运行库，不创建收费实例，不自动提交Git。

## 数据与判定顺序

旧tuning10与旧holdout12的22份字节全部作为本轮已暴露tuning。新20份holdout的种子和规格已独立预定，但必须在实际matched build、screen、源码/数值门禁/协议冻结后才生成，不能将旧12份改名当作新鲜留出。

1. 实测runtime与正式控制；独立prepare两版和matched入口。
2. 核对22份tuning本地/远程字节与原序double元数据，候选官方18/18，两版static/dynamic/offset/stream；public+tuning两对×200筛选。
3. 逐项审查screen，独占创建新的acceptance-freeze；此后不再调source/guard/dispatch。
4. 冻结后生成20新holdout，核对无旧输入SHA重叠，并在远端重建严格比对。
5. public6+holdout20进行6对AB/BA×200，完整312 timing/postcheck；另做数值正控22、负控预期6失败、阈值/尾CTA24以及冷/动态补充验收。
6. 独立解析所有原始日志、ELF/flags与前后环境；综合收益达门槛仍需审查每case和每pair。持续且无解释的重大回退不能由未知隐藏权重抵消。
7. 全部接受后才制作最终包、全新解压编译验收及report/答辩/学习路径；任何未完成门禁都应明确记录。候选失败保留正式553，不修改旧轮freeze或旧ZIP。

当前状态以本轮真实日志与 `reviews/` 的审计结论为准，不把此流程清单当作已完成声明。

## 2026-10-16 最终交付

本轮已完成并接受d429，正式文件已晋级；553控制及Oct5 ZIP保留。最终ZIP SHA722c843085a401da15e69c6df66d745e73bfd9ef86560fb1116f8b19c9a4bb51；新lrzm2容器的最终ZIP独立复现也已通过，两版各18+6。公开保守五例1.237529×、新留出20例1.462884×，代价及计时作用域见最终回执。详情见problem-2/FINAL_HANDOFF_20261016.md。
