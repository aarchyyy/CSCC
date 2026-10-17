# 第一题更新兼容性实验（2026-10-16—17）

最终结果：`UPDATED_STANDARD_FULL_GATES_AND_THREE_FULL_EVALUATOR_PAIRS_PASS`。原 legacy 动态对照不兼容新参考；独立 standard 候选保留原 RoPE、双路 Prefill/Decode Graph 并通过全部检查，生产目录未安装候选。

- [结论与三轮指标](delivery-standard-rope-20261017/README.md)
- [完整验证报告](delivery-standard-rope-20261017/validation-report.md)
- [完整七文件候选 ZIP](delivery-standard-rope-20261017/standard-rope-candidate-20261017.zip)
- [916 项独立证据复核](independent-results-audit.json)
- [全部远程原始证据的取回清单](fetched-file-manifest.json)
- [官方九文件差异核查](diff-audit/source_diff_report.md)

真实 batch4 另作一次筛查，全部 B 输出对齐但触发10次单条重算，未显示优于双路 Graph 的线索。筛查结果未混入三轮性能数据。

远程证据归档 SHA256：`5013f49be175b73eecaf402e854bb5efadf7c656b64841a1ebb199535a1806f0`。新旧入口 SHA 相同，版本以七文件 manifest 为准。只在已有 HIP/DCU 环境复验；模型、原数据、原参考及旧交付物均保留。
