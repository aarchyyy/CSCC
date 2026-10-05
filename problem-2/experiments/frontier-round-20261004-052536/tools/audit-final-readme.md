独立验收器只读冻结计划、选择文件、原始 log/command/.exit 与快照字节；不会导入 `final_paired.py`、执行 plan 中的命令、选型或 promotion。可选汇总对比在完整原始重算之后进行，汇总比值不作为计时输入。

在本轮根目录执行：

```sh
python3 tools/audit_final_independent.py --directory final-paired/LABEL --compare-summary final-paired/LABEL/paired-results.json --output independent-LABEL.json
```

输出必须是新文件。默认依次查找 final 目录的 `artifacts/` 和本轮 ROOT 相对路径；可重复传 `--artifact-root MIRROR` 添加实际字节镜像。下载应包括冻结的两侧8目标 binary、flags.make、各 CMake、solution/evaluator/interface/run_all、prepared/built provenance，以及 prepared 的全部 source dependencies。只有 plan 中的 SHA 字符串不足以完成核验，缺实际字节会失败。本地旧 deep 数据的 `package/`、`numerics/`、`regression-data/`、`previous-deep-data/` 有只读别名，仍必须逐文件 SHA 一致。

审计严格要求六对×200、每 panel 交替 AB/BA、双方相同 file order，原 public fixed/random/single 各自独立。22 core gates +144 timing +7 state-before 构成173进程记录；可选双侧 stage4 gate 另计，不能替代原门禁。按本轮默认 scope，13,176原始值、316个 panel/scope/case、24个 panel/scope 是完整队列的固定总数。

CMake 的两种来源分别受保护：正式 control 的既有 Release 配置固定为 `16854971592e6722b1649be6b0289bb1d16dc45b116767b82a87d232ab62bd1a`，原公开模板为 `335096051f3da93799c3d7e5df7f8733629add7ee0befc62a1f1df1374fc861c`。双方八目标必须从同一正式 CMake 只做六处 target rename，且实际 flags 完全相同；prepared 输入也必须绑定正式 SHA。原公开 package 的全部20文件仍按冻结 manifest 逐字节核验。两来源不同不是修改本次冻结构建的许可。

计时口径保持分开：public6、tuning16、主 holdout12、旧 regression28、已公开 previous-deep28、secondary shared12。每 case/round 先对本进程样本取中位数，再取同轮 control/candidate 比值；六个比值取中位数，最后等 case 几何平均。ratio of median latencies 另存。持续退化标记为 median ratio<1/1.05 且至少4/6对的 latency 退化>5%，只供审查，不自动 promotion。

动态 public8/stage3_56 分 event、instrumented wall、serial call+wait；每 frame 每侧3 repeats×6独立进程，即18次，不称200独立样本。cold N40/uniformN512 逐轮新进程，准备时间、first call+wait、200次 serial steady 分开，5 warm 的完整有限/guard/误差校验也必须存在。原 run_all 单文件入口每轮验证原18检查，保留其计时舍入。

门禁独立检查原111静态+56动态+90偏移，另有8条 stream 初始化 case；全部209条静态/偏移/stream PASS 的 multiset、误差/tolerance及流标记必须完整。frontier324/deep312/partial216 的精确 marker、fixture names、形状、静态 counts、96唯一动态 frames、12 finite/guard/doubleCPU suites 均核对。custom r0 gates 与冻结 .bin header 维度对应。precision JSON 没有显式 finite/guards 字段，因此仅凭它不宣称完整 guard 验证；同 SHA 输入的 r0 强门禁和冻结 reporter/evaluator 路径提供该证据。

真实本地 CPU 自检命令：

```sh
python3 tools/selftests/audit_final_fixture.py --name NEW_UNIQUE_NAME
```

最新证据在 `tools/selftests/audit-final-cpu-proof-20261005-06/`，包含实际 runner command/log、exit0与源 SHA。完整 synthetic queue 的主指标1.25、主留出2、共享留出3分别重算，不混用；ratio-of-medians 与 median-of-ratios 的反例也覆盖。37个注入故障被拒，包括缺项、重复 static/frame/cold ID、finite/guard失败、数据/binary/flags SHA、伪造 AB/BA、错误汇总及 wrongformalCMA/wrongpackageCMA。fixture 使用真实且不同的两份 CMake，完整合法队列通过。门禁格式取自已知 s09 correctness logs；fake binary 从未执行，dataset headers与timing均为 synthetic。自检不构成 GPU 正确性或性能证据，没有读取新留出性能；旧 proof 及失败材料未覆盖。

自检修复了一个实际 parser 漏洞：旧强门禁仅统计第一个 dynamic frame 之前的111静态 PASS，允许追加在日志末尾的重复静态 PASS。现同时检查整个209条 multiset，且核对90种精确偏移组合。第一次未通过的 proof-01 部分目录保留；后续 proof-02/03/04 是新目录，未覆盖原材料。

最终验收须在真实队列完成并下载全部证据后执行。日志时间只证明该队列进程按冻结顺序串行，不能证明没有外部 GPU 工作。所有计数/SHA通过也不会自动把候选判为有收益；应结合主指标、两个留出独立口径、逐 case 最差与全部 scope 退化标记作结论。
