# 中宽M窗口独立轮（2026-10-17）

R3全中宽因大M/N320持续回退拒绝；R4小M虽target16=2.2332x但M9空动态帧median+10.3869%超过冻结门槛，也拒绝。旧freeze和成绩不改。本轮仅32<=M<=512且aligned256<N<512使用已有wholewave vector4 tile256，其余d429。M窗口是经验保守guard，不证明所有矩阵必然加速。

旧90输入全部exposed tuning；screen两对ABBAx200 public6+tuning90。若通过，先freeze source/ELF/flags/validator/protocol/spec，再新seed fresh24（16窗口目标+8tiny/large/其他不变路径）；6ABBAx200，percase median6 ratios再GM为主，全部raw/perpair和rawGM保留。主阈值public5>=.99、unchanged8>=.99、target16>=1.20、hold24>=1.05；任一case全部6pair delay>10%拒绝；冷动态六对独立门槛同R4，任何frame median delay>10%拒绝。不以综合GM洗失败，不回头重算R3/R4。

当前h5tk6/Z200 gfx906已allocation/free与两轮当前官方18+6；本轮仍重跑控制/候选official18+6、static111/dynamic56/offset/stream，所有编译/GPU串行全局锁。仅scnet-new；官方保护文件/数据与Oct16 ZIP不改，不自动Git提交。
