# N40 有界计时诊断

历史观察来自 `teammate-audit/20261003/reproduction/logs/final-p4-comparison.log` 和 `results.json`：原始入口的 N40 中位数约为 vector4 **0.021 ms**、p4 **0.012 ms**；独立 precision 入口对应 **0.0201232153922 ms**、**0.018381619826 ms**。后一入口的 p4 三轮为 0.0183592196554、0.018381619826、0.018443249166 ms。差异超过原始三位小数打印的舍入范围，尚不能解释为真实实现收益差异。

原始 `run_all.sh` 对每个文件启动独立的 `test_spmm --bench` 进程；precision 在同一进程依次处理六个文件，且每个文件先 `run_correct` 再 `run_bench`。原始入口的完整正确性阶段发生在此前的独立进程中，不能算作当前 bench 进程的预运行。N40 在六文件排序中为第 4 个。

本诊断在一个独立 wrapper 二进制内做 2 × 2 条件比较：单 N40／完整六文件，是否逐文件在 bench 前 `run_correct`。每次条件启动独立进程，所有条件调用未修改 evaluator 的同一个 `run_bench`：候选先于 naive、5 次 warmup、HIP event 包围 200 次完整 `ns_spmm` 调用。没有新加同步、计时区间或清缓存。打印 15 位有效数字，保留 candidate 和 naive 延迟。

`tools/n40_round.sh VERSION ROUND 200` 对一个版本跑四条件，奇偶轮旋转条件顺序。root 可交错 vector4 和 p4 各三轮；这是诊断预算，不用于候选扩张。CMake 从对应版本逐字复制并仅改 executable/source 名称，仍使用 Release 和原 HIP 编译选项，原始 evaluator 通过 symlink 引入。wrapper 编译改变 translation unit 的 main，与原始 executable 不完全相同；模式差异可以作为进程状态／预运行条件的证据，不能据此断言缓存、clock 或 compiler 的具体因果机制。

`tools/summarize_n40.py` 校验每个日志 exit=0 和四条件齐全后生成 `n40-results.json`，保留所有 N40 原始测量、各条件中位数与范围。若历史差异没有复现，报告新条件下的观测，保留历史未解释差异；不继续无限追加探针，不混合原始 public 和 wrapper precision 指标。
