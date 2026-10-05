`numeric_long_stage_p8.hip` 值得进入最终资格验证；本次源码审计未发现有效 CSR 输入下的正确性阻断点，现有筛选记录不能作为已合格结论。正式 baseline 未改，本次没有远端、GPU 或留出性能访问。机器可读证据在 [numeric-long-stage-review.json](numeric-long-stage-review.json)。

实际 diff 只新增三个 numeric helpers，将宽标量 fallback 的 launch 从 `csr_coop_wide8<8>` 换成 `csr_numeric_long_stage<8,8>`，另有注释变化。去掉这些新增部分并恢复 launch 后，其余代码忽略空白与 current_control 完全一致；small/vector4/dual4 和 host dispatch 的数学与 guard 都未改。

每次调用都从当前 rp 读取八行长度，lane0 写入包含无效行零长度的完整 lengths 后先做 block barrier。top2 选择是 `maximum>=1024 && int64(maximum)>=4*int64(second)`；相等最大值会使 second 同样大而拒绝。它没有内容缓存、测试身份分支或主机读取输入。正长度被选中也证明 owner 是有效行。

stage 是 CTA 一致的判断，唯一提前返回是全 CTA 的 `!stage`。邻居正常行写完输出后仍进入 staging；无效 M 行和 N 尾部 lanes 同样执行 producer、width32 shuffle 和两个循环 barrier。P8 的 Items=Rows=8，因此每个 weight 和 dense[q][k][lane] 有唯一 producer；不足八个 term 和无效列写零，仅 k<count 的真实项参与算术。初次 barrier 发布长度，循环两次 barrier 分别发布数据和防止覆盖。

owner 按连续 base、k=0..count-1、base+=count 消费原始 fp32 权重和 B。没有部分和、预先舍入乘积、排序或邻居权重复用，每个输出保留原 CSR p 顺序。编译器的真实数值行为仍以 DCU finite/guard/double-CPU 门为准。

有效 CSR 的 `0<=begin<=end<=INT_MAX` 保证差值不溢出；只有 lane/group<count 时形成 base+lane/group，因此最大为 end-1。递增 count 保持 base<=end，避免最后不足八项时的固定步长溢出。row、grid、B/C 地址乘积先转 size_t，4×second 使用 int64。M/N 非正立即返回；全空 CSR 走 nonstage 路径，将所有有效输出写成零。ns_spmm 内没有同步、分配或持久状态，只向调用方传入的 stream 发一次 kernel。

需要保留的性能风险是：所有宽标量 fallback CTA，即使 stage=false，也支付读 lengths、top2 和初次 barrier，并承受整个 kernel 的固定资源。已有 gfx906 实际资源记录为 VGPR33、SGPR54、LDS8256B、private0；原 cooperative kernel 为 VGPR26、SGPR44、LDS0。正常邻居在首次 staging barrier 前完成自己的计算，也可能延迟 owner。资源数不能单独证明瓶颈或收益。

ft16 实际是 M73/K43/N260/nnz273 的 mixed-short-empty，而非 numeric staging 路径。冻结 evaluator 使用 hipMalloc 基址；正常对齐时 N260 可被4整除，因此走原 dual4。pure numeric 的 host dispatch、dual4 源码未改；保存的实际 gfx906 dual4 指令字 SHA 两侧均为 `bee60c4569886a3155b4c747a6a42c9a175644e26e1413d26910f0ca2f55c389`，VGPR31/SGPR20/LDS0/private0 也相同。

本地现有两次 pure numeric 和两次 composite 配对筛选记录，均核对同 cohort/path、50iters、source/binary receipt、log SHA 与 exit0。ft16 的 control/candidate 原值及比值为：

- s03 pure：0.00722239958122 / 0.00794557947665 ms，0.908983×，延迟 +10.013%。
- s04 pure：0.00721598044038 / 0.00734720006585 ms，0.982140×，延迟 +1.818%。
- s05 composite：0.00734080001712 / 0.00742720020935 ms，0.988367×，延迟 +1.177%。
- s06 composite：0.00713599985465 / 0.00741119962186 ms，0.962867×，延迟 +3.856%。

这不能证明 staging 算法导致 ft16 回退，也不能因为源路径未改就免除回归检查。接近7～8µs的单个顺序50次进程对，尚未隔离进程顺序、硬件状态和计时波动。最终要保留同轮 AB/BA 原值并按已冻结的持续退化规则判断；任何未改路径的持续退化都仍需报告。

变化路径 ft11/N777 isolated 在上述四个同 cohort 对比分别为2.522773×、2.521324×、2.522302×、2.525966×，提供继续验证的具体依据。两次 pure source SHA 同为 `dad2f2ced0c0be8cb19e7cd569dd7237e245602e547137a01cfe05c75115fe90`；两次 composite SHA 同为 `ccded5bf8bbe4ae7cbeeaf9fbad2fed4926a8949be2e5db6678b063439b335f6`，不能把它们当成四次同一最终 artifact 验证。

建议进入最终资格流程，保持候选与 guard SHA 冻结，执行所有静态、动态、非默认 stream、对齐和数值门，再做6轮平衡进程对×200。public6 主指标、原 fresh holdout12 和 secondary shared12 各自独立；当前筛选与源码审计均不代替新216实卡门或最终验收。S07 恢复后是否已经通过新门，由 root 的新日志单独确定。
