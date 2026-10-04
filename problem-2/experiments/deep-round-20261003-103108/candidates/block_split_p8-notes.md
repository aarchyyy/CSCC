# block_split_p8：单CTA异常长行分段

控制为冻结 p4 SHA `9ce92a56bc4fe9202508806f60088de052849bd2d506d3fa1f5125014d956f38`。候选 SHA `962b0bcd83b9c6687b9628b1187636d92dca6dd604f3b531c817ec4ba359f503`，diff SHA `05a748db3d797befbdea59c7990816f69256dae699263c42bfa17be67046c388`；详见同目录 manifest。未改正式或其他候选，未编译、未运行GPU。

## 实际改动

原 host 分派、Group32×Rows8、256线程、输出tile保持不变：scalar Regs2/8 的 first=tile×(32×Regs)+lane，vector4 的 j=(tile×32+lane)×4。原 B/C 16字节对齐、N≤256且N%4==0的 vector guard 保持原样；不完整/错位向量没有被放行。

每CTA当次读取8个行长到32字节LDS，全部256线程执行一个 barrier 后得到相同的最大行、次大行和owner。固定条件为 max≥1024 且 int64(max)≥4×int64(second)，不缓存任何数据。两个最大行相等时 second=max，无法进入分段；符合条件时最大行必唯一且有效。

无异常块按原 p 次序计算自身8行；异常块的其余7行也保留原运算次序及输出覆盖。唯一长行由8个y组分为连续 p 区间，第s段边界为 begin+floor(length×s/8) 到 begin+floor(length×(s+1)/8)。乘加和分段边界使用size_t/64位，最终边界不超过合法int32 CSR的end。各段内部使用原scalar逐p或原vector4+p4循环。

每段的fp32部分和写入 `[output][segment][lane]` LDS，所有256线程执行第二个 barrier，只有最大行owner组按segment=0→7的固定次序归并并写C。没有atomic、全局scratch、分配、额外kernel或跨调用状态。所有工作都包含在本次原函数调用内。

LDS静态数组合计：scalar Regs2=2080字节、Regs8=8224字节、vector4=4128字节；其中partial分别2/8/4KiB。没有异常的块同样承担静态LDS资源与第一次barrier，不能把这些成本视为零。实际compiler metadata和动态占用率仍待测。

## 审查结论与限制

- 初始barrier之前没有row/column early return。无效M线程贡献0长度；只要有异常长行，它们也计算所属p段并参加归并barrier。输出尾lane不读取越界B，但仍发布零partial并参加同步。
- `if(!split)return` 位于第一次barrier之后，是全CTA一致的决定；该分支之后没有任何仍需它们参与的barrier。符合条件的CTA全部线程都会执行第二个barrier。
- own-row写回与long-row写回互斥，行/列所有权不重叠。唯一owner对应真实最大行；最大行长度≥1024，所以无效M行的0长度不能被选中。
- 空行按原零累加器覆盖C。非正M/N仍由原host入口返回；K0空CSR安全。传入stream、size_t B/C地址及可选fused no-op保持原样。
- **异常行求和次序改变**：每段先舍入为fp32，再按段归并，与原完整串行p链不同。固定分段保证确定性，不能证明满足误差定义。非dyadic、重复乱序、正负强抵消及超长行必须实卡对CPU double reference验证；有任何正确性失败就拒绝这个候选，不放宽checker。
- 其余行在源码上使用逐p原运算，但辅助函数被forceinline、内核控制流与资源变化；不声称未触发块的机器码或性能等同控制。

## 验证与选型重点

优先完整执行stage3独立111静态/56动态/90偏移与stream门禁，尤其M1唯一长行、M9尾row8长行、scalar N1/31/33/257/777和原vector N64/128/256的超长抵消。必须先在控制与本候选分别门禁，再计时。

补充分类边界可覆盖max=1023/1024、second=256/257（max=1024）及并列最大行；查看匹配调优数据的触发率与长行位置，避免只验证公开重行聚集。性能需要同时观察无异常密行/block/小N的静态LDS及同步代价、散乱长尾收益、原公开各项、同地址动态call+wait。分段机制若只在特定结构有收益，在线判定成本与正确guard同样必须留下证据。

这是区别于已淘汰全局split的单CTA机制实验，不构成获准换版的性能或正确性结论。
