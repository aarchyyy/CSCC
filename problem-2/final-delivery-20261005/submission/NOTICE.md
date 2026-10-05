# 代码来源与使用范围

`ns_spmm.h`、公开 `test_spmm.hip`、`run_all.sh` 及公开数据格式来自组织方第二题工程，保留原内容；CMake 保留本项目上一轮已验收的 Release 构建配置。`validation/test_spmm.hip` 为相同 evaluator 的逐字节副本。

正式 `solution_template.hip`、p4/longstage 研究源码、精度 reporter、数据与复现脚本来自本项目优化实验。队友建议只经审查作为假设参考，没有将队友分支整体 merge 或 cherry-pick 进正式实现。没有下载第三方 SpMM/GEMM 内核作为参赛主体。

本包不新增第三方授权承诺；组织方原工程的使用范围以赛题提供方式和比赛规定为准。学习材料引用 AMD 官方文档和论文页面，仅用于解释方法。复现脚本依赖 Python 标准库、CMake 和已安装的 HIP SDK，不依赖第三方高性能稀疏库。
