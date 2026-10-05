# S09 fresh selector 实际 ELF 审计

PASS：本地直接读取 control、numeric-P8、numeric-P8-fresh 的完整实际 `precision_bench.actual`，解析 host `.hip_fatbin` 和两个 gfx906 bundle payload，核验保存 code objects、实际 CMake/flags/link/build 与 source/executable SHA；每条 disassembled machine word 对实际 `.text` 匹配，所有资源从实际 MsgPack notes 独立解码。三个实际副本分别精确匹配 fresh s09 public6/tuning16/barrier4 成功 receipts、exit 和 raw-log SHA。control/P8 使用此前保存的同 binary 副本，fresh 为本次新提取，未把三个都称为本轮新提取。保存副本在本地重哈希；远端原 EXE 提取前后的证据来自保留 exit0 extraction log，本审计未访问远端。

fresh source SHA `59cba00f5db3942dd3307978d7f6238ce493f071106c138bedcb6582af308aa5`，actual EXE SHA `7e8c569e4955297a2fffb3fceb6cdcb2222871bb2ddd8c54811d980d5a9e469b`。源码差异精确限于 selector 直接读取本次 rp，以及移除 shared lengths 初始化和首个 barrier。CTA first_row 在所有 lanes 相同，M 尾部行贡献0并避免越界 rp 访问，原 earliest-max/second-max、1024与四倍阈值保持。raw staging loads、剩余 barriers、guards 和原 p 累加次序保持；无持久结构缓存。其它四个实际 retained kernels 的机器字与资源字段全部与原 numeric-P8 相同。

实际改变是 **32B 行长度 SMEM 移除**，并非整个 staging SMEM 消除：

- 原 numeric-P8：VGPR33/SGPR54、fixed LDS8256、866 静态指令、45 waitcnt、3个 `s_barrier`；`ds_read2_b64`2、`ds_read_b32`9、`ds_write_b32`10、`ds_bpermute_b32`3。
- fresh：VGPR33/SGPR52、fixed LDS8224、953 静态指令、58 waitcnt、2个 `s_barrier`；`ds_read2_b64`0、`ds_read_b32`9、`ds_write_b32`9、`ds_bpermute_b32`3。
- 两版都为 wave64/max-flat256，private segment 和两类 spills 均0。dense8192+weights32 的 staging LDS8224 仍在。

原首个 barrier 位于 actual numeric kernel PC `0x28D0`、静态 instruction index38，紧随初始化写入/wait，之后立即读取 LDS 行长度。fresh 该首部 barrier/length loads 消失；剩余两个 staging barrier 位于 `0x3370`/`0x36D8`（index595/746），原对应 loop sites 为 `0x3210`/`0x3578`（index508/659）。完整近邻机器字保留在 JSON。PC/index 是静态布局，不能当作执行次数。

直接 rp 读取替代 shared length 读取，同时改变输入访问方式、编译器指令、wait 和寄存器分配。实际二进制支持“移除了初始 length SMEM/barrier”这一实现判断，不能据此证明减少了 runtime wait、rp 流量、occupancy 代价或解释任何回退。静态953/58也不是每次动态执行953条或58次等待。

完整原始 screen 和 exposed barrier-diagnostic 结果见 `independent-screen-s09.json/.md`。非 staging 的全部不利值均必须保留，不能只选 long-row 收益。该轮为50-iter screen及已知诊断，不替代冻结的配对资格与独立留出，也不能由一轮回退推断唯一机制。所有输入/候选/旧证据前后 hash 未变；无 GPU、remote 或 holdout 访问。

实际 ELF JSON SHA256：`d611757b631989ab880cfff623b5f47b02d68d7e3cb7cdc1d3db3c520d6c0cfe`。
