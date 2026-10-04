# 深度轮证据导航

本目录保存从 p4 控制到最终合作读取组合的实验。候选代码、50 次初筛、六轮独立验收分别保留；初筛索引不能替代最终配对结论。

- `selection-before-holdout.json`：首次打开本轮新留出之前冻结的候选、源码 SHA、guard、主指标与协议。不得根据留出改写。
- `final-paired/qualified-coop6/`：最终 plan/SHA、每任务原始 log/command.json/.exit、六轮结果与全部原值。完整下载、独立复核后才用于换版。
- `tools/final_paired.py`：冻结实卡执行和汇总工具。`tools/audit_final_pairs.py` 为独立只读解析器，不导入前者。fixture 检查见 `final-tool-review.json`、`independent-final-tool-review.json`。
- `stage-ledger.md`、`all-candidate-shas.json`、`candidates/`：实际源码/diff及逐机制取舍。`phase1/2/3-evidence.md`、`composition-evidence.md` 是初筛证据，组合比较使用同阶段 control。
- `control/`：本轮开始时正式 p4 源码、CMake、旧 README/HANDOFF。原 SHA 为 `9ce92a56bc4fe9202508806f60088de052849bd2d506d3fa1f5125014d956f38`。最终 `best/` 只在验收通过后建立。
- `protected-current-manifest.json`：本轮正式目录的20文件冻结 SHA，换版时仅允许 solution 改变。`source-manifest.json` 验证持久化原始 public package（其 solution/CMake 是历史包版本）；它不是当前 p4 控制 SHA，最终 plan 单独验证控制/候选源码及同 flags。
- `data/`：98项新数据（70诊断、16调优、12验收留出），spec/生成器/manifest/SHA可重建。`data-integrity-review.md` 说明四项派生元数据的历史误差，统计以实际 CSR 为准。旧28项在 `regression-data` 的远端链接中，仅作已暴露回归；SHA见 `regression-sha256-manifest.json`。
- `numerics/`、`scripts/generate_sum_order_pressure.py`、`numerical-order-review.md`：14项独立抵消/溢出压力。splitodd 的四项真实失败不能被外层脚本 exit0 或局部加速掩盖。
- `codegen-actual/`、`final-codegen-review.md`：实际计时完整 ELF、fatbin、两个 gfx906 code object、反汇编与资源。早期提取工具重写输入的失败及十项恢复证明保留，后续只使用修复工具。
- `profiling/`、`counter-calibration-evidence.md`：现有 rocprof 的原始 CSV与64/256MiB独立校准。FetchSize绝对读量映射未解决，不能据此宣称HBM流量或动态occupancy下降。
- `logs/`：远程外层命令/UTC/退出码及各阶段子日志。分析不重复统计外层汇总日志；AppleDouble引起的两次冻结失败等也保留。

源码交付包只收源码与证据元数据，完整原始日志、公开/自定义 bin、ELF留在此实验目录，不携带连接凭据。独立留出一旦打开即不能供下一轮调参验收；继续搜索必须另建新留出。
