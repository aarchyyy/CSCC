# 第二题冻结源码检查包（待最终验收）

本包保存 wide-dispatch-round-20261012 的冻结候选源码 d429、正式控制 553，以及原样受保护的 4 个测试文件、14 份官方数据、11 个研究验证文件和本轮 22 tuning / 20 新 holdout。它用于独立重建和公开 evaluator 复现；尚未提交，不能据此宣称最终验收、隐藏成绩或排名。

`MANIFEST.json` 覆盖除自身及 `SHA256SUMS` 外的全部文件；`SHA256SUMS` 另包含 manifest 的哈希。先校验：

```bash
python3 scripts/reproduce.py verify
```

在配置好 HIP/DTK/CMake 的 DCU 环境中，使用新的包外目录：

```bash
python3 scripts/reproduce.py build --out /tmp/p2-source-build
python3 scripts/reproduce.py public --out /tmp/p2-source-public --data-dir "$PWD/数据集" --iters 200
```

`build` 仅编译两个版本，不执行 GPU 操作。`public` 直接调用原样官方 evaluator：每版本 4 个内置 + 6 个静态 + 8 个动态图正确性，共 18 项，再运行 6 个静态性能案例；不调用 `run_all.sh`。每次命令、标准输出、退出码和解析结果保存在包外。性能输出的迭代次数由实际 argv 绑定，官方程序的 stdout 没有 iters 字段。

`paired`、`gates` 是研究复现入口，不是完整验收或自动接纳决策。holdout 已在源码冻结后生成；本包中的 holdout 已对复现者公开，后续不得据此调整冻结源码。完整数值、负控、边界、stream、动态、冷启动和六对研究计时证据须以本轮最终外部回执及报告为准，本源码包不携带旧轮报告或旧轮结果。
