# q01 frontier 最终独立验收

结论：**不把 `numeric_long_stage_p8_shortfast` 晋升为默认版本，保留正式源码 `55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0`。** 候选在有效 CSR 契约内未发现源码正确性 blocker，所有必做门禁通过；隔离长行的局部收益真实且已泛化到新留出。不过，公开主指标没有提升，已暴露空行诊断的持续退化超过冻结的 5% 延迟审查阈值，尚不具备合理的最差退化保护。候选与全部原值保留为实验分支。

本次只在本地读冻结计划、源码、实际 artifact 字节和原始日志，执行 CPU 审计并写新派生文件。没有远程操作、GPU 重测、候选调参、公开数据改动或正式源码换版；没有使用 naive 的 `baseline_ms` 代替 control 时间。

## 冻结与审计范围

- control 源码 SHA：`55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0`。
- candidate 源码 SHA：`9029ad106390e253887aac1dd1c2ea5b009f6d3a33983e78df267a8eca643d60`。
- core plan SHA：`31811f6e91d14c6a43a36b8108377c468958d4e8092ad89ab61128bb57f5cefc`。
- auxiliary plan SHA：`d8fea9af38de209015f7cc8c8c4d022817d9f0d5b4e130dec6b4b62fff7f8d32`。

本地完整 core 审计核验 233 个冻结相对路径的实际字节，包括两侧八个目标的源码、CMake、flags、实际 EXE、准备/构建 provenance、保护清单和输入数据。全部 173 个 log/command/exit 三件套完整，22 个正确性进程、144 个计时进程、7 个状态记录符合冻结身份及时间顺序。13,176 个原始值独立重算为 316 个 case/scope、24 个 panel/scope，并在重算后与 `paired-results.json` 对照全部一致。

主协议保持六对独立进程、AB/BA 平衡、200 次 kernel 重复。每个 case 先取得六个同轮 control/candidate 配对比值的中位数，之后按 case 等权几何平均。动态每帧每进程只有 3 次重复、每侧共 18 次测量，不能称作 200 个独立系统样本。没有选择最快轮或更换主指标。

原始入口、固定 precision、随机文件顺序、动态 event/instrumented wall/serial call+wait 和 cold 分开报告。旧 regression28 与 previous-deep28 均已暴露；只有本次 holdout12 与 secondary-shared12 是按冻结选择之后打开的验收留出。后续调参时这些留出须转为回归数据。

## 源码与实际机器码

候选只改变宽标量 fallback。每次调用读取当前 CTA 的行长，选择最大行长至少 1024 且至少为第二大行长四倍的 owner；八个逻辑行组分担 raw B/weight 的 LDS 读取，由唯一 owner 按原 CSR p 次序进行 fp32 累加，没有部分和或预先舍入乘积。所有相关线程到达 staging 的两个循环 barrier；无效 M 行和 N 尾部 lane 仍参加生产与同步。选做 fused-mask 接口仍未实现；本审查与计时只覆盖必做 SpMM。

新增 shortfast 条件是当前 `rp[min(first_row+8,M)]-rp[first_row]<1024`。有效单调 CSR 的非负行度都不超过 CTA 总量，因此该条件证明原 staging 不可能被选择。条件对全 CTA 一致；正常行保留原 width32 broadcasts 与算术后返回，无 barrier 分歧。它不读取主机输入、不分配 workspace、不缓存地址/内容，也不改变传入 stream。跨调用更新会重新读取输入；调用期间并发修改同一输入不属于支持契约。

删除三个新 numeric helpers 并恢复 cooperative launch 后，去除注释的源码 tokens 与 control 完全一致；小 N vector4/p4、小 N 标量、对齐宽 N dual4 的分派与数学未变。公开六个形状全部仍执行这些 retained 路径，公共近 1× 波动不能写成新增算法的提速。

q01 实际 precision EXE SHA 与本地重新哈希的 S11 actual EXE 完整字节一致：control `954932b1d57e59ba31606891d446ac8a1d496b76ceb88c89f6bb779aafffba07`，candidate `99f04c40f6f728691129a2ffaf322117e80f6dd9f1e8d167e4eb3819c1b0c63c`。因此可锚定既有实际 gfx906 ELF 审计，未用相同 source 代替实际 EXE 核验。candidate numeric kernel 为 VGPR34、SGPR58、固定 LDS8256B、private/spill0；其它 retained kernel 的机器字与资源保持一致。短分支绕过初始化和首 barrier，整个 kernel 的固定 LDS 与峰值资源仍在。

## 核心性能与收益覆盖面

以下均为六个配对比值的逐 case 中位数之后的等 case GM；各面板权重独立，不能合并成官方分数。

- **公开 fixed 主指标：0.996460053857×**；无持续 >5% case flag。六轮 GM 为 0.995941、0.916980、0.993298、0.998028、1.000943、1.000389，第二轮不利观察保留。
- 公开 random：1.001150922043×；原单文件入口：0.999580945338×。两个辅助入口都未显示稳定公共收益，且未替代主指标。
- tuning16：1.092428610098×。ft09/N257 为 1.801612×、ft11/N777 isolated 为 2.346300×；ft10/N513 multitier 为 0.970401×，配对中位延迟增加 3.0502%，六对均保留。
- **全新 holdout12：1.066650197763×**；无持续 >5% flag。fh07/N1027 isolated 为 2.349146×，六轮比值 2.345152–2.350534，复现隔离长行收益。fh06/N511 dense 为 0.968767×，延迟增加 3.2240%；fh12/N259 empty-short 为 0.964868×，延迟增加 3.6411%。其余九例接近 1×。
- 仅用于说明覆盖面的诊断：移除 fh07 后其它十一例 GM 为 0.992773983331×。这不替换冻结的 1.066650 主留出结果；它说明整体收益集中于一个长行场景，不能声称全部留出都快 6.7%。
- 旧 regression28：1.046957539579×；已暴露 previous-deep28：1.056955033367×；两者无持续 >5% flag。
- secondary-shared12：1.000318865921×，无持续 >5% flag；未表明新增 shared 结构的普遍收益。

## 已知辅助诊断：全部 48 个原值保留

单列已暴露 barrier4 的六对、200 次辅助面板。两侧 2 个强门禁和 12 个计时进程都 exit0；四例的有限值、guards、误差与输入 header 维度通过。本面板不是新留出，不参与主指标或主留出权重。

GM 为 **0.954866686038×**。按冻结规则，逐 case 配对中位 ratio 小于 `1/1.05` 且至少四对延迟增加 >5% 才标持续退化：

- **empty N259：0.945094083060×，延迟 +5.80957%，6/6 对超过 5%，持续 flag。** 全部六个比值为 0.945332、0.946541、0.941059、0.947994、0.942702、0.944856。
- **empty N513：0.950186314070×，延迟 +5.24252%，4/6 对超过 5%，持续 flag。** 六个比值为 0.966195、0.959110、0.411611、0.430605、0.951681、0.948692。
- mixed N259：0.961005919760×，延迟 +4.05763%，0/6 对超过 5%，没有持续 flag。
- mixed N513：0.963298954215×，延迟 +3.80993%，0/6 对超过 5%，没有持续 flag。S11 先前的 +7.7423% 单次不利观察仍保留，但它没有在本次六对面板中形成持续 >5% 标记。

empty N513 的两个重退化不能被中位数隐藏：第3对 control 3.341645us → candidate 8.118454us，延迟 **+142.94784%**；第4对 3.338415us → 7.752850us，延迟 **+132.23147%**。这些是原始 200 次 batch 的进程结果，未删除、替换或挑选较快轮。

直接解码诊断 CSR 得到：mixed 最大行度11、最大 CTA nnz40，empty 总 nnz0；四例都会执行 shortfast 的正常早返回，不能把这些退化解释成实际执行 staging barrier 的成本。固定 LDS、代码规模、寄存器、进程状态等都可能相关；没有动态计数证据，**本审查不指定 occupancy、cache、HBM、频率或 barrier 的因果解释**。

## 动态语义与首次调用

全部同地址动态输出验证通过，没有缓存旧结构或旧输出的迹象。public8 的 event/仪表 wall/serial call+wait GM 分别为 0.999533、1.022639、1.007780，均无持续 flag。

stage3_56 的 event GM 1.047562×，存在三个持续 flag：deep_dynamic_N127_0 为 0.886587×（4/6），deep_dynamic_N260_0 为 0.870950×（4/6），next_wide_dynamic_0 为 0.912452×（5/6）。仪表 wall GM 1.048293×，两个 flag：deep_dynamic_N127_0 为 0.932242×（4/6）、next_wide_dynamic_0 为 0.942200×（4/6）。serial call+wait GM 1.056608×，没有持续 flag。N127/N260 的路径未改，也不能免除其不利观察；不同计时口径的差异未被确定归因。

cold N40 与 uniform N512 的 200 次 serial steady 分别为 0.999777×、0.997548×，无持续 flag。first call+wait 分别为 1.089142×、1.146616×，但 N512 第6对达到 5.741057×，波动显著。HIP/runtime 初始化、分配和外部 H2D 已分开，未把首次调用异常或外部准备时间当成稳定算子加速。

## 正确性证据及审计器修正

两侧完整门禁含原公开18检查、stage3 的111静态/56动态/90偏移及 stream probes；frontier324、deep312、partial216、14个 order-loss/overflow 数值压力，以及所有冻结自定义面板。静态 PASS 数和 checked launch 数分别统计，不把三次 checked launches 当成三条不同静态 case。有限输出、C guards、重复调用、双精度 CPU 误差参考和 caller stream 由强门禁覆盖；原公开 checker 本身不独立提供完整 finite/guard 检查。所有原始门禁与 frozen 数据维度通过。

审计期间发现两个工具问题，修复均没有改测量原值：

1. 独立 core 审计器错误地把原 public 模板 CMake 与此前正式 Release CMake 等同。现分别严格绑定 formal `16854971592e6722b1649be6b0289bb1d16dc45b116767b82a87d232ab62bd1a` 与 public template `335096051f3da93799c3d7e5df7f8733629add7ee0befc62a1f1df1374fc861c`；prepared 输入仍绑定 formal SHA，全部20 public 文件仍逐字节核验，两侧八目标只允许 target rename 且实际 flags 完全一致。新 proof06 的13176/316/24合成队列通过，37项故障拒绝含 wrongformalCMA/wrongpackageCMA。旧失败材料保留。
2. frozen auxiliary runner 的未 flush header 落在 subprocess 输出之后。保留原 plan、旧两份工具 snapshot 和 raw，新增只读 `audit_barrier_completed.py`，只接受唯一且精确位于末尾的 VERSION 身份；核验 metadata/exit/log SHA/argv/env/source/binary、14进程顺序、全部数据与完整173 core。旧远端 `core_plan_file` 仅作为 provenance，本地明确提供的 core 必须具有相同 SHA。没有挪动或合成 header。新 proof03 的合法末尾 header 与 portable core 通过，52项故障注入被拒；没有执行 fake binaries 或 GPU。

## 可复现入口与交付边界

本地只读命令：

```sh
python3 tools/audit_final_independent.py --directory final-paired/q01-shortfast-20261005 --compare-summary final-paired/q01-shortfast-20261005/paired-results.json --output NEW_CORE_RESULT.json
python3 tools/audit_barrier_completed.py --directory paired-barrier-diagnostics/q01-barrier6-20261005 --core-directory final-paired/q01-shortfast-20261005 --output NEW_AUX_RESULT.json
```

输出路径必须是新文件，工具拒绝覆盖。完整派生证据为 [core 本地独立审计](independent-final-review-local.json)、[aux 本地独立审计](independent-barrier-completed-local-v2.json)、[core CPU proof06](tools/selftests/audit-final-cpu-proof-20261005-06/evidence.json) 和 [aux CPU proof03](tools/selftests/barrier-completed-cpu-proof-20261005-03/evidence.json)。所有48辅助原值、六个比值和每个 raw line/SHA 都在 JSON 中；原始 core 与 auxiliary 三件套原样保留。

当前审计覆盖既有实卡与 gfx906 actual ELF；四架构构建不等于四种设备都已运行验证。日志时间只证明本队列串行，不能证明没有外部 GPU 工作。官方权重与排名未知，不能从自定义样本数量、局部收益或当前 GM 推断获奖概率。没有为换版混入持续退化或把已打开留出重新用于 guard 选择。

正式交付使用保留的553源码及其可复现构建。numeric raw-staging 的机制证据、候选源码和不利结果一并冻结为研发材料；本轮没有具备合理最差保护的默认胜者。
