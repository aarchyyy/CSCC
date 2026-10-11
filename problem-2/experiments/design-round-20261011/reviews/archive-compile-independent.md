# 候选 ZIP 新解包编译独立审查

审查日期：2026-10-11。范围为本地只读审查保存的源码、ZIP、清单、脚本及回执；未连接远程，未运行 HIP/GPU、构建或测试，未修改正式源码、候选源码或压缩包。本文件是审查新增产物。

## 结论

保存的证据支持“候选 ZIP 已在授权新账号工作流内，全新解压并成功编译两版 `test_spmm`”。这只完成编译部分，不能解释为实卡运行通过、候选最终验收通过或运行环境恢复。正式源码仍为 `55363c42…`，候选仍应维持 `CANDIDATE_NOT_FINAL`、`qualified=false`、`promotion=false`。

## 编译事实与证据链

- 本地 `artifacts/problem-2-candidate-20261011.zip` 的 SHA256 实测为 `2dd0844038378ec8af802f2be6a0868f567d82cc61905af919b34967c5c6f9ba`，与 archive-build 保存命令和 `ARCHIVE_BUILD_RECEIPT` 相同。ZIP CRC 通过，无重复成员名或不安全路径。ZIP 92 个成员与本地 candidate-package 文件内容全部一致；MANIFEST 的90项文件及 SHA256SUMS 的91项均通过独立本地哈希复核。
- `logs/20261011T153949Z-a393b0a9-archive-build/exit-code.txt` 为0，`run.log:4-9` 包含 extracted package 的 `verify`、`build --out .../build-only`、`PACKAGE_INPUTS_PASS`、`REPRODUCTION_PASS`、两版编译回执和 `ARCHIVE_CHECK_PASS build`。
- `tools/archive_build_new.py:20-36` 核对传入 ZIP 的SHA、拒绝已有 extraction、检查成员路径/软链接及CRC，然后在新 extraction 内调用 portable script。`scripts/reproduce.py:24-40,73-79` 要求新的包外输出目录，逐版本复制输入，真实调用 `cmake -S/-B` 与 `cmake --build`；任一子进程失败都会抛错。没有复制此前ELF或略过编译的成功路径。编译过程的详细 stdout/exit 由 portable script 保存到输出目录 `commands/`，外层本地 run.log 只保存成功标记与回执，本次未远程回读那些子日志或ELF。
- 两版生成的 normalized flags 完全相同：Release `-O3 -DNDEBUG -std=gnu++17`，gfx906/gfx926/gfx928/gfx936，DTK clang++，early-inline/function-calls选项相同；未出现fast-math。包中 CMake、header、evaluator、run_all 的SHA与 reference-manifest完全一致。

## 源码与ELF身份

正式/control 源码SHA：`55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0`。当前正式文件 `problem-2/第二题/测试代码/solution_template.hip`、本轮 control、包内 references/current_control.hip 及 ZIP 内同文件均逐字节哈希一致。

候选源码SHA：`421258f87bd9b46d05bfad6c51b72f843cd5586d5c1485ee3549755f9b698144`。本轮 candidates/wave64_fp64_guarded.hip、包内测试代码/solution_template.hip 及 ZIP 内同文件一致。

新编译 control 的 test_spmm SHA为 `ee2fa36d735f5035ed93f967b9cc4a0a147cb835ba311909266caa5c7da68583`，与 `20261011T094038Z-b05a703b-prepare` 的 current_control `official_sha256` 相同。新编译候选 test_spmm SHA为 `4e05ef3aedc57fa761e2c8d45c7ca3731b21cef4d8ef47c7e0bb0add403c5b80`，与 `20261011T101605Z-fd6cb3a2-prepare` 的 wave64_fp64_guarded `official_sha256` 相同。两者也与 completed matched-build receipt保存的对应 official_sha256一致。

这证明保存的回执中两版 official-target ELF身份与此前构建一致；不应把它们混称为 matched_bench ELF。此前 matched_bench ELF分别是 `23386745…` 与 `6e6cb205…`，本次没有重新编译该 target。

## 没有运行的验证

archive-build 只调用默认 `build`，默认target为 `test_spmm`。没有执行test_spmm、run_all、hipMalloc、任何kernel或数据样本；没有运行 `public`、`gates`、`paired`。没有新编译 matched_bench、stage3_validate、fp64_split_stress_v2、fp64_split_boundaries、probe_cold_call、probe_dynamic_first。

候选官方完整18/18入口、最终6对×200公开+12例holdout、24次边界GPU调用、6对cold/dynamic补充门禁、全新解压包运行测试均仍未完成。此前两对screen、22次数值压力、111静态/56动态证据不会因为本次编译而升级为最终验收。

最新保存的运行门禁仍失败：`20261011T152019Z-b936a2ff-runtime-diagnostic` 中 hipMalloc(128) 子进程退出-11，并有 libgalaxyhip 的hipMalloc SIGSEGV栈；该诊断外层exit=0只表示采集完成。`20261011T152117Z-d79726b0-official-solution_template` 的未改正式控制退出139，summary为correctness_passed=0、benchmarks=[]、success=false；严格runtime-gate退出1。本次编译没有清除这些门禁。

## 文档与脚本问题

1. **无最终成绩夸大。** README开头与第19、51行明确候选待最终验收、尚缺门禁、block约慢4.9%、排名未知；没有将编译成功或Z100失败描述为性能提升。实测screen口径与最终验收已分开。
2. **编译状态需要外部补充。** ZIP内README第19行和STATUS的pending仍把“全新解压包的实卡编译测试 / realDCU build+tests”整体列为待做。保存ZIP制作时间早于本次编译，因此这是状态落后，非夸大；目前精确状态应表述为“全新解压两版test_spmm编译已完成，运行测试待做”。archive-build日志不在该ZIP的evidence内，读包者需同时查阅外部回执。本审查没有重打包。
3. **REPRODUCTION_PASS是动作级成功标记。** `build` 的该标记只代表构建。portable `public` 会计数18个PASS并执行6个benchmark命令，但没有解析每个性能结果是否合法，也没有执行run_all或核对其最终 `ALL PUBLIC TESTS PASSED` 标记；不能直接把generic REPRODUCTION_PASS当作AGENTS/RUNBOOK要求的完整正式入口验收。portable paired是独立复现，结果已标注reproduction、original frozen holdout already exposed；不能替代冻结protocol下的严格最终qualification。
4. **本地路径指引有缺件。** AGENTS和迁移RUNBOOK都要求先读 `migration/20261008/HANDOFF.md`，当前本地该文件不存在；本审查已改读现存RUNBOOK确认正式路径及验收口径。这不影响编译回执的身份核对，但后续交接应避免依赖缺失文件。

无需据此修改或晋升源码。后续只能在同一真实环境的allocation与未改控制完整18/18门禁通过后，继续剩余运行验收。
