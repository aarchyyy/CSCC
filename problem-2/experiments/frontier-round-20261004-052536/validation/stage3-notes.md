# Stage 3 合作读取源码审查与独立门禁

审查对象为 `candidates/coop_regs_shuffle.hip`、`candidates/coop_regs_lds.hip`；未改候选或正式 solution，未调用编译器/GPU。两者只替换 scalar 内核中的 CSR 读取，保留原 B 列布局、Regs2/8 累加器、每输出的 p 次序、size_t 地址、stream 和原 float4+p4 分派。

## 源码判断

未发现确定的越界/死锁/求和次序错误。

- shuffle 第16–45行：32×8 block 的每一逻辑行对应连续32个 lane；width=32、source k<count≤32。参与交换的 lane 不因输出越界而退出。每行 begin/end/count 对该逻辑组一致；M尾行 begin=end=0，独立组无有效工作。不同半wave行长可不同，但不能从这点推导动态并发改善。
- `__shfl` width 子组语义可由 AMD HIP 6.3.1 文档核对：<https://rocm.docs.amd.com/projects/HIP/en/docs-6.3.1/how-to/hip_cpp_language_extensions.html#warp-shuffle-functions>。这是机制参考，不能替代当前 DTK 实际头文件/编译器及实卡验证；本实现使用直接索引 `__shfl`，未使用语义不同的 `__shfl_xor`。
- LDS 第23–50行：8个长度槽均由各行 lane0 初始化，第一次 block barrier 后求同一个块最大长度。所有256线程参与每次装载及消费后的 barrier；无 early return。短行/空行/M尾行的 count=0，但仍参与后续同步。按行索引隔离 `[Rows][Group]` 共享槽，无交叉行混用。源码共享数组总计2080字节，实际编译资源仍应检查。
- shuffle 的 base+=count≤end；LDS 的 offset+=min(32,max_length−offset)≤max_length，因此不把末尾不完整 chunk 步进越过 INT_MAX。仅 active 的 lane 访问 begin+offset+lane/base+lane，访问上界为 end−1。这个判断以有效非负、单调、int32 CSR为前提。现实 gate 未分配接近 INT_MAX 的 nnz，边界结论来自源码算术审查。
- 原注释“Identical scalar dispatch and implementation”在两个 coop 候选中仍保留，implementation 文字已不准确；只影响说明，不能当作“scalar机器码未变”的证据。

## 独立 stage3_validate.hip

从当时 `deep_validate.hip` 的 SHA `99b594c9d549c1962ee669713f8baf719acfdd8d26954aa81bd2f57f95699cd6` 复制，原 deep/next 文件保持不变。新文件 SHA：`e9156bfffe730b79849f0a364e1d506e973415b3ec3484be5b19b8d3286c926a`。

预计默认门禁：111静态、56同地址动态、90偏移探针，另保留原stream探针。实际数量必须以完整 PASS 日志和退出码核对。

新增25静态，即每个 N=1/31/33/257/777 各五项：

1. M17，行长0/1/31/32/33/63/64/65交错；额外尾行65，覆盖chunk边界、wave内不同count及只有一个有效行的尾CTA。
2. M8，全CTA空CSR；应完整输出零。
3. M1，唯一16387项长行；其余7个逻辑行无效仍须参与LDS同步。
4. M9，第8号尾行65539项，前8行长短交错；尾CTA只有一个有效长行。
5. 同样M9尾长行，非dyadic随机符号项后以相反值倒序抵消，再有一个小残项；重复列/乱序明确生成。

新增8动态，即 N33/777 各四帧，M9/K23固定：尾row8依次为空、65539项强抵消、全矩阵空、32项；每帧row_ptr/ci/value/B刷新，全部buffer地址由原工具保持一致。CPU reference 继续使用原独立 CSR/double 逐项累计，与 GPU 合作组织无关。

DeviceBuffers允许0/1/2/3个float偏移。N4/40/128/260/384/516各测B与C所有16种mod16组合中的15个非双零组合，共90探针；包括B-only、C-only、不同偏移的B/C组合及+4/+8/+12字节。原 finite、guard、dirty-C重复调用和相对 shifted-C 的检查保留。原deep工具偏移汇总文字仍写9，新文件已改为90，不改历史工具。

## Phase 3 门禁与性能解释

先控制再候选执行默认 correctness gate，均须完整退出0；LDS建议为单次门禁设置有界运行时间以捕获同步挂起，不能把超时当作性能值。公开18例及匹配数据仍要独立通过。实际计时binary检查 shuffle/B load/wait/FMA，以及VGPR/SGPR/LDS/private资源，确保尾输出lane的CSR source仍参与交换。

性能先隔离比较相同输入的 p4 scalar 路径与两个 coop：小N、短行、密行、随机与长短交错行序、M1/M9/M17；保留对齐小N vector路径作为未变回归。LDS等待块内最长行、两个barrier/chunk及所有lane参与可能使偏斜/短行变慢，shuffle也有交换和控制流成本。原相同地址CSR负载可能已被硬件合并，不能把源码lane数量解释为32倍DRAM读取，更不能仅凭少了源码 load 推导提速。

本轮文件只准备与审查门禁；真实正确性、机器码和性能仍待root串行实卡执行。
