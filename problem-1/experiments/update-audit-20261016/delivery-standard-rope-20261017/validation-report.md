# 第一题更新完整验证报告

报告日期：2026-10-17，实验跨越 2026-10-16 至 2026-10-17。结论基于最终独立审计 `PASS_INDEPENDENT_GATES_AND_THREE_PAIRED_UPDATED_EVALUATIONS`，共 916 项独立检查；不修改生产实现、旧报告、原数据或原参考。

## 任务更新与失效原因

1. 修复首 token 遗漏：prefill 的末位置 logits 就产生第一个输出。旧脚本把它送入下一次 forward 后才记录输出，导致序列整体少首 token，并在固定128输出下多执行一次 decode。新脚本输出首 token 后只做127次 decode，首 EOS 立即结束。
2. 修复参考构造的共同错误风险：新版使用独立 Transformers 标准生成，明确 `do_sample=False`、`repetition_penalty=1.0` 并清除温度/top-p/top-k 采样处理，避免 Qwen generation_config 干预纯 logits argmax。
3. 增加参考指纹与旧格式拒绝：schema2 绑定模型清单、数据集 SHA、Torch/Transformers/HIP 版本和设备名；模型权重部分是文件名/大小的轻量指纹，不替代本轮额外完整模型 SHA 后检。
4. 修正 TPOT：TTFT 已覆盖首 token，后续延迟应除以 `len(tokens)-1`。metrics 新增错位样本与首错误 token 位置。

更新包 `3_提交接口约定.md` 内的代码片段仍遗留漏首 token 的旧循环，正文已要求不得遗漏。此次以更新 `code/baseline/baseline.py` 与独立标准参考为准。生成语义修复没有放宽最终 token 一致性，旧转置/量化/真实 batch 的精度风险不能视为自动解除。

## 实际兼容性与完整门槛

- 原冻结 legacy 七文件在隔离新参考下：0/10，明确记录为预期不兼容；此观察使用关闭 Graph 的动态路径，定位生成语义问题，不把该次运行当生产原默认 Graph 路径的正确性或性能实测。此处计数是 token 序列一致数，不表示回答内容的准确率。
- 同一原实现切换 standard、关闭 Graph：10/10。说明已有数学计算可继续对齐标准参考；单设该开关会关闭原默认加速配置，因此不能作为保持性能的最终迁移。
- 独立候选：A10 单条10/10，44项门槛全过。包含 B10 批量对 live dynamic singleton 完整 token、C3×256动态回退完整 token、64/65 prefill边界、190×3/4容量边界、0/1/3/16输出、混合/重复请求、敏感输入交换两个owner、首EOS及时停止和恢复、来源前后SHA一致以及 runner/pool关闭。
- C完整 token 对照是本轮 live dynamic 控制，不是官方 C token参考；无OOM门槛通过。模型/原目录由远程完整后检保护，本地独立审计复核已取回的隔离源码/数据/参考，未重读实时远程模型。
- 六次完整新版 evaluate：两个版本各三次，A每次10/10、B顺序10/批量10、C3无OOM；原始stdout进度、PASS、结果JSON/哈希、执行顺序与来源绑定均检查。实际公开输入只有10/10/3，CLI上限50/500/10没有凭空增加数据。
- 本次六个独立评测进程直接调用更新后的 `eval/evaluate.py`；没有执行新版 `run.sh` 的完整包装链，不能把上述验收扩大为 run.sh/check_env 全链已运行通过。

## 环境和参考

- 设备名：`Z200SM_80`；Torch：`2.4.1`；Transformers：`4.46.3`；HIP：`6.1.25065`；dtype：`float16`。
- 标准参考生成器：`transformers.generate.pure_greedy.v2`，最大新token：128；参考SHA：`56a0a5c96551101edda47d62e100234357f045b68116a891468371a7916a9844`。
- 新参考仅存在本轮隔离目录；生产参考和三份原JSONL保持不变。模型与通用图初始化不在原evaluate四项请求指标分母中，初始化代价单列，未自行分摊或删减请求内工作。

## 三轮统计与配对

每项范围为三轮最小…最大；配对改善幅度按“延迟降低/吞吐提高”为正。加速比按“baseline延迟÷候选延迟”或“候选吞吐÷baseline吞吐”。中位数之比与配对改善中位数分别列出，不混为一项。

- TTFT 首 token 延迟：baseline 中位 50.904286 ms，范围 50.895449…51.499321，极差/中位 1.186289%；候选中位 42.591918 ms，范围 42.304046…43.852481，极差/中位 3.635514%；第 1/2/3 对改善幅度 +17.855139% / +13.853068% / +16.314880%，配对改善中位 16.314880%，中位数加速比 1.195163×。
- TPOT 后续每 token 延迟：baseline 中位 48.442304 ms，范围 48.431570…48.473199，极差/中位 0.085934%；候选中位 31.322604 ms，范围 31.110525…31.347301，极差/中位 0.755928%；第 1/2/3 对改善幅度 +35.819122% / +35.289409% / +35.326062%，配对改善中位 35.326062%，中位数加速比 1.546561×。
- Prefill 吞吐：baseline 中位 206.269468 tokens/s，范围 203.886183…206.305282，极差/中位 1.172786%；候选中位 246.525645 tokens/s，范围 239.439134…248.203212，极差/中位 3.555037%；第 1/2/3 对改善幅度 +21.736161% / +16.080744% / +19.495557%，配对改善中位 19.495557%，中位数加速比 1.195163×。
- Decode 批处理吞吐：baseline 中位 20.607636 tokens/s，范围 20.539290…20.659025，极差/中位 0.581019%；候选中位 48.419885 tokens/s，范围 47.810546…49.051418，极差/中位 2.562732%；第 1/2/3 对改善幅度 +138.025441% / +134.376435% / +132.776037%，配对改善中位 134.376435%，中位数加速比 2.349609×。

逐轮原始四项结果和比例保存在独立审计 JSON 的 `measurements`、`pairs` 和 `median_comparisons`。三轮极差只是描述性波动，不是置信区间或统计显著性证明。原 evaluate 只保存聚合性能结果，未输出B逐请求计时行；本地审计将聚合值绑定原始stdout并复算中位数/配对，不能声称从缺失的逐请求行重新计算TTFT/TPOT。

旧10月11日成绩的输出序列、工作步数、参考、TPOT分母与本轮不同；本报告没有将旧值与新值相除。基线同样因修错少执行一次decode，不能把少一次decode称为提交相对基线的新增提速。

## 真实 batch 探索

另用 standard 语义、关闭 Graph、保留真实 batch4 和原数值保护，执行了一次独立筛查。B10 共输出 1280 tokens，完整 generate_batch API 墙钟 63.883728 s，复算吞吐 20.036401 tokens/s；实际 chunk 调用证明存在 batch4，回退统计为 `{"decode_replays": 10, "prefill_replays": 0, "replayed": 10, "requests": 10}`。计时包含 tokenizer、数值保护、重算及 chunk 观察开销；没有将这次筛查混入任何三轮中位数。筛查吞吐计时前只执行A10，而主Graph完整evaluate在批量吞吐前还执行B10顺序生成；预热路径和设备状态不同，筛查与Graph中位数的大小比较仅作探索线索，不能当作严格配对加速比。 A10、B10 完整 token 对照及 C3 无 OOM 筛查通过。该路径通过本次输出筛查，但单次吞吐没有超过 Graph 三轮中位数。当前没有足够证据接入它；一次筛查不能证明所有真实 batch 方案都不如 Graph。

这次筛查不构成另一份三轮正式成绩，也没有替代双路 Graph 候选的取舍。若筛查为PROMISING，下一步仍需固定实现、正确性与来源门槛，以及三个独立进程配对原评测；当前脚本不会自动接入或修改生产。

## 新增容量覆盖与优化空间

固定capacity192和max_new_tokens128：旧语义要128次decode，支持prompt≤64；标准语义只需127次decode，支持prompt≤65。Pool在支持请求中分派65-token输入，PrefillGraphBank没有宽65图时退回原Graph.generate执行eager prefill，再使用编号65…191共127次decode图；缓存最大可见长度正好192，没有访问位置192。

本轮真实门槛检查的是64/65×3与190×3/4，另有伪tensor控制流检查。没有针对真实65×128做专项性能配对，因此只能确认源码覆盖扩展及通用边界验证，不能报该形状的速度。EOS提前结束也不改变supports按最坏步数判断的逻辑。

先前MLP转置在旧A6输出index108出现差异，补回首token后对应index109，仍在128输出范围内；这次更新不会自动消除它。原行gate/up拼接、每8步回传、三路和head分块的旧筛查也不能冒充本轮新增通过方案。现有证据支持迁移保留已验RoPE和双路Graph，并对真实batch线索按门槛继续判断，不宣称已达到硬件极限或已经证明全局最好。

## 文件身份与候选交付

仅 `native_027.py` 与 `candidate_support.py` 改变。原 `submission.py` 的SHA保持 `6921871189594600b66753d8d6c0704c182ff5c50c9374b191254cb8ff305a00`；新native SHA为 `2b5836cdca6cce370b1df0fe6bb440f927d80fac94e060eb08cd0b6bf4f62483`，新support SHA为 `41832356328ec8d0b9313e74eafeb5a7643f68cdd0e524c8b5382d945fefba37`。因此相同入口SHA并不代表整套代码相同，版本身份以完整七文件manifest为准。

候选包为 `standard-rope-candidate-20261017.zip`，包含完整七文件、README、source-manifest及本报告副本。所有七文件均从本地adapted复制，并与取回远程adapted逐字节校验；没有修改旧report.md或旧交付包。生产目录尚未安装候选，新参考仍为隔离副本；没有向组委会提交、发布或声称统一复测排名。

## 原始证据

- [最终独立复算 JSON](<../independent-results-audit.json>)
- [真实 batch 单次筛查 JSON](<../remote-evidence/evidence/standard-real-batch-screen.json>)
- [完整 execution 记录](<../remote-evidence/logs/execution.json>)
- [44 项候选门槛及完整输出](<../remote-evidence/evidence/gates-adapted.json>)
- [容量覆盖源码推导](<../capacity-opportunity.md>)
- [更新 diff 与源码说明](<../diff-audit/source_diff_report.md>)
