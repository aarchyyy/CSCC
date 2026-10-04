# 后续实测已完成

本文件以下是复现前的审计判断。后续以当前vector4完成三项隔离实卡实验；最终采纳p4预载，拒绝两种行切分进入默认版本。用户随后明确授权baseline更新。最终结果见[当前README](../../README.md)与[续轮结构化结果](reproduction/results.json)。原A/B/C是复现优先级，不是最终接受结论。

# 第二题队友实验审计：以当前 vector4 为比较基准

审计日期：2026-10-03。结论：优先复现 `6400fb1b` 的 **64 项分块、8 槽旋转行切分**；当前没有任何队友优化达到“可以直接移植”的证据强度。通用 SpMM 继续以我们现有 vector4 为基准。

这是代码审计和复现实验建议。未运行队友 GPU 方案、未 cherry-pick、未修改当前正式 kernel 或评测材料。队友文档中的“下一步执行命令”只作为待审计材料读取。

## 来源与保护边界

- GitHub `origin/main` 固定为 `76bea2225346a68141a0e951b97a565926db6bc1`；该快照中 problem-2 的最后提交为 `0fdd67de65438505ec3f1d4934e203883d9f92b5`。
- Git HTTPS 两次返回 `Empty reply from server`，随后使用现有 GitHub CLI 认证，通过 GitHub API 获取固定快照与提交历史。没有更改当前仓库分支或 remote。
- `origin-snapshot/problem-2/` 保存 23 个队友原文件；每个文件的 Git blob SHA1 已与 API tree 对照，详见 `snapshot-manifest.json`。没有拉取 gitignored 数据或远程日志。
- `commit-details/` 保存 9 个第二题相关提交的完整 API 文件差异；均有 patch，无缺失 patch 的第二题文件。`source-history/6400fb.../solution_template.hip` 从新增文件 patch 恢复，并核对了该提交的 Git blob SHA1。
- `protected-workspace-sha.json` 固定我方正式源码、配置、评测和 14 个数据文件，共 20 个文件。审计结束核验结果见 `protection-check.json`。
- 队友 `测试代码/solution_template.hip` 是 67 行朴素模板；真正 A1 在 `交付包/submission/solution_template.hip`，当前 433 行。两者不能混用。
- 双方 `ns_spmm.h`、`test_spmm.hip`、`generate_dataset.py` 逐字节相同。队友仓库没有原始 `.bin` 或其远程 SHA，不能据此证明远程使用的实际数据字节相同。

## 比较对象与性能信号

我方比较对象是正式 `第二题/测试代码/solution_template.hip`，SHA256 `a5d59706fb73d8a8b0f4a754a859079f74cbd85aef519d3c8cd362c203b4f40e`。

其真实 DCU 结果为 18/18 public PASS；每个静态 case 三个独立进程、每轮 200 次，以下采用**原评测入口打印耗时的中位数**。六项几何平均加速比 3.67× 是相对同 flags 的朴素实现的工程汇总，不是官方评分。

逐 case 比较（单位 ms，前者为我方实测，后者仅为队友台账转述）：

- block：**0.184 / 0.475**。我方明显更快；队友全量替代很可能伤害这个 case。
- extreme，N=512：**0.134 / 0.263**。我方明显更快。
- longtail：**0.334 / 0.206**。存在约 1.62× 的潜在提升信号，必须同轮复现。
- misaligned，N=40：**0.021 / 0.018**。绝对差仅 3 μs，且两边入口、flags、运行时环境没有同轮校准；只能作为次要线索。
- uniform，N=256：**0.782 / 0.784**。几乎相同，没有可采纳的新性能证据。
- uniform，N=512：**1.007 / 2.560**。我方明显更快；队友所谓“333.6 GB/s 性能天花板”不能成立为普适上界。

这些对照不是同一轮 A/B；不能把 `0.334/0.206` 当成已经取得的相对提升。完整机器可读数据见 `baseline-comparison.json`，我方原始证据见 `../../experiments/20261003-113747/results.json`。

## A：值得优先复现

**旋转行切分，`6400fb1b0156d065a82a73a358e12f4d9a1488a1`。**

实际改动是行内 CSR 非零元按 64 项切块，把块 c 分配给 `(c + row) % 8` 的槽；多块行使用 fp32 atomicAdd，单块行普通 store；在同一调用 stream 中先清零 C，再运行切分 kernel。它不需要 CSR 排序，也不去重。

代码确实提供长行内部并行；旋转只改变槽与行的对应关系，试图避免短行都落在槽 0。我们的 longtail 文件存在 617/616 项长行与 21/22 项短行，这一机制有明确作用对象。当前 vector4 保留整行顺序累加，尚没有行内并行，所以这属于新增能力。

队友报告 longtail 9.42× / 0.206 ms，但它同时引入了向量化、p 展开和切分，没有独立消融；仓库没有远程 stdout、源文件 hash、计时重复或方差。**现有证据足以支持优先复现，不能支持认定收益来自旋转或直接移植。**

风险：每次完整 C memset、更多 block、每个分块四次浮点原子、短行空槽、原子顺序不确定及取消误差。uniform/block 也会付切分代价；长尾恰好成对出现时，逻辑 32 分组的 wave64 发散问题与其他分布不同。详见 `first-reproduction.md`。

## B：有一定价值但证据不足

- **p 方向 4/8 路展开**：U4 首见 `6400fb1b`，U8 首见 `f187ef20`。它展开不同 CSR 非零元的 B 载入；我们现有 Regs8 是同一个 p 的不同输出列，二者并非同一优化。可能改善在飞请求数量，也可能增加寄存器压力、降低 occupancy、改变舍入。U8/WARP64+U8 只记录本地 PASS，第三轮实卡尚未执行。保留独立实验选项，不改默认。
- **WARP64**：`f187ef20` 改 lane/wid/wrpb 映射及 block 线程数，默认仍 32。wave64 是我方也实测确认的事实；“32 一定浪费一半算力”并不成立，当前组 32 每个 wave 可处理两行。64 可能减少不同长度行之间的发散，也可能减少并行行数或增大 block。没有实卡逐变体数据。
- **WPB4/WPB16**：`66a5f8bb` 只增加编译开关，默认仍 8。改变 block 内逻辑行组数与 block 大小，收益取决于寄存器、驻留 block 与行长度分布。WARP64+WPB16 达 1024 threads/block，需要额外资源检查。文档没有有效响应面。
- **强制整体/强制切分**：`66a5f8bb` 增加 split mode 1/2，真正可用于消融；它不能证明默认 M 阈值最优。第二轮脚本曾打印空表，第三轮才修好；没有逐变体结果。
- **fused mask**：`6400fb1b` 已有按 bitmap 置位直接遍历 W/B、无需物化 CSR 的实现。我方当前该可选接口仍是原模板 no-op，功能思路值得保留，但不改善六项 CSR case。它没有性能 A/B，且未处理 K=0 输出、尾字高位掩码与 B/C 对齐。契约测试已经实证有假 PASS；不能直接取用。
- **A2 跨行 B 复用**：`b9f0d6aa` 设计、`f187ef20` 文档细化。只有方案，没有对应重排、面板或 SpMM kernel。可能减少逻辑重复读取，但重排、LDS、同步、稀疏/重复列、动态每次转换和低密度成本都未测。“O(nnz) 预处理近乎免费”和“流量固定降 1/R”不成立为普遍结论。保留后续研究线索，当前不投入移植。
- **仿真、脏 C/阴性对照、包回读校验、跨 DTK 字段探测**：测试思路和工程方法有用。我们已有更强的真实 DCU 边界、同地址动态、非默认 stream、guard 与有限值检查；应保留测试目标和失败经验，避免把队友整套工具重复引入正式流程。

## C：不值得继续采用的部分

- **整份 A1 替代 vector4**：重复了我们已有的向量化/寄存器复用，却用更弱的 N=512 列循环和统一分派；转述数字在 block、extreme、uniform512 均明显更差。放弃整体替换，拆出新机制。
- **仅因 M<2048 就一律切分的默认策略**：忽略实际行长和偏斜。N=40、动态短行绝大部分槽空转；block/uniform 可能只有原子与 memset 的代价。不能沿用阈值；实验阶段强制开关，移植前必须证明通用设备侧决策的净收益。
- **未经地址对齐检查的 float4 dispatch**：队友只看 N%4；我们的指针对齐检查和标量 fallback 已经实测。不能退回该 dispatch。
- **把 gather 微基准作真实内核硬上界、据此否定展开/占用率**：两者不同控制流、累加、寄存器与列复用；gather 只消费 acc.x，可消除 y/z/w，代码未证明每次有 16 字节真实读取；seq 版本改变跨行共享的工作集，不能单独归因随机顺序；输出 `顺序/随机` 比值也取反。文档 uniform512 逻辑 B 流量写 537 MB，实际约 859 MB。拒绝“天花板”“唯一出路”“还能最多 1.2×”这些结论。
- **8781.6 GB/s 证明 B 常驻 L2**：`bench_stream` 已返回每次平均 ms，L2 输出却在 bytes 上又乘 iters；4 MB 一档 iters=128，公式高估 128 倍。不能把该数字用作缓存驻留证据，也不能把除以 128 后的数字称作本次实测。容量能装下不等于已证明缓存命中与驻留。
- **“CPU PASS 可直接外推到 DCU”和“契约全绿即可接受”**：mock 同步启动、忽略实际 stream、wave32 与 DCU wave64 不同，没有并行 block/stream 竞态覆盖。隔离实证 all-NaN 两接口仍使契约 15/15 PASS，empty-mask no-write 也 PASS。拒绝这种验证结论，不代表已证明队友正常 kernel 在真实 DCU 算错。
- **把第二轮/第三轮准备当成优化完成**：`66a5f8bb`、`f187ef20` 主要加入开关/探针/修脚本，默认 WARP32/WPB8/U4 没变。没有可接受的实卡 A/B 矩阵。

## 证据强度与具体漏检

代码行为和提交差异可直接核实；队友人工录入的远程速度只能视为转述。以下有当前源码证据或本次隔离 CPU 对照：

1. 台账“15=4+6+8”“32=4+6+8+17”混淆进程数与逻辑用例数；实际应分别是 18/35 个逻辑用例。`run_all.sh`/`run_local.sh` 只 tail builtin 最后一条，可能漏掉前三个 FAIL，也忽略原进程退出码。因此不能改写成已证明 18/18、35/35。
2. `ab_variants.sh` 只在字典序第一个 `.bin`（正常为 block）验一次正确性，其余用例只 bench；动态默认关闭，契约没运行。一个哨兵不构成所有变体正确性证明。
3. `test_contract.hip` 未检查有限值，max-error 判定漏 NaN。日志 `audit/repro/all_nan.log` 实证输出 NaN 仍 exit 0。
4. empty-mask C 填充的 `0xABABABAB` 约为 -1.22e-12，比 atol 小，完全不写也能通过。`audit/repro/skip_empty_fused.log` 实证 exit 0。
5. 契约 LCG 只产生 31 bit，`uni()` 的缩放范围不到 0.5，`sym()` 基本只负值，>=0.5 密度掩码全 1，低密度也显著偏大；实际数据与标称分布不同，缺少正负抵消。
6. 双方编译链路不完全相同：队友 bench 直接 hipcc `-O3 -std=c++17`，我方同 flags Release CMake 同时编 baseline/candidate。后续比较须统一，不用旧跨轮速度判定胜负。
7. L2 微基准确定的平均时间/总流量口径错误见 `probe_device.hip:182` 与 `:273-278`；gather 另有死分量与工作集问题。微基准证据不足以指导放弃某一性能方向。

专项记录：`doc-evidence.md`、`audit/kernel-review.md`、`audit/testing-review.md`。每项实验的 commit、真实改动、声称原理、声称结果、证据判断与风险全部记录于 `experiment-inventory.json`。

## 第一个复现实验

选择 `6400fb1b` 旋转行切分，**只新增独立候选 kernel**，保留当前列映射、Group32/Rows8、对齐 guard 与标量/Regs8 fallback；不要一起替换成队友整份 A1，也不同时改 p 展开、WARP/WPB 或分派。

对照：现 vector4、相同分块但无旋转、旋转分块。先用显式实验开关强制测安全向量路径，不按文件名或特定 M/K/N 识别 longtail。重点 longtail；block、uniform256 检查原子代价；N40、动态检查额外 launch/memset；两个 N512 case 检查既有 fallback 保持性能。

过关条件：完整 public 与我方补充正确性全部通过；同卡、同 frozen 数据/flags、交替运行每个变体至少三轮×200，记录每轮耗时及所有开销。longtail 中位数较本轮 vector4 至少快 10%，且每轮都快、超过噪声；最终通用分派六项几何平均至少改善 3%，任何 case 持续退化超过 3% 则不收默认值；动态首调用/同地址更新及 call+wait 也需复核。阈值是本次建议的工程采纳标准，不是赛题规定。若仅 longtail 有利，机制保留为候选，未经证明的分派不进入 baseline。
