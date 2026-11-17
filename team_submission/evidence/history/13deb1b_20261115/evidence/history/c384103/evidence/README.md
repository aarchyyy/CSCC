# 凭证适用范围

当前推理基底为c384103精确融合版。`exact_fusion_full3.json`、`paired_exact_fusion.json`、`production_fault.json`、`team_submission_smoke.json`、`verify_candidate_b_batch.json`与当前源码指纹绑定；验证范围与成绩解释见顶层report.md。

`logits_full3.json`、`paired_logits.json`、`logits_step_screen.json`为此前fdc8638阶段历史记录，不能单独认证本次新增RoPE/KV、跨层Norm或图内D2H。`logits_reduce_probe.json`及`subnormal_probe.json`仅针对未改变的规约HIP。`history/`为更早的MLP差异记录。

本轮后续审查的报告、截图判断校正与被拒绝候选凭证保存在仓库`problem-1/experiments/20261114-exact-review/`，不是交付运行依赖。本轮不更改已测推理文件；只有文档、清单及审查说明更新。正式C阈值仍待公布，练习PASS不是正式验收或隐藏输入正确性证明。
