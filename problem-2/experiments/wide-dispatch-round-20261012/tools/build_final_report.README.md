# 最终技术报告生成器

`build_final_report.py`只读本地证据，不执行SSH、build、GPU或改算子，不修改旧candidate-package、旧报告或ZIP。此工具的源码准备和语法检查不产生PDF。真实最终文件到齐后，生成器重新调用现有`analyze_qualification.audit(..., True)`及`analyze_auxiliary.analyze(..., synthetic=False)`核对完整原始日志，并要求结果与提供JSON逐字段相同。

最终输入默认是本轮`reviews/final-paired-independent.json`、`reviews/final-auxiliary-independent.json`及`reviews/final-delivery-decision.json`。主面板必须是`panels[0]`的`final_acceptance`（冻结6对×200、public6+holdout20、12个进程、312条timing rows），不得替换为screen或synthetic。主GM、去除精确N40文件名的敏感性GM、holdout GM均从真实JSON重算并比较freeze门槛。

## CLI

从CSCC工作区根目录运行只读输入核验：

```bash
python3 problem-2/experiments/wide-dispatch-round-20261012/tools/build_final_report.py --validate-only
```

所有真实门禁及交付决定完成后，先完成PDF skill规定的artifact operation marker，随后才能执行authoring；root负责在本轮第一次实际authoring命令前成功标记exactly once，生成器不重复标记。

```bash
python3 problem-2/experiments/wide-dispatch-round-20261012/tools/build_final_report.py
```

明确参数：`--paired`、`--auxiliary`、`--decision`、`--isa`、`--package-dir`、`--pdf-output`、`--qa-dir`、`--font-regular`、`--font-bold`；`--validate-only`只核验，不生成报告。默认中文字体为macOS STHeiti Light/Medium TTC；authoring需要reportlab和PyMuPDF。逐页PNG优先由已存在的`pdftoppm`渲染，缺失时使用PyMuPDF并在QA记录渲染器。

默认产物为新`artifacts/final-package/report.md`、`report.pdf`，新`artifacts/output/pdf/problem2-final-report.pdf`和新`artifacts/qa/final-report/`。final-package必须已存在，且包内`测试代码/solution_template.hip`必须是冻结d429完整SHA。旧产物存在就拒绝覆盖；需要布局迭代时使用新的final-package/PDF/QA路径，或由root有意识地处理本次新生成的文件。16页设计（holdout20与全26例回退表各分两页）；意外换页、超过20页、替换字形、越界文本或未逐页渲染均拒绝发布。

QA `review.json`会写`visual_review=pending_manual_page_by_page_inspection`，这不是视觉通过声明。root必须逐页打开最新PNG，检查中文、表格、图例、页码、无裁切/重叠，再完成视觉通过审查。报告内数值来自输入JSON；不预测hidden评分、排名或获奖。

## Root交付决定JSON契约

这个契约是报告的输入门禁，不是自动晋级器。root必须在真实独立审计后填写，不可将本说明当作已通过证据，也不可用占位符写入正式decision。已有原始日志必须保持原样。

顶层必须包含：

- `schema`: `problem2_final_delivery_decision_v1`。
- `allow_delivery=true`、`qualified=true`、`synthetic=false`、`decision="PROMOTE_D429"`。
- `created_utc`: 带显式时区的ISO 8601时间。
- `candidate_source_sha256`: `d429c2634b07251ef19c70bd63a21531747ac7d10024f625937c112065b77acc`。
- `control_source_sha256`: `55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0`。
- `freeze_sha256`: `由当前R2 acceptance-freeze.json真实字节计算，必须与decision及全部审计一致`。
- `paired_review_sha256`和`auxiliary_review_sha256`: 两份本次真实独立review JSON文件的完整SHA256。
- `environment`、`gates`和`regression_review`: 见下文。

`environment`必须包含真实`instance_id`、`pod`、`card`、`arch`、整数`wavefront_size`和`compute_units`、`dtk`、`hip_library`，以及`same_instance_verified=true`。`arch`应为本轮已审计`gfx906`、wavefront_size=64。`instance_id`用root跨命令核对的稳定实例标识；所有gate的instance_id必须一致。`evidence`是非空数组，每项`{"path": 实际本地证据路径, "sha256": 完整SHA256}`。root应把allocation前/配对后/辅助后实际Pod、卡、arch、CU、DTK、driver/HIP库身份的跨命令核对保存在这些证据中；生成器核对文件hash，不冒称自己重新做了远程环境检查。

`gates`必须恰好有下列9项，每项包含`status`、`evidence_kind="saved_runner_logs"`、`instance_id`、`log`、`log_sha256`、整数`outer_exit_code`、`counts`。每个log旁必须保留真实`exit-code.txt`，文件值须与outer_exit_code一致；禁止synthetic标记。以下数值是本轮协议要求，root需在真实日志库存通过后填入，生成器会核对：

- `runtime`: status=PASS，exit=0，counts={}；日志包含一次RUNTIME_GATE_PASS、HIP_ALLOCATION_FREE_PASS及接受Pod。
- `official_control`与`official_candidate`: status=PASS，exit=0，counts={correctness_pass:18, benchmarks:6}；原P2_META必须绑定相应553/d429，18条正确性、6条性能、ALL PUBLIC TESTS PASSED及P2_EXIT 0齐备。
- `suite_control`与`suite_candidate`: status=PASS，exit=0，counts={static_cases:111, dynamic_frames:56, offset_cases:90, stream_families:4}；额外包含`source_sha256`为对应553/d429；核对VALIDATION_PASS、90项offset、4组delayed/two-stream及设备名。source_sha256是root对保存构建命令/源码/receipt的独立身份审计结论。
- `numeric_positive`: status=PASS，exit=0，counts={calls:22, passed:22}；22条唯一name+order、finite/guards/pass及EXTRA_PASS。
- `numeric_negative`: status=EXPECTED_FAIL_PASS，exit=1，counts={calls:22, expected_failures:6, passed:16}；恰好fp64_loss_2p100、fp64_loss_tail_4097、large_exact_double_product各正反序失败，finite/guards仍通过；保留FP64_SPLIT_STRESS_FAIL和实际失败退出。
- `boundary`: status=PASS，exit=0，counts={calls:24, passed:24}；24条唯一name+order、finite/guards/pass、冻结d429 receipt及EXTRA_PASS。
- `archive_rebuild`: status=PASS，exit=0，counts={correctness_pass:18, benchmarks:6}；额外包含`source_sha256` = d429、`fresh_extraction=true`、`independent_review_pass=true`及非空`evidence`数组。`log`是本次新解压包编译/运行的真实主日志，`evidence`包含独立完整18正确性+6性能审查、build receipt和fresh-extraction核验JSON的path/sha256。不能用此前仅编译未运行的candidate archive回执代替。

`regression_review`必须包含`accepted=true`、`all_cases_and_pairs_reviewed=true`、非空`justification`（最多400字符，建议200以内；写入报告回退审查页，逐case完整理由留在JSON）和`case_reviews`数组。每项包含`scope`、`case`、`disposition`、非空`rationale`。scope取`event`、`cold_first_call_wall`、`steady_serial_wall`、`dynamic_first_after_update_wall`；case使用JSON精确文件名/帧名。任一pair变慢的case必须有一条审查；包括小于10%的delay，不能只列最差项。disposition可为`accepted_with_rationale`或`measurement_variation`；若不能接受则顶层不能允许交付。数组不得重复scope+case。

报告把actual matched ELF与freeze及旧ISA提取receipt逐字节核对后，才复用其gfx906资源/指令证据；不是把其他build或standalone probe冒充本次计时对象。辅助ELF仍按独立build/measure receipt绑定，并如实保留其scope与parser缺口。

## 本次准备状态

此生成器新增后只做本地`compile(source, filename, "exec")`语法检查；未调用authoring、未产生PDF、未修改现有报告/ZIP/candidate-package。最终review和decision尚未全部到齐时，生成器应以`FINAL_REPORT_REFUSED`退出，不写任何final报告。


## 本轮源码与研究数据边界

`EXPECTED_SOURCES`只接受 d429/553；`SOURCES`和`FREEZE_SHA`在读取真实R2冻结文件、核对源码/协议/fixture库存后才绑定，不复用R1 freeze。最终raw库存必须是6对×200、public6+fresh holdout20、12个进程、312条timing/postcheck；两对screen及暴露tuning22不能替代。全部原始日志由严格parser重新审计。

旧421的真实拒绝记录和历史screen只用于失败方案页，单独从父轮读入并在报告inputs里绑定SHA，不把它们计入本轮最终GM。新源码中的kernel与guard保持相同，host把aligned 256<N<512恢复控制dual4；whole-wave只用于aligned 128≤N≤256或N≥512。

`reviews/study/模拟答辩.md`、`学习路径.md`和`给老师的进展.md`当前是明确标注的筛选阶段草稿。完整真实final及fresh archive gate完成后先运行以下本地文档更新器；它重新调用同一证据门禁，只更新这些草稿为实测final，不运行PDF或远程操作：

```bash
python3 problem-2/experiments/wide-dispatch-round-20261012/tools/finalize_study.py --finalize
```

随后把更新后的study三份复制进新的final-package/study，运行report `--validate-only`，再由root依PDF skill完成唯一marker、实际authoring与全页视觉QA。不能跳过archive实际运行门禁来先生成“最终通过”文案。


## N40归因边界

最终冻结主指标完整六例必须原样报告；本轮N40源码路径未改，六对表观速度比1.013..1.931且明显时序波动。因此报告首页、公开性能页与study finalizer均优先解释预声明的去N40五例敏感性GM（真实1.237528820×，每pair1.235040..1.240107），约23.75%吞吐提升或19.19%等效延迟下降；完整六例1.295398492×不能宣传成确定29.5%内核优化。两种百分比按`x-1`与`1-1/x`分别计算；新holdout20 GM不代表hidden权重。
