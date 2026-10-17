# 小M中宽独立轮（2026-10-17）

R3宽泛中宽候选因N320/M1025六轮持续约15.6%回退、未改路径组raw-GM不足.99而拒绝。R3 freeze/source/data/成绩保持不动。当前控制仍d429，本轮仅M<=512时采用wholewave tile256，其余恢复d429；M阈值是为限制到较小行数的保守shape启发式，不声称精确occupancy原因。R3全部66输入在本轮仅作exposed tuning。

先2AB/BA×200 public6+tuning66筛选；若值得继续，冻结source/ELF/flags/validator/protocol后用新seed生成24留出（16小M中宽目标，8未改路径含大M中宽），6AB/BA×200独立验收。主估计使用每case六个配对速度比的中位数，再做等case几何平均；同时保留全部pair及raw-GM，不删任何不利观察。此稳健估计在数据生成前预声明，是回应R3未改短路径单pair巨大异常；不能重算或洗掉R3失败。

晋级要求public5中位-GM>=.99、未改组>=.99、目标组>=1.20、全新24组>=1.05；任何case全部6pair持续delay>10%则拒绝。冷/动态独立六对验收同R3，禁止把wall/event混合。仅scnet-new当前h5tk6；所有编译/GPU串行全局锁。官方保护文件/数据/Oct16封存ZIP不动；不自动commit/push/merge。
