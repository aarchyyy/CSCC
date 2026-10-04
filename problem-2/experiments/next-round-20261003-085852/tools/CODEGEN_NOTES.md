# 静态编译证据

`bash tools/codegen.sh VERSION` 在相应版本已建立后执行，仅编译和检查代码对象，不执行GPU任务。输出到不可覆盖的 `codegen/VERSION/`；命令、退出码、源码/产物SHA、编译器版本、原始assembly、ELF notes、disassembly和JSON摘要均保留。`--genco` 与 `--genco -S` 分别导出单一gfx906代码对象及编译器assembly；前端使用实际Release相关flags，未启用fast-math。它用于资源对照，性能证据仍来自已记录的CMake构建。

`resource-summary.json` 的 kernel元数据报告编译器的 `vgpr_count`、`sgpr_count`、`private_segment_fixed_size` 和存在时的 `vgpr_spill_count` / `sgpr_spill_count`。同时保存 `.amdhsa_kernel` directives以及资源注释。缺失的spill字段应记为无法获取，不视为0；寄存器数本身不证明动态occupancy或带宽瓶颈。完整ISA可用于查看loads与waitcnt位置，不能只凭源码预载顺序判定实际调度。

参考：[HIP 6.1.2文档](https://rocm.docs.amd.com/_/downloads/HIP/en/docs-6.1.2/pdf/)记录 `hipcc --genco --offload-arch=...` 用法；[AMDGPU后端元数据说明](https://rocm.docs.amd.com/projects/llvm-project/en/docs-6.3.2/LLVM/llvm/html/AMDGPUUsage.html)定义寄存器数、固定private空间及spill计数。实际DTK编译器与工具输出优先。

首次DTK编译证明 `--genco` 产物不能直接交给llvm-objdump（原失败和exit保存在 `codegen/p4_control/` 及根日志）。改用 `codegen_v2.sh`：先尝试现有clang-offload-bundler解包gfx906，再检查ELF；附加检查工具缺失/不兼容仅记录限制，不阻塞候选GPU筛选。旧证据保留不覆盖。若assembly元数据也不可读，应明确写“未获取”，不能据此声明无spill。

[Clang Offload Bundler说明](https://clang.llvm.org/docs/ClangOffloadBundler.html)记录binary/text bundle及 `-list/-unbundle/-inputs/-outputs` 接口；DTK实际工具行为以本轮日志为准。
