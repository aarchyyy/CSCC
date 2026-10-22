# 先导杯第二题操作手册（RUNBOOK）

## deepseek 2026-10-22：midwidth 重验操作

- 重新验证必须用 R5 `matched_bench`（12 位小数 + guards）；官方 `test_spmm --bench` 只输出 3 位小数，µs 级 case 会被量化成 1.000，不能用于判定。
- 路径：`problem-2/experiments/midwidth-revalidate-20261022/`；远端 `p2-midwidth-feasibility-20261022/`。A=2fe7a85，B=同源去窗口 1a4923d6。
- 协议：public6 + holdout24，6 对 AB/BA ×200；阈值 public5≥0.99、unchanged8≥0.99、target16≥1.20、holdout24≥1.05。
- 本轮结果四项全过；不改 `2fe7a85`；最终包已更新为 `P2_20261022`（含 2fe7a85 报告/Stage3/midwidth 证据）。

本手册指导第二题（SpMM）日常开发、构建测试、远程真实 DCU 验证以及 Git 分支同步流程。

---

## 1. 环境与路径规范

### 1.1 本地与远程对应关系
- **本地代码目录**：`problem-2/第二题/测试代码/`
- **正式解题文件**：[`problem-2/第二题/测试代码/solution_template.hip`](第二题/测试代码/solution_template.hip)
- **授权 SSH Host**：`scnet-new`（用户：`scnuz0kitg`，IP：`220.249.115.212:65032`）
- **远程工作区**：`/root/private_data/p2-workspace-20261008`
- **目标硬件**：海光 DCU Z200SM_80（gfx906，64 CU，HBM2 4096-bit 1024 GB/s）
- **软件栈**：DTK 25.04，`hipcc` (Clang 15.0.0)，CMake 3.26.3

### 1.2 严格保护项
- 严禁修改官方评测逻辑与数据集：
  - `CMakeLists.txt`
  - `ns_spmm.h`
  - `test_spmm.hip`
  - `run_all.sh`
  - `reference/数据集/*.bin`
- 所有优化与实现严格限制在 `solution_template.hip` 内。

---

## 2. 常用操作指令

### 2.1 真实 DCU 上的全量回归测试
通过新账号测试脚本一键完成：本地代码检查 $\rightarrow$ 快照上传 $\rightarrow$ Pod 容器内独立编译 $\rightarrow$ 官方 18 个测试用例运行 $\rightarrow$ 6 项静态性能基准统计 $\rightarrow$ 结果拉取回本地。

```bash
# 默认 50 次基准循环测试
problem-2/tools/new-account/p2-test-new --iters 50

# 仅执行快速只读检查（不写入远端快照）
problem-2/tools/new-account/sync-second-new --dry-run

# 仅同步当前解题源码
problem-2/tools/new-account/sync-second-new

# 运行朴素原始 Baseline 对照
problem-2/tools/new-account/p2-test-new --baseline
```

### 2.2 运行 Stage3 全集工业级校验（`stage3_validate.hip`）
包含 111 个极端/合成静态算例、56 帧动态流、90 组未对齐偏移探测及双流并发探测：

```bash
problem-2/tools/new-account/dcu-run-new "bash -c '
set -euo pipefail
WORK=/tmp/test_stage3
rm -rf \$WORK && mkdir -p \$WORK
LATEST_RUN=\$(ls -t /root/private_data/p2-workspace-20261008/runs | head -n 1)
cp /root/private_data/p2-workspace-20261008/reference/测试代码/ns_spmm.h \$WORK/
cp /root/private_data/p2-workspace-20261008/runs/\$LATEST_RUN/测试代码/solution_template.hip \$WORK/
cp /root/private_data/p2-workspace-20261008/experiments/aligned-heavy-round-20261016-1830/validation/stage3_validate.hip \$WORK/
cd \$WORK
hipcc -O3 -std=c++17 --offload-arch=gfx906 -I. solution_template.hip stage3_validate.hip -o validator
./validator
rm -rf \$WORK
'"
```

### 2.3 临时探索命令与容器交互
使用 `dcu-run-new` 执行单行远程命令，退出自动清理，不留残余进程：

```bash
# 查看 GPU 状态
problem-2/tools/new-account/dcu-run-new "rocm-smi"

# 检查当前运行中的 Pod
problem-2/tools/new-account/dcu-run-new "hostname"
```

---

## 3. Git 分支管理与推送规范

### 3.1 活跃分支
- `main`：基线主分支，保持与远程 `origin/main` 同步。
- `feat/p2-solution`：第二题专属优化开发分支。
- `feat/p2`：团队评审分支，与 `feat/p2-solution` 保持严格镜像一致。

### 3.2 同步与推送步骤
本地如果配置了代理（如 Clash 端口 `7897`），推送时带上代理环境变量：

```bash
# 1. 确保本地基于 main 快进
git checkout feat/p2-solution
git merge main --ff-only

# 2. 提交验证过的优化
git add problem-2/第二题/测试代码/solution_template.hip problem-2/migration/20261008/runs/
git commit -m "feat(p2): <描述优化内容>"

# 3. 推送到远端两个分支
https_proxy=http://127.0.0.1:7897 http_proxy=http://127.0.0.1:7897 git push origin feat/p2-solution:feat/p2-solution feat/p2-solution:feat/p2
```

---

## 4. 故障排查与红线守则

1. **绝对禁止修改官方代码**：`ns_spmm.h`、`test_spmm.hip`、`run_all.sh` 等任何改动都会导致验证门禁触发 `REFERENCE_POSTCHECK_FAILED`。
2. **正确性第一原则**：任何微优化都必须通过 `run_all.sh` 的 18 个测试用例，最大绝对误差需严格满足：
   $$\|\mathbf{C} - \mathbf{C}_{\text{ref}}\|_\infty \le \text{atol} + \text{rtol} \times \|\mathbf{C}_{\text{ref}}\|_\infty \quad (\text{atol}=10^{-3}, \text{rtol}=10^{-4})$$
3. **避免无约束 inline assembly**：在 HIP/Clang 中使用原生编译器内置函数（如 `__builtin_amdgcn_readfirstlane`、`__builtin_ctz`、`__builtin_nontemporal_store`），避免裸露内联汇编破坏编译器的寄存器生存期分析和 `s_waitcnt` 依赖等待。
4. **共享账号安全**：不要将密码、SSH 私钥或带密钥的 URL 提交到 Git 仓库中。

