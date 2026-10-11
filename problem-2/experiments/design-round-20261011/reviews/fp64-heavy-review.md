# FP64 孤立重行拆分：源码与数值审查

状态：实验候选已在本轮新账号真实 DCU 上完成 HIP device 编译与独立 9 cases × 正反两轮数值门禁，18/18 调用通过，exit 0；这只证明原 stress 覆盖范围，不代表所有数值条件或性能验收完成，不能据此晋升。最小 FP32 subnormal 转 double 的实际语义尚未由原 stress 证明，新增 v2 两项仍待真实卡验证。正式 SHA `55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0` 本轮未改。候选 `candidates/fp64_heavy_split.hip` SHA `4005e8480b47d2e76f909759d181260cd81c12ec95a15f27c3aa1e74da6e1e43`。

## 应保留的建议与必须修正的推断

浮点数 FP32（32 位单精度）操作数先转换为 FP64（64 位双精度）再乘，确实能修复旧 FP32 split 的两个特定机制：局部 `-2^25+1` 丢失单位、两个约 `1.8e38` 的局部和溢出。但“FP64 拆分一定更接近 checker”不成立。若一个段末尾是 `2^100`，下一段从 `-2^100, 1` 开始，顺序 double 参考是 1，下一段 double 的 `-2^100+1` 仍丢失 1，分段归约得到 0。原容差约 0.0011，因此仍失败。此反例不依赖排序、重复列或 SIMD 语义，CPU oracle 已直接复现。

真实 checker 在 `第二题/测试代码/test_spmm.hip:69` 逐 CSR p 用 double 累加，在全部完成后转换为 float；不是 exact-real 总和，也不是 double 输出比较。`test_spmm.hip:153` 使用整矩阵的最大绝对误差和最大参考绝对值：`max_error <= 1e-3 + 1e-4*max_abs_reference`。本候选保守地仅使用 0.0005 的逐输出绝对安全界；不读取整矩阵范数，不放宽 checker。新增门禁另外要求输出和参考 finite，避免仅比较最大值的代码未显式拒绝 NaN 的不足。

旧拒绝证据见 `deep-round-20261003-103108/numerical-order-review.md`：原 FP32 split 在 N257/N777 的跨段 loss/overflow 四条真实卡测试失败，局部 3.9–7.4x 不能覆盖正确性失败。FP64 新候选需独立实测，不能直接继承旧 split 性能结论。

## 实际改动

仅替换 wide scalar fallback 的 launch target，新增独立 `csr_fp64_heavy_wide8<8>`。small scalar Regs2+p4、small aligned vector4+p4、wide aligned dual4，以及 host 的 shape/alignment/stream dispatch 保留原文，`fp64_source_boundary.json` 已逐函数核对。

CTA（Cooperative Thread Array，协作线程块）仍是 32×8=256 个线程，每块 8 行、每个 N tile 为 256 列。先以当次 `rp[group_end]-rp[group_begin] < 1024` 拒绝短块；否则共享 8 个行长后选唯一最大行，只有 `max>=1024 && int64(max)>=4*int64(second)` 才拆分。相同长度重行簇不触发，不会假设输入排序或唯一列。

触发时其余 7 行按正式合作读取方式、原 FP32 p 顺序输出；最大行的连续 p 范围均匀拆给全部 8 个行槽。每槽继续 32-lane metadata 协作读取，在自身连续段内依序 double 累加；8 段按固定 0..7 次序做 LDS（Local Data Share，线程块共享存储）归约。每个 thread 同时以一个 double 累计其 8 个输出列全部项的绝对乘积和，该量对任一输出的绝对项和都是上界。无需 atomics、global scratch、host 读取 row_ptr、预处理、第二 kernel 或额外 launch。

归约后，每个输出计算保守误差界；能证明浮点输出相对 checker 的绝对差不超过 0.0005 才直接写分段结果。无法证明时，owner thread 再按完整原 p 顺序 double 累加该输出，再 cast float；其它输出不重算。这个分支会修复 `2^100` 新反例；大幅值但没有抵消的输出也可能重算，这是有意保守的第一版。

## 数值界的推导与限制

只证明选中重行分支，假设合法非负 CSR offsets、`degree=n<=INT_MAX`、finite FP32 输入、正常 IEEE 舍入、未启用 fast-math/reassociation，并保持转换的 subnormal 语义。原其它 FP32 路径未变化，本证明不是整个 ns_spmm 在任意数值动态范围的全局正确性证明。

1. 两个 finite FP32 的精确乘积至多 48 个有效二进制位，非零绝对范围在 `2^-298` 到小于 `2^256`，均是可精确表示的 normal finite double。顺序参考与分段路径都先转 double 再乘，因此误差只来自加法。一个输出最多 n 项，8 列绝对和最多 8n 项；即便 n 接近 INT_MAX，这些和的量级也低于 `2^290`，不会 double 溢出。允许 FP64 contraction，因为乘积本身精确；不能因此允许重排加法。
2. 记 `u=2^-53`、`gamma(s)=s*u/(1-s*u)`。顺序 double 相对 exact-real 和的误差至多 `gamma(n)*A`，分段加最终归约的误差至多 `gamma(ceil(n/8)+8)*A`，其中 A 是该输出绝对项和；以 `gamma(n+8)` 替代后仍保守。
3. 代码以最多 8 个输出的绝对项和估计 S。每段包含最多 `ceil(n/8)` 个 p，每个 p 最多做 8 个绝对值加法；段内正数相加次数至多 n+7，最终再加 8 个段。因此 `S >= (1-gamma(n+15))*A`。在 n>=1024 且 n<=INT_MAX 时 `(n+15)*u < 2.385e-7`，故两条 double 累加路径差的界远小于代码使用的 `D=4*DBL_EPS*n*S`，`DBL_EPS=2^-52`。系数四也留出计算 D 本身的少量舍入余量。
4. 记归约结果 G、顺序参考 R，`|G-R|<=D`。两次 float 舍入后的差至多 `D + 2^-24*(2*abs(G)+D) + 2^-149`，代码据此 gate。此界通过意味着 G、R 幅度也很小，不存在 float overflow；subnormal 舍入由末项覆盖。gate 的浮点计算舍入远小于 0.0005 与原 atol 0.001 之间的余量。未通过者完全复制 checker 的顺序 double 运算及最后一次 cast。

这个 gate 比相对容差严格很多。例如 float 结果约 `2^20` 时，double 分段可能毫无误差，float 舍入界仍使其重算；第一阶段选择可审计安全界，后续若性能证据支持，可另建候选推导局部参考范数下的相对界，并使用新的留出验收。

## 屏障、尾部和资源审查

短块 early return 是全 CTA 一致判定，发生在首个 barrier 前。不触发 ratio 时的 return 同样全 CTA 一致；后续无 barrier。触发时包括无效 M 尾行槽、N 尾 lane 的全部 256 线程都写 partial/absolute_sum 并到达归约 barrier。owner 选中行长度>=1024，故一定是有效 M 行；输出只有 owner 写它，其余行自身写，各输出独立 `j<N` guard。分段边界采用 size_t 乘法，范围落在合法 long_begin..end 内，地址均用 size_t。重新计算时不使用 shuffle，允许不同输出或 lane 选择不同 fallback；最后 barrier 后的非 owner return 不会死锁。

需要明确资源税：新增 kernel 的静态 LDS 按源代码为 partial 16384 B、absolute_sum 2048 B、lengths 32 B，共 **18464 B**，真实 resource allocation 以实际 HSACO/ISA 为准。虽然其它正式 kernel 不增加 LDS，wide scalar 的所有普通 CTA 仍按 kernel 资源配额付 LDS 税，即使未走 barrier。仅凭 device degree guard 无法在同一单 launch 内让未触发 CTA 的共享内存配额归零；不存在这种承诺。

double 累加器、sum_abs 和 predicate 会增加 VGPR/指令；普通 wide scalar 和空块可能因 occupancy、kernel 代码或分派而退化。非 owner 短行计算完后才进入重行分段，慢邻行也可能吃掉收益。多个相邻重行不触发，因此该候选不会帮助 public 小 N 的 clustered longtail；它服务 generic wide scalar 的孤立重行。FP64/FP32 峰值、LDS/cache 参数与用户提到的 Vega 类比例未作为事实采用，需目标卡实测。

## 本地已有证据

- `reviews/fp64_numeric_oracle.py` 和 JSON：8 个 CPU 数值压力检查通过，包括旧 loss/overflow、新 `2^100` 跨段、1024 最小阈值、大幅值、零、subnormal product、重复乱序 non-dyadic；去掉 gate 的 negative control 被反例检出。范围是算术模型，不是 HIP/GPU 验证。
- `reviews/fp64_syntax_check.py` 和 JSON：使用 fake HIP 声明做 C++17 parse，候选与独立压力 main 都通过。不能证明 device 编译、shuffle/barrier、资源或性能。
- `reviews/fp64_source_boundary.json`：正式源码仍是 55363…，8 个保留函数文本相同。

## 真实卡独立门禁与下一步

`validation/fp64_split_stress.hip` SHA `2a34cb03132e744fc591d413d6fac956d5b2c5495641156452849def564b094b`，不 include 官方 evaluator。9 cases × 正反两轮，共 18 次调用；同地址改变输入、nonblocking 非默认 stream、NaN 脏 C、左右 guard、CPU 逐 p double 参考和原容差、输出及参考 finite。

覆盖 M17/K33/N257/N777，16387/4097 孤立重行，row13 非零 owner 槽与 row16 M 尾 CTA，重复乱序 ci，旧 loss/overflow，`2^100` 跨段，巨大 float 乘积先转 double，正常大幅值 fallback，non-dyadic 多列不同 B，等重行 ratio 拒绝以及阈值以下 early coop。它检查本轮新增机制，仍不能代替官方18/18、原 stage3、offset/stream 两流测试和新留出性能。

将 `validation/CMakeLists.fp64_stress.txt` 在新隔离编译目录复制为 CMakeLists.txt，把压力 main 放同目录，传入 `P2_SOLUTION` 和 `P2_HEADER_DIR`；必须由协调者传入与配对控制相同的真实 compiler flags、HIP architectures。不要修改 official CMake/header/evaluator。真实运行必须 exit 0、18 条 pass=1、最终 `FP64_SPLIT_STRESS_PASS` 才能声称数值门禁通过。建议另编译受控故障候选，仅将 `if (bound <= 0.0005)` 替换为 `if (true)`，相同输入应至少在 `fp64_loss*`/`large_exact_double_product` 失败，确认 gate 路径被新压力样本有效约束。

本轮已完成原 stress 的真实卡独立数值门禁，接下来核对 actual binary 的 LDS/VGPR/SGPR/spill、v2 subnormal 压力和其它完整正确性范围。性能先看孤立重行收益能否支付 wide scalar 常见短/空/混合行税，再决定是否扩展 aligned 路径。没有这些新证据时，不采纳旧 split 的倍数，不晋升，不改变冻结提交包。


## 更新：已取得的真实卡证据与 subnormal v2

已核对 `logs/20261011T094859Z-e0d9b2db-fp64_split_stress-fp64_heavy_split/run.log` 及 `exit-code.txt`：Clang HIP 编译完成，原 stress SHA `2a34cb03132e744fc591d413d6fac956d5b2c5495641156452849def564b094b`，候选 SHA 4005e848…，实际 executable SHA `698fac572a7e055fdaff4d706030edc330262b9c3eae23cd43765c3f998303b5`。18 条均 finite=1、guards=1、pass=1，最大实测误差为 non-dyadic 的 `5.9604644775390625e-08`，最后 `FP64_SPLIT_STRESS_PASS cases=9 orders=2` 与 `EXTRA_PASS`，退出码0。原日志与原 stress 完全保留。

`validation/fp64_split_stress_v2.hip` 是独立复制，不替换原 stress 或候选，保留原9cases并追加两项（最终应11cases×2=22调用）：

- `weight_subnormal_double_conversion`：M17/K33/N257，row13 degree16387，weight 全部 `2^-149`，B 全部 `2^127`。
- `dense_subnormal_double_conversion`：M17/K33/N777，row16 尾 CTA degree16387，weight 全部 `2^127`，B 全部 `2^-149`。

两项都只让 heavy row 贡献，所有其它行 weight=0，避免巨大非重行参考范数使全矩阵相对容差掩盖错误。每项精确 double 乘积为 `2^-22`，最后 float 参考恰为 `16387*2^-22=0.0039069652557373047`。若转换前任一 subnormal operand 被 FTZ（Flush To Zero，冲零），结果0，与参考误差0.003906965…大于原容差0.0010003906965255739；所以此压力实际能拒绝冲零，不能仅以“subnormal product 最后也舍入为0”的无效样本作证明。沿用相同 NaN 脏 C、两端 guards、非默认 stream、同地址正反动态顺序。

v2 SHA `c3d7762dfbe22ca6bc5a0b7ac25fb82a3c7fa4b5cc48de6ccdde77a35c13419d`。`reviews/fp64_stress_v2_cpu_check.py` 使用 fake HIP 仅做 C++17 parse，另外编译并实际执行 v2 本身的 host case generator 与逐 p double reference，检查两个 operand 的原始 bit pattern `00000001` / `7f000000`、全部非重行零、finite、精确参考和 FTZ negative control。两项均通过；原始 JSON 为 `reviews/fp64_stress_v2_cpu_check.json`。这些是本地 CPU 证据，v2 尚未 device 编译或真实卡运行。
