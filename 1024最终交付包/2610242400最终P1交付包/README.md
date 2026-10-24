# 先导杯第一题（大模型推理优化）1024 终极综合交付包

- **交付名称**：`2610242400最终P1交付包`
- **对应赛题**：先导杯第一题 · Qwen2.5-1.5B-Instruct 在国产海光 DCU 上的端到端推理极致优化
- **交付版本**：`rope-round3-integrated`（0-VRAM Decode GEMV 打包 + 原生 12-Head KV Cache + Fused Add-RMSNorm + 位级 Exact-RoPE + Chunked Replay）
- **交付时间**：2026-10-24 24:00
- **目标硬件**：海光 DCU Z200SM_80 (GCN5 / gfx906, 64 CU, 16GB HBM2, 理论带宽 1024 GB/s)
- **软件环境**：DTK 25.04, HIP 6.1.25065, PyTorch 2.4.1 (ROCm), Transformers 4.46.3

---

## 一、目录结构（严格对应赛题说明第 6 节）

核心提交物遵从规范组织在 `submission/` 目录中，可直接打包提交或由评测脚本调用：

```text
2610242400最终P1交付包/
├── README.md                      # 本说明文档（交付概览、复现指南、指标速查）
├── submission/                    # 严格符合赛题说明第 6 节的提交包
│   ├── submission.py              # 实现 create_runner / generate / generate_batch 主入口
│   ├── candidate_support.py       # 候选架构调度与安全装配模块
│   ├── native_027.py              # 双路常驻 HIP Graph 引擎 + 原生 12-Head KV Cache + Chunked Replay
│   ├── rope_exact.py              # RoPE 动态算子封装与 GEMV 打包/Fused Add-RMSNorm 运行时绑定
│   ├── rope_exact.hip             # 自研位级 Exact-RoPE + Fused Add-RMSNorm + Strided KV C++/HIP 源码
│   ├── rope_exact.so              # DTK / gfx906 目标动态库
│   ├── rope_exact.build.json      # 算子构建元数据与二进制 SHA 绑定
│   ├── run.sh                     # 官方一键评测脚本
│   ├── report.md                  # 最终技术报告（方法、消融、多代对比、Roofline 极限分析）
│   ├── results_baseline.json      # 官方 Baseline 实测成绩 (JSON)
│   ├── results_submission.json    # 我方最终方案实测成绩 (JSON: Decode 57.02 tok/s, TPOT 22.05 ms)
│   └── source-manifest.json       # 源码与产物 SHA256 完整性清单
└── evidence/                      # 真实海光 DCU 上的三轮复测与 44 项门禁原始日志
    ├── candidate_1.json           # 第 1 轮复测原始 JSON
    ├── candidate_2.json           # 第 2 轮复测原始 JSON
    ├── candidate_3.json           # 第 3 轮复测原始 JSON
    ├── control_1.json             # 第 1 轮对照原始 JSON
    ├── control_2.json             # 第 2 轮对照原始 JSON
    ├── control_3.json             # 第 3 轮对照原始 JSON
    ├── matched_summary.json       # 3 轮交替配对统计对比中位数
    └── rope-gates.log             # 44 项严苛门禁校验全绿原始日志
```

---

## 二、核心性能与多代基线对比（三轮配对中位数实测）

| 评测指标 | 原始开源 Baseline | 最终交付对照版 (Control) | 第二轮综合版 (Round 2) | **本次终极综合版 (Round 3)** | **相比交付对照版提升** | **相比开源 Baseline 提升** | 达标判定 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Decode 吞吐 (核心主指标)** | 16.03 tok/s | 51.36 tok/s | 54.33 tok/s | **57.02 tokens/s** 🚀 | **+5.66 tok/s (+11.0%)** 🚀 | **+40.99 tok/s (3.56x)** 🚀 | **大幅超越** |
| **TPOT 每字延迟** | 62.38 ms | 27.77 ms | 24.44 ms | **22.05 ms** 🚀 | **-5.72 ms (1.259x 提速)** 🚀 | **-40.33 ms (2.829x 提速)** 🚀 | **极致压降** |
| **TTFT 首字延迟** | 53.20 ms | 38.94 ms | 36.76 ms | **35.30 ms** 🚀 | **-3.64 ms (1.103x 提速)** | **-17.90 ms (1.507x 提速)** | **显著优化** |
| **Prefill 吞吐** | ~190 tok/s | 269.67 tok/s | 285.66 tok/s | **297.44 tokens/s** 🚀 | **+27.77 tok/s (+10.3%)** | **+107.44 tok/s (+56.5%)** | **大幅提速** |
| **A 组逐 Token 匹配率** | 10/10 PASS | 10/10 PASS | 10/10 PASS | **10/10 PASS** | **100% 绝对一致 (0-ULP)** | **100% 绝对一致 (0-ULP)** | **PASS** |
| **C 组长文本显存溢出** | 0 OOM | 0 OOM | 0 OOM | **0 OOM (`kv_cache_oom: false`)** | **零显存溢出** | **零显存溢出** | **PASS** |
| **44 项门禁全通过** | - | 44/44 PASS | 44/44 PASS | **44/44 PASS (100%)** | **全部合规通过** | **全部合规通过** | **PASS** |

---

## 三、一键复现命令

在统一海光 DCU 容器环境中执行以下命令即可复现全部结果：

```bash
cd submission/

# 1. 快速验证（1~3 分钟，验证环境、模型、提交接口与 44 项门禁）
bash run.sh --quick

# 2. 完整正式评测（输出标准 results_submission.json）
bash run.sh
```
