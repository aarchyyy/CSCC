# e6effadf 实际 ISA 审查：unswitch 恢复，未形成新的全宽流水收益

2026-10-18。结论：显式 full/tail 分支确实修复 a2f226 的每项 EXEC 与大部分累加器搬运成本；但编译后的 full 路径回到与 d429 同类的 ci→B 依赖链，未建立新的 next-ci 与当前 B 等待窗口重叠。配对计时没有显示值得保留的收益，应停止 metadata-roll/unswitch 这一支，不写第三变体。正式 d429、a2 的旧审查和既有冻结结果均保持原样。

## 身份与证据范围

实际 artifacts：`logs/20261018T052316Z-45c1a284-actual-ab-codegen/artifacts/`。

- 配对诊断 ELF：`c8f022a1849422c7a3cc257397b67c8a3b72b7d2fa8f71d6dcdfdaa36d63553d`。
- A=d429：`d429c2634b07251ef19c70bd63a21531747ac7d10024f625937c112065b77acc`。
- B=e6effadf：`e6effadf2cda6ce8ea0eac6eb77e6bd5df90f8b468d0b3a3d434671db993b7af`。

build receipt、提取回执和 `ab-independent.json` 绑定同一 ELF。保存的 flags、compile_commands 与 build receipt 一致；所有提取命令退出0，保存的 asm/notes/symbols 字节哈希匹配对应命令 stdout。完整资源、逐条稳态指令和所有证据 SHA 在同名 JSON 中。这是 namespace wrapper 的实际计时 ELF，不是最终独立提交版的代码生成证明。

## 循环外分支恢复

control `gfx906-00-01.asm` 的 full 稳态为 `0x2d04..0x2d90`；e6 `gfx906-01-01.asm` 的 full 稳态为 `0x2d64..0x2de8`。两者每个 CSR 项均30条指令，均有两次 float4 B load、两次 CSR scalar load、八次原地 `v_fmac`，只有一条地址相关 `v_mov`。e6 的 full 循环内不再有 `valid1` 的 EXEC 保存/恢复或列条件分支。

a2f226 此前 full 稳态47条、13条 `v_mov` 的成本已消除。这验证了上次指出的具体编译差异被修正，**不意味着证明了加速或唯一根因**。

tail 仍是独立路径，e6 的非终止稳态 `0x2c20..0x2ca4` 包含27条指令，对照相应路径22条；e6 仍有四条累加器 phi 搬运及不同终止/排空逻辑。full 的30条一致不能推广为“整个 kernel 与 d429 相同”。

## 全宽 SMEM/VMEM 实际调度

e6 全宽循环的实际顺序如下：

1. `0x2d64` 用 ci 当前指针 `s[12:13]` 发 `s_load_dword s3`；`0x2d70` 立刻等 `lgkmcnt(0)`。
2. `0x2d74/0x2d78` 将该列与 N 做64位乘积，随后构建当前 B 地址。
3. `0x2d94/0x2d9c` 发当前两个 float4 B load。
4. `0x2da4` 才用 val 当前指针 `s[8:9]` 读当前 weight；ci/val 指针随后推进4字节。
5. `0x2dc0` 等 `vmcnt(1) lgkmcnt(0)`，执行第一组四个 FMA；`0x2dd4` 等 `vmcnt(0)`，执行第二组四个 FMA，再回到下一项 ci load。

这条循环内，ci load 是生成同项 B 地址的前置依赖，没有把 next-ci 提早发到当前 B 等待期间。weight 与 B 的重叠仍存在，但 d429 已有这种重叠。源码中的 `current/next` carry 变量及“先请求 next”注释没有强迫编译器保留作者期望的流水布局，不能拿源码顺序替代实际数据流。

## 资源与实测决定

两者 VGPR 均22；SGPR 为 d429 的24与 e6 的28。LDS fixed size、private fixed size、SGPR spill、VGPR spill 均0；wave64、最大 workgroup256。没有据此声称 occupancy、驻留 wave 或瓶颈已变化。

绑定的本轮 A/B 共240个 batch，finite、guard、容差检查均通过：

- extreme N512：natural `A/B=0.997542×`、queued `0.998502×`，两种模式各6轮全部慢。
- uniform N512：natural `1.000172×`、queued `0.999897×`，基本持平。

修复 a2 的额外指令开销后，计时退化收窄，与静态观察相容；但两轮不是同时进行的三方严格因果实验，不能把差值全部归给某条指令，也不能据此宣称对 d429 的收益。

这仍是暴露输入上的探索性6轮配对，不是新的最终验收或新留出。**e6 不晋级，metadata-roll/unswitch 方向到此结束。** 当前记录不给第三个变体提供足够理由，后续若另做机制必须有独立依据，不能把本轮近似持平包装成优化成功。
