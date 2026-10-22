# DCU 批处理修复与验证

## deepseek 2026-10-22：新口径复核（优先于下文历史）

- 验证对象：RoPE standard 候选（`adapted`，native 2b5836 / support 418323），新 eval e9c68a17 + schema2 参考 56a0a5c9。
- 结果：44 项门禁全过；3 轮 10/10、无 OOM；中位 40.917 / 29.431 / 256.615 / 49.442。
- 最终包已更新为 `P1_20261022`：standard `2b5836/418323`；`report.md` 版本已修正，旧 legacy 证据移入 `evidence/historical-legacy/`；旧包归档。
- 证据目录：`problem-1/experiments/new-standard-verify-20261022/`。

## 2026-10-22：优化极限与第三方方案实机探索完成（优先于下文历史）

已在真实海光 DCU Z200SM_80 (GCN5 / gfx906) 环境完成对第三方优化技术（Fused RMSNorm、Prompt Lookup Decoding、PagedAttention、FlashAttention、Gate-Up Concat）的实机适配与极限验证。自研 Fused RMSNorm 取得单核 4.10x 提速（节省 6.45 ms/token），但因 Prompt 6 第 108 步两近同分 Token 仅差 0.015625（严格等于 1 个 FP16 ULP）而在大模型累积规约下触发 1-ULP 偏折（9/10 通过）。根据大赛“逐 Token 严格一致一票否决”原则，恪守工程纪律，生产代码维持 RoPE 冻结状态（入口 69218711，Decode 50.34 tokens/s，10/10 绝对正确，0 OOM）。完整极限推导与消融见 [OPTIMIZATION_CEILING_ANALYSIS.md](OPTIMIZATION_CEILING_ANALYSIS.md) 与 [study/优化极限与深度探索.md](study/优化极限与深度探索.md)。

## 2026-10-11 当前状态（优先于下文历史）

RoPE七文件版本已接入并冻结，入口69218711，完整输出门槛、三轮原评测及新账号正式目录接入验收全部通过。当前运行 `bash submission/run.sh --submission submission`；复制完整生产目录，旧027私有probe/verify与报告在完整回滚备份中，不用于新wrapper。公开10/10/3、提供脚本统计和比赛账号配置已确认，综合评分；第二题新账号18/18基线已10月8日通过。优化收尾，正式报告后续另开对话更新。下文旧“当前027/未测/待确认”均属历史，详见[最新实验](../../第一小题/实验/20261011-final-validation/README.md)及active-version.json。


## 2026-10-01：第一题 report.md 完成；交付证据与清单已同步

用户在本对话明确要求完成report.md。已完成[包内技术报告](交付包/verified-027d8596/submission/report.md)，工作副本为[submission/report.md](submission/report.md)，两者内容相同；原第一小题/submission/report.md也同步了同一内容。报告包含方法、三轮结果及波动、五项消融、正确性范围、复杂度、初始化/显存成本、引用和复现，数值及技术说明已独立复核。默认成绩采用027三轮中位数，不混入消融最快值；历史基线与027发生在不同时间，已明确来源限制。

最新包新增报告所用消融/计时/环境证据，README、SOURCE_RECORDS与SHA256清单已同步，状态FIRST_TASK_REPORT_COMPLETE_EXISTING_EVIDENCE。冻结推理代码仍为027d8596，未改计算、未新增DCU执行、未提交或发布比赛材料。新run.sh仍只有本地包装控制流验证。第二题原基线及综合比赛交付仍未完成。下文“报告待完成”均为历史状态，以本节为准。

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


> 状态更新（2026-09-30）：用户已上传主文件，远程 quick（batch=4、10）及 FULL 均 PASS。FULL 实际只有 A/B/C=10/10/3 条；DCU 批量输出一致性尚待验证。最新实测和提分计划以 [HANDOFF.md](HANDOFF.md) 为准；本文件后文的历史未验证描述不再代表最新整体状态。

## 当前重点：只优化四项性能指标

用户最新要求收缩为 TTFT、TPOT、Prefill 吞吐和 Decode 吞吐。主要交付是 `submission/submission.py`，不要求使用部署工具。

- `num_logits_to_keep=1`：prefill 只对最后一个位置做词表投影，减少 TTFT、提高 Prefill 吞吐。
- `torch.inference_mode()`、DynamicCache：减少推理中的额外管理和逐步缓存格式转换，目标是降低 TPOT。
- 预分配 attention mask、递增位置编号：减少 decode 每步分配、拼接和归约。
- 受控批处理：提高 Decode 吞吐；批次上限仍可用 MAX_BATCH_SIZE 调整。

以上是优化机制，不是已测得的 DCU 加速结果。新增性能改动后 10 项本地输出回归测试通过。

## 本次修改范围

只修改 `第一小题/submission/submission.py`，新增两个验证脚本、CPU 测试及本说明。
`第二次测试/` 中的原始材料、baseline、评测脚本、数据和参考文件未修改。
原提交保存在 `修复前备份-20260930/submission.py`。

已发现实际本地版本的 `prompt_len` 原本就是 `ids.shape[1]`；日志中的旧版本错误不代表该本地副本仍有相同错误。新实现保证返回 Python int。

## 实现

- 单条 generate 委托给 generate_batch，使用同一计算路径。
- 每次 decode 都传完整 attention_mask，并用各条有效长度生成 position_ids。
- 默认 MAX_BATCH_SIZE=4、MAX_BATCH_TOKENS=4096；按长度分组，完成后恢复输入顺序。
- 4096 是批次的 padded input + 生成 token 预算；单条超长请求仍允许独立执行，不保证不 OOM。math attention 对长输入仍可能有较大临时显存开销。
- 每步一次批量 .tolist()，减少逐条 .item() 的主机同步；每条独立记录 EOS 和结束时间。
- 强制 PyTorch SDPA math 路径，不加载 vLLM 或 flash_attn 扩展。这绕过当前失败路径，没有修复其二进制兼容性。
- 不量化、不修改模型权重、不安装远程依赖、不更换比赛模型。

## 首 token 与正确性口径

原 baseline 的 prefill 得到第一个 token 后，没有记录，而是继续 forward 后记录第二个 token；首 token 为 EOS 时也继续计算。
默认 TOKEN_SEMANTICS=legacy_baseline 明确兼容这一行为，包括 EOS 特例；它不是标准生成语义。
TOKEN_SEMANTICS=standard 正确记录首 token 并立即判断 EOS。只有维护者确认并统一参考口径后才用标准模式进行比赛评测。
两个模式中的单条/批量接口都共用一套实现；没有按评测阶段切换结果，也不会读取参考来生成答案。
legacy 模式的 TTFT 仍按旧 baseline 的 prefill 时间计量，不能称为第一个实际返回 token 的端到端延迟。

## 远程部署（手动上传，不覆盖整套原始材料）

在远程原来的 code/ 下先备份现有 submission 目录，例如：

```bash
cd '/root/private_data/第一题/(小)第一题/code'
backup_dir="$(mktemp -d ./submission-backup-XXXXXXXX)"
cp -a submission "$backup_dir/"
```

然后上传本地 `第一小题/submission/` 中以下三个文件到远程 `code/submission/`：

- submission.py
- verify_submission.py
- verify_remote.sh

不需要上传本地备份目录、测试缓存或重新上传模型。

执行：

```bash
cd '/root/private_data/第一题/(小)第一题/code'
bash submission/verify_remote.sh
echo $?
```

脚本先检查环境，再校验已有参考与当前 baseline、提交的单条和批量输出。它还测试混合长度、重复输入和 max_new_tokens=1/3/16。
任一检查失败即返回非零；只有全部通过才运行 quick 性能评测。
不改写 data/dataset_A_reference.json。参考缺失或不匹配时停止并调查，不能为通过评测而重新生成。
报告保存到新建的 `code/logs/batch-fix-XXXXXXXX/`，含环境、源码/参考 SHA256、首个 token 差异、quick 结果；不会覆盖原结果。

## 失败分支

- 类型/接口错误：看 correctness.json 和 traceback，先修字段再重跑。
- 当前 baseline 与已有参考不一致：核对模型、源码、环境、参考来源；保留旧参考，不静默重建。
- 单条通过、批量不一致：报告会标记首个不同 token。可用 `MAX_BATCH_SIZE=1 bash submission/verify_remote.sh` 隔离批处理数值差异；该配置通过也不能宣称有批处理加速。检查后端/精度/位置，再恢复更大的批次并重新验证。
- OOM：先减少 MAX_BATCH_SIZE 和 MAX_BATCH_TOKENS；单条长输入仍 OOM 需单独处理。不要跳过样本或吞掉错误。
- 修复版显式使用 DynamicCache，不再逐步转换 tuple cache；原 baseline 仍可能打印弃用警告，此次不更换依赖版本。

## 完整评测

quick 通过后，使用相同的批次和语义设置做完整评测；不得以旧 quick 结果计算正式加速比。
默认环境配置下可执行：

```bash
bash run.sh --submission submission
```

该原始脚本会写 results_submission.json；先保存上一轮结果。若测试时改变了 MAX_BATCH_SIZE/MAX_BATCH_TOKENS，完整评测也必须带相同设置。
正式模式会把最多 500 条交给批量接口，新实现会在内部拆批。速度需要实测，不保证旧日志的 9.75 倍仍成立。

## 本地验证

临时隔离环境 `/private/tmp/xiandao-inference-tests-20260930`：Python 3.12.14、CPU PyTorch 2.4.1、Transformers 4.46.3。
没有更改现有 Python 环境或远程依赖。未下载模型；使用随机初始化的微型 Qwen2 测试模型。

```bash
HF_HOME=/private/tmp/xiandao-hf-cache /private/tmp/xiandao-inference-tests-20260930/bin/python 第一小题/tests/test_submission.py
```

10 项测试通过，包括真实 Qwen2 的缓存批量输出对照无缓存逐条重算、标准模式对照 Transformers generate、首 EOS、不同结束长度、顺序恢复、501 条拆批、token 预算、旧 torch.Size 错误捕获和首差异报告。
日志见 `验证记录/local-tests.log`。其中 `batch: 0/1 exact matches` 是故意注入错误的检测器测试，不是候选模型正确性失败。
这不是 Z200SM_80 上真实 1.5B fp16 验收，仍须远程运行上述检查。
