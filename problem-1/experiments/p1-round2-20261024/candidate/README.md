# 第一题标准语义 RoPE 独立候选

报告日期：2026-10-17，实验跨越 2026-10-16 至 2026-10-17。此包通过44项完整输出/配置门槛与6次新版完整evaluate，两个版本各三轮。生产尚未安装，未向组委会提交；新参考只在隔离目录生成。

此目录必须整体使用，含七个推理文件；请先核对 source-manifest.json 的每个SHA256。入口submission.py的SHA仍为 `6921871189594600b66753d8d6c0704c182ff5c50c9374b191254cb8ff305a00`，新旧身份差别在native/support；不能只上传入口或与旧native/support混用。

七文件为：

- `candidate_support.py`：`41832356328ec8d0b9313e74eafeb5a7643f68cdd0e524c8b5382d945fefba37`
- `native_027.py`：`2b5836cdca6cce370b1df0fe6bb440f927d80fac94e060eb08cd0b6bf4f62483`
- `rope_exact.build.json`：`50863241dd8007c17af6e4797815aa7bce4c2b88a8f96a97de7aae94de6115d8`
- `rope_exact.hip`：`ff7f5df1fef059d1af8c783ecc38d8f9b061d6d4c7f722ea26fe06c0d3e2a8fd`
- `rope_exact.py`：`b457f8fd25da21a32b477b9e6965ff8e213676f3da6f08b2a6dc5170caad9f02`
- `rope_exact.so`：`1d7ca6c4d1cc91acc2c319a21c7bcdacf18c41963946af33d6cd49bef7ca4932`
- `submission.py`：`6921871189594600b66753d8d6c0704c182ff5c50c9374b191254cb8ff305a00`

默认：standard生成语义、双保留线程/流/私有KV、容量192、metadata-only重置、通用prefill宽度1..64、原FP16 RoPE。64之后的支持输入走eager prefill；不超容量的decode使用图。每次forward数值和RoPE的原FP16舍入阶段保持。

依赖已有可工作的HIP/DCU PyTorch与Transformers环境；随包rope_exact.so要求设备架构与rope_exact.build.json一致，不符会拒绝。package不含模型、数据、参考或评测器；验证需使用更新后的官方代码与当前环境标准参考，不使用旧schema参考。

正式验证前应清理旧 TOKEN_SEMANTICS/PREFIX_* 等提交环境变量或明确采用此包默认，避免旧legacy覆盖默认。create_runner(model_id)接口保持；相关指标与证据边界见 validation-report.md。

## 独立复验用法

准备一个独立的完整赛题 `code` 目录，合并官方更新，并保留原有完整 `models/`、`data/` 和 `check_env.py`。本更新包只含部分覆盖文件，不能把该补丁目录直接当成完整运行目录。将本候选包解压到独立位置；以下占位符需替换为真实绝对路径。

```bash
cd "<已合并官方更新的独立完整code目录>"
bash run.sh --submission baseline --model "<模型绝对路径>"
bash run.sh --submission "<解压后的submission绝对路径>" --model "<模型绝对路径>"
```

第一条评测命令使用新版 run.sh 在该独立目录重建当前设备/软件环境匹配的标准参考，并完成 baseline 评测；第二条使用同一模型与参考评测整套候选。请保留完整七文件和相邻manifest，不修改生产目录或复用旧schema参考。

本次实际六个独立进程直接调用了新版 `eval/evaluate.py`，没有运行新版 `run.sh` 的 check_env、参考重建和评测完整包装链。以上是依据更新脚本给出的复验用法，不表示该包装全链已在本轮实测通过。

此包是已测可复核候选，不代表所有优化中全局最优；真实batch单次筛查的结论仍以报告为准。独立审计SHA：`2b627e445a59a917395e065e5996b93d79b34bb5b92aaecd40a2bf8a8b769dd8`。候选zip不包含本次完整原始证据，请保留其对应实验目录。
