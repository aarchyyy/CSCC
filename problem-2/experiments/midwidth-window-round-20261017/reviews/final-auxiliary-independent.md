# R5 辅助验收独立复核

结论：严格日志解析通过；本轮辅助回退门槛通过。辅助结果不能覆盖主验收的任何失败，本轮最终是否晋级由独立的 main + auxiliary + identity 决策决定。

冻结协议及全部原始观测均保留，没有重跑、剔除坏 pair、修改阈值或把 wall-clock 结果并入 event 主指标。

- Freeze SHA-256：`b3528c21c07abd4544bb615802d6d05cd537e737bda64143662584d2a6bcd5fb`。
- Auxiliary policy SHA-256：`53a80f90a2e753b23d1b0f62dcfc77a4cc71a4d9af6c688aa13ad6b407d445a3`。
- JSON SHA-256：`8f70977b512a760773a4da87ffc7690b842ebf7985b924c5d6332cc649cf09fc`。
- Build：`logs/20261017T100121Z-4e9a5a87-auxiliary-build/run.log`；Measure：`logs/20261017T100234Z-ae210168-auxiliary-measure/run.log`。两者 bundle exit-code 均为 0。
- 6 组 AB / BA 交替配对，共 48 个独立进程：36 cold + 12 dynamic。核对 7,416 个 cold validated calls（36 × [first + 5 warmup + 200 steady]）和 9,600 个 dynamic measured validated calls（12 × 4 frames × 200），dynamic 的 60 个 warmup 不混入 measured 数。
- 每次观测均核对 finite / 两侧 guards / reference tolerance；每个进程结束码、完整帧顺序和全部 postcheck 均完整。
- 构建与测量均绑定 d429 / 624558 源文件 SHA、4 个 ELF SHA、实际 compiler flags 及两版本同 target 规范化 flags、3 个 cold 输入、validator、stage3、官方 protected manifest、冻结文件重新读取的字节一致性。实际 Pod / HIP runtime readiness 是单独证据；此解析器不自行证明运行环境。

## 独立 wall-clock scope

各 scope 对每个 case 先取六个 paired ratio 的中位数，再对 case 取等权几何平均。candidate delay = candidate / control − 1，正数为变慢。

### 冷进程 first ns_spmm + requested-stream wait

等权几何平均：**1.012923446×**。

- `misaligned_250x130x40_d30.bin`：median ratio 1.019169975×；median delay -1.879957%；六 pair delays（0 AB, 1 BA, 2 AB, 3 BA, 4 AB, 5 BA）= [-2.190521%, -1.569393%, +3.746410%, -2.677151%, -3.131146%, -1.493389%]。
- `uniform_2048x2048x512_d10.bin`：median ratio 1.011771828×；median delay -1.163463%；六 pair delays（0 AB, 1 BA, 2 AB, 3 BA, 4 AB, 5 BA）= [-1.114944%, -2.967035%, -1.375432%, +1.082340%, -1.211981%, -0.904616%]。
- `mh07_n320_uniform.bin`：median ratio 1.007861066×；median delay -0.777751%；六 pair delays（0 AB, 1 BA, 2 AB, 3 BA, 4 AB, 5 BA）= [-1.247483%, -3.212024%, -1.454539%, +0.363234%, +3.301573%, -0.308019%]。

### 串行 steady ns_spmm + wait

等权几何平均：**1.006109319×**。

- `misaligned_250x130x40_d30.bin`：median ratio 1.017969733×；median delay -1.764958%；六 pair delays（0 AB, 1 BA, 2 AB, 3 BA, 4 AB, 5 BA）= [-2.685714%, -1.594987%, -2.210812%, -1.934929%, -0.982091%, -0.989106%]。
- `uniform_2048x2048x512_d10.bin`：median ratio 1.000715920×；median delay -0.071540%；六 pair delays（0 AB, 1 BA, 2 AB, 3 BA, 4 AB, 5 BA）= [-0.079052%, -0.137261%, -0.062724%, +0.580555%, -0.064029%, -0.160277%]。
- `mh07_n320_uniform.bin`：median ratio 0.999746379×；median delay +0.025375%；六 pair delays（0 AB, 1 BA, 2 AB, 3 BA, 4 AB, 5 BA）= [-0.716124%, +0.198086%, -0.000319%, +0.051069%, +0.830395%, -1.576658%]。

### 每次外部更新后的首次 ns_spmm + wait

等权几何平均：**0.994364874×**。

- `deep_dynamic_N260_0`：median ratio 0.998282864×；median delay +0.183407%；六 pair delays（0 AB, 1 BA, 2 AB, 3 BA, 4 AB, 5 BA）= [+7.433180%, -0.885180%, +1.251994%, +1.798290%, -5.719166%, -1.964922%]。
- `deep_dynamic_N260_1`：median ratio 0.992743392×；median delay +0.731025%；六 pair delays（0 AB, 1 BA, 2 AB, 3 BA, 4 AB, 5 BA）= [+2.729912%, -0.776438%, +0.808410%, +0.871391%, +0.653639%, +0.426950%]。
- `deep_dynamic_N260_2`：median ratio 0.998022370×；median delay +0.198156%；六 pair delays（0 AB, 1 BA, 2 AB, 3 BA, 4 AB, 5 BA）= [-0.235966%, +0.205800%, +0.652496%, -0.650755%, +0.931811%, +0.190511%]。
- `deep_dynamic_N260_3`：median ratio 0.988444298×；median delay +1.169080%；六 pair delays（0 AB, 1 BA, 2 AB, 3 BA, 4 AB, 5 BA）= [+1.346291%, +0.199730%, +0.219832%, +1.175230%, +1.624684%, +1.162931%]。

## 门槛判定与历史边界

- Dynamic 没有任何 frame median delay >10%，没有任何 frame 六对全部 >10%。Cold / serial 没有任何 case 六对全部 >10%。所有 scope 中也没有单 pair delay >10%，因此没有额外的 adverse-pair disposition 未决项。
- `auxiliary_regression_gate_pass = true`，`auxiliary_rejection_reasons = []`，`individual_pair_regressions_requiring_explicit_review = []`。
- R4 的 M9 / N260 empty frame 原记录 median delay 为 **+10.386896%**，触发当时 10% 硬门槛，因此 R4 保持拒绝；本轮源代码把 M<32 交回 d429，新源 SHA / 新 freeze / 新日志构成独立轮次，没有重算 R4。
- R5 动态 4 帧均为 M9，按本轮 host guard 都走 d429 fallback。它们应作为回退安全证据，不能作为目标 window 优化收益。
- 本辅助验收通过不表示主验收或整个版本通过。R5 `reviews/final-paired-independent.json` 的 unchanged8 组低于预注册门槛时，必须拒绝晋级，不能由 cold 或 dynamic GM 抵销。

## 范围限制

- Auxiliary ELF hashes are not in acceptance-freeze.json; this review pins them to the separate successful build bundle and identical measure receipts.
- Dynamic observations omit reference_inf; the bound stage3 validator checks its original tolerance, while the parser checks finite error <= emitted tolerance.
- These diagnostics synchronize the passed stream but do not replace the adversarial stage3 requested-stream dependency gate.
- Regression disposition follows the current freeze acceptance policy; auxiliary wall ratios remain separate from the event primary metric.
- AUX_POSTCHECK records an actual before/after byte-identity re-read of remote acceptance-freeze.json; current Pod/runtime provenance remains a separate gate.

所有原始进程记录、individual pairs、失败历史和 scope 区分均已保留。
