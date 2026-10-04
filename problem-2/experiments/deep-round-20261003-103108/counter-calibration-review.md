# 已知流式工作量的计数校准准备

新增 `validation/counter_calibrate.hip`、`tools/prepare_counter_calibration.py`。没有修改原有实现/评测/数据；本次未编译HIP、未运行GPU或profiler。工作量独立于SpMM，target不链接 `solution_template.hip`、evaluator或 `ns_spmm`。

程序参数为整数nMiB（推荐64和256，接受1..1024）。独立device input/output，16字节对齐的float4读、逐分量加1、float4写；各数组前后64个float guard，output初值NaN。输入为确定性hash后的dyadic fp32，CPU逐字计算 `input+1`，对每次dispatch检查全部输出finite和精确值，以及output两侧guard；最后检查input两侧guard。

- 64MiB：每dispatch逻辑读67,108,864 bytes，逻辑写同样67,108,864 bytes。
- 256MiB：每dispatch逻辑读268,435,456 bytes，逻辑写同样268,435,456 bytes。
- 准确执行5次warmup+2次measured，共7个 `counter_stream_copy` dispatch；7次均检查全部输出。两项measured原值为完整launch+passed stream wait的host wall。
- 外部host输入准备、runtime/stream init、device allocations、初始H2D分列；每次re-poison H2D、D2H/CPU验证均在dispatch计时外。单HIP device0、nondefault/nonblocking stream。

所有输出保留已知logical read/write bytes；不假定gfx906设备缓存容量，也不要求外部内存计数必须精确等于logical字节。CPU检查/重置及profiler会影响缓存历史，校准仅检验64→256MiB时计数、波数/VALU工作量及cache响应是否合理，不能当无profiler吞吐结果。

prepare用当前已测试version的CMake作flags来源：只删除三行精确的 `solution_template.hip` source项，再将六处 `test_spmm` 改为 `counter_calibrate`；其他flags/架构不动，只链接本独立source，保存provenance SHA。控制source的注释文本不影响source列表。不同既有CMake/source link/manifest拒绝覆盖。

由root按主GPU队列串行执行，例如：

```sh
python3 tools/prepare_counter_calibration.py p4_control
cmake -S versions/p4_control/calibrate-src -B versions/p4_control/calibrate-build -DCMAKE_BUILD_TYPE=Release
cmake --build versions/p4_control/calibrate-build -j2
cat versions/p4_control/calibrate-build/CMakeFiles/counter_calibrate.dir/flags.make
```

先无profiler检查64/256各新进程的 `COUNTER_CALIBRATION_PASS`；随后每个指标用独立输入/输出目录。v1输入只含一个metric及kernel过滤，例如：

```text
pmc : FetchSize
gpu: 0
kernel: counter_stream_copy
```

```sh
/opt/dtk/rocprofiler/bin/rocprof -i calibration-fetch-64.txt \
  -o calibration-fetch-64.csv \
  versions/p4_control/calibrate-build/counter_calibrate 64
```

分别尝试 `FetchSize`、`WriteSize`、`L2CacheHit`、`VALUUtilization`/`VALUBusy`，先验证单一metric不越过槽数。保留7个matching context原值，对比最后两个measured的实际顺序；SDMA/HIP内部copy若另外出现在trace中不得混为本kernel。FetchSize/WriteSize的现有公式输出KiB，logical bytes另列。若明显不随工作量合理变化，记录计数可靠性未通过，继续依赖已验证的响应曲线/机器码，不能用0值声称HBM无瓶颈。

本地prepare验证通过：Python AST、精确CMake转换/无sparse或evaluator TU、provenance SHA、幂等、拒绝覆盖和version路径拒绝。Source SHA：`0df04746af68cd50e0c4e18c5e4d71435fe66639ca495b85f88f6d0dc9fdcb68`；prepare SHA：`74689c6792ce9d90549c75ad11cccc90505ca51928fd9f0a576756b90bc3f225`。

## arch_vgpr口径复核

只读扫描现有 `/opt/dtk/rocprofiler` 深度≤5的C/C++/header/Python源码，记录在 `logs/profiler-vgpr-unit-code-review-01.*`，读取exit0。唯一明确字段是 `/opt/dtk/rocprofiler/include/rocprofiler/v2/rocprofiler.h:1032–1044`，声明 `uint64_t arch_vgpr_count`、`uint64_t accum_vgpr_count`，注释仅为 “arch vgpr count”/“accum vgpr count”。没有找到v1 CSV属性解码实现、粒度/单位换算或与ELF `.vgpr_count` 的等价保证。

因此实际SpMM CSV `arch_vgpr=12` 与计时ELF `.vgpr_count=24` 目前保持为**两个来源的不同原值，差异未解释**；不能擅自除2、解释为字节数或用于occupancy推断。对校准binary再保存CSV与ELF资源只能建立额外相关性，仍须明确源码/API解码证据才能解释单位。
