# 第二阶段初筛：宽 N 双 float4 p1 值得优先验收，标量相邻四输出不能无条件替换

六候选均通过公开测试及 86 静态/48 同地址动态扩展验证；性能为 50 次、单轮初筛，尚无五轮独立进程配对、全新留出和完整动态性能验收。本阶段没有正式 winner。当前最有希望的通用组件是 **dual4_p1**：两个公开 N512 同时改善，16 个 matched wide 样本全部改善，短 N 和非整四宽 N 继续原路径。滚动 p2 是局部 Pareto 候选，公开均匀宽 N 的退化需要解释与保护。邻接标量四输出只在部分长尾样本有益，不能全局进入默认。

完整原值与出处见 [screen-summary.json](screen-summary.json)；分析器只接收自身 `.exit=0` 的版本子日志，排除外层组合日志。公开单文件三位小数、precision 多文件和各自定义 panel 分开。过去的 20 调优/8 留出已暴露，本轮 `regression-tuning` / `regression-holdout` 都仅是回归资料；本轮新增 12 例验收 holdout 未在这些 phase2 日志中运行。各种 panel 的无权几何均值不代表官方权重。

## 改动和安全边界

`adj4_p1/p2/p4` 仅替换 N≤256 中不满足现有 float4 guard 的 fallback：Group32×Rows8，128 列 tile，每 lane 四个相邻标量输出；每分量独立边界检查，分别采用原 p 循环、两项或四项加载调度。小 N 对齐整四 float4+p4、所有 N>256 的 Regs8 保持原实现。

`dual4_p1/rollp2/csrp2` 仅增加 **N>256、N%4==0、B/C基地址16字节对齐** 的新路径：Group32×Rows8，256 列 tile，每 lane 两个 float4 累加器，列起点相距128；两个输出组分别检查，CSR ci/value 只扫描一次。p1 每项读两个 float4；rollp2 预载两项 CSR，先消费一组四列的两个 p，再消费另一组；csrp2 只把两项 CSR 地址/权重留在前方，先消费 p0 的两组再消费 p1。每个输出按原 p 次序累计；N非整四和任何偏移继续原标量路径。源码是 [candidates/](candidates/) 六个对应 `.hip` 文件，未采用输入缓存、统计、额外 launch 或 allocation。

## adj4：长尾局部改善，密行/短行明显退化

新 tuning16 的控制相对候选几何速度比分别 **0.8402/0.8532/0.8575×**，tails54 为 **0.8857/0.9958/1.0365×**。这两组不能揉成一个指标：tails 中大量原路径不变的 N 会稀释 fallback 的退化；更多 p 预载也没有普遍补偿列布局成本。

同输入 tails 的例子，控制/p1/p2/p4 event precision μs：N127 密行 seed1 **163.903/242.009/188.703/177.720**，N129 密行 seed1 **165.719/247.412/199.006/182.628**；N255 密行 seed1 **173.258/346.330/329.795/320.973**，即便 p4 仍慢约85.3%。相反，N127 多档长尾 seed1 **1458.948/1693.285/751.832/546.480**，p4 快约2.670×；N255 多档长尾 seed1 **1459.263/1728.297/783.817/601.344**，p4 快约2.427×。N127 短行 seed1 **9.651/13.757/11.325/11.251**，三候选都慢。

新 tuning 也复现坏方向：`mt08_n255_dense` 控制 **216.477 μs**，p1/p2/p4 **455.306/462.189/452.404 μs**；`mt05_n127_dense` **153.597→308.154/295.137/292.110 μs**；N129 block **141.142→259.885/258.550/245.738 μs**。因此“每 lane 四个相邻标量输出自然弥合尾部断层”已被这组无条件实现否定。长尾局部优势仍值得保存为后续负载组织/合作读取的对照，不值得按当前实现直接替换所有 fallback。列映射改变了单条标量 load 的 lane 地址集合、输出 tile 和每 CSR 项指令组织；没有 counter，不能仅把退化归于某一层 bandwidth。

来源：[adj4_p1 tails](logs/adj4_p1-phase2-tails.log)、[p2 tails](logs/adj4_p2-phase2-tails.log)、[p4 tails](logs/adj4_p4-phase2-tails.log) 及对应 `phase2-tuning.log`。公开原入口六项几何速度比分别 **0.9992/1.0074/1.0007×**；公开已用到的正常路径基本没有改变，故接近1合理，不能用这些公开值证明新的 fallback 有效。

## dual4_p1：同时改善公开两个 N512，当前优先级最高

公开 precision：uniform512 控制 **1008.464→896.777 μs**，**1.125×**；extreme512 **137.149→119.040 μs**，**1.152×**。原公开独立进程入口分别约 **1009→896 μs** 和 **137→119 μs**，两个口径方向一致。原入口六项几何速度比 **1.0435×**；precision 六项 **1.1264×** 包含另述的 N40 历史效应，不能全归于双 float4。仅作为解释用、没有更改既定主指标的另外五例 precision 比值几何平均为 **1.0541×**。

新 tuning16 几何速度比 **1.1747×**；N384 密行 **436.032→234.448 μs**（1.860×），N512 密行 **609.376→492.278 μs**（1.238×），N768 短行 **67.107→50.090 μs**（1.340×），N1024 多档长尾 **4576.845→1120.793 μs**（4.084×）。N257/513/777 等非整四仍保持原 Regs8，接近控制而非获得新收益。

Matched wide16 几何速度比 **2.2885×**，最小比值 **1.1362×**。M系列在 K2048/degree205 下，M512/1024/2048 控制 **751.945/859.580/1006.441 μs**，变为 **215.078/392.803/885.788 μs**，速度比 **3.496/2.188/1.136×**；已避免 phase1 无条件标量 p2/p4 在 M2048 的翻转。行序 scattered/interleaved/grouped 控制 **4774.602/4628.327/4881.616 μs**，变为 **1119.587/1132.841/1162.086 μs**，各快约4.09–4.27×，不依赖公开重行集中排布。全局列重标号 identity/random 为 **90.493/91.360 μs**，相对控制约3.91–3.92×。

过去28例回归的两 panel 为 **1.3207× / 1.5514×**，没有初筛超过5%的坏样本；本轮 tails 的 N511 短行 seed1 **23.238→24.301 μs**（慢4.58%）没有命中新路径，需在最终控制配对中区分噪声/进程历史。没有证据允许跳过最终五轮、全新留出、偏移/stream 和完整动态调用验收。

来源：[dual4_p1-phase2.log](logs/dual4_p1-phase2.log)、[tuning](logs/dual4_p1-phase2-tuning.log)、[wide](logs/dual4_p1-phase2-wide.log)、[tails](logs/dual4_p1-phase2-tails.log) 及两个 `phase2-reg-*.log`。

## rollp2 与 csrp2：保留局部响应面，不能由总体均值决定分派

`dual4_rollp2` 新 tuning16 **1.2059×**、wide16 **2.5760×**，强于 p1 的总体自定义响应；N1024 多档长尾 **762.070 μs**，比 p1 的1120.793 μs再快约1.471×。matched wide 的 M512/1024/2048 为 **192.998/365.414/1052.988 μs**：小 M 快，但 M2048 相对控制慢4.63%。公开 uniform512 **1059.033 μs**，相对控制慢约 **5.01%**，原独立入口也约1059 μs，当前是需关注的实质坏方向；公开 extreme512 **123.543 μs** 仍快1.110×。所以新 tuning 排名第一并不等于默认优于 p1，更不能只按 N512 打开滚动预载。需要更多邻近 M/K/degree/seed 及当次可靠属性证明可泛化的保护条件，或研究更低成本的编译调度。

`dual4_csrp2` 新 tuning16 **1.1985×**、wide16 **2.3831×**；N1024多档长尾 **849.919 μs**，介于 p1 与 rollp2。公开 uniform512 **982.393 μs** 仅1.027×，明显弱于 p1；extreme512 **118.953 μs** 约1.153×，与p1接近。matched M2048 **976.057 μs** 约1.031×，尚未翻转。过去回归中的 `t02_n32_short` 控制 **5.456→8.470 μs**，慢55.2%，但 N32 路径没有修改，不能立即以宽Nguard“修复”这条历史效应；必须保持异常原值并在配对进程/平衡文件顺序中重查。tails 未改路径的 N127短行也有 **9.651→10.259 μs**（慢6.30%），同样需分离。

rollp2/csrp2 的未来用途是 Pareto 组件或调度实验对照，当前不能通过混入更多有利自定义样本掩盖公开均匀例或未改路径异常。来源为对应 [rollp2公开](logs/dual4_rollp2-phase2.log)、[csrp2公开](logs/dual4_csrp2-phase2.log)、`phase2-wide.log`、`phase2-tuning.log`、`phase2-reg-tuning.log`。

## 实际机器码支持向量 load 与低资源设计；旧提取工具失败需单独保留

实际计时 `test_spmm` 的首测完整副本及其 SHA 已保存。旧提取工具使用 `llvm-objcopy --dump-section SECTION=FILE INPUT`，漏写独立 OUTPUT，导致 objcopy 原地重写构建 EXE，末尾 hash检查失败，六目录 **extract.exit 均为1**。这发生在测时后，源码和正式版本没有修改。失败记录不能标成成功；修正工具用冻结副本与显式独立临时 OUTPUT，并在 `VERSION-verified` 新目录重提取/证明后恢复首测 EXE，旧目录不覆盖。

本地独立只读 ELF section解析已验证六个首测副本 SHA 等于其 `input-sha256.txt` 首条；其中 `.hip_fatbin` 逐字节等于旧 raw，每版本两个 gfx906 payload 逐字节等于旧 CO。因此下面资源与 ISA 的原字节关系已有独立证据，远程正式 `-verified/recovery-proof.json` 全链记录尚待执行完成。[LLVM15文档](https://releases.llvm.org/15.0.0/docs/CommandGuide/llvm-objcopy.html) 说明省略 OUTPUT 会原地修改 INPUT，dump 文件不会禁用正常复制编辑；这是工具错误，不能归咎于候选。

新核的 VGPR/SGPR 分别为 adj4 p1 **21/20**、p2 **28/22**、p4 **40/26**；dual4 p1 **31/20**、rollp2 **34/22**、csrp2 **37/22**。LDS/private以及显式VGPR/SGPR spill字段均为0。宽 N 原 Regs8 为24/30；相比 phase1 p2的42/34、p4的64/40，双float4三个设计确实限制了静态资源增长，但不能直接认定动态 occupancy 高低已测得。

dual4_p1 ISA 已有稠密 B `global_load_dwordx4`，不是仅 CSR vector load：完整两组输出的循环读取两个float4，单组尾tile另有一个load分支。整个 kernel 的静态 global-load/x4/wait/FMA 数为 **8/3/10/12**；rollp2为 **18/9/17/36**，csrp2为 **14/7/14/28**，均包括替代分支和 p 尾循环，不能当每项动态次数。adj4 p1/p2/p4为 **7/0/10/4**、**17/0/12/12**、**25/2/11/20**；adj4 p4两个x4对应CSR四项批读，任意不整四的B stride并未被不安全强制float4化。

各 `codegen-actual/{adj4_p1,adj4_p2,adj4_p4,dual4_p1,dual4_rollp2,dual4_csrp2}/resource-summary.json` 与同目录 raw/disassembly/notes 保留完整证据。向量指令减少不证明 HBM 字节减少；没有动态计数，也不应将31→34 VGPR的3个寄存器差直接写成公开 uniform512 的唯一退化原因。

## N40及后续验收

六候选都保持公开 N40 的对齐 float4+p4路径不变。原独立入口六者均打印 **12 μs**；precision 控制 **18.758 μs**，adj4 p1/p2/p4 **19.997/11.734/18.909 μs**，dual4 p1/rollp2/csrp2 **11.949/18.886/11.424 μs**。交替出现12和19μs不会证明 fallback 或宽N设计有收益。双float4 p1真正值得优先验收的依据是两个公开 N512、matched M/K/degree/行序/列重标号与新 tuning 的一致正方向，不是 N40 的有利进程历史。

下一步应冻结待验收源码/guard/SHA与协议，完成平衡先后至少五轮×200、固定precision并平衡文件顺序、公开原入口、完整serial动态调用及全新留出。adj4三版不作为全局替换；rollp2/csrp2保留局部候选和失败边界。此报告仅排序后续验证优先级，不宣布换版，不编造官方权重或获奖概率。

最终状态更新（2026-10-04）：十份首测binary的*-verified恢复proof已完成，早期待恢复字样为阶段历史；原失败extract.exit1仍保留。见final-codegen-review.md与codegen-actual/*-verified/recovery-proof.json。
