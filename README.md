# CSCC 先导杯竞赛仓库

本仓库包含第一题大模型推理与第二题稀疏矩阵乘实现。以下第一题说明依据 20261111 候选及其证据更新；第二题保留历史资料，本次未复核或更新。

## 第一题 Qwen2.5 1.5B 推理

- 当前工作目录：[team_submission](team_submission/)；题包规则：[第一题_4](第一题_4/)。
- 使用指定原始模型，运行时加载 FP16；默认不启用量化。短请求使用四通道 Graph、QKV 合并投影及单 token MLP GEMV 与激活融合；长请求走动态分块路径。
- BW `gfx936` 上，封装包使用 **0.98 练习策略**完成三轮：A 单条和批量每轮各 10/10，C 四条位置匹配率每轮为 1.0，无 OOM。Decode 三轮为 169.28、169.00、186.19 token/s，中位数 169.28；TTFT 11.292 ms、TPOT 8.300 ms、Prefill 929.86 token/s。证据：[封装包验证](team_submission/evidence/delivery_package_validation.json)。
- 同模型同权重的八轮交替消融（每组四轮）中，原 MLP 与融合 MLP 的 Decode 中位数为 137.74 → 169.22 token/s、TPOT 为 10.21 → 8.37 ms；仅覆盖公开 B 集 10 条。第 3、5 条输出在对照与候选之间分叉；不能据此声称所有输入逐 token 一致。[消融证据](team_submission/evidence/mlp_paired_b.json)
- 正式 C 阈值尚未公布，上述练习 PASS 不等于正式验收或排名。默认 `REPLAY_CHUNK=8` 每块检查非有限 logits，异常步后同块仍可能执行后续步骤；其与题面“异常立即停止”的符合性尚待处理或组委会明确。`REPLAY_CHUNK=1` 的完整正确性和性能尚未验收。
- 真实模型 Decode 注入 NaN/Inf 可触发错误；模拟模型另验证预填充及 EOS 过冲检查，有限测试不代表对任意输入已证明正确。

### 第一题复现

使用组委会提供的完整评测**工作副本**与指定模型目录，不在学生包中携带评测器或参考。正式 C 阈值未公布时不能宣称正式通过。

```bash
export CONTEST_CODE_DIR=/组委会提供的完整评测工作目录/code
export MODEL_PATH=/组委会指定的模型目录/Qwen2.5-1.5B-Instruct
cd team_submission
bash run.sh
```

本地练习若使用 `--policy "$CONTEST_CODE_DIR/config/practice_policy.json"`，所得结果仅是练习结果。模型加载、图捕获与构建开销应单独记录，不能与请求计时混淆。

## 赛题二：基于海光 DCU 的神经-符号动态稀疏矩阵乘（SpMM）

- **最新交付目录**：[`1107最终交付包/261107最终P2交付包/`](1107最终交付包/261107最终P2交付包/)（严格合规提交包：[`P2_20261107_submission.zip`](1107最终交付包/P2_20261107_submission.zip)）
- **赛题与实验目录**：[`problem-2/`](problem-2/) · [`problem-2/experiments/p2-round4-20261101/`](problem-2/experiments/p2-round4-20261101/)
- **答辩与学习资料**：[`problem-2/study/模拟答辩.md`](problem-2/study/模拟答辩.md) · [`problem-2/study/学习路径.md`](problem-2/study/学习路径.md) · [`problem-2/study/README.md`](problem-2/study/README.md)

### 1. 核心技术突破（Round 1 ~ Round 5 全量累加，源码 SHA256: `34809c8f...`）
1. **Wave64 CSR 标量化协同访存**：利用 `__builtin_amdgcn_readfirstlane` 将行指针与稀疏列索引提升至标量寄存器（SGPR），通过 SALU 广播消除 64 线程重复寻址与 VGPR 浪费。
2. **`vector4_original_p4` Burst Unroll-16 突发加载流水（1107 Round 5 新增）**：以 4×4 Burst Unroll-16 方式每组连续发射 4 条独立 `load_float4_Cg` 指令（29 VGPRs, 0 Spill），隐藏 350 周期 HBM2 读取延迟，使 `uniform_1024x1024x256_d50.bin` 延迟从 0.501 ms 暴降至 **0.440 ms（提速 12.2%，算力跃升至 610.03 GFLOP/s，4.79x）**，`longtail_1024x1024x256_d5.bin` 降至 **0.117 ms（16.08x）**。
3. **`csr_wave64_scalar_dual4_full` 24-VGPR 100% Occupancy 零分支成对加载特化（1107 Round 5 新增）**：针对 $N=512$ 满 Tile 场景剔除内层 `j0 < N` 和 `j1 < N` 分支，复用标量行基址 `row_ptr = B + c * 512` 并利用硬件立即数偏移 `offset:1024` 连续发射成对加载，严格保持 **24 VGPRs（0 Spill，10 waves/SIMD = 100% 理论峰值占用率）**，使 `extreme_2048` 压至 **0.080 ms（6.19x）**，`uniform_2048` 压至 **0.680 ms（6.97x，631.45 GFLOP/s）**。
4. **全网格邻接双行寄存器合并（`near == true`）**：当相邻两行同时激活时，偶数 Wave 单次加载矩阵 $B$ 的列片段并在寄存器内复用于上下两行乘加，使 `block_1024x1024x256_d25.bin` 延迟降至 **0.102 ms（10.42x，1344.74 GFLOP/s）**。
5. **长尾中等列宽双 CTA 空间并发与 `wmh` 防过拟合盲测体系**：针对 $256 < N \le 384$ 长尾算例启用双 CTA 并发覆盖，将 `wmh22_n384_longtail.bin` 从 0.2730 ms 压降至 **0.1404 ms（配对加速 1.945x）**；配合 `wmh01`~`wmh24` 与 Stage3 370 项压力门禁杜绝过拟合。

### 2. 实测权威性能对照（DCU Z200 实机 50 次静态基准 + 6 轮×200 次 AB/BA 配对验证）

| 数据集算例 | 矩阵规模 ($M \times K \times N$) | 稀疏密度 | 官方 Baseline 延迟 | **1107 终极版延迟** | **加速比 / 提升** | **算力吞吐** |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`block_1024x1024x256_d25.bin`** | 1024×1024×256 | 25.51% | 1.062 ms | **0.102 ms (配对: 0.1005 ms)** | **10.42x (配对 +23.5%)** 🚀 | **1344.74 GFLOP/s** 🚀 |
| **`extreme_2048x2048x512_d1pct.bin`**| 2048×2048×512 | 1.00% | 0.498 ms | **0.080 ms** | **6.19x** 🚀 | **533.78 GFLOP/s** 🚀 |
| **`longtail_1024x1024x256_d5.bin`** | 1024×1024×256 | 5.00% | 1.889 ms | **0.117 ms** | **16.08x** 🚀 | **228.51 GFLOP/s** 🚀 |
| **`misaligned_250x130x40_d30.bin`** | 250×130×40 | 30.00% | 0.034 ms | **0.012 ms** | **2.75x** | 64.10 GFLOP/s |
| **`uniform_1024x1024x256_d50.bin`** | 1024×1024×256 | 50.00% | 2.106 ms | **0.440 ms** | **4.79x (较1101提速+12.2%)** 🚀 | **610.03 GFLOP/s** 🚀 |
| **`uniform_2048x2048x512_d10.bin`** | 2048×2048×512 | 10.00% | 4.738 ms | **0.680 ms** | **6.97x** | **631.45 GFLOP/s** 🚀 |
| **`wmh22_n384_longtail.bin` (防过拟合盲测)** | 1024×1024×384 | 长尾盲测 | 0.2730 ms (Round 1) | **0.1404 ms** | **配对再提速 1.945x (+94.5%)** 🚀 | 双 CTA + 100% 占用率 |
| **`wmh20_n260_uniform.bin` (防过拟合盲测)** | 1024×1024×260 | 尾块盲测 | 0.0241 ms (Round 1) | **0.0230 ms** | **配对再提速 1.050x (+5.0%)** 🚀 | 24 VGPR (10 waves/SIMD) |
| **官方 6 组静态算例总耗时合计** | - | - | **10.367 ms** | **1.431 ms** | **7.24x 综合加速** 🚀 | **7 组盲测几何平均 +14.1%** |

- **文档与交付索引**：
  - [1107 终极技术报告（PDF 版，3 页）](1107最终交付包/261107最终P2交付包/3_技术报告/report.pdf) · [Markdown 源码](1107最终交付包/261107最终P2交付包/supporting/report.md)
  - [Task 3 系统设计与性能建模报告](1107最终交付包/261107最终P2交付包/5_性能建模与系统设计/性能建模与系统设计_Task3.md)
  - [复现说明（README.md）](1107最终交付包/261107最终P2交付包/4_复现说明/README.md) · [Round 4/5 实机评测归档](problem-2/experiments/p2-round4-20261101/)

---

## 历史第二题复现说明

以下命令及历史成绩本次未复核，请先核对第二题版本和环境。

### 第二题复现（对齐《第二题/赛题说明.md》）：
```bash
cd 1107最终交付包/261107最终P2交付包/supporting/
bash run_all.sh       # 官方一键编译、18 项公开正确性验证与 50 次性能基准（总耗时 1.431 ms, 7.24x）
```
