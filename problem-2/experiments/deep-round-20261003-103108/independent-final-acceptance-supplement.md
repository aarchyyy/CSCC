# N260 first-after-update 专项独立验收补充

专项独立审计通过，已知空CSR帧的direct ns_spmm+传入stream等待没有复现持续退化。
在本次预定诊断覆盖内，默认换版前的完整调用退化疑点已解除；结合原公开主指标、
独立留出与正确性，可接受冻结赢家作为默认版本，并明确保留小退化和原event局限。
此结论不删除原event flag，不修改候选/guard/六轮主指标/留出，不等同每个口径都更快。

## 独立证据和口径

输入来自 first-dynamic-paired/n260-first6 的冻结plan、12份原始log、
12份command/.exit及completed.json。tools/audit_first_dynamic.py没有导入runner、
没有执行进程或GPU，独立重算输出 first-dynamic-independent.json。
原final plan SHA匹配；control和winner仍是原两份源码，common harness/reference/runner
SHA匹配。四份真实flags.make重解析_FLAGS/_DEFINES相等，并分别匹配原final与专项
SHA；generated CMake只替换六个目标名。额外逐个校验两侧10份复制的flags/CMake/
provenance物理SHA，全部通过，结果记录 first-dynamic-independent-review.json。
执行二进制SHA是冻结runner的逐进程快照，本次不宣称重哈希未复制的二进制实体。

6轮AB/BA、12个独立进程，每进程200 repeat ×4帧，control/winner各4800条，
共9600条原值，无重号/漏测；帧36..39名称、M9/K43/N260及nnz=0/341/16505/506
与冻结stage3一致。全部输出finite、guards及max_error<=tolerance通过。
命令来源、log SHA、退出0及依次执行时间均匹配，源/flags未改变。

first是每次外部输入上传/poison/sync后的第一个ns_spmm，非进程首次调用。
计时区间仅direct ns_spmm+传入stream等待，HIP error查询、上传、CPU参考/输出
验证在外；无events，也不在这次刷新后先测一次算子再测serial。
进程开始有一次首帧五次预热，协议预先披露，没有逐帧预热。

## 四帧同轮配对结果

每帧先取各进程200次中位数，再取六轮control/winner比值中位数；四帧分别报告：

- 帧36，deep_dynamic_N260_0，空CSR：1.0651600765270077×；
  六轮比值1.04881793/1.28700999/0.98109641/1.07569052/1.05462963/1.09289449。
  最差0.98109641×约1.93%延迟增加，仅该轮稍慢，没有超过5%的慢轮。
  control进程中位34.16/41.86/33.735/35.245/34.17/35.53μs，
  winner32.57/32.525/34.385/32.765/32.4/32.51μs。
- 帧37，nnz341：4.147212106171717×，六轮范围4.07970–4.22379。
- 帧38，nnz16505：5.134994393799937×，六轮范围5.11280–5.15603。
- 帧39，nnz506：3.9753860530416594×，六轮范围3.95030–3.99076。

所有帧都不触发预先定义的“median ratio<1/1.05且至少4/6轮慢超过5%”。
该定点诊断不是新验收留出，不混成官方分数，不替换原public6 1.04362053518×
或独立holdout12 1.61016048558×，没有利用留出调guard或重挑候选。

## 保留的限制与验收建议

原deep_dynamic_N260_0 event仍为0.78358114×、4/6轮超过5%慢，
instrumented wall仍为0.89985196×。这些历史原值和flag保持不变。
新诊断说明在“上传后first direct call+wait”预定测量中没有持续完整调用退化，
不能由此确定原event现象的硬件/调度原因，也不能称原flag为错误数据。

新诊断只循环N260四帧，首帧预热为N260；原56帧入口首帧预热为N65，
保留其他前序形状/算子历史。原serial还将DeviceBuffers.launch中的两次
hipGetLastError算入计时，新诊断将它们放在外；两者不能直接混算。
因此不能外推所有混合调用历史均无event波动。

公开longtail256三口径约1.2%小退化、unchanged4无显著收益、N40 cold首调
没有证明改善、r5 control动态小帧偏慢等限制仍按原独立验收记录保留。
默认换版可以基于正确性、稳定public/独立holdout收益，以及没有复现的持续
完整调用退化作出；应披露event辅助口径这一反例，不宣称全case全口径胜出。

## 本地解析负例和复核标识

8项负例全部拒绝：800条中重复repeat/frame、漏一条、finite false、
guard false、error超容差、插入events、预热次数改变、帧身份错误。
这些仅修改内存中日志副本，没有更改原始证据或启动GPU。

独立结果SHA：
02b0fcec7c66b6e665ee33f7ba0b6effd633792573d49274d0c0f1a3b1cc294d。
审计器SHA：
111e8765f2be52c996b48c63999c3c9e769a4240ac9e2765a91776149072114a。
