# 匹配数据本地完整性复核

结论：**数据字节、匹配实验不变量及冻结 SHA 通过；四项派生元数据需从实际 row_ptr/col_idx 重算。** 本次仅做本地检查，没有运行 GPU，也没有读取留出性能结果。

`data/` 与独立重新生成的 `/private/tmp/cscc-deep-data-replay-20261003-2128/` 全部 **111 个文件逐字节一致**。其中 SHA 清单包含 110 个文件，清单自身是第 111 个文件；98 个 bin 合计 156,702,420 字节（149.443 MiB）。spec、全局/分组 manifest、文件列表一致，生成器实际 SHA 与 spec/manifest 冻结值一致。

- `generate_matched_data.py`：`b6b94974ca377f7c16c07d43ca656536fca7f901cabf214bef2b4acb5500f674`
- `data_common.py`：`2357fce7e108e34bab8baedefde94f17287bc47ec0bd51971d8d70fffead7951`
- `data/spec.json`：`63f309fe8862584f6c188945d4d62080be8ca5d2c6ab5c46cc5bdff9cb689b3f`
- `data/manifest.json`：`3f2f2e84eceed1f2671424050130553eab77595a000e50b0e823c57278a68972`
- `data/sha256-manifest.json`：`430211c577b2ae781e68493f82d74e2c5bfbf32edf49faaa2cbbe79b08d074c0`

独立使用 `struct.unpack` 解析全部 70 个诊断 bin，检查标准头、长度、CSR 合法性、分段 SHA、行长统计、有效 FLOP 数及 distinct B 行字节数；没有直接接受生成器写出的布尔断言。

- 尾部：18 组三元组、54 个文件，全部 M384/K512；同组三份 row_ptr/col_idx/value 字节完全相同。逐 B 行证明 N127→128→129、255→256→257、511→512→513 的完整较短前缀一致，包括中间宽度到最大宽度，而非只比最短前缀。
- M OFAT：M512/1024/2048，K2048/N512/degree205，较小 CSR 是最大样本的完整行前缀，B 字节完全相同。
- K OFAT：K512/1024/2048/4096，M1024/N512/degree128；row_ptr/value 相同，B 是同一最大 B 的行前缀。列索引随 K 按同一归一化整数抽样扩展，逐项满足 powers-of-two 的整数缩放关系。该族主动改变有效列地址分布及工作集，也会改变重复列率，因此不是“仅改变分配大小”的实验。
- degree OFAT：8/32/128/256，M1024/K1024/N512；B 相同，每行较小 degree 的 ci/value 是 degree256 的逐项前缀。
- 行序：三份 M768/K1024 的 B 相同，行置换是完整双射，每行 ci/value 和 p 次序保留；grouped 按行长递增，interleaved 精确交替使用排序后的短/长两端。
- 全局列重标号：从两份 bin 的完整 B 行字节独立恢复 1024 项置换，而非调用生成器 RNG；证明 B 行为双射、每项新 ci 是对应旧 ci 的置换、value/row_ptr 不变，故每行每个 p 的数学乘积及加法顺序保持。

12 个新留出 shape 与 seed 均未出现在上一轮 28 个样本中。这里只读取留出文件作 SHA/字节复现检查及核对规格，没有计算或观察任何性能。

发现的元数据问题（**保留已冻结文件，未就地修改**）：

- `wide_M512_K2048_d205` 的 `pattern_details.unsorted_column_rows` 记录为 2048，实际为 512；M1024 同项实际为 1024。
- `wide_multitier_interleaved` 与 `wide_multitier_grouped` 的 `pattern_details.heavy_rows` 沿用原 scattered 行位置；重排后仍有 76 个 degree≥256 行，但位置应按各自实际 row_ptr 重算。

这四项来自共享基底派生说明的复用，不影响 bin、CSR不变量或 `row_stats`。后续统计应从 bin 推导，或另存修正说明，避免修改已冻结 SHA。另有 `data/diagnostics 2/` 空目录，无文件，不影响文件清单或复现。
