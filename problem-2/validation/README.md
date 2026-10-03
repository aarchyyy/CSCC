# 独立 SpMM 验证

`validate_spmm.hip` 只链接待测候选和公开 `ns_spmm.h`，不修改公开评测或数据。每次运行先对 checker 注入数值错误、NaN、Inf、未写哨兵及前后保护区错误，确认全部被拒绝，再访问 HIP 设备。

在第二题远程工作副本中编译（路径可按实际目录调整）：

```bash
hipcc -std=c++17 -O3 -I'第二题/测试代码' \
  validation/validate_spmm.hip '第二题/测试代码/solution_template.hip' \
  -o validate_spmm
./validate_spmm --checker-selftest-only
./validate_spmm
```

默认固定种子 `0x53504d4d`。覆盖 42 个静态边界/随机用例：M/N/K 为零、全零 CSR、空行、单项、重复乱序列、负值抵消、N=1/3/31/33/63/65 与更宽尾块、16387/65539 项超长行，以及普通 fp32 随机值。另有 N=3/257 的非 dyadic 随机样本和 4099/65539 项非 dyadic 长行抵消样本，以及 N=4/16/32/64/128/256 的对齐非 dyadic 样本。超长行允许重复列，因此行长度可以大于 K。

默认还有 9 个地址对齐探针：N=4/40/128 各验证仅 B、仅 C、B/C 均偏移 4 字节的输入。每个探针检查实际地址模 16 的值，做与静态用例相同的三次调用与 CPU 参考对比；输出前后保护区跟随实际偏移后的 C 指针。它们用于核对向量路径对齐条件及 scalar fallback，单列于 42 个静态用例之外。

每个静态用例做初始非零 C、连续调用且不清零 C、换另一非零哨兵后再调用，检查整个输出及前后各 64 个 float 保护区。数值参考采用 CPU double 累加后转 float，使用公开的全矩阵判定 `max_error <= 1e-3 + 1e-4 * max_reference`，并显式拒绝 NaN/Inf。

默认还包括 16 个同地址动态帧，在同一进程中交替全零、普通重复乱序、长行结构，逐帧改变 row_ptr/nnz/col_idx/values/B。全部缓冲地址保持不变。stream 验证包括 nonblocking 非默认流、带延迟与 pinned H2D 依赖的非默认流、两个独立输入/输出非默认流同时提交，以及显式默认流调用。完整 stream 探针分别运行 N_A/N_B=65/33 和 64/40，让 scalar 尾块路径与对齐 vector 路径均受检查；日志标明实际列数。两流测试是并发探针，不能证明所有调度下均正确。所有 HIP API、启动错误及异步完成错误均检查；失败以非零退出。

可以追加指定公开静态文件或动态目录（此模式运行所指定数据；默认合成与 stream suite 应单独先运行）：

```bash
./validate_spmm --dataset '第二题/数据集/uniform_1024x1024x256_d50.bin'
./validate_spmm --dynamic-dir '第二题/数据集/dynamic'
```

可选高精度计时，所有计时后检查结果；动态计时逐帧检查：

```bash
./validate_spmm --timing --iters 200 \
  --dataset '第二题/数据集/uniform_1024x1024x256_d50.bin'
./validate_spmm --timing --dynamic-repeats 3 --dynamic-dir '第二题/数据集/dynamic'
./validate_spmm --timing --dynamic-repeats 3
```

`TIMING_STATIC` 提供完整 `ns_spmm` 批量调用的 HIP events、批量调用+等待平均 wall time、每次串行调用+等待平均 wall time；静态模式含 5 次 warmup。`TIMING_DYNAMIC` 在固定地址上传每帧后测两次独立调用：第一次给出 HIP events 和含 event API 开销的 `instrumented_call_wait_wall_us`；第二次重新填充非零 C，给出纯调用+stream 等待的 `serial_call_wait_wall_us`，不含 event API；两次输出分别验证。必要在线统计、转换、初始化等只要由 `ns_spmm` 执行均处于计时区间。外部 H2D 数据准备与验证 D2H 不属于算子成本，排除在计时之外；计时包含 harness 启动错误检查。第二次调用的结构仍是当前帧，报告时应披露这一测量顺序。事件结果与 wall time 应分别报告，不称为官方评分。

`precision_bench.hip` 是另一个补充计时工具，沿用冻结公开评测的 baseline 和候选计时，保留更多小数位。此文件的具体用法以其源码或实验脚本为准。
