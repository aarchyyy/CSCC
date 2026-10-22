# 先导杯（CSCC）最终交付包

- **交付日期**：2026-10-22
- **硬件平台**：海光 DCU Z200SM_80（GCN5 / gfx906，64 CU，16GB HBM2，1024 GB/s）
- **软件环境**：DTK 25.04，HIP 6.1.25065，PyTorch 2.4.1 (ROCm)

## 一、当前版本

| 交付包 | 源码版本 | 正确性 | 性能 |
|---|---|---|---|
| `P1_20261022` | `standard-rope-2b5836cd`（`native 2b5836…` / `support 418323…`） | 44 项门禁 + 3×10/10，无 OOM | Decode **49.44 tok/s**；TTFT 40.92 ms；TPOT 29.43 ms；Prefill 256.61 tok/s |
| `P2_20261022` | `2fe7a85…`（Quad4 + 标量广播 + NT 写回 + midwidth） | 18/18；Stage3 111 静态 + 56 动态 | 6 项合计 **10.392→1.529 ms（6.80x）**；峰值 15.43x |

## 二、目录

```text
最终交付包/
├── P1_20261022/
│   ├── submission/                 # 严格提交物（12 文件）
│   ├── supporting/                 # README + evidence
│   └── SHA256SUMS
├── P1_20261022.zip                 # 根 P1_20261022/，含 supporting
├── P1_20261022_submission.zip      # 根 submission/
├── P2_20261022/
│   ├── README.md                   # 第 4 项：复现说明
│   ├── 1_源代码/
│   ├── 2_编译脚本/Makefile
│   ├── 3_技术报告/report.pdf
│   ├── 5_性能建模与系统设计/
│   ├── supporting/                 # 数据集/基准/证据/历史/参考脚本
│   └── SHA256SUMS
├── P2_20261022.zip                 # 根 P2_20261022/，含 supporting
├── P2_20261022_submission.zip      # 根 README + 1/2/3/5
├── SELF_VERIFY.md
└── archive/                        # 旧 2610221800 版本
```

`*_submission.zip` 是严格模板提交包；`supporting/` 只在完整包中，不进入 submission ZIP。

## 三、复现

### P1

解压 `P1_20261022_submission.zip` 得到 `submission/`，放入官方 `code/` 根后：

```bash
bash submission/run.sh --quick \
  --code-root /path/to/official/code \
  --model /path/to/Qwen2.5-1.5B-Instruct
```

### P2

严格提交包解压后：

```bash
cd 2_编译脚本
make
```

完整 18/18 + 6 项基准（仅完整包含 supporting）：

```bash
cd P2_20261022/supporting
bash run_all.sh
```

## 四、验证与边界

- **P1**：standard 语义 + schema2；44 项门禁通过；三轮 10/10、无 OOM；旧 027/legacy 证据在 `P1_20261022/supporting/evidence/historical-legacy/`。
- **P2**：官方 18/18 ×3 + 严格布局自检 18/18；Stage3 111/56；midwidth 四项门槛全过；`report.pdf` 4 页，含 6 项基准表与吞吐列。
- **“逼近物理极限/唯一可行”不是本包结论**：85%–90% 与 1058–1263 GB/s 是模型/有效带宽推断，缺少 `rocprof` 计数器；本包是**在已测面板上最佳已验证**。
- 旧 `2610221800` 版本在 `archive/`，不作为提交物。

## 更新记录

- deepseek 2026-10-22：按模板拆分“完整包 / submission 包”；P1 deps 与 source-manifest 不动；P2 收敛为严格 1–5，基准写入 PDF，数据集/证据/历史/CMake/run_all 移入 supporting；重打 4 个 ZIP 并完成自检。
