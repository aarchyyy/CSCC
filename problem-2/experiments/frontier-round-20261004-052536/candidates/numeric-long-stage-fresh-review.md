本候选用于一个 raw-stage 消融：移除长度初始化的首个 CTA barrier，检查是否降低非 staging 的 wide fallback 成本。它尚未实卡构建、验证或计时，不能认作 qualified，也未改变正式 baseline 或 wavepair 源码。

`numeric_long_stage_p8_fresh.hip` SHA `59cba00f5db3942dd3307978d7f6238ce493f071106c138bedcb6582af308aa5`，起点 `numeric_long_stage_p8.hip` SHA `dad2f2ced0c0be8cb19e7cd569dd7237e245602e547137a01cfe05c75115fe90`，diff SHA `7c3d560604d94ebda8b320128be786ab02fd5f5ca18b79065d10fec009e7d9b4`。

真实改动仅有三处：select helper 改读当次 `rp` 中 CTA first_row 开始的八行长度；无效 M 尾行取0；移除 `shared lengths[8]`、lane0 的写入和初始 `__syncthreads()`。所有 lanes 使用同一 first_row，因此在本次调用期间 rp 不变的条件下，每个 wave/lane 独立计算出的 maximum、second、owner 和 stage 都一致。first maximum 的 tie 行为与 int64 的 `maximum>=4*second` 原样保留。

恢复这三处后源码与起点逐字节相同。`raw dense[8][8][32]`、weights、两次循环内 barrier、normal 行数学、owner 的原 p/FMA 顺序、输入/输出地址、host dispatch 和 caller stream 全部保持原样。源声明 LDS 从8256变8224字节，减少32字节长度数组；其余约8KiB staging LDS仍然存在，实际分配粒度和资源变化需看 DTK metadata。不能把源码少32字节等同于 occupancy 提升。

CPU 检查由 `tools/selftests/numeric_fresh_model.py` 从两份实际源文件提取 helper，在 host C++ 下以 ASan/UBSan 构建执行，没有 HIP kernel 或 GPU。命令：`python3 tools/selftests/numeric_fresh_model.py --name numeric-fresh-cpu-proof-20261004-01`。已存在输出目录拒绝覆盖，复测用新 name。evidence SHA `223528cccb75e3753e31d047bc2f1f8894640f597bb139f1faa1027d2a9ddc5a`。10,000 个固定 seed `0x46524553485f5038` 随机输入产生55,537次 CTA 检查，包括4,802次选择、8,920次部分尾块和28,475次全空/无效块；四个独立 wave 调用的 stage/owner 都与原 helper 和独立排序 top2 oracle 一致。用精确 M+1 容量的 rp 验证尾行访问；并列最大、1023/1024阈值、4倍关系临界、INT_MAX 单行、双近 INT_MAX/2 tie、1.7e9/425000000±1、非零 rp 起始偏移均通过，sanitizer 未报错。源码 SHA、原始 command/log/exit 也已复核。

同步前提必须明确：此处不提供“并发写输入时的 CTA 原子快照”。若另一个 stream 在同一 kernel 期间把唯一长行1024改为1023，一个 wave 可能得到 stage=true 并进入 loop barrier，另一个得到 false 并 return，形成非一致 barrier 参与。原 shared-length 版本通过初始 barrier 把同一组已采集长度交给 CTA；新版本移除该共同采集点。评测的上传与 kernel 使用同 stream 顺序，且输入在该调用期间不可并发修改，所以此反例不属于现有支持契约；若外部要求并发输入更新，这个消融不能采用。跨调用、同地址但内容更新仍重新读 rp，没有 cache 或历史状态。

计时前固定假设是：no-stage 的 wide scalar fallback 可能省去初始 barrier；DTK 可能把直接读取/循环转成 uniform scalar work，但不预判它会如此，也不预判加速。新增直接 rp 读取或 top2 寄存器活跃范围可能抵消收益；fixed LDS 仍保留；stage owner 仍等待 normal 邻行和两个循环 barrier。需先在同 flags、四架构构建中记录实际初始 barrier 是否消失、LDS/SGPR/VGPR/scratch，再跑原正确性门禁，不能以 CPU helper 一致性替代实卡。

建议用同 cohort 的 current_control、原 numeric p8、fresh p8 三侧仅筛选已知数据。重点观察受影响的 N>256 scalar fallback 中短行/空行/部分尾块/并列长行和 isolated ft11；aligned 且 N 为4倍数的常规 benchmark 仍走原 dual4，其源码未改。fresh 若损害既有 isolated 收益、增加异常或其它回退，就拒绝该消融。只有已知筛选与全门禁成立后，才按原冻结六对×200以及分开口径的留出协议决定资格；本检查未 GPU/remote，未读任何留出性能。
