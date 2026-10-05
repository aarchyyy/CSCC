# 可移植构建与复现命令

本目录可单独移动到海光 DCU / DTK 环境。需要环境已有 `python3`、`cmake`、`make`、`hipcc`；脚本不会安装依赖、连接远程或改变正式算法。`测试代码` 五个文件是正式版本的逐字节副本，正式源码 SHA256 为 `55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0`。

从 `submission` 目录执行，以下 `/path/...` 是使用者替换的路径。`--out` 必须不存在；省略时自动创建系统临时目录下的唯一目录。每次保留完整构建输入、编译 flags、数据 SHA256、命令 argv、日志、退出码及其 SHA256；失败同样保留证据，不覆盖旧结果。构建产生的二进制仅位于此次 `--out`，交付包不包含可执行文件或数据 `.bin`。

```bash
# 仅 clean 构建，不执行 GPU
bash build.sh --out /path/new-build-output

# 官方外部数据目录含根目录六个静态 .bin、dynamic/ 下八个 frame_*.bin
# 必须先通过四个 built-in + 六个 static + 八个 dynamic = 18 个正确性测试，
# 然后六个静态数据分别运行原 evaluator 的 200 次性能测试
python3 scripts/verify_public.py --data-dir /path/official-data --out /path/new-public-output

# 正式旧 p4 -> 当前正式 composite_r2p4_dual4_coop，public6 配对
python3 scripts/reproduce_pairs.py --comparison p4-to-final --data-dir /path/official-data --out /path/new-p4-final-output

# 当前正式版本 -> 待审 longstage q01，public6 配对
python3 scripts/reproduce_pairs.py --comparison final-to-longstage --data-dir /path/official-data --out /path/new-final-longstage-output

# 新空目录会用相应的冻结生成器生成数据，再独立复现该轮历史 holdout12
python3 scripts/reproduce_pairs.py --comparison p4-to-final --panel-dir /path/new-deep-panel --panel holdout --out /path/new-deep-holdout-output
python3 scripts/reproduce_pairs.py --comparison final-to-longstage --panel-dir /path/new-frontier-panel --panel holdout --out /path/new-frontier-holdout-output

# 不构建、不访问数据、不执行 HIP/DCU 的 CPU 假进程公式自检
python3 scripts/reproduce_pairs.py --selftest
```

两个版本都从同一份原 `CMakeLists.txt` 的 Release（`-O3`，无 fast-math）配置构建。`precision_bench` 仅将 CMake 中六处 `test_spmm` 字面字符串换成 reporter 的目标/文件名；原测试文件保留，reporter 直接包含它。每轮每侧启动一个独立进程，固定顺序 `AB BA AB BA AB BA`，每文件 200 次。A 是参考版本，B 是被比较版本；`reference_ms` 和 `solution_ms` 都取各自 reporter 的 `candidate_ms`（各自 `ns_spmm` 时延）。原 reporter 的 naive `baseline_ms`、`speedup` 不进入配对计算。每个 case 的六个同轮 `reference_ms / solution_ms` 取中位数，再对 case 中位数算等权几何平均；public6、tuning16、holdout12 分开运行与报告。

`references/p4_control.hip` SHA256 为 `9ce92a56bc4fe9202508806f60088de052849bd2d506d3fa1f5125014d956f38`。`references/numeric_long_stage_p8_shortfast.hip` SHA256 为 `9029ad106390e253887aac1dd1c2ea5b009f6d3a33983e78df267a8eca643d60`，仅用于 q01 对照复现，不表示它被晋升为正式版本。

最小生成器依赖集是 `generate_matched_data.py`、`generate_frontier_data.py` 和二者共用的原 `data_common.py`，均逐字节复制。它们的实际 CLI 都是 `--outdir NEW_EMPTY_DIRECTORY`，可单独执行：

```bash
python3 scripts/generate_matched_data.py --outdir /path/new-deep-panel
python3 scripts/generate_frontier_data.py --outdir /path/new-frontier-panel
```

deep 生成器还会生成该轮原 matched diagnostics，frontier 生成器生成 16 tuning + 12 holdout；`reproduce_pairs.py --panel-dir` 只挑选指定 panel，并核对冻结生成器和数据 manifest 的 SHA256。此处重建的是已暴露的历史数据，不能重新声称独立未见留出。两脚本都是标准库确定性生成，不依赖原实验目录或固定机器路径。

本次整理与自检仅在本地 CPU 进行。交付脚本的语法、配对公式及假进程顺序验证不等于在真实 DCU 上重新验证正确性或性能。
