# 单进程配对计时探针（2026-10-18）

本目录只诊断计时稳定性。它不更改 R3/R4/R5 的任何分数、门槛、冻结输入或否决结论，也不修改正式 d429。

## 已有证据与未知

R5 的 `matched_bench.hip` 直接调用官方 evaluator 的 `time_ms`：5 次预热并同步，默认流上记录开始 event，主机循环提交 `iters` 次完整 `ns_spmm`，再记录结束 event 并同步。event 的两次设备时间戳之间可以包含队列耗尽产生的设备空闲，因此它包含真实 host 调用方式的影响，不能直接解释为纯设备指令时间。

R4 `reviews/timing-diagnostic-review.json` 的同一 ELF A/A 负控在新 N40 上出现 0.408×（200 次）以及 0.448×、2.074×（2000 次）的原始配对比值；单纯增加迭代数没有消除波动。这说明异常不只发生于候选代码，但不证明 CPU 配额、驱动、时钟或任何单一根因。R5 保护组失败仍是失败。

## 两对象的兼容策略

直接链接两个原始 `solution_template.hip` 会冲突：除了两个 C 接口，`launch_dual4`、`launch_coop_wide8` 等 helper 也有外部 C++ linkage。只改 `ns_spmm` 名字不够。

`prepare_bundle.py` 独占创建新目录，拒绝软链/非常规输入，核对官方 header/evaluator 固定 SHA256，再复制 A/B 原始字节。A 默认绑定 d429，B 可显式传 `--expected-b-sha256`；若对调源映射，必须显式传相应的 `--expected-a-sha256`。每个 wrapper 先在全局预 include 当前源码的全部依赖，再宏改名两个 C 接口，并将原源码 include 到独立 `diag_variant_a/b` namespace。这样 helper、匿名 namespace kernel、模板实例的 C++ 名字独立；导出 C 名分别是 `diag_spmm_a/b`、`diag_mask_a/b`。原算法字节没有编辑。脚本强制检查已审计的 include/export 集合，未来源码变更应重新审查，不能默默包裹新的依赖。

本地 Apple Clang + 明确标注的假 HIP 头通过 C++ 编译/链接，`nm` 显示两个独立 C 接口与两个独立 helper；这只证明主机 C++ 结构，没有证明 HIP 编译、设备符号注册或设备正确性。真实 DTK 构建必须由主流程持锁串行执行，并核对源、wrapper、编译 flags、ELF 及运行前后身份。

## 最小执行顺序

1. A/A：两个输入路径都指向同一 d429，分别编译成独立对象。先 3 轮 debug，每轮 ABBA/BAAB 四个 batch；通过数值/guard/完整性后另起一轮完整 10 轮。这里“10 轮”实际提供每标签 20 个 batch。
2. A/A 同指针补充负控：`same_pointer` 让标签 A/B 都调用对象 A 的同一个函数地址，排除两个代码地址的差别；仍保留全部测量。
3. A/B：只在 A/A 可信之后，将 B 换为候选，再独立构建。需要时再构建 B/A 对调源映射，检查 namespace/代码布局影响。
4. 每轮同时保存 `natural` 与 `queued` 两个独立进程日志，三个短 case 顺序预先固定。建议使用 public N40、R5 `wmh23_n40_uniform.bin`、R5 `wmh24_n127_mixed.bin`；这些都是已暴露诊断输入，不充当新 holdout。

创建 A/A bundle：

```bash
python3 diagnostic/prepare_bundle.py --a control/solution_template.hip --b control/solution_template.hip --reference /path/to/official/测试代码 --output /new/empty/aa-bundle
```

实际 DTK 容器内按原 workflow 的 HIP CMake 路径和相同编译 flags 构建 bundle。测试命令接口：

```bash
./paired_inprocess separate_objects natural 200 3 50 case1.bin case2.bin case3.bin
./paired_inprocess separate_objects queued 200 3 50 case1.bin case2.bin case3.bin
```

完整诊断将 rounds 从 3 改为 10，并保留 debug 日志。`delay_ms` 对 natural 没有实际延迟；queued 使用 `clockRate` 的 kHz 值乘毫秒得到目标 cycles，设备 event 单列实际延迟。

## 每个 batch 记录与边界

每 batch 先污染带 16B 对齐 offset 的 C 与前后 guard，5 次预热、设备同步后再计时；所有额外输入和 delay sink 的分配均在计时外。计时后完整复制 C 并按官方 double 参考、全局容差、finite 和 guard 检查。每个 batch 单列：设备 event 总时间/每次平均、主机 enqueue 时间、包含同步的 host wall、进程 user+system CPU、主动/被动上下文切换、可读的 cgroup `cpu.stat`/`cpuacct.usage` 前后值及 delta。

queued 在同一默认流先排一个单 CTA `clock64` delay，再排开始 event、完整 ns 调用循环、结束 event。测量区间不含 delay；host wall 与实际 delay 仍单列。若 enqueue 时间接近或超过实际 delay，就没有充分证据说明整个循环在 start 前排好。50 ms 不足时另起新诊断改为 200 ms，不能覆盖原始日志。

natural A/A 波动而 queued A/A 更稳定且 event 降低，可以支持队列/提交方式影响计时的解释。它不能唯一证明 CPU throttling：delay 也可能改变时钟、缓存、设备调度；cgroup 统计可能包括别的进程/后代，且 event、host wall、CPU rusage 不是同一时钟来源。未经 profiler 或更受控实验，不将相关性写成根因。

`analyze.py` 要求单进程计划和成功尾标记，验证每个已计划 case 的全部 ABBA/BAAB 槽位、数值检查及计时有效性，输出所有原始 batch 和逐轮配对比值。诊断结果不建立任何候选晋级资格；后续真要修改验收协议，必须是新的预先冻结轮次与新留出数据。
