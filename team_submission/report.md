# 第一题推理优化交付报告（20261114，精确结果规约）

## 方法与接口

依据《第一题_4》，加载评测器传入的 Qwen2.5-1.5B-Instruct 本地原始权重，使用 FP16、SDPA MATH、原文 tokenizer 编码和纯 argmax。首 token 来自 Prefill 最后位置；保存 EOS 后停止，否则执行规定的256输出预算。不改权重、不量化、不套聊天模板、不截断输入。长输入分块保留全部历史KV与全局位置，各次模型前向均检查 logits。

继承 df93243 的 RoPE、单 token QKV/MLP、MLP 两项预加载及四通道 Graph 实现。MLP 预加载仍保留六次显式 fmaf、原64-lane规约与half舍入顺序。通道分别持有KV、流和结果缓冲，Decode容量300，短 Prefill 图宽1..64；超出支持范围走原动态路径。批量输出保持输入顺序。

本轮唯一新增优化是 Decode logits 的结果规约（`logits_reduce.hip`）。对同卡连续 FP16 `(1,1,151936)`，两级HIP规约同时计算最大值的最小原始索引和全部元素的 finite AND，并写入 token、连续 int64 的 `(ID, finite)` 记录与下一位置。只进行比较和布尔规约，没有浮点求和；最大值并列（含正负零）选择最小索引。NaN只在内部比较中用哨兵占位，原 logits 不改写，finite 必为假；Host同步传回结果后抛出 `FloatingPointError`，不会把该token当作正常输出。其他形状保留原Torch实现，Prefill不接入新规约。

默认 `FUSED_LOGITS=1`，可设0回退原规约；图捕获后改变开关不能改变已捕获图。默认且要求 `REPLAY_CHUNK=1`，每次前向完成检查后才继续下一次前向，单请求EOS无Decode过冲。检查与结果传回均在请求计时内。其他通道可完成独立请求，异常并非整批全局取消。

## 环境与构建

实测为海光BW，`gfx936:sramecc+:xnack-`，约64 GiB；Ubuntu22.04、DTK25.04、Python3.10.16、PyTorch2.4.1、HIP6.1.25065、Transformers4.46.3、tokenizers0.20.3。模型revision为`989aa7980e4cf806f80c7fef2b1adb7bc71aa306`，权重SHA256与题包一致，完整环境、模型和评测文件指纹见`evidence/logits_full3.json`。

`run.sh`自动从随包源码构建RoPE和MLP库，然后调用外部完整官方评测目录。新增规约通过`candidate_support.construct`在模型图捕获前使用`/opt/dtk/bin/hipcc`编译到临时可写目录，采用`-O3 -fno-fast-math -ffp-contract=off`，CDLL及临时目录存活至operator释放。所有运行依赖与源码在`submission/`内，资源按文件位置定位；使用平台已有torch、transformers及Python标准库ctypes，不执行pip升级，不读取开发目录或测试数据。直接Python入口的预编译RoPE/MLP需匹配目标架构，跨卡应先运行构建脚本。

图池准备和模型加载在请求指标计时外；本次默认构造记录约320.60秒。这不是完整进程耗时或冷启动性能。PyTorch峰值显存不含所有外部运行时分配。

## 正确性与边界验证

使用未经修改的官方`eval.evaluate`与`eval.metrics`，测试驱动调用其`run_once/final_status`等接口；三轮均为完整256输出预算、formal执行模式配合0.98练习策略。每轮A单条/批量各10/10，C四条位置匹配率均为1.0，无OOM。正式C阈值仍为null，以上是练习验收，不代表正式通过或任意输入证明。

规约独立168组测试及三种position模式通过，覆盖并列、正负零、NaN/Inf和词表边界；补充45组通过，组合覆盖全部65536种FP16原始位型，并含决定argmax的次正规数测试。这不是穷举任意向量组合。最终交付推理源码的真实Qwen故障注入六项通过：在测试专用lm_head hook的Prefill、首次Decode、第三次Decode注入NaN/Inf，均抛错，模型前向计数恰停在1/2/4。测试使用小容量Decode图及eager Prefill，不能扩大为所有位置、所有路径的注入覆盖。

同模型交替实验的全部B单条和批量完整输出在内存逐token相同，凭证只保存hash和计数。新增规约没有引入已测B输出差异。起点融合MLP相对旧“拼接线性投影+独立激活”对照的历史B分叉仍是继承风险，见`evidence/history/history_mlp_paired_b_20261111.json`；当前A/C通过不能消除任意输入的浮点边界风险。

## 性能与消融

默认最终源码独立三轮中位数：TTFT **11.45230 ms**，TPOT **7.77332 ms**，Prefill **916.8461 token/s**，Decode **179.1534 token/s**；C进程PyTorch峰值已分配显存中位数 **5797.7788 MiB**。三轮Decode分别为 **179.1534、197.0511、178.6088 token/s**，全部保留，不能用后面的配对中位数替代此成绩。

固定真实模型单步筛查在相同prefix/位置恢复后，每组100次图回放、八轮ABBA BAAB：原规约 **7.75312 ms**，融合规约 **7.65756 ms**，耗时下降 **1.23%**；token、finite和position一致。这是实验开关版的固定单步，不是正式TPOT或批吞吐成绩。最终默认版另有完整三轮、配对和故障注入的源码绑定。

最终默认版与df93243原规约在同一个模型、同一组权重上分别捕获四通道图池，按ABBA BAAB交替八轮，每组四轮，每轮公开B的10条均执行完整256预算单条及批量接口。每组采用四轮中位数，结果如下：

- TTFT：原规约 **11.39335 ms**，融合规约 **11.34820 ms**。
- TPOT：原规约 **7.97922 ms**，融合规约 **7.88588 ms**，下降 **1.17%**。
- Prefill：原规约 **921.5924 token/s**，融合规约 **925.2573 token/s**。
- Decode：原规约 **177.6040 token/s**，融合规约 **196.6002 token/s**，提高 **10.70%**。

这里的Decode沿用官方批量墙钟口径，包含Prefill与调度。候选四轮Decode范围196.4268..196.7438，对照177.3193..177.9347；完整三轮、固定单步和此同进程比较的驻留图池及调度条件不同。批量收益明显大于固定单步收益，且独立三轮有慢轮，原因未定位；不能宣称任意运行都稳定提高10.70%，也不据TTFT/Prefill的小幅变化主张独立收益。历史其他会话成绩不用于本轮因果对照。

本轮预先固定的工程准入条件为：全部正确性门禁通过，配对Decode中位数提高超过1%，TPOT下降超过0.5%。本候选满足该条件并接入独立优化分支；该工程标准不等于统计显著性检验或官方规则。

其他候选均未接入：短Prefill QKV、MLP及其组合存在公开或自备边界分叉；小宽度MLP的420对投影比较有168对未逐位一致；自定义down_proj和o_proj虽有孤立加速、公开A相同，均新增两条B序列分叉，未通过本轮额外的“不新增B分叉”保守门禁。官方B主要用于性能和结构检查，不能据此称它们违反官方B精度规则。

## 凭证与复现

`evidence/`含默认三轮、配对、单步、168组、45组、最终源码故障记录及独立复算；`evidence/history/`仅为历史起点说明。实测源码主文件SHA256为`c01dcacb83f8eb9962c590c1a84ac8ff8a5309b3c11a8df4aedd88f62e6b82ec`，规约HIP为`11be3e992b1d05ef5e47e2645d37b69b06d33edce66627f92c3600189e66f814`。测试时源码清单保留在`evidence/test-source-manifest.json`；打包仅更新`submission/source-manifest.json`的状态说明，全部推理源码、构建脚本和已测库逐字节不变。包内清单与校验结果见`evidence/manifest.json`和`evidence/package_validation.json`。

测试驱动、筛查负结果及自备校准来源保留在仓库`problem-1/experiments/20261114-blueprint/`，不是运行依赖。最终包不携带官方评测器、A/B/C输入、完整参考token、模型权重或缓存。组委会应使用其受保护副本复测，结果以统一卡型和规则为准；其他卡型/软件组合需重新验证。

```bash
export CONTEST_CODE_DIR=/组委会提供的完整评测工作目录/code
export MODEL_PATH=/组委会指定的模型目录/Qwen2.5-1.5B-Instruct
cd team_submission
bash run.sh --formal --policy "$CONTEST_CODE_DIR/config/practice_policy.json"
```

正式阈值下发后，由组委会使用正式policy复测。无`--policy`时使用其默认正式规则，阈值null将拒绝运行，不应自行改阈值或生成参考。
