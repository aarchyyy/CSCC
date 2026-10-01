# 第一小题已验027交付包

**第一题 report.md 已完成，本包包含代码、评测入口、技术报告和既有结果。** 报告覆盖方法、三轮实验、五项消融、复杂度、启动代价与复现，并通过数值和实现独立核查。比赛综合评分，第二题仍需跑通原基线，整个比赛交付尚未完成。

本包 submission.py 与已验、冻结的两路版本逐字节相同，SHA256 为 `027d859684cdba2de8f8987db06493953cae4fc1391c66162eb44879d0788369`。三路实验收益为负，未接入。旧 batch-fix-package 中的 `2fb173b9` 是历史修复代码，不能替代本包。

## 文件及现有证据

- submission.py：自包含的运行代码；不依赖 probe 或 verify 脚本。
- report.md：基于已有证据的第一题技术报告，没有新增DCU运行。工作源码目录与原第一小题目录中的报告副本内容一致；包内此文件与evidence一起交付。
- run.sh：调用比赛提供的原 evaluate.py，正确定位 code 根目录。默认依次跑 baseline 和本包候选，分为两个独立进程；不修改统计公式。
- results_baseline.json：历史基线三轮中的第1轮结果对象，由用户回传的完整输出解析得到，不是本次新运行。
- results_submission.json：冻结027默认入口三轮中的第1轮结果对象，与回传原 summary 的 result 字段相同。它是单轮结果，不是中位数。
- evidence/：保存两组各三轮结果、来源记录、027默认入口完整回传汇总、历史基线解析汇总及四项中位数，另附报告所用五项消融摘要、计时确认和环境摘录。固定名称使用第1轮是按时间顺序归档，没有挑选最快轮。历史摘要保留当时状态；当前版本取舍以冻结027与report.md为准。
- SHA256.json：本包文件校验清单。

基线来自 `logs/full-paired-tb_r3k46` 的 baseline 三轮；027来自 `logs/default-full-a8kx1lz9` 的默认入口三轮。两组不是同一次新配对，不把其差值称为本次重新测得的加速比。保留结果对象中的真实 remote team/model 路径，不将路径改成本地或伪造一次新执行。基线来源是用户粘贴stdout的解析对象；027来源是用户粘贴的原summary，均非本机直接从DCU下载的文件。

027三轮中位数为 TTFT 45.047026500ms、TPOT 31.891063586ms、Prefill 233.089746778tokens/s、Decode 47.492993539tokens/s。实际随包数据 A/B/C=10/10/3；不宣称未提供的更大数据集成绩、全场排名或获奖保证。

正确性证据包括此前集成版本的单条/批量/mixed严格对照及027的默认入口三轮；原evaluate三轮每轮A10/10、C无OOM。原evaluate没有逐token检查本轮B批量或C，不能扩大其PASS范围。详细门槛和版本关联见项目已有验证记录。

## 运行入口

把本目录放到比赛提供的 `code/submission/`，其中 eval、baseline、data、models、check_env.py 沿用比赛账号中的现有文件。若保留在其他位置，使用 `--code-root` 指定现有code目录。模型默认从code/models/Qwen2.5-1.5B-Instruct读取，也可用 `--model` 指定已有本地1.5B模型目录。无需打包模型，也不安装或升级平台依赖。

```bash
bash submission/run.sh
# 只评测候选：
bash submission/run.sh --submission submission
# 包在其他位置时（路径以实际存放处为准）：
bash /path/to/submission/run.sh --code-root '/root/private_data/第一题/(小)第一题/code'
```

一次调用产生一轮结果，默认完整参数；`--quick` 是教程快速模式，输出文件带_quick，不能替代完整性能结果。评测采用原脚本统计，初始化/图捕获不人为加入四项指标。旧交互终端的11项优化变量会在本脚本进程内清除，以使用已验默认配置，父终端不变。

脚本先检查官方文件，缺少数据或参考答案即停止，不生成或覆盖。所有新结果与日志保存在新建的 `code/logs/delivery-027-*`，不会覆盖本包已有证据；source_sha256.json记录实际评测器、基线、数据、参考及模型config的校验值，可与SOURCE_RECORDS和已有记录核对。已有三轮验收已完成，此次整理包不要求重复占用DCU。需要复测时按FAQ保留三次独立进程结果并另算中位数。

## 提交前仍需完成

1. 如之后重新测量，替换时同步报告、三轮记录、来源与校验清单，不混用最快值。
2. 按老师要求补第二题基线交付；整个比赛的交付状态仍未完成。

报告及包内文件校验已完成，状态为FIRST_TASK_REPORT_COMPLETE_EXISTING_EVIDENCE。本次整理未改冻结推理代码，未运行DCU，也未提交或发布任何比赛材料。新入口仅进行本地路径、参数、失败停止及语法验证，不称已经在比赛账号实际运行过。
