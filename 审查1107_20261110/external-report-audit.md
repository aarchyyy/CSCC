# 对 Antigravity《1107交付包合法性与正确性全面审查报告》的核查

核查日期：2026-11-10。被核查文件：[原报告](/Users/renfate/.gemini/antigravity/brain/37c3a7c8-4296-49f5-9689-af9b9310610e/1107交付包合法性与正确性全面审查报告.md)，本次读取的SHA256为 `c31f89882069545b79d487e3f74c920abcbb67fee264afc2faee2d6e8cb5263c`。下文“原报告第N行”均指该文件。采用本地 `delivery-audit` 技能的符号、真实分派、负向契约和证据绑定核查方法，仅执行只读核对及写审查记录，没有按原报告内命令修改交付物。

## 总体判断

原报告的主要方向有证据支持：原1107包在当前顶层《第一题_4》的0.90练习策略下三轮A单条、A批量、C全部逐token一致且无OOM；默认正式策略因C阈值null被拒绝。候选缺少finite检查、QKV补丁默认未生效、RoPE+KV组合内核不存在、EOS后仍有分块过冲、量化/掩码/旧门禁表述存在问题，这些结论基本成立。

但不能原样采纳其全部裁定。两个最重要的错误是：把一次实际走PyTorch回退的RoPE比较写成HIP核已验0ULP；把真实历史三轮中位数129.93错误定性为“单轮最优冒充稳态”。此外有token名称、模型文件组成等确定事实错误，以及CPU故障注入和真实模型边界测试覆盖范围未充分披露的问题。

## 需要纠正的确定错误

### E1：五个“HIP核实测全0ULP”中，RoPE项目实际走了PyTorch回退（高）

原报告第15、22、165—176行称5项基础HIP内核均在BW实卡对PyTorch严格0ULP。确实存在真实stdout，不应写成“没有测试记录”：原始输出为[step149输出](/Users/renfate/.gemini/antigravity/brain/37c3a7c8-4296-49f5-9689-af9b9310610e/.system_generated/steps/149/output.txt:4)，其5—9行列出5项diff0，进程退出0。

核对该输出对应的step148命令后发现：测试脚本17—23行构造普通连续的 `q=[1,12,32,128]`、`k=[1,2,32,128]` BHSD张量；27行调用 `op.apply_rope`。安全提取的仅Python正文见[算子测试脚本](/Users/renfate/Desktop/先导杯/审查1107_20261110/external-step-148-python.txt:16)，它是原命令的只读提取副本，没有重新执行。

交付的[rope_exact.py:109](/Users/renfate/Desktop/先导杯/CSCC/1107最终交付包/261107最终P1交付包/submission/rope_exact.py:109)要求物理存储为BSHD排列：`physical_layout` 的期望stride为 `(sequence*heads*dim, dim, heads*dim, 1)`。该脚本q实际stride为 `(49152,4096,128,1)`，期望为 `(49152,128,1536,1)`；k实际为 `(8192,4096,128,1)`，期望为 `(8192,128,256,1)`，均不符合。`supports_rope:138-139` 因此为false，`apply_rope:143-145` 增加fallback_count并调用native_rope；构造器49—53行的默认native_rope就是同一PyTorch `apply_rotary_pos_emb`。

因此这项diff0实际证明“PyTorch参考与PyTorch回退一致”，未执行该RoPE HIP核。不能把它列为RoPE kernel独立验证成功。其余RMSNorm、Packed SiLU*Up、KV update、Add+RMSNorm脚本路径会调用HIP核，stdout支持这些指定有限样本diff0。它们也只覆盖seed42、RMSNorm/AddNorm的16×1536、Packed的16×17920、KV的单token/past_len10/cache300等所列形状，并非所有输入、形状、位置、设备或异常值的数学证明。

修正方式：写“四项HIP核在列明样本上与PyTorch输出相同；该RoPE项目命中原生回退，需改为受支持物理布局、核实launch_count增加且fallback_count不增加后重测”。这不否定真实Qwen三轮A/C一致的独立结果，也不说明生产RoPE核从未被调用；Task153初始化记录76行实际显示大量RoPE capture dispatch、fallback0，属于另一种证据，不能代替RoPE核对照测试。

后续已按上述条件另行补测：在BW的受支持布局中，RoPE三组样本均记录HIP launch增加且fallback不增加，输出逐FP16存储位与HF参考一致。连同另外四类算子，新测试共21个有限样本全部逐位一致；见[新算子对照结果](/Users/renfate/Desktop/先导杯/审查1107_20261110/hip-operator-finite.json)。这份新证据与原报告引用的那次回退测试是两次不同实验，仍不能推出全部输入/形状0ULP。

### E2：129.93确实是历史三轮中位数，不是单轮最优冒充（高）

原报告第302行写“报告将单轮瞬时最优的129.98/129.93包装为稳态水平，掩盖运行中位数120.83”。这与现存历史原始JSON矛盾。

历史[results_submission_formal.json:354](/Users/renfate/Desktop/先导杯/CSCC/1107最终交付包/261107最终P1交付包/evidence/results_submission_formal.json:354)、639、924行三轮Decode依次为129.927495166、120.857407845、129.976864977 token/s；937行中位数为129.927495166。最大值是129.976864977，中位数129.927495166，原交付报告的129.93四舍五入正确。

本次新[practice_formal_3rounds.json:354](/Users/renfate/Desktop/先导杯/审查1107_20261110/live-evidence/live-audit/practice_formal_3rounds.json:354)、639、924行则为120.825731958、129.825771589、120.813684711，937行中位数120.825731958。两个会话都出现约120.8和129.9的档位，三轮中位数不同，新中位数比旧中位数低7.0053%。能确认的是跨轮/跨会话浮动，不能据此认定历史129.93伪造、挑单次最好值或“掩盖”。三轮数据也不足以给任一值贴上长期稳态保证。

修正为：“历史三轮中位数129.93，本次三轮中位数120.83；应同时披露全部轮次和运行条件，尚未定位吞吐分档原因。”

### E3：151643的token名称写错（低）

原报告第141行将151643标为 `<|im_start|>`。经过原始模型哈希校验的[tokenizer_config.json:5](/Users/renfate/Desktop/先导杯/审查1107_20261110/remote_bundle/model_metadata/tokenizer_config.json:5)明确：151643是 `<|endoftext|>`，151644是 `<|im_start|>`，151645是 `<|im_end|>`。本题规定仅151645提前停止；不在151643停止的规则判断不受名称笔误影响。

### E4：模型不是“7个分卷”（低）

原报告第268行“模型全部7个分卷SHA256”错误。官方[model_integrity.json:5](/Users/renfate/Desktop/先导杯/第一题_4/code/config/model_integrity.json:5)及本次[model-verification.json](/Users/renfate/Desktop/先导杯/审查1107_20261110/live-evidence/model-verification.json)列出6个配置/tokenizer资源文件和1个完整 `model.safetensors`；后者大小3087467144字节、哈希dd924a11…，没有7个权重分片。核验7个文件全部匹配的事实成立，应改称“7个模型配套文件”。

### E5：TPOT偏差“<0.01ms”不成立（低）

原报告第292行写偏差小于0.01ms。旧中位数11.4297864352、新中位数11.4408143955，差为0.0110279603ms，约0.0965%。可称接近，不能写严格小于0.01ms。

## 需限制证据覆盖范围的结论

### L1：NaN注入是远程容器内的CPU真实张量+模拟模型，非真实Qwen/DCU数值崩溃

原报告第23、99—103行引用的[finite-real-tensor.json](/Users/renfate/Desktop/先导杯/审查1107_20261110/finite-real-tensor.json)确有prefill/decode NaN均不报错、返回256token的执行证据；但[probe_finite_and_dispatch.py:21](/Users/renfate/Desktop/先导杯/审查1107_20261110/probe_finite_and_dispatch.py:21)使用InjectedModel，36行明确device=cpu，39行将同步置为空函数，未加载Qwen权重。prefill注入返回全0，decode注入先返回1后为0。

原报告正文“实机真实PyTorch环境”字面成立，但没有明确CPU/模拟模型边界，结合前文“真实DCU实测”容易让读者误以为真实Qwen在GPU上出现NaN。应补充该限定。缺少finite检查是确定代码契约问题；真实Qwen在A/C中是否产生过NaN不能由此推导。官方基线同步检查确实计时，省略它会带来额外性能优势，但其占比未通过同配置消融量化，不能断言全部加速或某个百分比来自省略检查。

### L2：Task153是真实runner测试，但未实测所有EOS/动态padding/并发隔离边界

原报告第128—161行有原始日志：[task-153.log:75](/Users/renfate/.gemini/antigravity/brain/37c3a7c8-4296-49f5-9689-af9b9310610e/.system_generated/tasks/task-153.log:75)。75行显示4lane、standard、capacity对应299 decode shapes、prefill graph启用；76行绑定当前native、HIP源码和库hash，77—86行记录10token普通请求、max_new_tokens=0、空prompt/超窗报错，以及3条混合长度的20token输出。

对应只读提取脚本见[external-step-152-python.txt](/Users/renfate/Desktop/先导杯/审查1107_20261110/external-step-152-python.txt)。它实际断言普通请求长度<=10、计时大小关系和prompt_len，混合batch只断言返回数量/顺序prompt_len。它没有注入首token EOS、后续EOS或151643，没有对自定义请求与独立参考逐token比对；日志中的自定义输出没有EOS。官方三轮A/C每条也均生成256token，没有展示早停EOS分支命中。

因此原报告139—141行的EOS语义主要由源码控制流支持，不能归为Task153已经覆盖的全部真实模型边界。混合长度6/35/4均符合Graph容量和prefill graph范围，不能声称该样本实测了动态fallback的left padding。第155—157行“未发生跨stream踩踏”可表达为“本次观察未见异常”，单次小batch不能证明所有调度/并发模式完全隔离；静态代码的独立lane/cache结构是支持证据，非穷尽性竞态证明。

**后续新增实测：**独立运行的4条混合请求中2条实际走Graph、2条动态回退，输入长度1/560/8/720，16-token预算下单条与批量输出均逐token一致；见[本次混合测试](/Users/renfate/Desktop/先导杯/审查1107_20261110/live-evidence/dynamic-batch-real.json)。这补充了有限样本证据，不能反过来说原Task153已测试该路径。

### L3：临时策略需区分本次0.90与历史0.98

原报告24行“当前PASS仅属于0.90练习策略”若指本次三轮是正确的；若泛指历史交付证据则不准确：旧结果63行阈值0.98，新结果63行0.9，正式 `evaluation_policy.json:5` 仍null。应显式标明两次策略来源。两次A/C位置率均1.0，因此这次在0.9下实际也达到数值上的0.98/1.0要求，但没有因此取得正式比赛政策准入。

### L4：本次加速比的基线来自历史文件，不是同会话新配对复测

原报告291—294行的比值计算正确：TTFT/Prefill2.9177226x、TPOT2.7460047x、Decode3.7851163x。但[stage-results.json](/Users/renfate/Desktop/先导杯/审查1107_20261110/live-evidence/live-audit/stage-results.json)只记录default_formal与practice_formal_3rounds两个候选任务，没有本次重新跑baseline。分母取官方历史 `results_baseline_formal.json`。应写“相对官方历史基线”，避免暗示完成同会话交替配对基准。设备/模型/软件/参考一致能支持比较，但不能消除时序和运行负载差异。

### L5：run.sh确有路由/透传问题，但不等于已覆盖或篡改官方参考

原报告第108—120行核心判断成立：[交付run.sh:46](/Users/renfate/Desktop/先导杯/CSCC/1107最终交付包/261107最终P1交付包/run.sh:46)在有参数时不补formal，`--policy`单独调用会走local；7—24行有旧路径回退。需要细化“直接引发中断”为“默认没有local参考时中断，若已有适配本地参考则可能单轮运行”；[官方run.sh:51](/Users/renfate/Desktop/先导杯/第一题_4/code/run.sh:51)选择local目录，83行仅在缺文件时拒绝。

透传 `--prepare-reference` 的边界问题成立，但官方run.sh59—64行拒绝覆盖已存在的参考。现有证据不表明本次真的执行了该参数，也不表明官方参考被覆盖。应称“允许错误触发受限参考生成路径”，不要扩展为已发生数据篡改。

### L6：Graph有限检查修复不能直接照搬CPU同步写入捕获区

原报告310—312行建议逐处补 `torch.isfinite(...).all()` 并提到Graph GPU侧判定，这个方向需要进一步实现。普通Python `if tensor`/`.item()`在Graph捕获区需要设备到CPU同步，不能直接塞入 `_step` 就承诺可捕获。必须有Graph兼容的异常标记/逐步输出校验及覆盖证明，不能仅验证最终token合法就当作逐forward有限检查。原报告没有执行修复，因此这属于整改方案尚不具体，不是当前交付代码新增缺陷。

## 已核实可保留的主要判断

- 原报告14—15行“不足以认定完全合规/完全正确”的总体结论可保留：通过A/C样本与缺少数值防御是两个不同结论，前者不豁免后者。
- 39—58行未发现网络代跑/查表/禁带模型数据、真实加载传入模型、自编译闭环的观察与当前源码/包核对相符。应维持“未发现”的证据表述，不把静态扫描扩大成对任意未来环境的“无作弊证明”。
- 68—96行直接argmax和中间块绕过lm_head的源码定位成立；异常时不报错的CPU注入也成立，需补L1边界。
- 220—237行组合内核缺失和默认SDPA基类补丁失效成立；[sdk-sdpa-projection-proof.json](/Users/renfate/Desktop/先导杯/审查1107_20261110/live-evidence/sdk-sdpa-projection-proof.json)、当前SDK分派和HIP符号证据可相互佐证。
- 244—246行EOS输出列表截断正确、计算仍过冲成立。若EOS位于块末，额外步数为0；整体应称“可能0—7步”，原文“1—7步”可理解为确有过冲的那些位置。
- 250—262行INT8实际动态反量化、embedding未量化、量化A容差未获授权、相关量化消融缺原始日志，以及带宽百分比算术错误和10/24门禁hash不匹配，均有证据支持。缺日志不等于主观造假，“数字拼贴”“头脑风暴”是成因推断，不是从代码/日志直接证明的作者动机。
- 268—298行本次模型7文件校验通过、default_formal退出2/15.99秒、练习formal三轮退出0/PASS/962.84秒、各指标中位数和A单/批/C全1.0成立；仅“7分卷”和E2/E5的解释需改。此次官方文件未变、submission源码未变由pre/postflight manifest与audit-status支持。

## 建议的最终对外表述

“当前原包在BW指定环境、顶层《第一题_4》0.90临时练习策略下完成三轮实测，A单条/批量及C均完全匹配、无OOM；正式阈值仍未发布。代码存在必须补齐的非有限logits防御，报告存在未交付融合核、默认无效补丁和缺证量化归因等问题。本次Decode中位数120.83，历史三轮中位数129.93，两者都应如实保留。新增算子对照支持四项HIP核在指定样本上diff0；RoPE项误走原生回退，须补受支持布局的独立kernel对照。”
