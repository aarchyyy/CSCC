# P2 最终正确性验证（2026-10-22）

## 结论

在冻结源 `2fe7a85…` 上，按官方 `run_all.sh` 连续跑了 3 次，并跑了 Stage3 全集：

- **3 次官方测试均 18/18 PASS**，`ALL PUBLIC TESTS PASSED`，退出码 0；
- 6 项静态基准 3 次结果几乎逐位一致（见下表）；
- **Stage3：111 个静态算例 + 56 帧动态流全部 PASS**，`VALIDATION_PASS`，退出码 0，共 370 条 PASS；
- 官方保护文件 SHA 与冻结值一致，工作区未被写入（最近 20 分钟只有 `.p2-test.lock` 变更）。

**但“正确性通过”不等于“可以原样提交”**：当前源含有一段 10-17 被拒的 midwidth 窗口，官方 18 项不覆盖，详见 [MIDWIDTH_RISK.md](MIDWIDTH_RISK.md)。

## 方法

- 不修改 `p2-workspace-20261008`、官方 `reference/测试代码`、数据集或旧证据。
- 新目录 `p2-final-verify-20261022/`：复制官方 `测试代码`，放入冻结源 `2fe7a85` 快照，数据集用只读软链。
- 3 次 `BENCH_ITERS=50 BUILD_DIR=... bash run_all.sh`；然后单独编译/运行 `stage3_validate.hip`。
- 全程持有 `.p2-test.lock`，GPU 串行独占。

## 官方 18/18 × 3

| 轮次 | 正确性 | 退出码 | `ALL PUBLIC TESTS PASSED` |
|---|---|---|---|
| 1 | 18/18 | 0 | 是 |
| 2 | 18/18 | 0 | 是 |
| 3 | 18/18 | 0 | 是 |

| 用例 | run-1 (ms) | run-2 (ms) | run-3 (ms) | 中位 (ms) | 加速比中位 |
|---|---:|---:|---:|---:|---:|
| block_1024x1024x256_d25 | 0.132 | 0.129 | 0.125 | **0.129** | **8.18x** |
| extreme_2048x2048x512_d1pct | 0.081 | 0.081 | 0.081 | **0.081** | **6.16x** |
| longtail_1024x1024x256_d5 | 0.126 | 0.126 | 0.127 | **0.126** | **15.27x** |
| misaligned_250x130x40_d30 | 0.012 | 0.012 | 0.012 | **0.012** | **2.77x** |
| uniform_1024x1024x256_d50 | 0.500 | 0.500 | 0.500 | **0.500** | **4.21x** |
| uniform_2048x2048x512_d10 | 0.682 | 0.682 | 0.682 | **0.682** | **6.96x** |

这组数字与 10-21（0.125/0.130/0.082/0.682/0.500/0.012）和 16:55 的运行一致；当前容器上的波动很小。

## Stage3

- `VALIDATION_PASS static_cases=111 dynamic_frames=56 default_suite=1`
- 370 条 `PASS` 行，覆盖 111 静态、56 动态、90 组未对齐偏移、延迟依赖/非默认流/双流。
- 编译退出码 0，运行退出码 0。
- Stage3 覆盖了 N=257/260/384/508/511 等 midwidth 形状的**正确性**；性能门槛不在此测试内。

## 版本身份

| 文件 | SHA256 |
|---|---|
| `solution_template.hip` | `2fe7a85ae88b85499b0e877dc63907af5b1491e169f11d9f17986de6fad697bd` |
| `CMakeLists.txt` | `16854971592e6722b1649be6b0289bb1d16dc45b116767b82a87d232ab62bd1a` |
| `ns_spmm.h` | `4408483f08a7f928b860cf7d72c9126ba8e6646aa555944fb514d5774262e51d` |
| `test_spmm.hip` | `55836285e19014db9b88190a81b72cb7b712f8646610637ec6b67e330d94c965` |
| `run_all.sh` | `9f78e1efc05e670a8efa37a3eb37a6c899946dc23a06163fc9d3ee153bd51b7b` |
| `reference-manifest.json` | `74343d6ac3667bc76b2c5d1dc6196b5a9f534a76e82a575cb7342709c3129fed` |

## 优化路径评估（P2）

1. **midwidth 窗口（最高优先级，见独立风险记录）**：当前源含 `32≤M≤512 && 256<N<512` 的窗口，与 10-17 被拒的 R5 是同一逻辑；隐藏集若有该区间，可能约 3.9% 回退，也可能拿到约 2x 目标收益。建议在“移除 / 重验”中二选一，不静默保留。
2. **N=4096 专用 tiling**：当前 quad4 相对 dual4 只有 1.10x，N=1024/2048 有 1.22–1.24x。N=4096 已是带宽主导，继续加向量流（quad8）可能只增加 VGPR 压力；应先 profiling 再决定。
3. **fused mask 接口**：`kernel_fused_mask_vector4` 已把 `valid4` 分支移出热循环，但内层仍有 `if (k < K)`；理论收益小，需先量化再改。
4. **计时可重复性**：10-17 R5 的 0.961563x 与 10-18 N40 A/A 异常说明，任何新候选都必须用 A/A 负控 + 配对协议；否则容易把噪声当收益/回退。
5. **硬件计数器**：容器没有 `rocprof/rocprofv3/omniperf`；目前“带宽/占用率”是模型推算或 ISA 推断。若要做真正的 roofline，需要在用户目录安装 profiler，并单独批准。
6. **已关闭路径**：rowpair、metadata unswitch、CSR NT loads、N-tile phases、cooperative metadata、dense-K reuse、strided row mapping、FP64 split、shared-B、wavepair 等，已有负证据，不再重复。

## 证据

- [三次官方运行汇总](evidence/summary.json)
- [run-1](evidence/official/run-1.log) / [run-2](evidence/official/run-2.log) / [run-3](evidence/official/run-3.log)
- [Stage3 运行日志](evidence/stage3/run.log)、[编译日志](evidence/stage3/compile.log)
- [完整验证日志](evidence/verify.log)、[环境](evidence/environment.txt)
- [midwidth 风险记录](MIDWIDTH_RISK.md)

## 边界

- 本轮只做正确性复核，不修改生产源码，不生成替换包。
- 任何“移除 midwidth / 新 tiling / fused-mask 微调”都必须复制到新目录，重跑 18/18 + Stage3 + 配对性能后才能讨论替换。
