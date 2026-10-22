# A/A 单进程计时独立审计（2026-10-18）

实卡证据完整：4 进程 × 3 例 × 6 轮 × 4 batch = 288 batch，所有 finite、guard、官方 double 参考容差均通过。A/B 两对象源码均为 d429；完整 ELF SHA 为 `48c1e2e1273d1fbb73308a86980115ede11a8bd5e5662af0a886d3be402deed7`，来源、编译回执、原始子日志字节哈希与完整槽位已独立核对。

当前 hostname `cgrp-rd5juhy3-7655ddb6f5-pk2lt`；真实 HIP allocation/free gate 均为 0。runtime 显示 cpu.max 为 `700000 100000`，但本次 288 batch 的 nr_throttled 增量全部为 0。

## 原始逐轮比值（A 时间 / B 时间）

- same_pointer-natural / misaligned_250x130x40_d30.bin：0.999731, 1.012282, 0.997940, 0.989574, 1.002339, 0.999753；中位 0.999742。
- same_pointer-natural / wmh23_n40_uniform.bin：0.984469, 1.003904, 1.002199, 0.997590, 1.038417, 1.002767；中位 1.002483。
- same_pointer-natural / wmh24_n127_mixed.bin：1.008665, 1.000891, 1.000343, 0.999729, 1.000124, 0.999578；中位 1.000234。
- same_pointer-queued / misaligned_250x130x40_d30.bin：0.998374, 0.994779, 0.999577, 1.004373, 1.000569, 1.002260；中位 1.000073。
- same_pointer-queued / wmh23_n40_uniform.bin：0.995278, 1.002065, 0.997895, 0.999999, 0.996812, 1.001706；中位 0.998947。
- same_pointer-queued / wmh24_n127_mixed.bin：0.997122, 1.001561, 0.998168, 1.002497, 0.998870, 0.999729；中位 0.999299。
- separate_objects-natural / misaligned_250x130x40_d30.bin：0.999362, 0.976435, 1.020275, 0.977637, 0.991634, 0.999894；中位 0.995498。
- separate_objects-natural / wmh23_n40_uniform.bin：0.982540, 0.978769, 0.982902, 1.003023, 1.002805, 0.979108；中位 0.982721。
- separate_objects-natural / wmh24_n127_mixed.bin：0.990313, 1.000010, 0.998889, 0.999971, 1.000234, 0.999355；中位 0.999663。
- separate_objects-queued / misaligned_250x130x40_d30.bin：0.997131, 1.000815, 0.998723, 1.002767, 0.999575, 1.001527；中位 1.000195。
- separate_objects-queued / wmh23_n40_uniform.bin：1.000133, 0.996231, 1.001654, 1.002062, 1.002680, 0.997801；中位 1.000893。
- separate_objects-queued / wmh24_n127_mixed.bin：0.997972, 1.001565, 0.999451, 0.997897, 1.000859, 0.998870；中位 0.999160。

每个比值由同一轮两个 A batch 与两个 B batch 的对称几何平均构成。所有 12 个相邻 A/B 配对及原始 24 batch 均保存在 JSON 与原始日志中，没有删点。

## event / host / CPU 观测

- same_pointer-natural / misaligned_250x130x40_d30.bin：event/call 中位 11.340 μs（范围 11.302–11.903）；enqueue/wall/process CPU 中位 0.881/2.327/1.786 ms。
- same_pointer-natural / wmh23_n40_uniform.bin：event/call 中位 5.827 μs（范围 5.812–6.080）；enqueue/wall/process CPU 中位 0.838/1.225/1.703 ms。
- same_pointer-natural / wmh24_n127_mixed.bin：event/call 中位 10.255 μs（范围 10.240–10.468）；enqueue/wall/process CPU 中位 0.881/2.122/1.761 ms。
- same_pointer-queued / misaligned_250x130x40_d30.bin：event/call 中位 11.315 μs（范围 11.225–11.388）；enqueue/wall/process CPU 中位 1.871/52.899/2.859 ms。
- same_pointer-queued / wmh23_n40_uniform.bin：event/call 中位 5.824 μs（范围 5.788–5.892）；enqueue/wall/process CPU 中位 1.879/51.788/2.880 ms。
- same_pointer-queued / wmh24_n127_mixed.bin：event/call 中位 10.259 μs（范围 10.234–10.303）；enqueue/wall/process CPU 中位 1.874/52.690/2.849 ms。
- separate_objects-natural / misaligned_250x130x40_d30.bin：event/call 中位 11.330 μs（范围 11.309–11.914）；enqueue/wall/process CPU 中位 0.859/2.324/1.758 ms。
- separate_objects-natural / wmh23_n40_uniform.bin：event/call 中位 5.827 μs（范围 5.816–6.075）；enqueue/wall/process CPU 中位 0.807/1.222/1.617 ms。
- separate_objects-natural / wmh24_n127_mixed.bin：event/call 中位 10.256 μs（范围 10.242–10.534）；enqueue/wall/process CPU 中位 0.840/2.108/1.677 ms。
- separate_objects-queued / misaligned_250x130x40_d30.bin：event/call 中位 11.283 μs（范围 11.224–11.325）；enqueue/wall/process CPU 中位 1.775/52.895/2.763 ms。
- separate_objects-queued / wmh23_n40_uniform.bin：event/call 中位 5.816 μs（范围 5.796–5.848）；enqueue/wall/process CPU 中位 1.808/51.795/2.793 ms。
- separate_objects-queued / wmh24_n127_mixed.bin：event/call 中位 10.238 μs（范围 10.218–10.281）；enqueue/wall/process CPU 中位 1.808/52.680/2.792 ms。

queued 144 batch：host enqueue 最长 2.002 ms，实际 pre-delay 最短 50.515 ms；没有 enqueue >= actual-delay 的 batch。这与 start event 执行前已填好测量队列一致，不能替代精确 CPU/GPU 时间线。

## 判断与边界

本轮 natural A/A 已基本稳定，没有复现历史 0.3×–2× 波动。queued 的原始配对更紧，但各 case 的 event 中位数与 natural 很接近；当前结果不能证明自然模式存在巨大提交饥饿。可以继续独立 A/B 诊断。

延迟核会改变时钟、缓存和调度；自然与 queued 在不同进程按固定顺序运行，且实际只有六轮。不能把现象唯一归因于 CPU quota，不能把 queued 当作官方 ns_spmm 调用成绩。R3/R4/R5 否决、正式 d429 和旧交付包保持原结论。
