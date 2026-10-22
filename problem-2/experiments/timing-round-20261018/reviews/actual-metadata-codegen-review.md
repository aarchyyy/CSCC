# a2f226 实际 A/B ELF 审查：保留否决，下一项仅修正循环外分支

审查日期：2026-10-18。结论：a2f226 的元数据读取确实留在 SMEM/SGPR，但 full-valid1 路径丢失了 control 的循环外分支优化，增添每项 EXEC 操作和累加器搬运。这个实际编译差异支持做一次明确的外层 `valid1` 分支修正；它不能推翻 a2f226 已实测变慢的结论，也不能单凭静态汇编确定唯一瓶颈。

## 证据绑定

实际文件在 `logs/20261018T051531Z-448214dc-actual-ab-codegen/artifacts/`。提取的是执行配对诊断的同一 executable，不是另行 `--genco` 编译：

- ELF：`79787163d45ce9485c1bace708053de2de64041a1c35b283e0bd04b2c69a0ed9`。
- A=d429：`d429c2634b07251ef19c70bd63a21531747ac7d10024f625937c112065b77acc`。
- B=a2f226：`a2f226d77021663a298d236d27b62daa9d34a225da2ec2258dbf76093b46343d`。
- Pod：`cgrp-rd5juhy3-7655ddb6f5-pk2lt`。
- build receipt、extraction receipt、`ab-independent.json` 的 ELF 相同；保存的 flags/compile_commands 哈希与 build receipt 相同。提取命令均退出0；asm、notes、symbols 的实际字节哈希均与相应命令 stdout 一致。
- v1 使用未安装的 `llvm-nm` 而失败，日志保留；v2 使用已有 `llvm-objdump --syms --demangle` 成功。没有安装工具或覆盖失败记录。

完整地址、逐条循环指令、资源和全部 artifact SHA 记录在 `actual-metadata-codegen-review.json`。

## 控制版与候选的稳态差异

目标 kernel 为两个 namespace 中各自的 `csr_wave64_scalar_dual4`。以下地址仅对应保存的这两个 gfx906 code object。

**Control A，`gfx906-00-01.asm`：** `valid1` 在循环外按 EXEC 分派 full 和 tail 循环。全宽循环回边为 `0x2d04..0x2d90`，每个 CSR 项执行30条指令：ci 的 SMEM load → lgkm 等待 → 列乘 N 的 SALU 地址 → 两个 float4 B VMEM load（`0x2d38/0x2d40`）→ 当前 weight SMEM load（`0x2d48`）→ `vmcnt(1) lgkmcnt(0)`（`0x2d68`）→ 第一组四个 FMA → `vmcnt(0)`（`0x2d7c`）→ 第二组四个 FMA → 回边。循环内没有 `valid1` 的 EXEC 保存/恢复和列分支；weight 的 SMEM 与 B VMEM 已有重叠。

**Candidate B，`gfx906-01-01.asm`：** full-valid1 稳态周期 `0x2c4c..0x2d34` 每项47条指令。周期跨越前一项下半累加和后一项上半累加，按回边完整统计，不能把 prologue 或尾项并进来。两个 B VMEM 仍为 float4，CSR 仍是两个 scalar load；额外成本包括每项 EXEC 保存/恢复、分支以及13条 `v_mov`，对照版仅1条地址相关 `v_mov`。其中 `0x2c98..0x2cb4` 是8条累加器搬运，`0x2cf0..0x2cfc` 又有4条用于上半分支的寄存器搬运；八次 FMA 使用独立目的寄存器，而 control 使用原地 `v_fmac`。47比30多约57%的路径指令数，**这不是延迟或性能上限的估计**。

next metadata 在 full 路径中的实际时序是：

1. 当前两次 B load 在 `0x2ce8/0x2d08` 发出。
2. `0x2d10` 已经等待 `vmcnt(0)`，`0x2d14..0x2d2c` 完成上半四个 FMA。
3. 经 `0x2d34` 回到 `0x2c4c`，才在 `0x2c50/0x2c58` 发 next weight/ci SMEM load。
4. `0x2c70..0x2c88` 完成当前下半四个 FMA；`0x2cb8` 等 next metadata，`0x2cc0/0x2cc8` 计算 next 列地址，再发下一项 B。

因此，full 路径预取错过了当前 B 的长等待窗口，只与剩余四个 FMA 等操作重叠。不能说“完全没有 SMEM 重叠”，也不能简单归因为“先算 next_base 导致等待挡住当前 B”。`valid1=false` 时 `0x2d04` 直接返回 `0x2c4c`，没有经过上半 B 等待与 FMA，next SMEM 可以与其仍未兑现的一次 B VMEM 重叠；全宽结论不能一概推广到 tail。

## 精确资源

两者 SGPR 均24、wave64、最大 workgroup256；LDS fixed size、private fixed size、SGPR spill、VGPR spill 均为0。VGPR 从 control 的22增加到 candidate 的25。这是实际 notes 的资源差异，**没有据此声称 occupancy 或 residency 已下降**。

## 与实测一致，但不改分

绑定的 A/B 诊断共有240个 batch，finite/guard/容差全部通过。两个 N512 公开用例在 natural 与 queued 两种模式中，四组各6轮全部慢：

- extreme：natural `A/B=0.977184×`，queued `0.976773×`。
- uniform：natural `0.982562×`，queued `0.982630×`。

这些是探索性诊断，没有新留出或最终晋级资格。a2f226 继续否决，正式 d429 不动。实际指令变化为退化提供了可检查的解释，但没有 profiler 证据将退化唯一归因到分支、搬运、SGPR、访存或时钟中的某一项。

## 推荐的单一修正

显式把 `valid1` 放到元数据 carry 循环外，分别实现 full 与 tail 两个循环，保持 carry 深度1、原始逐 p 算术顺序和原 grid/block。不要同时更改 B 预取深度、行数、列 tile、数据类型或验收门槛。

这项修正直接针对实际出现的每项 EXEC 和 phi/搬运成本。新源必须重新绑定 SHA，先做真实正确性与同协议配对，再检查新实际 ELF 是否去除了 full 循环内的 EXEC/branch、是否减少累加器搬运、next SMEM 是否得到更有利调度，以及寄存器是否变化。源码外层 `if` 也不能保证 LLVM 最终保留预期布局；新代码仍可能不快，应由实测决定。

本审查只解释 namespace wrapper 的实际 A/B ELF。若将来某候选通过晋级，还须检查最终独立计时 executable，不能把 wrapper 的资源或代码布局当作提交版既定事实。
