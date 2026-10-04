# 分段求和拒绝证据

新增正确性专用14个bin在numerics/，与98个冻结性能bin分离，不改变公开数据或holdout。生成器scripts/generate_sum_order_pressure.py保存逐文件SHA、fp32原次序和double参考，均无性能计时。M9/K1/行8长16384，4096恰为4/8段边界，B=1。

loss压力：p4095=2^25、p4096=-2^25、p4097=1。原p顺序及CPU double都为1；局部partial的-H+1舍入丢失单位。splitodd在N257/N777误差1，原容差0.0013，exit1。

overflow压力：p4095=-1.8e38、4096/4097=+1.8e38、4098=-1.8e38。原fp32顺序所有中间值有限、最终0；split的局部2H溢出，N257/N777非有限，exit1。

p4_control及composite_r2p4_dual4全部14通过。最终合作读取组合composite_r2p4_dual4_coop全部14通过，并保留原111/56/90及stream门禁。失败单例日志与.exit保留于logs/*-numerics-*；外层numerical-order-check.exit0表示诊断脚本完成，不表示所有候选通过。无法用公开18/18与早期长行检查替代更强数值验收。

此前split的3.9/7.4倍仅是局部性能，已因实际正确性失败拒绝默认。top2共同异常行虽然有真实最长链依据，但同一fp32分段算术仍会失败，未继续构造默认版本。不以形状身份屏蔽这些数值输入，不放宽误差。fp64分段也不能普遍保证任意动态范围的抵消等价，未仅换类型后宣称问题解决。安全方向为保留逐p累加并合作读取CSR。
