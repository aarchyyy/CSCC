# 本轮gfx906静态代码证据

读取四个版本的 `codegen/*/resource-summary.json`、原始 `solution-gfx906.s` 与解包后的 `disassembly.txt`。源码SHA均与相应冻结候选一致，前端flags均为 `-O3 -DNDEBUG -std=gnu++17`、gfx906及相同early-inline/function-calls选项，无fast-math。本次为另行 `--genco` 编译；并未从实际计时的多架构CMake executable提取内核。因此下面是同源码/相关flags的静态证据，不能声明已验证测量binary逐字相同。

- **p4_control及group64_rows4**：Regs8均24 VGPR / 30 SGPR；Regs2均18 / 18；vector4均33 / 22。
- **regs8_p2**：Regs8为42 VGPR / 34 SGPR；Regs2与vector4资源数不变。
- **regs8_p4**：Regs8为64 VGPR / 40 SGPR；Regs2与vector4资源数不变。
- 四项全部内核的 `private_segment_fixed_size`、`vgpr_spill_count`、`sgpr_spill_count` 均报告0。这里没有以字段缺失代替0；本轮实际包含这些字段。资源增大已获得证据，但没有测量动态occupancy。

控制Regs8主循环在 `.LBB1_4` 先读取ci/value；B消费位于 `.LBB1_12` 至 `.LBB1_19`。每列的可执行路径为 `global_load_dword` → `s_waitcnt vmcnt(0)` → `v_fmac_f32_e32`，然后下一列。例如原assembly第408–410行的第0列和后续offset128列。这支持“控制组八列负载逐列等待并累加”，不能据此单独判定整体瓶颈。

p2主循环 `.LBB1_6` 以两个 `global_load_dwordx2` 读取两项ci/value，然后各有效列分支分别发出两条B `global_load_dword`；八列地址偏移为0/128/256/384/512/640/768/896字节。主chunk路径在这些B负载之间没有 `vmcnt(0)`等待/FMA；走完后转到 `.LBB1_5`，统一 `s_waitcnt vmcnt(0)` 后按每个acc的p0、p1次序做FMA。原assembly第404–568行负载/分支与第366–401行消费可交叉核对。assembly线性顺序把消费块放在负载块之前，应按分支控制流阅读，不能误判先消费后加载。

p4同样以两个 `global_load_dwordx4` 读取四项ci/value，各有效列分支随后发出四条独立B负载，走完八列后回到 `.LBB1_5`统一等待及累加。第0列实际消费顺序为 `v_fma_f32 v12,v0,v28,v27`，接着三个 `v_fmac` 使用 `v1/v30`、`v2/v29`、`v3/v31`，对应p0→p1→p2→p3；后两列间有指令交错，但各acc内部顺序保留。Regs8尾循环仍使用逐列load/wait/FMA。解包代码对象的反汇编也包含这些序列。

因此，两项/四项预载在本次静态编译中确实形成了多CSR项的独立B负载组，而不是只停留在源码排列。与此同时，它们分别将Regs8的VGPR由24提高至42/64，SGPR由30提高至34/40；是否降低有效并发或为何性能退化，仍是推断，不能凭资源表断定。没有profiler计数、动态stall/cache/bandwidth数据，也没有证据将“零spill”推导成“更快”。Group64与控制的资源数相同同样不能证明其行/列tile组织有效。最终取舍应服从本轮正确性与重复性能/留出结果，而非静态理论。
