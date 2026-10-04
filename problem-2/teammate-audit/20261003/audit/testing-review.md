# 队友第二题测试、仿真与基准可信度审计

审计对象是 `origin-snapshot/problem-2/` 的 Git 快照：main `76bea222`，第二题最后提交 `0fdd67de65438505ec3f1d4934e203883d9f92b5`。同时读取了同级 `commit-details/` 的 9 个提交说明及相关 diff。未修改、合并或运行我方正式实现；我方现有实测 vector4 仍是比较基准。本审计没有运行 GPU，没有重测队友性能。

下述源码路径和行号均以 `../origin-snapshot/problem-2/` 为根。证据重现位于 [`repro/`](repro/)，只使用 CPU mock 和独立故意错误实现；二进制置于 `/tmp/peer-contract-repro/`。

## 结论

可以保留队友的工程思路：不改公开评测的 CPU 调试层、负例验证意识、独立脏 C 契约测试、参数化 A/B、兼容设备属性字段的探针、固定文件清单和逐字节打包回读。现状却不足以支持“正确性全绿、可直接外推真实 DCU、瓶颈已经定位、L2/gather 天花板已经证明”，更不能据其 1.85–9.42× 文档数字判定优于我方 vector4。

本审计实证了两个错误实现仍获契约测试 15/15：全部输出 NaN；空 mask 时完全不写 C。另复现了 builtin 前三项 FAIL、第四项 PASS 被包装脚本计为 PASS。还发现确定的 L2 带宽计算倍数错误和 RNG 分布错误。以下将实证 bug、源码可确定的缺口，以及尚未 GPU 验证的推断分开说明。

## 1. 正确性 checker 的实质漏检

### 1.1 高优先级：全部 NaN 输出被报告为零误差 PASS

`交付包/test/test_contract.hip:115–123` 和 `220–228` 用 `if (e > inf_err)` 更新最大误差，没有 `isfinite`。`e=NaN` 时比较永远为假，`inf_err` 保留为 0。这是沿用公开评测的 NaN 盲区，并未被新增契约测试补上。

实证命令：

```bash
bash problem-2/teammate-audit/20261003/audit/repro/reproduce_contract.sh
```

`repro/all_nan.cpp` 令 `ns_spmm` 与 `ns_spmm_fused_mask` 的全部输出为 quiet NaN，不执行任何正确计算。用未改动的队友 contract 和 mock 编译，实际退出 **0**，输出 `ns_spmm 契约 5/5，掩码融合 10/10`。完整输出为 [`repro/all_nan.log`](repro/all_nan.log)，退出码见 [`repro/status.log`](repro/status.log)。这验证的是 checker 漏检，不是队友正常实现会输出 NaN。

修复要求：显式拒绝 NaN/Inf；先让错误数值、NaN/Inf、未写输出等负例被拒绝，再把 checker 用作优化门槛。我方独立 harness 已有这一机制。

### 1.2 高优先级：fused 空 mask 测试使用的“脏 C”太接近零

`test_contract.hip:106–107` 用 `hipMemset(d_C, 0xAB, ...)`。IEEE fp32 的 `0xABABABAB` 约为 **-1.2198e-12**，并非能可靠检出漏写的非零大哨兵。空 mask 的参考结果为零，算子直接 return 留下这些值，仍远小于 `atol=1e-3`。

`repro/skip_empty_fused.cpp` 对其他情况按 CPU double 正确计算，但检测到空 mask 后直接 return、不写 C。未改动的契约测试实际退出 **0**，仍为 5/5 + 10/10；`empty_mask` 报 `max_abs_err=1.2198e-12`。证据为 [`repro/skip_empty_fused.log`](repro/skip_empty_fused.log)。普通 SpMM 部分预填 3.0f（`test_contract.hip:210–212`）有意义，可以保留；fused 应改用明确、足够大的有限值，并检查重复调用覆盖。

## 2. 包装脚本会遗漏失败，计数不能等同真实用例通过数

### 2.1 高优先级：builtin 只保留第四项，并丢弃子进程失败状态

`仿真/run_local.sh:65–78` 与 `交付包/bench/run_all.sh:122–133` 把输出送入 `grep ... | tail -1`，然后只判断保留的行是否含 PASS。官方无文件参数会跑 4 个 builtin，并在任何一项失败时返回 1（`测试代码/test_spmm.hip:322–330,333–356`）。两包装脚本只启用 `set -uo pipefail`，未启用 `-e`，也不读取命令替换的返回码，因此 pipefail 检出非零状态后仍继续数 PASS。

轻量实证：

```bash
bash problem-2/teammate-audit/20261003/audit/repro/pipeline_status.sh
```

它使用相同过滤和判断代码，模拟前三项 FAIL、第四项 PASS、进程退出 1，输出：`original_pipeline_status=1 filtered_verdict=PASS`。证据 [`repro/pipeline_status.log`](repro/pipeline_status.log)。这是对包装逻辑的确定复现，无 GPU 或正式源码修改。

文档中的 `15/15` 实际是 **1 次 builtin 进程 + 6 静态文件 + 8 动态文件**，而应验收的公开逻辑用例为 **18**。`32/32` 实际是 **1+6+8+17** 个被计数条目；真实逻辑用例为 **35**。因此 `实验台账.md:104,151–156,207–211`、`HANDOFF.md:105–107` 的计数不能证明前三个 builtin 正确。

### 2.2 Makefile 的文件用例失败会被管道隐藏

`交付包/Makefile:103–108,113–119` 在默认 shell 中使用 `test_spmm | grep | head | sed`，没有 pipefail 或保存 `test_spmm` 返回码。只要末端 sed 成功，文件用例即使打印 FAIL 并退出 1，整个 recipe 仍可能返回 0。builtin 的直接调用和契约的直接调用可以使 make 停止，但不能弥补外部 14 个文件的失败传播缺口。

### 2.3 缺少数据或契约时可以“成功完成”少测的一轮

`仿真/run_local.sh:87–110` 在数据/边界生成失败后跳过文件；`119–126` 找不到 contract 时跳过，但 `CONTRACT_FAIL` 仍为 0，后面报告 PASS。`bench/run_all.sh:57–75` 生成失败时明确警告只跑 builtin，却没有把缺少 6+8 文件视作验收失败。Makefile `82–90` 也可警告后继续；只在静态和动态清单都为空时重生成，不能修复缺一部分或个别文件的情况。

警告有助排查，应保留，但最终“完整通过”必须要求预期数据文件存在、数量和 SHA 已核对、所有指定测试实际运行、子进程返回成功。公开原入口 `测试代码/run_all.sh:3,34–43` 使用 `set -euo pipefail` 并直接运行评测，不经过上述截断过滤，失败传播更可靠。

## 3. contract 的随机分布存在确定 bug，覆盖面比标签窄

`test_contract.hip:44` 的 `next()` 返回 `s >> 33`，最多 **31 位**。`45` 再右移 8 位并除以 `2^24`，实际 `uni()` 在 **[0,0.5)**，不是注释所写 [0,1)。`46` 的 `sym()` 实际在 **[-0.5,0)**，不是 [-0.5,0.5)。结果：

- W、B、CSR values 全为负值，乘积多为非负，基本没有正负相消的数值压力。
- mask 标称 density 小于 0.5 时实际概率约为其两倍；density ≥0.5 时全激活。
- 例如实证日志中 density=0.30 的 `vec4/dense_mask` 是 88/128=0.688；density=0.50 的 N=1 是 32/32；density=0.60 的 K=33 是 33/33。

LCG 仍具有确定性，固定种子和 CPU double 参考值得保留；必须修正输出位数/除数并检验实际分布。CSR 的列索引使用替换采样（`160–162`）确实覆盖重复与乱序列，5 个 CSR 脏 C 测试确实覆盖部分 scalar/vector 和全空行。但行长度被截到 K（`159`），没有测试合法重复列导致 `row_length>K` 的超长行；也没有 M/N/K=0、C/B 地址偏移、输出保护区、重复调用覆盖或同地址结构更新。

fused 的 `K_not_mult32` 仅为 k<K 设置 mask（`82–87`），末 word 的额外 bits 始终为 0，因此不能检出实现未屏蔽 k≥K 的高位。K=0、脏 C 覆盖、最后 word 额外位及非默认流应分别测试。此处不把 fused 的结果等同普通 SpMM。

## 4. CPU mock 的适用边界

`仿真/include/hip/hip_runtime.h` 明确披露只用于本地正确性，性能无意义（`15,267–268,376–378`）；这应保留。mock 自检覆盖共享内存可见性、索引、32-lane shuffle/vote、mutex 原子操作等小模式，有实际调试价值。`gen_edge_cases.py:84–156` 的 17 个边界文件覆盖空 CSR、K=0、窄 N、尾块、重复乱序、稀疏长尾和宽 B，独立于公开数据，固定 seed，且仅依赖标准库；这是可保留的工程资产。

但“本地结论可直接外推 DCU”（`实验台账.md:36–37`，设计文档 `128`，`HANDOFF.md:84–85`）必须拒绝：

- `hip_mock_launch:270–271` 忽略 stream，逐 block 执行，并 join 全部 host 线程后才返回（`276–310`）。`hipMemsetAsync:335–338` 实际同步；`hipDeviceSynchronize:339` 无操作。不能证明 stream 依赖、真实异步错误、双流并发、跨 block 调度或 GPU 原子归约顺序。
- `HipWarpShared:117–120` 和启动器 `274,283–304` 固定 32-lane；shuffle 的 mask 参数被忽略（`152–183`），`__syncwarp` mask 也被忽略（`143`）。不模拟 gfx906 的 wave64，也不能验证任意 partial-active mask 或 width=64 原语。
- `float4` 仅为普通 4-float struct（`66–68`），没有原生向量的 16-byte alignment；host malloc、host 解引用和 CPU 的错误行为不能证明 HIP device 指针访问、向量地址对齐和 GPU 越界安全。mock 同时把零 grid 当作不做工作，而没有 HIP 零网格启动错误。
- `__shared__` 展开为 static（`47–52`），不同 block 串行复用，无法覆盖真实独立 block 状态及运行时 shared memory。
- 内置数据依赖 C `srand/rand`（公开 `test_spmm.hip:243–259,263–283`）。固定 seed 不保证 MinGW、macOS 与 Linux 的 C rand 算法相同；参考判据源码一致并不代表三地输入逐字节一致。

mock 自检不是 checker 的负例自检；原自检也没有检查所有 HIP API 返回值（如 `mock_selftest.cpp:88–94`）。其 vote 测试让同一 warp 的多线程无同步写相同输出位置（`54–57`），在 C++ 内存模型下有 data race；即便值相同且观察到 PASS，也不构成严格的 host 并行语义证明。本审计没有运行 TSan，对此为源码层面的判断。

## 5. 性能探针存在计算和实验设计问题

### 5.1 高优先级：L2 GB/s 被多乘一次迭代数

`probe_device.hip:182` 的 `bench_stream()` 已返回 **总 event ms / iters**。`275–278` 的 L2 输出却使用 `bytes*iters/(这个平均 ms)`，重复乘了 iters。4 MB 缓冲对应 iters=128，所以该公式高估 **128 倍**。DRAM 输出 `257–259` 用 `bytes/平均ms` 没有此倍数错误。

因此台账 `286,290–291` 与 handoff `170,173–177` 的“L2 8781.6 GB/s、证明 B 常驻 L2、随机访问仅为顺序速度 4–7%”不能成立。若历史数字确实由当前同版公式生成，纯算术除以 128 约为 68.6 GB/s；这只是公式更正推导，**不是本次新实测，也不能补成可靠 L2 基准**。

### 5.2 微基准的观察结果不足以构成带宽上界

gather 三个内核的唯一路径副作用均是条件写 `acc.x`（`80–98,115–143,147–162`），`acc.y/z/w` 不参与任何可观察输出。编译器可以消除后三个分量的累加及相关载入，而 `bytes:320–343` 按所有 N 个 float 计数。没有实际 ISA/反汇编，不能断言 GPU 已发生 DCE，但足以否定“名义 float4 载入量已证明”和据此算出的严谨上界。stream 内核 `72` 的条件成立时使用全部分量，和 gather 情形不同。

顺序 gather 每个 A 行都读取同一组 B 行 p=0..len-1（`146–162`），随机 gather 每行使用独立随机 ci（`308–314`）。该对照同时改变行号顺序、跨行复用和有效工作集，不是注释 `110–112` 所称仅改变一个变量。unroll 对照本身是有价值的候选实验，但收益只能描述为此特定合成访问模式的结果，不能唯一归因于 MLP 或宣布“唯一出路”。

`349–350` 标为“顺序/随机”的比值打印 `ms_seq/ms_random`，与通常的吞吐/加速比 `ms_random/ms_seq` 方向相反。`bench_launch:189–198`、`bench_stream:169–180` 等大多数 HIP 事件、同步、memset/copy 也未检查返回码和 launch 错误。失败或无效事件可能产生无意义数字，但脚本仍继续。

另外 `bench/run_all.sh:92` 编译 probe 没有显式 `-O3 -std=c++17`，SpMM 编译在 `101–103` 则明确启用。探针与真实内核不能在未经确认的不同编译配置下承担“已定位同一瓶颈”的证据责任。B 容量小于 L2 仅表明可能驻留；还需要缓存行为或受控测量证据，不能从容量或此错误 GB/s 推导常驻事实。

## 6. A/B、源码路径和性能数字的证据等级

`bench/ab_variants.sh:72–74` 为每个变体编译同一实现文件和同一公开评测，均用 -O3/C++17；同一可执行文件内官方 naive 和候选采用相同编译配置，默认宏只改变候选，这是有意义的同轮对照设计。公开 `test_spmm.hip:184–194,223–230` 确实 warmup 5 次、HIP events 测全 `ns_spmm` 调用、并计 `2*nnz*N`；队友没有改公式或偷换为 dense FLOP。

但 A/B 当前只能用于筛选，不能承担最终验收：

- `ab_variants.sh:77–82` 只验 **第一个静态数据集**；其余文件 `86–92` 仅 `--bench`，不会验证正确性。默认第一文件是字典序 block 数据，不能覆盖所有 shape 分派、scalar fallback、空行、stream 和动态结构刷新。
- 基准输出同样被 grep/head 截断且未检查进程返回码；失败显示 NA，但最后 DONE 通常仍退出 0。正确性也仅检查 PASS 字串。
- 候选按固定顺序跑一次，没有至少三独立轮、随机/交错顺序、原始时延、median/range 或资源忙检测。当前输出只有两位加速比和 GFLOP/s（`89–92`）；公开时延三位 ms，17–18us 案例会明显舍入。没有纯 call+wait wall time、冷启动或动态同地址逐帧算子时间。
- `WITH_DYNAMIC=1` 仍逐文件启动新进程（`47–49,86–88`）；`run_all.sh:136–137,162–163` 也是如此。因此动态文件 PASS/计时只证明各帧静态结果，不能证明同一进程/同地址内容更新、缓存分类刷新和双流隔离。uniform 生成器相同 M/K/N/density 还使动态帧 row_ptr 相同，变化主要在 ci/values/B。
- 包装脚本仅显示路径，未保存源码/数据 SHA、完整命令、每一步 exit 或原始 stdout/stderr；文档中的远程数字没有与当前源码 blob SHA 绑定。9 个提交包括实现、默认路径修正和新增编译开关，历史摘要不能自动视为当前版本的完整验收。

`测试代码/CMakeLists.txt:13–16,26–29` 始终链接 **测试代码/solution_template.hip**，该文件仍是题面基线；交付实现位于 **交付包/submission/solution_template.hip**。bench 和 Makefile 的 IMPL 默认值指向交付实现（`run_all.sh:24,101–103`；`Makefile:41,62–66`），所以这些入口确实编译候选；直接运行未同步替换实现的公开 CMake/run_all 入口则可能只测题面基线。这是必须标注清楚的路径差别，不是修改公开 evaluator 得分。

队友 CMake 不设置 Release，直接 hipcc 脚本显式 -O3。因此与其单独运行默认 CMake 模板的比较必须重建成相同 flags；不得把编译 flags 差异归因于算法。其脚本内同一 binary 的 naive/candidate 对照较公平，但仍不足以与我方现有 vector4 实测作跨实验比较。

已由主代理逐字节核对：队友 `ns_spmm.h`、`test_spmm.hip`、`generate_dataset.py` 与我方正式冻结文件相同。本机现有 Python 缺 NumPy，本审计没有安装依赖或重生成公开数据；即便生成器和 seed=0 一致，队友历史远程实际读取的 14 个 bin SHA、NumPy 版本及文件完整清单仍未提供，不能声称已核对同一实测数据。打包脚本 `make_remote_pack.sh:21–31,48–55` 的固定清单与逐字节回读可以保留，它能证明包内源码和工作区相同，却不包含 bin、实际远程编译路径或运行源码 SHA，也未把本地 17 边界文件送到远端。

## 7. 适合保留的工程部分与必须拒绝的结论

可保留：固定 seed 的独立边界数据格式、CPU double 参考、普通 CSR 的有限大脏 C、负例设计、明确 IMPL/TEST_DIR/DATA_DIR、A/B 编译宏、设备属性 SFINAE 兼容、失败编译日志、固定打包清单与逐字节回读。应以独立工具或实验资产保留，不覆盖我方正式 vector4 或冻结公开文件；修复后的契约和脚本再进入验收流程。

必须拒绝作为已证明结论：

- “32/32、15/15 等于完整 correctness gate”；它们既有计数折叠，又有 builtin 与 NaN 漏判。
- “CPU PASS 可直接外推真实 DCU”；mock 不模拟 wave64、向量对齐、异步 stream、并发及 GPU 错误。
- “空 mask 覆盖正确、所有 fused 退化边界已验证”；当前脏值测试实证漏写也能通过。
- “L2 8.8TB/s、B 常驻 L2、真实算子已达 gather 天花板、唯一出路是跨行复用”；存在确定公式 bug、观察副作用不足及多变量实验设计。
- “队友 1.85–9.42× 可证明优于我方 vector4”；缺同源码/数据/flags/设备、同轮对照和重复测量，文档记录应保留为历史待复核结果。

如后续授权比较，先单独构建队友版本，通过我方全部公开+独立正确性 gate，再在同卡空闲时按我方相同 flags、相同 14 文件 SHA 和同轮 naive 计时做至少三轮对照，附完整日志和 source SHA。当前不建议从这些文档数字选择或合并候选。
