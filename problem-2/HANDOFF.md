# 第二题交接

更新时间：2026-10-03。实验根目录 `experiments/20261003-113747`，当前状态以该目录 `results.json`、原始 `.log`、`.command.json` 和远程 `.exit` 为准。首轮6个候选筛选与最佳 `vector4` 的3轮×200次最终验收已完成；公开18用例、最新补充验证和故意错误负控通过，默认Release/O3原入口已复现。首轮搜索已停止。

## 接续先看

1. 本文和 [README.md](README.md)。
2. `experiments/20261003-113747/results.json`：逐版本、逐用例、日志命令/退出码。
3. `experiments/evaluation-audit.md`、`dataset-stats.json`：真实评测与输入分布。
4. `validation/README.md`：当前独立验证范围和计时边界。

只处理第二题 HIP SpMM，暂不做正式报告、不改第一题。保持单卡性能实验串行，不安装/升级底层工具、不重置容器，不改冻结 `package/` 或旧远程第二题。

## 当前最佳与验证结果

首轮6个候选已测：`reg2`、`reg4`、`reg8`、`adaptive`、`adaptive_rows4`、`vector4`。寄存器多输出减少 CSR 重复读取并提供独立累加链；R2 在部分 N≤256 场景更好，R8 在 N=512 场景更好，因此 `adaptive` 用通用 N 范围选择 R2/R8。它不读取文件名或种子，没有输入内容/输出缓存、在线格式转换或共享临时缓冲。`adaptive_rows4` 只把每 block 行数从 8 改为 4，筛选尚未证明综合收益。`vector4` 在该自适应 scalar 路径上增加连续 float4 访存，仅用于 N≤256、N%4=0、B/C实际16字节对齐的输入；其余输入走原 scalar fallback。它通过公开18用例及最新版独立验证，最终三轮全部静态场景均快于同配置naive，选为首轮最佳。

最终 `vector4-final-r1/r2/r3` 全部退出0，原入口每轮18个公开正确性用例通过，6个静态文件均200次。最新 `vector4-supplement.log` 退出0：42个合成静态、9个错位指针、16个同地址合成动态帧、两组stream路径探针，以及另一次6个公开静态和8个公开动态同地址验证均通过finite/guard/数值检查。`negative-controls-v4.log` 中两个故意错误GPU算子按预期分别退出1，负控脚本整体退出0。较早32/36静态筛选日志只是历史记录。

正式最佳与SHA一致性：

- 源码快照：`experiments/20261003-113747/candidates/vector4.hip`；正式入口：`第二题/测试代码/solution_template.hip`。
- 本地正式入口、候选快照与三轮远程实测源码 SHA256一致：`a5d59706fb73d8a8b0f4a754a859079f74cbd85aef519d3c8cd362c203b4f40e`。
- 本地正式CMake与三轮远程配置 SHA256一致：`16854971592e6722b1649be6b0289bb1d16dc45b116767b82a87d232ab62bd1a`。
- 最新v4验证器 SHA256：`dd59b39867b3fbf82fc205443f5b4dbeaf4cea6bfa1209041b385badf47d1ab0`。
- 冻结18个评测/数据文件的本地与远程manifest保持一致；题面Markdown不在此manifest范围。

原入口三轮结果（时间和加速比各自取中位数；相同打印时间仍可能有舍入后的波动）：

- 块稀疏 1024×1024×256：候选 0.184 ms，对照 1.065 ms，5.76×；候选三轮范围 0.184–0.186 ms，加速比 5.75–5.79×。
- 1% 极稀疏 2048×2048×512：候选 0.134 ms，对照 0.488 ms，3.64×；候选三轮范围 0.134–0.134 ms，加速比 3.58–3.65×。
- 5% 长尾 1024×1024×256：候选 0.334 ms，对照 1.933 ms，5.78×；候选三轮范围 0.329–0.335 ms，加速比 5.78–5.82×。
- 边界尺寸 250×130×40：候选 0.021 ms，对照 0.033 ms，1.58×；候选三轮范围 0.021–0.021 ms，加速比 1.57–1.59×。
- 50% 均匀 1024×1024×256：候选 0.782 ms，对照 2.107 ms，2.70×；候选三轮范围 0.782–0.783 ms，加速比 2.69–2.70×。
- 10% 均匀 2048×2048×512：候选 1.007 ms，对照 4.758 ms，4.72×；候选三轮范围 1.007–1.007 ms，加速比 4.70–4.73×。

原入口加速比中位数的非官方几何平均3.6692×，最差1.58×；三轮原始打印值与范围保存在 `results.json/final_public_three_rounds`。独立precision测量另外保存在 `final_three_rounds`，其几何平均3.7113×、最差1.7298×，不能替代原入口。N=40 precision约20.04/34.69 µs，原入口打印约21/33 µs，差异不止舍入，宿主调用/入口条件等原因尚未归因。

补充计时有48条静态、72条动态记录。公开8帧各重复3次，第一调用event逐帧中位数27.04–30.72 µs，同帧第二独立纯调用+等待wall为40.951–42.231 µs；外部H2D不计入。公开6静态串行wall（单组200次）按上述顺序为204.301、142.134、518.997、60.044、965.946、1177.959 µs。未测naive wall，不能由这些值声称wall加速。

算子内部没有设备初始化、分配、临时缓冲、统计/转换或跨调用缓存；whole-process HIP context/module冷启动未单独测量，事件结果保留warmup5次后的稳态口径。

## 环境、来源与路径

实卡 Z200SM_80 / gfx906，wavefront=64，64 CU；HIP/容器可见约16 GiB显存、64 KiB LDS；DTK 25.04 / clang15 / CMake3.26.3。逻辑组宽32不能解释成物理wave32。无 fast-math。具体编译 flags 保留于日志。

- 本地工作区：`/path/to/workspace/Desktop/先导杯/CSCC/problem-2`
- host 持久化目录：`/work/home/scnros34z4/cscc-problem2-20261003-113747`
- container 目录：`/root/private_data/cscc-problem2-20261003-113747`
- 本轮曾见 Pod：`baseline-858b58dd9b-q8vk5`；它只是历史记录，`dcu-run` 自动找当前 Pod。
- 原远程材料：`/work/home/scnros34z4/第二题`，本轮未修改。

旧 Mac 来源不存在，使用现有仓库副本并做本地/远程 SHA 对照。模板、冻结接口/测试/run_all、生成器与数据匹配；原远程 CMake 有 O3、本地原 CMake 无显式 flags，差异已记录在 `baseline-default.log`。原本地快照为 `experiments/20261003-113747/original/`。最终 CMake 基于本地原版加“未显式配置时默认 Release”，优化基线与候选同参数，算法收益不混入单方面编译优化收益。

远程结构：`package/` 是冻结基线材料；`candidates/` 是开发快照；`versions/<name>/测试代码` 是实际编译来源；`logs/` 有原始输出/退出码。只把新源码同步到新目录，不能覆盖已测版本。

## 可直接复现的命令

从仓库根目录用现有工具读取状态或执行已测版本。`dcu-run` 参数作远程 shell 命令，不传 `--help`。下面复现已选 `vector4`；三轮逐条串行执行，使用时间戳新标签保护原始日志。final/supplement脚本拒绝覆盖已有日志。

```bash
dcu-run 'pwd'
REPLAY_TAG="reproduce-$(date +%Y%m%d-%H%M%S)"
python3 problem-2/tools/remote_exec.py --quiet --name "$REPLAY_TAG-r1" \
  --command "bash /root/private_data/cscc-problem2-20261003-113747/tools/final_round.sh vector4 $REPLAY_TAG-1"
python3 problem-2/tools/remote_exec.py --quiet --name "$REPLAY_TAG-r2" \
  --command "bash /root/private_data/cscc-problem2-20261003-113747/tools/final_round.sh vector4 $REPLAY_TAG-2"
python3 problem-2/tools/remote_exec.py --quiet --name "$REPLAY_TAG-r3" \
  --command "bash /root/private_data/cscc-problem2-20261003-113747/tools/final_round.sh vector4 $REPLAY_TAG-3"
python3 problem-2/tools/remote_exec.py --quiet --name "$REPLAY_TAG-supplement" \
  --command "bash /root/private_data/cscc-problem2-20261003-113747/tools/supplement.sh vector4 $REPLAY_TAG"
```

各命令返回原进程退出码，本地日志与命令 JSON 保存在 ACTIVE_RUN 所指目录。`final_round.sh` 跑冻结原 run_all，并用相同 CMake 参数构建高精度计时工具；`supplement.sh` 跑最新独立验证与精确事件/完整调用加等待 wall time。启动前检查 GPU 状态，已有任务忙时保留日志并等待，不抢占或终止未知进程。

同步连接别名是 `scnet`；工具/验证/候选的已验证 rsync 示例在 README。`sync-second` 仍指旧 Mac 路径，不能用。当前最终源码若需要重新上传，放新复现目录并引用冻结数据；不要再次将修改后的工作包同步到 `package/`。

## 必须保留的解释与限制

公开正确性用全矩阵容差，不是逐元素 allclose；原程序不拒绝 NaN、先清零 C、仅默认 stream、动态帧逐个新进程。因此只有独立工具的 finite、哨兵/guard、同地址 row_ptr/nnz 更新和 stream 验证才能补足这些缺口。补充样本是自定义泛化检查，不能称为官方隐藏集；非对齐和超长行包含任意重复项，行长可以大于 K。

HIP events 和 wall time 分开报告。必要的算子内 host 统计/转换/初始化/分派/执行属于本次调用成本；外部上传和验证拷回被排除。动态第一调用的 wall time包含 event API，第二独立调用提供纯调用加等待，结构仍为当前帧，这一测量顺序需要披露。公开打印的3位小数不能替代高精度数据，不能挑最快一轮。

融合 mask 接口未实现/未验证；未在第二种卡型或正式隐藏集测过。双 stream 和各64float保护区是针对性探针，不能证明所有调度和远距离越界。没有官方总分公式/权重，不承诺奖项或官方得分。

源码交付包为 [ns-spmm-source-20261003.zip](交付包/ns-spmm-source-20261003.zip)，排除数据.bin、编译产物和完整原始日志；解包先从冻结材料补齐14个公开数据文件并核对manifest，不用生成器替换。完整原始日志留在工作区实验目录及 `remote-logs/`。

回退用原模板快照，先备份当前实现；命令见 README。恢复最佳时从最终候选快照复制并核对 SHA。不要删除原实验日志或失败/较差候选。

## 下一项实验

首轮6个受控候选和最佳三轮门槛已完成，搜索已停止。若继续，优先围绕真实长行瓶颈做一个通用协作/负载均衡候选，并将长行随机分散、多档行长和更真实稀疏分布作为独立样本。先正确性，再同配置对照，统计/分派/临时结果初始化与规约均计成本；没有超过波动的收益就保留已验证最佳，不累积复杂路径。
