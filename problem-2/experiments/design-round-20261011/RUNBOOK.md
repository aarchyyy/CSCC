# 2026-10-11 设计升级交接

## 冻结边界

正式源仍为55363c42…，旧Oct5 final ZIP保持d734c781…。组合421258f8…已作为候选冻结，未promote；禁止根据新holdout调source/guard。`acceptance-freeze.json` SHA为cd31af0aac12907e0a4dbed5eb3bb65a6a56d08f85eee2d717ac01f631d21948，绑定source、wrapper、实际flags/规范化flags、matched CMake、6对×200和case panels。

新账号 scnet-new/scnuz0kitg，namespace account-1501687613687808-95ca83b5；只用 problem-2/tools/new-account/*。不得回到旧共享账号。运行器现选cgrp-rd5juhy3-/container-0。20261011T145403Z最终qualification未执行：exit69、No Running Pod；随后同namespace只读查询No resources。随后恢复到jbs7b Pod，真实卡Z100SM（此前成功卡Z200SM_80），hipMalloc128 SIGSEGV(-11)、原正式控制exit139、尚未进入kernel。诊断outer exit0仅capture，不能当runtimePASS。继续冻结候选，不新建收费实例。

2026-10-12 再次实际检查同一个 jbs7b Pod：日志 `20261011T163930Z-87541ac6-runtime-gate`（UTC目录时间），hipInit/setDevice返回0，分配子进程退出-11，门禁退出1；没有运行kernel或性能。当前失败及正式/候选/freeze/两份归档未变的哈希核对见 `reviews/runtime-retry-20261012.json`。

用户随后重启容器，本次确实换为 bpccv Pod；`20261011T170446Z-9a8d8c5b-runtime-gate` 仍为分配子进程-11、外层1。只读设备核对为Z100SM/DTK25.04，`libamdhip64.so`解析为`libgalaxyhip.so.5.2.25085.1211-205b0686`，见 `20261011T170629Z-b7481267-post-restart-environment`。此轮没有重跑正式控制或任何kernel，不能将只读采集exit0当runtime通过。汇总见 `reviews/runtime-after-restart-20261012.json`。

## 已完成

- 新账号控制版hipMalloc与官方18/18+6性能，日志093655Z。
- 7类机制实卡筛选；NT/分相、ordered p8、dense-K LDS未获得净收益，coop跨case回退。Group64有确实s_load与实卡收益。
- Group64独立public2×200 GM1.191884；组合public+tuning2×200 GM1.247447/1.677843（短N40波动，screen非final）。孤立重行tuning7.21/7.31×。
- 组合和控制各111static+56dynamic+alignment/multistream；组合数值v2 22/22；无门禁FP64负控22中6明确FAIL，其余16PASS。
- matched实际ELF：vector4 26VGPR/32SGPR，dual4 22/24，无LDS/private；FP64 41/62，LDS18464/private0。静态资源不等价于动态occupancy因果证明。
- 独立解析器1正26负共27次 fault injection按预期，原日志不改。新holdout12例生成并本地/remote字节+original-p double元数据严格核对，未GPU计时。
- 阈值/尾CTA24调用的validator已本地syntax/CPU校对；GPU待跑。辅助冷/动态工具已经写好，未构建执行。
- 候选 ZIP `2dd08440…` 已在恢复容器中全新解压、校验并通过 portable 脚本编译两版 `test_spmm`。编译所得正式/候选 ELF 分别为 `ee2fa36…`/`4e05ef3…`，与此前 prepare 回执逐字节相同；日志 `20261011T153949Z-a393b0a9-archive-build`，独立核对见 `artifacts/remote-archive-build-review.json`。这一步没有调用 hipMalloc 或运行任何 kernel，不能视为最终实卡验收。
- 候选包修订版为 `artifacts/problem-2-candidate-20261012.zip`，SHA `0c7d6796802b6241494eac6ae183e3701d109a9cc42eac1f6475bae35d15a05d`。修订只补严 portable public 的逐进程输出检查并加入首版编译回执；93项文件清单、本地全新解压/CRC/verify通过，源码、holdout和freeze逐字节未变，首版ZIP保留。复现解析器的真实18项正确性+6项性能正例、60项负控、6项主流程模拟通过；这些是本地保存日志与mock检查，不是新的GPU成绩。修订版没有重新运行远程build或GPU验收，详见 `artifacts/archive-v2-review.json`。
- 2026-10-12 补齐辅助作用域审查：`auxiliary_new.py` 在结束后实际重读 source、validator、stage3、ELF、flags、input、protected manifest，并发唯一 `AUX_POSTCHECK`。没有修改算子、probe或原计时范围。`reviews/analyze_auxiliary.py` 严格绑定冻结 compiler 配置及48个进程；synthetic正例与CLI通过、85/85负控拒绝，所有结果明确 no_GPU。说明见 `reviews/auxiliary-parser-review.md`；非零dynamic帧没有reference_inf日志字段，不能宣称独立重算其所有global tolerance。

## 恢复后的顺序

先读 problem-2/AGENTS.md、migration/20261008/RUNBOOK.md。恢复后先确认runner路由与真实hipMalloc；环境失败不要计时。所有GPU和build串行，protected manifest pre/post，保留真实exit。

```bash
python3 problem-2/experiments/design-round-20261011/tools/runtime_gate_new.py
python3 problem-2/experiments/design-round-20261011/tools/research_new.py official --source problem-2/experiments/design-round-20261011/control/solution_template.hip --iters 50
python3 problem-2/experiments/design-round-20261011/tools/research_new.py official --source problem-2/experiments/design-round-20261011/candidates/wave64_fp64_guarded.hip --iters 200
python3 problem-2/experiments/design-round-20261011/tools/research_new.py suite current_control
python3 problem-2/experiments/design-round-20261011/tools/research_new.py suite wave64_fp64_guarded
python3 problem-2/experiments/design-round-20261011/tools/research_new.py extra wave64_fp64_guarded problem-2/experiments/design-round-20261011/validation/fp64_split_stress_v2.hip
python3 problem-2/experiments/design-round-20261011/tools/research_new.py extra negative_fp64_ungated_v2 problem-2/experiments/design-round-20261011/validation/fp64_split_stress_v2.hip
python3 problem-2/experiments/design-round-20261011/tools/research_new.py extra wave64_fp64_guarded problem-2/experiments/design-round-20261011/validation/fp64_split_boundaries.hip
python3 problem-2/experiments/design-round-20261011/tools/qualify_new.py measure current_control wave64_fp64_guarded --panels public holdout --rounds 6 --iters 200 --acceptance
```

runtime_gate_new只有实际hipInit/setDevice/malloc128/free均成功才返回0并打印RUNTIME_GATE_PASS；失败必须停在此步，不能继续official或计时。诊断工具diagnose_new仅capture，不能按其outer exit判通过。若共享持久目录的build缺失，先原样prepare两source和qualify build。receipt若不同不得覆盖：查环境/flags，建立新的证据链，保留旧freeze与旧raw，不能洗失败日志。

新实例必须重跑上述门禁，不能沿用Z200的数值/stream结果。无门禁FP64负控预期22中6次明确数值FAIL（guard/finite仍通过）、其余16PASS、退出1；这项预期失败需逐条确认，再继续边界与性能。候选数值22/22与边界24/24必须真实通过。运行前后应记录并核对同Pod/卡/arch/wave/CU/DTK/driver/HIP库身份；目前工具尚没有统一的跨命令环境身份门禁，需包外核对。最终运行器与独立解析器现已补入 matched ELF 必须等于freeze中各版本binary的检查；仅修改验收工具，没有修改freeze或算子。

最终成功后：

```bash
python3 problem-2/experiments/design-round-20261011/reviews/analyze_qualification.py <真实run.log> --require-acceptance --out problem-2/experiments/design-round-20261011/reviews/final-paired-independent.json
python3 problem-2/experiments/design-round-20261011/tools/auxiliary_new.py build
python3 problem-2/experiments/design-round-20261011/tools/auxiliary_new.py measure
python3 problem-2/experiments/design-round-20261011/reviews/analyze_auxiliary.py <auxiliary-measure目录>/run.log --build-log <auxiliary-build目录>/run.log --out problem-2/experiments/design-round-20261011/reviews/final-auxiliary-independent.json
```

辅助默认6对：cold为N40、uniform N512、新isolated N1027三个文件，每个独立进程first+5warmups+200serial；dynamic-first为N260四个同地址更新帧×200，每帧首operator加requested-stream wait。postchecks全部保留。这两个scope分别解析，不与event主指标混用。

## 收尾条件

公开GM、公开去掉未改N40的敏感性指标、新holdoutGM均≥1.05且正确性与动态冷门禁完成。逐例逐pair审查真实delay，不靠未知hidden权重为回退辩护。若不可接受保持553；若通过，独立审计后再promote421、新解压包实卡编译/18正确+6性能、新PDF≤20页逐页QA、全包manifest和ZIP hash。旧包继续保留，不commit/push/merge。

本轮包当前明确为candidate，不能在缺最终门禁时重命名final。学习稿可使用，但成绩字段必须按最终真实证据更新。

当前环境问题的可转交说明见 `reviews/DCU环境故障说明-20261012.md`，未自动发送给平台。修复分配后先门禁、控制完整入口，再开始剩余验收；不要从编译通过或synthetic解析通过推断实际环境恢复。
