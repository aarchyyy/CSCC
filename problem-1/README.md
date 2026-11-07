# Problem 1：Qwen2.5-1.5B 大模型端到端推理极致优化

## 2026-11-07：1107 十一向深度融合终极交付版（对齐《第一题_4》BW & 《第一题_3》Z200）

- **最新正式交付目录**：[`../1107最终交付包/261107最终P1交付包/`](../1107最终交付包/261107最终P1交付包/) 与 [`../team_submission/`](../team_submission/)（标准提交压缩包：[`P1_20261107_submission.zip`](../1107最终交付包/P1_20261107_submission.zip)）
- **核心代码 SHA256 指纹**：
  - `submission.py`: `6921871189594600b66753d8d6c0704c182ff5c50c9374b191254cb8ff305a00`
  - `candidate_support.py`: `4e7e981ce5c654d7de162bf02469175831ea038903838d59ce4c35cfe2c3dc18`
  - `native_027.py`: `f1ea4efee5055819072b168f61f91b40b274fae0e633f3d496c7740a7d6d6cb5`
  - `rope_exact.py`: `2697e22ac987a8556beed005fa090dee724707b9acbe4abd00bfa6bbc63a7536`
  - `rope_exact.hip`: `60ef6e2e38513a10f0f8c36507e88ba9a351a68d5fbd24c855d7d3b4c1d7f8fa`
- **四大收官突破**：
  1. **4 路常驻并发 Graph Pool (`PREFIX_GRAPH_LANES=4`) + `queue.SimpleQueue` 动态工作窃取**；
  2. **Decode 专属 0-VRAM QKV 融合与 Gate-Up 视图重绑**（规避 `gfx936` 2D Tile 归约非结合律，100% 保持 0-ULP，每 token 砍掉 84 次 GEMV）；
  3. **单步 RoPE + 12-Head KV-Cache 广播原位写入单核融合 (`rope_kv_update_repeat6_decode_f16`)**（每 token 省去 28 次 Kernel Launch）；
  4. **32.5K 自适应分块预填充 + 中间块 `lm_head` 旁路 + 0 冗余 Mask + `REPLAY_CHUNK=8` Pinned 异步 D2H**。
- **双平台实机 Formal 三轮中位数权威成绩**：
  - **《第一题_4》BW (`gfx936`, 64GB)**：Decode **129.93 tokens/s (4.07x)**，TPOT **11.43 ms (2.75x)**，Prefill **926.01 tokens/s (2.90x)**，TTFT **11.34 ms (2.90x)**，C 集峰值显存 **7229.24 MB (0 OOM)**；A 集单条/批量 **10/10 0-ULP Bit-Exact**，C 集 **4/4 100% 位置匹配率（1.000 >= 0.98）**。
  - **《第一题_3》Z200 (`gfx906`, 16GB)**：Decode **56.36 tokens/s (2.64x)**，TPOT **22.08 ms (2.12x)**，Prefill **359.74 tokens/s (1.78x)**，TTFT **29.19 ms**，峰值显存 **5680.76 MB**。
- **学习与答辩材料**：从 [`study/README.md`](study/README.md) 与 [`study/模拟答辩.md`](study/模拟答辩.md) 开始。

---

## deepseek 2026-10-22：新口径复核与最终包更新

- standard 候选（native `2b5836…` / support `418323…`）通过 44 项门禁 + 3 轮新 eval：10/10、无 OOM；中位 TTFT 40.917 / TPOT 29.431 / Prefill 256.615 / Decode 49.442。
- 对 10-17 同包 baseline 的参考加速：1.244x / 1.646x / 1.244x / 2.399x（跨时段）。
- 最终包已更新为 `CSCC/最终交付包/P1_20261022`：standard 七文件、44 项门禁、3 轮 10/10；`report.md` 版本已改为 `standard-rope-2b5836cd`；旧 legacy 证据移入 `evidence/historical-legacy/`；旧 `2610221800` 归档。
- 证据见 [新口径报告](experiments/new-standard-verify-20261022/README.md)。

## 2026-10-22：优化极限与物理天花板深度分析

完成了针对 GitHub 及第三方开源优化技术（Fused RMSNorm、Prompt Lookup Decoding、PagedAttention、FlashAttention、Gate-Up Concat）在海光 DCU Z200SM_80 (GCN5 / gfx906) 上的实机适配探索与精度边界验证。详见：
* [优化极限与物理天花板深度分析报告](OPTIMIZATION_CEILING_ANALYSIS.md)：包含 HBM2 物理访存带宽模型测算、开源架构指令集壁垒、自研 Fused RMSNorm 算子级 4.10x 提速实测以及 Prompt 6 第 108 步的 1-ULP 精度临界点探测；
* [学习专题：优化极限与深度探索](study/优化极限与深度探索.md)：供学习、代码理解与模拟答辩追问使用；
* 生产代码保持冻结状态，确保 100% 规则兼容与 10/10 绝对通过。

## 2026-10-17：更新兼容性验证

生产目录仍保留 2026-10-11 冻结 RoPE，默认 `TOKEN_SEMANTICS=legacy_baseline`，本轮未安装新候选。官方更新修复首 token 遗漏、首 EOS 停止、参考来源校验和 TPOT 计数，旧默认语义不能原样通过新版参考。默认 standard 的独立候选已通过 44 项输出/配置门槛和三对完整新版评测，见[验证结论与使用说明](experiments/update-audit-20261016/delivery-standard-rope-20261017/README.md)、[完整报告](experiments/update-audit-20261016/delivery-standard-rope-20261017/validation-report.md)及[候选 ZIP](experiments/update-audit-20261016/delivery-standard-rope-20261017/standard-rope-candidate-20261017.zip)。候选完整七文件必须配套使用，新旧入口 SHA 相同，不能只看 submission.py 区分版本。

下文 10 月 11 日成绩属于旧生成语义与旧 TPOT 口径，不能与新版数值直接计算增益；旧 `submission/run.sh` 用于复现历史版本。`active-version.json` 仍如实记录原生产版本。

## 历史：2026-10-11 冻结交付

当前采用并冻结RoPE版本，入口SHA前缀69218711；最后一轮验证及正式目录验收通过，性能优化收尾。

[当前交付包](交付包/verified-rope-69218711/submission/README.md)包含完整七文件生产源码/库、一键原评测入口、三轮全部结果、独立复核及原始归档。三轮中位：TTFT39.522326ms、TPOT27.573472ms、Prefill265.672622tokens/s、Decode50.339229tokens/s，相对本轮新测027的Decode提高3.19%。当前状态见[active-version.json](active-version.json)，完整过程见[实验总结](../../第一小题/实验/20261011-final-validation/README.md)。

[原027包](交付包/verified-027d8596/submission/README.md)及报告是历史回滚版本，完整保留；旧batch-fix-package也仅为历史材料。新版本技术报告待后续对话更新，不把旧report当作新版报告。第二题新账号18/18基线已在10月8日完成，本轮未扩大第二题优化。

运行使用 `bash submission/run.sh --submission submission`。复制或上传必须包含完整生产文件，不能只传submission.py。性能测量请独占GPU；以比赛提供脚本统计为准，不混用quick或最快轮。

学习从 [study/README.md](study/README.md) 开始，包含按节点的学习路径、知识清单、当前源码导读、练习与自测、模拟答辩和学习记录；锚定当前已验 RoPE 版本，不改正式提交。
