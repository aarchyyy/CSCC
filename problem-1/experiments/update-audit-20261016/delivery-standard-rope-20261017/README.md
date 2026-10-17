# 第一题更新检查与独立候选验证

报告日期：2026-10-17，实验跨越 2026-10-16 至 2026-10-17。新版生成语义修复后，原冻结实现按其默认 legacy 语义、关闭 Graph 的隔离单条对照为 **0/10**；切换 standard 的原动态单条路径为 **10/10**。这里计数是 token 序列一致数，不是回答内容准确率；前者也不是原生产默认 Graph 路径的新实测。保留原 RoPE 数学、双路 Graph、metadata-only KV 和通用 Prefill Graph 的独立候选通过 **44 项输出/配置门槛与 6 次完整新版 evaluate**。生产目录尚未安装候选，旧交付物保留。

## 更新修复了什么

旧 baseline 丢掉 prefill 已产生的第一个输出 token，首 token 为 EOS 时还继续 decode；新版先记录首 token，再执行至多 `max_new_tokens-1` 次 decode。标准参考改由 Transformers `model.generate` 独立生成，显式关闭采样和 repetition penalty；增加模型/数据/软件/设备指纹，拒绝旧格式或环境不匹配的参考。TPOT 分母改为后续 token 数 `max(len(tokens)-1,0)`，并增加首个错误 token 的诊断。

因此旧实现不能原样沿用新参考。RoPE、双路缓存和图回放本身仍可复用，迁移需要修正默认语义与 Prefill Graph 首 token/步数处理。此次在独立目录生成了 schema2 新参考，未覆盖生产数据或旧参考。

## 新版三轮结果

以下全部来自同一新版评测口径，每个版本三个独立进程；顺序为 baseline→候选 / 候选→baseline / baseline→候选。每次实际 A10、B 顺序10/批量10、C3，无 OOM、退出 0。

- TTFT 首 token 延迟：新版 baseline 50.904286 → 候选 42.591918 ms，中位数相对变化为降低 16.329407%，加速比 1.195163×。
- TPOT 后续每 token 延迟：新版 baseline 48.442304 → 候选 31.322604 ms，中位数相对变化为降低 35.340393%，加速比 1.546561×。
- Prefill 吞吐：新版 baseline 206.269468 → 候选 246.525645 tokens/s，中位数相对变化为提高 19.516304%，加速比 1.195163×。
- Decode 批处理吞吐：新版 baseline 20.607636 → 候选 48.419885 tokens/s，中位数相对变化为提高 134.960886%，加速比 2.349609×。

三轮范围和逐对幅度见 [完整验证报告](validation-report.md)。这些是本次环境中的重复实测，不是组委会统一复测排名，也没有归一化总分。旧 10 月 11 日成绩使用 legacy 输出及旧 TPOT 口径，不能与上述数字直接计算新旧增益。

## 是否出现新的更好方案

另用 standard 语义、关闭 Graph、保留真实 batch4 和原数值保护，执行了一次独立筛查。B10 共输出 1280 tokens，完整 generate_batch API 墙钟 63.883728 s，复算吞吐 20.036401 tokens/s；实际 chunk 调用证明存在 batch4，回退统计为 `{"decode_replays": 10, "prefill_replays": 0, "replayed": 10, "requests": 10}`。计时包含 tokenizer、数值保护、重算及 chunk 观察开销；没有将这次筛查混入任何三轮中位数。筛查吞吐计时前只执行A10，而主Graph完整evaluate在批量吞吐前还执行B10顺序生成；预热路径和设备状态不同，筛查与Graph中位数的大小比较仅作探索线索，不能当作严格配对加速比。 A10、B10 完整 token 对照及 C3 无 OOM 筛查通过。该路径通过本次输出筛查，但单次吞吐没有超过 Graph 三轮中位数。当前没有足够证据接入它；一次筛查不能证明所有真实 batch 方案都不如 Graph。

另有一个源码上确定的新覆盖机会：容量192、输出128时，legacy 只支持 prompt≤64，standard 支持 prompt≤65。65-token 输入仍使用 eager prefill，但后续127次 decode 可以进入现有 Graph。本轮检查了64/65×3及190×3/4容量门槛；没有真实65×128的专项配对性能测量，不宣称该形状已获得收益。

## 候选包与当前状态

已生成 `standard-rope-candidate-20261017.zip`，内含 `submission/` 下完整七文件、README、source-manifest 和本次 validation-report。七文件均与本轮取回的远程候选逐字节一致。生产目录未安装；这是可复核候选包，不是已向组委会提交的材料。

本次只改变 `native_027.py` 和 `candidate_support.py`，其余五文件保持原字节。`submission.py` 的 SHA256 仍为 `6921871189594600b66753d8d6c0704c182ff5c50c9374b191254cb8ff305a00`，单看入口哈希不能区分新旧版本；部署必须使用整套七文件与完整 manifest。不要只上传入口，也不要混用旧 support/native。候选依赖已有 HIP/Transformers 环境及目标架构匹配的 RoPE 库。

## 可核验来源

- [最终独立复算 JSON](<../independent-results-audit.json>)
- [真实 batch 单次筛查 JSON](<../remote-evidence/evidence/standard-real-batch-screen.json>)
- [完整 execution 记录](<../remote-evidence/logs/execution.json>)
- [44 项候选门槛及完整输出](<../remote-evidence/evidence/gates-adapted.json>)
- [容量覆盖源码推导](<../capacity-opportunity.md>)
- [更新 diff 与源码说明](<../diff-audit/source_diff_report.md>)
