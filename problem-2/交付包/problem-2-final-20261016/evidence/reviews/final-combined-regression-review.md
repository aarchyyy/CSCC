# R2 全部主面板与辅助范围回退审查

本记录是供root作接受/拒绝决定的独立审查建议，不是最终交付决定。event26例与辅助10个case-scope共36项，均核对六对；aux strict parser从实际build/measure原始日志重审，与final JSON完全相同。另独立从FIRST/STEADY/DYNAMIC原始观察复算全部辅助中位数、比值、延迟和scope GM。

## 建议取舍与不可掩盖的代价

面向冻结的重复SpMM event主目标，公开去N40五例GM1.237529且6对稳定，fresh20 GM1.462884。保留block+3.55%、N40冷首+9.59%（3对>10%）与serial wall+3.49%的真实代价；N40event异常不归因优化。N127顺序相关、N320近持平，N260动态无pair>10%。不以hidden未知权重掩盖成本；首次调用敏感场景保留553回滚。

N40 cold-first六对均慢，速度比中位0.912531599×，对应延迟+9.5853%；pair0/3/5分别+11.0811%、+20.9407%、+10.2458%。它是真实首次调用代价，不能说噪声或已定位为module载入。N40 serial-wall中位0.966254962×、延迟+3.4924%，六对都慢；独立于event，不允许用N40 event表观改善抵消。

面向本轮冻结的重复SpMM event主目标，可选择接受上述已测成本并保留553作为首次调用敏感场景回滚；代价已量化而非删除，aux未预冻结通过阈值，不能把“未设阈值”解释为无须审查。无官方hidden权重，不能用自造case比例或综合GM为代价算预期收益。

N260四帧中位速度比为1.003576794×、1.012593118×、1.001397550×、1.018816636×；所有24个pair的延迟都小于10%，heavy frame旧约41%持续回退未复现。保留每个反向小回退，不宣称任何动态负载必然加速。

## 证据库存与计算

实际48进程全部exit0；36冷进程共36 first+180 warmup+7200 steady=7416验证，12动态进程各4帧×200=9600 measured validated calls。所有观察finite/guards，误差≤所记录容差；dynamic的reference_inf缺口按原parser limitations保留，不能宣称独立重算所有非零帧global norm。

每pair speedup=control/candidate、delay%=100×(candidate/control-1)；六对速度比中位对应的delay=100×(1/median_ratio-1)。event与三个wall范围分别报告，不混合GM。

## event二十六例

逐case完整理由、六对时间与disposition见同目录 final-main-regression-review.md 及本combined JSON；以下保留逐项索引。

- `block_1024x1024x256_d25.bin`：`accepted_with_rationale`，中位delay +3.5483%，慢pair[0, 1, 2, 3, 4, 5]，>10% pair[]。六对均变慢，中位+3.5483%，两对超过5%，最高+5.8883%；这是实际代价，不能说纯噪声。仍低于冻结的持续>10%拒绝边界，去N40五例GM每对约1.235..1.240，允许保留该有限代价但不承诺未知hidden收益。

- `extreme_2048x2048x512_d1pct.bin`：`accepted_with_rationale`，中位delay -31.6580%，慢pair[]，>10% pair[]。六对均更快；与whole-wave行映射/标量元数据路径相符，当前未隔离行组、tile与SGPR因素，不能把全部收益唯一归因为某一因素或HBM流量下降。

- `longtail_1024x1024x256_d5.bin`：`accepted_with_rationale`，中位delay -25.2436%，慢pair[]，>10% pair[]。六对均更快；与whole-wave行映射/标量元数据路径相符，当前未隔离行组、tile与SGPR因素，不能把全部收益唯一归因为某一因素或HBM流量下降。

- `misaligned_250x130x40_d30.bin`：`measurement_variation`，中位delay -38.5734%，慢pair[]，>10% pair[]。N40算术/分派路径未改；六对速度比1.013..1.931，控制时间11.43..22.15us而候选11.25..15.68us，强烈时序波动。保留全部观察，不把1.628x中位数归因本轮优化；预声明去N40五例作为保守公开改善口径。未测量频率/cache/runtime成因。

- `uniform_1024x1024x256_d50.bin`：`accepted_with_rationale`，中位delay -14.3588%，慢pair[]，>10% pair[]。六对均更快；与whole-wave行映射/标量元数据路径相符，当前未隔离行组、tile与SGPR因素，不能把全部收益唯一归因为某一因素或HBM流量下降。

- `uniform_2048x2048x512_d10.bin`：`accepted_with_rationale`，中位delay -23.9566%，慢pair[]，>10% pair[]。六对均更快；与whole-wave行映射/标量元数据路径相符，当前未隔离行组、tile与SGPR因素，不能把全部收益唯一归因为某一因素或HBM流量下降。

- `dh01_n1027_isolated24773.bin`：`accepted_with_rationale`，中位delay -86.3126%，慢pair[]，>10% pair[]。孤立重行满足scalar split触发条件，六对均显著更快；保留FP64误差guard/原序double重算，不外推为成簇重行或全部稀疏结构的收益。

- `dh02_n259_isolated8191.bin`：`accepted_with_rationale`，中位delay -86.1449%，慢pair[]，>10% pair[]。孤立重行满足scalar split触发条件，六对均显著更快；保留FP64误差guard/原序double重算，不外推为成簇重行或全部稀疏结构的收益。

- `dh03_n192_dense_sorted.bin`：`accepted_with_rationale`，中位delay -18.7115%，慢pair[]，>10% pair[]。六对均更快；与whole-wave行映射/标量元数据路径相符，当前未隔离行组、tile与SGPR因素，不能把全部收益唯一归因为某一因素或HBM流量下降。

- `dh04_n256_dense_unsorted.bin`：`accepted_with_rationale`，中位delay -18.7876%，慢pair[]，>10% pair[]。六对均更快；与whole-wave行映射/标量元数据路径相符，当前未隔离行组、tile与SGPR因素，不能把全部收益唯一归因为某一因素或HBM流量下降。

- `dh05_n192_dense_unsorted.bin`：`accepted_with_rationale`，中位delay -19.3106%，慢pair[]，>10% pair[]。六对均更快；与whole-wave行映射/标量元数据路径相符，当前未隔离行组、tile与SGPR因素，不能把全部收益唯一归因为某一因素或HBM流量下降。

- `dh06_n256_dense_sorted.bin`：`accepted_with_rationale`，中位delay -15.0549%，慢pair[]，>10% pair[]。六对均更快；与whole-wave行映射/标量元数据路径相符，当前未隔离行组、tile与SGPR因素，不能把全部收益唯一归因为某一因素或HBM流量下降。

- `dh07_n256_clustered701.bin`：`accepted_with_rationale`，中位delay -22.5802%，慢pair[]，>10% pair[]。六对均更快；与whole-wave行映射/标量元数据路径相符，当前未隔离行组、tile与SGPR因素，不能把全部收益唯一归因为某一因素或HBM流量下降。

- `dh08_n127_small_scalar.bin`：`measurement_variation`，中位delay +3.4583%，慢pair[1, 3, 5]，>10% pair[1, 3]。该原small-scalar路径未改；AB三对延迟-3.707/-3.485/-2.097%，BA三对+14.901/+11.904/+9.682%，强烈与顺序相关。两对>10%必须保留；并非六对持续退化，不能证明原因已查明，也不能删除不利轮次，中位+3.4583%照报。

- `dh09_n320_midwidth.bin`：`measurement_variation`，中位delay +0.0997%，慢pair[0, 2, 4, 5]，>10% pair[]。新通用dispatch恢复控制dual4，六对约-0.993%..+0.304%、中位+0.0997%，原约13%的持续回退未在本轮复现；说明当前输入恢复接近持平，不是证明任意N320均零开销。

- `dh10_n768_wide.bin`：`accepted_with_rationale`，中位delay -19.5745%，慢pair[]，>10% pair[]。六对均更快；与whole-wave行映射/标量元数据路径相符，当前未隔离行组、tile与SGPR因素，不能把全部收益唯一归因为某一因素或HBM流量下降。

- `dh11_n263_isolated1023.bin`：`accepted_with_rationale`，中位delay -0.4599%，慢pair[]，>10% pair[]。最大行度低于1024拆分阈值，六对约0.4%表观改善；该例作为边界/回退成本检查，接近持平，不宣传为FP64 split收益。

- `dh12_n781_isolated1024.bin`：`accepted_with_rationale`，中位delay -85.5485%，慢pair[]，>10% pair[]。孤立重行满足scalar split触发条件，六对均显著更快；保留FP64误差guard/原序double重算，不外推为成簇重行或全部稀疏结构的收益。

- `dh13_n288_unsorted.bin`：`measurement_variation`，中位delay +0.0076%，慢pair[1, 4, 5]，>10% pair[]。aligned中宽回控制dual4，观察量在约1%内且无一对>10%；按原值保留为近持平，不宣传微小正/负值为新算术收益。

- `dh14_n352_sorted.bin`：`measurement_variation`，中位delay +0.1879%，慢pair[0, 3, 4, 5]，>10% pair[]。aligned中宽回控制dual4，观察量在约1%内且无一对>10%；按原值保留为近持平，不宣传微小正/负值为新算术收益。

- `dh15_n384_unsorted.bin`：`measurement_variation`，中位delay +0.4568%，慢pair[0, 1, 2, 3, 4]，>10% pair[]。aligned中宽回控制dual4，观察量在约1%内且无一对>10%；按原值保留为近持平，不宣传微小正/负值为新算术收益。

- `dh16_n448_sorted.bin`：`measurement_variation`，中位delay -0.0888%，慢pair[2, 5]，>10% pair[]。aligned中宽回控制dual4，观察量在约1%内且无一对>10%；按原值保留为近持平，不宣传微小正/负值为新算术收益。

- `dh17_n480_largeM.bin`：`measurement_variation`，中位delay -0.0119%，慢pair[0, 3, 4]，>10% pair[]。aligned中宽回控制dual4，观察量在约1%内且无一对>10%；按原值保留为近持平，不宣传微小正/负值为新算术收益。

- `dh18_n512_newwide.bin`：`accepted_with_rationale`，中位delay -19.0538%，慢pair[]，>10% pair[]。六对均更快；与whole-wave行映射/标量元数据路径相符，当前未隔离行组、tile与SGPR因素，不能把全部收益唯一归因为某一因素或HBM流量下降。

- `dh19_n640_sorted.bin`：`accepted_with_rationale`，中位delay -8.5170%，慢pair[]，>10% pair[]。六对均更快；与whole-wave行映射/标量元数据路径相符，当前未隔离行组、tile与SGPR因素，不能把全部收益唯一归因为某一因素或HBM流量下降。

- `dh20_n516_tail.bin`：`accepted_with_rationale`，中位delay -16.2499%，慢pair[]，>10% pair[]。六对均更快；与whole-wave行映射/标量元数据路径相符，当前未隔离行组、tile与SGPR因素，不能把全部收益唯一归因为某一因素或HBM流量下降。

## 辅助十项：各scope分别审查

### cold_first_call_wall / misaligned_250x130x40_d30.bin

建议处置：`accepted_with_rationale`。建议明确接受可量化首次调用代价：六对全慢，中位延迟+9.5853%，pair0/3/5>10%，最差+20.9407%。面向冻结的重复SpMM event主目标，可在保留553回滚与完整披露首调用成本的前提保留方案；这不是噪声豁免，不以未知hidden权重或综合GM掩盖代价。较大module只是因果假设，未验证。

六对速度比中位0.912531599×、对应delay +9.585246%；慢pair[0, 1, 2, 3, 4, 5]，>10% pair[0, 3, 5]。

delay%（AB,BA,AB,BA,AB,BA）：+11.081087, +8.459058, +8.932522, +20.940691, +6.288592, +10.245840。

### cold_first_call_wall / uniform_2048x2048x512_d10.bin

建议处置：`accepted_with_rationale`。六对均更快的已测辅助wall案例；保留独立scope结果，不并入event主GM，不推广为所有冷启动或所有孤立重行的保证。

六对速度比中位1.123790276×、对应delay -11.015425%；慢pair[]，>10% pair[]。

delay%（AB,BA,AB,BA,AB,BA）：-5.387261, -14.058888, -12.795851, -9.727384, -8.205832, -12.267227。

### cold_first_call_wall / dh01_n1027_isolated24773.bin

建议处置：`accepted_with_rationale`。六对均更快的已测辅助wall案例；保留独立scope结果，不并入event主GM，不推广为所有冷启动或所有孤立重行的保证。

六对速度比中位6.314304662×、对应delay -84.162943%；慢pair[]，>10% pair[]。

delay%（AB,BA,AB,BA,AB,BA）：-84.132657, -84.123678, -84.126657, -84.193114, -84.215152, -84.243051。

### steady_serial_wall / misaligned_250x130x40_d30.bin

建议处置：`accepted_with_rationale`。建议作为独立wall范围的实际代价保留：六对全慢，中位延迟+3.4924%、每对约+2.68..3.66%，无pair>10%。这是serial operator+requested-stream wait的结果，不等于event范围；N40算术未改，不应称新优化，也不能删除。仅对冻结的重复event主目标作有边界取舍。

六对速度比中位0.966254962×、对应delay +3.492353%；慢pair[0, 1, 2, 3, 4, 5]，>10% pair[]。

delay%（AB,BA,AB,BA,AB,BA）：+3.663854, +3.439068, +3.548805, +3.147958, +2.680771, +3.545694。

### steady_serial_wall / uniform_2048x2048x512_d10.bin

建议处置：`accepted_with_rationale`。六对均更快的已测辅助wall案例；保留独立scope结果，不并入event主GM，不推广为所有冷启动或所有孤立重行的保证。

六对速度比中位1.285694165×、对应delay -22.221005%；慢pair[]，>10% pair[]。

delay%（AB,BA,AB,BA,AB,BA）：-17.879975, -24.825222, -25.238428, -21.432682, -22.332297, -22.109394。

### steady_serial_wall / dh01_n1027_isolated24773.bin

建议处置：`accepted_with_rationale`。六对均更快的已测辅助wall案例；保留独立scope结果，不并入event主GM，不推广为所有冷启动或所有孤立重行的保证。

六对速度比中位7.063269591×、对应delay -85.842251%；慢pair[]，>10% pair[]。

delay%（AB,BA,AB,BA,AB,BA）：-85.860275, -85.841741, -85.868813, -85.839871, -85.840082, -85.842760。

### dynamic_first_after_update_wall / deep_dynamic_N260_0

建议处置：`measurement_variation`。N260已恢复控制dual4，六对delay均<10%，中位近持平。即便总体稍快仍保留所有慢pair；本次重帧原约41%的持续回退未复现。输入更新、stream wait与核验范围独立于event，不能合并GM或宣称任意动态分布零回退。

六对速度比中位1.003576794×、对应delay -0.356405%；慢pair[0, 1, 4]，>10% pair[]。

delay%（AB,BA,AB,BA,AB,BA）：+7.344662, +3.958194, -4.187155, -6.587317, +0.199146, -0.905829。

### dynamic_first_after_update_wall / deep_dynamic_N260_1

建议处置：`measurement_variation`。N260已恢复控制dual4，六对delay均<10%，中位近持平。即便总体稍快仍保留所有慢pair；本次重帧原约41%的持续回退未复现。输入更新、stream wait与核验范围独立于event，不能合并GM或宣称任意动态分布零回退。

六对速度比中位1.012593118×、对应delay -1.243650%；慢pair[4]，>10% pair[]。

delay%（AB,BA,AB,BA,AB,BA）：-1.550899, -0.934478, -0.652891, -2.763459, +0.706567, -2.514822。

### dynamic_first_after_update_wall / deep_dynamic_N260_2

建议处置：`measurement_variation`。N260已恢复控制dual4，六对delay均<10%，中位近持平。即便总体稍快仍保留所有慢pair；本次重帧原约41%的持续回退未复现。输入更新、stream wait与核验范围独立于event，不能合并GM或宣称任意动态分布零回退。

六对速度比中位1.001397550×、对应delay -0.139560%；慢pair[1, 3, 5]，>10% pair[]。

delay%（AB,BA,AB,BA,AB,BA）：-0.820294, +0.247193, -1.072378, +0.349936, -0.415699, +0.138115。

### dynamic_first_after_update_wall / deep_dynamic_N260_3

建议处置：`measurement_variation`。N260已恢复控制dual4，六对delay均<10%，中位近持平。即便总体稍快仍保留所有慢pair；本次重帧原约41%的持续回退未复现。输入更新、stream wait与核验范围独立于event，不能合并GM或宣称任意动态分布零回退。

六对速度比中位1.018816636×、对应delay -1.846911%；慢pair[]，>10% pair[]。

delay%（AB,BA,AB,BA,AB,BA）：-1.027077, -0.195239, -2.628330, -2.469013, -1.216822, -3.063538。

## 交付边界

源码/guard/dispatch及冻结61输入没有改动。此审查未创建最终decision、未执行PDF marker/作者/finalizer、未晋级正式源码。仍须root核对当前实例身份、全正确性门禁与新解压包实际18+6独立审查后作最终决定。
