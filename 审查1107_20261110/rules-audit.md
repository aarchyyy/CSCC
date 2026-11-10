# 第一题_4 规则与真实评测器独立审查

审查时间：2026-11-10。只读检查最新题包与1107 P1顶层入口，未运行DCU、未修改任何交付源码、数据、参考或政策。本记录仅处理规范与评测门槛；不替代代码数值审查和远程实测。

## 1. 准确规范来源和副本差异

用户点名目录为 `/Users/renfate/Desktop/先导杯/第一题_4`。该目录有46个文件；`CSCC/第一题_4`有49个文件，46个共同文件中45个逐字节相同。唯一内容差异：

- 根目录 `code/config/practice_policy.json:5`：C阈值0.90，SHA256 `78391376c5bdc2e3a22ac48ddbe97848370651e548dc94788a1b88e3abed7462`。
- CSCC副本 `code/config/practice_policy.json:5`：C阈值0.98，SHA256 `0e393b6eb9df65754bc69eb5138a3eefe5445bb2e78de78ade32eecae363dfc1`。
- CSCC额外包含 `results_1101_practice.json`、`results_baseline_practice.json`、`results_submission_formal.json`；不是新增规范。
- 两份 `config/evaluation_policy.json` 相同，C正式阈值仍为null，SHA256 `913b2eeceeedc57054984d3be9ca785dea31ce186a8d671f49a288c301a35bab`。

因此不能笼统说两个“第一题_4”完全相同；运行时必须记下实际policy哈希。根版练习90%和CSCC副本练习98%都不能冒充正式比赛阈值。

## 2. 正确性验收清单

- 固定Qwen2.5-1.5B-Instruct，FP16，使用评测器传入的本地model_id；完整模型与tokenizer指纹必须通过。`4_提交规范.md:30-36`、`code/contest.py:83-98`。
- 输入按原prompt编码，默认添加tokenizer特殊token；不套chat模板、不截断、不改RoPE、纯argmax、不加重复惩罚/采样。批量内部padding可用，但mask/位置必须正确且不得计入prompt_len。`3_提交接口约定.md:26-41`。
- 首token来自prefill最后位置argmax并必须计入输出；只以151645停止并保留，151643不停止；未遇EOS必须输出256。`0_学生必读.md:8`、`3_提交接口约定.md:28`。
- 输入+256不得超过32768；C实际输入长度8192、16384、24576、32512。`1_赛题说明.md:105`、`code/contest.py:176-188`。
- A单条和A批量分别对完整输出严格逐token一致，10条全部通过；不能只检前缀或平均匹配率。`code/eval/evaluate.py:54-60`。
- C逐条调用generate，不要求多个32K并发。位置匹配率为同位置相同token数 / max(两序列长度)，EOS计入，缺失后缀判不匹配；每条均须达到指定阈值。`code/eval/metrics.py:19-57`。
- 所有A/B/C输出须字段/数量/顺序正确，token为合法整数、非空、最多256、EOS仅可在末尾、无EOS少于256非法，prompt_len准确，ttft_s/total_s必须为有限正数且total_s>=ttft_s。`code/contest.py:191-234`。
- NaN/Inf必须报错，不能nan_to_num或用零token掩盖；基线每个中间prefill块和decode均检查且计入计时。`3_提交接口约定.md:45`、`code/baseline/chunked_qwen.py:26-35`。
- C OOM一票否决；真正HIP错误不能伪装为OOM。`code/eval/evaluate.py:79-90`、`2_FAQ.md:39-41`。

## 3. 真实评测规模、计时和通过状态

- 默认完整正式模式3轮，同一个runner跨轮复用；A10单条+A10批量，B实际只有10条，C4条。B顺序上限50、批量上限500，但当前数据不足，实际每项都是10，不能写成50/500实测。`code/eval/evaluate.py:62-77,130-137`、`1_赛题说明.md:88`。
- --quick只1轮，A仍10+10，B顺序2和批量2，C取第1和最后即8K/32512，仍每条最多256。`code/eval/evaluate.py:62-77,115-117,130`。
- TTFT为B顺序样本ttft_s均值；Prefill吞吐=全部B顺序输入token数 / 全部TTFT；TPOT=全部(total_s-ttft_s) / 全部max(输出token数-1,0)。`code/eval/metrics.py:61-67`。
- Decode吞吐不是纯decode kernel速度，而是B批量输出总token数 / 评测器同步包围的generate_batch整体墙钟时间，含prefill。`code/eval/evaluate.py:67-77`、`code/eval/metrics.py:70-73`。
- 模型加载位于__init__可不计单请求；推理计时边界必须同步；不能遗漏prefill前面的分块。`3_提交接口约定.md:47-51`。
- C内存为PyTorch进程peak allocated，含权重/激活等，不是KV专占，不等于设备总占用；外部运行时分配可能不可见。`3_提交接口约定.md:53`。
- --formal设置不能和--quick共用，正式至少3轮。正式C阈值null会在读模型和加载runner之前直接报ValueError，不能产生正式PASS。`code/eval/metrics.py:5-16`、`code/eval/evaluate.py:107-111,130-132`。
- 当前使用 `--formal --policy config/practice_policy.json` 是“正式规模流程下的练习阈值自测”，即使结果字符串PASS，也不等于最终比赛验收或排名。`学生实验简明指南.md:34-45`。
- 非formal即使数值通过，环境不匹配仍为LOCAL_ONLY_ENV_MISMATCH；正式环境不匹配直接拒绝。`code/eval/evaluate.py:93-104`、`code/contest.py:253-258`。
- 评分公式需要全场最佳speedup，单独基线/本队指标不能推出最终50分性能分。`1_赛题说明.md:54-60`。

## 4. 最新参考、环境与题包历史文案

最新更新明确：`本次更新报告.md:3` 在BW/gfx936重新生成并替换旧Z200参考。实际A/C参考metadata一致：BW，gfx936:sramecc+:xnack-，68702699520bytes约63.98GiB；Python3.10.16，PyTorch2.4.1，HIP6.1.25065，Transformers4.46.3，DTK25.04。模型revision为989aa7980e4cf806f80c7fef2b1adb7bc71aa306。正式align_reference递归比较完整device/software字典，OS/软件/显存容量等字段都要求相同。

- A参考SHA256 `e1069f45a3c36795341241736fdb6260d794bc55a3f4ea1c26d3f5e5d788ec89`。
- C参考SHA256 `56ca81d3a493b7c5a81abab57bb5e6946fda4a1fa9d9d1ab1753a3821d016351`。
- schema=6；输入身份、模型文件哈希、SDPA math、1024分块、每次有限值检查、HF对照与重复生成标记完备；引用的baseline/chunked_qwen/numerics/dump_reference源码哈希及对应A/C输入文件哈希均与本包实际相符。

题包中以下历史文字未同步，不应误读成新的实现许可或当前参考环境：

1. `版本说明.md:9-12`、`0_学生必读.md:6`仍写Z200/gfx906/16GiB及22.87t/s旧证据。以明确更新报告和实际参考为准。
2. `1_赛题说明.md:92`与`2_FAQ.md:113`仍写“不附带新官方输出”，但目录确实提供schema6官方参考；`1_赛题说明.md:94`又明确已附。属于历史文案冲突。
3. `1_赛题说明.md:29`硬件写K100/Z100，而最新更新、实际参考为BW/gfx936。不能据此声称在K100/Z100也已逐token验证。
4. `本次更新报告.md:9`示例 `bash run.sh --formal --reference-dir data` 未指定练习policy，在当前evaluation_policy null下必拒绝；指南有更完整练习命令。

## 5. 1107顶层run.sh审查

路径：`/Users/renfate/Desktop/先导杯/CSCC/1107最终交付包/261107最终P1交付包/run.sh`。

符合项：通过CONTEST_CODE_DIR调用官方run.sh；submission资源按TEAM_ROOT定位；有源码编译调用，不通用pip升级；默认无参数添加--formal。`run.sh:26-38,49`。

确定的工程/合规薄弱点：

1. `run.sh:46-49`有任意参数就不再自动带--formal。若仅为解决未定阈值执行 `bash run.sh --policy config/practice_policy.json`，实际变成local模式、默认1轮、引用local_references/full，通常还因无本地参考报错。只有显式 `--formal --policy ...` 才仍为3轮。已用隔离临时副本和只打印argv的假官方入口验证参数路由，未运行GPU/原始编译器。
2. `run.sh:13-18`会自动回退到第一题_3和更旧开发目录，仅确认存在run.sh，不验当前第一题_4版本/哈希。在CONTEST_CODE_DIR未指定且仅旧目录存在时可能运行错误评测器。属于复现可靠性风险，不是凭此直接认定作弊；正式复测应始终显式设CONTEST_CODE_DIR。
3. `run.sh:42-43`quick自动使用官方data参考而非local调试参考，这是其明确行为；quick只能调试，不能被当完整正式验收。
4. 顶层run.sh允许透传--prepare-reference和--submission等官方选项，未按模板“仅调用正式模式”的边界强制白名单。未证明默认路径会改参考；建议交付入口与开发入口分开或严格限制模式。规范依据 `4_提交规范.md:42`。

在当前规范和参考下，隔离部署自测应从准确code根目录/官方工作副本调用，显式MODEL_PATH、CONTEST_CODE_DIR和练习policy，并保存阈值/参考/评测器/交付文件哈希。正式阈值未发布时不应自行写正式通过结论，也不能重生成或篡改官方参考以迎合方案。

## 6. 打包红线

`4_提交规范.md:20-28,82-87`：全部自定义运行模块、HIP源码/绑定/构建脚本带齐，不只交.so；不含官方数据/参考/模型/缓存；参考完整token不得编码或改名藏在evidence；真实加载指定模型在单卡DCU推理，禁止按prompt查表、非DCU远程代跑、提前结束、截断、替换/裁剪/蒸馏和伪造性能。自测results可作为证据，但不能作为最终评分唯一依据。引用官方baseline/contest模块必须报告说明且在完整官方环境验证导入（同文件70行）。

1107包是否隐藏参考、源码和报告是否对应等由其他并行审查记录覆盖；本记录不依据文件名作无证指控。
