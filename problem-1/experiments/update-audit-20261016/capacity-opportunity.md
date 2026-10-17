# 标准生成语义新增一格 Decode Graph 覆盖范围

2026-10-16，只读源码推导。审查对象是本轮独立候选 `adapted/native_027.py`，SHA256 `2b5836cdca6cce370b1df0fe6bb440f927d80fac94e060eb08cd0b6bf4f62483`。未修改被测源码，未新增远程模型或性能运行。

## 推导结论

固定 `PREFIX_GRAPH_CAPACITY=192`、`max_new_tokens=128`，在输入 token 数 `W` 大于 0 时：

- 旧 `legacy_baseline` 要执行 128 次 decode，Graph 支持条件为 `W + 128 <= 192`，所以 `W <= 64`。
- 新 `standard` 把 prefill 已算出的首 token 直接纳入输出，只需 127 次 decode，Graph 支持条件为 `W + 127 <= 192`，所以 `W <= 65`。

这来自 `ExactPrefixGraph.supports()` 第 115–117 行的 `steps = max_new_tokens - (semantics == 'standard')`，并非新加缓存或扩容。旧生产版本的这一方法也已有相同计算；本轮候选把标准语义与原双路/pre-fill Graph 配置接通，使它在新版标准参考下可用。`W` 是 tokenizer 后的 token 数，不能替换成字符数。

**新增覆盖是 prompt 恰为 65 tokens、最多输出 128 tokens 的请求，现在可以进入 Decode Graph。** 它的 prefill 仍沿 eager forward；通用 Prefill Graph 银行没有从 64 扩成 65。不能称完整请求都进入 prefill+decode Graph，也不能将此源码覆盖变化直接换算为实际加速倍数。

## 分派路径和边界检查

候选源码行号如下：

1. `ExactPrefixGraphPool.generate_encoded()` 第 368–371 行用同一个 `supports()` 将请求放入 supported 或 dynamic。standard 下，65×128 被划入 supported；66×128 仍划入 dynamic。
2. `_worker()` 第 358–360 行在存在 prefill bank 时调用其 `generate_encoded()`。bank 第 245–246 行发现宽度 65 没有 prefill 捕获图，调用保存的 `self.original_generate(encoded, count)`。该绑定指向 `ExactPrefixGraph.generate_encoded()`；这是回到 eager prefill + Graph decode，**不是**调用 dynamic `_generate_chunk`。
3. `ExactPrefixGraph.generate_encoded()` 第 124–126 行检查 `range(W, W + steps)` 中每个图已捕获。65×128 的范围是 `range(65,192)`，即图编号 65…191，共 127 张；捕获范围是第 90 行的 `range(1, capacity)`，即 1…191，全部存在。
4. prefill 在第 134–141 行重置元数据并写入缓存位置 0…64，将位置计数设为 65。第 146–147 行先返回 prefill 首 token，然后第 148–152 行回放 127 次 decode，写入缓存位置 65…191。最后一个返回 token 已由位置 191 的 forward 计算，不需要再把它送入缓存，因此最大可见缓存长度正好为 192，没有访问位置 192。
5. 旧语义的 65×128 需要图编号 65…192，且缓存最大可见长度 193，超过容量而被拒绝。旧 64×128 需要图编号 64…191，恰好可用。新 66×128 也需要到位置 192，所以仍被拒绝。边界没有差一位。
6. EOS 提前停止可能让实际执行变短，但 `supports()` 先按请求的最坏步数判断；不能因某输入可能早停而将 66×128 静态视为受支持。

## 本轮已有门槛和仍未验证的部分

`gate_updated.py` 第 272–286 行的真实 DCU 门槛设计覆盖两组独立边界：

- 64/65-token 输入各生成 3 tokens，要求两条都属于 Graph 请求，其中 64 使用 Prefill Graph，65 使用 eager prefill；完整输出与 live dynamic singleton 比较。
- 190-token 输入生成 3 tokens：`190 + (3 - 1) = 192`，要求走 Graph；生成 4 tokens：`190 + (4 - 1) = 193`，要求走 dynamic。两者都与 live dynamic singleton 比较。这验证相同容量公式的等号/越界分派。

应在 `evidence/gates-adapted.json` 回传并通过独立审计后，才把这些真实 DCU 门槛称为已实测通过。目前本地新增的 `independent_control_review.py` 的 72 项控制检查中，也用候选真实方法和伪 tensor 执行了 65×128 的精确容量情况；这是 Python 控制流证据，不是 GPU 数值或性能证据。

**本轮没有专门测量真实 DCU 的 65×128 形状，也没有该形状 eager dynamic 与 Graph 的配对耗时。** 因此当前可下结论为“源码上新增了一类可进入现有 Decode Graph 的请求，通用容量边界有对应门槛”，不能宣称“65×128 已获得多少收益”。六次原 evaluate 的总体收益也不能单独归因于这一个边界，除非测量数据确实包含该形状且进行了隔离对照。
