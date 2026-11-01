# P2 综合优化实机操作手册（RUNBOOK）

## 1. 路径与环境定义
- **本地代码目录**：`/path/to/workspace/Desktop/先导杯/CSCC/problem-2/experiments/p2-integrated-20261024/`
- **远端容器目录**：`/root/private_data/p2-integrated-20261024/`
- **远端持久工作区**：`/root/private_data/p2-workspace-20261008/`
- **排他锁路径**：`/root/private_data/p2-workspace-20261008/.p2-test.lock`

## 2. 自动化评测步骤
1. 上传 `sources/control.hip`、`sources/candidate.hip`、`run_eval.sh`；
2. 校验文件 SHA256；
3. 执行：
   ```bash
   ~/bin/dcu-run-new 'bash /root/private_data/p2-integrated-20261024/run_eval.sh'
   ```
4. 验证门禁输出包含：
   - `OFFICIAL_ALL_PUBLIC_TESTS_PASSED` (18/18)
   - `STAGE3_VALIDATION_PASS count=370` (370/370)
   - `P2_INTEGRATED_EVALUATION_SUCCESS`
