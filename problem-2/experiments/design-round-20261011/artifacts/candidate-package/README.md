# 第二题设计升级候选包：待最终验收，不能作为新的 final 提交

本包提供可审查、可编译的 HIP/C++17 候选及已完成的实卡证据。它没有替换正式源码，也没有通过最终六对与全新留出的 GPU 验收。

当前正式版仍是 `55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0`；原 `problem-2-final-20261005.zip` 保留。候选是 `421258f87bd9b46d05bfad6c51b72f843cd5586d5c1485ee3549755f9b698144`。最终六对曾因没有Pod在启动前退出69。随后用户恢复容器，实际卡变为Z100SM；hipMalloc(128)在libgalaxyhip段错误，未改动正式控制退出139，正确性0项、性能0项。这仍不是候选的性能成绩，需修复运行环境后再续跑。

## 本次实际改变

- 对齐且 N≥128：每个 wave64 处理一行，以 readfirstlane 使行号和 CSR 元数据进入标量路径。小列宽 float4+p4；宽列宽双 float4，tile512。
- 宽标量 fallback：CTA 内最大行度≥1024且≥4倍次大行度时，将孤立重行分给8个行槽，用 double 乘积与部分和、LDS归约；差异界≤0.0005才接受，否则按原 p 顺序用 double 重算该输出。
- 小 N、非对齐以及其余条件继续使用安全回退。所有有效调用一个 kernel，使用调用者 stream，不缓存 CSR，不排序、不分配 scratch、不调用第三方 SpMM/GEMM。

## 已有证据与尚缺门禁

组合的两对 AB/BA×200 筛选覆盖公开6例及新 tuning10例。公开 GM1.247447、tuning GM1.677843；N40源码未改且短调用时间波动明显，不能把这个公开GM当最终提升。单独 Group64 的独立公开筛选GM1.191884。组合的两个孤立重行 tuning 样本约7.21×和7.31×。

组合已通过111个静态样本、56个同地址动态帧、偏移与多stream验收，以及11类数值样本的正反22次调用。去掉误差门禁的实卡负控在三个强抵消案例各正反两次，共6次明确失败。实际 matched ELF 确认标量 s_load，重行 kernel 静态 LDS18464B；静态资源不能直接证明动态 occupancy。

仍待：组合官方完整18/18入口、冻结后的六对×200公开+新holdout12例、24次阈值/尾CTA GPU调用、独立进程冷启动与动态首调用补充、全新解压包的实卡运行测试。详见 `STATUS.json`。holdout生成时 source/guard/计时协议已冻结，尚无它的 GPU 性能成绩。

首版候选 ZIP（SHA `2dd08440…`）已完成远程全新解压、输入校验及两版 `test_spmm` 编译。正式与候选 ELF 均与此前实验逐字节相同，详见 `evidence/remote-archive-build-review.json`。这一回执没有调用 hipMalloc、运行 kernel 或执行测试。本修订只补严复现输出检查并加入该回执，冻结的候选源码、holdout和计时协议没有变化。

## 环境与编译

上次有效实测为 Z200SM_80/gfx906、wave64、64CU；DTK25.04，实际编译 flags 已随 evidence 保存。需要 CMake≥3.16、C++17、HIP/DTK或ROCm。Mac只能检查包和文档，不能据此验证DCU性能。

```bash
python3 scripts/reproduce.py verify
./build.sh --out /tmp/p2-candidate-build
```

构建只复制到新的输出目录，不覆盖包或官方输入。DTK25.04默认检测 `/opt/dtk-25.04/.hyhal`；其他安装请设置 `CMAKE_PREFIX_PATH`。未使用 fast-math。`测试代码/CMakeLists.txt`、header、评测器、run_all均为受保护原件；独立 wrapper仅重命名构建目标。

## 正确性与性能复现

官方数据需使用赛事原始目录，脚本严格核对6个静态和8个dynamic文件的SHA。

```bash
python3 scripts/reproduce.py public --data-dir /path/to/official/数据集 --out /tmp/p2-public-repro --iters 200
python3 scripts/reproduce.py gates --out /tmp/p2-gates-repro
python3 scripts/reproduce.py paired --panel public --data-dir /path/to/official/数据集 --out /tmp/p2-public-pairs --pairs 6 --iters 200
python3 scripts/reproduce.py paired --panel holdout --out /tmp/p2-holdout-pairs --pairs 6 --iters 200
```

`public` 直接运行官方 evaluator，严格检查每个正确性进程及六例性能输出，不等同于运行 `run_all.sh`。其框架朴素 baseline 与当前正式控制不同。配对只用两侧 matched `candidate_ms`，完整测 ns_spmm、5次预热、default-stream HIP events、16B偏移C并检查两端哨兵和finite。每对两个独立进程，顺序AB/BA交替；每case取六个control/candidate比值中位数，再按case等权几何平均。新复现结果须独立记录，不能混入旧screen；随包数据在首轮测量后也不能再称全新留出。

阈值验证源已做本地语法与CPU核对，尚未在卡上运行。可用 `build --target probe_cold_call` 或 `probe_dynamic_first` 生成补充入口，其输出为独立的wall/serial测量口径，不能与静态event结果合并。

## 阅读与限制

`report.pdf` 是候选审查报告，`study/`提供模拟答辩和8节点学习路线。`evidence/`保留真实日志、源码/二进制/flags SHA和负控，`references/`保存正式控制及数值反例实现，`data/`是独立研究输入。

block公开例在组合筛选中约慢4.9%，新机制的净收益需要逐case审查。隐藏数据分布、官方权重与对手成绩未知，当前不能据此保证获奖、预测名次或断言硬件上限。FP64分段并不对任意强抵消自动更准确；其误差保护、fallback和数值门禁都不能省略。选做 `ns_spmm_fused_mask` 保留模板 no-op，未计入成果。
