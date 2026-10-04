# 已知流式校准及单指标 SpMM 计数：可用边界

本次单指标采集成功地产生了非零读量，并随 64→256 MiB 工作量近似增加四倍；写量与已知逻辑工作量完全相等。但读量只有逻辑读量约四分之一，原因尚未查明。因此 **FetchSize 只能保留为这个 DTK/rocprof 配置的原始派生指标，未通过完整显存读字节的绝对校准**。现有计数也不能证明 dual4_p1 的性能收益来自更少的读流量：M512 报告读量略少，M2048 反而更多。这里不新增任何 GPU 或 profiler 任务。

## 工作量、采集范围与正确性

独立 [counter_calibrate.hip](validation/counter_calibrate.hip) 与 SpMM/evaluator 无关：每个线程从独立 input 读一条 float4、四个分量加 1、向独立 output 写一条 float4。每次 dispatch 均逐字检查全部输出 finite、精确等于 CPU input+1，以及两侧 guard；最后检查 input guard。64 MiB 每次逻辑读、写各 67,108,864 bytes，256 MiB 各 268,435,456 bytes。input/output 互不重叠，device 分配、H2D、重置 output、D2H、CPU 检查都在调用计时之外。每个进程恰好 5 次 warmup 加 2 次 measured，单 GPU、非默认 nonblocking stream；每次单指标 CSV 恰好有 7 条同名 kernel 记录，采集进程本身也完成全部检查。

[build-and-summary.log](profiling/calibration-v1-single/build-and-summary.log) 记录 Release `-O3 -DNDEBUG -std=gnu++17` 和 gfx906/gfx926/gfx928/gfx936 多架构，与测试 CMake 编译选项保持一致；[输入 SHA](profiling/calibration-v1-single/inputs-sha256.txt) 锁定独立 exe `b1bb9f0633bc67dbf39726903963964d23a9360b5f4a4b247fc192a8962d8a27` 与 source `0df04746af68cd50e0c4e18c5e4d71435fe66639ca495b85f88f6d0dc9fdcb68`。build、两个 unprofiled 和八个 metric×size 运行的 exit 均为 0。无 profiler 的 [64 MiB](profiling/calibration-v1-single/unprofiled-64.log)、[256 MiB](profiling/calibration-v1-single/unprofiled-256.log) 也均为 7/7 检查通过。校准没有直接计量物理总线，外部上传/验证改变缓存历史，不能由逻辑工作量反推 HBM 字节。

SpMM 单指标运行见 [profile_single_response.sh](tools/profile_single_response.sh)、[profile_once.sh](tools/profile_once.sh)：p4_control/dual4_p1 各在 `wide_M512_K2048_d205.bin`、`wide_M2048_K2048_d205.bin` 的独立进程运行，分别单独请求 FetchSize/L2CacheHit/VALUUtilization，共 12 个 exit0。每个 CSV 有 8 条 matching kernel：1 次正确性调用、5 次 warmup、2 次测量，本文的 last-two 是 CSV Index 6/7；不把最初 6 条当作稳态样本。它们使用独立 precision_bench exe，保留原评测加载、正确性及 HIP event 测量；不是 actual test_spmm 机器码提取的那份 ELF。原始 SHA、kernel、grid、queue-index 与全部 metric 值都保留在每个目录，不跨采集进程配对 VALU 与 Fetch。

## 公式提供的单位与含义

[实际 list-derived](profiling/list-derived.log) 和 [本机 metrics.xml 快照](logs/profiler-metric-definitions-01.log) 一致，选用 gfx906 覆盖 gfx9 定义：

- FetchSize 是 `FETCH_SIZE`；其公式为 `(TCC_EA_RDREQ_32B_sum*32 + (TCC_EA_RDREQ_sum-TCC_EA_RDREQ_32B_sum)*64 + RDATA1_SIZE)/1024`，其中 RDATA1_SIZE 同样由 EA1 的 32/64 字节请求求和。公式意图包含 EA0/EA1，并用 1024 换算，因此可标为 **工具报告的 KiB**；这不证明当前 DCU 上各实例、请求和物理传输的采集映射已经正确。
- WriteSize 同理，将 EA0/EA1 的 32/64 字节写请求求和再除 1024。写量的校准不能替代读量校准。
- `VALUUtilization = 100*SQ_THREAD_CYCLES_VALU/(SQ_ACTIVE_INST_VALU*MAX_WAVE_SIZE)`。它度量执行 vector ALU 指令时 wave 的活跃线程比例，**不是 ALU 在 GPU 时间中的忙碌比例**；后者另有 VALUBusy。100% 可与无 lane 分歧的 full-wave 流式 kernel 一致，不能说明计算饱和、occupancy 高或内存等待低。
- `L2CacheHit = 100*sum(TCC_HIT,16)/(sum(TCC_HIT,16)+sum(TCC_MISS,16))`，其来源说明覆盖 fetch、write、atomic 等请求；不能解释成 B 读命中率，也不能由 50% 推算 B 有一半来自 HBM。

CSV `arch_vgpr` 是另一个尚未解释的属性口径：SpMM control 报 12、dual4_p1 报 16；实际计时 ELF metadata 分别为 VGPR 24/31。v2 头文件只声明 count，未找到 v1 CSV 解码/换算保证，参见 [已有单位审查](counter-calibration-review.md)。不把 CSV 值与 `.vgpr_count` 混用，不以它推断 occupancy。

## 校准数值与结论

以下各对按 dispatch 6/7 原顺序给出，所有 7 次原值均在 CSV：

- FetchSize，[64 MiB](profiling/calibration-v1-single/FetchSize-64/results.csv)：16,455.6875 / 16,473.71875 KiB；[256 MiB](profiling/calibration-v1-single/FetchSize-256/results.csv)：65,714.0625 / 65,656.53125 KiB。last-two 均值 16,464.703125→65,685.296875，增长 **3.98946×**；对应逻辑读量为 65,536→262,144 KiB，比例只有 **25.1231% / 25.0570%**。这是尺度响应通过，绝对读量映射未通过；缓存、压缩、实例聚合、事件语义等原因均未分离，不能任选一个作为解释，更不能将 SpMM 的指标无条件乘 4。
- WriteSize，[64 MiB](profiling/calibration-v1-single/WriteSize-64/results.csv)、[256 MiB](profiling/calibration-v1-single/WriteSize-256/results.csv)：每次恰好 65,536 / 262,144 KiB，7 次均相等，增长 4×，在这个独立连续写 workload 上与逻辑写量一致。
- L2CacheHit，[64 MiB](profiling/calibration-v1-single/L2CacheHit-64/results.csv)：50.0141927470 / 50.0175034924%；[256 MiB](profiling/calibration-v1-single/L2CacheHit-256/results.csv)：49.9887052743 / 49.9913317297%。四倍 working set 仍约 50%，未建立指标对已知 cache hit/miss 变化的区分力；不能称该校准证明 cache 模型有效或无效。
- VALUUtilization，[64 MiB](profiling/calibration-v1-single/VALUUtilization-64/results.csv)、[256 MiB](profiling/calibration-v1-single/VALUUtilization-256/results.csv)：全部 100%。与公式中的 lane 活跃比例相容，仅通过非零/full-wave 基础检查，没有 VALU 时间占比或分歧对照校准。

## 单指标 SpMM：有读量响应，没有收益归因

M512、K2048、N512、每行 degree205：

- [control FetchSize](profiling/p4_control-single-M512-FetchSize/results.csv)：6,634.40625 / 6,625.90625 KiB；[dual4_p1](profiling/dual4_p1-single-M512-FetchSize/results.csv)：6,351.03125 / 6,328.6875 KiB。last-two 均值 6,630.15625→6,339.859375，dual/control **0.956216**，减少约 4.38%。
- [control L2](profiling/p4_control-single-M512-L2CacheHit/results.csv)：50.1357202860 / 50.1257301252%；[dual4_p1 L2](profiling/dual4_p1-single-M512-L2CacheHit/results.csv)：49.9863021791 / 50.0063777263%。只有约 0.13 个百分点变化，不能支持“cache 命中显著改善”。

M2048，其余 N/K/degree 相同：

- [control FetchSize](profiling/p4_control-single-M2048-FetchSize/results.csv)：33,452.28125 / 33,453.21875 KiB；[dual4_p1](profiling/dual4_p1-single-M2048-FetchSize/results.csv)：38,226.71875 / 38,152.40625 KiB。均值 33,452.75→38,189.5625，dual/control **1.141597**，增加约 14.16%。
- [control L2](profiling/p4_control-single-M2048-L2CacheHit/results.csv)：50.0010700766 / 49.9992787664%；[dual4_p1 L2](profiling/dual4_p1-single-M2048-L2CacheHit/results.csv)：50.0143917452 / 50.0143300632%。仍约 50%，差约 0.014 个百分点。

四个 version×M 的单指标 VALUUtilization CSV 全部 8 条均为 100%。它们没有提供不同 ALU 忙碌程度的证据。control 的 M512→2048 Fetch 均值增加 5.046×，dual 增加 6.024×；这只是该指标对 M/访问调度变化有响应，不是四倍逻辑工作量应有四倍完整 DRAM 流量的校准。

无 profiler 的 screen50 中同一 M sweep，control 751.945/1,006.441 us，dual4_p1 215.078/885.788 us，见 [阶段 2 证据](phase2-evidence.md)。数值方向明确拒绝“两个 M 的加速均由更少 FetchSize 解释”这一泛化说法。M512 约 3.496× 初筛加速也不能由 4.38% 指标下降直接因果推出；M2048 指标增加时仍初筛更快。可能涉及 vector load、CSR reuse、调度/并发等，但现有计数未分离这些因素。

旧双指标组虽然 exit0，但 [p4_control M512 Fetch_VALU](profiling/p4_control-M512-Fetch_VALU/results.csv) 与其它同组 CSV 缺少 FetchSize 列，VALUUtilization 全部 0；重新单指标后字段正常、VALU 为 100%，所以旧组不是“读流量为 0”或“VALU 完全未用”的证据。[dual4_p1 M512 Cache_Stall](profiling/dual4_p1-M512-Cache_Stall/results.csv) 的 MemUnitStalled 达 625–2,026%，与此指标声明的 0–100% 口径不一致；旧组 L2 数值也与 single 不同。保留异常原文件，不用它们做 memory stall 或 occupancy 归因。

全部 profiler 进程中的 PRECISION 延迟均为受仪器干扰的单独两次采样，**不得并入 screen/final、不得替代完整 call+wait、不得与另一组计数拼接为同一 dispatch 的联合解释**。当前足够保留的结论是：WriteSize 在连续写校准上符合工作量；单 FetchSize 比旧组有效但绝对读量未校准；VALU 的口径是 lane 活跃；L2 未显示有用的区分变化。完整 HBM 带宽、latency/带宽主导、真实 occupancy 及 dual4_p1 的收益成因仍为 unknown，后续选型依赖无 profiler 的受控响应、实际机器码、正确性及最终配对测量。
