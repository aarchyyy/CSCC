# S07 实际 ELF 与源码独立审计

PASS：本地直接解析 8 份实际 `precision_bench.actual` ELF（control、两份 s05/s06 full/P16 参照、五份 s07 新候选），核验完整 executable SHA、输入/冻结副本 SHA、`.hip_fatbin` 原字节及两个 gfx906 payload、源码/成功计时 receipt/raw-log SHA、实际 CMake/flags/link/build 快照。全部反汇编机器字直接匹配对应 code object 的 `.text`；资源字段从实际 ELF 的 MsgPack notes 独立解码。现有输入、候选及正式 baseline 未改变。详细逐 kernel 原值见 `codegen-review-s07.json`。

cached control 的实际 EXE SHA `954932b1d57e59ba31606891d446ac8a1d496b76ceb88c89f6bb779aafffba07` 也与本次 s07 public6/tuning16 的成功 receipt 和 raw log 匹配。每版保留的实际副本均在本地重哈希；远端原 EXE 提取前后未变的证据来自保留的 exit0 extraction log，未声称本次本地重新访问了远端原文件。精确多架构编译 flags 与 control 一致，实际 CMake 对原 CMake 仅作对应 target 重命名。

`vector4_dynamicLDS8k` 源码与 control 的唯一差异是 small vector4 的 host launch 动态 shared-memory 参数 `0 → 8448`。其两个完整 gfx906 code object **逐字节等同 control**（`actual-gfx906-0.co`、`actual-gfx906-1.co`），全部五个 kernel 的 instruction words 和资源字段亦相同。vector4 为 VGPR33/SGPR22、固定 LDS0、170 条静态指令、11 个静态 waitcnt。固定 LDS0 不能测量运行时的动态 LDS 分配或实际驻留；此次未采 HSA dispatch packet 或动态 occupancy。

新 shared variants 的资源变化真实存在：

- full/P16：VGPR45、SGPR40、固定 LDS8448 = dense8192 + reduction reserve256；622 条静态指令、43 waitcnt。
- P8：VGPR35、SGPR40、固定 LDS4352 = dense4096 + reserve256；585 条静态指令、42 waitcnt。
- half16：VGPR35、SGPR40、固定 LDS4416 = float2 dense4096 + leader-index64 + reserve256；614 条静态指令、41 waitcnt。
- 三者均有 8 个静态 `s_barrier`、2 个 `ds_or_b32`。reserve256 是实际编译预留区域，不能把它全部视为每次访问字节。
- 两个新 composite 的 numeric8 kernel 与原 `composite_shared64_stage8` 逐机器字相同：VGPR33/SGPR54、LDS8256、866 条静态指令、45 waitcnt、3 barrier。shared kernel 分别与 standalone half16/P8 相同。所有 actual kernels 的 private segment 和 VGPR/SGPR spill count 都为0。

P8 的源码仅将 `SparseChunk16 → 8`（及对应注释）；min64/full-column/alignment guards 不变，但 tile、loop/barrier 频率和编译器资源随之一起变，不能当作仅 LDS 大小消融。half16 是**共享四个输出分量中的前两个**，并非只共享半数行：前两项保存在 float2 LDS，后两项由每个消费行从 B 直接读取；新增 shared leader CI 索引。full ordered CI 检查保证消费行的该索引一致，producer/consumer barriers 与 q/count、valid-output 条件保持；完整列/alignment guards 保证 float4 输出及两个 float2 输入访问合法。各输出沿原 offset/q 顺序使用本行权重累加，不在 LDS 存储已舍入乘积。half16 同时改变 B 复用、global load、DS 宽度、LDS 和 VGPR，不能将差异单独归因于任一因素。

独立 raw 复核由 `independent-screen-s07.json/.md` 保留全部 132 条 PRECISION 及 132 组 task triplets。六版 partial216 marker、40 static records/120 launches、12 suites/96 dynamic frames 均匹配；deep312 也逐记录通过。该 screen 的 public6/tuning16 几何均值分别为：dynamicLDS 0.99062x/0.99759x，half16 0.95656x/0.96571x，P8 1.00584x/0.98107x，composite-half16 0.94765x/1.06161x，composite-P8 1.00747x/1.07402x。其中 ft12 的 half16/composite-half16 为 0.66324x/0.66753x，P8/composite-P8 为 0.88172x/0.85069x；public block 的两个 half 版本约0.79x，均保留。

ft03 短行 dynamicLDS 约1.0041x，而 half16/P8 约0.8921x/0.8977x，支持“相同 ISA 加动态 LDS 预留在该次 screen 没有出现同等回退”这一有限观察。只有一次50-iter事件均值，且 shared variants 含静态 LDS 访问、匹配检测、barriers 和不同寄存器/指令，因此**不能绝对排除 LDS 原因**，也不能由这些静态数值归因于 HBM、cache、bank conflict 或 occupancy。此报告仅审计 screen；不宣布最终 winner 或替代新鲜配对/冻结留出资格测试。

本审计无 GPU、远程、候选运行或 holdout 访问。JSON SHA256：`d30c7525616fc43e1cec2a52db5666a2b3e3a2d7ea1d94ce64d0c3897e2cd4a1`。
