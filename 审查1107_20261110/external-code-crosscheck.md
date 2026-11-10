# 外部全面审查报告的代码断言交叉核查

日期：2026-11-10。精确读取了 `/Users/renfate/.gemini/antigravity/brain/37c3a7c8-4296-49f5-9689-af9b9310610e/1107交付包合法性与正确性全面审查报告.md`，按工作区 `delivery-audit` 技能逐条反查。未修改1107交付代码，未发起GPU任务。本轮新增验证均为CPU执行原函数AST的方法体、源码/配置读取或导入解析，不冒充真实模型数值实验。

## 主要结论

外部报告对缺少NaN/Inf检查、QKV补丁没有进入默认SDPA前向、不存在RoPE+KV融合核、EOS块回放仍过冲、INT8实际反量化后FP16计算等核心判断成立。它同时存在一个重要的测试假阳性：所谓自研RoPE 0差对照实际回退到HF原生函数，不能证明自研RoPE内核被验证。

其短prompt批量样例也没有进入dynamic路径，不能作为动态padding/mask实测证据。另发现两个此前没有列出的工程边界缺陷：GraphPool的dynamic分支忽略MAX_BATCH_TOKENS，REPLAY_CHUNK=0会无限循环。这些不等于默认环境下官方A/C已经失败。

## 1. [确定] 外部RoPE对照没有调用HIP RoPE内核

外部报告 `163-176` 宣称5项HIP算子全部0-ULP。现已取得其测试脚本 `审查1107_20261110/external-step-148-python.txt`：

- `17-21` 直接构造连续BHSD张量：q形状 `(1,12,32,128)`、k形状 `(1,2,32,128)`；
- `26-27` 分别调用HF `apply_rotary_pos_emb` 和候选 `op.apply_rope`；
- 交付 `submission/rope_exact.py:110-116` 只支持BSHD物理布局；`138-145` 布局不符就直接调用 `native_rope`。

q的连续BHSD stride是 `(49152,4096,128,1)`，wrapper要求 `(49152,128,1536,1)`；k为 `(8192,4096,128,1)`，wrapper要求 `(8192,128,256,1)`。H和S均非单例，检查必定失败。

本轮CPU执行了交付原 `physical_layout` 方法体，q/k均返回False，结果见 `external-code-contract-probe.json` 的 `external_rope_layouts`。因此该0差结果为HF对HF，自研RoPE launch未被证明发生。应检查/断言 `op.launch_count` 增长、`fallback_count` 不增长，并使用实际支持的转置物理布局再测。当前不应据此声称HIP RoPE已数值通过，也不应反过来断言HIP RoPE错误。

其他覆盖缺口：测试脚本 `34` 仅用 `rows=16`，RMSNorm和Add+RMSNorm都只覆盖BW64；交付 `rope_exact.hip:311-322` 与后续AddNorm分派还有rows<=2的BW256、rows3/4的BW128，均未由该脚本覆盖。脚本只测packed SiLU*Up，没有直接测另一个独立 `silu_mul_exact_f16` 入口；KV只测q_len=1、past_len=10，不能推广成所有prefill长度/stride正确。

## 2. [确定] 所列混合短请求没有覆盖dynamic fallback

外部报告 `150-161` 以prompt_len `[6,35,4]` 的批量样例讨论Graph/dynamic混合调度与动态padding。按root核对的原任务脚本，该批次输出预算为20。

交付 `native_027.py:153-155` 的真实支持条件为：

`prompt_len + max_new_tokens - 1 <= PREFIX_GRAPH_CAPACITY`（standard语义）。

默认capacity=300，预算20时允许prompt_len<=281；即便预算256，也允许prompt_len<=45。故6、35、4三条均走Graph，不走dynamic。CPU执行原 `supports` 函数，两种预算下全部返回True，见 `external-code-contract-probe.json`。

这只能验证该短请求样例的Graph返回顺序/长度，不能作为dynamic padding/mask已经实测的证据。静态代码中的左padding、mask和position_ids暂未发现确定的错误；HF会根据cache_position重建全局因果mask，不能因候选传None就推断丢因果性。

## 3. [新增确定工程缺陷] GraphPool的dynamic分支忽略MAX_BATCH_TOKENS

交付 `native_027.py:484-489` 仅按 `self.runner.max_batch_size` 将dynamic请求切块，直接送入 `_generate_chunk`，没有使用 `max_batch_tokens`。与之对照，未启用GraphPool时的普通调度在 `677-683` 明确按padding后的输入加输出预算限制成本。

本轮CPU执行原 `ExactPrefixGraphPool.generate_encoded` 方法体，以协议stub替代真正模型：配置 `MAX_BATCH_SIZE=4`、`MAX_BATCH_TOKENS=4096`，输入4条各2000-token且不被Graph支持的请求；原函数一次把4条全部送入 `_generate_chunk`，padding后预算 `4*(2000+256)=9024 > 4096`。结果见 `external-code-contract-probe.json` 的 `dynamic_fallback_budget`。

影响：长请求批量的显存调度保护失效，可能比设定预算分配更多KV/attention内存。没有执行真实GPU内存试验，因此不宣称已OOM。官方C逐条调用，A/B短请求走Graph，所以不能据此推翻现有A/C三轮PASS。应单独标记为批量接口工程边界缺陷。

## 4. [新增确定工程缺陷] REPLAY_CHUNK=0或负值缺少校验，可导致无限循环

交付 `native_027.py:189-202` 和 `327-340` 直接 `int(os.environ.get('REPLAY_CHUNK','8'))`，没有正数校验。若为0，则 `chunk_end=step`、两个内层循环均空、最后 `step=chunk_end` 仍不变，while永远不退出。

本轮对原 `PrefillGraphBank.generate_encoded` 方法体做CPU协议stub验证，设置REPLAY_CHUNK=0；100ms后由独立CPU审查超时器中断，记录 `terminated=False`，没有调用GPU。见同一JSON的 `zero_replay_chunk`。

这是非法或未验证的环境配置下的死循环，默认8不受影响，不是默认竞赛测试失败。不能把外部报告的正常边界样例推广成“环境开关已全面验证”；入口应拒绝非正整数。该缺陷不构成查表作弊或性能造假。

## 5. [确定] W8A16“整个模型权重减半”还能从共享Embedding直接反驳

外部报告 `4.4` 已指出没有INT8计算核，但遗漏了比“硬编码字符串”更具体的存储问题：

- 已校验模型配置 `remote_bundle/model_metadata/config.json:21` 为 `tie_word_embeddings=true`；
- `candidate_support.py:229-238` 替换各Linear与lm_head，没有量化或替换 `model.model.embed_tokens`；
- 替换lm_head不会释放仍被embedding引用的原FP16共享Parameter，反而新增一个INT8 lm_head副本；
- `215-217` 每次forward还会生成临时FP16反量化权重。

按官方配置形状、28层和代码覆盖的投影矩阵进行**静态存储核算**（不是实测显存）：原唯一FP16大矩阵约3,087,138,816字节；W8A16后仅“INT8各层+INT8 lm_head+仍保留的FP16 embedding”就约2,010,316,800字节，尚未计scale、norm、bias、临时权重和Graph缓存。因此不能推导成整个模型3.08GB→1.54GB。完整输入与结果见 `quantized-storage-static-check.json`。

这项结论只反驳量化轨的存储宣称，不否定默认FP16轨的已测输出。量化开启后与大量私有Graph内存池的相互作用仍需另测，本轮不猜测实际启动/OOM或吞吐。

## 6. [报告纠错] max_new_tokens=0不应称为官方契约通过

外部报告 `133,143` 将空tokens、0秒计时称为“正确返回”。交付确实接受0（`native_027.py:630-631,694-696`），所以该行为描述成立；但“符合官方契约”的定性不成立：

- 官方 `baseline/baseline.py:36-38` 对<=0直接报错；
- 官方 `contest.py:191-199` 要求tokens非空，`229-234` 要求计时为有限正数；
- 最新接口约定 `3_提交接口约定.md:52` 明确空输出不通过。

本轮CPU执行原官方 `validate_tokens`，空列表被拒绝，见 `external-code-contract-probe.json`。但官方实际固定调用256，这里应记作边界行为与官方基线不一致，而非“本次256-token A/C验收失败”。

同一段 `145` 的32768检查只保证不超过上下文窗口，不能保证显存永不OOM；应删去“防止显存崩溃”的泛化。

## 7. [报告纠错] token151643名称写错

外部报告 `141` 将151643写成 `<|im_start|>`。已核验模型的 `remote_bundle/model_metadata/tokenizer_config.json:5-22` 显示：151643=`<|endoftext|>`，151644=`<|im_start|>`，151645=`<|im_end|>`。只对151645提前停止的规则仍正确，名称错误不等于代码EOS错误。

## 8. [成立但必须限定] .py/.so同名导入冲突

外部报告 `177` 的导入风险成立。CPU只做 `PathFinder.find_spec` 解析，没有执行动态库，实际选择 `rope_exact.so` 的 `ExtensionFileLoader`，见JSON的 `plain_import_resolution`。

但交付 `candidate_support.py:41-45` 已按明确 `.py` 路径用 `spec_from_file_location` 导入wrapper，默认提交入口并未因此失败。应写为“常规import的集成陷阱，当前入口已规避”，不能列成当前默认运行错误。

## 9. 原有关键判断核查结果

- **NaN/Inf缺检查：成立。** 全生成路径直接argmax；root取得的真实torch注入结果已显示prefill NaN静默256个0，decode NaN首1后0，未报错。它证明异常防护缺失，不证明官方输入的真实模型已自行出现NaN。
- **QKV补丁默认失效：成立。** `candidate_support.py:183` 只替换基类，`native_027.py:588` 加载sdpa；真实SDK `sdk-sdpa-projection-proof.json` 显示子类独立forward仍分别q/k/v投影。不能把未启用的收益归因于QKV融合。
- **不存在RoPE+KV融合核：成立。** 源码及 `hip-build-proof.json` 导出仅有分立RoPE与KV更新入口。
- **EOS过冲：成立。** 先replay整个块再读EOS，返回列表截断正确，额外工作计入时间。若要精确说范围，额外步数是0到7；“若块中提前命中EOS则1到7”需要排除块末尾命中情形。
- **正式阈值null：成立。** 默认formal应由官方拒绝；练习0.9的三轮PASS不自动升级为最终比赛验收。
- **wrapper参数问题：成立。** 任意非空参数不自动保留formal；透传prepare-reference违背学生入口边界。但官方已有参考时会拒绝覆盖，不能说已经篡改参考。
- **“零4D mask”：不成立。** 有历史且query长度>1的块由HF构建全局mask；decode的query长度1通常可省mask，不能一概称所有past>0均强制4D。
- **“QKV每token减少84次GEMV”：除未生效外，理论计数也须纠正。** 28层每层3投影变1投影，原84次变28次，理论减少56次，并非减少84次；这是由源码的3次/1次线性调用计数，不是实测kernel launch数。

## 10. 外部报告整改建议不能直接机械写进Graph

外部报告末尾要求在所有位置直接加 `if not torch.isfinite(out.logits).all(): raise ...`。这在普通eager前向可执行，但Tensor转Python bool需要设备同步，直接放入 `torch.cuda.graph` 捕获区会失败。给捕获完成的模型加Python forward hook，也不会让hook在Graph replay时重新运行。

因此“应补检查”的要求正确，给出的短代码不是默认Graph路径的完整可用修复。应另设计并验证覆盖每步的Graph安全异常处理、确保异常不被输出、把实际检查开销计入性能；在修复实测前不能标记整改完成。

## 本轮证据文件

- `external_code_contract_probe.py`：CPU执行原方法AST的核查脚本；
- `external-code-contract-probe.json`：路由、布局、零预算验证、零chunk死循环、动态预算和导入解析结果；
- `quantized-storage-static-check.json`：基于官方模型形状的矩阵存储核算，明确不是实测显存。

本轮没有取得新的默认环境下官方A/C输出失败。应保留“已测样例逐token一致、默认方案有真实加速”和“仍有强制异常防护缺失、工程边界问题、报告与证据错误”这两组结论，互不替代。

补充状态：root正在真实BW设备上另做dynamic混合请求验证；本稿未预先采信其尚未完成的结果，最终结论由root追加实际日志。
