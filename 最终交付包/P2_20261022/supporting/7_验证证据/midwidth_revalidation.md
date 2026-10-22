# Midwidth 完整重新验证结果（2026-10-22）

## 结论

**当前源 `2fe7a85` 的 midwidth 窗口通过 R5 的四项主门槛，R5 的 `unchanged_control=0.961563` 失败没有复现。建议保留窗口。**

| panel | n | GM | 门槛 | 结果 |
|---|---:|---:|---:|---|
| public5 | 5 | **1.000923** | ≥0.99 | PASS |
| unchanged8 | 8 | **1.000979** | ≥0.99 | PASS |
| target16 | 16 | **1.539784** | ≥1.20 | PASS |
| holdout24 | 24 | **1.333874** | ≥1.05 | PASS |
| public（含 N40） | 6 | 1.000938 | 描述性 | — |
| public_N40 | 1 | 1.001017 | 描述性 | — |

- 无 case 出现“六对全部 delay>10%”。
- 全部 360 次 `matched_bench` 的 `MATCHED_POSTCHECK` finite/guards/容差通过。
- 全程持锁、独占 GPU；A/B 只差 midwidth 分派，其余字节相同。

## 协议

- A：当前 `2fe7a85`（含窗口），SHA `2fe7a85…`。
- B：同源去窗口版，仅删除 10 行 `32≤M≤512 && 256<N<512` 分派；SHA `1a4923d6…`；257–511 回落到 `launch_dual4`。
- 30 case：官方 public 6 + R5 fresh holdout 24（16 target + 8 unchanged）。
- 6 对 AB/BA × 200 iter，共 360 次 matched_bench；每 case 六个 ratio 取中位数，再按 case 等权 GM。
- 输入、分组、门槛沿用 R5 `acceptance-freeze.json`；阈值未改。

## 逐 case 结果

ratio = control/candidate；>1 表示有窗口更快。

| case | group | median | min | max |
|---|---|---:|---:|---:|
| block_1024x1024x256_d25 | public | 1.004427 | 0.988047 | 1.025176 |
| extreme_2048x2048x512_d1pct | public | 0.998998 | 0.995629 | 1.000458 |
| longtail_1024x1024x256_d5 | public | 1.002856 | 0.975701 | 1.027479 |
| misaligned_250x130x40_d30 (N40) | public | 1.001017 | 1.000191 | 1.004150 |
| uniform_1024x1024x256_d50 | public | 0.998422 | 0.996514 | 1.001012 |
| uniform_2048x2048x512_d10 | public | 0.999925 | 0.997896 | 1.000577 |
| wmh01_n260_mixed | target | 1.471007 | 1.178408 | 1.473290 |
| wmh02_n264_uniform | target | 1.727568 | 1.725099 | 1.730576 |
| wmh03_n280_repeated | target | 1.980498 | 1.974208 | 1.988523 |
| wmh04_n288_block | target | 1.698080 | 1.691578 | 1.704635 |
| wmh05_n300_mixed | target | 1.746610 | 1.740011 | 1.753757 |
| wmh06_n316_longtail | target | 1.981547 | 1.970975 | 1.991052 |
| wmh07_n320_uniform | target | 1.447444 | 1.442886 | 1.467018 |
| wmh08_n336_emptytail | target | 1.384377 | 1.372773 | 1.388394 |
| wmh09_n352_repeated | target | 1.471006 | 1.461721 | 1.474189 |
| wmh10_n372_block | target | 1.029763 | 1.023252 | 1.035771 |
| wmh11_n384_longtail | target | 1.898291 | 1.877124 | 1.911800 |
| wmh12_n416_uniform | target | 2.572733 | 2.556853 | 2.586900 |
| wmh13_n448_uniform | target | 1.738176 | 1.732171 | 1.740240 |
| wmh14_n472_uniform | target | 1.160106 | 1.155799 | 1.166192 |
| wmh15_n480_uniform | target | 1.134819 | 1.127796 | 1.150287 |
| wmh16_n508_mixed | target | 0.995155 | 0.464593 | 1.013460 |
| wmh17_n260_mixed | unchanged | 1.010219 | 0.979776 | 1.019704 |
| wmh18_n320_uniform | unchanged | 0.999753 | 0.996123 | 1.000790 |
| wmh19_n508_mixed | unchanged | 0.999425 | 0.996159 | 1.003862 |
| wmh20_n260_uniform | unchanged | 0.999349 | 0.997019 | 1.001364 |
| wmh21_n320_uniform | unchanged | 0.999170 | 0.996007 | 1.001920 |
| wmh22_n384_longtail | unchanged | 0.999494 | 0.990520 | 1.011531 |
| wmh23_n40_uniform | unchanged | 1.000364 | 0.997210 | 1.271356 |
| wmh24_n127_mixed | unchanged | 1.000106 | 0.997943 | 1.001723 |

## 关键观察

1. **unchanged8 从 0.961563 变为 1.000979**：8 个未改路径 case 的中位全部在 0.999–1.010，没有再出现 R5 的 0.33x/1.6x 异常。R5 报告本身也指出这些路径的 kernel 源码未改、波动原因未验证；本次高精度 6 对结果支持“当时是计时异常，不是窗口导致的真实回退”。
2. **target16 GM 1.5398**，高于 1.20 门槛，但低于 R5 的 2.0684。当前源的 quad4/NT store/fused mask 等改动改变了各 shape 的相对收益；target 内部差异很大（wmh10 1.03、wmh14 1.16、wmh15 1.13、wmh16 0.995，其余 1.38–2.57）。
3. **wmh16 N508 中位 0.995155，但有一对 0.464593**：六对并非全部 >10% 退化，未触发“全六对”规则；raw 保留，不剔除。该 case 基本无收益，接近噪声。
4. **public 6 全部 ~1.00**（0.9984–1.0044），没有观察到公开集退化。

## 决定与边界

- **保留 midwidth 窗口**；当前 `2fe7a85` 不需要为这段逻辑改源码。
- `CSCC/最终交付包/2610221800最终P2交付包` 已封 `2fe7a85`，本轮只读核对，未修改；本重验结果支持该包保留窗口。
- 这是对窗口的隔离重验，不是新的官方总分；官方 18/18 + Stage3 仍是正确性门槛（已于 2026-10-22 复跑通过）。
- 所有新文件在 `midwidth-revalidate-20261022/`；未修改生产源码、旧证据或最终交付包。

## 证据

- [完整 raw](full_raw.json)
- [可行性报告](FEASIBILITY.md)
- [A/B 源码](../midwidth-revalidate-20261022/sources/)（candidate/control）
- [R5 冻结协议](../midwidth-window-round-20261017/acceptance-freeze.json)
- 运行日志：`/root/private_data/p2-midwidth-feasibility-20261022/results_full/`（远端）
