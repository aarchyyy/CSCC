# 已安装 profiler 能力及最小采样计划

结论：新 Pod 的 DTK 已安装 `rocprof`、`rocprofv2`，其本地定义**明确包含 gfx906 的内存流量、L2、VALU及LDS计数**。值得由 root 在 GPU 空闲时串行做一次最小计数试验；本审查没有执行 GPU 程序、计数采样、安装或系统修改。定义存在不等于权限、驱动或当前卡已经验证能采。

审查所在 Pod：`baseline-858b58dd9b-hh79m`。`/opt/dtk` 指向 DTK 25.04；使用 `find -H /opt/dtk -maxdepth 5` 成功遍历安装根。原 `rocprof --help` 输出 “Wrong option” 的原因是旧版帮助选项为 **`-h`**，不能据此判断 profiler 不可用。v2 接受 `--help`。

原始读取命令和退出码位于本轮 `logs/profiler-capability-discovery-01.*`、`profiler-metric-definitions-01.*`、`profiler-shuffle-rocsparse-01.*`、`profiler-shuffle-header-discovery-02.*`、`profiler-shuffle-implementation-03.*`，五次读取均 exit 0。metric 原文完整保存在 `profiler-metric-definitions-01.log`，没有读取 `rpl_rc.xml`、用户配置或凭据。

## 计数定义

v1 定义路径：`/opt/dtk/rocprofiler/lib/rocprofiler/{metrics.xml,gfx_metrics.xml}`。v2 定义路径：`/opt/dtk/rocprofiler/libexec/rocprofiler/counters/{basic_counters.xml,derived_counters.xml}`。这些文件使用 ROCProfiler 自定义 XML 风格（含 `#include`、未加引号的表达式及多个顶层架构），不能直接当标准 XML 给 ElementTree；审查按实际 `gfx9` 和 `gfx906` 继承块读取。

- 内存流量：`FetchSize`、`WriteSize`，通过 `FETCH_SIZE`/`WRITE_SIZE` 定义。gfx906 继承 gfx9 并覆盖公式，把 **EA0 和 EA1 都包括**；读字节为 `32×32B请求数 + 64×其余请求数`，两条 EA 相加后除1024。输出单位实际为 KiB，换成 bytes 要乘1024。基础计数为 `TCC_EA_RDREQ`、`TCC_EA_RDREQ_32B`、`TCC_EA1_RDREQ`、`TCC_EA1_RDREQ_32B`；写侧相应为 `WRREQ`、`WRREQ_64B`。EA1读事件在 gfx906 块明确为267/268。
- L2：`L2CacheHit = 100×sum(TCC_HIT,16)/(sum(TCC_HIT,16)+sum(TCC_MISS,16))`；基础 hit/miss 是 gfx9 事件20/22。定义覆盖 fetch/write/atomic及其他请求，**不是纯 B 读命中率**；本核包括 CSR、B、C请求。
- 活跃线程：`VALUUtilization = 100×SQ_THREAD_CYCLES_VALU/(SQ_ACTIVE_INST_VALU×MAX_WAVE_SIZE)`，适合检验尾列/逻辑行组的有效 lane 比例。它不是 GPU总体算力利用率，也不是 occupancy。
- VALU时间：`VALUBusy = 100×SQ_ACTIVE_INST_VALU×4/SIMD_NUM/GRBM_GUI_ACTIVE`；基础 `SQ_ACTIVE_INST_VALU` 定义为四周期单位，并注明 nondeterministic，原文含 “regspec 71?”。因此先验证合理范围及重复性，勿把单次异常值当精确归因。
- 动态指令：`SQ_WAVES`、`SQ_INSTS_VALU`、`SQ_INSTS_VMEM_RD`、`SQ_INSTS_VMEM_WR`、`SQ_INSTS_SMEM`、`SQ_INSTS_SALU`、`SQ_INSTS_LDS`、`SQ_INSTS_FLAT`；有派生 `VFetchInsts`、`FlatVMemInsts`、`LDSInsts`。可结合实际计时 code object 分析指令需求，不能把源代码 preload 数量当机器 load 并行度。
- 等待及LDS：`MemUnitStalled` 源于 `TCP_TCP_TA_DATA_STALL_CYCLES` 与 `GRBM_GUI_ACTIVE/SE_NUM`；另有 `WriteUnitStalled`、`LDSBankConflict`、`SQ_WAIT_INST_LDS`。这些是对应接口/单元的定义，不能直接声称计到了任意 `s_waitcnt` 或 B load 延迟。
- `GRBM_COUNT` 和 `GRBM_GUI_ACTIVE` 提供时钟/活跃周期分母。gfx906块中没有确认可直接给出平均 resident waves 的 occupancy 指标；`SQ_WAVES` 是累计派发波数，**不等于动态占用率**。VGPR/SGPR/LDS/private、API理论占用上限仍应来自实际 binary及HIP资源查询，并与动态计数分开。

## 建议 root 执行的最小采样

先只做枚举，保存 stdout/stderr 和退出码：

```sh
/opt/dtk/rocprofiler/bin/rocprof --list-basic
/opt/dtk/rocprofiler/bin/rocprof --list-derived
```

这些命令尚未由本审查执行，可能初始化 HSA 查询当前 GPU。若枚举成功，再在唯一新输出名下采一个 `FetchSize`；不要把六种复杂派生量塞入第一轮，未知硬件同时计数槽数可能导致拒绝。

建议输入 `profile-fetch.txt` 内容：

```text
pmc : FetchSize
gpu: 0
kernel: csr_register_tile
```

示例命令（**建议，未执行**；`RUN` 为当前实验根，输出名不得覆盖既有证据）：

```sh
RUN=/root/private_data/cscc-p2-deep-round-20261003-103108
/opt/dtk/rocprofiler/bin/rocprof \
  -i "$RUN/machine-tools/profile-fetch.txt" \
  -o "$RUN/machine-tools/p4-fetch-01.csv" \
  "$RUN/versions/p4_control/precision_bench-build/precision_bench" \
  2 "$RUN/data/diagnostics/wide/wide_M512_K2048_d205.bin"
```

`precision_bench` 为现有实际编译目标，包含原 `run_correct`、5次warmup和2次计时调用；kernel名字过滤候选，避免把 naive 的请求混入。先核对 CSV 的真实完整kernel名及 dispatch 顺序，再分析 warmup 后的最后两次匹配 dispatch。未确认 `range` 的编号起点及过滤先后顺序，不预设“第7项”过滤。若候选更换kernel名，过滤也应使用实际计时对象中的名字。

成功后分别用单独输入/唯一输出执行 `L2CacheHit`、`VALUUtilization`、`VALUBusy`、`MemUnitStalled`。v1支持一份输入多条 `pmc:` 并按条重跑应用，但应保存每次独立重跑及所用派生基础计数；不同组不视作同一次dispatch同时观测。`--verbose` 可帮助记录派生展开。若首次派生计数失败，保留错误，尝试一个原始 `SQ_WAVES` 或 `TCC_HIT` 以区分访问限制与派生/槽数问题；不要安装或改驱动。

v2现有帮助提供 `--list-counters`、`-i`、`--plugin file`、`-d`。**后续实际脚本审查修正了帮助文本歧义：第242–245行跳过不含 `pmc`/`att` 的行，因此应使用 `pmc : FetchSize`，而不是裸counter名称。** 每条pmc会独立执行应用；v1输入中的 `gpu:`/`kernel:` 行在v2脚本中被跳过，不能依赖它们做过滤，要按输出的实际kernel名筛选。ATT plugin 帮助存在，但当前未确认 gfx906 支持和采样开销，暂不推荐第一步使用。

计数只选已冻结诊断输入，缓冲区准备在原调用外；既有 GPU 性能队列由 root 统一串行安排。单B复用与多同值副本轮换要分别统计每个匹配kernel，记录 active accessed working set。流量计数包括全部请求，不能分离 B/CSR/C，就明确使用总流量。计数期间缓存/序列化会受 profiler 扰动，profiler时间不得替代已有无profiler配对延迟，也不能仅凭logical B字节或buffer分配尺寸声明DRAM带宽瓶颈。

## DTK shuffle 与现有 sparse 库

实际实现位于 `/opt/dtk/hip/include/hip/amd_detail/amd_warp_functions.h:135`，由 `amd_device_functions.h` 引入。`__shfl(int, src, width)` 使用硬件 lane ID，计算 `index=(src & (width-1))+(self & ~(width-1))` 后调用 `__builtin_amdgcn_ds_bpermute(index<<2,var)`。`warpSize` 为 `__AMDGCN_WAVEFRONT_SIZE`。因此显式 `width=32` 将 wave64 的上下半波隔开，适用于逻辑32 lane行组；所有所需源lane必须参加，不应因列越界提前退出广播。float以32位bitcast复用，64位值拆为两次32位shuffle；不要假设广播一个 `size_t` 只有一条交换指令。最终机器指令仍由实际计时binary确认。

安装中存在 `/opt/dtk/lib/librocsparse.so`、`/opt/dtk/include/rocsparse/` 及对应CMake package。header和package一致为 **rocSPARSE3.1.2**，tweak1681676，generic SpMM header存在。本审查只证明已有库/接口存在，尚未确认当前卡可执行、比赛规则允许、算法workspace及每调用预处理成本；不将库存在性当优化已成立。

当前仍未确认：计数权限、gfx906当前设备枚举、各指标可同时采的槽数、实例汇总实际匹配、派生式结果范围、计数误差/扰动及动态occupancy能力。以上由 root 的最小串行试验补证据。

## 2026-10-04：枚举exit1复核及安全续接

root的 `counter-first-attempt.log` 因 `rocprof --list-basic` 返回1而在 `set -e` 下停止，未进入实际 `profile_once.sh`。只读远端 `profiling/list-basic.log` 的head/tail，已见 `gpu-agent4` 完整基础计数列表，没有权限、unsupported或库加载错误，末尾 `ROCPRofiler: 0 contexts collected` 对无kernel的枚举是预期现象。实际槽数枚举为TCC4、SQ8、TA2、TCP4、GRBM2。

原因由安装脚本直接证实：`/opt/dtk/rocprofiler/bin/rocprof:389–396` 在运行 `rocprof-ctrl` 枚举后，对 `--list-basic` **以及** `--list-derived` 无条件 `exit 1`；v2 `--list-counters` 的第70–73行也无条件 `exit 1`。所以枚举返回1不能当作采样不可用。没有必要为此安装、修改库路径或改系统。保留原exit1，再由root读取列表并继续已准备的串行采样；只对这两个已确认的枚举分支分类处理，**实际采样/application的非零状态不得吞掉**。

本次新增只读证据：`logs/profiler-list-failure-review-01.*`、`profiler-list-returncode-review-02.*`、`profiler-v2-input-review-03.*`，读取均exit0，未运行 GPU 程序。读取证明枚举可到当前agent；真正计数采集权限、可用数值及扰动仍待root采样。

若v1实际采样失败，v2安全替代建议（未执行）：创建独立文件，只写一行 `pmc : FetchSize`，然后：

```sh
/opt/dtk/rocprofiler/bin/rocprofv2 \
  -i "$RUN/profiling/v2-fetch-input.txt" --plugin file \
  -d "$RUN/profiling/p4-v2-fetch-01" \
  "$RUN/versions/p4_control/precision_bench-build/precision_bench" \
  2 "$RUN/data/diagnostics/wide/wide_M512_K2048_d205.bin"
```

v2会使用输出下的 `pmc_1` 子目录。检查实际kernel名，剔除naive与warmup；v2没有在该脚本中保留v1的kernel/gpu输入过滤。还需同时检查应用的完整验证输出及结果文件，不能只看v2 shell最终exit，因为脚本第260行执行应用后仍继续其他shell逻辑，未显式传播每条应用的return code。
