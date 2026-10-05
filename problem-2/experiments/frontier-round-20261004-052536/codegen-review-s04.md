s04 新增4版 actual ELF审计通过。沿用独立 ELF64/MsgPack解析方法，完整 executable、fatbin、gfx906 payload、源码、成功 screen receipt及原日志SHA均一致；每条反汇编机器码也对回实际 `.text`。保存副本与首测 binary SHA相同，原远端EXE前后checksum由保留的exit0提取日志证明；所有本地原始证据审计前后SHA未变。未调用LLVM、GPU、远程工具或解析性能值。完整资源/机器码差异见 [codegen-review-s04.json](codegen-review-s04.json)。

- shared P32实际 LDS16640字节，即16384字节dense数组加256保留空间；VGPR46、SGPR40、637条指令、41个waitcnt。P16基准为8448字节，opcode序列与这些资源计数相同，机器码常量不同。chunk大小同时改变LDS工作集、循环及barrier频率，不能单独归因为occupancy或同步收益。
- P16 SoA实际仍用 LDS8448、VGPR46、SGPR40，但总指令657、waitcnt48，AoS为637/41。AoS的9个ds_read_b128和1个ds_write_b128，变为16个ds_read2_b32、2个ds_read2st64_b32与2个ds_write2st64_b32；guard的2个ds_or和8个静态barrier保留。它检验布局变化的整体响应，并非只改变bank冲突的消融。P32/SoA各5个保留原路径都与control机器码逐字节相同。
- Rows16自身所有solution kernel的 `.max_flat_workgroup_size` 确为256，host source却launch32×16=512线程。相对control仍各只改变row mapping一条shift3→4，其余机器字节/资源完全相同。s04成功记录和主代理报告支持当前DTK/runtime下完整gate通过且无API错误；这不证明512线程适用于其它编译器、driver或数据。主代理已按性能拒绝该版，本审计不读取延迟，也不把退化归因于metadata限制。
- ntC实际恰有两条 `global_store_dwordx4` 添加 `glc slc`，其余所有机器码和资源字段相同；第二次store仍受valid1的exec mask保护。能确认当前gfx906 binary发出了policy hint，不能声称每lane都执行两次store，或证明cache绕过比例、HBM写量及收益。

全部新实际kernel的private segment、SGPR spill、VGPR spill原始metadata均为0。以上是编译事实，静态计数包含所有分支/循环体一次，不是动态执行次数或occupancy测量。

独立 [vector4_dynamicLDS8k.hip](candidates/vector4_dynamicLDS8k.hip) 诊断已准备：唯一改动是small aligned vector4 launch的动态shared参数0→8448；kernel源码、guard、tile、grid/block和算式完全不变。它只请求与full shared P16实际总LDS相同的运行时预留，并不复制静态编译LDS、guard reduction、读写或barrier。实际kernel ISA同一性及运行时预留影响仍待计时binary提取/验证；不会作为默认候选，也不能由固定LDS metadata推断动态预留量或occupancy。
