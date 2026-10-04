# 首次调用 probe：准备、边界及源码审查

新增 `validation/probe_cold_call.hip` 与 `tools/prepare_cold.py`；已有 evaluator、harness、正式解及 CMake 未改。本次仅本地源码准备，不运行 GPU，不运行新留出。

每个新进程只接受一个冻结 bin。复用原 evaluator 的 `Dataset`、`load_dataset` 和 double CPU reference，没有调用其 `run_correct`、`run_bench`、`launch_ns` 或 naive。先完成 host load/reference；显式记录 `hipInit(0)`、`hipSetDevice(0)`、nondefault/nonblocking stream 创建及同步；再分别记录 device allocations、外部 H2D/dirty-C 上传及同步。

首次计时是该进程第一项 `ns_spmm` 加传入 stream 的 `hipStreamSynchronize`，仅该窗口进入 `FIRST_CALL.call_wait_us`。不用 HIP events，没有提前 launch；之后立即 D2H 并检查全部 C finite、两侧64项guard、NaN dirty-C完整覆盖和原全局 infinity tolerance。接着五次明确warmup，再测200次 serial call+wait，逐次保留 `STEADY_CALL` 原值、逐次验证输出。每次re-poison H2D、同步、D2H、CPU检查及stdout都在调用计时之外；这份steady口径与event连续kernel批次分别报告。

这是“新进程在上述公开准备边界后的首次算子调用”，不是强制清空driver/filesystemcache，也不能假定全部module初始化一定发生在FIRST_CALL。静态HIP注册可能在进入main前进行，运行时可能在hipInit/alloc/upload中执行部分初始化；所以独立保留runtime/alloc/upload及FIRST_CALL，报告首次相对steady差异，勿把准备时间算成算子收益。

准备与编译（由root在卡队列中执行；这里只是命令说明）：

```sh
python3 tools/prepare_cold.py p4_control
cmake -S versions/p4_control/cold-src -B versions/p4_control/cold-build -DCMAKE_BUILD_TYPE=Release
cmake --build versions/p4_control/cold-build -j2
cat versions/p4_control/cold-build/CMakeFiles/probe_cold_call.dir/flags.make
```

脚本只将该version已经测试的CMake六处 `test_spmm` 文本改为 `probe_cold_call`，其他编译标志/架构保持；source目录链接冻结header/evaluator及该version候选，保存provenance SHA。对winner重复同样prepare/build，核对控制与候选flags及evaluator SHA完全一致。脚本不configure、build、运行GPU或偷偷预热，遇到不同的既有文件/链接/manifest拒绝覆盖。

每个pair使用同一个数据SHA及独立进程，平衡control→winner、winner→control顺序；保存FIRST_CALL、准备分项、全部200 steady原值和退出码。无需重开留出调优：可选择已验收的公开或诊断样本作为首次成本检查。计时对象只有 `ns_spmm`；不存在库调用或新增优化实现。

本地准备脚本验证通过：Python AST语法、临时fixture的精确六处CMake转换、symlink目标及provenance SHA、相同输入幂等执行、不同CMake拒绝覆盖和非法version路径拒绝。此验证没有配置/编译HIP或调用GPU；实际HIP编译与实卡结果待root统一执行。新增probe当前SHA为 `7230b5e91ec9ad42f4c35e9cecec872920dd56ded3373cc31fe340c29fbba6a1`。
