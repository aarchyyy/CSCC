# 第二题当前最佳：vector4 + p4 预载

2026-10-03。当前默认为前轮实卡验收选出的 `p4_prefetch`。续轮三个独立候选已完成实卡实验，全部未通过换版门槛，正式源码保持不变。没有整体合并或 cherry-pick 队友代码。

## 最新续轮：保留 p4

证据目录 [experiments/next-round-20261003-085852/](experiments/next-round-20261003-085852/)，结论见 [RESULTS.md](experiments/next-round-20261003-085852/RESULTS.md)，复现见 [RUNBOOK.md](experiments/next-round-20261003-085852/RUNBOOK.md)。

- Group64×Rows4：三轮×200相对p4，公开原入口1.04246×、公开precision1.04653×、调优20项0.99713×、留出8项0.97451×。公开precision未达5%；完整block N256及两个小N留出三轮持续慢5.47%/15.59%/8.66%，拒绝换版。
- Regs8+p2 / p4：仅宽N标量路径预载。50次初筛调优为1.59066×/1.70212×，但公开N512有12%–22%退化，淘汰无条件版本。源码、差分和机器码证据保留；未构造用例特判，未做第四个组合。
- 公开18/18、扩展63静态/32动态、对齐/stream/finite/guards、20调优以及最终8留出正确性通过。动态公开serial call+wait0.99612×，扩展含异常波动，未证明稳定改善。

正式源码和20个保护文件未变。本轮源码包 [ns-spmm-source-20261003-next-round.zip](交付包/ns-spmm-source-20261003-next-round.zip) 包含当前p4、候选、固定样本生成器和验证/证据元数据，排除二进制、公开bin与凭据。下文保留前轮p4相对旧vector4的历史结果，不能与本轮相对p4混用。

## 源码与真实改动

正式源码 `第二题/测试代码/solution_template.hip`，本地/远程实测 SHA256：**`9ce92a56bc4fe9202508806f60088de052849bd2d506d3fa1f5125014d956f38`**。

只在安全float4路径提前读取四个CSR项及四个B向量，然后仍按原p顺序依次乘加。保留我方Group32/Rows8、size_t、指针对齐检测、fp32及stream；N>256仍Regs8，其他fallback仍Regs2。无新分配、内容缓存、统计、格式转换、atomic或清零。不按公开文件/种子/精确形状身份分派。

参考队友6400fb的独立p载入思路，但重新应用到我方已验证的列tiling与加法顺序。队友的旋转切分没有进入默认版本。`ns_spmm_fused_mask`仍原模板no-op，未实现/未验证。

## 前轮三轮原入口结果：旧 vector4 → 当前 p4

同卡、冻结数据、相同Release配置，旧最佳/候选交替各三轮独立进程×200，warmup5。以下是原评测打印耗时中位数：

- block：旧 0.185 → 新 **0.117 ms**；相对本轮旧最佳 1.58×；相对同轮naive 9.03×。
- extreme N512：旧 0.134 → 新 **0.134 ms**；相对本轮旧最佳 1.00×；相对同轮naive 3.60×。
- longtail：旧 0.332 → 新 **0.161 ms**；相对本轮旧最佳 2.06×；相对同轮naive 11.98×。
- N40：旧 0.021 → 新 **0.012 ms**；相对本轮旧最佳 1.75×；相对同轮naive 2.81×。
- uniform N256：旧 0.782 → 新 **0.576 ms**；相对本轮旧最佳 1.36×；相对同轮naive 3.65×。
- uniform N512：旧 1.007 → 新 **1.008 ms**；相对本轮旧最佳 1.00×；相对同轮naive 4.70×。

相对本轮旧最佳六项几何平均 **1.406×**；相对naive旧 **3.659×**、新 **5.155×**。非官方评分，全部逐轮值/范围保留，未挑最快一轮。

独立高精度入口另记：相对旧最佳 **1.298×**，相对naive **4.822×**。N40为20.123→18.382μs，仅1.095×，与原入口1.75×不同。续轮已在同一包装器binary中复现p4单文件约11.88μs、六文件进程约18.66–18.73μs；正确性前置不是必要条件，进程内工作负载条件影响成立，底层缓存/频率/分配原因仍未确定。两个计时口径分别保留，不能只归因于舍入或把高值当普适收益。详见本轮n40-results.json。

## 验收与完整调用成本

公开 **18/18**，最终三轮全部通过。独立harness **55静态边界随机+6公开静态**，9个B/C偏移探针、16同地址动态结构更新+8公开帧同地址更新、非默认/延迟双stream全部通过。显式检查finite、dirty/repeated C、guards、空CSR/K0、重复/无序列、非dyadic抵消、16387/65539项向量超长行；公开PASS没有代替这些门槛。

公开动态帧三次更新的每帧event中位：旧26.72–27.52μs，新20.80–21.12μs；同帧重新污染C后的serial call+wait：旧42.30–42.87μs，新36.45–36.87μs。外部H2D不算入算子；第一种wall含event API，第二种wall是同帧另一次调用，口径在results.json中单列。

N512一次wall出现约8%差异，追加固定三轮交替复核：extreme旧140.94/新142.08μs、uniform512旧1180.87/新1166.16μs，未发现持续显著退化。初始异常保留，不以最快复测替换。没有新算子初始化或分配；进程/HIP上下文/module冷启动未测。

设备Z200SM_80、gfx906:sramecc+:xnack-、wave64、64CU、可见约16GiB、LDS64KiB；DTK25.04、dcc24.10/clang15、CMake3.26.3。CMake默认Release，baseline/candidate同flags，无fast-math；配置SHA `16854971592e6722b1649be6b0289bb1d16dc45b116767b82a87d232ab62bd1a`。

## 复现与回滚

正式测试材料在 `第二题/`。原header/test/run_all/生成器及14个 `.bin` 冻结，除solution外19个审计保护文件未变。具备DTK的DCU上按原目录组织冻结数据后：

```bash
cd 测试代码
BENCH_ITERS=200 bash run_all.sh
```

本续轮远程host `/work/home/scnros34z4/cscc-p2-audit-repro-20261003-01`，container `/root/private_data/cscc-p2-audit-repro-20261003-01`；最佳 `versions/p4_prefetch/测试代码/`，控制 `versions/vector4/测试代码/`。`dcu-run`自动发现运行中的Pod，复测前确认GPU空闲。现有连接无需安装/升级组件；不要使用旧 `sync-second` 的失效Mac路径。

保留证据重放（替换成唯一标签，避免覆盖日志）：

```bash
python3 problem-2/teammate-audit/20261003/reproduction/run_remote.py \
  --name replay-unique-tag \
  --command 'cd /root/private_data/cscc-p2-audit-repro-20261003-01 && bash tools/final_round.sh p4_prefetch replay-unique-tag'
```

回滚旧vector4（SHA a5d59706...）：

```bash
cp problem-2/teammate-audit/20261003/reproduction/previous-best/solution_template.hip \
   problem-2/第二题/测试代码/solution_template.hip
```

旧源码、CMake、README/HANDOFF在 `previous-best/`；首轮原模板和六候选在 `experiments/20261003-113747/`。本轮源码包 `交付包/ns-spmm-source-20261003-p4.zip` 排除二进制、凭据、公开 `.bin` 和完整raw logs；解压后须复制原冻结14个数据文件，不能重新生成后冒充原数据。

## 取舍与停止

本续轮仅三个候选。无旋转/旋转split都让longtail约快2倍，却让block从.187变.248/.412ms；旋转的长尾额外收益约1%，未证实。p4不需memset/atomic已达到相近长尾性能，故两种split不保留默认值。队友20项清单及9个commit的diff在 `teammate-audit/20261003/`；不再追加vllm-test分支审查。

其他DCU卡、官方隐藏集、融合接口、进程冷启动未验证；不承诺奖项或分数。续轮已完成Group64与两种宽N预载实验、三轮交替复核、动态及留出验收，保留p4并停止搜索，不写正式PDF。若另开新轮，应收集宽N收益/退化取舍的硬件证据，另冻结新留出集；不能反复用本轮已暴露留出调分派。

完整证据：`teammate-audit/20261003/reproduction/results.json`、`logs/*.command.json`和stdout、`remote-logs/*.exit`、`run-config.json`；交接见HANDOFF。
