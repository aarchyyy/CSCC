# 先导杯（CSCC）竞赛 1024 终极综合交付成果总览

- **交付日期**：2026-10-24 24:00
- **硬件平台**：海光 DCU Z200SM_80（GCN5 / gfx906 架构，64 CU，16GB HBM2 4096-bit，理论峰值带宽 1024 GB/s）
- **软件环境**：DTK 25.04，HIP 6.1.25065，PyTorch 2.4.1 (ROCm)，CMake 3.26.3

---

## 一、交付包概览

本目录下整理并归档了先导杯第一题与第二题的最新、已通过海光 DCU 实机权威验证的 1024 终极完整交付成果。本版本完整熔铸了 Round 1、Round 2 与 Round 3 全部优化机制：

| 交付包文件夹 | 对应赛题 | 核心方案与累加版本 | 核心指标提升 | 正确性与安全 |
| :--- | :--- | :--- | :--- | :--- |
| **`2610242400最终P1交付包/`** | **第一题：Qwen2.5-1.5B 端到端大模型推理极致优化** | 0-VRAM Decode GEMV 打包 + 原生 12-Head KV Cache + Fused Add-RMSNorm + 位级 Exact-RoPE + Chunked Replay (`rope-round3-integrated`) | **Decode 57.02 tokens/s (3.56x vs 基线，+11.0% vs 交付对照版)**；TPOT 22.05 ms (2.83x vs 基线，提速 25.9%)；TTFT 35.30 ms (-33.6%) | **10/10 绝对完全一致（match_rate=1.0，0-ULP 严格数学等价）**；全量 44 项门禁全绿；KV Cache 0 OOM |
| **`2610242400最终P2交付包/`** | **第二题：神经-符号动态稀疏矩阵乘 (SpMM) 深度优化** | Wave64 CSR 标量化 + 邻接双行寄存器合并 + 聚簇跨步打散 + 单内联紧凑回退 + 尾块 VGPR 瘦身 (`6ce3bd59...`) | **综合加速比 6.89x**；`block_d25` 加速比 **10.29x (1322.94 GFLOP/s，配对提速 23.2%)**；最高长尾加速比 **15.35x**；计算耗时由 10.38 ms 压降至 **1.51 ms** | **18/18 项官方用例全量 PASS**（内置/静态/动态全部通过）；Stage3 综合压力 **370/370 项全绿通过** |

---

## 二、目录结构与规范对应

### 总览目录树
```text
1024最终交付包/
├── 2610242400最终P1交付包/                 # 第一题完整成果目录
├── 2610242400最终P1交付包.zip              # 第一题完整归档包（含 evidence 评测证据）
├── P1_20261024_submission.zip              # 第一题严格提交包（仅含 submission/ 提交物，体积约 40KB）
├── 2610242400最终P2交付包/                 # 第二题完整成果目录（严格 1~5 项 + supporting）
├── 2610242400最终P2交付包.zip              # 第二题完整归档包（含 supporting 支持材料与数据集）
├── P2_20261024_submission.zip              # 第二题严格提交包（仅含 1~5 核心文件夹，体积约 255KB）
└── README.md                               # 本总览文件
```

### 1. 第一题交付包（`2610242400最终P1交付包/`）
严格遵照第一题赛题说明第 6 节【交付物】结构规范：
```text
2610242400最终P1交付包/
├── README.md                      # 交付说明、环境配置与指标速查
├── submission/                    # 官方规范提交目录（可直接打包或供评测脚本调用）
│   ├── submission.py              # 参赛主入口（实现 create_runner / generate / generate_batch）
│   ├── candidate_support.py       # 运行时候选装配支持
│   ├── native_027.py              # 双路常驻 HIP Graph 引擎 + 原生 12-Head KV Cache + Chunked Replay
│   ├── rope_exact.py              # RoPE 动态算子封装与 0-ULP 误差保障
│   ├── rope_exact.hip             # 自研位级 Exact-RoPE + Fused Add-RMSNorm + Strided KV C++/HIP 源码
│   ├── rope_exact.so              # DTK / gfx906 目标动态库
│   ├── rope_exact.build.json      # 算子构建元数据与二进制 SHA 绑定
│   ├── run.sh                     # 官方一键评测脚本
│   ├── report.md                  # 最终技术报告（方法、实验、多代消融对比、Roofline 极限分析）
│   ├── results_baseline.json      # 官方 Baseline 实测成绩 JSON
│   ├── results_submission.json    # 我方最终方案实测成绩 JSON (Decode 57.02 tok/s, TPOT 22.05 ms)
│   └── source-manifest.json       # 源码 SHA256 清单
└── evidence/                      # 真实海光 DCU 上的三轮复测与 44 项门禁原始日志
    ├── candidate_1.json ~ candidate_3.json  # 候选各轮复测原始 JSON
    ├── control_1.json ~ control_3.json      # 对照各轮复测原始 JSON
    ├── matched_summary.json                 # 3 轮交替配对统计对比中位数
    └── rope-gates.log                       # 44 项严苛门禁校验全绿原始日志
```

### 2. 第二题交付包（`2610242400最终P2交付包/`）
严格遵照第二题赛题说明第三节【提交要求】的 1~5 项编号与内容要求，采用与“最终交付包”完全一致的规范排版：
```text
2610242400最终P2交付包/
├── 1_源代码/                       # 【编号 1：源代码】完整的 HIP/C++ 实现，含 ns_spmm 接口与内部优化
│   ├── solution_template.hip       # 参赛主算子源码（自研 Wave64 CSR Scalar-Quad4 + 双行合并 + 跨步打散）
│   ├── ns_spmm.h                   # 官方接口定义头文件
│   └── test_spmm.hip               # 官方测试框架与基准评测驱动代码
├── 2_编译脚本/                     # 【编号 2：编译脚本】极简独立编译配置
│   └── Makefile                    # 直接编译 1_源代码 生成 test_spmm
├── 3_技术报告/                     # 【编号 3：技术报告】PDF 报告，阐述算法设计、优化手段、实验与分析（<= 20 页）
│   └── report.pdf                  # 赛题严格要求的最终技术报告（PDF 格式，3页 <= 20页）
├── 4_复现说明/                     # 【编号 4：复现说明】环境、编译、运行、复现实验的命令与详细说明
│   └── README.md                   # 复现指南文档
├── 5_性能建模与系统设计/            # 【编号 5：可选 性能建模/脚本】Task 3 神经-符号系统设计与工业级校验加分项
│   ├── 性能建模与系统设计_Task3.md  # Task 3 运行时自适应分派、框架集成与解析性能模型报告
│   └── stage3_validate.hip         # 覆盖 111 个极端/合成算例、56 帧动态流、90 组未对齐偏移的工业级校验脚本
├── supporting/                     # 支持材料与外部复现环境（非提交物，不进入严格 submission ZIP）
│   ├── 5_评测数据集/               # 官方随包完整评测数据集（6 个静态用例 + 8 帧动态流用例，支持独立离线复现）
│   ├── 6_基准对比结果/             # 实测基准对比数据（benchmark_results.json）
│   ├── 7_验证证据/                 # 实机测试日志与门禁证据
│   ├── CMakeLists.txt              # 备用 CMake 构建脚本
│   ├── run_all.sh                  # 一键编译与全量评测脚本
│   ├── run_all_official.sh         # 官方原始评测脚本
│   └── report.md                   # 技术报告 Markdown 源码
├── README.md                       # 交付概览说明
└── SHA256SUMS                      # 完整性校验清单
```

---

## 三、一键复现命令速查

### 第一题复现（在海光 DCU 容器中）：
```bash
cd 1024最终交付包/2610242400最终P1交付包/submission/
bash run.sh --quick   # 快速验证 44 项门禁与正确性
bash run.sh           # 完整正式评测（输出标准 results_submission.json）
```

### 第二题复现（在海光 DCU 容器中）：

**标准提交包复现：**
```bash
cd 1024最终交付包/2610242400最终P2交付包/2_编译脚本/
make
./test_spmm           # 运行官方基础正确性验证
```

**完整包全量 18 项与 50 次性能基准复现：**
```bash
cd 1024最终交付包/2610242400最终P2交付包/supporting/
bash run_all.sh       # 一键编译并评测全部 18 项用例与 50 次性能基准
```
