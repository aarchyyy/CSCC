独立解析 s05/s06 子日志，重算88/66条 PRECISION观察，共154条。全部同label/同dataset/50iter比值、完整public6/tuning16几何均值及最差case与现有screen-analysis完全一致；分母使用试验版candidate_ms，对照使用current_control的candidate_ms，未使用naive baseline_ms。未读取或混入原公开单文件run_all timing，也未读取holdout。结果分别在 [independent-screen-s05.json](independent-screen-s05.json) 和 [independent-screen-s06.json](independent-screen-s06.json)。

每个version-label的19项configure/build/gate/precision任务均有一致的command/log/exit记录，exit0、原日志SHA和candidate源码SHA核验通过；两panel记录的binarySHA相同，flags与同label control相同。重复的control、min64_full、composite在s05/s06的source/binary receipt/flags也不变。随后补核root从NFS只读复制的 timed-binaries-s05s06：另三版完整实际EXE和源码均匹配全部10份precision receipt；测试CMake相同，precision CMake是精确target改名，flags/link/build只规范化version路径后与control逐字节相同。control先前已有匹配actual保存副本，至此所有本次version均有actual binary SHA证据。新增三版尚未做ISA/resource提取；原报告SHA与此补充的snapshot逐文件SHA保存在JSON addendum，所有原证据未改。

另外单独核了新增 frontier_deep_validate configure/build/run三项记录和准确312门槛：每版72个不同静态case、96个不同dynamic frame、12个same-address suite summary及唯一final marker全部存在；名称、shape、nnz、每条finite误差/容差与声明一致。216个静态launch来自每case三次调用的harness协议，不能误写成312条独立PASS行。原frontier324和stage3继续单独保留。本次新增独立工具没有修改旧s03/s04审计或已发布工具。

主要筛选证据如下，所有数据均是一次50iter事件平均，尚非最终配对验收：

- `sharedB_p16_min64_full`：s05 public6几何均值1.07022、tuning16为1.00849；s06 public6降至0.90038、tuning16为1.01137。s06 longtail原值为428.512812µs，对照164.390638µs，只有0.38363063倍（延迟约2.607倍）。s05同case是151.395366µs，对照164.835155µs，约1.08877倍。source、recorded binary及flags相同；大回退必须保留，原因未解决，不丢弃或归因为环境。
- ft03短行回退持续存在：min64_full s05为10.377600µs/对照8.432000µs，0.812519倍；s06为9.910400µs/8.576020µs，0.865356倍。仅s05的min64版同case也只有0.803844倍。
- `composite_shared64_stage8` 的public6均值为s05 1.08351、s06 1.06839，tuning16为1.11654/1.11359；但ft03仍为0.817560/0.834371倍。s06 multi-file N40为0.945609倍，单轮超过5%延迟回退；不与原single-file N40口径混算，或因源码路径没变就删掉结果。

因此现有screen支持composite有继续资格验证的局部价值，同时保留短行代价；min64_full不能依据s05正均值直接接受。这里不选择最终winner，不计算置信区间，也不作环境、cache、LDS或occupancy归因。后续actual binary与完整重复配对证据仍必要。
