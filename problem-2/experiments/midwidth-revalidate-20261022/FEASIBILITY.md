# Midwidth 重新验证：可行性报告（2026-10-22）

## 结论

**路径可行，但必须用 R5 的 `matched_bench`，不能用官方 `test_spmm --bench`。**

- 隔离可行：从当前 `2fe7a85` 复制出“无窗口”控制版，只删除 10 行 midwidth 分派；`diff` 仅此一处。
- 构建/正确性可行：两版都编译成功，6 个 case（3 target + 3 unchanged）两版全部 `正确性: PASS`。
- 官方 `--bench` 不可行：只输出 3 位小数，µs 级用例被量化成 1.000000；N508/N40/N127/N256 全部无法分辨。
- R5 `matched_bench` 可行：12 位小数、`MATCHED_POSTCHECK` finite/guards 全过；短配对已看到稳定方向。

## 隔离方式

| 版本 | 文件 | SHA256 |
|---|---|---|
| candidate（有窗口） | `sources/candidate.hip` | `2fe7a85…` |
| control（无窗口） | `sources/control.hip` | `1a4923d6…` |

`control` 仅删除：

```cpp
// Midwidth window: ...
if (aligned4 && M >= 32 && M <= 512 && N > 256 && N < 512) { ... return; }
```

其余字节与 `2fe7a85` 相同；257–511 回落到 `launch_dual4`，与 d429 行为一致。

## 官方 `--bench` 为什么不够

官方输出示例：

- `wmh01_n260_mixed`：candidate 0.006 ms / control 0.009 ms → 1.5x；
- `wmh19_n508_mixed`：两版都打印 0.012 ms → 1.000000；
- `wmh23_n40_uniform`、`wmh24_n127_mixed`、`et_dt03_n256_dense_sorted`：全部 1.000000。

3 位小数对 6–17 µs 的 case 分辨率不足，不能用来判定 3.9% 级别差异。

## R5 `matched_bench` 短配对

3 对交替、200 iter、12 位小数；ratio = control/candidate（>1 表示窗口更快）。

| case | 分组 | median ratio | 三对 ratios |
|---|---|---:|---|
| wmh01_n260_mixed | target | **1.485609** | 1.4856 / 1.4729 / 1.4911 |
| wmh11_n384_longtail | target | **1.925523** | 1.9260 / 1.9255 / 1.9044 |
| wmh19_n508_mixed | unchanged | 0.996642 | 0.9982 / 0.9955 / 0.9966 |
| wmh23_n40_uniform | unchanged | 0.997578 | 0.9965 / 0.9976 / 1.0033 |
| wmh24_n127_mixed | unchanged | 1.000232 | 1.0002 / 0.9989 / 1.0010 |
| et_dt03_n256_dense_sorted | unchanged | 1.000248 | 1.0002 / 0.9995 / 1.0010 |

与 R5 的 0.33x/1.6x 异常相比，这次短配对没有出现大幅抖动；N40/N127 都在 1.000 附近。但这只是 3 对短测，不能替代 6 对冻结协议。

## 完整重验方案（可行）

- A/B：当前 `2fe7a85` vs 同源去窗口版，`matched_bench` 已构建。
- 30 个 case：public 6 + R5 fresh holdout 24（16 target + 8 unchanged）。
- 6 对 AB/BA × 200 iter，共 360 次进程；per-case 6 个 ratio 取中位数，再按 case 等权 GM。
- 门槛沿用 R5：public5 ≥ 0.99、unchanged8 ≥ 0.99、target16 ≥ 1.20、holdout24 ≥ 1.05；任一 case 六对全部 delay>10% 则拒绝。
- 预计 5–10 分钟；全程持锁、新目录、不改生产/不碰 `CSCC/最终交付包`。

## 边界

- 本报告只做 feasibility；没有修改 `2fe7a85`、官方文件、旧证据或最终交付包。
- 完整重验若 unchanged8 仍 <0.99，则不保留窗口；若通过，则再讨论“保留/调窗口/移除”的优化决策。
