s03 的8个实际 `precision_bench` 可作为静态代码证据。独立审计直接解析保存的完整 ELF、`.hip_fatbin`、两个 gfx906 payload 和原始 MsgPack metadata，并把反汇编的每条机器码逐字节对回 `.text`；结果与 resource-summary 一致。每版源码 SHA、实际 executable SHA、两份成功的 public6/tuning16 precision50 receipt 和对应原始日志 SHA 均匹配。原始 binary/source/build 的末尾 checksum 在 exit0 extraction log 中通过，保存副本也与首测 binary SHA 一致。本地没有原远端 build EXE，因此原 EXE 的前后检查引用保留日志，副本、raw bundle、code object 和 CMake snapshot 则已独立本地复核。此次没有解析延迟、读 holdout、执行 GPU、调用 LLVM 或改动原证据。完整逐 kernel 数值、SHA 和指令差异在 [codegen-review-s03.json](codegen-review-s03.json)。

实际资源及指令变化如下，所有数量均为静态值：

- control 的 vector4 / dual4 / cooperative Regs8 / Regs2 分别使用 VGPR 33/31/26/34、SGPR 22/20/44/26，LDS均0。对应 global_load_dwordx4 为7/3/0/2；其中可能包含 CSR 读取，不能当作 B 读量。
- shared P8：VGPR38、SGPR40、LDS4352字节、600条指令、global_load_dwordx4 8条、waitcnt40条。shared P16：VGPR46、SGPR40、LDS8448字节、637条指令、global_load_dwordx4 10条、waitcnt41条。两版各有8个静态 s_barrier、2个 ds_or_b32；dense LDS读写实际使用 ds_read_b128/ds_write_b128。
- shared 的源码 dense 数组为4096/8192字节，但实际 LDS各多256字节。guard reduction 的 ds_write_b32 / ds_or_b32 / ds_read_b32 直接出现在 offset4096/8192，证实 dense 数组之外有 `__syncthreads_or` 的 reduction 存储和同步机器码。256是总保留空间差值，不能称256字节全被 flag 访问，也不能据此量化 barrier 耗时。
- numeric stage P4/P8：均 VGPR33、SGPR54、866条指令、waitcnt45条、s_barrier3条；LDS4144/8256字节，恰等于 dense + lengths + weights 源数组总和。两版 opcode 序列完全相同，但机器码常量不同。不能把相同静态计数解释为相同执行次数；循环步长和动态分支仍不同。
- fullcols_wide 新增 full kernel：VGPR29、SGPR16、LDS0、111条指令、global_load_dwordx4 2条、waitcnt7条；control dual4 是31/20、173条、3条、10条。这支持“新增完整列路径更精简”的编译事实，尚不能单独证明速度来源。
- 全部实际 kernel 的 private segment、VGPR spill、SGPR spill 三个原始 ELF 字段均明确为0。本批所有 max_flat_workgroup_size 都是256、wavefront_size64；这些编译字段不能替代实测 residency/occupancy。

未改路径的机器码也已核对。shared P8/P16 的 saved vector4（仅符号改名）、dual4、cooperative、Regs2及 baseline helper 均与 control 去 PC 后的 opcode 和机器字节完全相同。numeric P4/P8 的 vector4、dual4、Regs2及 baseline helper 同样相同；原 cooperative 被新的 stage kernel 取代。fullcols_wide 的所有5个原 kernel 均逐机器码相同，只额外增加 full kernel。

Rows4/Rows2 的四个 solution kernel 各只有一条 `s_lshl_b64` 的 row-mapping立即数从3变成2/1，opcode序列和所有其余机器字节相同；baseline helper完全相同，资源 metadata也一致。这比“静态指令数量相同”更强，支持 Rows 是纯 CTA几何响应实验；host row-grid/block仍随常量一起改变。它不证明调度、缓存或动态 occupancy为何改变。Rows16自身不在本批 ELF中；主代理报告 s04完整 gate已通过且无API错误，不能由旧 kernel 的256 metadata判定 Rows16非法，仍应查看它自身 metadata。

新增 shared P32 相对 P16只改 SparseChunk16→32；新增 P16 SoA只改 dense LDS声明及配套写入/读取。独立源码审查未见地址、tails、block一致guard或原p顺序问题：两次 `__syncthreads_or` 完成完整有序ci检查；producer写有效项，consumer只读有效项，invalid M/N lanes仍经过所有barrier；各行继续使用自己的权重，按 offset递增、q递增累加。两者仍待自身实际 ELF审计。

AoS地址是 `16*(q*32+lane)+4*component`，P16 SoA是 `4*(component*16*32+q*32+lane)`。在明确假设32bank×4byte模型时，固定component分别映射为 `(4*lane+component)%32` 与 `lane%32`。这只证明地址模式变化；ds指令宽度、wave执行阶段及同址广播仍影响访问，不能直接声称冲突倍数降低，或把性能归因为LDS bank/cache/HBM/occupancy。此次静态审计不作 winner 或晋升判断。
