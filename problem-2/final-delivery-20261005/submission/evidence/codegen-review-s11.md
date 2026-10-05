# S11 shortfast 实际 ELF 独立审计

PASS：直接解析 control、numeric-P8、emptyfast 和 shortfast 四个完整实际 `precision_bench.actual`。四版 actual source/executable SHA 均与 fresh s11 public6/tuning16/barrier4 成功 receipts、exit0 和 raw-log SHA 精确一致。前三版为此前保存的同 binary 副本，shortfast 为 s11 新实际提取；明确没有把四版都称作本轮新提取。实际 host `.hip_fatbin`、两个 gfx906 payload/code objects、实际 CMake/flags/link/build、MsgPack kernel metadata、每条反汇编机器字对 ELF `.text` 均通过，未编译源码。保存副本本地重哈希，远端原 EXE 提取前后仅引用保留 exit0 extraction log。

shortfast source SHA `9029ad106390e253887aac1dd1c2ea5b009f6d3a33983e78df267a8eca643d60`，实际 EXE SHA `99f04c40f6f728691129a2ffaf322117e80f6dd9f1e8d167e4eb3819c1b0c63c`。去掉新增的短 CTA guard 后，源码精确恢复 numeric-P8；其它四个 retained kernels 的机器字和资源字段全部原样保持。

fresh bookend 差 `rp[min(first_row+Rows,M)]-rp[first_row] < 1024` 是该 CTA 总 nnz。合法单调 CSR 使各行度非负且不大于总和，故任何合法行均不可能达到原 stage 的1024门槛。分支对全 CTA 一致，合法行使用原 normal helper 的权重/CI 顺序和 fp32 累加，随后按原 M/N output guard 写出并返回；无持久结构缓存。host grid 和合法 CSR 的 INT_MAX/bounds 保证 bookend索引及非负差安全；guard不通过则进入原长度检测和原 staging。

实际 shortfast numeric kernel 为 **VGPR34/SGPR58、fixed LDS8256、private0/spills0、max-flat256/wave64、1249 静态指令、61 waitcnt、3 barrier sites、5 ds_bpermute**。原 numeric-P8 是33/54、LDS8256、866指令、45wait、3barrier、3bpermute。原 read2_b64 2、read_b32 9、write_b32 10 全部仍在。short branch 增添正常行路径与检测，编译器代码/寄存器也改变；全 kernel 固定 LDS 与三个 barrier sites 都保留。仅早返回路径绕过 lengths 初始化/首barrier，不能称作整个 SMEM消除、推断执行1249指令或证明实际 occupancy/cache/HBM 原因。

emptyfast 的同一实际 EXE/SHA 也重新锚定 s11 receipts：33/58、LDS8256、1025指令、46wait、3barrier，源码仍只全空 bookend guard。新报告保留 cached副本来源与各 label receipts，而非只比相同 source或汇总。

完整 S11 raw 主面板、四个 known诊断及全部不利值见 `independent-screen-s11.json/.md`。shortfast 的 long-row收益与 mixed513 风险应分别保留，不能把诊断称为留出或混入主指标；一轮screen不足以晋升或决定机制。所有原输入、候选及旧证据前后 hash 未变；无 GPU、remote 或 holdout访问。

JSON SHA256：`937f59d4d99a0faae2e8417f8965fe33680d8ec898d079bc6f6f775971da985e`。
