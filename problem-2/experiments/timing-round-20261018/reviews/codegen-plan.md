# a2f226 实际计时 ELF 的代码生成审查入口

2026-10-18。本文件和 `diagnostic/extract_codegen.py` 只作本地准备；本次未连接远端、未编译 HIP、未提取 a2f226 的实际 ISA，因而没有本轮寄存器资源或性能结论。正式 d429、旧冻结轮次和交付包未改。

## 来源与身份

- control d429：`d429c2634b07251ef19c70bd63a21531747ac7d10024f625937c112065b77acc`。
- candidate a2f226：`a2f226d77021663a298d236d27b62daa9d34a225da2ec2258dbf76093b46343d`。
- 本地 diff 仅修改 `csr_wave64_scalar_dual4` 的 CSR 元数据循环：携带当前 weight/base，提前读一项 next weight/base，维持逐 p 的八个 FP32 累加器次序。没有预取多组 B，也没有新增 LDS、barrier、归约、kernel 或 host 分派。
- 实际受影响的是原分派中的 B/C 16B 对齐、`N >= 512 && N % 4 == 0` 路径。N40/N127、N256、中宽 N260..508 及非对齐 fallback 都未改。空行、degree=1 和 p 尾部另有收尾逻辑，必须在实卡正确性门禁验证。

复用的成功流程在 `wide-dispatch-round-20261012/tools/inspect_qualification.py`，成功日志为该轮 `logs/20261016T002347Z-b6c59239-matched-isa/run.log`，末尾包含 `INSPECT_PASS`。它的顺序是 **实际 CMake executable → `.hip_fatbin` → 有边界检查的 CLANG bundle 分割 → 安装的 `clang-offload-bundler` 解出 gfx906 code object → objdump/readobj**。不再把 fatbin 或原始 target payload 当作 ELF。分割器直接复用 `frontier-round-20261004-052536/tools/split_actual_bundle.py`，SHA256 `ffa8a5f99f0f07e87bdd10198b5638f75ba64ae5726b29f2a48ca141cd0096f5`。

## 可续接的最小命令

先由主流程在唯一授权账号和 Ready Pod 内持 `.p2-test.lock` 完成本轮 A/B 构建，并取得 `diagnostics/ab/build-receipt.json`。本脚本**不连 SSH、不编译、不测 GPU**；应在同一容器、同一持锁命令内调用，三个路径参数均指容器内实际文件：

```bash
python3 diagnostic/extract_codegen.py \
  --work /root/private_data/p2-workspace-20261008/experiments/timing-round-20261018/diagnostics/ab \
  --splitter /path/to/audited/split_actual_bundle.py \
  --output /root/private_data/p2-workspace-20261008/experiments/timing-round-20261018/codegen-ab-unique
```

脚本绑定本轮 A/B receipt 的 ELF、全部 bundle 文件、compile_commands 和 flags，强制 A=d429、B=a2f226，提取前后均核验。输出目录独占创建；保留 ELF 快照、原始 fatbin、bundle manifest、每个 gfx906 code object、完整 asm/notes/demangled symbols、子命令退出码及哈希、提取回执。调用者仍须在外层执行 protected-reference 前后核验，并将输出按原字节取回本地；脚本不替代这些工作。

若以后使用**正式独立 matched ELF**做最终验收，也应从该 ELF 的实际 build receipt 提取一次；A/B namespace wrapper 的代码生成证据不能冒充最终独立 executable。无需重写拆包工具，复用上述历史脚本、替换本轮 experiment/version/receipt 路径即可。

## 必查的稳态依赖链

审查目标是 symbols 中分别属于 `diag_variant_a` 与 `diag_variant_b` 的 `csr_wave64_scalar_dual4`。先找到循环回边和 basic blocks，再按一轮实际执行路径追踪；不能只比较整个函数的 opcode 总数，尤其不能把 prologue、尾迭代和互斥 valid1 分支一起计数。

1. **SGPR/SMEM 是否真实发生。** 从 kernarg 的 rp/ci/val 基址追踪到行号、p、地址和加载结果。`v_readfirstlane_b32` 本身不证明 scalarization。rp/ci/val 应进入 `s_load_dword*` 与 SALU 地址链；区分 kernarg 指针加载与循环内真正的 CSR 数据加载。若循环仍对 ci/val 用 `global_load_*`/`flat_load_*` 到 VGPR，明确记录假设未成立。FMA 的 weight 应能追溯至该 scalar load，记录有无额外 SGPR→VGPR 拷贝及原因。
2. **next load 与 current B 是否重叠。** 标记第 p 轮 current_weight/current_base 的寄存器以及 p+1 的 next_weight/next_ci。候选应先发出 next 的 SMEM，在其结果尚不必消费时，使用已就绪的 current_base 发出当前 B 的 VMEM；之后才必须兑现 next 的依赖。若 `s_waitcnt lgkmcnt(0)` 和 next 的 `s_mul*` 紧跟预取、并且早于任何 current B VMEM，则源码滚动预取没有形成所声称的 SMEM/VMEM 重叠，不能据源码说延迟被隐藏。
3. **wait 必须按数据依赖解释。** `lgkmcnt` 相关等待兑现 SMEM（本核无新 LDS），`vmcnt` 等待 B VMEM。记录所有 wait 与其消费者的位置。若 B 已先发出，随后在 current FMA 前合并等待 `vmcnt/lgkmcnt`，仍可能存在部分重叠，不能仅因出现 `lgkmcnt(0)` 就否定。相反，两类串行等待且没有独立工作，不能算流水成功。gfx906 等待计数必须按实际 ISA 解释，不跨代套用其他架构语义。
4. **B 与 FMA 保持什么。** 全 valid1 稳态每项应有两组 float4 B gather 和八次有序标量 FMA（或语义等价的乘加）；valid1=false 时只消费一组及四次。核对 B 的 VMEM 宽度没有拆成更多小 load、current/next 地址没有错配、没有额外 B 重读、FMA 的 p 顺序未改。不要要求编译器必须保持源码语句布局，而是验证地址和数据流。
5. **prologue/epilogue 与 mask。** degree0 不读 ci/val/B；degree1 恰读一次；最后一项没有 p+1 越界。`end-p>=2` 检查应避免有符号溢出。行号 readfirstlane 必须在列 mask 之前；检查 N512、N516、N768、N772 等 full/tail tile 的 EXEC/VCC 路径，防止只审一个全宽 basic block。正确性仍以真实 gate 为准。

## 资源与取舍标准

逐一记录 control/candidate **实际目标 kernel** notes 的 `.sgpr_count`、`.vgpr_count`、`.sgpr_spill_count`、`.vgpr_spill_count`、`.private_segment_fixed_size`、`.group_segment_fixed_size`、`.wavefront_size`、`.max_flat_workgroup_size`，以及 exact code-object/ELF/flags SHA。不要引用其他 kernel 或旧构建的资源冒充本轮。

- 对这个纯元数据调度候选，预期 group/private fixed size 均为 0，spill count 均为 0，wave64、workgroup 上限256。新增 scratch/private/spill 或 LDS/barrier 都是实质性成本，需要暂停“低成本预取”的结论并定位。
- SGPR 增加可能来自同时存活的 current/next；VGPR 增加可能来自地址、B 或编译调度。不能设一个随意的绝对寄存器数作为性能门槛。应对比资源分配粒度、目标卡的每 SIMD/CU 资源与 block64×4 的约束，给出理论 residency 的限制项；若缺少确切硬件资源资料，标为未知，不造 occupancy 数字。
- 即使静态上限相同，也不证明动态 occupancy、缓存命中或瓶颈不变。即使成功交叠了 SMEM/VMEM，也不证明加速。最终保留需同环境、同 source/flags/ELF 身份、完整数值门禁、公有 N512 两例及新的 N512/516/768/772 分布与长短行留出、多轮配对证据；短行 prologue/epilogue 额外成本与不受影响路径的噪声均保留。

历史参考：Oct16 的 d429 实际 matched ELF notes 曾记录该 kernel SGPR24、VGPR22、private0、LDS0、spill0。这只是历史对照，不是本轮 A/B 的当前值。新 LLVM/flags/namespace、寄存器调度都可能改变它。

## 当前完成边界

已完成：源码 diff、影响范围核对、成功拆包链复用、无远程副作用的本地脚本和审查清单。未完成：a2f226 的 DTK 编译、实际 ELF/ISA/资源提取、实卡数值检查、计时、最终可提交收益验证。没有据此晋级或改分。
