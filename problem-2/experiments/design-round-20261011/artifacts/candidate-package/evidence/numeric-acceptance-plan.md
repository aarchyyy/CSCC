# Group64 + guarded FP64：独立数值验收计划

本页区分源码可证明的条件、CPU 预期和已经看到的 GPU 结果。审查对象为 `candidates/wave64_fp64_guarded.hip`，SHA `421258f87bd9b46d05bfad6c51b72f843cd5586d5c1485ee3549755f9b698144`。未修改现有 kernel、validator、工具、官方数据或冻结提交包。

## 实际 CLI 与成功标准

`validation/fp64_split_stress_v2.hip` SHA `c3d7762dfbe22ca6bc5a0b7ac25fb82a3c7fa4b5cc48de6ccdde77a35c13419d` 定义的是 `int main()`，不解析 argc/argv；无 `--iters`、`--dataset`、`--case` 或 help。应零参数调用实际编译的 `fp64_split_stress_v2`。即使操作系统传入其它参数，代码也不会据此改变测试，不可将它解释为参数化验收或性能测试。

每次固定构造11项，以正序和反序各运行一次，共22次 ns_spmm。所有项使用同一组 device allocations，改变 CSR/B/N 和 dirty C，要求非默认 nonblocking stream、两端及额外输出区域 guards、finite GPU/CPU 输出、原 `1e-3+1e-4*matrix_reference_norm` 容差。正候选必须满足：实际源码/validator/executable receipts、进程退出0、22条 `FP64_STRESS_CASE ... pass=1`、`FP64_SPLIT_STRESS_PASS cases=11 orders=2`。外层构建成功、wrapper exit0 或单个 case 不能替代这些条件。

`expected_gate` 是按输入设计标注的预期，不是 device fallback 计数器。大幅值正常项通过不能单独证明重算真的发生；跨段取消反例和对应 ungated negative control 的对照才有效约束 gate。这个 validator 没有 GPU timing，不提供任何速度结论。

## 有限输入边界与压力是否有效

所有输入都是 finite FP32，包括旧 overflow 项的约 ±1.8e38、`2^100` 和新的最大量级/最小 subnormal。M17/K33，N257或777，row13（CTA owner槽5）或row16（M尾CTA owner槽0）；重行degree16387/4097。合法CSR从0开始、offset单调、ci始终在0..32，重复且乱序。degree可以超过K，因为同列有多个独立CSR项；没有排序/去重假设。另有等重行ratio拒绝和degree511的短块拒绝。

旧 overflow 指 FP32 分段中间和溢出，不是输入为Inf。两个1.8e38的 double 和有限；原 sequential FP32路径的构造也不要求先产生Inf。`large_exact_double_product` 中约1e38×1e38的乘积超出FP32范围，却远低于double最大值；两个操作数先cast double，正负相同的精确乘积按参考p顺序抵消，再加1。

新的 subnormal 两项是有检出力的转换压力：

- weight=`2^-149`、B=`2^127`，以及两者交换；原始bits是`00000001`与`7f000000`。
- 每个double项精确为`2^-22`，degree16387的float参考恰为`0.0039069652557373047`。
- 所有非heavy rows的weight=0，整矩阵norm就是该值，容差`0.0010003906965255739`。若转换前任一operand被FTZ（冲零），误差约0.003907会失败；没有巨大非heavy参考范数掩盖误差。
- 这里分段数值界约`4.662014663627322e-10`，通过gate，因此确实检查直接分段路径的subnormal转换；并非只靠fallback或最终参考同样变零的弱样本。

finite 输入不自动保证最终float参考finite：合法输入的精确结果仍可能超过FLT_MAX。本页的误差证明和finite验收范围是finite CPU float参考；这些样本的参考已在实际host代码中确认finite。不能外推到输出超出float范围、NaN/Inf输入、不合法CSR、输入输出竞争读写或unsupported地址。

## 负控必须失败的项，以及本轮已经核对的结果

`negative_fp64_ungated_v2.hip` SHA `4ba2d7882df0c6b6d430c84594f38dbe8cc168a72351f266be3bb6efd51dd497` 与 `fp64_heavy_split.hip` 的源码差已独立核对：唯一变更是把 `if (bound <= 0.0005)` 改成 `if (true)`；不是改阈值、数据、原参考或host guard。

按v2本身的host generator/逐p double reference重新编译并实际执行CPU预期检查，必须失败的3个名称为：

1. `fp64_loss_2p100`：degree16387，顺序double再float=1，ungated双精度分段=0。
2. `fp64_loss_tail_4097`：M尾CTA、非整除分段degree4097，参考1、ungated0。
3. `large_exact_double_product`：约1e76的精确产品跨段抵消，参考1、ungated0。

正反两轮合计6次失败；每次max_error=1，matrix norm=1，tolerance=.0011。旧`2^25` loss与FP32 partial overflow在FP64分段本身已修复，故去gate后它们应继续PASS；`large_normal_round_gate`的顺序与分段恰好相同，虽然保守gate会重算，也不应期待去gate导致它失败。两个subnormal项不会因关掉gate而改变正确转换，因此也应PASS。负控不是FTZ故障变异；FTZ检出力由输入/参考差证明，不把它误说成已经运行的FTZ mutant。

已经核对本轮原始日志 `logs/20261011T101527Z-502678aa-fp64_split_stress_v2-negative_fp64_ungated_v2/run.log` 与退出文件：22条输出全部finite=1/guards=1，准确上述3名称各2次pass=0，其它16次PASS，最终`FP64_SPLIT_STRESS_FAIL cases=11 orders=2`，进程退出1。实际binary SHA `19031a4b83e278be9e6e3204136de11388c6557b6eb9b8c3886c32cf8c7c03bb`，validator SHA为上面的v2。wrapper随后因真实校验程序exit1抛出CalledProcessError，这里是预期的数值反证，不是HIP环境故障或“测试脚本成功”。两种subnormal转换在此fault binary上真实通过，但组合正binary仍必须自己跑v2。

CPU完整预期和重行首列界在 `numeric-acceptance-cpu-expected.json`；源码组合边界、负控diff与原始GPU失败核对在 `numeric-acceptance-boundary-and-negative.json`。

## 组合范围：FP64证明不覆盖Group64 aligned路径

逐函数文本独立核对：组合的 `fp64_split_original_coop_row`、selector、`csr_fp64_heavy_wide8`、`launch_coop_wide8` 与4005e848…FP64候选相同；Group64两kernel及ns_spmm dispatch与wave64_scalarcsr相同。FP64仍使用`Group=32, Rows=8`，组合未把它们全局改成64/4。

- Group64分支仅用于 N>=128、N%4==0、B/C均16字节对齐，block64×4。小aligned path仍vector4+p4，大aligned path仍dual4+p1，输出各自按原p顺序FP32累加。
- FP64分支仍是N>256的scalar fallback：包括奇数N，也包括四倍数N但任一B/C基址不满足16字节对齐。
- v2全部N257/N777且C offset=19 floats，不会进入Group64 aligned分支。组合v2通过可证明FP64在新binary中的覆盖样本结果，却不能证明新增Group64索引、分派或float4尾部。

组合需重新跑官方18/18及既有expanded/stream/offset/dynamic门禁，不继承两个独立candidate过关。重点确认M不是4倍数、N128/256（半波/整波小aligned）、N260/512/1028（dual4第一/第二tile尾部），C/B偏移切回scalar、小N<128仍旧路径，以及N257/777的FP64动态重行。Group64依赖目标实际wave64；readfirstlane必须在输出列mask之前且全wave行号一致；实际SGPR/scalar load与accumulator顺序由编译binary/ISA核对，不能只因调用builtin声称标量化已发生。

v2还没有真实覆盖1023/1024/1025的degree阈值边缘、4×second ratio的正好/前后边缘。若其它新冻结正确性套件未覆盖这些点，应补有限短的分类边界验收；CPU算术最小阈值反例不能冒充真实GPU此边界证据。

## “有界 + 顺序double fallback”证明的限度

证明只针对被选中的孤立重行：finite FP32先转double，两操作数至多24有效位，产品至多48有效位，非零产品在double normal范围，可精确表示。n<=INT_MAX，连8列绝对项和也远低于double溢出范围。正常IEEE运算、保留subnormal转换、未开启fast-math重排时，双精度两条加法树的差受gamma界约束；代码`D=4*DBL_EPS*n*sum_abs`有保守余量，再计双端float舍入。绝对bound<=.0005的输出严格服从原atol=.001；不能证明者复制checker完整p顺序double及最终float cast。

这是允许改变求和顺序后以误差界保证容差的设计，不是把split称为保序。只有fallback本身保持原p顺序；它也不是原FP32baseline的bitwise结果。double更宽能修复某些FP32问题，但无条件double拆分依然会丢失强抵消的小量，本轮负控已真实证实。不可承诺它对任意合法数值都“比原方案更准确”。

sum_abs把同lane的最多8输出列合并，界可能过于保守；正常大幅值也可进入fallback，必须计入整个ns_spmm实际性能，不能从性能数据中剔除。静态LDS预计18464B，wide scalar普通CTA仍付资源税。证明不覆盖未选中重行、其它原FP32路径、Group64 scalarization/物理wave假设、并发stream竞态、source相同但编译flag改变、GPUFTZ模式改变，也不推出性能收益。

当前负控证明了gate对三种强取消样本有必要性；正v2证明覆盖转换与重算结果；官方与扩展门禁证明当前样本端到端合同。三者共同仍不是无限输入的数学正确性证明或得奖证据。晋升还需要同binary、同flag、真实配对性能和未暴露留出，完整记录退化，不能用局部长行获益抵消未解决的错误。
