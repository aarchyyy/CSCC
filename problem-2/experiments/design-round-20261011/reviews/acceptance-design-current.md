# 本轮证据独立审计

2026-10-11；本审计只读本地源码、原始日志和命令，不连接远程，不修改正式源码、官方文件、候选或共享工具。可复查脚本为 `audit_design_current.py`，结构化结果为 `acceptance-design-current.json`。这是筛选证据审计，尚未作晋升批准。

## 当前可接受的事实

- 正式源码与本轮 control 的 SHA 均为 `55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0`。
- 两份完成的 public screen 均记录退出码 0、唯一 `SCREEN_PASS`、完整的预期 case/version/round 矩阵，每条计时实际为 200 次。缓存筛选有 3 versions × 6 cases × 2 rounds = 36 行，设计筛选有 5 × 6 × 2 = 60 行。没有遗漏 public case。
- 按命令绑定每次 correctness 调用，缓存筛选为 54 次、设计筛选为 90 次通过；分别为 3 和 5 个版本各自的内置 4、静态 6、dynamic 文件 8，共 18 项。不能把这解释为同地址动态更新、多流或 offset 压力门禁。
- `GATE_VERSION` 的 source SHA 与当前本地候选一致，且完整 receipt 与此前记录的 `BUILD_RECEIPT` 一致。screen 在远程实际检查 precision executable SHA；审计没有独立重新下载或哈希活跃远程 binary。
- tuning screen 后续已完成：4 versions × 10 cases × 2 rounds = 80 行，每条 200 次；每版本内置 4+tuning10，共 56 次 correctness 通过。FP64 split 的 dt06/dt07 为 7.214123x/7.271075x，tuning GM 1.484416x，dt08 为 0.971291x；wave64 scalar CSR GM 1.132352x；coop_balanced_small GM 1.003262x，4 个 dense case 均退化。这些仅是筛选证据。新 holdout 数据目录和 `acceptance-freeze.json` 均不存在，留出尚未开启。

## 新 fixtures 的 Python 求和差异

独立二进制的 10 个 tuning cases 在本地/远程字节一致，四个数据段的 hash 一致，CSR、模式与其它 metadata 一致。原始 manifest 的 99 个 reference spots 中，45 个仅在 `double_reference` 叶子不同，最大差约 `5.51e-14`；FP32 参考舍入全部一致。当前显式原 p 顺序的 double 累加能逐点复现远程记录；本地 `sum` 能复现旧本地记录。这解释的是诊断 metadata 的 Python 求和语义，不是输入或 kernel 数值结果变化。

当前 `fixtures()` 从精确冻结 INPUT bytes 推导独立 canonical manifest，逐项显式 double 累加，并先检查 FP32 参考舍入没有变化；原 manifest 保留。新版门禁要求远程 manifest 的全部 dictionary 与 canonical 相等，且逐文件输入 SHA 相等，没有浮点容差放宽。`20261011T095747Z-088321b0-fixtures-tuning` 已记录 `FIXTURE_EQUALITY` 与退出码 0。先前失败和较宽松的中间验证日志仍保留，不能把中间 gate 描述为最终 strict gate。

这个门禁的适用范围是当前 Python 版本组合：远程 generator 仍使用 `sum`。若未来远程更换为采用不同 sum 语义的 Python，它可能再次明确失败，不能自动接受差异。整份 JSON 的字节 hash 可因 serialization 等表示差异不同；当前比较的是完整解析内容与 INPUT bytes。

## shared harness 的缺口与本轮修复

旧 recorded screen 会重新检查 solution source SHA 和 precision binary SHA，但没有重新检查实际执行的 `build/test_spmm` 是否等于 receipt 中的 `official_sha256`。目前没有 binary 被改动的证据。root 已在新的 screen 配方补齐 official binary SHA check，并打印 `SCREEN_PLAN`、约束正 iters/rounds 与普通且无重复的版本集合。该修复只约束未来调用，不能追溯声称旧命令执行过尚未存在的 check。

`analyze_screens.py` 逐版本逐轮配对 control/candidate，计算 speedup 的中位数，再对完整 case 取等权 GM；当前完成日志的计算方向和 case 全集均正确。它保留 raw rows 和 log SHA，不按表现删 case。旧版由观察到的 union 推导全集，整组缺失一个 case 可静默消失，也不检查每行 iters、退出码或预期版本集合。root 已修复：从原始 command payload 读取 version/round/iters，从 reference manifest 或该 command 的 data_manifest 固定 case 全集，要求完整笛卡尔积、正确 iters 和退出码 0。

旧版的四条临时副本负控保留为 `acceptance-design-pre-fix.json`：删除整个 case 和把所有 iters 改为 0 会错误接受。新版已用各自复制 command/exit/log 的独立临时目录完成 7 条验证：未改控制副本通过；删除整 case、删除单 row、删除 marker、duplicate row、exit=1、全部 iters=0 都被拒绝。原始日志未改。

晋升前的独立 matched harness 也应使用冻结的预期 version/case/round/iters，source/precision/official SHA 重新检查和完整 correctness invocation。当前 fixed argv 均符合约束，未见路径逃逸或零迭代真实调用。新版 analyzer 尚不独立核对 GATE_VERSION/build receipt；本审计脚本已对当前三份完成日志额外核对本地候选 SHA 与 recorded receipt 的一致性。

## FP64 split 的真正保证

源码 `4005e848…` 对 finite FP32 输入、合法 int32 CSR、IEEE 转换/舍入、无 reassociation 的数学论证是保守的。FP32 两操作数先转 FP64 后的乘积可精确表达，误差来自加法。原 p sequential reference 与分段归约的误差均受 absolute term sum 约束，`4*DBL_EPS*n*S` 留出较大系数余量；输出两次 FP32 舍入也计入 gate。只有计算界不超过 0.0005 才直接写分段结果，原 checker 的绝对容差为 0.001。gate 拒绝后按原 p double 累加再 cast，复制 CPU reference 的算术结构。

因此支持的是有条件误差保证和明确回退，不能写“FP64 拆分无条件更接近 checker”。`2^100,-2^100,1` 跨段反例足以让 ungated double split 返回 0，而 sequential checker 返回 1。本候选 real-card stress 已有 9 cases × 正反序 2 轮，全部 finite、guard、原容差通过，包括这条新反例、M 尾 owner、dirty C、同地址改输入和非默认 nonblocking stream。

GPU stress 尚无专门验证 FP32 subnormal input 的转换语义，CPU subnormal oracle 不是设备证明。若报告宣称覆盖 arbitrary finite FP32，应补专门的 subnormal conversion/乘积组合，或明确证明的 IEEE 假设。旧 FP32 split 和本轮第一版 `negative_fp64_ungated` 的 compile failure 不是成功的 numerical negative control；修复版 v2 尚待实测。本候选的全局正确性也不能由重行分支证明推及未改的 FP32 fallback。

原始实际 executable 的 ISA metadata 已表明重行 kernel 固定 LDS 为 18464 B，41 VGPR、62 SGPR、private/spill 为 0，静态指令 2186。普通 wide scalar CTA 即使 early return 也有该 kernel 的资源税。源级度数 guard 不会令静态 LDS 配额归零。静态资源本身不能证明动态 occupancy 或某个 slowdown 的唯一原因。

`fp64-heavy-review.md` 页首“尚未设备编译/实测”已陈旧，最终记录需要改成上述限定证据。

## coop_balanced_small 源码边界

仅 small aligned vector4 路径被改变；wide dual4、wide scalar coop、small scalar、host ABI/stream/grid 均恢复正式路径。合法 M>0 的 CSR 中，`degree*M < 2^62`，`4*rp[M] < 2^33`，uint64 比较不会溢出。`rp[M]` 是必要的 M+1 endpoint，访问有界。

每行 degree 判断对自身 32-lane logical group 一致。selected 行的输出尾 lane 仍参加 metadata shuffle，只把 B/C 存取放在 `valid_output` 下；两个 half wave 可以分支不同，shuffle width32 保持彼此隔离。没有 CTA barrier，故不同 selected 行不会导致屏障不一致。M 尾行 degree=0，不选择合作且不写 C；float4 对齐和整组尾部受原 host guard 保证。未发现 tail、shuffle 或 uint64 guard 的正确性问题。

guard 意味着 degree>=128 且 degree<=4×当次矩阵平均行长，仅是运行时结构启发式；不能证明所有多峰分布都会合理分流。是否收敛收益、是否有额外 endpoint/64-bit compare/寄存器开销，应以新实际 ISA 与完整 screen 判断。更改 guard 后不能复用已暴露 holdout 作验收。

## 当前仍缺的晋升门禁

1. tuning screen 已完成；需要综合完整 case 和回退代价选机制，候选仍未晋升。
2. 选定源码、阈值、编译参数、timing protocol 的 SHA freeze 后才开启全新 holdout，不据其结果调参。
3. selected candidate/control 的 6 对独立 AB/BA process × 200，覆盖 public 和完整 holdout；按 fresh binary/source/hash 和全矩阵严格复算。
4. 同地址输入内容更新、dirty C、offset pointers、两流/非默认流、形状转换、M/N 尾部、数值压力与对应 negative control。
5. steady event、完整调用与冷启动分开记录，不能用旧 freeze 的环境成功代替本轮结果。
6. 将旧 source/package hash 与新源码晋升决定明确绑定；当前保持正式 553 和旧提交包可回滚。没有官方隐藏成绩、排名和对手证据，不能证明获奖目标已达成。
