# 2026-10-11 设计探针审查

## 范围与证据状态

`validation/design_probes.hip` 是独立诊断程序，不是待提交 kernel。它链接冻结的 control `solution_template.hip`（SHA256 `55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0`），以重命名 main 的只读 include 方式复用官方 `test_spmm.hip` 的文件加载器和 double CPU reference。没有修改正式源码、evaluator、header、run_all、公开 `.bin` 或执行官方数据生成器。

已读 `problem-2/AGENTS.md` 和 `migration/20261008/RUNBOOK.md`。两者提到的 `migration/20261008/HANDOFF.md` 当前缺失；保留已存在的边界。唯一远程路线是 `scnet-new` / `dcu-run-new`，本子任务不调用远程工具。

本地已用 clang++ C++17 和临时 HIP CPU stub 完成语法检查。16 个小输入变体的逐线程 CPU 模拟通过：N=4/40/128/132/256/260/512/516，M=11 包含不完整最后 CTA、空行、p4 余数；每个形状都检查原分布及精确 nnz 均匀化分布，GPU kernel 的 C++ 逻辑与独立 CPU 位摘要逐元素一致。此检查不验证 HIP 编译、wave 行为、真实 GPU 性能或真实寄存器/访存 ISA；这些必须由 root 在通过当前环境 allocation smoke 与正式 18/18 后补齐。

## 相比旧 mem-mechanism 探针实际补了什么

旧 `20261004-mem-mechanism/hwprobe.hip` 已有空 kernel 和 gather/floor；`hwprobe2.hip` 已有合成长尾/均匀分布；`hwprobe3.hip` 已有访问序列与 unroll 扫描。因此用户建议不是完全未尝试过的新问题，但旧实现不足以支持其定量推断。

旧 README §9 自己承认：

- floor 省略 `val[]` 且没有控制正式 FMA/p4 结构，部分 case 比 `ns_spmm` 更慢，不能当严格下界。
- 合成长尾 `per=min(per,K)` 截断非零，实际 261940 而预期 524288，不能比较同 nnz 长尾与均匀。
- `k_floor_dual4` 把第二块固定为 `+128`，其 CT=128 网格扫描无效。
- old roof/floor 绝对数字来自单次会话，未做本轮配对重复；逻辑 B 吞吐不是外部显存吞吐。

本轮保持 metadata loads 与正式 vector geometry，并直接读取真实 `.bin` 计算实际 nnz。所有结果保留原始 ABBA/BAAB 批次，不从旧估计数字推导新卡的缓存容量、带宽或 launch 地板。旧 README 里“宽 fallback 是死代码”等说法只覆盖六个公开 aligned static cases，不能推广到整个接口或留出集。

## 三个探针

### 1. Gather XOR（诊断，不是 SpMM）

小 aligned `N<=256` 使用与 control 相同的 Group32、Rows8、tile128、float4、p4 元数据/B 预读；宽 aligned使用同 Group/Rows、tile256、两 float4、p1。`ci`、`val` 和所有实际 B 值进入输出的位 XOR 摘要。每个输出元素都有 store，CPU 对整个输出逐元素校验，防止负载被优化成无输出工作。

只支持 `N%4==0` 的 aligned vector 路径；B/C 由 hipMalloc 分配。N 不是 4 倍数时明确输出 `PROBE_SKIP`，不会拿错误几何作比较。这里不写 scalar/coop 镜像，避免为未经证据证明有必要的诊断增加路径。

XOR 会改变依赖链、指令配比、寄存器分配，也允许编译器把 metadata 位 XOR 在分量间合并。因此“同样的逻辑地址及 load operands”不等于“相同机器指令”。编译后应对照 actual ISA 的 global/flat load、waitcnt、VGPR/SGPR、spill；验证没有 FMA 且 `val` load 仍存在。时间接近只能支持当前结构访存/发射成本很重要，不能证明到达硬件上限；时间更低说明还有可探索依赖/算术/占用成本，不能把两者差直接当作 FMA 成本。

### 2. Same-nnz 均匀化

`--uniformize` 不调用生成器、不写数据文件，仅制作 host 内存副本。设 `q=nnz/M`、`r=nnz%M`，前 r 行 q+1 项，其余 q 项，重新计算 row_ptr。M/K/N、准确总 nnz、扁平 `col_idx`/`values` 的字节与顺序、B 字节完全保留。每个新矩阵先通过 double-reference 正确性再计时。

原矩阵与均匀化矩阵交替 ABBA/BAAB 配对。原始行边界消失会改变相邻行列集合相关性、跨行缓存复用、p4 尾项比例以及 CTA 非零分配。它是分布敏感性探针，不能把全部时间差唯一归因为负载均衡，也不是在原矩阵上实现了更快的正确算法。不可拿此结果计入候选性能或胜率。

### 3. Empty launch

分别测 one-thread/one-block 空 kernel 和与 vector control 完全相同的 CTA 网格及 Group32×Rows8 空 kernel。每种空核与完整 `ns_spmm` 采用同一 default stream、5 warmups（可配置）、同一 HIP event 的连续 launch 计时循环，并交替 ABBA/BAAB。

输出 event elapsed per call 和含 start/end-event 提交及结束同步的 batch wall per call。后者不是孤立单次调用时延；两个口径不能混用。空核不读取/写入数据，调度、host launch 包装及 event 流水均可能改变成本。这个本轮经验地板也不是从真实 kernel 时间中可精确减去的常数。

## CLI 与输出

```text
design_probes --help
design_probes --iters 200 --rounds 6 --warmup 5 dataset.bin ...
design_probes --iters 200 --rounds 6 --uniformize longtail_dataset.bin
```

输出保留 17 位十进制，不使用官方 CLI 的低精度打印：

- `PROBE_BEGIN`：设备/架构、本轮参数与计时口径。
- `PROBE_DATASET`：真实 M/K/N/nnz、min/max/mean/CV、gather 支持状态。
- `PROBE_VERIFY`：完整 ns 的 double-reference 误差/容差；每个 gather batch 的逐元素位摘要与 checksum。
- `PROBE_TIMING`：文件、原分布/均匀化变体、panel、round、slot、mode、event_us_per_call、synchronized_batch_wall_us_per_call。
- `PROBE_SKIP`：明确跳过非向量对照。
- `DESIGN_PROBES_PASS`：所有 batch、校验及 HIP API 完成，且进程退出 0。

四 mode 为 `ns_spmm_full_call`、`gather_xor_metadata_retained`、`empty_one_thread`、`empty_control_geometry`。每个 panel 每轮四个 timing records，奇数轮 ABBA，偶数轮 BAAB。`--uniformize` 额外输出原矩阵/均匀化两个完整 ns 的 panel。每轮所有批次都保留，不挑快轮、不改变官方评分聚合方式。

## 编译和验收交给 root

在本轮隔离 wrapper 目录放置本文件、冻结 control `solution_template.hip`，只读包含受保护 `test_spmm.hip`、`ns_spmm.h`。把正式 CMake 的 target/source `test_spmm` 在 wrapper 副本中替换为 `design_probes`，不要修改受保护 CMake。复用本轮正式两侧相同的所有 architecture/Release/compiler flags，保存实际 flags、源码 SHA、编译日志和 ELF SHA。

直接 hipcc 的诊断用法为 `hipcc -O3 -std=c++17 <同正式 architecture 与 mllvm 选项> design_probes.hip solution_template.hip -I<只读官方代码目录> -o design_probes`。单 gfx906 构建若不同于正式四架构配置，必须单独注明它属于诊断口径，不能用旧 README 的单架构命令冒充本轮正式编译。

建议先六个实际公开 static cases；均匀化只在真实 longtail 上开启。记录本轮输入 hash、源 hash、ELF hash、当前卡/SDK，以及 exit=0、预期 timing/verify record 数、最后成功标记。新候选仍须独立正式及扩展正确性、动态/stream、未暴露 holdout 验收；探针通过不等于候选通过。
