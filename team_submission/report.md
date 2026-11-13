# 第一题推理优化实验候选（20261114）

## 适用范围

以《第一题_4》、指定 Qwen2.5-1.5B-Instruct 原始权重和 FP16 贪心解码为准。本轮基于此前 QKV/MLP 融合交付，只修改单 token MLP 的加载调度和 Graph Decode 的结果传回/检查流程。使用原文 tokenizer 编码、standard 首 token 语义，不截断输入；长文本各个分块仍调用模型并检查 logits。

## 改动

- MLP 每线程仍按 tid+256*k、k=0..5 顺序执行六次显式 fmaf；保留原64-lane规约、四wave合并和half舍入。将相邻两轮的输入与权重预先加载，并使用满足实际不别名条件的 restrict 限定。没有修改权重值或量化。
- Graph 每步将 token ID 与 finite 标志写到同一连续 int64 记录，一次传回通道私有 pinned Host 缓冲。等待当前流完成后先检查 finite，再决定继续生成。默认且要求 REPLAY_CHUNK=1；非1配置拒绝。检查在请求计时区间内。
- 继续使用四通道图池、容量300、独立KV和流。单请求遇EOS不再预执行后续Decode。

## 已完成验证

BW gfx936（64 GiB），DTK25.04、Python3.10.16、PyTorch2.4.1、HIP6.1.25065、Transformers4.46.3、tokenizers0.20.3，指定本地原始模型。HIP库通过平台hipcc编译，Python绑定使用标准库ctypes；未增加平台镜像外依赖，run.sh不执行pip升级。

1. 四层真实MLP权重、各八组合成输入中，四个候选共128对结果均与现版MLP逐位相同。选中preload2的单流Graph微基准中位数0.068053 ms，对照0.095380 ms，耗时降低28.65%。这是算子筛查，不能等同整网收益。
2. 真实DCU Graph配合模拟模型，验证捕获Prefill/eager Prefill入口、NaN/Inf首步及中间步、EOS和非1分块拒绝。异常后设备前向计数不再增加；这不是Qwen精度测试。
3. 官方评测器保持不变，在0.98练习策略下完整三轮256输出预算：每轮A单条/批量各10/10，C四条每轮位置匹配率1.0，无OOM。三轮中位数：Decode195.7758 token/s、TPOT7.82654 ms、TTFT11.33319 ms、Prefill926.4824 token/s，C进程PyTorch峰值已分配显存5797.7495 MiB。

## 同模型同权重三组交替对照

两套图池保留在同一模型进程中，按ABCCBA两次交替，共12轮、每组4轮；每轮B公开10条，分别执行完整256预算单条与批量测试。各组全部单条/批量完整输出在内存逐token相同，结果文件仅保存输出hash。

- 严格原版（旧MLP、原结果传输、chunk1）：Decode184.1888 token/s，TPOT8.71327 ms，TTFT11.50934 ms，Prefill912.3060 token/s。
- 本候选（两项预加载、打包逐步检查、chunk1）：Decode195.2209 token/s，TPOT7.99657 ms，TTFT11.39867 ms，Prefill921.1647 token/s。
- 原chunk8版本（异常时序不同，仅作历史性能对照）：Decode185.7703 token/s，TPOT8.31690 ms，TTFT11.46525 ms，Prefill915.8220 token/s。

候选相对严格原版：Decode+5.99%、TPOT−8.23%；相对原chunk8版：Decode+5.09%、TPOT−3.85%。TTFT/Prefill观察变化约1%以内，不据此宣称获得独立稳定收益。此比较衡量两项改动的组合，不能拆分为各自端到端贡献。

候选四轮Decode为195.1384、195.3035、195.4095、177.6233；严格原版为184.4179、184.1484、167.5103、184.2291；原chunk8为186.1485、185.6802、185.4523、185.8604。候选和严格原版均出现慢轮，原因未定位；不丢弃慢轮，预定采用每组四轮中位数，不承诺任意环境具有相同增益。

真实Qwen故障注入：在测试专用lm_head hook中使用设备计数器，分别在Prefill、首次Decode、第三次Decode注入NaN/Inf，六项均抛FloatingPointError，模型前向计数恰停在目标1/2/4，没有执行下一次模型前向。该测试覆盖eager Prefill与Decode Graph；捕获Prefill入口由独立模拟模型Graph探针验证，未声称所有故障位置均覆盖。探针不改权重，不进入生产入口。

对应证据为evidence/strict_full3.json、paired_safe.json、strict-guard.json、real_nonfinite_safe.json、mlp_screen.json。后者真实模型故障记录已从提交包移除三token测试输入，保留全部六项判定与原记录SHA。证据指纹见evidence/manifest.json；原始记录与测试程序保存在仓库problem-1/experiments/20261114-safe-opt/。

## 边界

正式C阈值仍未公布，上述是练习验收，不代表正式通过、排名或任意输入正确性证明。本轮起点融合MLP相对旧“拼接线性投影+独立激活”对照的B集分叉仍属于继承风险（历史证据evidence/history_mlp_paired_b_20261111.json），本轮保序改动不能消除它。其他通道可继续各自独立请求，异常探针验证的是发生异常的单请求停止，并非整批全局取消。改变软件、硬件或环境配置需重新验收。

复现：由外部设置 CONTEST_CODE_DIR 与 MODEL_PATH，在此目录执行 `bash run.sh --formal --policy "$CONTEST_CODE_DIR/config/practice_policy.json"`。默认配置下逐步检查；不要将legacy_baseline语义或量化配置的运行归入本报告结果。
