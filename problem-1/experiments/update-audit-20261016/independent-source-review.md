# 第一题更新：独立源码审查

本审查于 2026-10-16 阅读当前更新包、当前七文件 RoPE 实现，以及 `第一小题/实验/20261011-final-validation/README.md` 和已有热点实验后形成。没有修改生产七文件，没有运行远程模型。源码路径以本仓库根目录为基准。

## 更新修复与兼容性

1. `CSCC/第一题更新文件/code/baseline/baseline.py:66-79` 现在记录 prefill logits 对应的首个输出，然后最多执行 `max_new_tokens - 1` 次 decode。旧版漏掉首 token，首 token 为 EOS 时也继续 decode。对非 EOS 的固定 128 输出，旧版实际执行 prefill + 128 decode，新版执行 prefill + 127 decode。
2. 更新 `evaluate.py:197-239` 用 `model.generate` 独立构建标准参考，而非复用手写 baseline.generate；`212-227` 显式使用纯贪心，并清除 Qwen generation_config 的采样与 repetition penalty 影响。`140-177` 记录并检查模型清单、数据、软件与设备指纹，旧参考没有 metadata 会拒绝。模型权重指纹只包含 safetensors 文件名与大小，并非权重内容的完整 SHA（`113-137`），因此不能代替原有完整来源清单。
3. 更新 `metrics.py:83-89` 将 TPOT 分母改为生成数量减 1，与 TTFT 已包括首 token 的含义一致；`25-67` 增加首个错位 token 的诊断。四指标旧值与新值应分开，不直接继承旧 TPOT 或旧加速比。
4. 冻结 `CSCC/problem-1/submission/native_027.py:424-447` 默认仍是 `legacy_baseline`。原样进入新评测会遗漏首 token；即使手设 standard，默认又会关闭 Graph、改成单路和完整 KV 清零。这不表示 RoPE 数值优化失效，表示生成语义与配置需要迁移。
5. 更新材料仍有文档残留：`3_提交接口约定.md:51-67` 的示例仍漏首 token，且未做 DCU 计时同步；同文件 `86` 行正文已要求首 token 不得遗漏。实际适配应以更新 baseline 与独立标准参考为准。

## 独立候选审查

候选：`adapted/native_027.py`，SHA256 `2b5836cdca6cce370b1df0fe6bb440f927d80fac94e060eb08cd0b6bf4f62483`。

`adaptation.diff` 中四个方法发生 AST 变化：`PrefillGraphBank.__init__`、`PrefillGraphBank.generate_encoded`、`ExactPrefixGraphPool.__init__`、`BatchedGreedyRunner.__init__`。其余方法 AST 保持一致。默认改为 standard，并复用双路、metadata-only KV、通用 prefill graph，不改 FP16 数学。

- bank `251-260` 对 standard 使用 count-1 次 decode，先保存 prefill 首 token，且每次 decode 前检查 EOS，符合更新语义。
- 原 Graph `115-117` 的容量判断本来就支持 standard：`width + count - 1 <= 192`。bank 检查和循环现一致；64+129-1=192、65+128-1=192，以及 width=192/count=1 均没有越界。
- KV 位置保持 prefill 写 [0,width)，第一次 decode 写 width。无清零只重置元数据仍依赖每层先覆盖可见位置，首 token 是否返回不影响此条件。
- count=0 由 Graph.supports 拒绝后进入原 dynamic singleton 的零输出早退。不要直接将 count=0 调入 bank。
- 首 EOS 应返回一个 EOS 且不启动 decode。后续 EOS 也在包含 EOS 后停止。
- 保持原 _prefill 的 start/ttft 边界。首 token 的 host .item() 在 TTFT 之后、total 之内，与更新 baseline 相同。模型初始化/图捕获仍在 evaluate 创建 runner 的请求计时外，不能把减少准备时间自动算成四指标收益。
- 如保留显式 legacy 配置用于隔离对照，正式调用必须清理旧环境变量或断言 standard。参考指纹不包含提交端 TOKEN_SEMANTICS，不能自动阻止误配。

`independent_control_review.py` 用 AST 提取候选真实方法，执行 72 项无 Torch 伪 tensor 控制检查，状态 `PASS_CONTROL_FLOW_ONLY`。包括两种语义、count1/0、EOS0/3/8、64/65、容量精确边界、重复请求与长短交替。它不证明真实 GPU graph 捕获、FP16 舍入、标准参考逐 token 或性能通过。

## 更新带来的优化机会与边界

**最有把握的路线是将现有七文件实现迁移到标准语义，保住双路 Graph 与 prefill Graph，然后在新参考下验收。** 单纯设置 TOKEN_SEMANTICS=standard 会关闭原默认加速，因此迁移配置是必要工作。

更新没有放宽逐 token 精度。`2_FAQ.md:73` 明确 INT8/INT4 也必须通过最终 token 序列校验。已有 MLP 转置在 A6 旧输出 index108 出现错 token；将首 token 补回后错位在新 index109，仍在 128 输出范围内，不能因首 token 修复把它当作可接入方案。RoPE 的两次乘法必须分别 FP16 舍入再相加（生产 `rope_exact.hip:26-29`）；不能直接启用 FMA 或 fast-math。

已有同卡数据也不支持直接重开如下路线：

- 三路：历史配对 Decode 中位退步 13.22%（最新 HANDOFF 的历史明确保留）；更新不改并发资源竞争，不能预设三路转好。
- token 每 8 步回传：旧新账号实测只提高 Decode 1.887%，TTFT 退化 2.308%，见 `第一小题/实验/20261008-token-sync/README.md:15-21`。标准首 EOS 需要额外先查首 token，这个实验只能视为以后有需要时的候选，不是本次确定收益。
- MLP 原行拼接：2026-10-11 完整输出通过，但相对 RoPE 增量未超过波动，且 TTFT/Prefill 退步超波动，额外约 1.436 GiB 权重，见 final-validation README `43-53`。
- head 分块：已有唯一 8960 行分块局部仅减 0.867%，完整 FP16 向量有位差异，见 bandwidth-gap README `41-51`。

真实 tensor batching 理论上可提高复用权重，但更新未消除不同矩阵形状/累加顺序的逐 token 风险。当前双路仍是两个 singleton forward；不能把改为标准语义描述为新增真正 tensor batch。只有新标准参考、A/B 单批完整一致、C 无 OOM 与配对原评测均通过，才可以将候选结论升级成已验收优化。

模型每条固定128输出自然少算1次decode，基线也发生相同减少。它是修错后的工作量变化，不能当作提交相对基线的新加速。
