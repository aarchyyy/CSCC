# 计时诊断与标量元数据流水候选（2026-10-18）

结论：**a2f226 实卡退化，否决并保留 d429；正式源码与 Oct16 ZIP 继续冻结。** R3/R4/R5拒绝记录、输入和分数不改。本轮没有新增可提交收益，诊断输入全已暴露，不充当新留出。

## 环境恢复与完成范围

最初 `logs/20261017T170331Z-f74b838a-environment-before/` 和 `20261017T170459Z-2ca93184-runtime-gate/` 退出69，当时Pod查询确为空，旧日志保留。随后用户恢复容器；以下是**2026-10-18测量时**的成功证据，不能把初次故障当作当前未运行，也不保证后续仍有Pod：

- `logs/20261018T050806Z-660709bf-environment-before/` 退出0。
- `logs/20261018T050826Z-5bf3fc01-runtime-gate/` 退出0，Pod `cgrp-rd5juhy3-7655ddb6f5-pk2lt`，hipInit/setDevice/hipMalloc/hipFree四个返回码全0，RUNTIME_PASS。
- `logs/20261018T051103Z-pod-identity-before/` 保留Pod身份。
- `logs/20261018T050844Z-23054800-official-solution_template/summary.json`：d429退出0、18/18正确性、6项性能和最终成功标记。
- `logs/20261018T051150Z-778062c3-official-wave64_dual4_metadata_roll1/summary.json`：a2f226同样18/18与6项性能，退出0。

只使用scnet-new、新账号命名空间和既有Pod，全局 `.p2-test.lock` 串行保护。没有新建实例、连接旧共享账号或更改环境库。

## A/A：可探索 A/B，不改旧分数

`logs/20261018T051034Z-a86bf62c-diagnostic-build-aa/` 与 `20261018T051106Z-47f57180-diagnostic-measure-aa/` 完成真实双对象构建与测量；`reviews/aa-independent.json/.md` 核对全部身份、子日志字节和槽位。

same_pointer、separate_objects × natural、queued共4进程，各3例×6轮×4 batch，共288个batch，每个200次完整调用，finite/guard/官方double容差全通过。same_pointer逐例中位数约0.999742～1.002483；separate_objects的natural新N40为0.982721，queued三例为0.999160～1.000893。原始不利点保留，不能写成“所有natural完全稳定”或“queued证明唯一根因”。

自然event可能包含主机提交间隙，queued先在同stream排延时给主机提交窗口，但延时也会影响时钟、缓存、调度。它是独立诊断模式，不能取代官方计时或修订旧R4/R5失败。

## a2f226：源码、配对与否决

候选 `candidates/wave64_dual4_metadata_roll1.hip`，SHA `a2f226d77021663a298d236d27b62daa9d34a225da2ec2258dbf76093b46343d`；control SHA `d429c2634b07251ef19c70bd63a21531747ac7d10024f625937c112065b77acc`。仅修改 `csr_wave64_scalar_dual4` 的一项元数据carry，其他kernel与host分派字节不变，影响对齐N≥512的4倍数路径。

`logs/20261018T051249Z-76640965-diagnostic-build-ab/` 构建实际ELF `79787163d45ce9485c1bace708053de2de64041a1c35b283e0bd04b2c69a0ed9`；`logs/20261018T051341Z-30a7c620-diagnostic-measure-ab/` 完成natural、queued两进程，5例×6轮×4 batch，共240个正确batch。独立核验在 `reviews/ab-independent.json/.md`。

两个受影响N512用例，四组各6轮全部慢：extreme natural/queued的A/B中位数 **0.977184×/0.976773×**，uniform为 **0.982562×/0.982630×**，候选延迟增加约1.77%～2.38%。A/B>1才表示候选更快；官方baseline分母与配对d429分母不同，不混合。短例波动不能抵消持续退化，a2f226不晋级。

## 实际机器码与后续闭环

v1提取因DTK未安装llvm-nm失败，`logs/20261018T051405Z-4d9842ae-actual-ab-codegen/` 原样保留。v2改用已有llvm-objdump --syms --demangle；`logs/20261018T051531Z-448214dc-actual-ab-codegen/artifacts/` 成功从实际配对ELF按fatbin→CLANG bundle→gfx906 ELF提取，未另编译冒充实测。

`reviews/actual-metadata-codegen-review.json/.md` 确认full稳态control30条、candidate47条；候选每项多EXEC分支与累加器搬运，VGPR22→25，SGPR均24，无spill/private/LDS。full的next SMEM错过当前B等待窗口，tail仍可能重叠；不声称唯一瓶颈或occupancy变化，ISA解释不推翻实测。

由此只做一个独立后续：相邻 `metadata-unswitch-round-20261018/` 的e6effadf恢复外层full/tail分支、full30对30，但N512仍持平到略慢，已独立否决，结束该方向，不写第三变体。原a2结论不由e6覆盖。

正式决定与关键SHA见 `reviews/research-decision.json`。准备期工具与边界见 `diagnostic/AUDIT.md`、`diagnostic-plan.json`、`reviews/root-local-preflight.json` 和 `reviews/codegen-plan.md`；其中准备期“待验证”描述当时状态，最终以实际回执及本RUNBOOK为准。所有原始batch、失败尝试和源码保留；本轮不进入新holdout/最终晋级验收，不变更交付包。
