# P1 第二轮综合深度优化交接文档（HANDOFF）

## 1. 评测完成状态
- **评测时间**：2026-10-24T11:18:18Z
- **门禁状态**：`ADAPTED_ALL_CORRECTNESS_GATES_PASS`（44/44 门禁全绿，10/10 Token 匹配，0-ULP 严格等价）
- **基准比对测试**：3 轮交替严格同机配对测试（Candidate vs Control 2b5836cd）全部通过。

## 2. 最终实测性能结果（中位数）

| 指标 | 对照组 Control | 候选组 Candidate | 净提速比 | 绝对差值 |
| :--- | :--- | :--- | :--- | :--- |
| **首字延迟 (TTFT)** | 39.43 ms | **36.76 ms** | **1.0728x (+7.28%)** | -2.67 ms |
| **字间延迟 (TPOT)** | 27.92 ms | **24.44 ms** | **1.1424x (+14.24%)** | -3.48 ms |
| **Prefill 吞吐** | 266.27 tok/s | **285.66 tok/s** | **1.0728x (+7.28%)** | +19.39 tok/s |
| **Decode 吞吐** | 51.54 tok/s | **54.33 tok/s** | **1.0543x (+5.43%)** | +2.79 tok/s |

## 3. 产物与哈希校验
- `rope_exact.hip` SHA256: `589c70db193c096c723b8736a8ca4583fd447e8b89632810920f1e7d5defb3f0`
- `rope_exact.so` SHA256: `e4d87f48e93d8ee0c302d64d9bde514d794788212be94968079bd91707713b7a`
- 结果文件：`results/matched_summary.json`
