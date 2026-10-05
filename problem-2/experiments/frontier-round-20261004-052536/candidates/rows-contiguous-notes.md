# 连续行 CTA 行数：单参数候选

两候选只复制 `current_control.hip`，将第15行 `constexpr int Rows = 8;` 分别改为4、2；反向替换该行后与control逐字一致。Group、列tile、CSR展开、每输出p累加顺序、dimension/alignment guards和stream均不变。真实一行diff分别为 `rows4_contiguous.diff` 与 `rows2_contiguous.diff`；来源/候选SHA见 `rows-contiguous-manifest.json`。未编译或运行，尚无GPU正确性/性能结论。

Rows由全部四个kernel共用，不是仅vector4实验。四个row表达式均为`blockIdx.x*Rows+threadIdx.y`，四条launch的grid.x为`ceil(M/Rows)`且block为`(32,Rows)`，所以每有效行仍完整、连续且唯一覆盖，列方向完全未动。Rows4为128线程/两个wave64，Rows2为64线程/一个wave64。R8/R4/R2均为偶数，每个物理wave内两条相邻32-lane行组的组合也保持不变；主要改变CTA的wave聚合、数量、驻留/调度和跨CTA缓存历史。

未发现隐式8行依赖：没有LDS、按Rows分配的跨行数组或block barrier。`Regs==8`、`acc[Regs]`、`Group*8`及宽kernel名称中的8描述列寄存器/tile；原样保留。coop的width32 shuffle组仍完整，每行所有32lane（包括输出尾列）参与广播；M尾行begin=end=0，不访问rp、不执行广播loop，输出仅valid_row写入。静态阅读未发现新增越界、竞争、shuffle参与或流风险；另一次独立只读审查结论相同。

可以检验的机制：更小且仍连续的行CTA是否改善少数长行集中在少量CTA的调度响应，同时避免全局跨步把相隔128行装入同wave。51条连续热行、N256的两列tile大约对应R8/R4/R2的14/26/52个含热行CTA，但总有效输出和每行CSR工作量保持不变；这不是关键路径6倍、occupancy或HBM改善承诺，617项的单行依赖链没有缩短。

风险：CTA数量增加可能增加调度成本；同CTA行数减少可能削弱共享列的cache局部性，block应优先观察；N40、小M和empty CSR可能只有额外调度负担；改变Rows同样作用于N512 dual4、两条scalar fallback及M尾行，不能只测longtail。逻辑每行CSR工作量不变，实际cache transaction/ISA资源会不会变化需实际binary与DCU响应确认。

验证应保持control SHA/flags/data一致，先完整correctness/finite/guards/dirtyC/offset/非默认流/数值取消溢出门禁，再分别比较全部public6、动态含首次更新call+wait及结构/随机/尾部回归。若进入最终选择，再冻结guard/源码并做配对多轮与新holdout；不按数据名选择R，不从静态审查直接组合或晋升。
