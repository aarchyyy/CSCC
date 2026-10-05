# S10 emptyfast 实际 ELF 独立审计

PASS：直接读取 control、numeric-P8 和 emptyfast 三个完整实际 `precision_bench.actual`；全 EXE/source SHA 与 fresh s10 public6/tuning16/barrier4 成功 receipts、exit0 和 raw-log SHA 精确一致。control/P8 是此前保存的同 binary 副本，emptyfast 为 s10 实际新提取。实际 host `.hip_fatbin`/两个 gfx906 bundle payload/code objects、实际 CMake/flags/link/build、MsgPack metadata 和每条反汇编机器字对 `.text` 全部核验通过。未重编译。保存副本本地重哈希；远端原 EXE 前后 hash 的证据来自保留 exit0 extraction log，此次未访问远端。

emptyfast source SHA `627f82448729a37dbc6fe020c47c33fb393a6bb96a9ca45290041a0446b02d61`，实际 EXE SHA `ab59d57017fedaaab1020ee142bdc9017a80cc223177f75e8ebf9e2c54cf38a4`。移除唯一新增 bookend guard 后，完整源码精确恢复 numeric-P8；其它四个 retained kernels 的实际机器字/资源均相同。

新增 guard 使用本次 CTA 的 `rp[first_row] == rp[min(first_row+Rows,M)]`。合法 CSR 的 rp 单调，故相等证明该 CTA 所有合法行全空；每个合法输出写正零，按 M/N tail guard 覆盖后统一返回。host grid 保证 first_row<M，bookend不超过M，无越界 rp；该 guard 没有持久结构缓存。非空 CTA 继续原 lengths 初始化、检测和 staging，原 p 算术不变。

实际 numeric kernel：**VGPR33/SGPR58、fixed LDS8256、private0/spills0、max-flat256/wave64、1025 静态指令、46 waitcnt、3 barrier sites**。原 numeric-P8 为33/54、LDS8256、866指令、45wait、3barrier。DS 指令仍为 bpermute3、read2_b64 2、read_b32 9、write_b32 10。这是全空 CTA 提前返回，**不是全 SMEM 或三个 barrier sites 的编译消除**；固定 staging 资源仍存在。源码早分支绕过 lengths 初始化/首barrier，不等于证明动态资源或 occupancy 减少。寄存器/指令/guard 的共同变化不能从静态相关性分配成运行时损益原因。

所有 gate、主面板与四个已暴露诊断的完整 raw 值及 provenance 见 `independent-screen-s10.json/.md`，与诊断主指标分开；空 CTA 收益不能遮盖 mixed 或 ft03 退化。此处仅 screen/静态审计，无最终晋升结论。所有输入、候选、旧证据前后 hash 未改；无 GPU、remote、holdout 访问。

JSON SHA256：`ec0cc2903e09e24ffffef6156f854b365d84a438b9ab409bccb7d74ae5f83b51`。
