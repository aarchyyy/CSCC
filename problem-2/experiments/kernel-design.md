# 第二题首轮内核设计与资料核查

日期：2026-10-03。此文件记录设计依据和只读源码审查；性能结论以本轮远程原始日志为准。

## 实卡与公平比较

主实验的 HIP API 探针返回：Z200SM_80，架构 `gfx906:sramecc+:xnack-`，物理 `warpSize=64`，64 CU，显存 17,163,091,968 字节，LDS 65,536 字节/块，最多 1,024 线程/块。探针源码为 `problem-2/tools/device_probe.hip`；本分析未自行运行远程命令。

未优化默认构建已通过18个公开正确性用例，但编译命令未含优化参数。该结果保留为原始起点；算法选型必须重新比较统一 Release 构建下的原模板和全部候选，不把单方面启用编译优化算作算法收益。第一轮不启用 fast-math。

## 可证明的源码差异

原模板使用逻辑32列组，每线程每输出一列都重新遍历该行 CSR。N=256/512 时分别遍历8/16次，且单个输出存在逐项累加依赖链。源码上的重复遍历是优化依据；尚未通过 profiler 证明 DRAM 带宽或其他单一硬件瓶颈。

当前 `reg2` / `reg4` / `reg8` 统一使用 `Group=32`、`Rows=8`、256线程/块，只改变每线程独立 fp32 输出累加器数2/4/8。列为 `blockIdx.y*(Group*Regs)+lane+q*Group`，每个 CSR 项加载一次 column/value 后更新多个累加器。N方向保持组内连续读取；一行由多个列tile独立计算。

预期较大的 N 可以减少索引和值相关指令、增加独立累加链。R较大也增加寄存器需求、减少列tile并行度，小矩阵或极稀疏输入可能退化；收益等待实测。

公共长尾行长度为616/617，普通行21/22，约28倍差距。当前内核长行仍串行遍历p，因此正确支持超长行，但不宣称解决负载不均衡。

## 最多六个受控候选

前三项已生成；其余依据前三项结果选择，不要求凑满六项。

1. reg2：32列逻辑组，8行/块，每线程2输出。
2. reg4：只把输出数改为4。
3. reg8：只把输出数改为8。
4. 在最佳R上改变行/组组织，例如64列逻辑组、4行/块，维持256线程；用于考察实际wave64下一wave一行的效果。需明确列tile宽度也随之改变，不能把结果解释为纯物理wave大小收益。
5. 在已测配置上改变每线程列布局为相邻4列，并采用float4；仅在基地址16字节对齐、N可整除4以及读取列块全部有效时使用，其他情况使用已测标量路径。向量读写不允许越过行尾。
6. 如仍有预算和证据，可只改变最佳配置的每块行数，考察占用率与块数量；不与其他参数组成大规模搜索。

本轮不引入高性能第三方库、输入/输出缓存、CSR转稠密、复杂格式转换或split-row。split-row需要统计/规约/临时空间，以及重新验证求和顺序；它是后续有证据时的方向。

## reg2/reg4/reg8 源码只读审查

审查文件：`problem-2/experiments/20261003-113747/candidates/reg2.hip`、`reg4.hip`、`reg8.hip`。在有效CSR、合法已分配device缓冲和设备允许的launch尺寸前提下，未发现语义、越界或stream错误。

- 任意有效输出列j唯一对应tile、lane、q；所有列均被覆盖且无重复写回。
- 有效行才读取 `rp[row]` / `rp[row+1]`；B读取和C写入均检查 `j<N`，尾块安全。
- `size_t`用于行列地址乘法，避免32位的 `col*N` / `row*N` 地址溢出。
- acc零初始化，空行/全零CSR覆盖写零，C初值不会参与结果。
- 按CSR原次序逐项累加，重复索引不被合并或覆盖，乱序不影响语义。
- M/N非正时不launch；K=0的有效CSR必须全部为空，此时不读取ci/val/B并写零。当前代码要求row_ptr仍是有效CSR输入；它未单独以K=0绕过row_ptr。
- 每次都重新读取当次CSR与B，无共享临时状态/指针缓存；kernel在传入stream启动。
- 无shuffle/barrier，32是逻辑列分组，正确性不依赖物理wave为32。wave64跨两行可能造成性能差异。
- 超大N的二维grid.y仍须符合实际设备的maxGridSize约束；当前设备探针未打印该字段，不能宣称覆盖超出该约束的尺寸。
- 选做fused_mask仍未实现，不能以普通SpMM正确性证明它已通过。

这是一轮静态审查，不替代实际正确性、保护区、非默认stream和同地址结构更新验证。

## 一手资料核查

指定 [HIP 6.1.0 移植指南](https://rocm.docs.amd.com/projects/HIP/en/docs-6.1.0/how-to/hip_porting_guide.html) 抓取多次失败（首次HTTP 429）；没有声称成功读取指定版本。已读取官方 [HIP 6.1.1同名指南](https://rocm.docs.amd.com/projects/HIP/en/docs-6.1.1/how-to/hip_porting_guide.html)，它明确不应假定wave为32或64，>256线程的kernel应关注对应work-group编译属性，AMD缓存路径下 `__ldg` 通常为no-op。

已读取官方 [HIP event管理](https://rocm.docs.amd.com/projects/HIP/en/latest/reference/hip_runtime_api/modules/event_management.html)：记录在指定stream内先前操作完成后取时间戳；读取耗时前需等待stop完成；ElapsedTime返回毫秒，文档称分辨率约1微秒。计时event不可使用DisableTiming。默认流事件与非默认流的语义需分别考虑；补充harness应在计算所在stream记录两个event。

这些资料是API参考；latest页目前是7.15文档，不能把新功能视为实卡DTK已支持。最终适用性仍以已装头文件、编译命令和实卡行为确认。
