# 先导杯（CSCC）竞赛 1107 终极综合交付成果总览

- **交付日期**：2026-11-07（对齐《第一题_4》BW / `gfx936` 64GB 与《第一题_3》Z200 / `gfx906` 16GB 双平台实机验证，以及第二题 Round 5 终极微架构优化）
- **硬件平台**：海光 DCU BW（`gfx936:sramecc+:xnack-` 架构，64GB HBM2）与海光 DCU Z200SM_80（`gfx906` 架构，64 CU，16GB HBM2 4096-bit，理论带宽 1024 GB/s）
- **软件环境**：DTK 25.04，HIP 6.1.25065，PyTorch 2.4.1 (ROCm)，Transformers 4.46.3，CMake 3.26.3，Python 3.10.16

---

## 一、1107 终极交付包概览

本目录下完整归档了先导杯**第一题（对齐《第一题_4》BW 与《第一题_3》Z200 规范）**与**第二题（SpMM 神经-符号动态稀疏矩阵乘 Round 5 终极版）**的最新完整交付成果，全部代码与指标均已在海光 DCU 实机完成权威验证：

| 交付包目录 / 压缩包 | 对应赛题 | 核心技术方案（全代次熔铸） | 海光 DCU 实机核心指标提升 | 正确性、泛化性与安全门禁 |
| :--- | :--- | :--- | :--- | :--- |
| [**`261107最终P1交付包/`**](261107最终P1交付包/)<br>（标准包：[`P1_20261107_submission.zip`](P1_20261107_submission.zip)） | **第一题：Qwen2.5-1.5B 端到端大模型推理极致优化（对齐《第一题_4》BW & 《第一题_3》Z200）** | **4 路常驻并发 HIP Graph (`PREFIX_GRAPH_LANES=4`, Capacity=300)** + **Decode 专属 0-VRAM QKV 融合与 Gate-Up 视图重绑** + **单步 RoPE + 12-Head KV-Cache 广播单核融合 (`rope_kv_update_repeat6_decode_f16`)** + `REPLAY_CHUNK=8` Pinned 异步 D2H + `SimpleQueue` 工作窃取 + 32.5K 分块 Prefill (`lm_head` 旁路 + 0-Mask) + 64-lane 蝶式规约 Add-RMSNorm (`60ef6e2e...`) | **《第一题_4》BW 实测**：**Decode 129.93 tok/s (较官方基线 31.92 tok/s 加速 4.07x)**；**TPOT 11.43 ms (较官方基线 31.42 ms 加速 2.75x)**；**Prefill 926.01 tok/s (2.90x)**；**TTFT 11.34 ms (2.90x)**；**C 集峰值显存 7229.24 MB**<br>**《第一题_3》Z200 实测**：**Decode 56.36 tok/s (2.64x)**；**TPOT 22.08 ms (2.12x)**；**Prefill 359.74 tok/s (1.78x)**；显存 **5680.76 MB** | **A 集单条/批量 10/10 100% 0-ULP Bit-Exact**；**C 集 (8K~32.5K) 100% 位置匹配率（1.000 >= 0.98 阈值 PASS），0 OOM**；全套算子/契约/合规门禁 99/99 全绿 |
| [**`261107最终P2交付包/`**](261107最终P2交付包/)<br>（标准包：[`P2_20261107_submission.zip`](P2_20261107_submission.zip)） | **第二题：神经-符号动态稀疏矩阵乘 (SpMM) 深度优化与系统设计（Round 5 终极版）** | Wave64 CSR 标量化 (`readfirstlane`) + **`vector4_original_p4` Burst Unroll-16 突发加载流水 (29 VGPRs, 0 Spill)** + **`csr_wave64_scalar_dual4_full` 24-VGPR 零分支 `offset:1024` 成对加载特化 (10 waves/SIMD 100% 满占用)** + 中宽长尾双 CTA 空间解耦 (Tile256) + 邻接双行寄存器合并 (`near==true`) (`34809c8f...`) | **官方静态总耗时压降至 1.431 ms (vs 基线 10.367 ms，7.24x 综合加速)**；`uniform_d50` **0.440 ms (4.79x, 610.03 GFLOP/s, 提速 12.2%)**；`block_d25` **0.102 ms (10.42x, 1344.74 GFLOP/s)**；`longtail_d5` **0.117 ms (16.08x)**；`extreme_d1pct` **0.080 ms (6.19x)**；中宽长尾 `wmh22` **1.945x (0.1404 ms)** | **官方公开测试 18/18 项全量 PASS**；**Stage3 综合压力 370/370 项全量 PASS**；**`wmh01`~`wmh24` 防过拟合留出集 24/24 PASS**（0 外部库，0 硬编码） |

---

## 二、目录结构与官方规范严格对应

### 总览目录树
```text
1107最终交付包/
├── 261107最终P1交付包/                 # 第一题完整标准目录（严格符合《第一题_4》与《4_提交规范.md》布局）
├── 261107最终P1交付包.zip              # 第一题完整归档包（含 evidence/ 评测证据）
├── P1_20261107_submission.zip          # 第一题官方严格提交包（顶层为 team_submission/，体积约 60KB）
├── 261107最终P2交付包/                 # 第二题完整成果目录（严格 1~5 项 + supporting）
├── 261107最终P2交付包.zip              # 第二题完整归档包（含 supporting 支持材料与数据集，供离线复现）
├── P2_20261107_submission.zip          # 第二题官方严格提交包（仅含 1~5 核心文件夹，不含数据集与二进制）
└── README.md                           # 本总览文件
```

### 1. 第一题交付包（`261107最终P1交付包/`，与顶层 [`team_submission/`](../team_submission/) 完全同步）
严格遵照《4_提交规范.md》第 1 节目录和交付边界：
```text
261107最终P1交付包/ (即 team_submission/)
├── run.sh                              # 组委会标准评测入口（自动探测 第一题_4 / 第一题_3 并调用官方 run.sh --formal）
├── report.md                           # 1107 终极技术报告（含方法、Roofline 推导、消融、依赖声明与复现步骤）
├── submission/                         # 官方规范提交代码与自包含资源目录
│   ├── submission.py                   # 参赛主入口（SHA: 69218711...）
│   ├── candidate_support.py            # Decode 专属 0-VRAM QKV 融合、Gate-Up 视图重绑、算子装配与 W8A16 储备（SHA: 4e7e981c...）
│   ├── native_027.py                   # 双轨推理引擎（4-Lane Graph Pool, Capacity=300, REPLAY_CHUNK=8, Pinned D2H, 工作窃取, 分块 Prefill，SHA: f1ea4efe...）
│   ├── rope_exact.py                   # 自研算子 Python 绑定与 0-ULP 校验（SHA: 2697e22a...）
│   ├── rope_exact.hip                  # 自研位级 Exact-RoPE / Fused RoPE+KV / Add-RMSNorm / SiLU-Mul C++/HIP 源码（SHA: 60ef6e2e...）
│   ├── rope_exact.so                   # DTK 25.04 预编译动态库（SHA: 6e363b11...）
│   ├── rope_exact.build.json           # 构建元数据与 SHA256 绑定
│   ├── source-manifest.json            # 提交源码 SHA256 完整性清单
│   └── kernels/                        # 自研内核源码及自动编译脚本（符合“不能只交 .so”要求）
│       ├── build.sh                    # hipcc 自动构建脚本
│       └── rope_exact.hip              # 算子 C++/HIP 源码
└── evidence/                           # 海光 DCU 实机 Formal 三轮权威评测结果与门禁日志
    ├── results_submission_formal.json  # 《第一题_4》BW 官方 Formal 评测结果 (PASS, Decode 129.93 tok/s, TPOT 11.43 ms)
    ├── matched_summary.json            # 配对评测汇总
    └── rope-gates.log                  # 44 项算子精度门禁全绿日志
```

### 2. 第二题交付包（`261107最终P2交付包/`）
严格遵照《第二题/赛题说明.md》第三节【提交要求】的 1~5 项编号与规范：
```text
261107最终P2交付包/
├── 1_源代码/                           # 【编号 1：源代码】完整的 HIP/C++ 实现，含 ns_spmm 接口与内部优化
│   ├── solution_template.hip           # 参赛主算子源码（1107 Round 5 终极版，SHA: 34809c8f...）
│   ├── ns_spmm.h                       # 官方接口定义头文件
│   └── test_spmm.hip                   # 官方测试框架与基准评测驱动代码
├── 2_编译脚本/                         # 【编号 2：编译脚本】极简独立编译配置
│   └── Makefile                        # 直接编译 1_源代码 生成 test_spmm
├── 3_技术报告/                         # 【编号 3：技术报告】PDF 报告，阐述算法设计、优化手段、实验与分析（<= 20 页）
│   └── report.pdf                      # 高清排版技术报告（PDF 格式，3页 <= 20页，含防过拟合体系与五轮演进）
├── 4_复现说明/                         # 【编号 4：复现说明】环境、编译、运行、复现实验的命令与详细说明
│   └── README.md                       # 复现指南文档
├── 5_性能建模与系统设计/                # 【编号 5：可选 性能建模/脚本】Task 3 神经-符号系统设计与工业级校验加分项
│   ├── 性能建模与系统设计_Task3.md      # Task 3 自适应分派、ns_spmm_fused_mask 接口与 Roofline 解析模型报告
│   └── stage3_validate.hip             # 覆盖 111 个静态算例、56 帧动态流、90 组偏移与双流的 370 项工业级校验脚本
├── supporting/                         # 支持材料与外部复现环境（不进入严格 P2_20261107_submission.zip）
│   ├── 5_评测数据集/                   # 官方随包完整评测数据集（6 个静态用例 + 8 帧动态流用例）
│   ├── 6_基准对比结果/                 # 实测基准对比数据（matched_summary_1101.json、benchmark_results.json）
│   ├── 7_验证证据/                     # 实机测试日志与门禁证据（p2_round4_1101_eval.log、stage3_run.log、self_check.log）
│   ├── CMakeLists.txt                  # 备用 CMake 构建脚本
│   ├── run_all.sh                      # 一键编译与全量评测脚本
│   ├── run_all_official.sh             # 官方原始评测脚本
│   └── report.md                       # 技术报告 Markdown 源码
├── README.md                           # 交付概览说明
└── SHA256SUMS                          # 全文件 SHA256 完整性校验清单
```

---

## 三、一键复现命令速查

### 第一题复现（在海光 DCU 容器中）：
```bash
export CONTEST_CODE_DIR=/组委会提供的完整评测目录/第一题_4/code
export MODEL_PATH=/组委会提供的模型目录/Qwen2.5-1.5B-Instruct
cd 1107最终交付包/261107最终P1交付包
bash run.sh                                                           # 官方正式模式评测
bash run.sh --formal --policy "$CONTEST_CODE_DIR/config/practice_policy.json"  # 练习阈值下正式评测
```

### 第二题复现（在海光 DCU 容器中）：

**标准提交包复现：**
```bash
cd 1107最终交付包/261107最终P2交付包/2_编译脚本/
make
./test_spmm           # 运行官方基础正确性验证
```

**完整包全量 18 项与 50 次性能基准复现：**
```bash
cd 1107最终交付包/261107最终P2交付包/supporting/
bash run_all.sh       # 一键编译并评测全部 18 项用例与 50 次性能基准（总耗时 1.431 ms, 7.24x）
```
