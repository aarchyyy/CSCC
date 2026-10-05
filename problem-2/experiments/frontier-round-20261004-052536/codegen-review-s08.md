# S08 实际 ELF 与已知诊断数据审计

PASS：本地独立解析 control、numeric-P8、dynamic-LDS 和 wavepair 四个完整实际 `precision_bench.actual` ELF。完整 EXE/source SHA 与本次 s08 public6/tuning16 成功 receipts、exit0 和 raw-log SHA 均对应。前三版使用此前保存的实际副本，与 fresh s08 binary SHA 精确一致；wavepair 为新取回实际副本，未把四版都称作 s08 新提取。`.hip_fatbin`、两个 gfx906 bundle payload/code objects、实际 CMake/flags/link/build snapshots、MsgPack metadata 与每条 disassembled instruction words 对实际 `.text` 的核验均通过。所有输入、候选和旧证据未变；远端原 EXE 前后 hash 依保留 exit0 extraction log，本次未访问远端。

wavepair 来源源码 SHA `78667e5319d77cda681fbae1a0c97abf7770d8ec1e734ef6ba1678a240ee945d`，实际 EXE SHA `ba4ceaa5107b304cd196ef91e909ce35f73e851ab7f9d98f17053da21a3deef1`。移除新 device helpers/kernel 和新增 host dispatch 后，源码完整恢复 control；新 helper 的 fallback body 与旧 vector4 body 逐字相同。实际 ELF 中原有五个 control kernel 的机器字和资源字段全部保持相同。

新增 wavepair kernel 的真实资源是 **VGPR46 / SGPR44 / fixed LDS0 / private0 / spills0 / max-flat256 / wave64**，897 条静态指令、61 个静态 waitcnt、22 个 `ds_bpermute_b32`、27 个 `global_load_dwordx4`，无 `s_barrier`。这与旧独立 vector4 的 VGPR33/SGPR22、170 条指令、11 waitcnt 不同。原独立 kernel 保留同码，不能证明新大 kernel 中的内联 fallback 与旧独立 kernel 同码、同延迟。上述次数均为静态计数，不能推断 runtime shuffle 次数、cache、HBM 流量、bank conflict 或实际 occupancy。

dispatch 限制 N128/256、完整128列 tile 和 B/C 对齐；Rows8/Group32 在 physical wave64 中配成两行，wave32 编译在任何 width64 collective 前走旧 fallback。末尾不完整 pair、短行/不等长度的 guard 对该 wave 一致。四 CI 前缀只用于早拒绝，余下整个有序 CI 每次调用都检查；匹配成功后 lower32 producer 加载原 B float4，将原 float bits broadcast 给 upper32，每行仍用自己的权重和原 p0/p1/p2/p3 累加次序。无 CTA shared memory/barrier 或持久结构缓存。完整 CI 检测、votes、shuffle、producer-only loads 及 VGPR/SGPR 一起改变，不能只用 LDS0 解释性能。

numeric-P8 的实际 kernel 为 VGPR33/SGPR54、LDS8256、866 静态指令、45 waitcnt、3 barrier、3 `ds_bpermute_b32`；源码/实际 EXE 对本轮 receipts 重新锚定。dynamic-LDS 使用同一此前 byte-identical 的 control code objects；相同 binary SHA 的本轮诊断再次近持平，仅增强该有限观察，不能绝对排除 shared 版本的 LDS 相关代价。

`barrier-diagnostics-audit.json` 独立读取四份真实 NSPS bin，共277520字节。header/实际文件长度、全文件及各组成 SHA、rp/ci 长度与边界、全部权重/B finite、row stats、double reference spots 均通过。mixed 两份 M145/K43、nnz591，行度循环0/1/2/3/5/7/11、21空行、最大11；empty 两份 nnz0、145空行。对同 pattern 的 N259/513，rp/ci/weights **逐字节相同**，B 的43个 K 行各自前259列 **逐字节相同**；不能用不同 row-major stride 的整个 flat-prefix 代替逐行检查。所有 CSR 度小于1024，无法进入 numeric-long staging；这些是已知 exposed diagnostics，非 holdout，无 GPU 或计时验证。

N259/513 改变输出元素数、column tiles/grid 和 B row stride，诊断 pair 不能单独隔离 initial CTA barrier 耗时。generator 对 mixed 使用独立 column/weight RNG，对 empty 的 generic uniform 实际走主 seed，因 degree0 无 CI/weight items，记录的两项派生 seed 在空 CSR 中没有有效作用。数学 logical/ideal-distinct-row bytes 均不代表 measured HBM 流量。

本审计只覆盖 screen 与静态/数据真实性；原始计时和 partial216/deep312 的完整不利值保留于 `independent-screen-s08.json/.md`，不能作为晋升或留出调参依据。全过程无 GPU、remote 或 holdout 访问。

实际 ELF JSON SHA256：`39b510cfc284eca26968f10e3ecc96449a94d5d8852df836aab50a7836ffbdca`。诊断数据 JSON SHA256：`ca92912da098919be649899655f920ee45c09f120d1252f6b9fd0de074d4b280`。
