# P1 第二轮综合深度优化实机操作手册（RUNBOOK）

## 1. 路径与环境定义
- **本地代码目录**：`/Users/renfate/Desktop/先导杯/CSCC/problem-1/experiments/p1-round2-20261024/`
- **远端容器目录**：`/root/private_data/p1-round2-20261024/`
- **远端宿主机目录**：`wh-login02:/work/home/scnuz0kitg/p1-round2-20261024/`
- **远端审计基准**：`/root/private_data/p1-update-audit-20261016-v1/`
- **排他锁路径**：`/root/private_data/p2-workspace-20261008/.p2-test.lock`

## 2. 自动化评测步骤
1. 上传 `candidate/` 全量文件至远端；
2. 远端编译与校验 `rope_exact.so`；
3. 执行：
   ```bash
   ssh scnet-new '
   KCFG=$(find ~/.kube -maxdepth 5 -type f -name config -print -quit)
   kubectl --kubeconfig="$KCFG" -n account-1501687613687808-95ca83b5 exec cgrp-rd5juhy3-67f944846f-krbl5 -c container-0 -- bash -c "
   cd /root/private_data/p1-round2-20261024 && bash run_eval.sh
   "
   '
   ```
4. 验证门禁输出包含：
   - `CANDIDATE_44_GATES_PASSED_OK`
   - 3 轮配对全量 `10/10 PASS`，`kv_cache_oom == False`
   - `P1_INTEGRATED_EVALUATION_SUCCESS`
