这些材料只验证 CPU 夹具、检查器敏感性及最终工具的冻结/解析逻辑，不证明候选在 DCU 上正确或更快。`host_stub/hip/hip_runtime.h` 用普通 malloc/memcpy 模拟 HIP API，`ns_stub.cpp` 用 CPU 原 CSR 顺序计算；不链接 HIP、不启动 GPU。

从本轮目录运行：

```sh
python3 tools/selftests/run_cpu_checks.py --name cpu-replay-01
```

命名输出目录必须不存在，重复运行请换名字。所有材料按脚本位置定位本轮 ROOT，不依赖 `/private/tmp` 中的旧测试文件。输出保存在 `tools/selftests/<name>/`，含每个确切命令、stdout/stderr SHA、退出码、编译 flags、源码 SHA 和最终 `evidence.json`。正确 CPU adapter 应通过 deep312/partial216；前缀-only 错误应分别在第5和第129项被拒绝；错误连续4096分段和应被 loss/overflow 压力案例拒绝（预期 exit 1）。

`parser_adapter_fixture.py` 接受上述真实 CPU 完整日志，再验证 SPEC/缺项/重复/错误计数、suite 或 frame 会被拒绝。它在临时 synthetic ROOT 中调用计划生成器，检查22个r0门、144个计时任务和六轮AB/BA同序，并以合成数值检查三个面板独立输出；这些数值不属于实验结果。`snapshot_adapter_fixture.py` 以假二进制字节验证八个目标的源码/flags/CMake/SHA冻结，拒绝7/9目标及不同flags。两者都不执行 GPU、真实最终计划或候选选择。
