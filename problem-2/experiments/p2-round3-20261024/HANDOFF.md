# P2 Round 3 状态交接文档 (HANDOFF)

## 1. 状态快照
- 实验目录：`problem-2/experiments/p2-round3-20261024/`
- 控制基准：`sources/control.hip` (`2fe7a85...`)
- 候选源文件：`sources/candidate.hip` (`6ce3bd5981299b1e14712bf65c375b7fcd69d626c5cccb4889d6a0dec6d2adcd`)
- 评测脚本：`run_eval.sh`
- 代码改动：
  - `sources/candidate.hip`:
    - `csr_wave64_scalar_vector4`: 消除冗余内联，简化 mismatch 回退；
    - `csr_wave64_scalar_dual4`: 增加 `use_strided` 负载均衡，简化 `!full_tile1` 尾部分块；
    - `csr_wave64_scalar_quad4`: 增加 `use_strided` 负载均衡，简化 `!full_tile3` 尾部分块。

## 2. 评测结果与实测收益
- 官方测试：18/18 100% 全部 PASS (`OFFICIAL_ALL_PUBLIC_TESTS_PASSED`)
- Stage3 综合压力：370/370 全部 PASS (`STAGE3_VALIDATION_PASS count=370`)
- 配对评测重点：`block_1024x1024x256_d25` 达到 **0.1017 ms (提速 23.2% / 1.232x)**，创历史最好表现
- 几何平均加速比：1.023x (+2.3% 净提速)
- 产物归档：`results/matched_summary.json`

## 3. 远端存储同步路径
本地 `problem-2/experiments/p2-round3-20261024/` -> 远端 `wh-login02:/work/home/[REDACTED_USER]/p2-round3-20261024/`
映射到容器内部 `/root/private_data/p2-round3-20261024/`。
