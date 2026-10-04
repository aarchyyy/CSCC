# 独立最终复测复核准备

只读审查时，冻结驱动 SHA 为
f8f89c25e83bfa5eeb7345b2cb42486bdfe6f05c5b438e4c1b242d7fa3d44323，
与 final-tool-review.json 一致。selection-before-holdout.json 冻结
composite_r2p4_dual4_coop，源码 SHA
55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0；
control 为 p4_control，源码 SHA
9ce92a56bc4fe9202508806f60088de052849bd2d506d3fa1f5125014d956f38。
本次没有修改冻结驱动、候选、数据，也没有启动 GPU。

协议保留 six-round ×200 的 public-fixed precision 主指标及独立 holdout12，
random/original/tuning/regression/dynamic/cold 分开计算，secondary changed2、
unchanged4、N40 不替代 public6。新增 numerical14 的两侧 r0 gate 已在驱动中。
protocol.json 的 86/48 是较早覆盖统计；最终 plan 的 stage3 111/56/90 gate
和 numerical14 应作为本轮实际覆盖，复核器强制检查这些记录。

AppleDouble ._*.bin 被 Python 枚举过滤，但仍检查真实数量及冻结 SHA。
过滤本身不会通过错误内容或少文件。原 C++ dynamic-dir 和 run_all shell
glob 不过滤 sidecar，因此最终日志还必须确实通过 dynamic8 和原18/18；
复核器会独立检查。不能仅凭 freeze 成功假定这些子程序也已排除 sidecar。

tools/audit_final_pairs.py 不导入 final_paired.py、不启动任何进程，
只从精确 plan / selection / 每任务 log / .command.json / .exit 复算。
先验证六轮每 panel AB/BA 平衡、配对输入顺序相同、所有任务成功及日志
SHA，独立检查 original18/18、stage3 静态/动态/offset/stream、numerical14。
动态要求每进程 repeat0..2 ×完整frame集合且无重号，冷启动要求首次、
warm0..4、steady0..199、finite/guard及 summary 与原值一致。

复算保留 12696 个原始值、276 个 case/scope、22 个 panel/scope、
120 个 timing process、全部 gate、7个环境快照及每轮起止记录。
每 case 先按进程取中位数，再做同轮 control/winner 比值；
六轮配对比值中位数的等 case 几何平均是主指标。
同时保留 ratio-of-median、每轮几何平均、波动、最差 pair/case、5%持续退化
review flag。dynamic 是3次/frame/process ×6独立process，不能声称200次。

完整下载 qualified-coop6 后可运行：

    python3 tools/audit_final_pairs.py \
      --directory final-paired/qualified-coop6 \
      --output independent-qualified-coop6.json

若要对照冻结工具的 summary，必须先完成原始独立复算：

    python3 tools/audit_final_pairs.py \
      --directory final-paired/qualified-coop6 \
      --compare-summary final-paired/qualified-coop6/paired-results.json \
      --output independent-qualified-coop6-compared.json

输出文件采用 exclusive creation；不覆盖既有证据。缺一轮、任务失败、
不完整副本、SHA/命令错误会退出失败，不会将部分结果当成六轮通过。

CPU-only fixture：/private/tmp/cscc-independent-final-_ec9s6w2。
完整120进程+12 gate+7 state 的人工日志重算成功，主指标闭式期望
1.2068606943036695，复算1.2068606943036697。8项负例成功拒绝：
dynamic重帧/漏帧、cold200条重号、first guard false、缺original18/18、
缺numerical14、log篡改、command篡改。还用既有真实输出验证original6、
precision6和111/56/90+4组stream格式；original旧50次的标题仅为格式测试
改为200，未将其冒充新性能证据。这些 fixture 不是 DCU 性能结果。

边界：日志时间只能证明自身队列串行，不能证明没有外部 GPU 负载。
本复核输入不含二进制/数据实体，其物理 SHA 不由日志审计重新认证；
这些由冻结 run 的逐任务/逐轮快照校验负责。未自动决定 promotion。
