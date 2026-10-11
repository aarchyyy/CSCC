# 冻结辅助验收独立解析器

`analyze_auxiliary.py` 仅本地读取证据，不调用 SSH、HIP compiler、GPU 或 runner，不改变候选、probe、freeze 或交付包。CLI：

```bash
python3 problem-2/experiments/design-round-20261011/reviews/analyze_auxiliary.py \
  <auxiliary-measure目录>/run.log \
  --build-log <auxiliary-build目录>/run.log \
  --out problem-2/experiments/design-round-20261011/reviews/final-auxiliary-independent.json
```

两个目录都必须保留工具实际生成的 `command.sh`、`command.json`、`exit-code.txt`。解析器绑定命令中 payload 和完整实际远程 Python body、当前新账号 runner 路径、固定 553/421 源码、冻结文件、三个 probe/stage3 hash、三份输入 header/hash，以及独立成功 build 的四个 ELF receipt。measure 的四份 receipt 和每进程内嵌 receipt 必须与 build 完全一致。实际 flags 的 wrapper 路径分别用工具的 `<PROBE_SOURCE_DIR>` 规范化验证 receipt，并用 freeze 的 `<MATCHED_SOURCE_DIR>` 规范化验证共同 compiler SHA `32f8a2a…`；双方同时污染编译选项也会被拒绝。

按工具实际循环逐条解析 6 对 AB/BA 共 48 进程：36 cold、12 dynamic。每个 cold 必须具备首调用、5 warmup、200 steady、正确汇总、206 次逐调用有限/guard/误差检查和真实 exit 0；每个 dynamic 必须具备原 checker selftest、固定四帧 36–39、每帧 200 个正确有序观测、warmup/pass/exit 0。两个作用域共检查 7416 次 cold 调用和 9600 次 dynamic 测量调用。最终唯一 `AUX_POSTCHECK` 必须与原 receipt、三个 input 和 protected manifest 逐项相同，随后唯一 PASS，两轮 outer exit 均为 0。

报告分别输出 `cold_first_call_wall`、`steady_serial_wall`、`dynamic_first_after_update_wall`，各有逐 case 六个 paired ratio、median of six ratios、逐 pair equal-case GM。所有 ratio 为 control/candidate；额外列出 candidate delay >10% 的 pair。三个作用域均是 ns_spmm 加调用方请求 stream 的等待，外部准备与验证位于计时区间外；不会加入 event 主指标，也不会自动作最终 promote 决定。

已运行的证据是 **synthetic / no GPU**。重放命令：

```bash
python3 problem-2/experiments/design-round-20261011/reviews/auxiliary_fault_injection.py
```

`auxiliary-synthetic-proof-20261012/` 保存虚构 ELF/timing 的完整 build/measure bundles、独立正例报告、CLI 报告及故障注入结果。正例报告显式 `actual_GPU_validation_claim=false`，日志首行显式 synthetic marker，需 `--synthetic` 才可解析。正例 1.25 ratio 是生成器预设数字，不是实卡速度。

85 个负控包括重复/缺项/out-of-order、错 pair/order/version/target/case/shape/nnz、缺 selftest、非有限/零/负 timing、有限和 guard 失败、误差超限、cold tolerance 或 summary 不一致、错误 requested stream/scope、build/measure receipt 不一致、postcheck 的 source/validator/ELF/flags/input/protected hash 错误、缺 postcheck、非零 process/outer/build exit、缺 evidence 文件、错 runner、synthetic 未明确选择，以及双方实际 compiler flags 同时污染。独立只读复核额外找出并修复了容差放大、同输入跨调用/版本容差不一致、有限 timing 产生非有限 ratio/median/GM 的边界；对应负控也按预期拒绝。

仍需区分的协议证据边界：

- 辅助 ELF 不在 event 的 acceptance-freeze.json 中；解析器以独立成功 build bundle 固定辅助 ELF，再与 measure 和 postcheck 比较。
- dynamic 观测没有 reference_inf，不能从日志重算其 tolerance；冻结 stage3 源内检查原容差，解析器验证 finite、error≤已输出 tolerance 和真实成功退出。
- 这里的 requested-stream wait 不替代 stage3 的 adversarial stream dependency gate。
- freeze 的 postcheck 字段是绑定 payload 身份，不是远程再次读取 acceptance-freeze.json；source、validator、ELF、flags、input 和 protected manifest 的 postcheck 字段确由实际重读产生。
- 未冻结辅助性能阈值；报告给出逐 case/pair 回退供审查，不把 event 的 1.05 阈值移植到这些 wall scopes。

本地合成解析成功不代表 runtime gate 恢复、不代表新的 GPU correctness/performance 通过。
