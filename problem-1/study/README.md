# 第一题 study：从生成一个 token 到掌握 20261122-v4.2 全链路优化

本套材料供逐节点学习、对照真实源码走查数据流，并准备最终答辩。每个节点均绑定当前交付仓库 [`team_submission/`](../../team_submission/) 与 [`P1终极融合交付_20261122.zip`](../../P1终极融合交付_20261122.zip) 的实际文件、行号与实测 JSON 证据。

## 学习对象（锚定 2026-11-22 v4.2 审计修复版）

完整源码 SHA-256 清单见 [`source-manifest.json`](../../team_submission/submission/source-manifest.json)：
- `submission.py`：`6921871189594600b66753d8d6c0704c182ff5c50c9374b191254cb8ff305a00`
- `candidate_support.py`：`755b591368745bec193db85c4e854045d26d8e5c438a91480a8d6cd85c6198a7`
- `native_027.py`：`1c2f477a01ce27d13938925802edaf5364422f62cdbafec3e69481dca03c9f64`
- `smallwidth_qkv.hip`：`f5b943eac5a0465c2db5eba6d099c633f0054bdde56ed4768a387faa70d44ded`
- `smallwidth_qkv.py`：`c280585d39b3d696a8223b0fd4a7862c160f9a05e9ef51b6ee51315038c39789`
- `logits_reduce.hip`：`bab34fd8c0fe2cade0b4b96b6f43e3ee7fb4ad737e7ed492f18a6fa7a8cbbb37`
- `kernels/rope_exact.hip`：`e8f05cf6e673ba715bcb7576632b81978aa9b4b15c98c1813da66b14a981afc7`
- `rope_exact.py`：`a92bd8deb9d6f2811f820899946e588cad182f5daf83200872b197a53e183af4`

真实执行调用链：
[`submission.py`](../../team_submission/submission/submission.py) → [`candidate_support.py`](../../team_submission/submission/candidate_support.py)（校验源码/动态库哈希与合规环境变量，针对 `gfx936` 编译加载 `smallwidth_qkv.hip` 与 `logits_reduce.hip`、非 `gfx936` 自动降级及直接入口自动 JIT，显式替换 `Qwen2SdpaAttention.forward`、`Qwen2DecoderLayer.forward`、`Qwen2MLP.forward`、`Qwen2RMSNorm.forward`、`Qwen2RotaryEmbedding.forward` 与 `lm_head.forward`） → [`native_027.py`](../../team_submission/submission/native_027.py)（2-Head 16-Slot 共享 KV 池与跨线程独立槽位隔离、4 路图内 H2D `PrefillGraphBank`、单图位置无关解码、`B=1..16` 共享权重批解码、UVA 锁页主机直写、`REPLAY_CHUNK=1` 零过冲以及 `C` 集 8K–32.5K `1024` 分块安全轨）。

在海光 DCU BW（`gfx936`，80 CU，64 GiB HBM2e，DTK 25.04）实机上的练习策略自测成绩（`practice_policy.json=0.98`，正式 `evaluation_policy.json` C 阈值为 `null`）：
- **独立三轮练习评测中位数**（[`ultimate_full3.json`](../../team_submission/evidence/ultimate_full3.json)）：**TTFT `5.6250 ms`**、**Prefill `1866.66 tok/s`**、**Decode 批吞吐 `1903.00 tok/s`**、**TPOT `4.4548 ms`**、长上下文进程峰值已分配显存 **`5916.64 MiB`**（无 OOM，`A` 单/批各 `10/10 exact`，`C` 位置匹配率 `1.0`）。
- **同模型 8 轮 `ABBA BAAB` 配对测试**（[`paired_ultimate.json`](../../team_submission/evidence/paired_ultimate.json)，对照 `13deb1b`）：TTFT **`10.8794 -> 5.7997 ms`（`-46.69%`）**、Prefill **`965.13 -> 1810.43 tok/s`（`+87.58%`）**、TPOT **`7.4370 -> 4.6135 ms`（`-37.97%`）**、Decode **`242.40 -> 1843.83 tok/s`（`+660.67%`，`7.607x`）**。
- **独立 `run.sh` 重编译三轮复测**（[`smoke_verification.json`](../../team_submission/evidence/smoke_verification.json)）：退出码 `0`，TTFT **`5.6321 ms`**、Prefill **`1864.30 tok/s`**、Decode **`1903.52 tok/s`**、TPOT **`4.4517 ms`**。

## 阅读与演练顺序

1. 先按 [学习路径](学习路径.md) 推进节点 1–8，随时对照 [知识清单](知识清单.md)。
2. 对照 [源码导读](源码导读.md) 打开真实源码文件核对每一条控制流与形状。
3. 完成 [练习与自测](练习与自测.md) 的手算题与只读 JSON 复算脚本，在 [学习记录](学习记录.md) 登记掌握进度。
4. 深入阅读 [优化极限与深度探索](优化极限与深度探索.md)，掌握 `gfx936` Roofline 带宽模型与 `phase8c` 1-ULP 翻转证伪分析。
5. 重点演练本目录 [模拟答辩](模拟答辩.md) 及仓库总库 [`../../模拟答辩_20261118/1_P1终极融合版模拟答辩_20261118.md`](../../模拟答辩_20261118/1_P1终极融合版模拟答辩_20261118.md)（40 道高频追问 + 4 道白板推演）。
