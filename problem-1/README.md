# Problem 1

当前采用并冻结RoPE版本，入口SHA前缀69218711；最后一轮验证及正式目录验收通过，性能优化收尾。

[当前交付包](交付包/verified-rope-69218711/submission/README.md)包含完整七文件生产源码/库、一键原评测入口、三轮全部结果、独立复核及原始归档。三轮中位：TTFT39.522326ms、TPOT27.573472ms、Prefill265.672622tokens/s、Decode50.339229tokens/s，相对本轮新测027的Decode提高3.19%。当前状态见[active-version.json](active-version.json)，完整过程见[实验总结](../../第一小题/实验/20261011-final-validation/README.md)。

[原027包](交付包/verified-027d8596/submission/README.md)及报告是历史回滚版本，完整保留；旧batch-fix-package也仅为历史材料。新版本技术报告待后续对话更新，不把旧report当作新版报告。第二题新账号18/18基线已在10月8日完成，本轮未扩大第二题优化。

运行使用 `bash submission/run.sh --submission submission`。复制或上传必须包含完整生产文件，不能只传submission.py。性能测量请独占GPU；以比赛提供脚本统计为准，不混用quick或最快轮。

学习从 [study/README.md](study/README.md) 开始，包含按节点的学习路径、知识清单、当前源码导读、练习与自测、模拟答辩和学习记录；锚定当前已验 RoPE 版本，不改正式提交。
