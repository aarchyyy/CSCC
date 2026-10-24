# P2 Round 3 实验运行手册 (RUNBOOK)

## 1. 实验目标
在 Round 2 基础上，执行：
- P2-R3-Opt-1: `dual4` 与 `quad4` 引入 `use_strided` 跨步负载均衡（彻底解决 `wmh22_n384_longtail.bin` 计算倾斜）；
- P2-R3-Opt-2: `csr_wave64_scalar_vector4` 单一内联与标量回退（缩减 3.6KB 机器码，消除 32 个 SGPR 溢出压力）；
- P2-R3-Opt-3: `dual4` 与 `quad4` 尾部不规则列分块 VGPR 瘦身（恢复 SIMD 占用率至 9 waves/SIMD 与 6 waves/SIMD）。

## 2. 远端运行指令
在 DCU 容器内部（`/root/private_data/p2-round3-20261024`）执行：

```bash
cd /root/private_data/p2-round3-20261024

# 1. 运行完整构建、官方 18/18、Stage3 370/370 门禁及 6 轮配对评测
bash run_eval.sh
```

## 3. 产物交付
- 评测结果输出至 `results/` 与 `matched_summary.json`；
- 全量日志输出至 `eval.log`。
