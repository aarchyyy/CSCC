# 新设计实验数据冻结与本地验证

这是本轮独立研究数据，生成器仅使用 Python standard library，未导入或调用官方生成器，未改官方 data/evaluator/header。只复用历史自制 helper 已说明的 xorshift64* 整数 RNG 语义；所有 seeds 均改为 20261011 系且所有 22 个 M/K/N 与旧 frontier 28 项均不同。

目前已经冻结生成器与两组 case specifications，且仅生成 tuning。holdout 未生成，未测任何候选，也没有访问其时延。未来生成 holdout 必须提供 `--acceptance-freeze` JSON，含 `frozen:true`、非空 `candidates` 与 `protocol`；root 应在其中保存候选源 SHA、全部 guard、完整配对统计/正确性/动态/冷启动计划，并在生成前确认完成。这是显式打开留出集的门禁，不能仅提供空布尔开关。

冻结哈希：

- `validation/fresh_design_data.py`：`5f420a658e78443668731a038e37b1b967aad28a83038ed89a886f95b2a00dc6`。
- `data/design-specifications.json`：`f39140a705eea1284cddb3eab8082f6997bc18b972a97dcff38d3edea22e898f`。
- `data/tuning/manifest.json`：`2960c7629ec29b59c7bdc5597fd0a68cb8b46f4cb0d3ff5dcd6cc317784c43f3`。

## Tuning：10 项、13,472,456 字节

1. N128 / M137 / K383，密度约 50%，sorted。
2. N192 / M145 / K509，密度约 50%，unsorted。
3. N256 / M513 / K641，密度约 60%，sorted。
4. N256 / M521 / K769，密度约 45%，unsorted。
5. N256 / M257 / K1027，前 13 行 degree617，其余21；重行簇跨多个连续 CTA。
6. N257 / M81 / K281，单行 degree4099，其余3，重复且无序长行。
7. N777 / M89 / K353，单行 degree16387，其余3，重复且无序长行。
8. N511 / M79 / K83，0/1/2/3/4/7/11 混合短空行。
9. N259 / M83 / K71，全空行。
10. N512 / M257 / K2303，degree115，B=4,716,544 字节，大于4 MiB。

B 大于4 MiB只说明逻辑分配大小，不证明恰好跨越真实卡的 L2 容量。其他数据的逻辑 B 字节也不是实测外部显存流量。

## Holdout：12 项、计划13,955,932字节，目前仅规格

- 新 isolated：N1027 / M101 / K431 / degree24773；N259 / M107 / K199 / degree8191。
- 四个 dense sorted/unsorted 组合：N192/K1151、N256/K1409、N192/K1409、N256/K1151；M129/137/145/153，密度约45%–50%。
- 新簇长行：N256 / M281 / K1123，前15行701，其余17。
- Scalar小N127：M173 / K331 / degree67。
- 中宽N320：M193 / K587 / degree103；宽N768：M199 / K269 / degree43。
- 守卫 degree 边界：N263 / M109 / K211 / degree1023；N781 / M117 / K257 / degree1024，其他行均3。这两项用于覆盖边界，不构成只改变degree的因果配对。

不同 M/K/N/seed/排序组合提供新结构验证，不保证覆盖官方隐藏分布，也不保证统计独立的真实生产 workload。较小 M 便于控制整体体积并覆盖填充不足场景；真实公开大 M 的完整计时仍须单独保留，不能用这组小矩阵替换。

## 已完成的本地验收

- C++17 probe 的 CPU stub 语法检查与16变体摘要逻辑模拟通过（另见 `probes-review.md`）；不当作GPU证据。
- Python AST与CLI help通过。
- 所有 tuning files 完成 exact NSSP-v1 编码、实际 row_ptr/nnz/column范围、sorted/unsorted、finite输入及 double-reference spot 检查。
- 整组 tuning 在内存确定性重新生成，与全部 `.bin` 字节和完整 manifest 一致；不写入第二份数据。
- 再次生成 tuning 被拒绝，原文件未覆盖。
- 没有 acceptance-freeze 时生成 holdout 被拒绝，而且没有创建 holdout目录。
- 本轮22个shape与旧 frontier28个shape无交集。

文件证据在 `data-local-verification.json`、`tuning-generation.log`、`tuning-determinism-verification.log`、两个 negative-control logs。数据 manifest 保留每项 seed、分段 SHA、大小、实际 nnz、完整 CSR统计、重复/无序行数、B/C分配、逻辑 FLOP/字节和 double reference spots。

## 后续用法

```text
python3 -B validation/fresh_design_data.py --panel tuning --verify-existing
python3 -B validation/fresh_design_data.py --panel holdout --out data/holdout --acceptance-freeze acceptance-freeze.json
python3 -B validation/fresh_design_data.py --panel holdout --verify-existing --acceptance-freeze acceptance-freeze.json
```

冻结规格后不能修改生成器再继续复用本轮 spec；其代码 SHA 变化时脚本直接拒绝。所有 writes 采用 exclusive create，且只允许新实验 root/data 下的独立子目录。数据的随机有限权重不是数值恶例；fp64/改变归约顺序路径仍需单独强抵消、精确舍入、溢出与 NaN/Inf门禁。
