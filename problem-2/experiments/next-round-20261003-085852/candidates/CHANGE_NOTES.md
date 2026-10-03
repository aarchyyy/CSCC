# 三个独立候选：源码审查

控制组：`control/solution_template.hip`，SHA256 `9ce92a56bc4fe9202508806f60088de052849bd2d506d3fa1f5125014d956f38`。每项均独立从此文件生成。SHA见 `candidate-sha256.json`，完整补丁见同名 `.diff`。尚未据源码宣称实卡正确或更快。

- **group64_rows4**：新增仅供 vector4 内核使用的 `VectorGroup=64 / VectorRows=4`；修改该内核行索引、列索引及 host grid/block。256线程不变；N128由8行/block变为4行/block，N256由两个列tile变为一个；逻辑组织和列tile均改变。标量内核/launch逐字不变，vector p4加载和加法逐字不变。小N的闲置lane增多，但每个64线程wave只处理一行，可减少异长行牵制；这是预期，需测量。N<=256 / N%4 / 16-byte alignment分派守卫不变。
- **regs8_p2**：仅 `if constexpr (Regs == 8)` 分支引入两项CSR预载；各项value/column加载一次，8列分别加载16个B值后再消费；每个acc依次加p、p+1。不足两项按原标量循环处理。Regs2原循环逐字保留；vector4及host分派逐字不变。
- **regs8_p4**：独立引入四项CSR预载，每chunk32个B值，每个acc依次加p至p+3；尾项原循环。其余约束同p2。

两项/四项预载可增加独立地址与负载，让编译器隐藏部分访存等待；也可能增大VGPR使用、降低occupancy或发生spill。源码中分别有16/32个dense临时float与8个acc，不代表实际寄存器数量或预载调度；应以实际gfx906编译元数据、汇编及实卡结果为证。没有改变flags、float4 N上限、加法归约方式、缓冲分配或stream。

本地结构审查已核实：未影响路径逐字相同；若干M尾块与N4/32/40/64/128/132/252/256的vector索引完整且无重复；CSR长度0至65539的chunk边界与p累加顺序正确。此检查不替代实卡有限值/guards/误差/动态stream验证。全部地址中间值仍为size_t；j<N载入与写出守卫保留，空行acc零初始化并写出。选做fused_mask仍未实现。
