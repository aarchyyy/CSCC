# Graph Decode 优化实验

`baseline/` 是既有 QKV 完全融合实验候选的冻结副本，不是正式交付版。`baseline/report.md` 内容为修复版历史报告，不能作为本候选的成绩证明。

`evidence/qkv_formal3_098.json` 是 BW 上 0.98 临时练习策略三轮结果：A 单条和批量每轮均 10/10，C 四条位置匹配率 1.0，无 OOM。正式阈值仍待发布。`qkv_paired_summary.json` 为两组各两轮的交替 B 集消融，完整 token 序列留在本地原始实验目录；`b_all_baseline_diagnostic.json` 是独立诊断记录，并非官方 B 参考。真实 QKV NaN/Inf 注入结果见 `qkv_real_nonfinite_probe.json`。

后续只在独立副本优化，必须保留 EOS 后同块已执行步骤的有限值检查、实际耗时与正确性检查，完成验证和备份后才推进下一项。

`packed_candidate/` 在 QKV 基线上将 Graph Decode 的 token 和非有限标志合并传输。`packed_probe.json` 记录真实 Graph 的模拟模型 NaN、Inf 和 EOS 过冲注入；`evidence/packed_formal3_098.json` 记录 0.98 练习策略下三轮 A/B/C 门禁通过，A 单条/批量与 C 均为 1.0，无 OOM。此时交替性能消融仍在运行，不将其称为已证实加速或正式交付。
