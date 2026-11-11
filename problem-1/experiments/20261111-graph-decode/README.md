# Graph Decode 优化实验

`baseline/` 是既有 QKV 完全融合实验候选的冻结副本，不是正式交付版。`baseline/report.md` 内容为修复版历史报告，不能作为本候选的成绩证明。

`evidence/qkv_formal3_098.json` 是 BW 上 0.98 临时练习策略三轮结果：A 单条和批量每轮均 10/10，C 四条位置匹配率 1.0，无 OOM。正式阈值仍待发布。`qkv_paired_summary.json` 为两组各两轮的交替 B 集消融，完整 token 序列留在本地原始实验目录；`b_all_baseline_diagnostic.json` 是独立诊断记录，并非官方 B 参考。真实 QKV NaN/Inf 注入结果见 `qkv_real_nonfinite_probe.json`。

后续只在独立副本优化，必须保留 EOS 后同块已执行步骤的有限值检查、实际耗时与正确性检查，完成验证和备份后才推进下一项。

`packed_candidate/` 在 QKV 基线上将 Graph Decode 的 token 和非有限标志合并传输。`packed_probe.json` 记录真实 Graph 的模拟模型 NaN、Inf 和 EOS 过冲注入；`evidence/packed_formal3_098.json` 记录 0.98 练习策略下三轮 A/B/C 门禁通过，A 单条/批量与 C 均为 1.0，无 OOM。

四轮交替消融见 `evidence/packed_paired_b.json`。对照与候选分别两轮，B 单条和批量 token 均完全相同；Decode 中位数 142.2364 → 141.9605 token/s，TPOT 10.1968 → 10.3089 ms，TTFT 11.3938 → 11.5819 ms，Prefill 921.5636 → 906.6635 token/s。样本有限，不能断言小幅差异稳定；没有观察到收益，因此不作为提速版采用。

`paired_chunk.py` 使用同一 QKV Graph 交替比较 REPLAY_CHUNK 8 与 16，原始结果见 `evidence/chunk_paired_b.json`。B 单条和批量 token 完全一致；Decode 中位数 142.0762 → 142.0531 token/s，TPOT 10.2505 → 10.3369 ms，未见收益，因此不采用 16。该筛查不替代正式正确性门禁。

`profile_qkv.py` 对真实 QKV 四通道 Graph、B 集前四条执行设备事件诊断，结果见 `evidence/qkv_profile.json`。四条均生成 256 token，四条均走 Graph。输出中多个矩阵乘类事件各出现 28,560 次，另有 PostGSU 和 RMSNorm 等事件；仅根据内核名不能准确映射每个模型层操作。该值为 profiler 记录的累计设备时间，受多流重叠和剖析开销影响，不是墙钟占比，不作为评分或加速比。

`profile_linear_shapes.py` 用相同数据类型和单 token 线性层形状的合成张量逐项捕获 Graph，每项回放五次。结果 `evidence/linear_shape_profile.json` 显示，gate/up 投影和 down 投影的主内核名称分别与上述真实剖析前两项一致；QKV、attention output 也各匹配一个高频内核。名称匹配是诊断线索，不是运行时调用链证明；合成单流计时不能用于推断模型端到端收益。

`paired_lanes.py` 在同进程和同一套六条已捕获 Graph 上交替使用前四条或全部六条，ABBA 各两轮，见 `evidence/lanes_paired_b.json`；四轮 B 集单条与批量输出均相同。四通道→六通道中位数：Decode 133.5277→136.8219 token/s（+2.47%），TTFT 11.3402→11.5737 ms，TPOT 10.2030→10.4069 ms，Prefill 925.9100→907.2318 token/s。单条理论上同走第一条 Graph，但存在约 2% 波动；两轮不足以证明吞吐差异稳定。六通道完整 Decode 捕获约 395.2 秒、Prefill 捕获约 113.5 秒，本次实验不构成四通道与六通道分别独立初始化成本的对照。仅为筛查，不作为已验收方案。

独立进程八轮复测 `paired_lanes_repeat.py`（ABBA BAAB，四通道与六通道各四轮）和日志见 `evidence/lanes_repeat_b.json`、`evidence/lanes_repeat_b.log`，进程退出码 0。B 单条及批量输出在八轮完全相同。四通道→六通道中位数：Decode 142.0151→136.6286 token/s（-3.79%）、TTFT 11.5055→11.4607 ms、TPOT 10.3418→10.3585 ms、Prefill 912.6077→916.2012 token/s。六通道第一轮 146.253、后三轮约 136.6 token/s，存在波动；复测未复现首次 +2.47%，因此不采用六通道。不对正式数据或其他设备外推。

`mlp_gemv_probe.hip` 是 gate/up GEMV 与 SwiGLU 融合原型，其源码后来复制到隔离整网候选。`mlp_gemv_probe.py` 使用原始模型第 0 层权重（文件 BF16，加载为 FP16）和一组合成输入，在单流 Graph 上进行 ABBA BAAB 共八轮、每轮 100 次回放。结果见 `evidence/mlp_gemv_probe.json`：现有方案与原型的每次回放中位数为 0.148842→0.089210 ms（约 -40.1%）；8,960 个输出有 14 个数值不同，最大绝对差 0.0001220703125，均有限。这是算子筛查，不能直接推断整网性能或正确性。

`mlp_candidate/` 为独立整网接入候选：运行时从 HIP 源构建，并在兼容的单 token FP16 MLP 分支启用，其余情况回退原实现。`mlp_a_gate.py` 使用题包的输入身份核验、输出验证和 A 集严格判定：BW 上 A 单条和批量各 10/10、两者输出一致，环境指纹差异为空；Graph 构建期间记录 134,400 次 Python 捕获调用（不是实际回放内核次数），证据为 `evidence/mlp_a_gate.json` 和 `.log`。这是 A 集初筛，不证明 C、异常门禁或正式验收。

`evidence/mlp_formal3_098.json` 和 `.log` 使用官方评测器的三轮模式与题包 0.98 练习策略，状态 PASS，A 单条/批量每轮 10/10、C 每轮四条位置匹配率均为 1.0、无 OOM、环境指纹差异为空。中位数 TTFT 11.3364 ms、TPOT 8.3089 ms、Prefill 926.2229 token/s、Decode 169.3340 token/s；C PyTorch 进程峰值约 5797.74 MiB。此前 QKV 候选独立三轮的 Decode 中位数为 142.0912 token/s，两次并非交替对照，不能把差值作为稳健加速比。练习 C 阈值不代表正式阈值，异常注入和交替消融尚待验证。

`mlp_real_nonfinite_probe.py` 在临时插桩副本中，将实时设备标志捕获进真实模型 Graph，在真实融合 MLP 的 Decode 投影后注入 NaN 或 Inf；正常输入成功生成，两个异常均由 Graph Decode 有限值检查触发 `FloatingPointError`，退出码 0。见 `evidence/mlp_real_nonfinite_probe.json` 和 `.log`。它检验具体注入位置，不证明所有非有限场景或 EOS 过冲路径。

另运行 `probe_packed.py mlp_candidate/submission/native_027.py`，对候选的真实 Graph 执行代码使用模拟模型注入，结果 `evidence/mlp_native_nonfinite_probe.json`：正常值通过，prefill NaN、decode NaN/Inf、EOS 后同块过冲 NaN 均报错，捕获的 prefill 非有限标志和回放异常检查通过，退出码 0。此项为模拟模型测试，与前述真实模型注入测试分别记录。

`paired_mlp.py` 将同一 QKV 模型与同一权重用于 MLP 候选和原 MLP 两套 Graph，按 ABBA BAAB 顺序交替八轮、每组四轮，结果 `evidence/mlp_paired_b.json` 与 `.log`，退出码 0。中位数（原 MLP→候选）：TTFT 11.4239→11.5658 ms（+1.24%）、TPOT 10.2119→8.3680 ms（-18.06%）、Prefill 919.1279→907.8508 token/s（-1.23%）、Decode 137.7437→169.2165 token/s（+22.85%）。两组内部单条/批量输出各自稳定，组间 B 集第 3、5 条不同，单条和批量均分别在从 0 开始的第 136、68 个输出 token 首次分叉；两条长度均为 256。B 集当前用于性能及结构检查，不能据此将组间不同等同于违反 A 集严格规则；但这是真实数值差异，不可宣称逐 token 与原 MLP 全部一致。仅有 10 条公开 B 样例，不外推正式成绩。

`mlp_entry_candidate/` 是基于上述候选的工程入口副本，增加 `run.sh` 自动编译 MLP 源码以及源文件、二进制、架构核验；直接 `create_runner` 且尚无构建产物时仍可在临时目录构建。以隔离的官方工作副本和 0.98 练习策略，执行 `bash run.sh --policy ...` 三轮：退出码 0，A 单条/批量每轮 10/10、C 四条每轮位置匹配率 1.0、无 OOM，环境差异为空。三轮 Decode 分别为 168.9744、185.8987、186.0780 token/s，中位数 185.8987 token/s，存在轮次波动，不能与之前其他进程的值当成交替消融。入口源码和 BW 测试源码的 SHA-256 核对一致。结果、日志和构建哈希分别为 `evidence/mlp_entry_formal3_098.json`、`evidence/mlp_entry_gate.log`、`evidence/mlp_entry_build.json`。正式 C 阈值未公布，该工程副本仍不是最终提交包。

`mlp_direct_entry_probe.py` 在无 MLP 预编译产物的临时副本上直接调用 `create_runner`，关闭 Graph，仅以一条 A 样例生成 4 个 token，确认临时源码构建和内核调用，4 个 token 与参考一致；退出码 0。记录见 `evidence/mlp_direct_entry_probe.json` 与 `.log`。这是入口烟雾测试，不能替代三轮完整门禁。
