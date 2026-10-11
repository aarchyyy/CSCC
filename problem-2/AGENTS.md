# 第二题：新账号 DCU 工作流

此文件适用于 problem-2/。先读 `migration/20261008/HANDOFF.md`。

- Codex 始终在本地 Mac 运行。远程只用于编译和测试。
- 唯一授权 SSH Host 是 `scnet-new`，用户 `scnuz0kitg`。
- 禁止运行旧 `~/bin/dcu-run`、`~/bin/sync-second`，禁止连接旧共享账号。
- 旧 README/HANDOFF/实验日志中的 `scnet` 和旧账号路径仅是历史记录，不可用于执行。
- 容器通过新工具动态发现，Namespace 为 `account-1501687613687808-95ca83b5`，容器为 `xiandaobei`。
- 登录节点工作目录：`/work/home/scnuz0kitg/p2-workspace-20261008`。
- 容器工作目录：`/root/private_data/p2-workspace-20261008`。已验证两者挂载一致。

用户说“在 DCU 上运行第二题测试”时，直接执行：

```bash
~/bin/p2-test-new
```

同步：`~/bin/sync-second-new`；预览：`~/bin/sync-second-new --dry-run`。
任意容器命令：`~/bin/dcu-run-new 'hostname; whoami; pwd'`。
原始模板基线：`~/bin/p2-test-new --baseline`。

- 允许修改的正式解题文件是 `第二题/测试代码/solution_template.hip`；同步工具仅传此文件。
- 不改官方 evaluator、header、run_all、数据；不运行数据生成器。
- reference 文件有 SHA256 门禁，每轮使用独立目录、源码快照及构建，不覆盖官方文件。
- 完整测试必须实际得到退出码 0、18 项正确性通过、6 项性能结果及最终成功标记。
- 失败时先读该轮本地日志和 summary；不能把历史成功当作本轮成功。
- 迁移本身不授权进一步性能优化。收到明确优化任务后才修改 kernel。
- 不自动提交、push、merge、重置工作区、删除分支、复制凭证或修改 SSH 安全策略。
