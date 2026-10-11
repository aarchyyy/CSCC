# 最终 matched 验收预审

2026-10-11。独立本地审计；不执行远程命令，不改正式/候选源码、官方文件、freeze、原始日志或 root tools。独立解析器为 `reviews/analyze_qualification.py`，只从保存的 command payload、固定 inventory 和原始日志验证并计算；不会执行 command。

## matched wrapper 审查

`validation/matched_bench.hip` 通过 main rename include 未改的 evaluator。实际测量调用原 `time_ms(launch_ns, ...)`，包含 5 次 warmup、device synchronize、默认流 HIP event、iters 次完整 ns_spmm、event synchronize。新 main 不调用 naive baseline。原 checker 仍先运行一次；计时后另对 NaN 脏输出、左右 bit guards、所有输出和参考 finite、原 global tolerance 检查。

在合法且已 hash 绑定的 fixtures 下，未发现功能错误。C 在 allocation base 后偏移 16 bytes，仍是 float4 对齐；双方都用同样偏移。guard 只有每侧 16 bytes，不是内存 sanitizer。NaN fill 只在 warmup 前做一次，不能证明 205 次相同输入调用的每一轮都完整写入；同地址更新、首次调用、两流、非对齐 offset 仍须独立门禁。此 mode 的默认流计时不能代替非默认流正确性。

ns-only event 是新的测量历史和输出分配范围，不能把其绝对数值拼进旧 naive-history precision panel。它度量 event 之间 stream 的经过时间，不度量 malloc、CPU reference、数据上传或独立 host wall latency；对现在无 host preprocessing 的源码，其 event 周期包含所有 ns_spmm launch。避免泛称包含任意 CPU 预处理的端到端耗时。

## 实际工具修复与 artifact 链

`qualify_new.py` 的最新实现对 matched include 的 isolated code 副本逐 bytes 比较 protected reference 的 CMake/header/evaluator/run_all，并核对 matched-src 链接解析至该 code 源码；CMake 仅按原文本替换 target 名。measure 再核对 source、matched executable、official executable、wrapper、flags 和 CMake，并在全部 processes 之后复核 source/executable/data，最后 protected reference manifest 门禁。没有发现旧账号调用。

raw flags.make 包含每个版本不同的绝对 matched-source include 目录，不能要求原始 hash 相同。v2 receipt 保存完整 raw 文本和每版本 flags_sha256；共同 compile_flags_sha256 仅替换该版本的完整 `.../versions/<version>/matched_bench-src` 为 `<MATCHED_SOURCE_DIR>`。独立 parser 按相同精确替换重算，不能删全部 include 或忽略其它参数。旧 v1 receipt 保留，不能冒充 v2 的最终 evidence。

freeze 绑定 candidates、pairs/iters/panels、mode、validator_sha256、每版本 raw flags_sha256、共同 compile_flags_sha256、matched_cmake_sha256。holdout manifest 的 acceptance_freeze hash 必须与实际命令 freeze 一致，且实际 receipt 配置与 freeze 相符。最终源码/guard 和计时 mode 不能根据该 holdout 结果改变；改变则需新独立验收。

## 最终证据必须完整解析

最终范围为 `[public, holdout]`、6 pairs、每次 200 iterations，每对各起 control/candidate 一个独立 process，按 pair 0/2/4 为 AB，1/3/5 为 BA。每个 process 都执行相同完整有序 case 列表。若 public 为 6、holdout 为 12，则必须有 12 processes、216 timing rows 和 216 postchecks；不能从观察到的 rows union 推导全集。

每个 process 必须按顺序具有 BEGIN/实际 argv/MATCHED_MODE、每 case POSTCHECK 后 PRECISION、完整 wrapper end、exit=0 的 PROCESS_END。BEGIN receipt 要和本地 completed matched-build receipt 完全一致，source 要和本轮 frozen file 完全一致，receipt 在所有 pairs 中不能变化。外层唯一 QUALIFICATION_PLAN 要与保存命令的完整计划一致，唯一 QUALIFICATION_PASS 要在全部 process 完成后，外层 exit-code 也必须为 0。

POSTCHECK 要明确 finite/guards/pass 都为 JSON boolean true，max_error/norm/tolerance 均为 finite 非负数，tol 应符合原 `1e-3+1e-4*norm`，error<=实际打印 tol。formula 相等只容许 12-significant-digit serialization 带来的约 1e-11 相对误差，不用它放宽 checker error。PRECISION 必须是固定 iters、正确 matched mode、正 finite candidate_ms、finite 非负 GFLOP/s，baseline_ms 和 speedup 为 null。任何缺行、重复行、错 case/path、错 pair/version/order、scope 混用、失败 marker 或未完成 process 均拒绝。

## 已验证的 combination screen

`20261011T101923Z-0334bc2c-qualification/run.log` 独立解析通过：2 pairs × 2 versions × (public6+tuning10) = 64 timing rows、64 postchecks、4 independent processes，所有 exact argv、mode、receipt 与 marker 完整。public GM 1.2474466472642805，最差 block median delay 4.868348415264023%；tuning GM 1.6778431079501999，最差 dt09 median delay 3.005813980658578%。这些是 combination_screen，尚不是 fresh holdout acceptance，也不能据此估计排名。

结果为 `qualification-screen-independent.json`。计算按每对 control_ms/candidate_ms，保留所有 raw ratios，先对每 case 取 2/6 个 pair ratio 中位数，再对各 panel 的完整 case 取等权几何平均。public 和 holdout 分开报告，完整 case 向量和所有持续回退保留，不按表现挑选或删除；>5% 是审查标记，不是自动通用否决规则。

## parser 正负控

`qualification_fault_injection.py` 使用各自临时 command/exit/log 副本完成 27 项验证。未改控制通过，其余 26 项故障全部拒绝，包括整 case 全 processes 缺失、postchecks 缺失、wrapper/外层 marker 缺失或重复、duplicate timing、错 iters、negative/NaN timing、旧 mode、nonnull naive time、finite/guards false、error 超 tol、伪造 tol、错误 warmup、naive 被计时、process/外层 nonzero、end version/order 错误、source/executable/CMake hash 错误、任意删 include 的 flags 归一化、打印计划 input SHA 改变。原 log hash 前后不变。

这只是 parser 完整性负控，不是 GPU 数值负控。后续独立核查已确认新版 GPU 负控：`20261011T101527Z-502678aa-fp64_split_stress_v2-negative_fp64_ungated_v2` 有成功构建的 EXTRA_RECEIPT、22 次实际调用，其中指定的 3 种跨段反例正反序共 6 次 error=1、tol≈0.0011、finite/guards=true、pass=false，最后 stress FAIL 与外层 exit=1。第一版 compile failure 仍不能算数值负控成功。

combined 候选 `421258f8…` 在 `20261011T101724Z-020bf892-fp64_split_stress_v2-wave64_fp64_guarded` 有相同 validator SHA、22/22 finite/guards/原容差 PASS、外层 exit=0。新增 weight 与 dense FP32 subnormal→double 转换压力也正反序通过，输出约 0.003906965、max_error=0；这补上先前仅 CPU oracle 的设备范围缺口。有限压力覆盖仍不能把有条件数值界解释为对任意非法或 nonfinite 输入的全局保证。

## 尚待完成

候选与 protocol freeze、真正未暴露 holdout生成及字节门禁、6对最终 matched 实测、同地址内容和形状更新、dirty C、M/N tails、B/C offset（含触发与回退）、非默认/两流、数值门禁与其负控、cold first call 与 steady 分别核查。最终实际 matched ELF 的资源/ISA也应与源码一起绑定；旧 precision ELF 的分析不能直接移作这个新 target 的机器证据。

严格解析完成仍只证明所测环境和分布的实测结果。晋升要审完整 regression vector 与机制适用范围；没有官方隐藏数据和排名证据时，不能把获奖目标宣称为已经证明。
