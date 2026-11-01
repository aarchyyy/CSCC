# P2 综合优化交接备忘录（HANDOFF）

## 1. 当前状态
- 已完成 P2-1、P2-2、P2-3、P2-4 累加集成开发；
- 候选源文件 SHA256 为 `c63e8defa980544b0aacf059a13d024558de229c2c2f939b6bdd0d63b08cee06`；
- 控制基准源文件 SHA256 为 `2fe7a85ae88b85499b0e877dc63907af5b1491e169f11d9f17986de6fad697bd`；
- 准备上传至 `/root/private_data/p2-integrated-20261024/` 并在 DCU 实机运行 `run_eval.sh`。

## 2. 核心机理要点
- P2-1: `ns_spmm` 补全 `M > 512, 256 < N < 512` 标量化分派；
- P2-2: `quad4` 尾块消除 `valid2/3`；
- P2-3: `csr_register_tile<2>` 从 32 线程双行升级为 Wave64 单行，消除行间发散；
- P2-4: `ns_spmm_fused_mask` 末尾字预截断消除内层 `if (k < K)`。
