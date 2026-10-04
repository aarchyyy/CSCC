# Deep round 20261003-103108：已验收并原样晋升

2026-10-04。本轮全部任务完成，无运行中的GPU工作；末次SMI为0%/49C/25W。正式源为55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0，本地best/候选/实际DCU编译source相同。旧p4 9ce92a56bc4fe9202508806f60088de052849bd2d506d3fa1f5125014d956f38回滚在control。promotion.json记录19其它保护文件未改。不能重跑已完成轮次覆盖原日志。

## 当前结果和证据入口

优先RESULTS.md、results.json、promotion.json、final-artifact-manifest.json、acceptance-review.md、independent-final-acceptance.md与evidence-map.md。公开固定/随机/原入口1.0436205/1.0445682/1.0443735×；新留出1.6101605×；公开动态完整serial基本持平。原event空N260退化仍保留，首次完整调用专项另证明本诊断条件无持续退化；首调不承诺加速。数据/口径不能合并成官方成绩。

原始最终六轮：final-paired/qualified-coop6（plan/SHA、每任务command/.exit/log、paired-results）。独立重算：independent-qualified-coop6-compared.json；解析器tools/audit_final_pairs.py不导入冻结执行器。专项：first-dynamic-paired/n260-first6、first-dynamic-independent.json、first-dynamic-protocol.json、tools/audit_first_dynamic.py；9600输出全部保留且真实flags/CMA在artifacts/versions中。执行器和原选择/guard未因留出/专项改变。

## 环境与连接

本地根：此目录。容器 `/root/private_data/cscc-p2-deep-round-20261003-103108`；host NFS `/work/home/scnros34z4/cscc-p2-deep-round-20261003-103108`。原scnet SSH与已装dcu-run自动发现当前运行Pod。final Pod t5ccf，screen hh79m、最早preflight q8vk5；不同Pod阶段边界在日志，最终六pair在同一最终Pod。实际Z200SM_80/gfx906/wave64/64CU、DTK25.04/dcc24.10 clang15、CMake3.26.3。

读取run-config及最后*.command.json后再启动工作。先检查GPU/已有进程，勿并发/抢占，不装新组件、不改DTK、不重置或新建实例。NFS root owner因tar变化，后续tar用唯一文件名上传host父目录，再由容器解包；COPYFILE_DISABLE=1 tar --no-xattrs防止Mac AppleDouble。

## 原公开入口

在兼容DCU/DTK上，原目录与14个冻结bin保持：

```bash
cd problem-2/第二题/测试代码
BENCH_ITERS=200 bash run_all.sh
```

双方原run_all已各六次18/18，正式solution/CMA/header/test/run_all及bin与受测版本一致。源码copy后无需再把相同源码的同样测试当新的优化实验。原CMake默认Release四arch gfx906/gfx926/gfx928/gfx936，无fast-math。

## 本地独立复算

```bash
cd problem-2/experiments/deep-round-20261003-103108
python3 tools/audit_final_pairs.py \
  --directory final-paired/qualified-coop6 \
  --compare-summary final-paired/qualified-coop6/paired-results.json \
  --output audit-replay-unique.json
```

输出采用exclusive创建；换唯一名字，绝不覆盖既有审核。首调用专项复核CLI见tools/audit_first_dynamic.py --help，同样唯一output。汇总源全部保留；漏一轮/失败/.exit或SHA不符拒绝成功。源码交付包含source及结构化证据，完整rawlog/bin/ELF留在本目录，要完整复算须恢复这些原材料。

## 远程重放（只是复现，不是新的独立留出）

使用当前冻结versions与数据、确认GPU空闲后，freeze/run使用新name，旧目录不可复用：

```bash
python3 problem-2/experiments/deep-round-20261003-103108/run_remote.py \
  --name replay-deep-unique \
  --command 'cd /root/private_data/cscc-p2-deep-round-20261003-103108 && python3 tools/final_paired.py freeze --selection selection-before-holdout.json --name replay-unique && python3 tools/final_paired.py run --name replay-unique'
```

上述执行计时，保持单GPU串行；不要在本轮已暴露holdout上调参。新的架构里程碑需新调优/未打开留出。连接凭据不在源码包。

## 回滚

```bash
cp problem-2/experiments/deep-round-20261003-103108/control/solution_template.hip \
   problem-2/第二题/测试代码/solution_template.hip
```

control保留source/CMA/旧README/HANDOFF；CMA本轮未改变。若恢复文档，也从control复制相应文件，并记录回滚原因。更早vector4在teammate-audit/20261003/reproduction/previous-best，不能误当本轮p4控制。

## 历史错误与边界

- 早期extract_actual遗漏llvm-objcopy显式OUTPUT，计时后重写binary、末SHA检查exit1。十份首测副本与fatbin/两个CO逐字节恢复proof通过；只使用修复后的提取工具。异常计数和失败日志不删除。
- 两次final freeze因Mac._*.bin元数据失败，均在新holdout访问前；set去重不足，最终显式排除AppleDouble、原数量与SHA仍严查。候选/指标/evaluator不动。
- 14新增数值压力使splitodd四项实测失败，拒绝默认；外层诊断exit0不代表每个候选正确。保留loss/overflow的独立exit1。
- 98新bin=70诊断/16调优/12新holdout，111生成文件独立重建吻合。旧28仅回归；4项说明性metadata旧值从实际CSR重新统计，不篡改冻件。
- source-manifest验证原public package，protected-current是本轮p4+正式配置；final plan分别验证实际control/winner/source/flags。protocol早期86/48统计已被final111/56/90+14扩展，不把历史状态当当前。
- profiler单指标已校准相对规模，但Fetch绝对读量仍不明；不补乘4、不宣称动态occupancy或HBM减少。阶段文档中的“pending/source-only”指作者当时状态，最新结论以RESULTS/审查/plan为准；RUNBOOK-before-promotion保留阶段原文。

源码包生成工具tools/package_deep.py拒绝覆盖、检查所有entry SHA及ZIP完整性。final-artifact-manifest/promotion/README/HANDOFF和审查完成后才打包；若将来修改任何included文件，应生成新日期/标签交付，不覆盖此包。
