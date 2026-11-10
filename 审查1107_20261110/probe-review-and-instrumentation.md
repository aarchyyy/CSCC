# 远程环境恢复后的探针兼容性与诊断边界

日期：2026-11-10。只读复核了现有 `probe_finite_and_dispatch.py`，未修改它；新增两个可复用脚本。没有运行 GPU、没有加载模型，也没有在本机安装 torch。三个脚本本地 AST 解析通过；真正的远程执行结果须另存，不能将静态兼容性判断称为已实跑。

## 现有 NaN/dispatch 探针

对 PyTorch 2.4.1 / Transformers 4.46.3 的调用兼容，没有发现阻止运行的问题：

- 导入原 `native_027.py` 不执行 `create_runner`，通过 `__new__` 绕过模型加载和 Graph 捕获。
- 所有张量明确位于 CPU；`sdpa_kernel(MATH)` 只切换选择器，不发射 GPU 运算；`DynamicCache` 在此是空状态容器。
- `_generate_chunk` 所需的 `device/tokenizer/model/_sync/batch_replay/prefill_chunk_size/semantics` 均提供；singleton 不访问 `last_batch_stats/replay_rtol` 等 batch guard 字段。
- 注入 prefill NaN 时，预期256次模拟 forward，首批token为0；注入 decode NaN 时，预期首token为1、之后为0，仍共256次模拟 forward。每个模型调用只有三个 logits，负担极小。
- dispatch 探针短暂替换基类方法后恢复；没有构造真实 Qwen2 模型，不影响独立测试进程以外的状态。

限制：该脚本捕获异常并把它放进 JSON，进程仍可退出0；必须检查 `results[*].raised`、错误信息与字段，不得只看退出码。它证明候选在真实 torch NaN 输入下的控制流，不能证明实际 Qwen2 在官方样本上已经出现 NaN。

建议在独立诊断进程中运行：

```bash
python3 probe_finite_and_dispatch.py /隔离审查目录/原包/submission/native_027.py
python3 probe_sdk_dispatch.py
```

`probe_sdk_dispatch.py` 读取实际安装的 SDK 版本、Qwen2 模块路径和SHA256、SDPA映射类、forward归属及源码行号，不构造模型、不调用GPU API。若已经在自己的复测 harness 中构造了原始 runner，可在不增加 forward 的情况下进一步输出实际层类型：

```python
from probe_sdk_dispatch import collect_dispatch
print(json.dumps(collect_dispatch(runner), ensure_ascii=False, indent=2))
```

这样可以把“官方v4.46.3源码推断”升级为“这个远程镜像及当前runner的实际类结构证据”。

## 单步数值检查与性能隔离

`diagnostic_single_forward.py` 只提供函数 `inspect_single_forward(runner, prompt)`。它对已加载且空闲的原候选模型，执行一个不超过64输入token的 eager 前向，用真实 `torch.isfinite/isnan/isinf` 检查输出 logits。它不改源码、不装 hook、不修改权重；使用独立 DynamicCache，数值异常时抛出 FloatingPointError。其返回记录固定带有 `diagnostic_only=True` 和 `performance_valid=False`，并且不返回延迟指标。

调用示例：

```python
from diagnostic_single_forward import inspect_single_forward
print(json.dumps(inspect_single_forward(runner, "请简要介绍计算机。"), ensure_ascii=False, indent=2))
```

证据边界：这是“同一已加载模型的短输入单次 eager 前向”检查，不能声称覆盖 HIP Graph replay、全部 decode、中间长块或A/C全集。结果有限仅说明这一次的 logits 有限，不证明候选自己实现了强制检查。

**不要直接给捕获完成的 Graph runner 加 Python forward hook 后声称检查了 replay。** Python hook 在 Graph replay 时不会重新执行；若在捕获时执行 `.all().item()`，会引入捕获不允许的 CPU 同步，也改变捕获行为。若使用 hook 检查普通 eager 生成，须记录实际 hook调用次数和覆盖范围，所有包含该同步检查的延迟均属于诊断路径。

原性能应在独立进程、原包原入口、无诊断hook/patch环境下运行并保存原始官方结果；诊断结果单独保存，禁止把插桩后的计时与原始性能混用。单步诊断脚本不注册任何持久hook，但仍建议结束诊断进程后再开始正式三轮复测，避免临时缓存/allocator状态与诊断开销干扰性能解释。
