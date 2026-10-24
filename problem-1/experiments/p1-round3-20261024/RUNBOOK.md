# P1 Round 3 实验运行手册 (RUNBOOK)

## 1. 实验目标
在 Round 2 基础上，执行包含：
- P1-R3-Opt-1: 0 显存开销 Decode 步 GEMV 联合打包 (`_packed_gate_up`)
- P1-R3-Opt-2: 12 头专化 `ExactPrefixCache` 与 Strided `kv_update_repeat6_f16`
- P1-R3-Opt-3: 残差相加与层归一化融合算子 (`forward_add_rmsnorm`)
- P1-R3-Opt-4: RoPE (cos, sin) 静态查找表预计算切片
- P1-R3-Opt-5: 分块批量解码图回放与 D2H 传输合并 (`CHUNK = 16`)

## 2. 远端运行指令
在 DCU 容器内部（`/root/private_data/p1-round3-20261024`）执行：

```bash
cd /root/private_data/p1-round3-20261024

# 1. 编译 candidate HIP 动态库
bash candidate/build_rope.sh

# 2. 运行 44-Gate 门禁测试
python3 -u gate_updated.py --mode adapted

# 3. 运行 3 轮配对评测
bash run_eval.sh
```

## 3. 产物交付
- 评测结果输出至 `results/` 与 `matched_summary.json`；
- 门禁日志输出至 `logs/gate_candidate.log`；
- 评测全量日志输出至 `eval.log`。
