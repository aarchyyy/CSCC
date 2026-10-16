# 新一轮 wide dispatch 源码边界审查

2026-10-12。新目录为 `wide-dispatch-round-20261012`，尚未冻结、未进行远程构建或GPU测试。旧421轮的holdout和辅助结果只作为本轮设计依据；不能复制其结果或输入字节来充当本轮fresh验收。

## 唯一源码改动

正式control保持 `55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0`。新候选由旧421逐字复制，只将 `ns_spmm` 第562行的early host条件：

```cpp
if (N >= 128 && N % 4 == 0 && aligned) {
```

替换为：

```cpp
if (N >= 128 && (N <= 256 || N >= 512) && N % 4 == 0 && aligned) {
```

新source SHA256为 `d429c2634b07251ef19c70bd63a21531747ac7d10024f625937c112065b77acc`。旧候选仍为 `421258f87bd9b46d05bfad6c51b72f843cd5586d5c1485ee3549755f9b698144`。

`check_source_boundary.py` 证明新完整文件反向替换这一个唯一谓词后与421逐字相同；整个device/helper/launch前缀及9个device函数定义哈希相同，包括7个kernel与2个FP64 helper。中间宽度将调用的 `csr_dual4_p1` 定义也与正式control逐字相同。没有修改数值guard、device计算、CSR原p顺序、stream转发、地址计算或任何caseID条件。

## 分派边界

- 16B对齐、N%4==0、128≤N≤256：原whole-wave small路径。
- 16B对齐、N%4==0、256<N<512：原control dual-float4路径，block32×8、N tile256。
- 16B对齐、N%4==0、N≥512：原whole-wave dual-float4路径，block64×4、N tile512。
- N>256且B/C任一非16B对齐，或N非4整除：原guarded FP64 wide scalar fallback保持不变。因此257、259、511仍走wide scalar；新增回退的实际向量宽度是260、264、…、508。
- 小N和无效M/N返回逻辑保持不变。

绑定唯一真实源码差异的分派模型枚举N=-2..4096、B/C各4种mod16浮点偏移，共65584项；只有对齐且4整除的260..508落点变化，wide scalar fallback全部保持。另一个独立只读agent也完成完整byte diff和分派枚举复核。

## 复制与隔离

`tools/research_new.py`、`qualify_new.py`、`auxiliary_new.py`、reference-manifest及10个数值/bench/probe validation原件均逐字保留并保存SHA。validation中唯一差异是root明确设计的新 `fresh_design_data.py`，改变数据spec/seed及CPU reference元数据计算，不改变任何算子或验证kernel。三个工具的ROUND/REMOTE绑定新目录。protocol是本轮新建的设计计划，状态 `NEW_DESIGN_ROUND_NOT_FROZEN`，没有复制旧acceptance-freeze、data、raw logs或ZIP；正式553及旧轮421没有改动。

新generator的设计声明在 `reviews/new-data-design.json`：旧22个输入作为已暴露tuning保留旧seed；新的holdout20例采用独立seed，并增加新的中间/宽列规格。CPU refspots改为显式原p顺序double循环。尚未生成holdout或freeze，后续仍需核对新holdout与旧输入SHA不重合；旧tuning不能称fresh验收。auxiliary固定读取新的freeze及holdout manifest，并要求文件名 `dh01_n1027_isolated24773.bin`、6对；新设计保留该id/shape但换seed，build同样需在manifest/freeze准备后进行。若要在新轮prepare同一个GPU数值负控，当前bootstrap未额外复制旧negative候选，root须明确准备该不可变负控输入。

## 已完成的本地验证

`reviews/source-boundary-review.json` 保存完整源SHA、9个device定义SHA、复制文件SHA、唯一unified diff、完整分派枚举范围与编译命令。

control及新candidate均通过本地Mac `/usr/bin/clang++ -x c++ -std=c++17 -fsyntax-only`，使用既有fake HIP stub，readfirstlane由语法stub代替；两侧exit0。新tools及Python validation通过AST compile。此检查只证明普通C++17解析成立，不是HIP设备编译、ISA、数值正确性、资源或性能验证，没有执行生成程序、remote compiler或GPU。

## 尚待验证的设计假设

旧dh09/N320持续退化与旧N260动态首次更新退化提供了收窄whole-wave双float4范围的依据；其原因仍是源码/ISA支持的推断。本轮覆盖整个256<N<512形状带，不按样本ID分派；修复效果须由新的当前环境实验及独立fresh输入证明。

旧N40首次调用代价也未被此host谓词单独处理：该N的计算路径不变，候选仍含更多device实现。模块首次载入/初始化是可能原因，未经因果profiling确认；不能宣称新候选已消除该代价。cold与steady必须继续分别报告。
