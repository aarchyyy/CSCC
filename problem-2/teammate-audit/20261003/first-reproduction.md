# 第一项复现建议：从 vector4 隔离验证旋转行切分

来源 commit：`6400fb1b0156d065a82a73a358e12f4d9a1488a1`。

原始文件：[该提交恢复并核对的源码](source-history/6400fb1b0156d065a82a73a358e12f4d9a1488a1/solution_template.hip)。当前快照对应实现位置：`交付包/submission/solution_template.hip` 第 64–66 行参数、第 252–312 行分块主体、第 143–151 行向量 store/atomicAdd、第 400–409 行同 stream 清零与 launch。

## 具体移植边界

本文件是复现设计，尚未创建优化候选、尚未执行 GPU 实验、尚未移植。

1. 从我方 vector4 的完整源码复制到新的实验目录。正式源码 SHA 固定为 `a5d59706fb73d8a8b0f4a754a859079f74cbd85aef519d3c8cd362c203b4f40e`。
2. 保留现有 `csr_register_tile<2/8>`、`csr_vector4_tile`、指针对齐检测、size_t 地址运算和 stream 参数；不采用队友 N%4 单条件分派。
3. 新增 `csr_vector4_rowsplit`：沿用 Group32/Rows8 和每 lane 连续四列映射；grid.x 对应行组，grid.y 对应 128 列 tile，**grid.z 对应 8 槽**。不能直接把队友 grid.y 槽覆盖我们已有的列 tile 维度。
4. 使用 `nchunk=ceil(len/64)`；旋转初始块 `c=(slot-row%8+8)%8`，之后 `c+=8`。范围必须覆盖整个有效 CSR 行，最后一块截断。保留重复/无序条目，不以 K 限制行内 nnz。
5. 每块局部累加继续用我们当前的顺序 fp32 float4 乘加；不同时引入队友 p×4/U8 算式。多块行写四个 atomicAdd；单块行仅负责的槽执行 store。空行依赖本次清零，不能多个槽任意覆盖其他槽的部分和。
6. 每调用在传入 stream 先 `hipMemsetAsync(C,0,M*N*sizeof(float),stream)`，再 launch。该开销全部计入 ns_spmm event 与 call+wait。没有异步 host 读 CSR、临时缓存、预处理或 stale pointer 状态。
7. 新候选使用实验编译开关强制选择向量切分路径，适用于原有安全向量条件下的所有输入。正式 dispatch 不改；N>256、N%4!=0、B/C 未对齐继续现有 fallback。

这借用的是切分与旋转的索引公式，不是整段 wholesale 搬运。队友原 `M<2048` 默认规则、VecOp p 展开、WARP64、WPB16、fused-mask 都属于其他变量。

## 对照与观察点

第一组独立候选：

- V0：当前 vector4。
- V1：64 项/8 槽切分，c 从 slot 开始，无旋转；其余与 V2 完全相同。
- V2：64 项/8 槽切分，c 从 `(slot-row%8+8)%8` 开始。

V1 对 V0 判断切分整体的收益与代价；V2 对 V1 才能判断旋转本身的额外贡献。即使 V2 赢 V0，若与 V1 相同，也不能声称旋转是原因。

重点观察：

- **longtail**：主要候选收益，我方原入口中位数 0.334 ms、三轮范围 0.329–0.335。非零元长短分布与重复列要保持原数据字节。
- **block / uniform256**：切分通常增加 memset 和原子竞争；当前分别 0.184 / 0.782 ms，保护已有优势。
- **N40 / 动态帧**：极短工作负载，附加 launch 和空槽可能主导；N40 当前 0.021 ms。动态用同地址、每帧更新 row_ptr/nnz/ci/val/B 并污染 C 的补充测试；不要只复用公共帧的固定 row_ptr。
- **extreme512 / uniform512**：现有 N>256 fallback 是重要优势，当前 0.134 / 1.007 ms，不能因为 transplant 改坏。
- **非4倍N、B/C偏移、空行、nnz0、重复/无序、行nnz>K、取消误差、非默认stream/双stream**：使用我方现有真实 DCU 补充 harness，检查有限输出、C覆盖与guards。原子不同规约顺序需要专门随机非二进制小数和正负抵消。

## 如何证明有效

硬性正确性门槛：18/18 public、既有补充 harness 全项通过，无 NaN/Inf，无 guard 破坏，dirty/repeated C 与同地址动态正常，传入 stream 顺序正确。

计时固定真实 DCU、数据 SHA256、编译 flags、source SHA、warmup、iterations。每变体至少三次独立进程×200，交替运行控制漂移；保存完整 stdout、exit、逐轮值，不挑最快。原入口三位小数与独立高精度入口分开报告。若波动接近候选收益，追加独立轮次。

机制保留标准：longtail 相对**本轮重跑 V0**至少 10% 中位数改善且三轮均改善，完整 ns_spmm（含 memset/atomic）计时改善。约 0.300 ms 可作现有历史基准下的目标，但本轮 V0 才决定胜负；队友 0.206 ms 不作为必须达到或已证实的成绩。

进入正式默认分派的额外标准：六静态项相对本轮 V0 的几何平均改善至少 3%，持续单项退化不超过 3%；小 case 用高精度和 call+wait 判断。动态首调用、同地址更新、双 stream 不出现可重复退化。必须是通用策略；若需要设备侧统计/分类，其每次开销和动态正确性也须计入。不得按 case 名称、固定矩阵形状或主机读取 CSR 来选择。

若 V2 只改善 longtail 却拖累 block/uniform，结论是“行切分机制有条件有效，通用分派未解决”；保持正式 baseline，后续独立验证分派成本。若取消误差、原子代价或计时收益不达标，则放弃该候选。
