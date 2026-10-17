# R4 独立源码与协议审查

结论：源码边界与本轮预声明统计口径通过本地独立审查；这不是跑卡、最终验收或晋级结论。控制 d429，候选 8feea640。

候选完整 diff 仅在 `ns_spmm` 中增加 9 行 host 分派，删除该段后可逐字节还原控制。所有 device kernel 和 fused-mask 尾部逐字节一致。仅 `0<M<=512`、`256<N<512`、`N%4==0`、B/C 均16字节对齐时，改用现有 `csr_wave64_scalar_vector4`：`block(64,4)`，行方向 `ceil(M/4)`，列方向 `ceil(N/256)`。其余分派不变；正式源码仍匹配 d429。没有新增文件名、种子或数据内容特判，没有 host 读取设备数据、缓存指针、额外 launch、scratch、atomics、第三方 SpMM 或容差放宽。

新分派实际覆盖 N=260..508，列方向恰好两块。`row=blockIdx.x*4+threadIdx.y` 在当前 wave64 设备上一整 wave 对应一行；越界行在读 rp 前返回，`readfirstlane` 在列尾部分歧之前运行。`j=(blockIdx.y*64+threadIdx.x)*4`，N 与 j 均为4的倍数，所以 `j<N` 足以保证完整 float4；N 步长和基址对齐保证 B/C 每次向量访问16字节对齐。各有效输出唯一归属，最后不足4行以及第二列块尾部均受保护。内核不使用跨 lane 归约或 barrier，尾部线程退出不引入同步死锁。

旧 dual4 p1 与新 vector4 p4 的每个输出均按原 CSR p 顺序累加。p4 只提前加载4项，未改变逐输出乘加顺序；不据此宣称机器码结果逐位相等，也不把 d429 已有的有限精度局限升级为任意有限输入保证。当前改动的收益假设是小M下重新分配 wave 与输出列，不能以形状门槛直接证明 occupancy 原因。

实际调用只读 `load_screen_context`，确认 public6 + exposed tuning66，共72份输入、16份改分派形状；保护清单和源码哈希吻合。新规格 schema、目标16/未改8分组与源代码形状条件一致，generator 与 parser 的 source/protocol/threshold 常量一致。审查时尚无 acceptance-freeze 与 fresh holdout 目录，本审查没有生成二进制数据。

RUNBOOK 预声明主指标是“每 case 六个 control/candidate 配对比值的中位数，再按 case 等权做几何平均”，与 final parser 相符；screen 使用同样方法的两对版本。六样本中位数由排序后第3、4个比值算术平均得到；`median_delay_percent` 是该比值的倒数换算，并非原始延迟样本的中位数。parser 同时保留全部配对比值、控制/候选时间、raw pair GM、每pair组GM以及全部超10%延迟标记。公开 N40 的 raw 结果仍保留并单列；public5 门槛明确排除 N40。门槛与 RUNBOOK / generator 匹配：public5≥.99，未改组≥.99，目标组≥1.20，全新24≥1.05；任何 case 六对全部延迟>10%则拒绝。冷启动与动态门禁单独验收，不混 wall/event。

新主估计器必须连同 raw GM 与 AB/BA 顺序效应一起解释；它不能抹去 R3 的已拒绝结论，也不能通过未改短路径的中位数掩盖不利原始观察。后续须逐 case 处置任何回退，并完成真正的 official18+6、static/dynamic/offset/stream、新路径数值、冷首调用与同址更新门禁后才由 root 决策。没有硬件上限、隐藏得分或获奖概率结论。

逐项证据哈希见同名 JSON。本轮独立审查未改 tools/source/validation/freeze，未运行 GPU。
