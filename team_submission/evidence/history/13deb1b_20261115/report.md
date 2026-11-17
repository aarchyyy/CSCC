# 第一题推理优化交付报告（20261115，小宽QKV与Prefill）

## 实现与接口

加载评测器传入的Qwen2.5-1.5B-Instruct原始FP16权重，revision为989aa7980e4cf806f80c7fef2b1adb7bc71aa306。默认QUANTIZATION=none，不量化、不改权重、不截断、不套chat模板；原文tokenizer、纯argmax、standard首token语义、EOS追加后停止，否则执行256输出预算。MATH注意力、完整KV和全局位置保持，C按原1024-token分块及每次前向logits有限值检查执行。

在c384103的四通道Graph、图内D2H、精确结果规约、Decode RoPE/KV融合与跨层Add+RMSNorm基础上，仅新增初始短Prefill的QKV+RoPE原生HIP及Host精简。此前单token MLP实现保留。源码中的备用W8A16量化钩子未启用，不作为本版本已验成果。

`SmallQKV`（smallwidth_qkv.py）由candidate_support.prepare_model的实际Qwen2SdpaAttention.forward调用；初始batch1、M=2..64时，run_qkv_rope启动Q及KV两组HIP核，保持GSU（GlobalSplitU）分片与StaggerU的K遍历顺序、FP16舍入边界，输出Q/K/V为连续布局。随后仍更新原缓存、原mask并调用SDPA MATH，o_proj不变。此范围内不合dtype/布局直接报错，无Torch投影回退；Decode、长Prefill及范围外保留已验原路径。SMALL_QKV默认1。

形状表smallwidth_config.json只含矩阵宏块、K顺序和分片参数，不含输入文本、答案、权重或参考token。硬件MMAC坐标由纯合成one-hot探针恢复；不读取评测文件、不生成参考、不缓存答案。

PrefillGraphBank._prefill删除重复的后端上下文与紧邻prepare的元数据reset；图仍按MATH捕获，请求起止同步、完整工作及finite检查保留。没有以删除必要等待或挪动计时边界获取TTFT。新MLP/down/o实验核未启用；FlashAttention全替换的A为7/10 exact；另单独测试仅初始短Prefill使用Flash、Decode保留MATH，A仍仅9/10 exact（控制10/10，A索引8在0起第232位置分叉，实际Flash调用280次），均拒绝替换。

## 环境与构建

实测BW/gfx936:sramecc+:xnack-、80 CUs、64 GiB；DTK25.04/HIP6.1.25065、Python3.10.16、PyTorch2.4.1、Transformers4.46.3。模型权重SHA256 dd924a11b4c220f385b51ffa522daea7c9f3d850e31b162bb5661df483c6d3ee，完整环境与tokenizer指纹见qkv_full3.json。

run.sh仅接受--formal及--policy，使用外部受保护官方评测目录；先编译原rope_exact/MLP库，初始化阶段另将logits_reduce及smallwidth_qkv编译到临时目录。参数为-O3 -fno-fast-math -ffp-contract=off及实际gfx936架构；新QKV另设-std=c++17。模型加载、权重拼接与通用图捕获在官方请求计时外完成，初始化约299.85s。C进程PyTorch峰值已分配显存中位数5797.78MiB，不代表全部设备峰值。

## 正确性与数值边界

M=2..64、四层真实激活的七类投影1764组逐位一致；融合版四类各252组，共1008组逐位一致。仅代表已测输入/平台，不是所有输入的形式化证明。工程接入后两类缓存20组Prefill及后续4步完整logits/KV逐位一致，官方A完整256预算10/10 exact。

完整四通道三轮调用未修改官方run_once/final_status：每轮A单条和批量各10/10 exact，C四条position_rate均1.0，无OOM。真实lm_head NaN/Inf注入覆盖eager/捕获Prefill和首次/第三次Decode，共12项，均在目标前向后抛FloatingPointError，未执行下一步。

正式evaluation_policy.json的C阈值仍为null；本次为practice_policy.json=0.98的练习验收，不等同正式赛事通过。继承的旧单token MLP相对旧“拼接线性投影+独立激活”对照曾有B分叉；该历史不等同官方A失败，新改动须相对c384103无新增B分叉。不同卡型/软件栈及任意未测输入不能直接继承本次数值结论。

另以真实权重测试256组零值、极小值及大值激活：所有有限元素逐位一致，非有限值位置/类别一致；NaN payload不作为可输出正确性的比较条件。该项不含官方输入，也不替代实际模型门禁。

## 性能与同场对照

独立完整三轮中位数（evidence/qkv_full3.json）：
- TTFT：10.8808 ms。
- Prefill：965.00 tok/s。
- Decode：242.91 tok/s。
- TPOT：7.4576 ms。

同一模型保留两套独立四通道图池，c384103控制与本版按ABBA BAAB交替八轮；B完整256预算单/批输出在内存逐token比较，八轮全部一致，仅存输出哈希。以下为每组四轮中位数（evidence/paired_qkv.json），不能与独立三轮混用：
- TTFT：11.3865 → 11.0087 ms，下降3.32%。
- Prefill：922.15 → 953.84 tok/s。
- Decode：241.56 → 241.48 tok/s，变化-0.03%。
- TPOT：7.6400 → 7.5748 ms，下降0.85%。

八轮测量完成后，汇总因未上传远端admission_rule.json报错；原始FAIL记录已保留。finalize_paired.py核对完整8轮样本、源码、分派及测试前29e2973提交的规则，仅离线恢复汇总，没有改样本、重测或重选门槛。

这是QKV与Host精简的组合对照，不将全部收益归因单个核；每组仅四轮，范围见原始凭证。新QKV在M64组件微基准中仍退化，不能保证所有长度都更快。Prefill25%+TTFT15%的权重不等于可按40%直接折算总分；未重构未知全场best或承诺排名。

## 复现与凭证

```bash
export CONTEST_CODE_DIR=/组委会提供的完整评测工作目录/code
export MODEL_PATH=/组委会指定的模型目录/Qwen2.5-1.5B-Instruct
cd team_submission
bash run.sh --formal --policy "$CONTEST_CODE_DIR/config/practice_policy.json"
```

不传--policy时使用官方正式策略；阈值为null时拒绝运行，不自行修改阈值或生成参考。evidence保存完整三轮、配对、异常及数值/微基准凭证；history/c384103明确为旧基底证据。test-source-manifest对应实测源码，source-manifest仅元数据在测试后更新并记录差值。独立run.sh包装入口重新编译后另三轮PASS：A单/批各10/10 exact、C四档均1.0，无OOM；TTFT 10.9421ms、Prefill 959.60tok/s、Decode 242.74tok/s、TPOT 7.4994ms。新QKV及原有库均与工程门禁构建字节相同，详见team_submission_smoke.json与smoke_verification.json。入口启动器未单独保存数值退出码，不冒称已采集；新鲜完整官方结果为PASS且日志无Traceback。
