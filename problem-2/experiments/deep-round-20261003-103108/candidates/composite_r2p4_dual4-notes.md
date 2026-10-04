# composite_r2p4_dual4 源码组合与审查

SHA `5dc9361e6b133983385e1e9b5b5c9c8a4503c8e62f44c11e82fdfbe5de36f3fc`。从冻结 `dual4_p1.hip` 移入冻结 `regs2_p4.hip` 的scalar模板函数；源SHA、控制/CMake SHA与分派记录于manifest。附对p4控制的完整diff，以及仅对dual4_p1的增量diff。未改正式源码或已有候选，未编译/运行此组合。

分派顺序为通用当次属性：

1. 非正M/N返回，与控制相同。
2. N≤256、N%4==0、B/C基址均16字节对齐：原float4+p4。
3. N>256、N%4==0、B/C基址均16字节对齐：dual4_p1，每lane两个float4，分别guard完整输出组。
4. 其他N>256：原Regs8标量p1。
5. 其他正N≤256：32-strided Regs2+p4；每分量独立guard，无float4对齐假设。

没有按文件名、seed、公开case尺寸身份或历史指针分派；输入内容无缓存，单kernel launch使用caller stream。组合中不包含coop或block split。

审查逐字核对：scalar函数等于regs2_p4；原vector4及新增dual4函数和各launch helper等于dual4_p1；wide模板因Regs!=2编译为原scalar loop。Shape/alignment guard未拓宽，CMake仍SHA `16854971592e6722b1649be6b0289bb1d16dc45b116767b82a87d232ab62bd1a`，无构建配置变化。

地址中间值：row、first、j0/j1、B的ci×N以及C的row×N都是size_t；q×32为最大224的小常量后加入size_t first。Regs2的p4 chunk只有end−p≥4时读取p..p+3，之后p+=4≤end；尾循环逐p，原加法次序不变。所有scalar组件读取和写回guard j<N。两个float4组的j都是四倍数，分派保证N stride和B/C基址满足16字节对齐；每组j<N因此意味着j..j+3完整。

空CSR以零acc覆盖所有C；K0合法空CSR不读取B/ci/value。B/C+4/+8/+12字节偏移必定走scalar安全路径；N257/259/513/777等宽非四倍数仍为原Regs8。小N偏移和非四倍数走新Regs2+p4。所有累加器按原CSR p次序消费，无规约顺序改变。无workspace、allocation、barrier或全局状态；fused_mask仍为原可选未实现no-op。

独立组件通过性能筛选不能替代组合验收。组合至少要经过公开18例、stage3完整强门禁、匹配调优/旧回归、同地址动态serial call+wait，然后冻结SHA/guard/主指标并打开全新留出，按至少5配对进程×200与平衡顺序验证。未动路径仍要保留回归结果，不能凭源码相同假定新binary全局调度/测量完全相同。
