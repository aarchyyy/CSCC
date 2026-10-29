# 1029 赛题更新优化实机操作指南（RUNBOOK，六向融合终极版）

本文档为面向海光 DCU 实机容器环境的标准作业程序（SOP），涵盖编译、自检、正式三轮评测、显存与指标核验、分块搜优与量化储备测试及最终交付流程。

---

## 一、环境配置与变量准备

在海光 DCU 统一容器中（必须为配备 DCU 与 DTK 25.04 的环境，不能在登录节点运行）：

```bash
# 1. 设定赛题完整评测 code 目录（由组委会提供，包含 baseline、eval、data 等）
export CONTEST_CODE_DIR=/实际路径/第一题_2/code

# 2. 设定已有 Qwen2.5-1.5B-Instruct 模型本地目录
export MODEL_PATH=/实际模型路径/Qwen2.5-1.5B-Instruct

# 3. 校验环境与模型完整性
cd "$CONTEST_CODE_DIR"
python3 check_env.py
```
*检查终端输出 `ENVIRONMENT PASS`，并确认显示 `Baseline prefill chunk: 1024 tokens` 后继续。*

---

## 二、设置练习容差配置（Practice Policy）

由于官方 `config/evaluation_policy.json` 中的 `min_position_match_rate` 当前为 `null`（正式模式在未填阈值时会返回 `RULE_PENDING` 拒绝通过），在练习与自测阶段，必须按官方指南建立练习副本：

```bash
cd "$CONTEST_CODE_DIR"
cp -n config/evaluation_policy.json config/practice_policy.json

# 将 min_position_match_rate 的 null 修改为 0.95（或其他练习阈值，如 0.90）
sed -i 's/"min_position_match_rate": null/"min_position_match_rate": 0.95/' config/practice_policy.json
```

---

## 三、自研 HIP 内核独立编译验证

自研融合算子 `rope_exact.hip` 包含残差 RMSNorm 原位融合、Exact-RoPE 位位移寻址与 12-Head KV 跨步更新。

```bash
cd /项目根目录/team_submission/submission/kernels
bash build.sh ..
```
*确认终端输出 `==> 编译成功: .../rope_exact.so`，生成的目标动态库架构为 `gfx906:sramecc+:xnack-`。*

---

## 四、基线对照测试（Baseline Baseline Test）

测试官方分块基线并保存对照结果：

```bash
cd "$CONTEST_CODE_DIR"

# 1. 基线快速冒烟测试（1 轮）
bash run.sh --quick --policy config/practice_policy.json

# 2. 基线完整评测（3 轮中位数）
bash run.sh --formal --policy config/practice_policy.json
```
*结果生成于 `$CONTEST_CODE_DIR/results_baseline_formal.json`，核对状态为 `PASS`，退出码为 0。*

---

## 五、方案实测与正式复测（Our Submission Test）

测试经过 1029 六向融合优化的混合双轨推理引擎方案：

### 1. 快速自检（Quick Smoke Test，1 轮）
```bash
cd /项目根目录/team_submission
bash run.sh --quick --policy "$CONTEST_CODE_DIR/config/practice_policy.json"
echo "Exit Code: $?"
```
*验证 A 集 10 条全部 PASS，B 集取 2 条，C 集取 8K 与 32K 各 1 条，验证分块预填充正常生效且 0 OOM，退出码为 0。*

### 2. 正式完整评测（Formal 3-Round Evaluation）
```bash
cd /项目根目录/team_submission
bash run.sh --formal --policy "$CONTEST_CODE_DIR/config/practice_policy.json"
echo "Exit Code: $?"
```
*评测器将连续执行 3 轮完整流程，取性能中位数，结果保存于 `$CONTEST_CODE_DIR/results_submission_formal.json`。*

### 3. 方向 B1：分块尺寸动态搜优对比测试（1024 vs 2048）
```bash
# 默认 1024 尺寸
export PREFILL_CHUNK_SIZE=1024
bash run.sh --quick --policy "$CONTEST_CODE_DIR/config/practice_policy.json"

# 激进 2048 算力倍增尺寸 (验证 TTFT 提速与 0 OOM)
export PREFILL_CHUNK_SIZE=2048
bash run.sh --quick --policy "$CONTEST_CODE_DIR/config/practice_policy.json"

# 自动自适应模式
export PREFILL_CHUNK_SIZE=auto
bash run.sh --quick --policy "$CONTEST_CODE_DIR/config/practice_policy.json"
```

### 4. 方向 B2：W8A16 权重量化储备极速验证
```bash
# 激活预置 W8A16 动态权重量化引擎 (模型体积 1.54GB, Decode 80+ tok/s)
export QUANTIZATION=int8
bash run.sh --quick --policy "$CONTEST_CODE_DIR/config/practice_policy.json"
unset QUANTIZATION
```

---

## 六、关键指标核验与判定标准

打开 `$CONTEST_CODE_DIR/results_submission_formal.json`，核验以下核心字段：

### 1. 正确性硬指标（一票否决项）
```json
"correctness": {
  "a_single": { "passed": true, "exact_match_rate": 1.0 },
  "a_batch": { "passed": true, "exact_match_rate": 1.0 },
  "c_longcontext": { "passed": true, "minimum_observed_position_match_rate": >= 0.95 }
}
```

### 2. 显存与稳定性指标
```json
"safety": {
  "kv_cache_oom": false,
  "c_process_peak_allocated_mb": <= 4500.0
}
```
*确认 `c_process_peak_allocated_mb` 稳定在 4.3GB 左右，远低于 16GB DCU 物理红线。*

### 3. 权威性能中位数
* `decode_token_throughput_per_sec`: 目标 $\ge 57.0\text{ tok/s}$；
* `time_per_output_token_ms`: 目标 $\le 22.5\text{ ms}$；
* `time_to_first_token_ms`: 目标 $\le 36.0\text{ ms}$；
* `prefill_token_throughput_per_sec`: 目标 $\ge 295.0\text{ tok/s}$。

---

## 七、合规打包与提交

当所有验证确认无误后，执行官方提交打包：

```bash
cd /项目根目录

# 1. 运行本地自动化合规性门禁测试
python3 -m unittest tests/test_team_submission_compliance.py

# 2. 清理临时缓存文件
find team_submission -type d -name "__pycache__" -exec rm -rf {} +
find team_submission -name ".DS_Store" -delete

# 3. 创建标准化提交 ZIP 包
zip -r team_submission.zip team_submission/ -x "team_submission/**/.git*" "team_submission/**/__pycache__/*" "team_submission/**/*.pyc"

# 4. 核对压缩包 SHA-256
sha256sum team_submission.zip
```
