# 第一题 study：从生成一个 token 到解释 1101 六向融合终极优化

这套材料供你逐步学习、读代码和准备最终答辩。每个节点都有先备知识、源码入口、动手任务和通过标准。学习目标是自己能清晰讲出“数据怎样流动、代码为什么这样写、实测证据支持什么”，而不是死记硬背。

## 学习对象（锚定 2026-11-01 终极交付版）

更新于 **2026-11-01**，全面对齐赛题组最新发布的《第一题_3》评测标准与《4_提交规范.md》。标准交付包位于 [`team_submission/`](../../team_submission/)，完整文件 SHA-256 清单见 [`source-manifest.json`](../../team_submission/submission/source-manifest.json)：
- `submission.py`：`6921871189594600b66753d8d6c0704c182ff5c50c9374b191254cb8ff305a00`
- `candidate_support.py`：`fb80c0ff9b59094c8ac3456f64e3b3ab1170ac3aee84f00ef5b595cb1d386ecd`
- `native_027.py`：`bd8b9845766b22bc871f2c0e4ead8980a5fbaa29225f2214504ca13572855c4e`
- `rope_exact.py`：`187bf05a45bbb374cbd7376e81dde471e8228e8bf605a1319749594528845269`
- `kernels/rope_exact.hip`：`60ef6e2e38513a10f0f8c36507e88ba9a351a68d5fbd24c855d7d3b4c1d7f8fa`

实际调用链路为：
[`submission.py`](../../team_submission/submission/submission.py) → [`candidate_support.py`](../../team_submission/submission/candidate_support.py)（注入 0-VRAM Gate-Up 打包、Bit-Exact RoPE、Fused Add-RMSNorm、SiLU-Mul、W8A16 量化储备） → [`native_027.py`](../../team_submission/submission/native_027.py)（双路常驻 HIP Graph 容量 300、`REPLAY_CHUNK=8`、Pinned Host 非阻塞 D2H、`queue.SimpleQueue` 动态工作窃取、32.5K 分块 Prefill `lm_head` 旁路与 0-Mask）。

在海光 DCU Z200SM_80 上，《第一题_3》官方 Formal 三轮完整评测中位数成绩（见 [`results_submission_formal.json`](../../team_submission/evidence/results_submission_formal.json)）为：
- **状态**：`PASS`（A 集单条 10/10 0-ULP，A 集批量 10/10 0-ULP，C 集长文本 100% 匹配，0 OOM）
- **Decode 吞吐**：**56.36 tokens/s**（相对官方分块基线 21.38 tok/s 提升 **2.64x**）
- **TPOT**：**22.08 ms**（Quick 模式 **21.76 ms**，相对官方基线 46.85 ms 加速 **2.12x**）
- **Prefill 吞吐**：**359.74 tokens/s**（相对官方基线 201.75 tok/s 提升 **+78.3%**）
- **TTFT**：**29.19 ms**（Quick 模式 **28.25 ms**，相对官方基线 47.09 ms 缩短 **38.0%**）
- **C 集进程峰值显存**：**5680.76 MB**（净省 1.37 GB，远低于 16GB HBM2 红线）

## 从哪里开始

1. 先读 [学习路径](学习路径.md) 的节点 1~8，按顺序推进。
2. 每个新术语查 [知识清单](知识清单.md)。
3. 读代码时结合 [`team_submission/report.md`](../../team_submission/report.md) 与 [源码导读](源码导读.md)，按真实函数调用顺序追踪。
4. 完成代码与指标节点后重点演练 [模拟答辩](模拟答辩.md)（含 28 道评委高频追问与白板推演）。
5. 深入理解极限性能与数值边界请读 [优化极限与深度探索](优化极限与深度探索.md)。
6. 用 [学习记录](学习记录.md) 自检掌握进度。

## 完成学习的验收标准

- 能从 `create_runner` 开始，沿源码追踪短文本（双路 HIP Graph + 动态工作窃取）与 32.5K 长文本（分块 Prefill + `lm_head` 旁路 + 0-Mask）两条执行轨。
- 能解释为什么《第一题_3》统一为 `standard` 生成语义（Prefill 产出第 1 个 token，最多 255 步 Decode 凑满 256 预算）以及为什么 `PREFIX_GRAPH_CAPACITY` 必须扩至 300。
- 能解释 `REPLAY_CHUNK = 8` 如何消除短句 EOS 后无效 Replay，以及 Pinned Host Buffer 如何消除同步 `.item()` 气泡。
- 能解释 0-VRAM Gate-Up `.narrow()` 视图、64-lane 蝶式规约 Add+RMSNorm 与位级 Exact-RoPE 如何同时保证极致提速与 0-ULP 逐位对齐。
- 能用 Roofline 模型推导 3.086 GB 权重在 22.08 ms 下的有效带宽（~140 GB/s，达硬件可持续总线极限的 85%~90%）。
