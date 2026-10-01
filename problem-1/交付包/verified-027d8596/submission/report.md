# 面向海光 DCU 的 Qwen2.5-1.5B 推理优化报告

日期：2026-10-01  
交付版本：`027d8596`，FP16、两路精确前缀 Graph、通用 Prefill Graph。

## 摘要

本方案在保持模型权重和公开基线输出约定的前提下，优化单卡 DCU 上的贪心推理。主要改动是：仅计算末位置词表投影；用固定 KV 存储和精确可见前缀支持逐长度 Decode Graph；让两路请求分别在常驻捕获线程、私有缓存和独立流上执行；对长度 1～64 的输入捕获通用 Prefill Graph。超出图容量的请求沿动态单条路径执行，两个生成接口共用同一实现。

冻结版本经过提供评测器的三次独立进程复测，四项中位数为 TTFT **45.047 ms**、TPOT **31.891 ms**、Prefill **233.090 tokens/s**、Decode **47.493 tokens/s**。与历史基线三轮中位数相比，TTFT 降低 13.39%，TPOT 降低 35.38%，Prefill 提高 15.46%，Decode 达到 2.377 倍。两组测量发生在不同时间，因此这一对比用于描述当前结果相对历史基线的变化；单项方法的依据另由交错消融给出。

实际可用数据为 A/B/C＝10/10/3。每轮原评测 A 单条输出与参考 10/10 一致，C 未发生 OOM；批量输出另有集成门槛验证。两路图准备中位数约 160.193 秒，是需要披露的启动代价。本报告基于已有远程回传记录整理，不新增 DCU 测量，不推算官方得分或排名。

## 1. 任务、环境与基线

任务是实现 `create_runner(model_id)`，返回支持 `generate()` 和 `generate_batch()` 的 runner。输出包含 token 列表、文本、输入长度以及 `ttft_s`、`total_s`。使用比赛账号中的 `Qwen2.5-1.5B-Instruct` 本地模型、FP16 和贪心解码，没有修改权重，也没有量化、蒸馏、裁剪或远程推理。

已有远程检查记录的环境如下。版本来自前后实验的检查输出，默认三轮记录没有逐轮重新打印全部依赖版本。

| 项目 | 实验配置 |
|---|---|
| 设备 | 单卡海光 DCU，运行时设备名 `Z200SM_80` |
| 显存 | SMI 显示总容量 16368 MiB |
| Python | 3.10.16 |
| PyTorch / Transformers | 2.4.1 / 4.46.3 |
| HIP | 6.1.25065 |
| 注意力实现 | PyTorch SDPA，显式选择 `SDPBackend.MATH` |

赛题文字列出 K100/Z100，实际账号记录为上述设备；用户转述的老师回复明确以比赛账号配置为准，因此报告保留真实设备名。已有 vLLM/外部 FlashAttention 路线在初始化推理时出现 `HIP error: invalid device function`，最终方案使用当前账号中验证可运行的 math SDPA，没有升级或重装平台依赖。

公开基线的 `generate_batch()` 顺序调用 `generate()`。其特殊约定是：Prefill 预测出的第一个 token 不加入返回列表，随后继续前向再记录 token；若该首预测为 EOS，也不会立即终止。本方案默认 `TOKEN_SEMANTICS=legacy_baseline`，保留这套行为以对齐既有参考。可选 `standard` 语义没有用于本报告成绩，不能将这些结果解释成标准 Hugging Face 生成语义的验证。

冻结 `submission.py` 的完整 SHA256 为：

```text
027d859684cdba2de8f8987db06493953cae4fc1391c66162eb44879d0788369
```

## 2. 评测数据与统计口径

提供脚本的完整参数为 `seq_limit=50`、`batch_limit=500`、`long_limit=10`、`long_new_tokens=256`，这些参数限制最多读取多少条，不会补足数据。当前文件实际包含 A 正确性 10 条、B 性能 10 条、C 长上下文 3 条。B 的顺序和批量测量均使用全部 10 条，通常生成上限为 128；C 上限为 256。未重新生成数据或参考答案。

统计直接采用原 `eval/metrics.py`。设顺序请求数为 N，第 i 条输入 token 数为 m_i、返回 token 数为 n_i、内部 Prefill 时间为 f_i、内部生成时间为 t_i：

```text
TTFT(ms)       = 1000 × Σf_i / N
TPOT(ms)       = 1000 × Σ(t_i − f_i) / Σn_i
Prefill(tok/s) = Σm_i / Σf_i
Decode(tok/s)  = Σ批量返回token数 / generate_batch完整调用墙钟
```

TPOT 分母沿用脚本的全部返回 token 数，不自行改为 n_i−1。Decode 名称沿用评测器，但其分母包含公共批量 API 内的分词、调度、Prefill、Decode、结果收集和文本解码，并非单独的 Decode kernel 时间。结果中的 `batch_size=10` 表示传入 10 条请求；最终实现同时活跃的图路数最多为 2。

`evaluate.py` 先构造 runner，再进行 A/B/C 请求测量，模型加载和初始化捕获位于四项统计之外。最新计时回复以提供脚本为准，本报告据此保留原统计。请求内部 TTFT 包含缓存 reset/prepare、Prefill 前向或图输入复制及回放、argmax/固定状态写回、结束同步；分词和初始输入张量构造在内部请求时钟之前，与基线的内部计时边界一致。`legacy_baseline` 的 TTFT 是 Prefill 阶段时钟，不是首个实际返回 token 的端到端延迟。批量外部墙钟仍覆盖整个调用，未扣除分派和回退成本。

同一份 B 数据下，TTFT 与 Prefill 由同一个总 Prefill 时间导出。两者是两个评分指标，但不能把它们的改善解释为两个独立瓶颈分别得到验证。

## 3. 优化方法

### 3.1 保留末位置投影与统一生成路径

模型在 `eval()` 和 `torch.inference_mode()` 下执行，各次前向设置 `num_logits_to_keep=1`。Prefill 仍计算完整上下文隐藏状态，只对最后位置做词表投影，减少无用输出投影和临时 logits；这个参数的行为见 [Transformers 4.46.3 Qwen2 源码](https://github.com/huggingface/transformers/blob/v4.46.3/src/transformers/models/qwen2/modeling_qwen2.py)。没有独立消融量化这一改动的贡献。

`generate(prompt)` 委托 `generate_batch([prompt])`，因此单条正确性与批量吞吐使用相同路由。早期张量批处理虽然能提高吞吐，但 FP16 下存在 token 不一致的问题。浮点批量计算与逐条计算不保证逐位相同，参见 [PyTorch 数值精度说明](https://docs.pytorch.org/docs/2.14/notes/numerical_accuracy.html#batched-computations-or-slice-computations)。最终默认通过单请求前向并发保留计算形状；代码中的近似并列预测重算保护属于关闭 Graph 后的动态批处理备选，不作为默认正确性的保证。

### 3.2 固定 KV 存储、精确前缀与 Decode Graph

直接采用固定最大长度的注意力形状可能改变相对动态路径的数值行为。方案使用 `StaticCache` 保存固定地址的 KV，并由 `ExactPrefixCache` 在第 p 步只返回长度 p+1 的连续有效前缀。这样 KV 写入地址固定，注意力看到的长度仍随实际上下文增长，尾部旧内容不会进入计算。

`ExactPrefixGraph` 为过去长度 1～191 分别捕获 Decode 前向，容量 C＝192。一次图回放完成模型前向、贪心 argmax、下一 token 缓冲写回和位置自增。输入 token、position 和 KV 存储均保留稳定地址，CPU 侧读取 token 并处理 EOS。图回放减少主机逐算子下发工作，并不改变模型计算的渐近复杂度，也没有消除逐 token 主机读取。固定形状、固定地址和侧流预热等一般约束见 [PyTorch 2.4 Graph 文档](https://docs.pytorch.org/docs/2.4/notes/cuda.html#cuda-graphs)；DCU 是否正确执行以实测为依据。

默认 `PREFIX_CLEAR_KV=0` 只重置缓存元数据。每次 Prefill 重写输入有效位置，各步 Decode 在读取前写入新位置，再返回精确可见前缀。因此不需要在每个请求开始时清空整个 192 长度存储。重复输入、长短交替的输出检查用于验证这一设计；它不是任意缓存结构均可不清零的结论。

图在初始化时覆盖整个配置范围，不读取评测 prompt 决定捕获长度，也不缓存参考答案或整条生成输出。早期探针曾按测试范围选择短图集合；该实验只用于探索，最终交付已改为通用容量覆盖。

### 3.3 两路常驻线程并发

`ExactPrefixGraphPool` 建立两个 `max_workers=1` 的常驻 executor。每路拥有自己的 stream、KV、token/position 缓冲和图集合，模型权重共用一份。两路初始化捕获顺序执行；生成任务始终回到各自捕获线程，单请求使用第 0 路，支持的批量请求按原顺序交错分到两路，完成后按原下标恢复输入顺序。

同一进程只允许一个公共 API 调用占用图池，调用内部两路可重叠执行。math SDPA 上下文覆盖全部 worker，并等待它们结束后恢复后端状态；异常也先等待已提交任务。`close()` 回收常驻线程，构造失败也进行清理。

早期由主线程捕获两套图再并发执行时出现输出差异；将每路捕获和运行固定在不同常驻线程后，已测范围内差异消失。上游 [PyTorch 2.4.1 BLAS handle 源码](https://github.com/pytorch/pytorch/blob/v2.4.1/aten/src/ATen/cuda/CublasHandlePool.cpp) 的线程局部池为这种设计提供参考，但没有直接测得当前定制运行时的底层工作区指针，不能宣称已经证明某个 BLAS 共享资源就是唯一根因。

### 3.4 通用 Prefill Graph 与保守回退

`PrefillGraphBank` 在原两路 Decode 捕获完成后，在相同 owner 线程上分别捕获输入长度 1～64 的 Prefill 图。各长度有固定输入缓冲和独立图池，请求时复制真实 token、准备缓存、回放并同步；这些请求工作都在 TTFT 内。图中保留原末位置预测与 KV 写入计算，后续 Decode 图不变。

当前 legacy 配置仅当输入长度 m 与生成上限 n 满足 m+n≤192 时使用 Decode 图：

- m≤64：Prefill 图＋Decode 图。
- m≥65 且仍在容量内：原 eager Prefill＋Decode 图。
- 超容量或零输出请求：等所有图任务完成后，逐条走 `DynamicCache` 路径，不与图回放重叠。

回退是预先根据长度/输出上限决定的正常路由；捕获失败或生成异常会报错，不静默掩盖。默认图池中的长请求使用 singleton，因此 `MAX_BATCH_SIZE=4`、`MAX_BATCH_TOKENS=4096` 不表示图并发为 4 或 10；这两个限制主要用于显式关闭 Graph 后的动态张量批处理路径，也不是单个长请求不会 OOM 的保证。

## 4. 正确性验证

验证先于性能取舍，未修改基线或参考输出。可用证据分成两层：

| 验证 | 结果与覆盖范围 |
|---|---|
| 严格集成版本 `2a221d7a` | live baseline/既有参考、single/live baseline、batch/live baseline、batch/single 各 10/10 |
| 混合长度与重复输入 | 输出上限 1、3、16 的检查各 5/5，包含超图容量动态回退 |
| 冻结 `027d8596` 默认三轮 | 每轮原 evaluate A 单条 10/10；B 顺序/批量各 10 条；C 3 条、上限 256、无 OOM |
| 后续路数消融 | 包含两路与三路输出对照、B live control 和敏感输入跨 owner 重复检查，打印检查全部通过 |

从 `2a221d7a` 到 `027d8596` 只调整构造器默认配置，使标准入口自动启用已验两路方案；AST 对比确认请求计算方法相同。默认三轮清除了主文件读取的全部 11 项提交环境变量，并确认启用 legacy、Graph、两路、capacity 192、metadata reset 和 Prefill 图。严格集成门槛与默认入口复测相互补充。

原 evaluate 仅对 A 调用 `generate()` 后比较 token，没有逐 token 检查本轮 B 批量或 C。A 的 10/10 表示与基线输出一致，不表示问答内容准确率 100%。C 的证据只支持该数据范围内未发生 OOM，没有长上下文逐 token 参考证明。CPU 测试检查了缓存、路由、线程归属、异常清理和默认配置，但模拟回放不能代替 HIP 实测。严格门槛的来源与关联保存在 `evidence/strict-integration-source-summary.json` 和冻结清单中。

## 5. 三轮默认入口结果

baseline 来自 `logs/full-paired-tb_r3k46` 的三轮，027 来自 `logs/default-full-a8kx1lz9` 的三轮。两组使用相同评测器、指标脚本和数据校验值，均完整遍历当前可用数据；但发生在不同时间，不能把历史差值当成一次新配对实验的因果估计。所有轮次保留，没有删除慢轮。

| 方案/轮次 | TTFT (ms) ↓ | TPOT (ms) ↓ | Prefill (tokens/s) ↑ | Decode (tokens/s) ↑ |
|---|---:|---:|---:|---:|
| baseline 1 | 51.800090 | 49.353408 | 202.702352 | 20.117492 |
| baseline 2 | 52.009125 | 49.353861 | 201.887649 | 19.976913 |
| baseline 3 | 52.293487 | 49.577732 | 200.789824 | 19.912124 |
| **baseline 中位数** | **52.009125** | **49.353861** | **201.887649** | **19.976913** |
| 027 默认 1 | 43.618598 | 31.136905 | 240.723004 | 47.492994 |
| 027 默认 2 | 45.047027 | 31.891064 | 233.089747 | 47.856614 |
| 027 默认 3 | 45.932457 | 32.805781 | 228.596523 | 46.092089 |
| **027 中位数** | **45.047027** | **31.891064** | **233.089747** | **47.492994** |
| 相对历史基线变化 | −13.3863% | −35.3828% | +15.4552% | +137.7394% |
| 027 极差/中位数 | 5.1365% | 5.2331% | 5.2025% | 3.7153% |

各指标相对变化率均使用 `(submission−baseline)/baseline`；延迟降低百分比为该变化率的相反数。Decode 吞吐比为 2.377394。每项中位数分别由三轮该指标求得，可能来自不同轮，不构造一份虚拟运行结果。

包内固定名 `results_baseline.json` 和 `results_submission.json` 都是对应组按时间顺序的第 1 轮；三轮文件分别保存在 `evidence/results_*_trial_*.json`，中位数保存在 `evidence/medians.json`。基线对象由用户回传 stdout 解析，027 对象取自用户回传的原 summary 的 result 字段，均不是本机直接下载的原始远程 JSON 字节。来源与文件校验值见 `SOURCE_RECORDS.json`、`SHA256.json`。

## 6. 消融与取舍

以下为不同实验阶段的独立对照，使用各自固定输入、交错顺序和计时口径。各实验的收益不能相加，也不能从不同实验中挑选最优值拼成最终成绩。

| 改动与假设 | 对照范围及实测 | 取舍 |
|---|---|---|
| 精确前缀缓存＋Decode Graph：减少逐步下发开销 | B[0]、16 输出 token，三轮交错。dynamic / prefix eager / prefix Graph 的 TPOT 中位数分别为 45.193749 / 45.921979 / 31.534061 ms | 仅改前缀缓存未改善 TPOT；图路径改善支持继续开发。属于短请求微测，无批量或 C 证明 |
| metadata reset：避免整缓存清零 | B 前 5 条、1-token 诊断，clear / metadata reset 的 TTFT 中位数 56.464620 / 55.895465 ms，差值约 0.569 ms；A/B 对照一致 | 保留为小优化。差值不足以解释此前大幅 TTFT 退化，不宣称清零是主要瓶颈 |
| 固定捕获 owner 的两路并发：改善串行吞吐 | 同驻两套图，B[:2]、每条 128，三轮交错。串行/两路中位吞吐 30.647477 / 44.370487 tokens/s，+44.777% | 采用两路。该实验并发单请求 TTFT 增加，不能声称单条延迟也改善 |
| 通用 Prefill Graph：改善首 token 阶段主机工作 | 同进程 B 全 10 条、128 输出，三对四指标。TTFT 91.886216→43.545187 ms；Prefill 114.271764→241.128833；TPOT 30.233119→31.639106 ms；Decode 47.274468→47.785143 | 采用。披露 TPOT +4.6505% 的成本；Decode +1.0802% 不作显著收益判断。旧组 TTFT 偏高，此对比不是对原 baseline 的 52.61% 降幅 |
| 两路→三路：检验增加并发是否继续受益 | 三套图/KV 始终常驻，仅切活跃路数；B10×128 三对。两/三路 Decode 中位数 47.877867 / 41.548320 tokens/s，−13.2202%；三个配对分别 −11.7621%、−13.5287%、−13.8766% | 输出门槛通过但吞吐退步，拒绝接入，保留 027 两路。没有继续增加路数 |

微测、路数消融和最终默认三轮的控制条件不同。特别是三路实验的两路控制仍常驻三套私有状态，不等同于默认两池的独立进程。三路负结果只支持本次调度取舍，不能据此确定设备带宽、算力或同步哪个是唯一瓶颈。

Prefill 对照在相同总输入 105 token 下按原公式复算；首 token 收益在该轮复现，且后续集成及默认入口恢复到约 45 ms。最终成绩采用第 5 节默认三轮，不采用消融中更快的单轮。消融数值与边界分别保存在 `evidence/ablation-*.json`。

## 7. 复杂度、显存与启动代价

设模型层数为 ℓ、隐藏维度为 d、词表大小为 V、输入长度为 m、输出长度为 n，t 为从 0 开始的 Decode 步数。在保持模型各宽度比例固定时，Prefill 主要计算量约为 `O(ℓ(md²+m²d))`，仅末位置词表投影为 `O(dV)`；单步 Decode 约为 `O(ℓ(d²+(m+t)d)+dV)`，完整 n 步约为 `O(ℓ(nd²+d(mn+n²))+ndV)`。Graph 没有改变这些阶数，主要减少主机反复准备和下发开销。有效 KV 前缀的 `.contiguous()` 仍可能复制数据，累计复制元素量约为 `O(ℓ h_kv d_h(mn+n²))`；它是保持计算形状的一项代价，没有声称已经消除。

令图路数 R＝2、KV head 数为 h_kv、head 维度为 d_h、容量 C＝192、每元素字节数为 s＝2，则仅固定 K/V 存储的理论大小为：

```text
M_KV = 2 × R × ℓ × C × h_kv × d_h × s 字节
       ↑ K 和 V 两份
```

模型权重只有一份。额外显存还包括 510 个图（`2×(191+64)`）、各图私有分配池、临时激活、有效前缀连续副本和库工作区，不能用上述 KV 公式代表整进程显存。动态图回退还会按实际长上下文分配缓存。初始化图数随配置范围按 `O(R(C+G))` 增长，G＝64；实际捕获时间还取决于各长度前向的代价和预热。

默认三轮的额外成本如下：

| 项目 | 第 1 轮 | 第 2 轮 | 第 3 轮 | 中位数 |
|---|---:|---:|---:|---:|
| Decode＋Prefill 图准备 (s) | 161.426056 | 160.193202 | 156.815053 | 160.193202 |
| evaluate 进程总墙钟 (s) | 350.631403 | 345.239274 | 345.115898 | 345.239274 |

图准备不含完整模型加载；进程总墙钟包含启动、加载、捕获、A/B/C 与进度输出。二者有包含关系，不能相加，也不能直接代替 B 批量吞吐分母。约 160 秒的通用准备适合 runner 长期复用；对于短时进程或少量请求，冷启动收益未被当前数据证明。

三轮初始化结束时 Torch `reserved` 为 4,768,923,648 bytes（4.441406 GiB）；Decode 图阶段相对边界增长合计 772 MiB，Prefill 图再增长 636 MiB。这些是分配器预留边界值，不是 KV 专属内存或全流程设备峰值。C 无 OOM 只说明当前三条长请求能完成。SMI 前后空闲快照也不能证明计时期间全程独占；没有补造 `kv_cache_peak_mb`。

## 8. 复现与证据索引

将本包放到比赛提供的 `code/submission/`，保留账号中原有 `eval/`、`baseline/`、`data/`、`models/` 和 `check_env.py`。不需要安装依赖、下载模型或重新生成参考。

```bash
cd '/root/private_data/第一题/(小)第一题/code'
bash submission/run.sh
# 只复测候选：
bash submission/run.sh --submission submission
# 本包保留在其他位置时：
bash /path/to/submission/run.sh --code-root '/root/private_data/第一题/(小)第一题/code'
```

一次调用产生一轮；需要新三轮时独立调用三次并保留全部结果，然后按原指标分别取中位数。`--quick` 只用于教程检查，不替代本报告完整参数。入口在自己的进程内清除 11 项提交开关，启用冻结默认值，不修改父终端；每次创建 `logs/delivery-027-*` 保存新日志、结果及来源校验值，不覆盖包内既有三轮证据。缺少提供数据、参考或模型配置时停止。

本包新 `run.sh` 已做 12 项本地包装控制流检查，但没有在 DCU 上重新执行；本报告成绩来自此前调用同一原 evaluate 的已验记录，而不是新包装脚本的运行。

下列路径以本包 `submission/` 为根：

- `submission.py`：冻结的自包含实现，无 probe 运行依赖。
- `evidence/results_baseline_trial_{1,2,3}.json`、`evidence/results_submission_trial_{1,2,3}.json`、`evidence/medians.json`：六轮结果和中位数。
- `evidence/baseline-source-summary-from-stdout.json`、`evidence/default-three-source-summary-as-pasted.json`：历史基线与默认入口汇总来源。
- `evidence/strict-integration-source-summary.json`、`evidence/frozen-version-027d8596.json`：单批门槛、配置及版本关联。
- `evidence/ablation-prefix-short.json`、`evidence/ablation-metadata-reset.json`、`evidence/ablation-two-lane.json`、`evidence/ablation-prefill.json`、`evidence/ablation-three-lane.json`：五项消融的已有回传摘要。
- `evidence/timing-confirmation-20261001.json`：最新计时确认及独立准备/进程时钟。
- `evidence/environment-source-excerpts.json`：原实验记录中的环境检查摘录及来源校验值。
- `SOURCE_RECORDS.json`、`SHA256.json`：来源说明和包内完整校验清单。

消融摘要保留当时状态与缺失字段说明，旧“待集成”不表示最终版本仍未集成；当前状态以冻结代码、默认三轮及本报告为准。既有记录由用户回传，部分为 stdout 解析，部分为粘贴的 summary；所有来源类型按实保留。

## 9. 结论与适用边界

本方案的工程贡献是把逐 token 一致性、精确前缀缓存、Graph 捕获线程归属和两路调度结合起来，并用通用 Prefill 图补足首 token 阶段。它保留标准接口、长请求回退与独立证据，拒绝了输出不一致的高速路径和吞吐退步的三路方案。Graph、缓存和并发本身属于已有方法，不宣称提出新的模型算法或自研融合 kernel。

已验默认版本在当前 10/10/3 数据范围内获得稳定的请求阶段结果。尚未覆盖更大规模数据、所有未知输入和长上下文逐 token 一致性；图准备与私有分配池代价也需随部署场景考虑。性能评分需按全场最佳加速比归一化，创新性还由评委评审，现有数据不足以计算官方总分或获奖概率。本报告仅完成第一题技术材料，综合比赛还需第二题基线与对应交付。

本报告引用的 PyTorch 文档与上游源码用于解释设计，不替代海光定制运行时的实测；数值精度页面为 2.14 文档，不表示实验安装了该版本。代码开发和资料整理使用了 AI 辅助，方案行为与性能结论以冻结源码和可核对实验记录为依据。
