# 第二题最终交付：动态CSR SpMM

冻结版本d429，技术报告不超过20页。主提交源码是`测试代码/solution_template.hip`；公开接口`ns_spmm(M,N,K,...)`。`references/current_control.hip`是553对照与回滚版本，不是另一份提交源。无需第三方SpMM/GEMM库；选做的fused-mask接口保持未实现，不宣称其加分。

## 环境与构建

实测：海光Z200SM_80，gfx906，wave64/64CU，DTK25.04，HIP6.1.25065，C++17。官方CMakeLists、header、evaluator和run_all保持原字节。ROCm上的构建需由使用者确认目标arch与安装路径，本包不声称已在其他卡验证。

```bash
export CMAKE_PREFIX_PATH=/opt/dtk-25.04/.hyhal
python3 -B scripts/reproduce.py verify
bash build.sh --out /tmp/p2-final-build-20261016
```

`--out`必须是全新、包外目录。该入口构建control和最终候选，保存实际flags、源码/ELF回执和命令退出码。若只需提交解题源码，使用`测试代码`中的CMakeLists即可：

```bash
cmake -S 测试代码 -B /tmp/p2-final-cmake-20261016 -DCMAKE_BUILD_TYPE=Release
cmake --build /tmp/p2-final-cmake-20261016 -j2
```

## 公开正确性和性能复现

```bash
python3 -B scripts/reproduce.py public --out /tmp/p2-final-public-20261016 --data-dir 数据集 --iters 200
```

该portable入口直接运行官方evaluator：每版4内置+6静态+8动态=18项正确性，再跑6项性能；它不冒称执行了run_all。完整官方入口也可使用，构建输出放包外：

```bash
BUILD_DIR=/tmp/p2-final-run-all-20261016 BENCH_ITERS=200 bash 测试代码/run_all.sh
```

## 深度门禁与面板复现

```bash
python3 -B scripts/reproduce.py gates --out /tmp/p2-final-gates-20261016
python3 -B scripts/reproduce.py paired --panel public --pairs 6 --iters 200 --out /tmp/p2-final-paired-public-20261016
python3 -B scripts/reproduce.py paired --panel holdout --pairs 6 --iters 200 --out /tmp/p2-final-paired-holdout-20261016
```

研究数据已随包提供，不运行官方数据生成器。holdout20只在本轮冻结后首次生成；对本包再次运行属于已暴露输入复现，不能重新声称新鲜留出。tuning22包含上一轮已暴露的12份留出。

## 已验证结果与代价

与553控制版相比，六对AB/BA×200的预声明去N40公开五例GM为1.237529×（吞吐约+23.75%，等效延迟约-19.19%；各pair1.235040..1.240107×）；全新20例留出GM为1.462884×。完整公开六例原始GM1.295398×，其中N40路径未改且表观速度比波动较大，不将其额外贡献归因新优化。

两版公开18/18；各111静态、56动态、90偏移和4流族；候选数值22/22、边界24/24；无数值门禁负控恰有6次预期失败和16次通过。动态N260原有持续回退消除。

公开block中位延迟+3.55%；N40首次调用wall延迟+9.59%，连续调用加stream等待+3.49%，均如实保留。首次调用敏感可构建`references/current_control.hip`的553版本，不修改本封存包。较大module导致首调用成本仅为假设。

实卡源码包独立解压重建、两版各18正确性+6性能已通过。最终含报告ZIP另外封装，全新解压校验并确认代码/数据与已测源码包逐字一致；最终ZIP的后续独立复现将以外部、绑定ZIP哈希的验收回执记录，不混入本报告的冻结主成绩。原始证据及范围见`evidence/审计索引.md`。

## 材料

- report.pdf / report.md：技术报告。
- study/模拟答辩.md：先回答再定位源码的代码答辩。
- study/学习路径.md：八节点学习路径与过关检查。
- study/给老师的进展.md：可直接转发的说明。
- evidence/：原始日志、独立复算、源码/ELF/flags绑定与回退审查。
- MANIFEST.json / SHA256SUMS：完整文件清单与SHA256。

缺少官方隐藏评分、排名与对手结果，不能由这些面板推算可靠获奖概率。后续平台更换的容器当前是否Ready须独立检查，不能沿用本次已完成实例的PASS。

当前环境补充：17:41已在新Pod lrzm2实际通过HIP分配/释放，设备Z200SM_80；这是独立恢复检查，不把早上sf7fd实例的成绩拼接到新实例。最终ZIP哈希对应的重建记录以外部验收回执为准。
