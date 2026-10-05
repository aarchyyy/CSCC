候选已准备，可进入串行 DTK 构建和已知数据筛选；尚未取得实卡正确性或性能资格。正式 baseline/current_control 保持 `55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0`。新源码 `wavepair_exact_min64.hip` 为 `78667e5319d77cda681fbae1a0c97abf7770d8ec1e734ef6ba1678a240ee945d`，精确 diff 为 `b7d80bc7f63a140e47ce6e5f3cd62bdb4f6a0f94cf8cf228ec101349f0dc1c06`。

实质改动是 N128/N256 的 aligned vector4 路径加入两行复用：`Group=32, Rows=8` 的线性线程编号将 y0/1、y2/3、y4/5、y6/7 分别放入一个 wave64。每次调用先读取当前两行 rp，只有两行有效、长度相等且至少64才比较 CI。四项前缀只能拒绝；随后覆盖 p4 至末项的完整 ordered CI。重复列、未排序列均可共享，但“列多重集合相同”不能替代逐位置相同。两行 val 不要求相同，输出始终使用各自行的 val。

仅偶数半行加载原始 float4 B；四次标量 width64 shuffle 将对应列的位模式送给奇数半行。共享分支保留原 p4 预取和每个分量 p0/p1/p2/p3 累加顺序，尾项顺序不变。没有 LDS、CTA barrier、部分和、预乘积缓存或持久状态。`warpSize!=64` 在任何 width64 操作前统一回退到精确复制的原 vector4 体；不完整尾行对、短行、长度不同、CI 不同亦回退。

已读取实际 DTK 头文件记录 `logs/dtk-wave-header-read-1418.log`（SHA `d18e53e613873c955342ee8927361c5380c5d84ca3732d353f70171930724986`）。其 `amd_warp_functions.h` SHA `c181b96b9c016486c5bdc3b8161ac22cea677601a2d14f253c3eb06fb68b0418` 定义 `warpSize=__AMDGCN_WAVEFRONT_SIZE`、`__all -> __ockl_wfall_i32`、`__shfl` 的源索引和 float 位桥接。width64 的 src=threadIdx.x（0..31）引用当前 wave 的下半行。这里只用老版 scalar shuffle/vote API。[HIP 6.1 官方语言文档](https://rocm.docs.amd.com/projects/HIP/en/docs-6.1.0/reference/kernel_language.html) 也列出这些 API，并提醒跨架构应检查 warpSize；本候选不把所有四个目标架构默认认作 wave64。

源码守卫审查没有发现明显越界、同步或顺序缺陷：

- 每个物理 wave 内 pair、长度和匹配分支一致；不同 wave 可独立回退。有效尾行的缺失配对在任何 collective 前统一回退，其他 wave 不受影响。
- 完整 CI chunk 的64 lanes 都执行 shuffle，即使最后 chunk 的 lane 没有有效 CI；这些 lane 取0且不读取数组。最终 vote 汇总全部64 lanes。producer 分支仅负责读取 B，重聚合后所有 lanes 再执行四个 shuffle。
- N128/N256 覆盖完整128列 tile，float4 地址均16字节对齐且四列完整；即使内部 valid-j 守卫为假，该 lane 仍执行全部 shuffle，最后才抑制写入。其他 N/unaligned 分支完全保持原 host 路径。
- 有效 CSR 的 int 差值、`base+=count`、`p+3` 受 end/length 守卫保护；B/C 行偏移使用 size_t。caller stream、一次 launch 和空 M/N 行为不变。
- 删除新增 helper/kernel/host 分支后与 current_control 逐字节相同；fallback 函数体仅改函数签名，逐字节等于原 vector4。

可复现 CPU 检查命令：`python3 tools/selftests/wavepair_model.py --name wavepair-cpu-proof-20261004-01`。该目录已存在并拒绝覆盖；重放请选择新 name。现有证据 `tools/selftests/wavepair-cpu-proof-20261004-01/evidence.json` SHA `5fdd1f07d86550b409e48ac99bcf25e4ffa996562feaf4d0ce99fe464245a85f`，exit0。2304 个几何模型包含975个共享模型、192个有效尾行缺配对模型；CI 第5项/末128项、顺序交换、不同长度、独立 wave 决策和 wave32 回退反例均覆盖。8帧复用同一行对象的决策为 true/false/false/true/false/true/false/true；70个 own-val/p 顺序模型和20个 loss/overflow 顺序模型通过。另保存 wave32/64 的 host-stub syntax 命令、日志、exit 和 SHA。

这些材料仅证明源码与 Python 几何/数学模型一致。host stub 不执行真实 HIP shuffle，Python 使用分开舍入的乘加；它们不能证明 DTK 编译、GPU active mask、实际 FMA 数值、资源占用或性能。现有 frontier324/deep312/partial216 的实卡门禁仍必须独立执行，尤其 M10..15 尾对、degree64/65/129、两种 N、同地址第5/末项错误与 active loss/overflow。

性能假设仅是省去 CTA LDS/barrier 后，减半一对行的 issued B loads；这不能直接推出 HBM 流量减半，原路径可能已由 cache 复用。代价是完整 CI 扫描、每项四次 shuffle、fresh rp/branch，以及合并 kernel 的峰值 VGPR。短行 fallback 仍可能因资源或新增指令退化；同 CTA 其他波的长度/CI 不同也会减少可复用比例。需检查 actual selected ISA 的 wave64、LDS=0、scratch、VGPR 与 occupancy，不能只依据源码零 LDS 认定解决了固定罚分。

建议 s08 用同 cohort control 对已知 public6/tuning16 筛选，重点观察 ft03 短行、ft12 exact、ft14 late mismatch，以及所有 public 路径。短行或其他持续退化仍出现就拒绝默认引入，不加 caseidentity guard。仅当全部正确性与筛选成立后才冻结候选，按原六对×200及独立主/共享留出协议复测；本审查未打开任何留出性能，也没有 GPU/远程调用。
