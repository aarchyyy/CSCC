# 本轮复现与边界

输入基准：`control/solution_template.hip`，SHA256 `9ce92a56bc4fe9202508806f60088de052849bd2d506d3fa1f5125014d956f38`。正式源码在本轮结束前不修改。三个候选独立从该文件生成；diff/SHA见 `candidates/`。

实际远端容器：`/root/private_data/cscc-p2-next-round-20261003-085852`；对应已有主机共享目录 `/work/home/scnros34z4/cscc-p2-next-round-20261003-085852`。现有 `dcu-run` 自动发现运行中的Pod，不固定名称；使用前做 `rocm-smi` 和设备探针。不能并发性能任务，不安装组件。

`package` 指向已经逐文件SHA核验的前轮冻结公开包。控制和候选在 `versions/<version>/测试代码/` 编译；从 `candidates/` 拷贝相应solution和同一CMake。公开header/test/run_all/生成器/14数据保持不变，公开数据不重生成。`source-manifest.json`保护原包，`protected-current-manifest.json`保护本地正式文件；两者的solution/CMake历史版本不同，不能混用。

## 本轮命令

所有实际命令、UTC时间和退出码保存于本地 `logs/*.command.json`；远端独立工具日志和退出码在 `logs/`，取回至本地 `remote-logs/`。脚本拒绝覆盖既有标签，复现必须新建实验目录或新标签。

1. `tools/screen.sh VERSION screen 50`：相同Release flags，公开正确性与独立finite/guard正确性先通过，再跑冻结run_all。
2. `tools/panel.sh VERSION screen tuning 50`：完整63静态/32动态/对齐/stream门槛及20调优正确性，随后分别测6公开precision和20调优precision。
3. `tools/n40_round.sh VERSION ROUND 200`：单文件/六文件 × 有/无正确性前置；旧vector4和当前p4交替三轮，共24次N40测量。
4. `tools/codegen_v2.sh VERSION`：仅静态编译，无GPU启动；使用现有bundler/objdump/readelf，保留assembly、metadata和辅助工具不可用记录。单gfx906检查构建使用测量构建的相关前端flags；它不是实测occupancy或带宽分析。
5. `tools/acceptance_round.sh VERSION ROUND`：控制组与唯一入围候选交替三轮，200次、5次warmup。分别保留原公开入口、公开precision、调优precision、冻结留出precision、扩展与公开动态serial call+wait。

最终候选在 `selection-before-holdout.json` 预先固定，没有根据留出结果修改分派或代码。留出第一次计时之前用 `validate_next --dataset ...` 完成全矩阵finite/guard验证。`dynamic_bench.hip`只复用现有正确性与动态计时函数，不重定义误差阈值。扩展流验证加入N512/777；宽N加入非二进制精确的signed cancellation和16387项长行。

## 数据与解析

自定义28项：20调优、8留出。`custom-data/spec.json`固定种子和形状；`manifest.json`记录每项行统计与SHA；`sha256-manifest.json`核验二进制与元数据。生成器 `scripts/generate_custom.py`拒绝覆盖，独立重生成校验见 `custom-data-validation.json`。源码包不含bin；可按固定spec生成，公开bin另从已冻结公开数据复制。

解析命令：`python3 tools/summarize_round.py --include-holdout`，只写 `results-draft.json`。正式 `results.json`由最终关闭检查后生成，不被解析器覆盖。日志内失败的诊断构建检查、辅助反汇编失败均保留，使用新标签修正；这些失败发生在相应性能测量之外。

## 计时含义

原公开入口按文件独立进程、bench-only；precision同一进程顺序逐文件，先run_correct。两者调用相同run_bench，事件覆盖200次完整ns_spmm调用，外部H2D、分配和进程/module冷启动不在事件区间内。若实现内部有统计/分配/初始化/规约，它们属于调用，不能从计时中剔除；本轮源码均无此类额外步骤。

动态输入每帧改变CSR/value/B，同地址复用。event是第一调用；serial call+wait是同一更新输入上再次poison C后的独立第二调用，包含host dispatch、函数内部工作与stream等待，外部H2D/poison在外。不将这些数据称为完整应用端到端延迟。

几何平均以每case三轮中位数分别计算，另保留逐配对轮几何平均、中位数/范围及逐case退化。公开、调优、留出、动态各自汇总，无官方权重。5%为预先规定的工程门槛，不表示统计显著或获奖线。

## 回滚与未覆盖范围

控制源码和CMake不可覆盖；文档修改前备份到 `control/`。最终是否换版见 `RESULTS.md`。本轮不能增加第四个候选，除非线程组织与宽N预载各自验收有效；没有可靠证据时不组合。fused mask仍未实现；其他设备、官方隐藏数据、冷启动和应用级H2D端到端不在验证范围内。
