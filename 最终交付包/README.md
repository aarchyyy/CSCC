# 先导杯（CSCC）竞赛最终交付成果总览

- **交付日期**：2026-10-22 18:00
- **硬件平台**：海光 DCU Z200SM_80（GCN5 / gfx906 架构，64 CU，16GB HBM2，理论峰值带宽 1024 GB/s）
- **软件环境**：DTK 25.04，HIP 6.1.25065，PyTorch 2.4.1 (ROCm)，CMake 3.26.3

---

## 一、交付包概览

本目录下整理并归档了先导杯第一题与第二题的最新、已通过海光 DCU 实机权威验证的最终完整交付成果：

| 交付包文件夹 | 对应赛题 | 核心方案与版本 | 核心指标提升 | 正确性与安全 |
| :--- | :--- | :--- | :--- | :--- |
| **`2610221800最终P1交付包/`** | **第一题：Qwen2.5-1.5B 端到端大模型推理优化** | 双路常驻 HIP Graph + 手写位级 Exact-RoPE + 前缀零拷贝 KV Cache (`rope-69218711`) | **Decode 50.34 tokens/s (2.50x 加速)**；TPOT 27.57 ms (1.75x 提速)；TTFT 39.52 ms (-22.4%) | **10/10 绝对完全一致（match_rate=1.0）**；KV Cache 0 OOM |
| **`2610221800最终P2交付包/`** | **第二题：神经-符号动态稀疏矩阵乘 (SpMM) 深度优化** | Wave64 CSR Scalar-Quad4 + 4路展开向量化 + 零开销无分支分发器 | **综合加速比 6.80x**；最高长尾加速比 **15.43x**；计算耗时由 10.39 ms 压降至 **1.53 ms** | **18/18 项全量用例 PASS**（内置/静态/动态全部通过，Exit 0） |

---

## 二、目录结构与规范对应

### 1. 第一题交付包（`2610221800最终P1交付包/`）
严格遵照第一题赛题说明第 6 节【交付物】结构规范：
```text
2610221800最终P1交付包/
├── README.md                      # 交付说明、环境配置与指标速查
├── submission/                    # 官方规范提交目录（可直接打包或供评测脚本调用）
│   ├── submission.py              # 参赛主入口（实现 create_runner / generate / generate_batch）
│   ├── candidate_support.py       # 运行时候选装配支持
│   ├── native_027.py              # 双路常驻 HIP Graph 引擎 + 前缀零拷贝 KV Cache
│   ├── rope_exact.py              # RoPE 动态算子封装与 0-ULP 误差保障
│   ├── rope_exact.hip             # 自研位级 Exact-RoPE 算子 C++/HIP 源码
│   ├── rope_exact.so              # DTK / gfx906 目标动态库
│   ├── rope_exact.build.json      # 算子构建元数据与二进制 SHA 绑定
│   ├── run.sh                     # 官方一键评测脚本
│   ├── report.md                  # 最终技术报告（方法、实验、1-ULP临界点、Roofline物理极限）
│   ├── results_baseline.json      # 官方 Baseline 实测成绩 JSON
│   ├── results_submission.json    # 我方最终方案实测成绩 JSON (Decode 50.34 tok/s)
│   └── source-manifest.json       # 源码 SHA256 清单
└── evidence/                      # 真实海光 DCU 上的三轮复测与 44 项门禁原始日志
```

### 2. 第二题交付包（`2610221800最终P2交付包/`）
严格遵照第二题赛题说明第三节【提交要求】的 1~5 项编号与内容要求：
```text
2610221800最终P2交付包/
├── README.md                      # 【编号 4：复现说明】环境、编译、运行、复现实验的命令与说明
├── 1_源代码/                      # 【编号 1：源代码】完整的 HIP/C++ 实现，含 ns_spmm 接口与内部优化
│   ├── solution_template.hip      # 参赛主算子源码（自研 Wave64 CSR Scalar-Quad4 + 无分支分发器）
│   ├── ns_spmm.h                  # 官方接口定义头文件
│   └── test_spmm.hip              # 官方测试框架与基准评测驱动代码
├── 2_编译脚本/                    # 【编号 2：编译脚本】指明依赖与编译选项（CMakeLists.txt、Makefile、run_all.sh）
├── 3_技术报告/                    # 【编号 3：技术报告】PDF 报告，阐述算法设计、优化手段、实验与分析（<= 20 页）
│   ├── report.pdf                 # 赛题严格要求的最终技术报告（PDF 格式）
│   └── report.md                  # 最终技术报告 Markdown 源码
├── 4_性能建模与系统设计/           # 【编号 5：可选 性能建模/脚本】Task 3 神经-符号系统设计与工业级校验加分项
│   ├── 性能建模与系统设计_Task3.md # Task 3 运行时自适应分派、框架集成与解析性能模型报告
│   └── stage3_validate.hip        # 覆盖 111 个极端/合成算例、56 帧动态流、90 组未对齐偏移的工业级校验脚本
├── 5_评测数据集/                  # 官方随包完整评测数据集（6 个静态用例 + 8 帧动态流用例，支持独立离线复现）
└── 6_基准对比结果/                # 实测基准对比数据（benchmark_results.json）
```

---

## 三、一键复现命令速查

### 第一题复现（在海光 DCU 容器中）：
```bash
cd 最终交付包/2610221800最终P1交付包/submission/
bash run.sh --quick   # 快速验证链路
bash run.sh           # 完整正式评测（输出标准 results_submission.json）
```

### 第二题复现（在海光 DCU 容器中）：
```bash
cd 最终交付包/2610221800最终P2交付包/2_编译脚本/
bash run_all.sh       # 官方一键评测（编译、18项全量正确性、50次性能压测）
```

