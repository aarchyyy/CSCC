# 先导杯第二题：新账号 DCU 操作手册

本手册对应 2026-10-08 的迁移。开始续作前先读同目录 `HANDOFF.md` 和 `problem-2/AGENTS.md`。Codex 在本地 Mac 编辑源码；新账号登录节点承担存储和容器调度；实际编译、正确性测试和性能测试在 DCU 容器内完成。

本轮 SSH 路由、挂载、选择性恢复、`dcu-run-new`、dry-run 无写入和正式源码同步均已有真实证据。`p2-test-new --baseline --iters 50` 的验收轮 `20261008T093359Z-015d20b84e40` 已完成，退出码 0、18/18 正确性通过、6 项性能完整，并收到最终成功标记。后续测试仍须逐轮核对日志和源码哈希，不能把本轮成功当作未来每轮成功。

## 1. 固定边界与路径

- 本地仓库：`/Users/renfate/Desktop/先导杯/CSCC`。
- 本地唯一正式解题文件：`/Users/renfate/Desktop/先导杯/CSCC/problem-2/第二题/测试代码/solution_template.hip`。
- 唯一授权 SSH Host：`scnet-new`；登录用户：`scnuz0kitg`。
- SSH 地址：`220.249.115.212:65032`，由本机 SSH 配置解析；工具不复制密钥内容。
- 登录节点工作区：`/work/home/scnuz0kitg/p2-workspace-20261008`。
- 容器工作区：`/root/private_data/p2-workspace-20261008`。
- Namespace：`account-1501687613687808-95ca83b5`；容器名：`xiandaobei`。
- 原迁移压缩包：`/work/home/scnuz0kitg/CSCC/CSCC.tar.gz`，保留原文件。

禁止执行旧 `~/bin/dcu-run`、`~/bin/sync-second`，禁止连接旧共享账号。旧文档里的 `scnet`、旧用户名、旧 Pod 和路径是历史记录，不能复制执行。禁止修改官方 evaluator、header、`run_all.sh`、CMakeLists 或数据，禁止运行数据生成器。迁移没有授权 kernel 性能优化、自动 commit/push/merge、重置工作区或删除分支。

SSH 继续使用本机已有密钥与主机身份校验；不复制私钥、token、密码或 kubeconfig 内容进入仓库，不开启 agent forwarding，不修改 SSH 安全策略。

## 2. 本轮已验证的环境

`logs/ssh-route.txt` 记录 `scnet-new` 解析为新用户、正确地址和端口，`IdentitiesOnly=yes`、`ForwardAgent=no`、`StrictHostKeyChecking=ask`。

`logs/preflight.log` 记录实际登录用户 `scnuz0kitg`，登录节点 `wh-login02`，本次发现的 Pod 为 `cgrp-pb390dgk-6f4c766c76-j4lgg`。这个完整 Pod 名只用于复核本轮证据，工具每次调用都会动态发现运行中的 Pod，不依赖这个旧名称。

本轮容器镜像为 `image.ac.com:5000/dcu/admin/base/jupyterlab-pytorch:2.4.1-ubuntu22.04-dtk25.04-py3.10-devel`；已检测到 `/opt/dtk/bin/hipcc`、`/opt/cmake/bin/cmake`、Python 3.10.16、PyTorch 2.4.1 和 HIP 6.1.25065。PyTorch 与 SMI 均看到一张 `Z200SM_80`，显存 16368 MiB，PyTorch 返回 `torch.cuda.is_available() = True`。

`logs/storage-archive.log` 的 `MOUNT_PROBE=PASS` 证明上述登录节点工作区与容器工作区共享存储。预检时 `/work` 为 450G、可用 431G；这是当时的容量快照，后续空间问题仍需查看本轮报错。

`initial-state.json` 保存迁移开始前的仓库分支 `feat/p2-solution`、HEAD `6780d91ffa6b6b3c5be46db7b0eebb097547c56b`、tracked 工作区干净状态，以及旧工具哈希。初始正式解题源码 SHA256 为 `55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0`；每次测试必须使用该轮实际源码哈希，不能默认它仍与初始值相同。

## 3. 恢复内容和工作区布局

先扫描压缩包，再按 `restore-plan.json` 精确选择文件。压缩包包含 45146 个成员、大小为 1423404384 字节；没有完整展开历史构建、实验副本或嵌套压缩包。

本轮选择性恢复 21 个文件，共 25097912 字节，约 25.1 MB：

- `reference/测试代码/`：4 个受保护文件，即 CMakeLists、header、evaluator 和 `run_all.sh`。
- `reference/数据集/`：6 个静态 `.bin` 和 `dynamic/frame_00.bin` 至 `frame_07.bin`，共 14 个公开数据文件。
- `baseline/solution_template.hip`：1 个原始模板，SHA256 为 `1225879a6b0e39a132bc5516050121593565bbd75d61d593c054d1b3be53aad7`。
- `provenance/`：赛题说明和数据生成脚本，共 2 个来源文件；数据生成脚本只保留来源，不能执行。

4 个测试代码文件来自压缩包的 `cscc-p2-final-submission-20261005-v1/submission/测试代码/`，其字节哈希与当前本地受保护文件一致；数据、原始模板和来源文件来自 `cscc-problem2-20261003-113747/package/`。完整成员名、目标路径、大小和 SHA256 见 `restore-plan.json`。

远程布局为：

```text
p2-workspace-20261008/
  reference/测试代码/          # 受保护测试代码
  reference/数据集/            # 受保护公开数据
  baseline/solution_template.hip
  provenance/
  reference-manifest.json
  restore-result.json
  source-snapshots/<源码SHA256>/solution_template.hip
  runs/<本轮独立标识>/          # 本轮源码副本、构建和测试产物
```

`reference`、`baseline` 和 `provenance` 在工作流中作为不可变输入使用。`reference-manifest.json` 保存 SHA256 门禁；同步和测试前都核对受保护内容，测试结束再次检查。每轮在 `runs/<本轮标识>/测试代码/` 制作官方代码与所选解题源码的副本，在 `runs/<本轮标识>/build/` 独立构建，并把该轮 `数据集` 链接到受保护 reference 数据，不覆盖官方文件或混用旧二进制。容器使用 `.p2-test.lock` 的非阻塞文件锁覆盖编译、测试和结束后检查；另一轮占用时明确失败，避免并发测试相互干扰。

恢复脚本 `bootstrap/restore-selected.sh` 先核对远程用户与 HOME，只接受清单中的相对路径、普通文件和精确大小，拒绝绝对路径、`..`、软硬链接、重复成员、越界目标及已有目标，逐文件核对 SHA256，并以 exclusive create 写入。恢复完成后检查所有请求成员都存在，复核压缩包大小和 mtime 未改变，再计算压缩包 SHA256。

`restore-result.json` 记录 `archive_preserved=true`，原压缩包 SHA256 为 `3c3b85384b04d0a77c6f929438e6ea8132256b934f3289a7e969c08bb70b55b4`。恢复脚本不是覆盖式安装器：在本轮已恢复目录重跑应拒绝覆盖，不要删除现有工作区来强行重跑。若以后确需重新迁移，先核对归档和清单，在另一个空的隔离工作区制作明确的新恢复计划。

## 4. 日常操作

用户说“在 DCU 上运行第二题测试”时，在本地执行：

```bash
~/bin/p2-test-new
```

工具应完成允许文件的同步、容器内独立构建、完整公开正确性测试和 6 项静态性能测试，并把本轮日志带回 Mac。

只检查同步条件，不写入远程源码快照：

```bash
~/bin/sync-second-new --dry-run
```

`--dry-run` 仍会只读连接新账号，检查远程 reference 和本地受保护文件，显示允许源码的 SHA256 与快照目标。退出码为 0 仅代表同步门禁通过，不能证明编译或测试通过。

只同步当前正式解题文件：

```bash
~/bin/sync-second-new
```

同步读取固定本地仓库中的一个普通源码文件，拒绝软链接和明显凭证内容；不会整目录传输。新快照以源码 SHA256 命名，原子创建并回读验证；相同源码可重复同步且不会覆盖快照，已有同名快照内容冲突时拒绝继续。

本轮真实结果保存在 `logs/sync-dry-run.json`、`logs/sync-upload.json` 及各自 stderr。`logs/dry-run-no-writes.log` 的 `DRY_RUN_NO_SOURCE_WRITES=PASS` 证明 dry-run 没有创建 `source-snapshots`；正式同步返回 `created=true`、`synced=true`，源码 SHA256 为 `55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0`，reference manifest SHA256 为 `74343d6ac3667bc76b2c5d1dc6196b5a9f534a76e82a575cb7342709c3129fed`。

运行原始模板 baseline：

```bash
~/bin/p2-test-new --baseline
```

baseline 仍先同步固定正式解题文件，然后选择受保护的原始模板作为本轮测试源码，不覆盖当前正式解题源码。`summary.json` 的 `source_sha256` 是实际被编译的原始模板哈希，`synced_source_sha256` 是同步的当前正式解题文件哈希。`--iters` 默认 50，接受 1 至 1000000 的整数；需要改变性能循环次数时显式传入，例如：

```bash
~/bin/p2-test-new --baseline --iters 50
~/bin/p2-test-new --iters 50
```

比较 baseline 与当前方案时，使用相同数据和 `--iters`，保留各轮日志与源码哈希，不跨机器或跨模式直接解释速度差异。迁移验证仅建立可用开发环境，测试成绩不等于正式比赛成绩。

运行任意已授权容器命令时，给 `dcu-run-new` 传入一个完整 shell 命令参数：

```bash
~/bin/dcu-run-new 'hostname; whoami; pwd'
~/bin/dcu-run-new 'python3 -c "import torch; print(torch.__version__); print(torch.cuda.is_available())"'
```

命令使用 base64 穿过 SSH 命令字符串边界；中文、空格、引号、多行内容和字面 `$`、反引号已有验证。保持本地单引号，避免本地 shell 提前展开命令。命令 stdout/stderr 和退出码逐层保留，不分配 TTY；runner 不向容器转发调用者 stdin。

## 5. 判定本轮成功与读取日志

完整测试成功必须同时满足：远程测试退出码 0、18 项正确性全部通过、6 项静态性能均产生有效结果，以及官方 `run_all.sh` 输出最终 `ALL PUBLIC TESTS PASSED`。18 项包括 4 项内置正确性、6 项静态数据和 8 项动态数据。没有最终成功标记、日志截断、传输失败或结果数量不符，都不能报告本轮成功。

`p2-test-new` 每次打印本轮 `summary.json` 的绝对路径。本地目录为 `/Users/renfate/Desktop/先导杯/CSCC/problem-2/migration/20261008/runs/<run_id>/`，保留以下文件：

- `summary.json`：状态、失败阶段、实际源码哈希、18 项正确性、6 项性能及远端路径。
- `run.log`：本地接收的原始运行输出，含环境、编译、测试和退出标记。
- `exit-code.txt`：该轮返回码。
- `command.json`、`command.sh`：本轮 payload 与实际容器运行命令。
- `sync.stdout.json`、`sync.stderr.log`：同步结果与错误输出。

远端保留 `/root/private_data/p2-workspace-20261008/runs/<run_id>/run.log`、`command.json`、`exit-code.txt` 及源码副本、独立构建。本地日志通过 runner 实时回传并 flush 到磁盘；远端同时通过 `tee` 保留官方运行输出。要看性能数字，读取本轮 `summary.json` 的 `benchmarks` 并用 `run.log` 核对，不能读取历史轮次或凭终端最后一行推断结果。

本轮 baseline 的具体日志目录已经验证，可以直接读取：

```bash
cd /Users/renfate/Desktop/先导杯/CSCC
cat problem-2/migration/20261008/runs/20261008T093359Z-015d20b84e40/summary.json
cat problem-2/migration/20261008/runs/20261008T093359Z-015d20b84e40/exit-code.txt
tail -n 50 problem-2/migration/20261008/runs/20261008T093359Z-015d20b84e40/run.log
```

该轮 `summary.json` 确认 `baseline=true`、`iters=50`、`success=true`、`exit_code=0`、`correctness_passed=18`、`correctness_total=18`、`benchmarks_complete=true` 和 `all_public_tests_passed_marker=true`。此 baseline 验收证明完整环境链路可用；未来默认入口使用当前正式解题源码时，必须检查那一轮的独立结果。

已存在的迁移证据可以直接只读查看：

```bash
cd /Users/renfate/Desktop/先导杯/CSCC
cat problem-2/migration/20261008/logs/preflight.log
cat problem-2/migration/20261008/logs/ssh-route.txt
cat problem-2/migration/20261008/restore-result.json
cat problem-2/migration/20261008/logs/runner-real-checks.json
cat problem-2/migration/20261008/logs/runner-selftest.log
```

`logs/runner-real-checks.json` 已记录 PyTorch检查、含中文引号多行命令、stdout/stderr + `exit 37`、`false` 的真实调用结果，均匹配预期退出码。`logs/runner-selftest.log` 记录 15 项 runner 测试通过，包括 SSH/kubectl 失败、错误用户/HOME、无 Pod、多 Pod、缺失容器和容器未 Ready 等场景。这些仅证明 runner 的传输、路由和错误传播行为。

## 6. 故障定位与重复操作

1. **SSH 身份或连接失败**：先读该轮 stderr，核对 `scnet-new`、新用户及 `logs/ssh-route.txt`。不要改成旧 Host、复制凭证、关闭主机身份校验或擅自重建密钥。
2. **找不到 Pod、多个匹配 Pod、容器未就绪**：runner 会停止，不会任选一个 Pod。保存报错；检查新账号工作负载状态，待唯一匹配 Pod 及 `xiandaobei` Ready 后重试新入口。
3. **受保护文件哈希不符**：先定位报出的本地或远程路径，和 manifest 对比。禁止修改 manifest 来绕过检查，禁止通过重新生成数据或覆盖 official 文件继续测试。
4. **同步失败**：先跑 `--dry-run` 复核门禁；已有源码快照冲突须保留现场。源码同步成功后才进入编译，不能用残留旧二进制代替新构建。
5. **编译失败**：读取该轮环境及编译原始输出，确认 `hipcc`、CMake 和选用的源码哈希。先根据具体错误定位，不盲目安装依赖或改官方 CMakeLists。
6. **正确性失败**：读取第一个失败 case 的原始输出和数值误差，保留该轮源码与日志；没有完整正确性通过时不把性能数值当作有效优化结论。
7. **性能或日志取回失败**：核对 6 项静态结果、退出码与最终成功标记；保留远程独立运行目录，先确认该轮实际状态，再重试日志读取或启动新的独立轮次。

同一源码可以重复同步；每次测试使用新运行目录和新构建，历史轮次仍可审计。不要覆盖旧日志、复用不明构建目录、自动清理远程历史目录，或将历史成功复制为当前结论。所有迁移成果留在本地工作区供用户审阅，不自动提交或推送 Git。
