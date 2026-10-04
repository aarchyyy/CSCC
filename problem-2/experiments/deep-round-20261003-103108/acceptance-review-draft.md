# 安全最终组合验收审查草稿

候选为 `composite_r2p4_dual4_coop`，源码 SHA `55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0`；control 为 p4_control SHA `9ce92a56bc4fe9202508806f60088de052849bd2d506d3fa1f5125014d956f38`。当前可给出的结论是源码/实际 ELF 及组合初筛审查通过，没有发现必须修改冻结源码的问题。**最终性能验收尚未在此草稿中完成，不批准依据 screen 提升正式版本。** 本文件不改源码、冻结工具、数据或 guard。

独立确认的材料：

- [组合证据](composition-evidence.md)：每个版本只取自己的 exit0 子日志；public fresh 与单文件/多文件隔离；custom panels 用同次 composition control。安全 coop 的18个受影响 tails wide odd case 同向改善，但单次50仍不能证明最终稳定收益。
- [数值拒绝](numerical-order-review.md)：splitodd 在实际 DCU 的 N257/N777 loss/overflow 四项 exit1；安全 coop 的14项全 pass/误差0。split 不再是可晋升候选。
- [实际计时 ELF](codegen-actual/composite_r2p4_dual4_coop/resource-summary.json)：完整 exe、input SHA、raw fatbin、两个 gfx906 CO 一致；extract.exit0；四个 kernel 的 LDS/private/spill 字段均0。静态代码与源码 guard/p-order 相符，不以资源数值推 occupancy 或 HBM。
- [冻结选择](selection-before-holdout.json) 时间2026-10-04T03:49:06.585416+00:00，主指标固定为 public-fixed 六 case 的每 case 六轮配对 ratio 中位数再几何均值。guard、源码、未用新 holdout 选型声明、secondary N512/N<=256/N40 groups 已固定。

最终数据取回后应独立核验以下实际证据，不能以“脚本 exit0”代替它们：

1. 唯一 `final-paired` 目录的 plan SHA 与冻结 source/binary/flags/data snapshot 一致；每个原子进程 log/command/.exit 三件套齐全，log SHA 校验通过。与控制各 wrapper 的 flags/CMake 相同，保护 evaluator/interface/run_all 不变。早期冻结失败（AppleDouble使 bin 数量重复）的日志保留，但不并入正式结果。
2. correctness gates 两侧完整：原111/56/90与stream门禁、public6、tuning16、冻结后新holdout12、旧regression28、numerical14，以及若 plan 实际包含 extra-stage4 则其 gate 也通过。每个 gate 的 case/frame 计数与 expected_cases 一致；任何 nonfinite/guard/tolerance 失败即拒绝。
3. 精度性能数据每个 panel、每 side、每 case 有六个独立进程×200 iters；每 panel 顺序 AB/BA 交替，public-fixed 恒定文件顺序，public-random/custom 两侧各轮相同固定随机顺序。按计划比较 control/candidate 的同轮同 case ratio，不将 six×200 误称1200个独立样本。
4. 主 public-fixed、public-random 与原公开 rounded single-file 单列；N40 及未改 small vector4 的四项独立解释，不能把 N40 whole-program 波动当宽优化。保留每轮原值、最差 pair、case latency 中位数/方差/范围、每 case ratio 中位数。不得以改变分组、剔除 case 或未知官方权重提高主指标。
5. 新 holdout12 只作冻结后独立验收：逐 case 看 ratio、持续退化及 shape/路径；旧 holdout8 只作已暴露回归。退化 flag（≥4/6 pair 且中位数慢>5%）是审查提示，并非未经讨论的全局 veto；不得由 holdout 重新选 guard。最终 public/holdout 的持续增益与坏 case 未解决时继续保留原正式版本。
6. dynamic-public8 与 dynamic-stage3-56 每进程三次 frame repeat×六 paired process：核对每 frame、repeat完整，分别看 device event、instrumented wall、**serial call+stream wait**。不能以 event 单列证明动态端到端加速，不能称动态使用200个独立样本。
7. N40/uniformN512 每轮 cold probe 新进程：runtime/stream init、device allocation、external H2D/dirtyC、第一次完整call+wait、200次steady serial call+wait分开；每次 finite/guard/正确性通过。首调用额外开销与 steady 吞吐不混用。
8. [计数边界](counter-calibration-evidence.md) 继续成立：FetchSize没有完整读量绝对校准，VALUUtilization是active lane比例，L2近50%不能做B命中归因。所有profiler延迟/旧异常组都不进入 final；实际速度由未instrument的冻结配对实验决定。

本地截至此稿尚无最终 paired 原子数据目录，因此不填主性能、新holdout、动态、cold的结果数值；root报告 gate 已通过属于待原始日志独立复核的进度。结果拉回后只追加验收结论与具体来源，不再修改已冻结实现。
