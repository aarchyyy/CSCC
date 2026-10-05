# 第二题最终提交：动态 CSR SpMM

最终默认源码为 `composite_r2p4_dual4_coop`，SHA256：

`55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0`

本包满足 HIP/C++ 源码、CMake 编译脚本、技术报告 PDF（不超过 20 页）、复现说明四项提交要求。`测试代码/CMakeLists.txt` 只编译正式实现；`references/` 内的旧 p4 和 longstage 仅供比较，不加入默认 target。`ns_spmm_fused_mask` 是模板选做 no-op，未实现；本包验收与结论仅针对 `ns_spmm`。

## 环境与构建

实测海光 Z200SM_80（gfx906，wave64，64 CU），DTK 25.04 / dcc 24.10、clang 15、HIP 6.1、CMake 3.26.3。需要已有 HIP SDK、C++17、CMake≥3.16、make、Python3。运行前加载平台提供的 DTK 环境，使 `hipcc` 与 `cmake` 可用；脚本不安装依赖、不连接远程或创建实例。

```bash
hipcc --version
cmake --version

# 在当前目录运行；输出目录必须不存在
bash build.sh --out /tmp/p2-final-build

# 也可直接使用原始 CMake
cmake -S 测试代码 -B /tmp/p2-direct-build -DCMAKE_BUILD_TYPE=Release
cmake --build /tmp/p2-direct-build -j2
```

DTK 使用 `hip_add_executable`；标准 ROCm 可回退 CMake 原生 HIP 分支。实际 Release flags 为 `-O3 -DNDEBUG -std=gnu++17`，DTK 编译至 gfx906/gfx926/gfx928/gfx936，LLVM inline 选项相同，无 fast-math。ROCm 其他硬件的构建/性能须自行验收，不能直接套用本卡结果。接口声明见 `测试代码/ns_spmm.h`，实现见 `测试代码/solution_template.hip`；接入组织方 evaluator 时使用这两份正式文件。

## 公开正确性与性能

组织方 `数据集/` 必须包含六个根目录静态 `.bin` 和 `dynamic/frame_00.bin` 至 `frame_07.bin`。本包不包含数据二进制或可执行文件，使用组织方提供的原数据，SHA 清单见 `evidence/public-data-sha256.json`。

```bash
python3 scripts/verify_public.py \
  --data-dir /path/to/数据集 \
  --out /tmp/p2-public-verification
```

依次通过四个内置、六个静态、八个动态正确性测试（总计 18/18），然后六个静态 case 各 benchmark 200 次。每次构建与测量在新目录保留 source、flags、data SHA、命令、日志和退出码，失败同样留档。默认正式源码已经在原 DCU 的干净提交目录通过该命令：18/18，六个静态 benchmark 完成，实际 `test_spmm` ELF 与冻结 q01 control 逐字节相同，编译 flags/defines 也相同。见 `evidence/clean-build/`。

原 `测试代码/run_all.sh` 依赖相邻的 `数据集/`；若希望沿用该入口，可将组织方数据放置/软链接在包根的 `数据集/`，再执行 `BENCH_ITERS=200 bash 测试代码/run_all.sh`。提供的 Python 验证入口允许数据放在其他位置。

## 六轮配对复现

```bash
# 旧 p4 → 正式组合；公开六例
python3 scripts/reproduce_pairs.py --comparison p4-to-final \
  --data-dir /path/to/数据集 --out /tmp/p2-paired-public

# 重建历史深度轮十二项留出再复现；目录均须新建
python3 scripts/reproduce_pairs.py --comparison p4-to-final \
  --panel-dir /tmp/p2-deep-data --panel holdout --out /tmp/p2-paired-holdout

# 正式 → 长行研究候选；不会改默认源码
python3 scripts/reproduce_pairs.py --comparison final-to-longstage \
  --panel-dir /tmp/p2-frontier-data --panel holdout --out /tmp/p2-longstage-holdout

# 只验证配对公式及独立假进程次序，不使用 GPU
python3 scripts/reproduce_pairs.py --selftest
```

六轮独立进程 pair 顺序 AB、BA、AB、BA、AB、BA，每进程 200 次；每 case 取六个同轮 `reference_ms/solution_ms` 中位，再等 case 几何平均。双方都取自身 reporter 的 `candidate_ms`，不用框架 naive 的 `baseline_ms`。各面板单独测量和报告，不合成官方得分。`--out` 拒绝覆盖旧目录。生成的数据已经在历史验收中暴露，不再称为“新未见留出”。详细参数和边界见 `reproduction-notes.md`。

## 最终结果与取舍

正式组合相对旧 p4：公开固定六例 **1.043620535×**，独立十二项留出 **1.610160486×**；六 pair×200，公开各轮 18/18。公开两个 N512 分支获益，其余四项接近持平；longtail 略有回退，原 N260 空帧 event flag 和首次完整调用专项均保留在报告。

后续 longstage q01 相对正式版：公开 **0.996460054×**，新十二项留出 **1.066650198×**；孤立超长行约 **2.349146×**，但收益集中，短行诊断存在持续退化。最终保留正式版，长行候选只作为研究参考。完整判定、动态不利值、逐 case 原值和原因边界见 `report.pdf`、`evidence/decision.json` 与 `evidence/acceptance-review.md`。两组倍数分母不同，不能相乘；不存在已验证的官方得分/排名或硬件理论上限结论。

## 文件与证据

- `测试代码/`：正式实现、公开头文件/evaluator、原 CMake 与 run_all。
- `report.pdf`、`report.md`：技术报告与可编辑正文。
- `scripts/`、`validation/`：无第三方数值库的确定性生成、精度 reporter 与配对脚本。
- `references/`：两份研究对照源码，均非默认实现。
- `evidence/deep-final/`：正式组合晋升的冻结 plan、原始日志与独立复算。
- `evidence/frontier-final/`：q01 最终六轮日志、退出码与冻结计划。
- `evidence/barrier-final/`：四例已知诊断的六轮原始证据与独立复算。
- `evidence/clean-build/`：本提交源码干净构建与 18/18 证据。
- `SHA256SUMS`、`MANIFEST.json`：本包文件身份与冻结决定。解压后先核对清单。

日志中绝对路径是历史测量的来源标识，不能在其他机器直接重放旧 plan 的路径；在新机器使用上面的可移植命令。完整冻结二进制/数据镜像留在原实验归档，用于字节审计，不包含在参赛包。随包独立审查给出原始镜像与工具 SHA，避免把文本原值重算误称为在本包重新哈希了未随包的 ELF。

实现不调用 rocSPARSE/cuSPARSE/hipBLAS/GEMM 作为主体。组织方提供的接口、evaluator 与生成器来源及项目自产代码范围见 `NOTICE.md`。
