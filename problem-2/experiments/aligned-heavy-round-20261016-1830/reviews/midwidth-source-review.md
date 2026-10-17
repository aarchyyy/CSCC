# 中宽 whole-wave tile256 源码审查

状态：源码候选，未由本审查者编译或跑 GPU；不构成性能/正确性通过。正式源码和 Oct16 封存 ZIP 均未修改。

## 身份与真实改动

控制文件 `control/solution_template.hip` 的实际 SHA256 为 `d429c2634b07251ef19c70bd63a21531747ac7d10024f625937c112065b77acc`。
候选 `candidates/midwidth_tile256.hip` SHA256 为 `bba1c261d376480f020ec2e1c557e90eec6a4e243ec9fac247afe765070acfcd`。

只在 `ns_spmm` 的 aligned 判定之后新增 9 行 host 分派：当 B/C 地址均为 16B 对齐、N 为 4 的倍数、256<N<512 时，调用已有 `csr_wave64_scalar_vector4`，block=(64,4)，grid=(ceil(M/4),ceil(N/256))，使用调用者 stream、0 动态共享内存。所有 device 函数正文逐字未改，原 128≤N≤256、N≥512 的 whole-wave 分派及其全部分支也逐字保留。`ns_spmm_fused_mask` 逐字保留 no-op。机器可读证明为 `midwidth-source-proof.json`，完整 diff 为 `midwidth_tile256.diff`。

不能把该候选描述成把原中宽 tile512 换成 tile256。d429 中宽原路径是 `launch_dual4`，它的 Group=32、Rows=8、两份 float4，本来就是每 CTA 256 列。此实验真正比较的是半 wave 一行、每 lane 八输出、p1，与 whole wave 一行、每 lane 四输出、p4 的布局/元数据路径。

## 性能假说及代价

收益假说：whole wave 的 row 相同，现有 `readfirstlane(row_index)` 允许编译器把 CSR 元数据读标量化；p4 为四组互不依赖的 B float4 读取提供更多延迟重叠；每 lane 只需一份 float4 accumulator。是否真实发生必须审查本轮 matched ELF 的 gfx906 ISA，不能引用旧轮 ISA 或旧 control ELF hash 作为本轮证据。

代价：相同列 tile 下每 CTA 由 8 行降为 4 行，因此 x 方向 CTA 数约翻倍。完整 256 列每行由 32 个 lane 处理变为 64 个 lane，波数也增加；第二列 tile 仅剩 4..252 列时又有失活 lane。N=260 等窄尾尤其可能变慢，N=480 的尾较满。现有 p4 预取可能增加寄存器/读取压力；列 tile 之间依旧重复 CSR 读。小 M 可能因增加可调度 CTA 获益，也可能被调度开销抵消；大 M 的结果不能从小 M 外推。

此轮并未新增 device kernel，所以不能直接推断模块显著增大，但 host 分派增加判断，仍应保留所有未改路径的实际观测，包括 N40。任何异常不能因“kernel 未改”而删除。

## 数值、尾部与接口审查

- 每个 C 元素仍按 CSR p 递增顺序执行相同 `acc += w*d` 源码表达式；没有 partial sum 归约、重排、FP64 或原子操作。p4 循环的四项加法也依次为 p,p+1,p+2,p+3。相对于原 p1，源级加法顺序保留；这不代替实际编译器、容差、有限性和强抵消测试。
- `end-p>=4` 保护 ci/val 四项读取，尾项单独循环。空行将 float4 零写入 C，不依赖初始 C。未排序和重复 ci 均逐项原顺序处理。
- M≤0 或 N≤0 仍提前返回。M>0 时 x grid 用 size_t 计算 ceil(M/4)；最后 CTA 无效 row 在读 rp 之前退出。row 的 readfirstlane 在列 mask 之前执行，block.x=64 确保 wave 不混 CSR 行。
- j=(blockIdx.y*64+threadIdx.x)*4。每个元素恰有一个 row/tile/lane/component 所有者。j≥N 的 lane 在 B/C 访问前退出。由于 N 和 j 都是 4 的倍数，j<N 蕴含 j+3<N；因此 N=260/264/380/388/508 的部分尾块可合法执行完整 float4。没有跨 lane barrier/shuffle，部分波提前退出不制造 barrier 死锁。
- B/C 16B 对齐与 N%4==0 保证所有 B/C 行及 j 都可作 float4 地址。B/C 偏移 4/8/12B 时不进入该新增分支，原 scalar fallback 保留。16B/32B 等对齐偏移依旧可进入。rp/ci/val 无额外对齐假设；所有 b/row 地址乘法使用 size_t。
- 有效 CSR、非负 row_ptr/ci、ci<K 等仍是输入契约；host 没有新增 rp/ci/val 内容读取。没有预处理、指针缓存、scratch、host 同步或私有 stream；每次调用读取当次 device 内容，launch 使用传入 stream。
- 现有 stage3 suite 已包含中宽 N260/264/380/384/388/508 的静态尾/长行/抵消、N260/384 动态同地址、N260/384 的 90 组 offsets 面板的一部分，以及显式 N260/516 delayed/two-stream 探针。实际日志应逐项确认它们通过，不能以源码枚举替代实际执行。另建议目标性能面板保留 N288/320/352/384/448/480，各排序和乱序、M≡1(mod4)尾部以及大 M。

## R3 筛选日志的独立解析方法（只读，不运行）

1. 以 R3 的本地 regular 文件、`reference-manifest.json`、修正后唯一命名的 exposed tuning manifest、实际源文件和 matched wrapper 为身份源。重新逐字节 SHA256；从本轮 build/measure 的 command.json 内实际 payload 与远程脚本提取相同身份。禁止把 R2 control=553、旧 ELF 或旧 22/20 panel 的硬编码带入。原 R2 parser 不能只改 ROUND 后直接当作合格审计器。
2. 严格解析 JSON（拒绝重复 key、NaN、Infinity、布尔值冒充数值），核对本轮 build 与 measure 的 SSH/runner、退出码 0、原始日志 SHA、实际 shell payload；确认真实使用 `.p2-test.lock`，无 synthetic marker、失败码、截断或重复末尾 PASS。
3. matched build 的两份 `MATCHED_BUILD_RECEIPT` 必须各唯一，source/validator/CMake/official ELF/matched ELF/flags 都与本轮 receipt 和实际字节相符。control 值由 R3 control 实时哈希确定。normalized compile flags 在两版本间相同，normalization 仅替换已知 source-dir，不能把实际选项差异抹掉。
4. `QUALIFICATION_PLAN` 必须唯一且正好 versions=[current_control,midwidth_tile256]、rounds=2、iters=200、scope=combination_screen，case 路径、SHA、顺序必须与 manifest 实际集合完全相符。旧公开和已暴露42例只能称 tuning，不能称 fresh holdout。先拒绝同名不同 SHA、重复路径/内容、错 panel、错实际文件和缺漏，再统计。
5. 每个 pair 的两进程严格核对 AB/BA 顺序、BEGIN/COMMAND/END 成对、全套 receipt 相等、实际 argv 使用对应 matched ELF 与 200 及逐项正确路径。应有 4 进程；每进程每 case 恰一次 PRE、POST、PRECISION，顺序与 COMMAND 相同，所有 case 无遗漏或重复。
6. 初始 R3 matched wrapper 只有 `run_correct` 的失败分支，没有显式成功 PRE marker。若保持此版，审计只能从已核对 wrapper 控制流和无失败退出推断 original correctness 先成功，不能声称观察到逐 case 的 PRE JSON。建议 root 在 build 前新增 `MATCHED_PRECHECK` 成功行（file/pass/max_error），同时保留官方 `run_correct` 本体未改，并用该新 wrapper 实际 hash 构建/审计；PRE 容差若需强校验，应由 loader 后的 double reference 明确输出 reference_norm/tolerance，不得编造字段。
7. POST 必须 finite=true、guards=true、pass=true，有限非负 max_error/reference_norm，tolerance 数值等于 1e-3+1e-4*reference_norm（允许仅格式精度误差），max_error≤tolerance。PRECISION 模式为 matched_ns_only_event_v1，iters=200，candidate_ms 有限且>0，baseline_ms/speedup=null，gflops 与实读 header 的 2*nnz*N/(ms*1e6) 相符。每进程唯一 MATCHED_MODE、MATCHED_ALL_DATASETS_PASSED，最终唯一 QUALIFICATION_PASS。官方18+6和 stage3 完整 gates 单独核对，不能用它们替代此轮 matched POST。
8. 若筛选是 public6+tuning42，预期为 4*(6+42)=192 次 PRE/POST/timing。实际库存若变化则应先修正计划并在跑卡前记录准确数量，不能让 parser 自动容忍缺行。读取每个 bin 的 header/长度/CSR 范围/有限性并复核 manifest。
9. 分别输出每 case 每 pair 的 control_ms/candidate_ms、ratio=control/candidate、delay=candidate/control-1，保留 AB/BA 全部值；先每 case 跨 pair 几何平均，再对 case 等权几何平均。公开 public5（独立保留未改 N40）、public6、全 exposed tuning、中宽目标类分别展示，不混成 official score。尤其报告 N260 边界、N288..480 六宽度、M 规模与旧 N320；只有两对不能声称六对稳定或最终晋级。
10. 源码/ELF/flags/input 的 PRE 与 POST run 身份重新核对一致。Pod UID、Ready/restart、actual HIP allocation 和锁身份由本轮运行日志单列，不能用历史成功替代。筛选数据、编译/正确性、资源/ISA、冷/动态、最终新 holdout 是不同证据层；此审查不作 promote 决定。

## 初始化发现（已通知 root，未由本审查者修改）

审查时 R3 tuning manifest 把 R2 tuning22 和 holdout20 按 basename 平铺，12个 dh01..dh12 同名却不同 SHA，后者覆盖前者，实际只有30个文件。应从各来源重新拷贝并加安全前缀保留42份不同内容，逐字节复核 manifest 后才能筛选。该问题发生在跑卡前初始化，不影响已封存的 R2 最终 ZIP 或本候选源文件。

## 后续初始化修复复核

root 已给42份源输入统一加 `et_`/`eh_` 前缀，并从R2对应panel重新拷贝；本审查者通过新 `analyze_screen.py` 的实际 context 验证逐份 SHA、源manifest身份、header/完整长度/CSR范围/有限性、42唯一内容与48总case。R3 tuning manifest SHA为 `8b8e3c3cb46b36be8e8ada309b9511644be5780a3930b80469fbe6925daef6cc`。所有旧holdout均显式降为 exposed tuning。root另在matched wrapper新增成功 `MATCHED_PRECHECK {file,pass}`，实际validator SHA为 `79c660e3fbc5594430830c06fc943277077318c76d68bf93a6dc5437c0bd1716`；parser要求每case真实 PRE/POST/precision 各一条。该PRE只包含原官方run_correct布尔结果，没有error详情；POST独立包含计时后完整输出的finite/guards/max_error/reference_norm/tolerance。

独立筛选审计器 `reviews/analyze_screen.py` 使用本轮源文件实时身份，接受 current_control 加任意一个安全命名候选，绑定本轮实际build/measure原始command、脚本、runner和receipt。当前完成 `py_compile` 与真实48文件context验证；尚未收到实际screen日志，不能称跑卡筛选通过。结果同时报告跨pair的case ratio GM与中位ratio口径，分public5/6、N40、tuning42、中宽目标7例与aligned重行目标，不把它们混成官方得分。

## 实际screen完成后的证据更新

实际4进程2对×200已由独立parser严格审计通过，192次PRE/POST/timing齐全，结果见 `midwidth-screen-independent.json` 及 `midwidth-screen-review.md`。目标7例GM为2.083924×；public5为0.998534×，public6中的未改N40不可信表观收益单列。此更新不改变前文的源码边界、初始化历史或“不等于最终验收”限制。
