# 三个组合：screen50 证据与安全最终候选

安全组合 `composite_r2p4_dual4_coop` 值得进入已冻结的最终配对验收：小 fallback 保留 Regs2+p4，宽 aligned 使用 dual4_p1，宽 scalar fallback 使用 width32 合作读取 CSR，同时保持每个输出的原 p 累加顺序。源码 SHA 为 `55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0`。splitodd 已在真实 DCU 数值压力输入上失败，不能进入默认版本。下述性能均为 50 次初筛，不能代替最终六轮×200；新 holdout 未用于这些选择。

## 比较来源与真实改动

只接收各版本自己的 exit0 子日志，不把 `composition-screen.log`、`coop-composition-screen.log` 等外层组合输出再计一次。tuning16、tails54、wide16、旧 regression20/8 使用本次 [composition control tuning](logs/p4_control-composition-control-tuning.log)、[tails](logs/p4_control-composition-tails.log)、[wide](logs/p4_control-composition-wide.log)、[旧 tuning](logs/p4_control-composition-reg-tuning.log)、[旧 holdout](logs/p4_control-composition-reg-holdout.log)。public 使用 [stage3 fresh control](logs/p4_control-phase3-control.log) 的相同 scope/文件/50 iters，原公开单文件的三位小数结果单列；不把历史 18.758 us 的 N40 control 混入本次 12.102 us control。

- [combo1](candidates/composite_r2p4_dual4.hip)：合并独立验证的 Regs2+p4 和 dual4_p1；保留原 small vector4+p4 与宽 scalar Regs8+p1。没有从数据身份决定 dispatch。
- [splitodd diff](candidates/composite_r2p4_dual4_splitodd-vs-composite.diff)：只替换 `N>256` 且 aligned multiple-of-four 条件失败的 fallback。每 CTA 在线检查八行长度，只有最长行≥1024 且≥4×次长行时八组分段该行；其它行原 p 顺序，异常行局部 fp32 求和后固定合并。一个 kernel、无 atomic，但 fallback kernel 始终携带 LDS 及第一次同步/检查成本。
- [安全 coop](candidates/composite_r2p4_dual4_coop.hip)：在相同 wide fallback guard 内，32 个 lane 连续各读一项 ci/value，并用 width32 `__shfl` 按 k=0..count-1 广播；输出仍逐 p 累加。原小 vector4、Regs2+p4、aligned dual4 的代码与 guard 保留。没有分段求和、跨调用状态、额外 allocation/preprocess/kernel。

## 初筛合并效果

相同 fresh control 下，按各 case control/candidate 延迟比的无权几何均值：

- combo1：public precision **1.05241×**，公开原单文件 **1.04041×**；tuning16 **1.38297×**，tails54 **1.46857×**，wide16 **2.30234×**，旧 regression20/8 **1.64953× / 1.55263×**。
- splitodd：public precision **1.05528×**，原单文件 **1.04041×**；tuning16 **1.56715×**，tails54 **1.65913×**，wide16 **2.29298×**，旧 regression20/8 **1.82556× / 1.82955×**。这些是数值拒绝之前的性能证据，不能抵消正确性失败。
- coop：public precision **1.05768×**，原单文件 **1.04053×**；tuning16 **1.39129×**，tails54 **1.54293×**，wide16 **2.29013×**，旧 regression20/8 **1.66372× / 1.57147×**。

public 两个 N512 case 的 coop 延迟：uniform 1008.195→899.625 us（1.12068×）、extreme 136.458→119.412 us（1.14275×），见 [coop public 子日志](logs/composite_r2p4_dual4_coop-coop-composition.log)。这与 combo1 的 896.326/119.014 us 接近，不能认为 adding coop 改善 aligned wide 路径；它根本不调用 coop kernel。public N40 为 12.102→11.427 us，但该输入 aligned、N%4=0、N<=256，仍调用原 vector4+p4；不能将此变化归因 Regs2+p4 或宽合作读取。N256 block 121.277→121.611 us、uniform 578.237→577.748 us、longtail 170.250→164.624 us 也都走未更改 small vector4 路径，需最终多轮确认过程历史/波动。

## wide fallback 的局部收益及 split 的适用边界

coop 相比 fresh control 的 [tuning](logs/composite_r2p4_dual4_coop-coop-composition-tuning.log)：N257 multitier 4643.408→4478.470 us（1.03683×）；N513 block 486.685→466.073 us（1.04422×）；N777 isolated 18492.069→17904.871 us（1.03280×）。相比 combo1 的同次 composition 数据，分别再快 1.03700×、1.04501×、1.02973×。收益小但方向一致，不能称解决了最长行串行依赖。

[coop tails](logs/composite_r2p4_dual4_coop-coop-composition-diagnostics-tails.log) 的全部 18 个受影响 wide odd case 都比 fresh control 快，范围 **1.01093–1.07518×**，也都比 combo1 快。具体为：N257 dense 两 seed 450.054/449.482→425.798/425.628 us；N511/513 dense seed1 463.261/463.990→431.680/431.549 us；N257 short seed1 23.798→22.867 us；N511 short seed1 23.683→23.427 us。最后一项只有 0.256 us 差，单次 screen 不足以证明该幅度稳定，不能制定针对单 case 的 guard。

旧 exposed regression 的 wide fallback 亦同向：[t16 N777 short](logs/composite_r2p4_dual4_coop-coop-composition-regression-tuning.log) 34.282→32.477 us；N385 incomplete 332.515→324.611 us；N513 isolated 36642.841→35516.239 us。[旧 holdout](logs/composite_r2p4_dual4_coop-coop-composition-regression-holdout.log) 的 N257 dense 461.181→430.010 us，N1025 multitier 4646.289→4441.757 us。旧 holdout 已暴露，只作回归检查；不能替代冻结后的新 holdout12。

splitodd 的性能设计确实保护了公共 aligned N512 路径，没有继承无条件 block_split_p8 的 50–62% 公共宽 N 退化。[splitodd tuning](logs/composite_r2p4_dual4_splitodd-composition-tuning.log) 的 N777 isolated 18492.069→2485.207 us（7.44086×），[tail N257 multitier seed1/2](logs/composite_r2p4_dual4_splitodd-composition-tails.log) 4626.604/4617.995→1202.748/1179.510 us（约 3.85/3.92×），是实际局部收益。然而 tuning N257 multitier 4643.408→4653.378 us、tail512 multitier seed2 的 N511/513 4634.280/4654.814→4647.581/4660.876 us 近乎无改善；同为 multitier 不保证每八行只有一个满足 guard 的异常行。tail N511 short seed1 23.683→24.944 us（慢 5.32%），N513 short seed2 24.410→24.816 us（慢 1.67%），表明 fallback 的在线检查/同步/资源成本不会只作用于被分段的长行。这些局部代价原本值得最终核实，但数值失败已使默认选型不再取决于性能权衡。

## 数值失败的明确拒绝证据

见 [numerical-order-review.md](numerical-order-review.md) 与失败子日志 [loss N257](logs/composite_r2p4_dual4_splitodd-numerics-order_loss_n257.log)、[loss N777](logs/composite_r2p4_dual4_splitodd-numerics-order_loss_n777.log)、[overflow N257](logs/composite_r2p4_dual4_splitodd-numerics-order_overflow_n257.log)、[overflow N777](logs/composite_r2p4_dual4_splitodd-numerics-order_overflow_n777.log)，四项各 exit1。

M9/K1，行8长16384，B=1；在4096分段边界附近，原 p 顺序的 `2^25,-2^25,1` 最终为1，分段会把局部 `-2^25+1` 舍入成 `-2^25`，实测 max_error=1，容差0.0013。另一个 `-1.8e38,+1.8e38,+1.8e38,-1.8e38` 输入原顺序中间值和结果均有限；局部两正数先相加溢出，实测 NaN/Inf 输出。p4_control、combo1 与 [coop numerical-full](logs/composite_r2p4_dual4_coop-numerical-full.log) 全部14个独立数值输入通过，coop max_error 均0。早期111/56/90及18/18 pass 不足以排除这个求和顺序问题。不能放宽容差、按数据身份屏蔽、仅换 split scheduling 或仅用 fp64 后就宣布修复；当前原 p 顺序 coop 是已验证的安全候选。

## 冻结 coop 的源码及实际 ELF 审查

只读复核三个完整 `test_spmm.actual` 的 SHA 与 input/resource provenance 一致；ELF64 原始 section header 定位 `.hip_fatbin` 的字节与各 `hip-fatbin.raw` 完全一致，两条 gfx906 CO 的 SHA 与 resource-summary 一致，三个 extract.exit 均0。coop 完整 actual exe 为 `ee2fa36d735f5035ed93f967b9cc4a0a147cb835ba311909266caa5c7da68583`，证据见 [actual resource-summary](codegen-actual/composite_r2p4_dual4_coop/resource-summary.json)、[input SHA](codegen-actual/composite_r2p4_dual4_coop/input-sha256.txt)、[机器码](codegen-actual/composite_r2p4_dual4_coop/actual-gfx906-0.disassembly.txt)。

- small vector4+p4：VGPR33/SGPR22；small fallback Regs2+p4：34/26；aligned wide dual4_p1：31/20；wide coop：26/44。
- 四个 kernel 的固定 LDS、private segment、VGPR/SGPR spill 字段均为0。wide coop 有两条 `ds_bpermute_b32`，交换 ci/value；没有 LDS allocation 或 block barrier。ds 指令本身不意味着分配了 LDS。
- 对比 splitodd 的 wide fallback 为26/50、LDS8224，静态 private/spill0。不能据这些静态数值认定具体 occupancy 降幅或等待周期。

源码边界审查未发现具体违规：M/N<=0 在任何指针访问前返回；空 CSR 行所有路径写0；地址乘法用 size_t；vector 路径同时要求 B/C 16B base 对齐和 N%4=0，j0/j1 分别检查，故每个已发起 float4 均完整；Regs2 preload 的 end-p>=4 保护 p+1..3，按 p 顺序消耗，尾项单独处理；coop 中所有同一 logical width32 的 lane，包括输出 tail lane，执行每个 shfl，M尾行 begin=end=0，不跨 width32 读取另一行组，所有有效输出仍唯一写入。所有 kernel 使用调用者 stream，没有 host 内容读取或地址缓存。这是针对合法 CSR/有限输入契约的静态审查及所测正确性证据，不是任意输入/任意调度的形式证明。

screen 的 coop 原111 static/56 same-address dynamic/90 offset（包括非默认 stream）通过，额外14个数值输入通过；冻结选择记录为 [selection-before-holdout.json](selection-before-holdout.json)。目前保留安全 coop 候选，拒绝 splitodd，等待固定源码/guard/主指标下的六轮×200、全新 holdout12、动态完整 call+wait 与冷启动验收。不能根据随后 holdout 表现再调 guard。
