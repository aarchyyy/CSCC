# 第二题交接：续轮完成，仍保留 p4

2026-10-03。正式 `第二题/测试代码/solution_template.hip` SHA256 **9ce92a56bc4fe9202508806f60088de052849bd2d506d3fa1f5125014d956f38**，本地正式源码、冻结control、实卡控制及最终best相同，未换版。CMake SHA **16854971592e6722b1649be6b0289bb1d16dc45b116767b82a87d232ab62bd1a**，默认Release；每个计时入口双方同flags，无fast-math。Group32×Rows8/256线程，对齐且N≤256且N%4==0时float4+p4；其他Regs2/8，size_t、fp32、原p次序和stream保持，无状态或额外分配。fused mask仍未实现。

最新证据根 `experiments/next-round-20261003-085852/`：优先读 RESULTS.md、RUNBOOK.md、results.json、run-config.json、selection-before-holdout.json。候选差分/SHA、28项生成器/spec/manifest、日志/实际命令/退出码、静态assembly/反汇编、独立复核与回滚材料均在此目录。

本轮恰好三个独立候选：Group64×Rows4仅改float4组织；Regs8+p2/p4仅改N>256标量预载。初筛50次均公开18/18及扩展正确；p2/p4调优20项1.591×/1.702×，公开N512却慢12%–22%，淘汰无条件版本，没有足够跨样本fallback依据，不按用例分派。VGPR24→42→64，spill/private报告0；独立B负载组已在相同源码/相关flags的单gfx906检查构建中确认，不是实测occupancy或带宽证明，未从计时multiarch binary提取。

唯一入围Group64在留出打开前冻结，控制/候选交替各三轮独立进程×200、warmup5。相对p4：公开原入口1.04246×，公开precision1.04653×，调优0.99713×，留出0.97451×。公开precision逐轮1.03583/1.05345/1.04659×，未达5%整体门槛；t18完整block N256及留出N32密行、N128不完整block三轮持续慢5.47%/15.59%/8.66%。因此拒绝；没有看到留出后改guard，不生成组合。

公开动态serial call+wait0.99612×；扩展1.01129×聚合含第3轮控制延迟尖峰，逐轮1.00809/0.99989/1.22062×，未证明稳定改善。扩展N65/777走未修改标量路径，异常不能解释为Group64收益。公开静态serial另1.08070×，不替换冻结的precision验收指标。原值全部保留。

所有候选63静态/32同地址动态、9偏移、三组非默认/延迟/双stream、finite、C哨兵/重复调用、guards、空CSR/K0、重复乱序、负值抵消和超长行通过；20调优全矩阵验证通过；最终两版各8留出guarded通过，六次run_all各18/18，动态每次event/独立serial调用输出均核验。20本地保护文件及远端原包/自定义manifest通过，14公开bin不改/不重生成。

N40已做有界诊断：同一p4包装器单文件约11.88μs，六文件约18.66–18.73μs，不论是否先正确性检查。已证实进程内工作负载条件影响，未确定底层缓存/频率/分配原因，不归为舍入。前轮21→12与20.123→18.382两个口径保留，详见 n40-results.json。

卡Z200SM_80/gfx906/wave64/64CU，DTK25.04 dcc24.10/clang15，CMake3.26.3。本轮container `/root/private_data/cscc-p2-next-round-20261003-085852`，host `/work/home/scnros34z4/cscc-p2-next-round-20261003-085852`。连接工具自动发现Pod，不固定Pod名，不安装组件、不并发性能任务。`versions/p4_control/测试代码/`和`best/`为保留版本。结束GPU空闲。

外部H2D/poison及进程/module冷启动在计时外；动态serial是同帧重新poison后的第二次完整ns_spmm调用+stream等待，包含host dispatch、不含event API。各面板分开汇总，5%仅工程阈值，无官方权重或奖项推断。

源码包 `交付包/ns-spmm-source-20261003-next-round.zip`，不含bin、编译产物、原始日志或凭据。本轮 `control/`保留原源码/CMake/旧README/HANDOFF；`best/`仍为p4，正式源码不需回滚。前轮p4升级和队友审计证据在 `teammate-audit/20261003/reproduction/`，旧vector4回滚在其 `previous-best/`；首轮记录在 `experiments/20261003-113747/`，均未覆盖。

两次工具错误已保留失败日志并以新标签修正：N40包装器结构计数在计时前退出，静态检查把DTK bundle当ELF退出；最终验收exit0。解析器正确性标记归属及outer/remote日志去重修正见 parser-validation.json，性能原值未改。

本轮已按预算结束，不继续搜索、不写PDF或答辩。其他卡、官方隐藏集、融合、冷启动和应用H2D端到端未验证。若另开新轮，应针对宽N收益/退化收集硬件证据并冻结新的留出集；本轮已暴露留出不能再充当独立验收集。
