# 最终组合的实际计时机器码

控制 test_spmm SHA 6b7434a4004f3bfbc7e7bda1f53a052914ea6136071d19f80b14fb18844c6781；最终组合 ee2fa36d735f5035ed93f967b9cc4a0a147cb835ba311909266caa5c7da68583。两者来自四架构原CMake Release实际计时binary，不是另编译的单架构估计。gfx906两个bundle对象完整保留，源码/flags/EXE双SHA与extract.exit0通过。

- 原小N vector4+p4：控制与候选解析的完整kernel元数据和全部静态指令计数字典一致，VGPR33/SGPR22、LDS/private/spill均0。只证明此口径一致，没有宣称整个module或端到端性能相同。
- 原Regs2 VGPR18/SGPR18；最终Regs2+p4为34/26，private/spill0。x4载入出现两条，但这两条是CSR项，不是任意stride的B向量。
- 原宽Regs8 VGPR24/SGPR30；最终aligned dual4p1为31/20，private/spill0。每CSR原逻辑B需求仍8个fp32，双float4主要改变指令形态与调度；静态包含主/尾分支共3条global_load_dwordx4，不能当每次迭代执行3条。
- widefallback合作Regs8 VGPR26/SGPR44，LDS/private/spill0，两条ds_bpermute_b32分别交换ci/value，width32隔离wave64两行组，逐p加法顺序保留。输出尾lane也参与读取与交换。

原始对象、notes、disassembly、resource-summary在codegen-actual/p4_control-verified与composite_r2p4_dual4_coop。静态寄存器与ISA不是动态occupancy、HBM流量或等待周期。counter-calibration-evidence.md说明计数限制；M2048双float4的工具Fetch反而+14.16%，不能说性能来自更少DRAM读取。
