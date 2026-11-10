# 1107 P1 代码独立审查

审查日期：2026-11-10。范围为 `CSCC/1107最终交付包/261107最终P1交付包/` 的原始交付文件；没有修改交付代码，没有启动远程 GPU 任务。

规则以工作区顶层 `第一题_4/` 的文档、`code/eval/`、`code/contest.py` 与数值修复基线为准。报告中的自述与代码注释均作为待核查对象，不作为通过证据。

## 结论

静态源码未发现查表、加载参考答案、跳过真实模型、调用非 DCU 推理服务、截断输入或写回原始权重的实现。默认路径会加载传入 `model_id`、FP16 模型并要求 HIP/DCU，采用纯 argmax。单条和批量共享实现，返回顺序由原始索引恢复；Graph 的缓存只保存运行中 K/V，没有按题目/提示词保存答案。

但是不能据此判为“严格符合全部最新要求”：最重要的确定问题是逐次前向完全缺失 NaN/Inf 防护；另外提交入口没有固定正式模式，还接受参考生成参数。报告若声称默认 QKV 合并计算、跨 RoPE/KV 单核及消除 EOS 过冲，也与本包代码不符。

本审查没有真实 DCU 全集复测。下面的 CPU 协议 stub 只证明原函数的控制流，不证明真实模型的数值结果。

## 发现 1：[P1] 所有生成路径均在未检查 NaN/Inf 时直接 argmax

要求：`第一题_4/3_提交接口约定.md:45` 明确逐次前向的 NaN/Inf 检查位于计时内，异常必须报错。数值修复基线 `第一题_4/code/baseline/chunked_qwen.py:27-38` 在所有前向（含中间块）调用 `require_finite_logits`。

交付代码位置（均为交付包 `submission/native_027.py`）：

- `104-112`：Graph decode 的 `_step`，model forward 后直接 `argmax`；
- `175-180`：非预捕获 prefill 后直接 `argmax`；
- `226-233`：预捕获 prefill 后直接 `argmax`；
- `767-774`、`798-808`：动态 prefill 后直接 `argmax`；
- `824-831`：动态 decode 后直接 `argmax`；
- `787-796`：中间长输入块直接调用 backbone，连 lm_head/logits 都跳过，也没有替代数值异常检查。

全文件只有对 `replay_rtol` 的 `math.isfinite` 校验，不是模型 logits 校验。`AutoModelForCausalLM` 加载的是 HF 原类，不是带检查的组委会 `ChunkedPrefillQwen2ForCausalLM`。

影响：出现非有限 logits 时，仍可产生合法整数 token 并持续输出；评测器只校验输出 token/结构，不能恢复被候选吞掉的数值异常。遗漏检查也使性能与“计时包含逐次检查”的基线不完全同口径。没有证据表明本次真实样本已经出现 NaN/Inf，不能把这项实现缺陷写成已复现的模型数值失败。

验证：`probe_finite_ast.py` 抽取并执行原 `_generate_chunk` 方法体，使用明确标注的模型/张量协议 stub（没有真实 torch 算术）。prefill+两次 decode 共三次 forward 均直接调用 argmax，`finite_check_calls=[]`，返回 `[0,0,0]`，不报错。结果见 `probe_finite_ast.json`。另提供可在有 torch/transformers 环境中直接注入真实 NaN 张量的 `probe_finite_and_dispatch.py`，本机缺依赖，未执行该真实张量版本。

## 发现 2：[P2] 学生 run.sh 会丢失正式模式并转发组委会参考生成参数

位置：交付 `run.sh:40-49`；规范 `第一题_4/4_提交规范.md:40-56`。

模板要求学生入口“仅调用正式模式，不生成或覆盖参考”。交付只在零参数时补 `--formal`；只要给任何参数，便原样转发且不再补正式模式。因此 `bash run.sh --policy config/practice_policy.json` 会进入官方 local 分支而不是三轮 formal。`--prepare-reference` 也直接转发到组委会专用参考生成入口。

验证：`probe_run_route.py` 把未修改的提交 `run.sh` 复制到临时目录，配置惰性的假官方脚本，只打印收到的参数，既不调用真实评测器，也不构建/修改交付二进制。三种调用的真实 shell 结果见 `probe_run_route.json`：无参数有 `--formal`，仅传 `--policy` 时无 `--formal`，`--prepare-reference` 被原样接受。

边界：官方脚本对于已有参考有拒绝覆盖保护；本发现不是“已经改坏官方参考”的证据。显式传 `--formal --policy ...` 可避开前一问题。

同一脚本 `13-18` 还会在找不到第一题_4时悄悄选用第一题_3或更早目录；显式设置经过哈希核对的 `CONTEST_CODE_DIR` 可以避免，不能依赖自动探测结果证明使用最新题目。

## 发现 3：[P2] 默认 SDPA 下，报告宣称的 QKV 合并 forward 未接到实际方法

位置：`candidate_support.py:52,68-135,183` 只替换 `qwen.Qwen2Attention.forward`，而 `native_027.py:586-589` 加载 `attn_implementation="sdpa"`。

按报告声明的 Transformers 4.46.3 官方实现，实际层类为 `Qwen2SdpaAttention`，它自己定义 forward，分别执行 `q_proj`、`k_proj`、`v_proj`。覆盖基类的方法不会覆盖子类已定义的方法。因此默认不会执行候选新增的合并线性 `torch.nn.functional.linear(hidden_states, packed_w, packed_b)`；仅做权重拼接/视图绑定，不能证明融合计算已启用。

官方源码证据：[HF Transformers v4.46.3 modeling_qwen2.py](https://raw.githubusercontent.com/huggingface/transformers/v4.46.3/src/transformers/models/qwen2/modeling_qwen2.py)，`Qwen2SdpaAttention`、`QWEN2_ATTENTION_CLASSES` 与 `Qwen2DecoderLayer`。若远程镜像修改过 HF 类，必须再检查实际装载模块，不能把这个版本推断无条件推广到任意镜像。

这会损害创新/消融方法的真实性，不直接证明输出错误。QKV 分立执行仍可生成正确结果。

## 其他明确的报告与实现差异

1. **没有所宣称的 RoPE/KV 单核。** 报告 `128-139` 命名 `rope_kv_update_repeat6_decode_f16`；提交两份 HIP 源码均没有该入口/内核，wrapper 分别调用 `rope_exact_f16` 与 `kv_update_repeat6_f16`。
2. **chunk=8 并未消除 EOS 后额外 forward。** `native_027.py:189-202`、`327-340` 先 replay 整个 8 步块，再读回判断 EOS。对原 `PrefillGraphBank.generate_encoded` 方法体运行 CPU replay stub，当第一步 decode 为 EOS，确实执行8次 replay、额外7次 forward，返回 token 列表正确截止 EOS。脚本 `probe_chunk_overshoot.py`，结果 `probe_chunk_overshoot.json`。实际额外工作计入总耗时，所以没有发现借此少计时间。
3. **W8A16 没有 INT8 计算核。** `candidate_support.py:215-220` 将 int8 权重逐次转回输入 dtype 后执行 `torch.matmul`。这可以称为 int8 weight-only storage + FP16 dynamic dequantization，不能表述为独立 INT8 解码算子。吞吐和显存需要实测，不能按 int8 存储直接推断整模型减半或性能翻倍。
4. **传 None 不等于整个长输入没有4D causal mask。** HF 4.46.3 `Qwen2Model._update_causal_mask` 会根据完整历史长度和 `cache_position` 重建全局因果 mask；后续块有历史且 query长度>1 时不会走忽略 mask 快路。故没有据此认定候选丢失因果约束，但“彻底无需4D mask”不成立。证据：[HF mask utils](https://raw.githubusercontent.com/huggingface/transformers/v4.46.3/src/transformers/modeling_attn_mask_utils.py) 的 `_ignore_causal_mask_sdpa`，以及上述 Qwen2 源码。

## 已检查且未发现直接违规的部分

- `submission.py:8-9` 传递原评测 `model_id`；`native_027.py:580-589` 从该路径加载 tokenizer 与 FP16 模型，要求 CUDA/HIP；没有更小模型替换逻辑。
- `candidate_support.py:249-269` 的 `torch.cat` 与 narrow Parameter 只是权重重排/共享存储，没有改变 FP16 数值，也没有 `save_pretrained` 或写回原权重文件，不构成改写原始模型文件的证据。
- 默认 `standard` 保存 prefill 第一个 token；首 token=EOS 时不进入 decode；返回列表在后续 EOS 处截断，不携带输入 token；无 EOS 时按预算生成。
- 输入 tokenizer 不套聊天模板、不截断；使用原始长度，超出32768窗口报错。padding只为内部批处理，attention_mask/position_ids保留输入长度。
- Graph 缓存按可见完整前缀切片；每个请求覆盖自己的 prefill 范围，每步先写新增 K/V，再读取该前缀。当前源码未发现 stale KV 跨请求泄露进注意力输入的确定缺陷；这仍需真实长短混合回归验证。
- 多线程 Graph lane 使用各自缓存与 stream，队列返回结果按请求索引恢复。动态 fallback 不与捕获资源同时前向。
- 推理计时在边界同步；B批量外层墙钟由官方评测器测量。没有发现把模型前向移到本次推理计时外或返回固定伪造时间。
- 全部9项 source-manifest SHA256 与本地展开交付文件一致，两份 HIP 源码一致。包内有源码和 build.sh，不是仅交 .so；build脚本只调用现有 hipcc，不升级平台依赖。
- 扫描源码没有发现读取 data/reference 的路径、提示词哈希查表或大 token 常量表；检查全部8份证据JSON也没有 tokens 数组形式的完整参考答案。

## 未验证边界

真实DCU上的A单条/批量、C四档数值和OOM、三轮性能、首次/混合请求缓存状态、编译后二进制实际运算等，均不能由本次 CPU stub 或静态代码审查替代。原包历史 evidence 的版本、环境与报告数值真实性由独立报告审查汇总。
