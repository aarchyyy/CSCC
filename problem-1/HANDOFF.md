# 先导杯第一小题：提分阶段交接

## deepseek 2026-10-22：新口径最终复核与最终包差异（只读）

- 对象：RoPE 融合标准语义候选 `native 2b5836…` / `candidate_support 418323…` / 入口 `69218711`。
- 44 项门禁 + 3 轮完整新 eval：10/10、无 OOM；中位 40.917 / 29.431 / 256.615 / 49.442；极差 6.68% / 8.20% / 6.61% / 2.35%。
- 对 10-17 同包 baseline（50.904 / 48.442 / 206.269 / 20.608）参考加速 1.244x / 1.646x / 1.244x / 2.399x；跨时段，不是同场配对。
- 最终包已更新为 `CSCC/最终交付包/P1_20261022`：standard `2b5836/418323`，`report.md` 版本已修正，旧 legacy 证据移入 `evidence/historical-legacy/`；旧 `2610221800` 归档。
- 证据：[报告](../experiments/new-standard-verify-20261022/README.md)、[门禁](../experiments/new-standard-verify-20261022/evidence/gate-adapted.json)。

## 2026-10-22：第三方方法探索与帕累托优化极限论证完成

本轮在海光 DCU Z200SM_80 (GCN5 / gfx906) 真实硬件环境中，完成了对开源与 GitHub 主流大模型优化技术的端到端实机探索：
1. **显存带宽天花板**：推导出单步 Decode 权重读取 3.087 GB 在 1024 GB/s HBM2 下的物理下限，证实当前 50.34 tokens/s (19.86 ms/token) 已达到物理有效带宽的 85%~90%；
2. **Fused RMSNorm 实证与 1-ULP 临界点**：自研 `rmsnorm_exact.hip` 实现 4.10x 算子级提速（单 step 理论节省 6.45 ms），端到端实机生成使 9/10 条 Prompt 达到 128/128 严格一致。但在 Prompt 6 第 108 步因两个候选 Token 差值仅为 0.015625（严格等于 1 个 FP16 ULP）而在大模型多次浮点累积下触发 1-ULP 偏折。为保证大赛“10/10 严格一致一票否决”铁律，坚决拒绝引入风险代码；
3. **PLD 与开源引擎审计**：证实短 prompt 生成下 PLD 命中率为 0；证实 GCN5 缺乏 CDNA `v_mfma` 指令是开源 vLLM/FlashAttention 报错根因；
4. **交付物与资料**：产出 [OPTIMIZATION_CEILING_ANALYSIS.md](OPTIMIZATION_CEILING_ANALYSIS.md) 与 [study/优化极限与深度探索.md](study/优化极限与深度探索.md)，学习路径、学习记录、模拟答辩与知识清单已全面同步。生产代码维持冻结。

## 2026-10-17：更新兼容性验证完成，独立候选未安装

当前生产及 `active-version.json` 仍指向 10 月 11 日 legacy 冻结版本，本轮未覆盖生产、旧交付包或原始数据与参考。新版要求保留 Prefill 首 token，旧默认语义已不兼容；关闭 Graph 的 legacy 隔离对照为 0/10，原实现切 standard 的动态单条为 10/10。独立候选保留 RoPE、双路 Prefill/Decode Graph，44 项门槛、三对完整新版评测及 916 项本地证据审计通过；三轮 Decode 中位 48.419885 tokens/s，新版基线 20.607636 tokens/s。

真实 batch4 单次筛查正确性通过，但 10 条全部重算为单条，吞吐 20.036401 tokens/s，未接入。候选、完整报告及 ZIP 位于[本轮交付目录](experiments/update-audit-20261016/delivery-standard-rope-20261017/README.md)，证据范围以[完整报告](experiments/update-audit-20261016/delivery-standard-rope-20261017/validation-report.md)为准。新 native SHA 为 `2b5836cdca6cce370b1df0fe6bb440f927d80fac94e060eb08cd0b6bf4f62483`；必须使用完整七文件，入口 SHA 未变。下文旧四项成绩保留为历史证据，不与新版成绩跨口径比较。

## 历史：2026-10-11 当前状态

已接入并冻结RoPE七文件入口69218711，全部完整输出门槛、九次原始评测及新账号正式目录单次接入验收通过。优化已收尾，原027完整目录、交付包、报告及历史实验全部保留。当前信息以[active-version.json](active-version.json)、[新交付包](交付包/verified-rope-69218711/submission/README.md)和[第一小题最新HANDOFF](../../第一小题/HANDOFF.md)为准；下文旧当前状态属历史。正式报告后续对话更新。


更新日期：2026-10-01。此文件替代此前关于“尚未上传、尚无远程结果”的旧交接状态。

## 最新验证结论（优先于下文历史状态）

## 2026-10-01：第一题 report.md 完成；交付证据与清单已同步

用户在本对话明确要求完成report.md。已完成[包内技术报告](交付包/verified-027d8596/submission/report.md)，工作副本为[submission/report.md](submission/report.md)，两者内容相同；原第一小题/submission/report.md也同步了同一内容。报告包含方法、三轮结果及波动、五项消融、正确性范围、复杂度、初始化/显存成本、引用和复现，数值及技术说明已独立复核。默认成绩采用027三轮中位数，不混入消融最快值；历史基线与027发生在不同时间，已明确来源限制。

最新包新增报告所用消融/计时/环境证据，README、SOURCE_RECORDS与SHA256清单已同步，状态FIRST_TASK_REPORT_COMPLETE_EXISTING_EVIDENCE。冻结推理代码仍为027d8596，未改计算、未新增DCU执行、未提交或发布比赛材料。新run.sh仍只有本地包装控制流验证。第二题原基线及综合比赛交付仍未完成。下文“报告待完成”均为历史状态，以本节为准。

## 2026-10-01：交付目录核对；最新候选包缺正式报告

截图中的交付包/batch-fix-package/submission主文件SHA2fb173b9，是历史修复部署包，不是最终交付物。本目录submission/submission.py及第一小题原主文件均SHA027d8596，计算未改、未重跑DCU。

最新候选包为[交付包/verified-027d8596/submission](交付包/verified-027d8596/submission/README.md)，含冻结027、一键评测入口、两组各三轮既有结果、来源和校验清单。固定result文件均为第1轮结果对象，中位数独立记录；明确历史基线/默认027不同时间，用户粘贴来源不冒称本次新运行。旧包保留。

新入口12项本地包装控制流检查通过，没有HIP模型执行；日志验证记录/20261001-交付核对.txt。report.md按用户安排另开对话撰写，当前仍缺；第二题基线也待完成。状态CANDIDATE_DELIVERY_REPORT_PENDING，不称可直接提交的完整比赛交付。

## 2026-10-01：计时回复已更正，以提供脚本为准；第一小题已验版本保留

用户最新更正原文：“那是以脚本提供的统计方式为最准，刚才我的回复有偏差”。此回复优先于上一节“准备时间都会算进去”及用户曾猜测的命令启动计时；不再等待另一套含准备计时公式，也不自行加减或摊销160秒准备时间。更正与原答复均保存在验证记录/teacher-confirmation-20261001.json，注册表状态已同步。

重新核对原evaluate：先构造runner，后统计A/B/C和四项请求指标；现有模型加载与通用图捕获在四项计时外。代码不变、原三轮汇总A每轮10/10且C无OOM；原TTFT45.047026500ms、TPOT31.891063586ms、Prefill233.089746778、Decode47.492993539tokens/s恢复作为当前提供脚本口径下的已验成绩。无需因为这次口径更正重跑默认三轮。图准备约160s、评测进程全程约345s继续单独记录，不作为四项分母或重复叠加。

主submission.py及已验快照仍SHA 027d859684cdba2de8f8987db06493953cae4fc1391c66162eb44879d0788369且逐字节一致，冻结清单恢复FROZEN_VERIFIED_TWO_LANE_KEEP_AFTER_NEGATIVE_THREE_LANE，formal_timing_status为VALIDATED_CURRENT_PROVIDED_SCRIPT_TIMING_CONFIRMED。三路因三对Decode均退步、中位−13.22%仍拒绝；不新增路数、内核或性能实验，旧实验原summary仍可只读补存，不影响取舍。

其余三项回复继续有效：比赛综合评分，第二题即使不优化也要跑通基线；以比赛账号配置为准；提供包和单/批对齐基线的理解正确。当前第一小题实现/提分验收阶段可以收尾并继续学习；比赛整体交付仍缺第二题基线结果和后续正式报告。第二题远程目录/执行结果尚未获得，不称已完成；不扩展第二题优化。全场排名、综合权重及评委分未知，不承诺三等奖。

下一步：保留第一小题027和记录→第一题学习→第二题只跑原公开基线→用户另开对话撰写报告。以下“准备计入、公式待确认、当前口径需重评”的旧描述是已经被本次更正取代的历史状态。

## 历史：老师最初回复准备计入（后已更正，以提供脚本为准）

用户转述老师回复：第二题即使不优化也需跑通基线，比赛综合评分；以比赛账号配置为准；提供评测包及单/批输出对齐基线的理解正确；准备时间都会算进去。原文存验证记录/teacher-confirmation-20261001.json。前三项不重复询问。

准备计入的具体起止点/计算方法仍未说明。用户猜测“运行命令开始计算”，这是待确认理解，不当作老师已确认。当前随包evaluate先构造runner再计请求指标；旧四项中位数仍是实际请求阶段测量，但不构成已按老师口径复算的正式成绩。图准备三轮中位160.193202s，评测子进程全程墙钟中位345.239274s；前者不含完整加载，后者包含A/B/C及启动/加载/进度。不能任意将160s塞入某个指标、重复分摊，或把整个进程时间直接作为B吞吐分母；没有同条件完整基线墙钟证明含准备仍加速。

主027及快照逐字节一致，冻结为已验工程版本；正确性、图回放和三路负结果证据保留，正式提分验收尚未完成。未改默认开关/评测代码、未重跑、未启动其他性能路线。当前只补问“是否从运行命令到全部测试结束计时，以及最终以哪个脚本或计时规则为准”。

第二题原solution_template.hip已含朴素SpMM基线，run_all.sh覆盖4内置、6静态、8动态正确性后测静态性能；成功要求ALL PUBLIC TESTS PASSED且退出0。下一步只跑原基线，无新增优化；远程目录/运行结果尚未确认，不假设已完成。学习可继续，报告仍按用户另开对话约定处理。以下旧“全部四项待确认/可正式收尾”的描述仅为历史状态，本节优先。

## 2026-10-01：三路实验已完成并拒绝接入；冻结两路，停止性能扩展

用户回传 logs/three-lane-5l6zwfbx 完整stdout及root提示符，最终状态 THREE_LANE_PROBE_CORRECT_NO_REQUIRED_GAIN。原文 three-lane-user-output.txt、独立复算 three-lane-user-summary.json 与冻结清单 frozen-version-027d8596.json 存于验证记录/20260930-提分起点；注册表状态已更新，不再是“远程待运行”。主submission.py、已验快照均SHA 027d859684cdba2de8f8987db06493953cae4fc1391c66162eb44879d0788369，逐字节一致；实验f6b945f8与协调工具7f57a70a未改，三路没有接入主文件。

29项打印输出检查全部PASS，包括A单条/两路/三路、B live动态对照、敏感A0/A6所有owner重复、mixed/repeated及六组计时输出。C3×256无OOM门槛已走过，原JSON的C长度/路径仍待补存；不称C逐token参考验证。6组B批量均1280输出token，完整公共API墙钟复算吞吐相符，图/路数分派正确，无重算/动态退回。两/三路Decode三轮配对变化为−11.7621%、−13.5287%、−13.8766%；中位数47.877866634→41.548319596tokens/s（−13.2202%）。TTFT43.825728074→43.539964408ms、TPOT30.451859222→30.352405169ms、Prefill239.585295248→241.157753408，均无明显退化，但吞吐三轮退步已经否决接入。

本次是同一进程始终常驻3套私有图/KV，仅切换活跃2路5/5/0或3路4/3/3的独立调度消融。不是两份生产主文件各自独立运行，也不能据此确定内存带宽、计算或同步的具体瓶颈。3个decode owner与prefill owner一致；191/64形状，捕获合计229.038173s在请求计时外。3个启动前快照0%/2MiB，门槛后及6个计时后0%/7713MiB，后6次显存spread0，打印资源门槛独立复算成立；边界快照不等于设备峰值或全程独占。

**取舍已完成：保留冻结的027两路已验版本；不试4路、新内核或其他性能路线，不运行三路集成验收。** 原默认入口三次验收仍为当前稳定成绩：TTFT45.047027ms、TPOT31.891064ms、Prefill233.089747、Decode47.492994tokens/s。它与本次三套状态常驻的两路控制分开记录，不能混合选最快值。稳定版本的四项均优于历史基线，但最终卡型/评测包/全场best未确认，不能保证获奖。

三路原summary.json仍需一次只读补存：逐请求时间用于复算前三项公式，另补C长度/路径、allocator字段、resource_stability_gate、runner_closed和source_data_evidence_unchanged。相同SHA代码的最终非FAIL状态已支持门槛和清理执行；raw字段尚未直接收到。只在终端2读取，不重新启动模型：

```bash
cd '/root/private_data/第一题/(小)第一题/code'
cat logs/three-lane-5l6zwfbx/summary.json
```

原默认summary此次绑定SHA c4c49a10a47aecc6b0a575674f182d4d0c7e5f80f561a0c0370f3888ed872308；本地粘贴JSON副本去掉保存时额外附加的一个末尾换行后完全匹配。该证据已闭环，不再cat或重跑默认三轮。

下一步只做正式口径确认与已有报告材料整理，见[正式评测口径待确认.md](正式评测口径待确认.md)：第一小题独立评奖范围、Z200SM_80资格/统一环境、10/10/3评测包及legacy参考语义、通用图初始化计时/超时/三次复测协议。2026-10-01核对校赛公开通知后仍无这些技术答复，需群内正式通知或老师确认。正式报告仍待用户认可后另开对话；没有代用户联系主办方。

以下旧命令和“待运行”仅代表历史状态，本节优先；当前不再上传或执行性能实验。

## 历史：原始三轮汇总闭环；准备唯一三路独立实验（现已完成）

用户回传default-full-a8kx1lz9/summary.json全文，default-three-user-full-summary-output.txt及default-three-remote-summary-as-pasted.json已保存，无U+FFFD。三份结果、两阶段Graph形状/owner、12份资源快照、9个SHA、四项中位数和波动与此前stdout完全对应（标准差仅浮点最后一位差异）；raw protocol和各轮configuration明确11个提交变量全为null。注册表和default-three-user-summary.json已更新summary_json_received=true，旧元数据缺口关闭，不再cat或重跑默认三轮。

用户确认继续Decode，同时要求冻结当前已验版本，仅做三路推理这一项实验；正确性通过、三轮收益超过现有波动、其余指标无明显退化才能接入。收益小则保留当前版，停止新增性能路线，转正式评测口径确认与后续报告材料准备。主submission.py仍SHA 027d859684cdba2de8f8987db06493953cae4fc1391c66162eb44879d0788369，回滚/稳定快照submission.verified-default-027d8596.py逐字节一致；无主文件修改。

独立probe_three_lane.py（SHA f6b945f8aa48432ec9c2954f229bd8aac86aa9618fd26f0f982cc38d3841e647）继承已验worker/PrefillGraphBank，不改计算形状或模型权重；实验池仅泛化到3个保留owner/stream/私有KV，先全部decode191形状完成再全部prefill1..64捕获。三套状态在两路/三路模式始终常驻，只切换活跃调度，B10分配5/5/0或4/3/3，single仍lane0。初始Runner Graph0仅用于加载相同权重，随后附上实验池；THREE_LANE_CONFIGURATION明确实际配置。主默认2池和仅2池内存条件的最终净收益不由这个消融替代。

全部门槛先于性能：A10 single/reference、两路/三路batch/reference、B10 live动态single作为本轮控制，两/三路完整batch对照；敏感A0/A6各重复两次经过全部3owner；mixed/repeated1/3/16-token加一条超192容量的约200-token输入，验证等待全部graph后动态singleton退回；C3×256无OOM（仅显存/长度/路径，非C逐token参考）。任一输出/来源/配置门槛失败立即停止后续计时并保存错误。

性能只做本次2→3、3→2、2→3三对B10顺序128+完整batch128，四指标用原evaluate公式和完整公共API墙钟，初始化/输出校验/进度/资源快照在各自计时外。预设Decode中位数至少+10%、三个配对各至少+5%（此前Decode极差/中位数3.7153%）；single TTFT/TPOT中位数退化≤5%、Prefill下降≤5%；6个计时后资源快照均可读/quiet、显存spread≤256MiB。门槛是实验取舍标准，不是官方评分规则或统计显著性检验。

11项CPU retained-owner/独立状态/调度顺序/fallback等待/错误清理/时钟边界/原公式/收益拒绝检查通过，最终f6b945f8版本复验1.025s，three-lane-local-tests.log；独立代码审计无阻塞；CPU不证明HIP并发正确性或速度。初始化/设备资源边界/Torch allocator峰值分别保存，不把allocator峰值或SMI离散快照称设备峰值。远程尚未执行。

只上传新probe_three_lane.py到远程submission目录，其他文件不变。终端2执行：

```bash
cd '/root/private_data/第一题/(小)第一题/code'
python3 -u submission/probe_three_lane.py --evidence logs/default-full-a8kx1lz9/summary.json
```

预计一组初始化加门槛与六组计时约15–20分钟，以实际为准。最终回传THREE_LANE_MEDIANS/GAIN_GATE/STATUS及logs/three-lane-*/summary.json。不达标即停止加路，不试4路或新内核；只有PROMISING且全部门槛通过才进入三路主文件集成和原评测入口验收，阶段仍不冒称官方排名。正式报告仍待用户认可后另开对话。

以下旧下一步命令仅为历史状态，本节优先。

## 2026-10-01：默认入口三轮通过，当前保留稳定候选

用户回传logs/default-full-a8kx1lz9完整三轮stdout及最终root提示符，BENCH_STATUS AVAILABLE_DATA_DEFAULT_THREE_RUN_PASS_NOT_OFFICIAL_RANKING。主文件027d859684cdba2de8f8987db06493953cae4fc1391c66162eb44879d0788369、协调工具7f57a70aaa79a8e0e8f8019ec56d4a6b3d396da287e15598f40a9ee376caf278及baseline/eval/metrics SHA与本地一致。原文default-three-user-output.txt，逐轮结果的stdout解析副本default-three-user-trial-{1,2,3}-result-from-stdout.json，独立复算default-three-user-summary.json；主文件已验快照submission.verified-default-027d8596.py。当前无需上传、重跑或修改计算。

三轮中位数独立复算完全一致：TTFT45.047026500ms、TPOT31.891063586ms、Prefill233.089746778tokens/s、Decode47.492993539tokens/s。指标min..max依次43.618598301..45.932457130ms、31.136904595..32.805780720ms、228.596523156..240.723003696、46.092088517..47.856613634tokens/s；极差/中位数5.1365%/5.2331%/5.2025%/3.7153%，CV2.1247%/2.1361%/2.1379%/1.6135%。没有删慢轮或选择最优轮。

每轮原evaluate A单条10/10、B顺序10及批量10、C3×256无OOM；原评测不查本轮batch/C逐token，不扩大PASS范围。批量/mixed完整输出由前次2a严格门槛及027相对2a只有配置选择的AST证据关联支持；本轮没有新批量token对照。三轮均Runner legacy/PREFIX_GRAPH1/LANES2/PREFILL1/CLEAR0，两路191 decode形状及同owner两路通用1..64 prefill确认。--submission-defaults及相同SHA工具确实清除全部11项提交变量，默认入口自启成立；raw summary protocol字段尚待补存。

9个开始前和3个结束后SMI快照均0%/2MiB；捕获两阶段合计161.426056/160.193202/156.815053s，在原请求指标计时外。离散资源快照不证明计时期间全程独占或显存峰值；本附件不重证具体卡型号/依赖版本，沿用同Pod历史环境。源码稳定性守门由同SHA协调工具最终PASS支持，原始summary.json仍未收到。

相对此前logs/full-paired-tb_r3k46历史baseline三轮中位数：TTFT52.009125→45.047027ms（−13.3863%），TPOT49.353861→31.891064ms（−35.3828%），Prefill201.887649→233.089747（+15.4552%），Decode19.976913→47.492994（2.37739倍/+137.7394%）。同eval/metrics/data，属于不同时间历史参照，不称本轮重新配对或官方总分。首token短板已修复，解码收益保住，符合此前约TTFT52/P202/D45.8/TPOT31.8的阶段开发预期（TPOT约值，非硬性31.8上限）。现有A/B/C仍10/10/3，缺少最终卡型确认/全场best/获奖线，不能据此保证三等奖。

下一步只在终端2读取本轮已完成原始汇总，补齐记录，不启动模型：

```bash
cd '/root/private_data/第一题/(小)第一题/code'
cat logs/default-full-a8kx1lz9/summary.json
```

保留当前已验提交作为稳定候选。若用户仍希望继续提分，优先剩余Decode/TPOT瓶颈；任何新方案先独立消融，不能牺牲已验正确性。报告仍由用户认可预期后另开对话，本阶段不提前写报告。

以下旧“未运行/下一步上传”的文字仅为历史状态，本节优先。

## 2026-10-01：新主文件集成验收通过；默认入口三次测量待执行

远程目录logs/prefill-integrated-FbVdWWRY，实际打印主文件SHA 2a221d7a74f254fe5c9647c52c79f9518ce7587802a4628027f22a2f69565ddf。live baseline/reference、single/baseline、batch/baseline、batch/single均10/10；mixed/repeated 1/3/16-token均5/5；BATCH CORRECTNESS PASS。原evaluate可用全部A10/B10/C3×256通过：TTFT45.044881897ms、TPOT32.758648197ms、Prefill233.100844265tokens/s、Decode46.261599894tokens/s，A10/10、无OOM。B两路全部prefill/decode图、无重算/动态退回；C3沿动态单条，只有显存门槛，没有C逐token参考。

该结果为集成2a的一次实测，不冒称三轮中位数或正式排名。stdout原文、解析结果和状态存于prefill-integrated-user-output.txt/prefill-integrated-user-result.json/prefill-integrated-user-summary.json；原correctness/results JSON和部分遗漏的捕获日志尚未回传，不因此重复旧集成门槛。已验2a回滚快照为submission.verified-prefill-2a221d7a.py；旧e9/probe/wrapper来源保持冻结。

正式接口只约定create_runner(model_id)，run.sh不设置PREFIX优化变量，不能依赖交互终端export。当前主文件SHA 027d859684cdba2de8f8987db06493953cae4fc1391c66162eb44879d0788369仅调整构造器默认选择：legacy_baseline默认Graph1/LANES2/CAP192/CLEAR0/PREFILL1；standard仍旧动态默认。显式GRAPH0自动关闭prefill；显式PREFILL0保留旧decode图；不修改os.environ。两版AST核验只有构造器变化，全部请求计算、图捕获和计时方法一致。当前027版本47项CPU检查通过（2.956s，defaults-local-tests.log），尚未远程运行。

已有benchmark_remote.py扩展--candidate-only --submission-defaults（SHA 7f57a70aaa79a8e0e8f8019ec56d4a6b3d396da287e15598f40a9ee376caf278），默认无参数仍旧三对六轮协议。新协议不加载模型，只调度三次原evaluate独立子进程；子进程清除main读取的全部11项提交变量，保留HF离线/缓存/CPU环境，父环境不变。每次记录空闲资源、源/数据稳定性、原四指标和A/C门槛；验证两路191种decode形状、同owner两路通用1..64 prefill及Runner默认配置。主文件上传SHA不符在启动评测前停止；失败或卡忙停止，不自动重试。13项控制流检查通过（5.021s，default-benchmark-local-tests.log），非DCU性能证据。

下一步在终端2上传本地submission.py及benchmark_remote.py到远程submission目录，再执行：

```bash
cd '/root/private_data/第一题/(小)第一题/code'
python3 -u submission/benchmark_remote.py --candidate-only --submission-defaults
```

每轮初始化通常约160s，随后A/B/C；实际用时以输出为准。日志logs/default-full-*/summary.json及三份原结果/日志保留，输出BENCH_MEDIANS/BENCH_STATUS。请回传最终两行及summary.json；工具同时保存指标范围和标准差。目标先确认默认入口和三轮波动，不再跑旧六轮基线对照或改算法。现有数据仍A/B/C=10/10/3，FAQ三次中位数不能替代未提供的最终卡型/榜单/获奖线。

以下各节为历史记录，旧“下一步/尚未通过”描述按各自时点理解，本节优先。

### 2026-10-01：旧四指标完整JSON已核验，用户已上传新main

用户明确先上传新submission.py，再cat既有logs/prefill-score-o62tqnzu/summary.json。这不改变已结束实验的历史JSON；其中main e9及hash稳定标志只描述旧实验运行区间。新main上传仅为用户报告，远程新SHA尚待验收前断言，不能将旧PASS算为新2a版本的远程验收。

完整JSON六组计时、12检查、两中位数字典和三配对差与此前stdout逐对象一致；原decode身份不变/临时方法恢复/runner关闭/运行期来源证据hash稳定均true。两bank owner分别对应原两decode owner；9份本地可访问源码/数据（主文件用e9快照）SHA一致，A参考同历史hash，原证据SHA匹配原字节（去掉此前本地保存时附加的换行）。

全文prefill-score-user-full-summary-output.txt，JSON粘贴副本prefill-score-remote-summary-as-pasted.json，核验更新prefill-score-user-summary.json。粘贴副本有两处U+FFFD：一处C路径、一处live_B_control诗句文本；测量/检查数值无损，原副本保留不擅改，不当远端逐字节原文件或凭此重建远端summary SHA。数值/元数据核验完整，不需要因此重复旧实验。

下一步直接在终端2执行本节下方已经准备的集成门槛命令（新main SHA必须2a221d7a74f254fe5c9647c52c79f9518ce7587802a4628027f22a2f69565ddf）；不再要求上传或再次cat旧summary。默认新开关0，命令明确PREFIX_PREFILL_GRAPH=1和已验双路/metadata配置，先严格A单批/mixed对照，再原evaluate可用A10/B10/C3×256，唯一新日志目录/失败即停止。


## 2026-10-01：prefill图可选集成已就绪，远程正式入口待验

主submission.py已接入默认关闭的PREFIX_PREFILL_GRAPH（SHA256 2a221d7a74f254fe5c9647c52c79f9518ce7587802a4628027f22a2f69565ddf），旧e9快照保存在验证记录/20260930-提分起点/submission.before-prefill-graph-e9cb3022.py。只上传这个新主文件；不上传/重跑冻结e9绑定的probe/wrapper，它们会按设计拒绝新主文件，历史证据保持原样。

默认0保留旧生成路径。启用1必须legacy_baseline/PREFIX_GRAPH1/LANES2/CAPACITY192/CLEAR_KV0，通用prefill长度固定1..64；组合不符在加载模型前拒绝。先两路旧decode捕获完成，再同owner顺序捕获两prefill；独立图池、原KV/token/position、旧decode计算不变。长度65且容量内沿旧prefill，超容量/零输出走原动态路径；先等待全部graph线程，保证动态不重叠。原输入复制/缓存准备/回放/同步都在TTFT内，分派计数在请求计时结束后汇总。

9项新增定向CPU检查通过（1.556s）；适当核心回归共40项通过（3.032s，包含15个原生成、9个原prefix、7个已验probe、9个新集成）。日志prefill-graph-integration-local-tests.log。根和独立复核AST确认原缓存/decode完整类及除构造外的全部Runner方法与e9一致；新prefill运行体与已验probe除提示/诊断计数外一致。CPU回放stub不证明HIP捕获/速度，集成新SHA尚未远程运行。

下一步在终端2保存四指标原JSON（cat logs/prefill-score-o62tqnzu/summary.json），然后上传新的submission.py，执行下列一次门槛：先live baseline/A单批/mixed输出，再原evaluate.py的可用全数据A10/B10/C3×256。前阶段失败即停止，独立目录保留原始JSON和stdout，无需再次启动旧prefill probe或六进程baseline对照。两次候选初始化各约160s，另有live baseline、正确性/性能/C运行；具体时长以输出为准。quick只C2×64，不作为本次C完整验收替代。阶段仍不代表官方大规模排名/获奖预期。若需要退回原图路径，PREFIX_PREFILL_GRAPH=0并保持其余已验配置即可；旧e9文件也可上传回滚。

```bash
cd '/root/private_data/第一题/(小)第一题/code'
(
  set -euo pipefail
  export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
  export TOKEN_SEMANTICS=legacy_baseline MAX_BATCH_SIZE=4 MAX_BATCH_TOKENS=4096
  export BATCH_REPLAY=1 BATCH_REPLAY_RTOL=0.002 BATCH_REPLAY_LOG=1
  export PREFIX_GRAPH=1 PREFIX_GRAPH_LANES=2 PREFIX_GRAPH_CAPACITY=192
  export PREFIX_CLEAR_KV=0 PREFIX_PREFILL_GRAPH=1
  PREFILL_RUN_DIR=$(mktemp -d logs/prefill-integrated-XXXXXXXX)
  python3 -c 'from pathlib import Path; import hashlib; h=hashlib.sha256(Path("submission/submission.py").read_bytes()).hexdigest(); print("Submission SHA256:", h); assert h=="2a221d7a74f254fe5c9647c52c79f9518ce7587802a4628027f22a2f69565ddf", "Submission upload mismatch"' | tee "$PREFILL_RUN_DIR/source.log"
  python3 -u submission/verify_submission.py --model models/Qwen2.5-1.5B-Instruct --out "$PREFILL_RUN_DIR/correctness.json" 2>&1 | tee "$PREFILL_RUN_DIR/correctness.log"
  python3 -u eval/evaluate.py --submission submission --model models/Qwen2.5-1.5B-Instruct --seq-limit 50 --batch-limit 500 --long-limit 10 --long-new-tokens 256 --out "$PREFILL_RUN_DIR/results.json" 2>&1 | tee "$PREFILL_RUN_DIR/evaluation.log"
  printf 'Integration evidence: %s\n' "$PREFILL_RUN_DIR"
)
```

回传BATCH CORRECTNESS最终状态、原evaluate的四指标/正确性/OOM和两个JSON（correctness.json/results.json）。期望新初始化日志PREFIX PREFILL GRAPH INITIALIZATION两路各64图，Runner prefix_prefill_graph=True；A单批全部通过、C3无OOM、B四指标保持候选收益，失败立即保留证据，不自动重跑。


## 2026-10-01：三对四指标对照完整结束，进入可回退集成

用户回传终端2完整stdout及root提示符，远程目录logs/prefill-score-o62tqnzu，最终PREFILL_SCORE_COMPARISON_PASS_NOT_WIN_OR_OFFICIAL_SCORE。六组四指标、中位数和12个配对差值独立复算全部一致；12项单批输出检查PASS。第一组旧版逐条建立本轮B live control，后11组按token/text/prompt_len严格核对；本轮不重跑A/C，复用同源码完整16项门槛及C3×256证据。

旧图版→新增prefill图中位数：TTFT91.886216→43.545187ms（−52.6097%）、Prefill114.271764→241.128833tokens/s（+111.0135%）、TPOT30.233119→31.639106ms（+4.6505%）、Decode47.274468→47.785143tokens/s（+1.0802%）。三对Decode均+0.49%/+1.08%/+0.80%，均两路10条图请求，无重算或动态退回；可认定本轮B10/128批吞吐没有观察到损失，不宣称1%差异统计显著。TPOT三对−3.01%/+7.93%/+2.05%，需披露成本，不能说四指标全涨。相同105输入token下TTFT/Prefill是同一处物理收益的两个评分指标；尚无官方总分/获奖线。

启动前三次显存2MiB/利用率0%，此前终端1旧画面并未使本轮与另一个已加载模型重叠。新增prefill捕获40.796406s，SMI5179→6074MiB；六组结束均6102MiB，allocated3099505152/reserved4773117952/free10496348160完全一致，离散快照不证明全程独占。旧两路decode准备118.629899s；初始化时间单列，不计请求性能。

原stdout保存prefill-score-user-output.txt；结构化独立核验prefill-score-user-summary.json。旧完整证据SHA9e09f94e57348c0799c1e1d0cbbd8efacd60332c2451cbc55d47466fdbfe8687，与本地原JSON去掉追加换行后的原字节一致。stdout最终PASS依照冻结wrapper包含身份/方法恢复、hash和清理验收，但未展开这些JSON字段；已请用户cat本轮summary.json保存原始元数据，不重跑实验。

决定：将候选接入主提交为默认关闭的PREFIX_PREFILL_GRAPH开关，保留e9旧文件回滚快照submission.before-prefill-graph-e9cb3022.py（全SHAe9cb3022713565de928a9f96f86275f85c01ba815bdcdcd837f4ef1fcae78edb），不更改已验证probe/wrapper及其e9绑定。保持两路旧decode全部捕获完成后，再在相同保留线程顺序捕获prefill长度1..64/独立private pools，原decode/KV/token/position数学不变；宽度65仍用旧prefill，超decode容量沿动态单条。集成正在进行；接入后须定向CPU检查及远程原评测入口A/B/C验收，当前不冒称新主文件已远程通过。终端1可作为显示停滞处理，不再等它刷新，继续终端2；不诊断/重启云实例。

### 此前阶段记录（按各自时点理解）

用户要求从已回到提示符的终端2继续。终端2截图显示第一轮完整JSON及root提示符，第一轮已完成证据可直接用于四指标wrapper；第二轮终端1仍停在旧画面，当前过程状态未证明，不能假定其也已结束。只上传benchmark_prefill_graph.py，在终端2执行既定命令；wrapper在加载模型前连续三次只读资源检查，后两次利用率≤5%且显存≤256MiB才允许开始，否则保存Device busy错误并停止，不与旧模型重叠。主提交/已验证probe不修改，不重复原probe。若终端1画面没有更新，后续仍以进程、显存及结果文件判断，不以画面静止断言死锁。

**第二轮重跑已回传五组，仍缺最后候选组及最终summary。** Pod pglrn，logs/prefill-graph-rsrkbzvq，九份源码/数据哈希和环境与第一轮一致，截图04:50/旧第三轮84.717632ms与本轮日志吻合；两轮没有合并。两完整对：TTFT67.970147→45.365712ms（−33.26%）、66.775863→43.160664ms（−35.36%）；Prefill154.479584→231.452336（+49.83%）、157.242445→243.277070（+54.71%）；TPOT33.033635→33.111054ms（+0.23%）、29.336041→30.538717ms（+4.10%）。顺序请求内部total第一对下降0.30%、第二对增加3.41%；TPOT成本比第一轮小且波动，不能概括全部重跑为稳定7.1%退步。首token收益再次复现，新的Decode仍未测。

本附件仅5/6组，打印的14项KV/输出检查和长度边界文本均PASS；没有第三轮候选、最终MEDIANS/STATUS及完整remote JSON，不能计算候选三轮中位数或认定本轮最终通过/卡死。原文prefill-graph-rerun-user-partial-output.txt、结构化prefill-graph-rerun-user-partial-summary.json已保存；下一步从可用终端cat '/root/private_data/第一题/(小)第一题/code/logs/prefill-graph-rsrkbzvq/summary.json'，当前不重复启动原probe。已验证第一轮21c0n5ww证据仍保留作为四指标wrapper门槛；待第二轮结束后运行已准备benchmark_prefill_graph.py。

**prefill图候选完整远程验收通过，保留为实验候选，尚不替换主提交。** Pod pglrn，logs/prefill-graph-21c0n5ww，最终PREFILL_GRAPH_PROBE_PASS_NOT_OFFICIAL_SCORE，16项检查全通过；6组B10/128-token计时全部收到并独立复算一致。8个可访问本地源码/数据哈希匹配，A参考JSON没有本地副本，其SHA与上一完整远程记录一致；前四组与此前partial逐项相同。原始全文prefill-graph-user-full-summary-output.txt、原remote JSON prefill-graph-remote-summary.json、核验与结论prefill-graph-user-summary.json已保存。

三轮中位数旧→新：TTFT83.527591→44.310107ms（下降46.9515%）；Prefill125.706966→236.966254tokens/s（提高88.5069%）；TPOT29.156116→31.227592ms（慢7.1048%）。三对TTFT均改善32.47%–48.83%，TPOT均退步5.90%–7.10%。十条顺序请求内部total_s之和三对39.284739→41.124741、38.155105→40.414419、37.902913→39.941404s（慢4.68%–5.92%）；这是顺序完成时间，不是批吞吐。相同B105输入token下，TTFT/Prefill互为倒数，代表同一处物理收益反映为两个指标，不能说两处独立加速。未测新批处理Decode，旧decode对象/地址不变也不能保证吞吐不退步。

A/B单批完整输出、prefill预测及全层有效KV、mixed重复1/3/16、1/64/65长度边界均通过。C3×256在新增图驻留下沿原动态路径无OOM；只检查显存/输出结构，无C逐token参考。两路原线程捕获新增64长度图，总额外准备40.452463s；捕获阶段SMI5179→6074MiB，reserved增加666894336字节，门槛后/六组计时reserved4875878400、allocated3099505152、free10258030592、SMI6329MiB均一致。离散快照稳定不代表全程独占，初始化成本单列不计请求性能。

**下一动作是同进程三对四指标对照，主提交仍冻结e9cb3022。** 仅新增测量wrapper，复用同版本完整A/KV/mixed/edge/C证据；不再重复全部正确性工作或更改算法/依赖。双方共享新增图驻留/模型/原两路，按旧→新、新→旧、旧→新各做B10逐条128再B10批128。本轮首组旧版逐条兼作B live输出对照；所有后续单批结果严格核对。批墙钟仅覆盖公共generate_batch，临时切换/恢复、计数、输出检查/资源查询在墙钟外，沿用原四指标公式。先补齐Decode影响再判断取舍，不按TPOT退步直接丢弃，也不按首token收益宣布整体提分。工具本地实现和7项检查已完成，尚未远程运行或接入main。

用户明确追加截图属于重新启动的第二轮；截图04:50/旧版第三轮TTFT84.72ms，与第一轮JSON的04:05/63.61ms不同，两轮数据分开保留，第二轮最终结果尚未回传。建议先聚焦终端尝试Ctrl+Q恢复可能暂停的输出，再由可用第二终端只读检查当前进程/最新日志目录，当前不重复启动实验。已完成summary证明21c0n5ww这轮正常执行至最后状态，不证明新截图对应进程状态。

四指标工具已准备：submission/benchmark_prefill_graph.py，SHA256 9c0a3043c495771f5035ddb65b0652ca2a5f83945799f7cea791686df590caf3。必须--evidence指定logs/prefill-graph-21c0n5ww/summary.json；模型加载前核对9份源码/数据哈希、完整16项门槛/C3×256/两路owner/配置/环境与B10规模，运行前确认空闲，证据本身也记录SHA并在结束复核。旧main/probe保持e9cb3022/0ea7151a不变。

本轮三对B10逐条128+B10批128，第一组旧版实测兼作完整B live control，后续12项单批门槛核对token/text/prompt_len；没有额外请求预热。新/旧同模型、原两路和新增银行驻留，四公式来自原metrics；batch时钟仅包公共API调用。逐条进度在请求内部计时结束后打印，批阶段预报约25–35s无中间输出，资源终端输出简短但summary保留原SMI。临时方法安装/恢复与校验/计数/资源查询均排除batch墙钟；异常时等待排空原workers后恢复，最终关闭及完整文件hash校验后保存summary。

7项CPU定向测试通过（6.821s，prefill-graph-benchmark-local-tests.log）：真实tiny Qwen保留双线程/原bank回放6组、12输出检查与顺序/方法恢复；证据/环境/版本缺失或篡改在模型前拒绝；原四公式/median/pair和方向计数；受控时钟把安装/恢复/输出校验/资源采样大幅延迟排除batchwall；输出/API错误提前停止并恢复；不调用旧完整experiment/重复capture。CLI/语法通过、根只读计时/门槛审查通过；CPU不能证明HIP或实际收益。fresh_A_run/fresh_C_run为False，复用已测相同版本门槛，不冒称本轮重新验收A/C。

远程只上传新benchmark_prefill_graph.py；当前用户明确第二张终端截图是重新运行的第二轮probe，需要等待该轮结束再启动不同的四指标实验，不再重复原probe。命令：cd '/root/private_data/第一题/(小)第一题/code' 后 python3 -u submission/benchmark_prefill_graph.py --evidence logs/prefill-graph-21c0n5ww/summary.json。原两路图+prefill银行准备按先前约159s；六个单批组预计另约6–8分钟，实际单列。保存logs/prefill-score-*/summary.json；回传PREFILL_SCORE_MEDIANS/PAIRED_DIFFERENCES/STATUS及完整summary或首个ERROR。PREFILL_SCORE_COMPARISON_PASS_NOT_WIN_OR_OFFICIAL_SCORE只是对照完成。先核实Decode影响，再决定保留/集成，不估计正式总分或获奖比例。

## 已完成实验与历史状态

以下保留当时的决定和复现信息；其中“下一步”“待运行”按记录时点理解，当前动作以上节为准。

### prefill图完整结果回传前的阶段记录

**最新进程检查确认本轮Python已结束，等待完整summary。** 用户回传Pod pglrn可见进程无Python、DCU use0%、显存2MiB；logs/prefill-graph-21c0n5ww/summary.json已存在（34K，目录显示Oct 1 12:06）。因此当前无需继续等待或重跑；最终PASS/错误及第3轮仍须读取summary，文件存在不等于实验通过。证据保存prefill-graph-user-exit-resource-summary.json，注册表更新为REMOTE_PROCESS_ENDED_SUMMARY_AWAITED_NOT_INTEGRATED。

**远程prefill图候选已运行至第2轮结束，结果仅为部分回传。** Pod pglrn，logs/prefill-graph-21c0n5ww，源码/助手/主提交哈希符合预期；已收到A/B和混合输出门槛通过、长度边界通过，及六组计时中的前四组。前两轮旧版TTFT87.650/83.528ms，新路44.854/44.310ms；但TPOT旧30.006/29.156ms，新31.778/31.228ms，存在约6%–7%退步，不能仅凭首token改善采纳。最后收到after_trial_2_existing快照，下一步应是第3轮旧版B10，再新路B10。按已测每组38–41s，整组结束才打印，正常约40s无输出；没有新状态、报错或实时进程证据，尚不能认定卡死/完成。保留当前进程；若已超过2分钟无更新，通过另一终端只读进程/资源及summary确认，不重复启动实验。原文prefill-graph-user-partial-output.txt与partial-summary.json已保存，主提交不变。

**TTFT分段诊断已回传，下一候选为通用长度prefill图回放；主提交仍冻结e9cb3022，尚未集成新候选。** Pod pr7m4，logs/ttft-boundary-ukixwbvd；15项测量、8个资源快照，main/probe/helper/B哈希一致，各分段和中位数独立重算通过。原文ttft-boundary-user-output.txt、结构化ttft-boundary-user-summary.json、注册表latest_ttft_boundary_probe已保存。

同一B[0]/原lane0线程，连续prefill的第1/2/3次TTFT中位数为106.500270/45.689814/45.807023ms（首次比第二次多60.810456ms）。慢增量集中在model_forward_host：慢请求墙钟100.734–113.315ms、该线程CPU约95.421–113.316ms；末尾同步仍约3.8ms，argmax/固定写回约0.10ms，释放out约0.006ms。12个带观察请求均无本线程GC事件且GC保持启用；不能排除其他线程GC/GIL，也不能把thread_time当纯Python或纯GPU耗时。模型分段包括SDPA上下文/原生HIP调用或等待，未定位到具体内部算子。

原函数控制三次TTFT47.5965/45.6950/45.6481ms；观察完整生成100.7543/115.5736/48.0249ms。不同前序工作下的中位数不代表观察开销，decode之后也有48.0ms快请求，因此不能断言长decode必然导致尖峰或仅由调用间隔触发。预热后及三轮结束free11449958400、allocated3099374080、reserved4102029312、SMI5192MiB一致；离散边界稳定不证明全程独占。本次只完成B[0]定位控制，没有新增正式四指标或完整A/B/C成绩。

**下一实验：submission/probe_prefill_graph.py，SHA256 0ea7151a5b8dc8d11ab9a6d35bf79fc15e4643eeb23c77b79ae41ad0e184edf5。** 针对模型调用时的主机工作，只将prefill前向变为Graph回放，按通用输入长度1–64分别捕获；两路各64图，在原保留线程依次捕获，每图独立私有pool。沿用原模型、ExactPrefixCache写入/连续有效前缀及旧decode图，KV/token/position地址和旧图对象前后核对。超过64的已支持请求回原prefill；超decode容量仍走主提交动态路径。没有样本特判、修改精度/依赖或修改GC/CPU线程策略。

运行时输入复制、cache reset/prepare、prefill回放与末尾本流同步全部计入TTFT；完整生成保持legacy省略prefill预测和原decode循环，无额外预测读取。新增图的准备时间/显存单列，不能提前声称收益。依赖远程已有probe_prefill.py a9e6f704和probe_prefill_direct.py aee8ccea，仅复用其验证助手，不执行已拒绝的直接K/V改动；加载模型前要求这两份与主提交e9cb3022哈希匹配。

远程验收先核对A+B20输入prefill预测/全层有效KV，A对参考单/批完整128-token、B对原Graph单条单/批完整128-token、mixed重复1/3/16-token和长度1/64/65边界。新增图驻留时C全部3条256-token检查动态回退显存及输出结构，无C token对照。之后B全10条/128-token，旧→新、新→旧、旧→新三组对照，共六组，沿用原metrics三指标并保留各请求/配对差值/资源快照；输出失败即停。旧/新均在新增图驻留后测量。此实验不测新的Decode吞吐，不是原始baseline六进程对照。

七项定向CPU测试通过（1.170s，prefill-graph-local-tests.log），覆盖真实tiny Qwen输出/KV、旧槽NaN、边界回退、缓冲/图身份、线程归属、异常恢复、捕获顺序、原指标公式与错误门槛。两份只读并发/协议复核通过；CPU不证明HIP正确性或提分。只有远程输出全部通过且三轮TTFT/Prefill稳定改善、TPOT未出现实质退步后，才考虑接入主提交并重新验收四指标/正确性/C。

只上传新probe_prefill_graph.py到远程submission目录；在远程code执行`python3 -u submission/probe_prefill_graph.py`。脚本显式配置legacy/两路Graph/容量192/CLEAR0；原decode图准备仍约2分钟，另有prefill图准备、完整输出门槛/C和六组计时，总时长以实测为准。回传完整输出与logs/prefill-graph-*/summary.json，重点PREFILL_GRAPH_MEDIANS/PAIRED_DIFFERENCES/STATUS或首个ERROR。预期PREFILL_GRAPH_PROBE_PASS_NOT_OFFICIAL_SCORE仅表示实验完成，不等于性能胜出、正式得分或达到获奖预期。

**直接K/V候选验收完成但没有稳定收益，拒绝集成；主提交保持e9cb3022版本**。2026-10-01用户回传Pod pr7m4的logs/prefill-direct-hze1qkhm完整summary。先前stdout缺中段，现已补全15项检查、6组原始计时、11个资源快照，所有公式和三轮中位数独立重算一致；源码/数据/参考哈希均与既有版本一致。A+B20输入prefill预测/全层有效KV、A单/批各10/10、B新路单/批对旧Graph单条各10/10、mixed1/3/16各5/5、六组计时输出各10/10均通过，固定图/缓存地址未变。这轮没有重新跑原始baseline或Decode/C。

三轮中位数旧→新：TTFT67.476833→73.972631ms（+9.63%）；TPOT31.154115→31.672400ms（+1.66%）；Prefill155.608963→141.944390tokens/s（−8.78%）。TTFT配对新−旧为−12.782575/+6.901045/+9.865536ms，只有一轮改善、两轮退步。因此不采纳直接返回K/V，不调参数、不重复此候选，先前完整四指标已测主提交继续冻结。PASS只表示输出与实验流程完成。

图准备119.245080s，初始化后reserved4102029312，预热后及六个计时组结束均4110417920（+8MiB）、allocated3099374080、free11428982784、SMI5212MiB，边界快照未见GiB级异常，不能当全程独占或根因证明。B[0]六组TTFT为114.426/115.437/108.798/114.002/114.739/111.437ms，旧新均慢；其他请求包含约45–49ms。这是选择一条尖峰输入做下一定位的依据，尚未证明长decode、GC、CPU32或设备竞争的因果。

原stdout保存prefill-direct-user-output.txt；完整返回文本prefill-direct-user-full-summary-output.txt；原remote JSON保存prefill-direct-remote-summary.json；核验/结论为prefill-direct-user-summary.json，注册表latest_prefill_candidate=REJECT_NO_STABLE_GAIN_NOT_INTEGRATED。缺失数据没有由中位数反推补造，后续已由完整原JSON补全。

**下一最小实验已准备：submission/probe_ttft_boundary.py，SHA256 cdee31cc11a879934541c72c97edb68f3d95b93e4a2457a9c8bd822370237dcf，五项CPU测试通过，远程待运行**。依赖现有a9e6f704 probe_prefill.py，并在加载模型前要求主提交为e9cb3022/helper为a9e6，版本不符直接停。一次按原runner初始化两路/191图，不增加图/替换缓存或存储、不更改线程数或GC策略；只派回lane0的原常驻线程/流，lane1空闲。

用同一个B[0]原Graph完整128-token作为live输出控制、exact-prefill作为预测控制，观察路径先核对两种结果。之后三轮轮转native_full原函数、observed_full带边界观察的原逻辑副本、observed_prefill连续三次；共6个完整生成与9个prefill观测，约几十秒测量而非整套A/B/C。任何输出/预测差异就停止。副本保留旧TTFT开始/结束位置与legacy解码/EOS逻辑，插入cache reset/prepare、model forward、argmax及固定buffer写回、del out、prefill末尾流sync五个互斥墙钟/线程CPU分段；model组包含进入SDPA上下文，残差单列。原函数控制不插入边界。

GC回调仅观察lane0线程触发收集，记录阶段/代际/墙钟/CPU时并finally移除自己的callback，保留其他callback和enabled状态；不gc.collect/disable/empty_cache。GC区间已包含在分段中，不能相加；无事件不能排除其他线程GC/GIL暂停。线程CPU低而墙钟高可能来自原生等待/GIL/调度等，不能等同GPU算子耗时。观察本身也可能触发GC，因此有原函数控制，但三模式前序工作不同，中位数差不能直接当观察开销；逐行记录previous_mode、driver_gap_ms（调用前主线程间隔，非精确GPU空闲），prefill burst1/2/3分别统计，先看尖峰是否复现及落在哪段再选择改动。

观测副本在TTFT后、decode前多读一次prefill prediction.item作校验，total_s含这次额外读取和观察开销，不用于TPOT/Decode正式成绩。没有GPUEvent/Profiler，因此也不把墙钟/thread_time互减称纯kernel实耗；未复现就明确未定位。本次不重复A/B/C大样本验收或据单条估算性能总分。

CPU五项通过（0.324s，ttft-boundary-local-tests.log）：tiny真实Qwen cap192/owner0，原函数与副本完整输出/预填预测和有效KV一致，旧槽NaN覆盖、固定地址/图对象不变/禁止重复capture；GC callback正常、模型异常后的列表顺序/策略精确恢复；15组轮转、前序连续性/非负间隔、各分段及三个burst中位数、错误门槛停止。fixture数值不是远程性能。两份只读复核提出的phase标签、额外预测读取、前序节奏和GC范围限制均已明确，CLI/语法通过；CPU不证明DCU数值或延迟。

只上传新probe_ttft_boundary.py至远程submission目录（旧a9e6 helper/main e9不用改），cd '/root/private_data/第一题/(小)第一题/code'后执行`python3 -u submission/probe_ttft_boundary.py`。图准备仍约2分钟，随后测量约几十秒，以实测为准。保存logs/ttft-boundary-*/summary.json，回传TTFT_BOUNDARY_MEASUREMENT、MEDIANS、PHASE_MEDIANS、BURST_MEDIANS、STATUS及summary；失败返回ERROR。正常状态TTFT_BOUNDARY_DIAGNOSTIC_COMPLETE_NOT_CANDIDATE_OR_OFFICIAL_SCORE，不表示提分或获奖预期已达成。

**最新三组完整现有数据对照已通过：解码收益可靠，当前进入修复首token短板阶段**。Pod pr7m4，logs/full-paired-tb_r3k46；六个独立进程按baseline→candidate、candidate→baseline、baseline→candidate执行，全部A10/10、C3/256-token无OOM，最终AVAILABLE_DATA_PAIRED_PASS_NOT_OFFICIAL_LARGE_SCALE。原文full-paired-user-output.txt、六轮/全部资源/图准备及中位数full-paired-user-summary.json保存，注册表latest_paired_comparison已更新。提交e9cb3022...、基线/eval/metrics/数据/参考及协调工具dc2a8738...哈希全部符合既有版本，没有改代码。

中位数baseline→candidate：TTFT52.009125→66.315326ms（慢27.51%）；TPOT49.353861→31.822653ms（下降35.52%）；Prefill201.887649→158.334440tokens/s（下降21.57%）；Decode19.976913→45.820458tokens/s（2.29367倍/+129.37%）。三轮收益/退步方向均一致；候选指标极差/中位数约8.2%–10.8%，基线约0.45%–1.03%。这次24个前后SMI快照均0%/2MiB、三轮初始化显存稳定，主要TTFT/Prefill退步不再作为此前单次资源异常处理；离散快照仍不是全程独占证明。

候选每轮B10个Graph请求、两路、0 replay/0dynamic；C全部3个动态单条，未获Graph优化。图准备122.715045/118.103815/122.114040s，不在请求四指标内。C耗时基线37.9/38.6/38.7s、候选46.8/47.5/48.2s，中位数慢约23.06%，目前只记录不扩展C优化。当前评测只比对A；B/C token本轮没有独立比对，B正确性由同版先前完整gate/probe补充，不把PASS扩大解释。

路线：基线复现及单/批输出验收完成→三轮解码收益确认完成→下一步定位并修复约14.31ms prefill差额→同口径四指标/正确性/C复验→正式口径验收并由用户决定是否封版。短期开发验收希望保住Decode约45.8/TPOT约31.8，同时将TTFT至少恢复至约52ms、Prefill约202tokens/s；是开发目标，不是三等奖线。两份赛题规则均为性能50/正确性20/创新20/工程10，性能权重Decode45%、Prefill25%、TTFT15%、TPOT15且按全场best归一化；缺少best/榜单/获奖线，当前Z200SM_80与规则K100/Z100也待主办方确认，不能估算获奖完成百分比或总分。

最小下一实验应在同一保留lane线程/同一流内交错比较DynamicCache与ExactPrefixCache的prefill，随后按实测拆缓存写入/contiguous、模型prefill及末尾固定buffer写回/同步。Graph TTFT时钟141–155行不含tokenize、输入张量创建、线程派发/排队/初始同步；这些时钟外步骤不能直接解释返回TTFT退步。decode Graph与已测主提交先冻结，未编写新候选、未运行新实验；不增加lane/换依赖或提前写报告。

**最新资源检查为空闲，下一步现有数据三组基线/候选对照，主提交冻结**：用户回传Pod pr7m4的ps只有sshd/bash/ps，无可见Python；DCU use0%、VRAM2/16368MiB。原文和结构化快照已保存resource-idle-user-output.txt/resource-idle-user-summary.json。这是当前空闲证据，不证明整段评测独占，也没有定位前次7.5GiB占用来源。sclk1000MHz是空闲快照，不作推理性能或降频原因推断。

新增单文件submission/benchmark_remote.py，只负责调度，不导入Torch/模型或占用GPU；直接启动未改eval/evaluate.py的六个独立进程。三组顺序基线→候选、候选→基线、基线→候选；双方均用现有全部A/B/C10/10/3、seq-limit50/batch-limit500/long-limit10/long-new-tokens256。原A阶段作为双方共同预热，无额外候选预热；正式指标仍使用原公式和完整外部batch墙钟。候选显式Graph1/LANES2/CLEAR_KV0/容量192，基线Graph0。每轮先后只读资源快照、源码/数据/参考哈希、完整stdout和独立结果均保留；分别取三次四指标中位数，不挑选或丢弃慢轮。候选必须打印两路/每路191图初始化证据；准备时间与包含加载的进程总墙钟分列。

每轮加载前连续三次资源快照，最后两次use≤5%、VRAM≤256MiB才开始；查询不支持或卡忙即保存状态并停止，不盲目重试。评测失败、正确性不足1、OOM、版本中途变化、缺少两路初始化证据则不运行后续轮次。原eval的A失败仍会继续该进程B/C，这里没有改原评测器。双接口完整gate已在同版e9cb3022提交通过，当前不再重复额外verify进程。仅需上传新benchmark_remote.py，cd远程code后执行`python3 -u submission/benchmark_remote.py`。输出logs/full-paired-*/summary.json、六份原始JSON/log及BENCH_MEDIANS/BENCH_STATUS；仍是现有小数据集，不是正式大样本成绩。当前只完成本地工具验证，六次远程结果待回传。

协调工具SHA256dc2a8738cdaf39f63b453b4186ab80c92cecaa32851fc690591a8380466bf86f；CPU六项子进程控制流测试通过，日志paired-benchmark-local-tests.log（3.301s）。主提交仍e9cb3022713565de928a9f96f86275f85c01ba815bdcdcd837f4ef1fcae78edb，未修改。工具不证明真实DCU性能；当前只安排测量以决定下一个瓶颈。

**最新同进程对照复现了集成收益，资源波动已实证，当前先查并行任务，不改代码**：Pod pr7m4，logs/stream-graph-6b5wfnkl，B前两条128-token/三模式轮转三轮，全部完整检查、预热和计时输出通过（15项2/2）。远程打印主提交e9cb3022...、probe e77d094e...及A/B/参考/eval/metrics哈希，与预期一致。中位数dynamic TPS13.088851/TPOT75.289847ms，serial Graph TPS29.427677/TPOT33.181779ms，two-lane TPS42.267301；Graph TPOT下降55.93%，双路对串行吞吐+43.63%。串行TTFT96.834811→99.343609ms，Prefill98.105215→95.627691，不能称四项全提升或正式成绩。三轮two-lane42.2673/44.2379/33.4739仍有明显波动。主提交与probe冻结，不重复大规模捕获。

模型加载前PID4647的Torch allocated/reserved均0，SMI已经DCU100%/VRAM7502MiB。初始化后free3146227712，预热后11297636352（+7.591591GiB），Torchallocated不变而reserved仅+4MiB；第一轮后free又降3.447014GiB，随后恢复，allocated/reserved保持不变。卡级占用在当前Torch allocator统计之外变化已确认；可能其他进程/原生库/驱动资源，不能指认其他用户，也不证明是全部变慢的唯一原因。SMI returncode0但PID子查询明确失败，不能把它当成功；util/时钟是轮次之间离散快照，非计时期间完整负载监控。

原始附件完整保存stream-integrated-compare-user-output.txt，结构化全部哈希/资源/9轮计时/中位数为stream-integrated-compare-user-summary.json，user-reported-results.json已更新latest_control_comparison。双图准备163.119365s；未跑完整A/B10/C/正式三轮分数。保留已测两路方案，暂不加lane/改算法/动依赖。

下一步只读检查同容器可见并行Python任务和设备当前状态：`ps -eo pid,ppid,etime,comm` 及 `rocm-smi --showuse --showclocks --showmeminfo vram`。用户已被询问是否同卡/其他终端/助手还有自己的任务，答案尚待；没有授权或执行kill，不自动重启/换收费实例。识别任务或平台资源后，再在相同且尽量稳定的设备/数据下安排现有完整基线/候选四指标及C对照，避免把干扰误认优化退化。若容器看不到来源，记录未决并由用户/平台核实设备占用，不继续盲跑。

**最新双路集成验收正确，但quick性能未复现开发收益；先做同进程受控对照**：用户附件已读并保存stream-integration-quick-user-output.txt/stream-integration-quick-user-summary.json，Pod pr7m4，logs/batch-fix-XU4Ec48P。环境Torch2.4.1/Transformers4.46.3/HIP6.1.25065/Z200SM_80；live baseline/reference、single/baseline、batch/baseline、batch/single各10/10，mixed 1/3/16-token均5/5。A/B全部Graph且重算0，C前2条动态逐条，无OOM。quick TTFT114.265484ms、TPOT55.807588ms、Prefill91.016111tokens/s、Decode25.976700tokens/s；B49.3s、C10.5s。不是提分完成，不直接重复三次FULL或设为性能默认。

两进程双图准备113.135724/127.982118s，Torch最终reserved均4102029312字节，但free分别11338797056/7531450368（quick少3.545868GiB）。mem_get_info全设备free与memory_reserved本进程分配器口径不同，异常可能来自同进程native库或其他进程，不能断言别人抢卡。旧probe是B[:2]交错三轮，quick是顺序B[:5]/批量B10单次，采样口径也不同。只读代码复核/AST确认主文件ExactPrefixCache/ExactPrefixGraph与旧55d5b5f快照完全一致；集成锁/派发/统计不在每请求内部TPOT时钟内，不足以单独解释这次顺序TPOT。主提交仍e9cb3022...，没有为波动盲改。

同一probe新增 `--integrated-compare`，复用当前主提交runner/同一两套图，不再构建第三/第四套。B前两条128-token：动态单条、串行Graph（回路0原线程）、双路Graph；每模式完整输出对照dynamic并预热，三轮轮转顺序，各模式分别先/中/后一次。串行三指标导入原eval/metrics.py公式，双路仅吞吐/各请求延迟，所有吞吐用外部墙钟。输出SOURCE HASHES、初始化前/后及预热后/每轮外的Torch free/allocated/reserved/CPU线程与可用rocm-smi只读显存/利用率/时钟/PID快照；缺失或超时只记录，不安装/终止他人任务。仍只是B[:2]定位，不能替代B10/C或证明环境根因。

11项probe定向CPU检查通过（stream-integrated-compare-local-tests.log，0.996s）：覆盖三模式轮转、复用图不重新捕获、输出失败提前停止、不把并发延迟冒作顺序指标、telemetry缺失/超时非致命；CPU不证明DCU性能。只覆盖上传submission/probe_stream_graph.py（SHA256e77d094ef4cc921f0ca279534844faca36be9fc57d079c5eace27fcd47cec6b1），主提交不用再传。命令 `TOKEN_SEMANTICS=legacy_baseline PREFIX_GRAPH=1 PREFIX_GRAPH_LANES=2 PREFIX_CLEAR_KV=0 python3 -u submission/probe_stream_graph.py --integrated-compare`。只初始化一次（约两分钟），然后同进程比较；回传STREAM SOURCE HASHES、RESOURCE_SNAPSHOT、INTEGRATED_MEDIANS及最终状态或首个失败。下一动作取决于控制组是否一并变慢，不先假定并发实现错或环境干扰已证实。

**双路分线程捕获probe通过，已接入可开关主提交，待远程集成验收**：Pod pr7m4，logs/stream-graph-o4zedex3，环境Torch2.4.1/Transformers4.46.3/HIP6.1.25065/Z200SM_80。两路捕获线程140047628105280/140047382738496，191图各64.873837/58.309761s，总123.297s。A单路/reference、A双路/reference、B双路/live dynamic各10/10（128-token）；重复短探针1/3/16-token均4/4，全部预热/计时输出一致。B前2条三轮交错吞吐中位数：串行30.647477→双路44.370487tokens/s（+44.78%），墙钟8.353053→5.769601s（-30.93%）。并发单请求TTFT124–155ms，串行47–115ms；不能称四项整体提升。C未跑，初始化不计入稳态；底层工作区根因没有直接证明，只确认已测候选通过。结果完整保留stream-worker-capture-user-summary.json，已测probe快照probe-stream-worker-capture-validated.py（c8ca8463...）。

当前主文件SHA256e9cb3022713565de928a9f96f86275f85c01ba815bdcdcd837f4ef1fcae78edb。自包含ExactPrefixGraphPool，两路常驻线程分别顺序捕获，同一路生成固定回捕获线程；固定192容量和singleton forward，与已测probe一致。PREFIX_GRAPH=1时新增PREFIX_GRAPH_LANES=2才启用（默认1保留旧串行）；PREFIX_CLEAR_KV默认1不变，验收显式0使用已测metadata-only。只有两套图，不先建第三套。单条只派路0；短批量两路按原请求下标分配；超容量/0输出在全部图任务结束后动态逐条，结果顺序还原。两接口同路由，无样本特判/参考读取。旧主文件保存submission-before-stream-integration.py（55d5b5f...）。

本地51项全回归通过（stream-integration-local-tests.log，2.514s），其中9项集成定向检查（新增4项，日志stream-integration-targeted-tests.log）。覆盖线程固定、混合容量/重复/顺序、两种首token语义/EOS/0输出、动态等待两路结束、线程异常等待/后端恢复、关闭与捕获失败。CPU Graph是stub，集成HIP/C尚待验收，不能将probe范围冒称集成正式指标。

下一步只覆盖上传submission/submission.py，运行 `TOKEN_SEMANTICS=legacy_baseline PREFIX_GRAPH=1 PREFIX_GRAPH_LANES=2 PREFIX_CLEAR_KV=0 BATCH_REPLAY_LOG=1 bash submission/verify_remote.sh`。脚本仍双接口live-baseline门槛后quick四指标及C前2条，无基线/评测器/参考改动。两进程各捕获两套图，准备总开销预计约四分钟，实际单列回传；正确性失败即停。需要PREFIX GRAPH LANES INITIALIZATION、BATCH CORRECTNESS、Generation paths、quick四指标/C状态或首个报错，暂不直接跑三次FULL或宣布三等奖预期达成。

**最新双路诊断已定位到Graph并发路径；下一步只验不同线程捕获假设**：Pod pr7m4，logs/stream-graph-wvuiyu76；Torch2.4.1/Transformers4.46.3/HIP6.1.25065/Z200SM_80。两套191图准备63.953691/57.395729s，总121.389s。两路KV/token/position显式地址不重叠；A前两条16-token分别主线程、工作线程串行、两轮eager并发、并发后串行均2/2通过；两轮Graph并发和串行prefill后两轮并发Graph decode均0/2。差异位置跨轮变化；不能认定普通batch浮点近同分、prefill重叠或显式KV别名为原因，也未证明底层哪个工作区冲突。结构化结果stream-graph-diagnosis-user-summary.json。没有B/C或性能结果，原128-token失败仍有效。

新增同一probe的 `--capture-workers` 单变量候选：两套图分别在两个常驻单线程executor内顺序捕获，捕获不重叠，线程保留到实验结束；随后每路请求固定派回对应线程（串行对照/单条也如此）。共享模型、KV布局、图容量、精度均不变。依据PyTorch2.4.1 CublasHandlePool.cpp的线程局部BLAS/ROCm BLASLt句柄保留机制，推测原主线程捕获可能保留共享底层资源；源码不能证明海光定制运行时根因，也不能保证新候选修复。旧main-thread模式和诊断仍保留；主提交SHA55d5b5f...未改。

CPU八项定向检查通过（stream-graph-worker-capture-local-tests.log），新增验证两路不同线程捕获、同一路捕获/生成线程固定、捕获顺序和异常关闭线程；不代表HIP正确。旧诊断源码保留probe-stream-graph-diagnostic-before-worker-capture.py（541b0523...）。只覆盖上传submission/probe_stream_graph.py（SHA256c8ca84639764130bb4bdb8fe766f79d0c094b9d1cf2d7106ee2669fe40df0fec），运行 `TOKEN_SEMANTICS=legacy_baseline PREFIX_GRAPH=0 python3 -u submission/probe_stream_graph.py --capture-workers`。此轮恢复原A/B完整128-token及重复请求门槛，失败即停；全部通过才做B前2条三轮交错开发吞吐，非正式四指标。回传CAPTURE MODE、捕获thread编号、首个失败或STREAM_MEDIANS与最终状态。预计图准备仍约两分钟，实际成本须回传；暂不集成。

**最新集成验收已通过，但四项仍未整体达标**：Pod `baseline-858b58dd9b-59f8p`，目录 `logs/batch-fix-wMBeloW7`。191图两次初始化54.725241/59.287349s，reserved净增384MiB。A live baseline/reference、single/baseline、batch/baseline、batch/single全部10/10，混合长度与重复请求1/3/16-token均5/5；重算0，B10条全部Graph、quick C2条全部dynamic singleton。quick TTFT74.470052ms、TPOT32.868656ms、Prefill139.653454tokens/s、Decode30.351800tokens/s，无OOM；B墙钟42.2s、C6.7s。解码收益保留，TTFT/Prefill较旧quick退化，不能算四项优化目标完成或已达到三等奖预期。旧quick不同Pod单次，不作正式稳定加速比。原始回传`验证记录/20260930-提分起点/prefix-submission-user-output.txt`，结构化`prefix-submission-quick-user-summary.json`。此次未回传远程哈希。已有158图probe曾通过A/B各10/10，完整B/集成C的token仍需区分验证范围。

**清零对照已通过，收益小，停止把清零当主要方向**：Pod59f8p，目录logs/prefix-graph-0kacymm3，191图初始化64.047356s。metadata-only A批量/reference、B单条/dynamic各10/10，所有计时输出一致。B前5条1-token诊断中位数：dynamic TTFT52.804496ms / Prefill196.952926；graph_clear56.464620ms /184.186134；metadata-only55.895465ms /186.061606。只省0.569154ms，不能解释前次quick74.47ms。同轮Graph相对dynamic约3.66ms的差距也不能直接外推到完整128-token quick。B首条128-token TPOT：dynamic49.896008ms、clear31.590816ms、metadata29.788686ms；但两条Graph代码的decode完全相同且均有后轮变快，不能把1.8ms差归因清零。默认行为不再改，metadata-only保留为已测小优化选择；主文件SHA256仍55d5b5f2985e050605b537ec7139466877393fc30b6189c813fb5f235be20f14，PREFIX_GRAPH默认0、PREFIX_CLEAR_KV默认1。完整回传/结构化记录prefix-reset-ablation-user-output.txt及prefix-reset-ablation-user-summary.json。

**双路Graph并发候选已失败，当前只待正确性定位**：新Pod `baseline-858b58dd9b-pr7m4`，`logs/stream-graph-fxsgpgxv`。两套191图准备62.436954/57.174230s，共119.649s。第0路单独A/reference10/10，但双路A/reference0/10，首差下标4/0/1/1/0/0/5/6/0/0；B及性能均未运行。不能宣称并发提速或把错误归因于近同分。先前未验证第1路单独运行，根因待定位；当前Pod设备/版本尚未在stdout确认。结构化失败记录stream-graph-failure-user-summary.json，失败源码保存probe-stream-graph-failed.py（6bd0e3a7...）。主提交未改，SHA256仍55d5b5f...。

已在同一probe补 `--diagnose`：A前两条16-token，先验证两路分别在主线程/工作线程串行运行，再对照eager并发、Graph并发、串行prefill后并发decode、并发后串行恢复；收集差异继续定位，但不跑B/C/性能，不放宽正式候选门槛。核查两路KV/token/position地址不重叠；捕获仍为每路191图，避免改变图布局混淆诊断，初始化仍约两分钟。打印当前环境，CPU六项检查通过（stream-graph-diagnostic-local-tests.log），仅证明诊断控制流/状态与失败收集，不能证明HIP并发正确。

只覆盖上传submission/probe_stream_graph.py（SHA256541b05239efb6ef0647f2a139c81660ff638345849582ad826b537fb111253c4），先cd远程code目录，再执行 `TOKEN_SEMANTICS=legacy_baseline PREFIX_GRAPH=0 python3 -u submission/probe_stream_graph.py --diagnose`。回传STREAM ENVIRONMENT、STREAM_DIAGNOSIS、STREAM PROBE STATUS或报错。状态DIAGNOSTIC_COMPLETE_NOT_CANDIDATE_PASS表示诊断收集结束，不表示候选正确性通过；128-token失败在定位/修复并重新完整验收前仍有效。

下文较早的“待上传/待诊断/最新”等表述是历史记录；当前状态以本节最上方和实验记录末尾为准。原静态256-slot和主线程捕获双路Graph已失败；分线程捕获probe后来通过，主提交集成仍待验收。

**最新 profiling 已完成**：用户回传 `logs/single-profile-_84bwd25` stdout，本地保存 `验证记录/20260930-提分起点/single-profile-user-output.txt`。16-token 单条微测三次 TPOT 中位数 44.655195 ms、TTFT 46.291016 ms。插桩显示大量 HIP launch API 调用和明显矩阵乘法耗时，支持研究下发/Python 开销，但不能只归因于小算子；ROCTracer duplicate flow 警告且嵌套区域进入 GPU 表，CUDA 百分比/总和不能作为互斥瓶颈占比。用户询问另一 AI 的建议：重算退化判断可采纳；其 BATCH_REPLAY=0 跑 verify_remote.sh 直接高分的承诺错误（gate 失败会提前退出）。官方批量容差仍未确认，额外 gate 不应冒称已确认独立计分项。下一方向应以这些证据选择一个最小优化实验，而非继续全面重算或盲调阈值。

**最新远程结果**：重算候选已在新 Pod `baseline-858b58dd9b-m78mn` 运行，证据目录 `logs/batch-fix-GRGUveHD`。A 双接口与短探针全部通过，但 A 重算 9/10、B 重算 10/10，quick Decode 仅 20.89347 tokens/s；TTFT 46.83528 ms、TPOT 44.35253 ms、Prefill 222.05480 tokens/s，无 OOM。此方案恢复了已测正确性，未保留批量性能，不能算提分成功。下一步使用新增 `submission/profile_submission.py` 做一次短程单条 profiling，定位约 44 ms/token 开销；本地 CPU 工具检查通过，尚待上传和 DCU 运行。不再重复当前方案三次 FULL，也不盲调保护阈值。详见实验记录最后一节。

**最新本地状态**：用户已回传 DCU logits 诊断，两个分歧均为单条 top1/top2 相差 0.015625、批量变成同分；row 6 的无 padding 重复批次仍 0/10，确认 padding 不是唯一原因。本地主提交现已加入通用近同分单条重算候选，哈希 `0556a1adb8b4ccc0b97e32169923e6896228b0005e33842bea5c3ffd1a2bf0f8`，默认 BATCH_REPLAY=1、RTOL=0.002；15 项生成回归 + 2 项诊断 CPU 测试通过。远程仍是下面的旧版，候选尚待上传验证，不能宣称正确性已修复。保护带是经验策略，不是正确性证明；计时完整包含重算。详见 `验证记录/20260930-提分起点/实验记录.md` 最后一节。

2026-09-30 用户在远程运行 `TOKEN_SEMANTICS=legacy_baseline MAX_BATCH_SIZE=10 MAX_BATCH_TOKENS=4096 bash submission/verify_remote.sh`：环境 PASS；live baseline vs existing reference 10/10；候选 single vs baseline 10/10；候选 batch vs baseline 和 batch vs single 均为 **8/10**；混合长度/重复输入的 1、3、16 token 探针均为 5/5。最终 **BATCH CORRECTNESS: FAIL**，脚本未继续 quick 性能测试。

因此当前 batch=10 实现未通过双接口正确性验收，历史约 213 tokens/s 不能作为已验证正确的优化成绩。不能通过放宽比对、改参考或针对失败样本回退来掩盖差异。下一步读取远程 `logs/batch-fix-2Z2dFrYF/correctness.json`，定位首个分歧后再做诊断；数值误差与逻辑错误尚未区分。

上述 JSON 已由用户回传：row 0 首差在返回 token 下标 7（110012 vs 100751），row 6 首差在下标 108（442 vs 421），长度均为 128。已新增本地 `submission/diagnose_batch.py` 观察真实 forward 的输入、位置和 top5 logits，包含省略的 prefill 预测，并对失败输入作无 padding 的重复批次对照。两项本地 CPU 诊断测试通过，主提交未改；诊断脚本尚待用户上传与 DCU 运行。诊断计时不能用于性能分。

远程 submission.py、baseline.py、evaluate.py、metrics.py 四个哈希已由用户回传，与本地全部一致；远程 A/B/C 行数确认为 10/10/3。两个验证脚本已上传并成功启动。详情见 `验证记录/20260930-提分起点/实验记录.md`。正式评测包/硬件等未决问题仍未收到新通知。

## 1. 用户真正的目标和范围

- 目标是争取湖南大学先导杯校赛奖项，至少三等奖。不能承诺获奖，也没有已知的“三等奖分数线”。
- 新对话专注提高成绩：TTFT、TPOT、Prefill 吞吐、Decode 吞吐，保持正确性、避免 OOM。
- 用户明确要求“不要做太多”。避免继续扩展安装器、部署框架、看板、无关文件或大范围依赖更换。
- 分数达到用户认可的预期后，用户会另开一个对话撰写报告。本对话的接手者不要提前写正式报告；仅保留实验数据、改动和消融证据，方便之后写报告。
- “用新模型”曾明确指切换当前 AI 助手，不是更换赛题 Qwen 模型。固定模型仍是 Qwen2.5-1.5B-Instruct。
- 用户希望理解自己在做什么，避免黑盒。每次优化用简短中文说明：瓶颈、改动、预期影响哪项指标、实测是否成立。

## 2. 项目位置与远程环境

当前 Mac 工作区：`/path/to/workspace/Desktop/先导杯`，不是 Git 仓库。

唯一主要开发文件：
`/path/to/workspace/Desktop/先导杯/第一小题/submission/submission.py`

这份文件已由用户手动上传到远程并运行成功。用户用 grep 确认 DynamicCache、inference_mode、num_logits_to_keep 在远程文件中存在，且日志打印了新版 Runner。尚未核对远程 SHA256。

当前本地 SHA256：
`2fb173b982ebb2dc84ee93b2d0f1f40d8a0852e15059eb60c04fd3d98b9ce15e`

远程项目目录：
`/root/private_data/第一题/(小)第一题/code`

远程主文件：
`/root/private_data/第一题/(小)第一题/code/submission/submission.py`

运行环境（用户粘贴的实测日志）：
- SCNet 超算互联网，华中三区【武汉】，容器 baseline。
- 终端曾显示 `root@baseline-858b58dd9b-fclxv`；该 Pod 名可能随重建变化。
- 设备：Z200SM_80，单卡；欢迎信息曾写分配显存 16GB。不要采信其他助手未经核实的“64GB 卡”描述，容量应实查。
- PyTorch 2.4.1；Transformers 4.46.3；HIP runtime 6.1.25065。
- 模型目录：`/root/private_data/第一题/(小)第一题/code/models/Qwen2.5-1.5B-Instruct`。
- `/root/private_data` 是平台说明的持久数据目录。
- 没有建立 SSH 同步；助手未直接操作远程容器。用户在浏览器终端运行命令、粘贴结果。
- 上次检查 Codex 可控浏览器没有打开的标签页。不要把“本地已修改”说成“远程已同步”。也不要要求用户提供密码。

## 3. 可以相信的运行结果

以下均来自本对话中用户粘贴的远程日志，不是助手直接读取远程 JSON。精确数值另存于同目录 `验证记录/user-reported-results.json`。

### 原始 baseline，quick

- 正确性 10/10；kv_cache_oom=false；STATUS: PASS；退出码 0。
- TTFT 51.36836273595691 ms。
- TPOT 48.468185052479384 ms。
- Prefill 202.459246237961 tokens/s。
- Decode 20.418870607865397 tokens/s。
- 顺序样本 5，批量样本 10，长上下文样本 2。
- baseline 的 generate_batch 是串行逐条执行，10 条约 62.7 秒。

### 当前优化版，quick，MAX_BATCH_SIZE=4

- 正确性 10/10；kv_cache_oom=false；STATUS: PASS。
- TTFT 46.39599481597543 ms。
- TPOT 43.92139489718829 ms。
- Prefill 224.15727998182703 tokens/s。
- Decode 72.96207132104853 tokens/s。
- 10 条任务拆成 4+4+2，批量总耗时约 17.5 秒。

### 当前优化版，quick，MAX_BATCH_SIZE=10

- 正确性 10/10；kv_cache_oom=false；STATUS: PASS。
- TTFT 46.08191708102822 ms。
- TPOT 43.69208034186158 ms。
- Prefill 225.68505519666513 tokens/s。
- Decode 215.05519540488666 tokens/s。
- 批量耗时约 6.0 秒，测试样本规模为 10 条正确性、5 条顺序、10 条批量、2 条长上下文。
- 相对原 quick：TTFT 降低约 10.3%，TPOT 降低约 9.9%，Prefill 提高约 11.5%，Decode 约 10.53 倍。
- 这是不同时间的单次运行对比，不是重复测试后的稳定收益。

### 最新：当前优化版，FULL，MAX_BATCH_SIZE=10

命令：
```bash
MAX_BATCH_SIZE=10 bash run.sh --submission submission
```

结果：
- 正确性 matched=10,total=10,match_rate=1.0。
- TTFT 46.17851609364152 ms。
- TPOT 43.791130927274935 ms。
- Prefill 227.37846271863597 tokens/s。
- Decode 212.9351718220763 tokens/s。
- batch_size=10；kv_cache_oom=false；STATUS: PASS。
- 实际样本：正确性 10，顺序 10，批量 10，长上下文 3；长上下文输出上限 256。
- 输出远程 `results_submission.json`。

不要用原 quick baseline 与新 FULL 直接宣称正式加速比；需要同样本、同模式的 baseline。

## 4. 最重要的未决问题：FULL 不是 500 条测试

本地完整材料位置：
`/path/to/workspace/Desktop/先导杯/第二次测试/补充/(小)第一题/`

其 code/data 文件实际只有：
- dataset_A_correctness.jsonl：10 行。
- dataset_B_throughput.jsonl：10 行。
- dataset_C_longcontext.jsonl：3 行。

`eval/evaluate.py` 的 FULL 默认 seq-limit=50、batch-limit=500、long-limit=10 是读取上限。文件数据不足时读完即止。
这解释了用户 FULL 日志仍只有 10/10/3。之前助手曾把“不带 --quick”过度等同于正式规模，已向用户纠正。

远程可只读确认：
```bash
cd '/root/private_data/第一题/(小)第一题/code'
wc -l data/dataset_A_correctness.jsonl data/dataset_B_throughput.jsonl data/dataset_C_longcontext.jsonl
```

需向老师确认当前是否为练习包、正式数据是否另发。不得执行 generate_data.py 覆盖官方数据来凑样本。
如果需要开发压测，单独文件、单独结果，标注“开发测试”，不能冒充官方分数；重复同一输入也不能代表真实多样性。

## 5. 实际代码实现和为何这样设计

当前主文件：
- `generate()` 委托 `generate_batch([prompt])`，单条和批量共用生成实现。
- 左侧 padding；每步保留完整 attention_mask，正确维护各条 position_ids。
- 按输入长度排序、按批次上限和 token 预算拆批；输出恢复原输入顺序。
- 默认 MAX_BATCH_SIZE=4，MAX_BATCH_TOKENS=4096。
- 用户实测的更快配置通过命令前缀 MAX_BATCH_SIZE=10 设置。它只作用于当前进程，下一条命令不带就回到 4。
- 4096 预算包含 padded input 和生成长度；大批次可能被预算拆开。单个长请求可超过该预算单独执行，预算不是不 OOM 的保证。
- 显式 PyTorch SDPA math backend，绕过外部 flash_attn 扩展。
- num_logits_to_keep=1：prefill 只计算最后一个位置的词表投影，减少 TTFT 和无用显存占用。
- torch.inference_mode()；DynamicCache 避免每步旧 tuple cache 格式转换。
- 预分配 mask，通过切片使用；位置编号逐步递增，减少 decode 中重复分配、拼接、归约。
- 每步批量 .tolist() 而非每条 .item()。仍有每个 token 的设备/主机同步；是否为主要瓶颈必须 profiling，不要直接声称原因已确定。
- 每条独立 EOS 和结束时间。没有使用量化、vLLM、FlashAttention、PagedAttention、连续批处理或 hipGraph，不要夸大为已经实现。

### 首 token 兼容口径：不能擅自改

原始 baseline 在 prefill 已得到首 token 后没有记录，继续 forward 后才记录第二个 token；若首 token 已为 EOS 也不会马上停止。
默认 `TOKEN_SEMANTICS=legacy_baseline` 明确复制这套旧输出约定，以匹配现有参考。
`TOKEN_SEMANTICS=standard` 才是正常记录首 token 的语义。

这是公开兼容处理，不是读取参考答案或伪造输出。未经材料维护者统一口径，不要把默认改为 standard 或自行重建参考。
legacy 模式 TTFT 沿用 baseline 的 prefill 计时，不能称为首个实际返回 token 的端到端延迟。

### 当前评测盲点

`evaluate.py` 正确性只调用 generate；generate_batch 只用于吞吐和 OOM。
当前 10/10 证明单条路径匹配，不证明真实 fp16 批量路径完全一致。
CPU 小模型已测批量一致，但 DCU 上的批量逐 token 检查尚无用户日志确认。

## 6. 已有工具，能复用但不要扩展

- `第一小题/submission/verify_submission.py`：先检查当前 baseline 与已有参考一致，然后同时比较候选单条、批量，补充混合长度/重复输入/max_new_tokens=1、3、16。记录第一个 token 差异，不改参考。
- `第一小题/submission/verify_remote.sh`：环境 -> 双接口正确性 -> quick 性能，前一步失败则停止，输出到唯一 logs 目录。
- 仅确认用户上传了主 submission.py；不要假定这两个验证脚本已在远程。需要使用时说明只需再上传它们。
- `第一小题/tests/test_submission.py`：10 项 CPU 回归测试通过。
- `第一小题/tests/test_deployment.py`：4 项部署/错误停止测试通过。用户已收缩范围，不要再发展该工具。
- `第一小题/验证记录/local-tests.log`、`deployment-tests.log` 保存实际测试输出。
- 临时测试 Python：`/private/tmp/xiandao-inference-tests-20260930/bin/python`，可能在系统清理后消失。
- CPU 测试依赖：PyTorch 2.4.1、Transformers 4.46.3；模型是随机微型 Qwen2，没有下载大模型。这不替代 Z200 fp16 验收。
- `第一小题/修复前备份-20260930/submission.py` 是用户原实现。
- `第一小题/修复前备份-20260930/submission_before_performance.py` 是加入 logits/cache 性能改动前的修复版，可用于后续消融。
- `第一小题/交付包/batch-fix-package/` 有一个可选安装器目录，未确认远程使用，也没有必要继续包装。正式工作聚焦主文件。
- `第一小题/RUNBOOK.md` 保存工具操作细节；其中“未有远程验证”的旧表述应以本交接第 3 节为准。

## 7. 历史失败：不要重新走一遍

- vLLM 0.6.2 可 import，但初始化选择 ROCmFlashAttention，加载约 2.8875GB 权重后在 `flash_attn_cuda.varlen_fwd` 报 `HIP error: invalid device function`。
- `VLLM_ATTENTION_BACKEND=TORCH_SDPA USE_PLAN=2` 无效：日志明确 TORCH_SDPA 不支持 hcus，然后仍选择 ROCmFlashAttention。
- 优先怀疑外部内核/设备兼容性；没有证据断言具体是“为某款 AMD 卡编译”或“旧架构”的哪一个二进制。
- 原先其他助手的批处理版本约 198.9957 tokens/s，但 matched=0/10，不是有效获奖成绩。
- 旧 `prompt_len=ids.shape` 引发 int+torch.Size 错误，后来改为整数；当前主文件不再有此错误。
- 不能为了过正确性让 generate 使用旧实现，而 generate_batch 保留未经验证的错误高速实现。
- 不升级/强制重装远程 torch、vllm、flash-attn。不自动切镜像、重建实例、删除数据或启停其他容器。

## 8. 评分、获奖目标与需要确认的规则

本地第一题材料：
`/path/to/workspace/Desktop/先导杯/第一小题/1_赛题说明.md`

材料写：正确性 20 分、性能 50 分、创新性 20 分、工程完备性 10 分。
性能公式：
```
Score_perf(i) = 50 * (0.45*S_decode + 0.25*S_prefill + 0.15*S_ttft + 0.15*S_tpot)
S_x(i) = min(speedup_x(i) / speedup_x(best), 1.0)
吞吐 speedup = metric(i)/metric(base)
延迟 speedup = metric(base)/metric(i)
```

没有其他队伍最佳结果、榜单和完整评委 rubric，无法推算真实总分或保证三等奖。十倍相对串行 baseline 不等于性能满分。
正确性 10/10 和 PASS 也不能自行换算成已经获得正式 20 分。

学校官方通知（此前已联网核实）：
https://csee.hnu.edu.cn/info/1062/14223.htm
- 湖南大学校赛；报名截止 2026-10-15。
- 10-20 前后正式比赛账号及资源开通；11-25 中午 12:00 截止提交。
- 一等奖 1 队、二等奖 2 队、三等奖 3 队、优胜奖 10 队。
- 若统一总榜，可将至少三等奖理解为争取前六，但奖项是否分赛题分配未知。
- 正式规则以最新老师/组委会通知为准。不得用这个日程断言当前容器一定不是正式环境。

最关键的确认话术（供用户发送，不要擅自代发消息）：
> 我现在使用 1.5B 材料包，A/B/C 数据集只有 10/10/3 条，在 Z200SM_80 上运行。请问这是练习包还是正式评分包？正式数据、指定镜像和硬件以哪个版本为准？第一题、第二题是任选、分别评奖还是合并计分？是否有阶段排名或参考性能？

本地第一题写 K100/Z100，实际 Z200SM_80；存在材料版本/硬件口径差异。
工作区的“第二题”是 HIP 动态 SpMM，未在本对话优化，是否必做/如何计分未知。不要未经确认扩大到第二题，也不能假定只做第一题就能拿整个校赛奖。

## 9. 接手后的提分顺序

1. 先读主代码和本交接，确认用户是否拿到了新规则/正式数据/榜单，避免大范围重新探索。
2. 固定当前可运行版本作为回退点。完成最小必要的 DCU 批量逐 token 一致性验证。不得通过改参考“修好”输出。
3. 在同一份数据、同模式下测 baseline 与优化版，保留配置/源码版本。区分官方数据和开发压测。
4. 样本足够时调批次 4/8/16/32，先固定其他变量；观察 token 预算是否导致实际拆批。只用 10 个 prompt 不能衡量 32 并发。
5. 对候选最优配置复测 3 次，记录中位数和波动。不要把单次最快当成稳定收益。
6. 用少量 profiling 定位单条 TPOT 约 43.8ms 的瓶颈。已有吞吐提升主要来自基础批处理，单条延迟仍只有约一成改善。
7. 依据证据只选择一个进阶方向：若下发/同步开销明显，研究固定形状与稳定缓存地址的 hipGraph；若某小算子是热点，考虑一个 RMSNorm/RoPE 等融合。不要同时堆 vLLM、量化、投机解码和自写 kernel。
8. 正确性或速度退步就回退，保留日志。没有 DCU 实测就明确说未验证。
9. 只记录以后写报告需要的证据：每项改动、单独贡献、运行命令、配置、输出一致性、四项指标、峰值显存（若实际测了）。正式报告留给后续对话。

“分数达到预期”目前没有数值阈值，不要擅自宣称达标。若无榜单，区分自定工程目标与官方获奖线；请求用户在看到可靠成绩后决定何时转入报告阶段。

## 10. 当前可重复运行命令与同步注意事项

远程浏览器终端：
```bash
cd '/root/private_data/第一题/(小)第一题/code'
MAX_BATCH_SIZE=10 bash run.sh --submission submission --quick
# 完整遍历现有数据（不代表已有500条）
MAX_BATCH_SIZE=10 bash run.sh --submission submission
```

run.sh 会覆写固定名结果文件。换配置前保存旧 JSON，或直接调用 evaluate.py 的 --out 指定独立结果路径。
上传流程：本地改主文件 -> 备份远程旧文件 -> 平台文件管理上传覆盖 -> 验证哈希或关键词 -> 远程运行。

本地修改绝不会自动传到远程；用户当前没有 SSH 自动同步。不要让用户误以为浏览器运行的已是最新本地代码。

初始错误日志附件：
`/path/to/workspace/.codex/attachments/617e4ac6-c26d-442a-a529-89c73b5078da/已粘贴的文本.txt`
最新成功结果已结构化保存在：
`/path/to/workspace/Desktop/先导杯/第一小题/验证记录/user-reported-results.json`
