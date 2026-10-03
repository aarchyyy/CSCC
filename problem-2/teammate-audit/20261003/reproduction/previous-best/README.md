# 第二题 HIP SpMM

本目录包含独立第二题工作副本、受控候选、正确性工具和真实 DCU 实验记录。实现入口为 `第二题/测试代码/solution_template.hip`，接口为 fp32 CSR × 行主序 B，尺寸参数顺序 `M,N,K`。融合掩码接口保留空实现，尚未验证。

本轮实验 `experiments/20261003-113747` 已完成，最佳实现为 `vector4`：原入口公开18用例与最新补充验证通过，3个独立进程×200次同Release/O3复现全部退出0。原入口六场景加速比中位数的几何平均为 **3.67×**，最差 **1.58×**，全部场景快于同配置 naive。源码 SHA、验证范围和后续实验见 [HANDOFF.md](HANDOFF.md)，完整三轮数据见 [results.json](experiments/20261003-113747/results.json)。这些是工程比较，不是官方分数。

## 最终结果

以下是冻结原入口的三轮中位数（候选与同轮 naive 对照，均200次）。时间与加速比分别对三轮结果取中位数，不用中位数时间相除重算加速比。时间保留原程序打印的3位小数，因此相同打印值不代表没有波动；逐轮值、对照范围与吞吐见 `results.json` 的 `final_public_three_rounds`。

- 块稀疏 1024×1024×256：候选 0.184 ms，对照 1.065 ms，5.76×；候选三轮范围 0.184–0.186 ms，加速比 5.75–5.79×。
- 1% 极稀疏 2048×2048×512：候选 0.134 ms，对照 0.488 ms，3.64×；候选三轮范围 0.134–0.134 ms，加速比 3.58–3.65×。
- 5% 长尾 1024×1024×256：候选 0.334 ms，对照 1.933 ms，5.78×；候选三轮范围 0.329–0.335 ms，加速比 5.78–5.82×。
- 边界尺寸 250×130×40：候选 0.021 ms，对照 0.033 ms，1.58×；候选三轮范围 0.021–0.021 ms，加速比 1.57–1.59×。
- 50% 均匀 1024×1024×256：候选 0.782 ms，对照 2.107 ms，2.70×；候选三轮范围 0.782–0.783 ms，加速比 2.69–2.70×。
- 10% 均匀 2048×2048×512：候选 1.007 ms，对照 4.758 ms，4.72×；候选三轮范围 1.007–1.007 ms，加速比 4.70–4.73×。

独立 precision 工具作为另一组测量保存在 `final_three_rounds`，其几何平均3.7113×、最差1.7298×，不替代上述原入口结果。尤其 N=40：precision 的候选/对照中位数约20.04/34.69 µs，原入口打印约21/33 µs；差异不止小数舍入，原因尚未归因，宿主调用与入口条件需要另做对照实验。

最新独立验证通过42个合成静态、9个错位指针、16个同地址合成动态帧和两组stream路径探针；另对6个公开静态、8个公开动态逐帧检查finite、guard和同地址更新。两个故意错误GPU算子分别按预期退出1，负控脚本退出0。验证器SHA及原始日志链接见HANDOFF。

补充计时保存48条静态、72条动态记录。公开8动态帧各重复3次，第一调用event的逐帧中位数27.04–30.72 µs；同帧第二独立调用的纯调用+等待wall中位数40.951–42.231 µs，均排除外部H2D。公开6静态串行调用+等待wall依上述场景顺序为204.301、142.134、518.997、60.044、965.946、1177.959 µs（单组200次）；未测naive wall对照，不声称wall加速。

算子内部没有设备初始化、分配、临时缓冲、统计/转换或跨调用缓存；已测事件采用5次warmup后的口径。整个进程HIP context/module冷启动未单独计时。

## 环境与来源

2026-10-03 实卡：Z200SM_80、gfx906、物理 wavefront=64、64 CU，HIP/容器报告约 16 GiB 显存、64 KiB LDS；DTK 25.04、clang 15、CMake 3.26.3。本实现的 32 线程是逻辑分组。未启用 fast-math。

当前仓库已有材料副本；提示词中的旧 Mac 来源目录已不存在。本轮将现有副本与远程已有材料核对：模板、接口、评测、run_all、生成器和数据 SHA 一致；远程旧材料的 CMake 原有 `-O3`，本地原 CMake 没有显式优化参数，差异保存在 `baseline-default.log`。原模板/原 CMake 快照位于 `experiments/20261003-113747/original/`，冻结清单位于 `source-manifest.json`。

本轮构建策略是在原 CMake 中增加默认 Release 条件；未指定 build type 时使用 Release，显式配置仍由调用方决定。优化基线和候选均使用相同编译参数。原默认无优化构建也保留实测记录，算法收益以同配置 naive 对照计算。

## 原入口与独立验证

在有 DTK/HIP 的第二题副本执行原入口；新 build 目录可避免沿用历史 CMake 缓存：

```bash
cd '第二题/测试代码'
BUILD_DIR="$PWD/build-reproduce" BENCH_ITERS=200 bash run_all.sh
```

必须同时看到 `ALL PUBLIC TESTS PASSED` 和退出码 0。它检查 4 个内置、6 个静态、8 个动态帧，共 18 个正确性用例；只对 6 个静态文件测性能。正确性是 CPU double 参考转 float 的全矩阵最大范数容差。`--bench` 会跳过正确性。

独立验证不改变公开评测。其用法和当前用例数量见 [validation/README.md](validation/README.md)。它补验 finite、空行/全零、重复乱序、超长行、非零 C 哨兵与重复覆盖、尾块、错位指针、同地址改变 row_ptr/nnz/列结构/数值、非默认与双 stream。checker 和故意错误算子的负控记录保存在实验日志，最新 `negative-controls-v4.log` 已通过。双 stream 是调度探针，保护区各 64 个 float；通过这些检查仍不能证明所有输入与所有调度。

```bash
hipcc -O3 -std=c++17 --offload-arch=gfx906 -I'第二题/测试代码' \
  validation/validate_spmm.hip '第二题/测试代码/solution_template.hip' \
  -o validate_spmm
./validate_spmm
```

## 远程目录与复现

本轮隔离目录如下；旧 `/work/home/scnros34z4/第二题` 和冻结 `package/` 保持原样。

- host 持久化根目录：`/work/home/scnros34z4/cscc-problem2-20261003-113747`
- 当前容器对应目录：`/root/private_data/cscc-problem2-20261003-113747`
- `package/` 保存冻结材料；`versions/<版本>/` 保存实际编译来源；`logs/` 保存远程原始日志及退出码。

现有 `dcu-run` 会自动发现当前 Pod，参数是远程 shell 命令，可用 `dcu-run 'pwd'` 查询。不要固定历史 Pod，也不要把 `dcu-run --help` 当成本地帮助。先确认卡空闲，性能实验串行运行。

从仓库根目录复现已有版本时，无需覆盖源码或重新上传。下面复现已选 `vector4`；三个命令分别启动独立进程，每轮 200 次。用带时间戳的新标签保留原日志，final/supplement 工具拒绝覆盖已存在的日志；本地工具保留完整命令、日志与退出码：

```bash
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

`final_round.sh` 调用原 run_all，再用独立高精度工具计时；高精度工具与原评测来自相同 CMake 参数，并保留编译 flags、二进制/源码 SHA。`supplement.sh` 补测动态和静态 wall time。结果分别报告 HIP events、批量调用加等待 wall time、串行调用加 stream 等待；动态含事件 API 的 wall time 与不含事件 API 的第二次调用 wall time分别记录。必要的算子内部统计、转换、初始化和分派均处于计时区间；外部 H2D 准备及验证 D2H 排除。动态纯 wall time 使用同帧第二次独立调用，需保留这一测量顺序说明。

已验证的上传连接为 SSH 别名 `scnet`。开发工具与新候选可从仓库根目录同步到本轮根目录；不要同步修改后的 `第二题/` 覆盖冻结 `package/`，不要改写已测 `versions/`：

```bash
rsync -a problem-2/tools problem-2/validation \
  'problem-2/experiments/20261003-113747/candidates' \
  'scnet:/work/home/scnros34z4/cscc-problem2-20261003-113747/'
```

已失效的 `sync-second` 指向旧 Mac 路径，不用于本仓库。若需要重新同步最终源码，建立新的复现目录，上传 `第二题/测试代码/`，数据通过本轮冻结 `package/数据集` 只读引用；保留已实测版本和日志，再运行原入口及 SHA 核对。

## 回退与后续实验

本地回退原模板前先保存当前文件。回退仍可用相同 Release 配置测合法 naive 基线：

```bash
cp 'problem-2/第二题/测试代码/solution_template.hip' \
  'problem-2/experiments/20261003-113747/pre-rollback.hip'
cp 'problem-2/experiments/20261003-113747/original/solution_template.hip' \
  'problem-2/第二题/测试代码/solution_template.hip'
```

恢复优化实现时，从 HANDOFF 指定的最终候选快照复制回来并核对 SHA。冻结材料可核对：

```bash
python3 problem-2/tools/check_manifest.py 'problem-2/第二题' \
  problem-2/experiments/20261003-113747/source-manifest.json \
  --allow-solution --allow-cmake
```

源码交付包见 [ns-spmm-source-20261003.zip](交付包/ns-spmm-source-20261003.zip)，保留 `problem-2/` 目录结构，排除 `.bin` 数据、编译产物和完整原始日志。解包复现先从本轮冻结材料复制公开14个二进制数据，核对manifest；不要运行生成器替换原数据。现有连接可只读取回二进制数据：

```bash
rsync -a --include='*/' --include='*.bin' --exclude='*' \
  'scnet:/work/home/scnros34z4/cscc-problem2-20261003-113747/package/数据集/' \
  'problem-2/第二题/数据集/'
```

完整原始日志保留在 [实验目录](experiments/20261003-113747/) 和其 `remote-logs/`；源码包内的结构化结果保留原始数据索引。

数据分布和公开程序缺口见 [evaluation-audit.md](experiments/evaluation-audit.md) 与 [dataset-stats.json](experiments/dataset-stats.json)。后续只在可复现最佳版本上尝试一项有依据的变化，优先验证随机位置长行的协作/负载均衡和更多真实分布。最终源码提交包排除实验二进制及无关文件；本轮未撰写正式技术报告。
