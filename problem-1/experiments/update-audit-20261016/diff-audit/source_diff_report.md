# 第一题更新文件：只读差异核查

核查对象：`CSCC/第一题更新文件`，旧官方源采用 `第二次测试/补充/(小)第一题/code`。该旧 `evaluate.py` 与此前正式冻结验收留存的 `第一小题/实验/20261011-final-validation/deployment/eval/evaluate.py` 逐字节相同。`第二次测试/第一题/code` 是另一版本，不能混用。

本核查没有修改官方文件、冻结提交、数据或参考答案；只在本独立实验目录新增文件，没有运行任何远程账号。更新目录共 9 个文件，全部相对对应旧文件发生变化。更新包没有 data、models、check_env.py、requirements.txt 等完整环境材料，因此应作为原包的覆盖补丁理解，不能把没有附带的文件误称为删除。

## 修复与行为变化

1. **丢失首个输出 token，以及首 token 为 EOS 时继续错误生成。**
   - 更新：`code/baseline/baseline.py:66-79` 和 `code/submission/example_submission.py:59-72`。
   - 旧代码先完成 prefill 得到 `next_id`，未追加便再次 forward，故返回从第二个候选 token 开始。旧代码首步 EOS 也未停。
   - 新代码先追加 prefill 的 token，只执行 `max_new_tokens - 1` 次 decode，且在下一次 forward 前检查 EOS。
   - 真实官方方法配合假模型的复现：候选依次 11、12、13、14，要求 3 token；旧返回 `[12,13,14]`、4 次 forward；新返回 `[11,12,13]`、3 次。首候选 EOS=99：旧仍返回后面的 `[12,13,14]`、4 次；新返回 `[99]`、1 次。
   - 对原优化影响：冻结 `native_027.py:424` 默认仍为 `legacy_baseline`，`637-645` 显式保留旧漏首 token 行为；原样默认不能视为适配新版参考。

2. **参考答案由有同一缺陷的 baseline 自己生成，导致错误实现自证正确。**
   - 更新：`code/eval/evaluate.py:197-240`。
   - 新参考改用独立 `runner.model.generate()`，提取输入之后的新增 token，并显式纯贪心：`do_sample=False`、`temperature/top_p/top_k=None`、`repetition_penalty=1.0`、`use_cache=True`、128 token、tokenizer EOS/PAD。
   - 这同时避免 Qwen generation_config 的采样/重复惩罚默认设置污染手写原始 logits argmax 口径。旧代码并未用 model.generate，故“此前 baseline 误用了重复惩罚”不成立；这是新增参考实现时显式防止的新偏差。

3. **没有环境/模型/数据来源校验，异设备或旧参考可能被沿用。**
   - 更新：`code/eval/evaluate.py:42-44,105-177,261`；`code/run.sh:84-92`。
   - 参考 schema=2，包含生成器版本、128 token、轻量模型清单指纹、A 数据文件 SHA256、Torch/Transformers/HIP 版本、DCU 名称、FP16。旧参考缺 metadata 或任一字段不同都会报错。
   - baseline 每次运行都会先重建本地参考，提交运行只检查文件存在并由 evaluate 校验来源。
   - “模型指纹”是配置内容加 safetensors 文件名与大小，不是完整权重哈希；也没有 tokenizer.json 全内容、DTK/驱动版本等所有环境信息。它是防止常见误用的轻量保护，不能称所有模型/环境内容均受完整哈希校验。

4. **TPOT 的输出计数与标准首 token 计时不一致。**
   - 更新：`code/eval/metrics.py:79-89`。
   - 分子仍为 `sum(total_s - ttft_s)`，分母由所有输出 token 数改为 `sum(max(n_tok - 1, 0))`，因为首 token 已包含于 prefill/TTFT。
   - 同样 4 个输出 token、TTFT 0.1 秒、总时长 0.4 秒，旧算 75 ms，新算 100 ms。
   - 对旧数据的边界：旧漏首 token baseline 返回的 N 个 token 本来确实用了 N 次 decode。因此不能简单说旧 baseline 的实际 decode 每步耗时“除错了”，也不能只对旧结果乘 `128/127` 后称新版成绩。生成语义、长度/EOS、forward 次数、参考均变了，必须重测新口径。

5. **正确性失败定位不足。**
   - 更新：`code/eval/metrics.py:38-66`。
   - 新增前 10 条不匹配样本的首个错误 token 下标、expected/actual、参考/输出长度。比较标准仍逐 token 精确一致，并在包含第一个 EOS 的位置截断。

## 四份文档均更新

- `0_学生必读.md:47,54`：baseline 每次在当前设备通过 Transformers 标准贪心重建参考；本地结果只作调试/趋势，排名以统一 DCU/镜像/参考指纹复测为准。
- `1_赛题说明.md:83`：参考记录模型/数据/设备/软件指纹，正式评测使用统一环境参考。
- `2_FAQ.md:69,73`：修正本地分数即排名的说法；INT8/INT4 也需要最终 token 一致，环境不匹配直接报错，不归为选手输出错误。
- `3_提交接口约定.md:86`：明文要求 prefill 最后 logit 的 token 是首输出，不得漏掉；与统一环境 Transformers 标准贪心一致。

## 更新包仍存在的文档错误

`3_提交接口约定.md:59-67` 的“完整示例”未更新，仍是先 decode 再记录的旧漏首 token 算法，与同文件第 86 行和已修复的可执行 baseline/example 文件矛盾。它没有在这次包中被修复。实际提交应遵循修复后的可执行基线和第 86 行约定。

## 原优化保留与下一步边界

- `TOKEN_SEMANTICS=standard` 的动态路径已存在于冻结实现，可先独立验证其单条/批量对新参考的完整序列一致性。
- 直接切 standard 会改变默认优化配置：`native_027.py:429-440` 关闭 Graph、lane 默认从 2 变 1、清 KV 默认开启；prefill graph 构造器 `179-181` 及 runner `436-447` 只允许 legacy。故不能把切 standard 解释为原两路 Prefill+Decode Graph 的性能全部保留。
- Decode prefix graph 本身 `133-170` 已有 standard 分支，理论上可探索标准语义下的两路图；PrefillGraphBank 的生成也需要适配首 token/步骤/EOS。必须在独立副本做，不改冻结 native，因为 `candidate_support.py` 检查其固定 SHA。
- 少一个 decode forward 是修正带来的确定工作量减少；吞吐是否更高、最佳路数是否改变、真实批处理/算子是否胜出，都需要更新口径下的独立正确性和同条件测量，CPU 假模型不能证明 DCU 性能。

## 复现

```bash
PYTHONDONTWRITEBYTECODE=1 python3 CSCC/problem-1/experiments/update-audit-20261016/diff-audit/reproduce_baseline_fix.py
```

执行旧/新未修改 `BaselineRunner.generate`，只替换 torch/transformers 导入依赖与模型/张量，并绕过加载模型的构造函数。5 个边界生成案例、1 个真实 metrics TPOT 对比、1 个真实 metrics 首错定位检查通过。结果见 `cpu-control-flow.json`。这属于控制流证据，不代表真实模型数值正确性或 DCU 运行/性能验证。
