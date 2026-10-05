# dual4_ntC — 输出写入 hint 的独立实验

从当前 `current_control.hip`（SHA `55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0`）生成。仅 `csr_dual4_p1` 的两个 C 写入改为 `__builtin_nontemporal_store`；添加的原生 `ext_vector_type(4)` typedef 局限于该 kernel。把 acc.x/y/z/w 逐字段复制到原生 vector，不增加 fp 运算；写入起点、16 字节完整向量、第二组 valid1 和所有 host guard、其他 kernel 完全保持原样。逐字逆替换两处写入后可恢复完整控制源码。

[Clang 15 官方语言扩展文档](https://releases.llvm.org/15.0.0/tools/clang/docs/LanguageExtensions.html#non-temporal-load-store-builtins) 支持整数、浮点、原生 vector 的此 builtin，并明确不保证生成非临时访问。[上游 ROCm 6.3 HIP vector header](https://github.com/ROCm/clr/blob/rocm-6.3.x/hipamd/include/hip/amd_detail/amd_hip_vector_types.h) 的 C++ float4 是 `HIP_vector_type<float,4>` 聚合包装，不能把它等同于 Clang 原生 vector。当前 DTK 实际 header 尚未在本地取得，因此使用只依赖现有 x/y/z/w 成员的桥接，不直接调用 aggregate 参数形式。

本地 Apple Clang 21 的最小编译探针拒绝 aggregate 指针形式；原生 vector 桥接编译通过，LLVM IR 是单条 `<4 x float>` store，`align 16` 且有 `!nontemporal` metadata，没有额外浮点算术。此为 host 编译器能力检查，不能代替 DTK Clang 15 / gfx906 机器码证据；没有远端构建、GPU 执行或性能测量。

已有真实控制 ISA `deep-round-20261003-103108/codegen-actual/composite_r2p4_dual4_coop/actual-gfx906-0.disassembly.txt` 中，该 kernel 的两处 C 输出是 `global_store_dwordx4`，其中第二处 `offset:512`，没有打印 cache modifier。root 构建本候选后应比对实际计时 executable 的提取链/SHA、store 宽度及 modifier/编码、VGPR/SGPR/spill、B load 与 FMA/循环顺序。若 hint 消失且有效 kernel ISA 无差异，就没有依据继续 GPU 初筛；若发生 scalar 化或资源增长，应作为混杂因素记录。不要从 hint 或单个 modifier 推断绕过 L2、减少 HBM 字节或已改善缓存。

假设是 public 两个 N512 的 B/C 各 4 MiB、每次算子不读取已有 C，改变输出 store 缓存倾向可能减少对 B 工作集的影响。C 写入量相对大量逻辑 B 读取很小，现有缓存策略与实际调度可能使该 hint 无效或变慢；收益必须用同 cohort 控制配对测得。先保留原 public18、111/56/90、frontier324、数值14 与偏移/动态语义检查。此文件不改变选择或留出规则。

B rolling prefetch 不重复新增：上轮 `dual4_rollp2` 已实测 public uniform512 约 1059.033 us，比当轮原控制慢约 5.01%，而 p1 的原始 precision 记录为 896.777 us；`dual4_csrp2` 为 982.393 us，也弱于 p1。原始结果保存在上轮 `phase2-evidence.md` 和 `logs/dual4_*phase2.log`。这些历史数据来自上一轮控制，不能作为本轮配对比值；它们足以说明无新增机制证据时不应重跑同一 rolling 方案。ntC 不改变 B 加载/预载。
