# 小N原32-strided布局预载消融

三个候选分别由本实验已存在的 `diag_regs8_p2/p4.hip` 派生，但把预载条件从 Regs==8 转为 Regs==2/4；wide Regs8因此恢复控制的原p1循环。没有沿用相邻四标量布局，没有组合block split或合作读取。

控制SHA：`9ce92a56bc4fe9202508806f60088de052849bd2d506d3fa1f5125014d956f38`。源码、来源和diff的完整SHA见 `strided-small-manifest.json`；CMake未修改，记录同一控制CMake SHA。

- `regs2_p2`：`0c00fa71258dfaae571a3d879cbff49e90571671a284510ce1c28e782d3e6958`。每lane原2输出、64列tile，每个CSR chunk预载2项。
- `regs2_p4`：`dd20fb84a40b55a36f264c9ece9076ebfa1eb50a68f0b43dd7833ec028de6e6f`。同原2输出/64列tile，预载4项。
- `regs4_p2`：`98ea7f07be5ab3c5ec6557fb5a867f8095d4be8ae1c123ac82a980ee005a4afe`。每lane原32-strided布局4输出、128列tile，预载2项；对regs2_p2独立检验输出tile取舍。

仅N≤256且原vector guard未命中的scalar fallback启用新路径。N>256保持原Regs8逐p；N≤256、N%4==0且B/C16字节对齐仍为原float4+p4，已逐字核对vector内核/launch片段未变。Group32×Rows8、256线程、caller stream和可选fused no-op不变。无barrier、额外launch、分配、workspace或缓存。

## 源码审查

所有路径维持 first=tile×(32×Regs)+lane、j=first+q×32，跨lane同q为连续列。B行基址是size_t(ci[p])×size_t(N)；C使用size_t(row)×size_t(N)+j。每个B load、acc消费和C写回均有j<N独立guard，不依赖B/C16字节对齐，不reinterpret为float4。空CSR的零acc会覆盖全部有效C列。

chunk只有在end−p≥2/4时读取p+1/2/3，确保所有CSR索引≤end−1；p+=depth的下一值≤end≤INT_MAX。不足chunk尾项逐p消费，最后++p可达到INT_MAX而不会超过end。该算术以有效、非负、单调int32 CSR为前提，未通过现实内存分配覆盖接近INT_MAX的nnz。

权重和col基址各只读取一次后复用到Regs个输出。dense数组装载与消费分开，但每个acc仍严格w0→w1（→w2→w3）后进入下一个chunk；尾项和wide p1均原p顺序，没有规约次序变化。宽Reg8原loop与控制逐字核对（忽略外层else增加的缩进）。

## 验证/解释边界

源码审查通过不等于编译器确实预载或寄存器成本可接受。应从实际binary核对B load/wait/FMA、VGPR/SGPR/private字段；特别看Regs4+p2是否将增加输出复用转为有效并发。不能因布局更合并就直接解释相邻布局退化的因果关系。

先公开与stage3完整correctness，再同CSR尾部匹配样本测N1/31/33/127/129/255（以及偏移使N128/256走fallback），对齐vector/宽Reg8作为未改回归。regs2_p2/p4分别与p4控制比较，regs4_p2还应与regs2_p2比较，避免把输出tile和预载一次归因为一个机制。任何正式组件仍需跨seed/邻近形状、完整动态成本、冻结分派和全新留出验收。

未编译、未运行GPU；无性能结论。正式源码及已有候选均未修改。
