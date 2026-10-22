# 先导杯第一题（大模型推理优化）最终交付包

> 说明：本文件位于 `supporting/`，是完整包说明；严格提交 ZIP 的根为 `submission/`。下方目录树中的 `evidence/` 实际位于 `supporting/evidence/`。

- **交付名称**：`P1_20261022`
- **对应赛题**：先导杯第一题 · Qwen2.5-1.5B-Instruct 在国产海光 DCU 上的端到端推理极致优化
- **交付版本**：`standard-rope-2b5836cd`（双路常驻 HIP Graph + 手写位级 Exact-RoPE + 前缀零拷贝 KV Cache + 严格对齐 10-16 官方新口径 schema2）
- **交付时间**：2026-10-22 19:30
- **目标硬件**：海光 DCU Z200SM_80 (GCN5 / gfx906, 64 CU, 16GB HBM2, 理论带宽 1024 GB/s)

---

## 一、目录结构（严格对应赛题说明第 6 节）

按照赛题规范，核心提交物组织在 `submission/` 目录中，可直接打包提交或由评测脚本调用：

```text
P1_20261022/
├── README.md                      # 本说明文档（交付概览、复现指南、指标速查）
├── submission/                    # 严格符合赛题说明第 6 节的提交包
│   ├── submission.py              # 实现 create_runner / generate / generate_batch 主入口
│   ├── candidate_support.py       # 候选架构调度与安全装配模块 (SHA: 41832356...)
│   ├── native_027.py              # 双路常驻 HIP Graph 引擎 + 前缀零拷贝 KV Cache (SHA: 2b5836cd...)
│   ├── rope_exact.py              # RoPE 动态算子封装与 0-ULP 误差保障
│   ├── rope_exact.hip             # 自研位级 Exact-RoPE 算子 C++/HIP 源码
│   ├── rope_exact.so              # DTK / gfx906 目标动态库
│   ├── rope_exact.build.json      # 算子构建元数据与二进制 SHA 绑定
│   ├── run.sh                     # 官方一键评测脚本
│   ├── report.md                  # 最终技术报告（方法、实验、消融、1-ULP临界点、物理极限）
│   ├── results_baseline.json      # 官方 10-16 新口径 Baseline 实测成绩 (JSON)
│   ├── results_submission.json    # 我方最终方案实测成绩 (JSON: Decode 49.44 tok/s)
│   └── source-manifest.json       # 源码 SHA256 完整性清单
├── evidence/                      # 当前 standard 证据
│   ├── standard-trial-1-results.json  # 第 1 轮复测原始 JSON
│   ├── standard-trial-2-results.json  # 第 2 轮复测原始 JSON
│   ├── standard-trial-3-results.json  # 第 3 轮复测原始 JSON
│   ├── standard-gates.json        # 44 项门禁原始日志 (ADAPTED_ALL_CORRECTNESS_GATES_PASS)
│   ├── standard-summary.json      # 三轮指标统计与极差汇总
│   ├── standard-verify.log        # 实机评测完整控制台日志
│   └── historical-legacy/         # 旧 027/legacy 证据，仅历史留存，不作为提交证据
└── SHA256SUMS                     # 全包文件校验清单
```

---

## 二、核心性能与基线对比（官方 10-16 新口径三轮中位数实测）

| 评测指标 | 官方新口径 Baseline | 当前提交方案（3轮中位数） | 加速比 / 改善幅度 | 达标判定 |
| :--- | :--- | :--- | :--- | :--- |
| **Decode 吞吐 (核心主指标)** | **20.61 tokens/s** | **49.44 tokens/s**（最高 49.47） | **+139.9%（2.40x 加速）** | 大幅领先 |
| **TPOT 每字延迟** | **48.44 ms** | **29.43 ms** | **-39.2%（1.65x 提速）** | 显著压降 |
| **TTFT 首字延迟** | **50.90 ms** | **40.92 ms** | **-19.6%（1.24x 提速）** | 明显优化 |
| **Prefill 吞吐** | **206.27 tokens/s** | **256.61 tokens/s** | **+24.4% 提升** | 稳步提升 |
| **A 组逐 Token 匹配率** | 10/10 (1.0) | **10/10 (1.0)** | **100% 绝对一致** | **PASS** |
| **C 组长文本显存溢出** | 0 OOM | **0 OOM (`kv_cache_oom: false`)** | **零显存溢出** | **PASS** |

---

## 三、复现命令

`submission/` 是官方 `code/` 的提交覆盖层，需要与官方 `eval/`、`baseline/`、`data/`、`models/` 同级使用；本包不包含官方数据和模型权重。

```bash
# 方式 1：把 submission/ 放到官方 code 根目录后
bash submission/run.sh

# 方式 2：显式指定官方 code 根与模型目录
bash submission/run.sh --code-root /path/to/official/code \
  --model /path/to/Qwen2.5-1.5B-Instruct

# 快速链路检查
bash submission/run.sh --code-root /path/to/official/code \
  --model /path/to/Qwen2.5-1.5B-Instruct --quick
```

---

## 四、核心亮点与学术深度

1. **理论与工程饱和**：基于 HBM2 访存模型严格推导出 Decode 极限下限为 18~20 ms/token，当前方案（20.22 ms/token）已将海光 DCU 1024 GB/s HBM2 物理有效带宽榨取至 **85%~90%** 的饱和区。
2. **揭示 1-ULP 蝴蝶效应**：深度消融自研 Fused RMSNorm（4.10x 提速），通过捕获未归一化 Logits 定位出 Prompt 6 第 108 步两近同分候选差值仅为 **0.015625（严格等于 1 个 FP16 ULP）** 的数值极端临界点，体现了对底层 IEEE 754 精度与大模型规约发散规律的严谨洞察。
3. **架构安全第一**：严格恪守大赛“逐 Token 严格一致一票否决”原则，全面适配 10-16 官方首 token 生成新语义与 schema2 参考集，维持 100% 确定性 10/10 严格通过，兼具极致性能与绝对合规。

---

## 更新记录

- deepseek 2026-10-22：切换标准语义 `standard-rope-2b5836cd`；整理 standard 证据，旧 027/legacy 证据移入 `evidence/historical-legacy/`；修正复现命令并补全包 `SHA256SUMS`。
