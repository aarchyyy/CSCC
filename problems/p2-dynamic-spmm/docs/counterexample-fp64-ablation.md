# P2 对抗反例修复方案 BW 实卡（gfx936）对照实测报告

> 本报告为封板交付（`ctrl_21c851e8`）之后开展的专项硬件消融实验记录，用于定量评估“全路径补齐 FP64 累加守卫”与“保持 47 VGPR / 20 Waves/CU 占用率台阶”之间的系统工程权衡。原始实测数据归档于 [`../evidence/counterexample_ablation/`](../evidence/counterexample_ablation/)（[`phase1_9suites.json`](../evidence/counterexample_ablation/phase1_9suites.json)、[`phase1_adv_isa.json`](../evidence/counterexample_ablation/phase1_adv_isa.json)、[`bench_public_4x200.json`](../evidence/counterexample_ablation/bench_public_4x200.json)、[`bench_gen_3r.json`](../evidence/counterexample_ablation/bench_gen_3r.json)）。

## 1. 测试背景与对照版本锁定

在闲置海光 DCU BW 节点（`gfx936:sramecc+:xnack-`，DTK 25.04，`rocm-smi` 实测前后均为 `50.0C` / `68.0W` / `0% VRAM` / `0.0% HCU`）上，对以下三个版本进行源码级同台 A/B/C 对照（已封板交付源码 `../src/solution_template.hip` 保持只读未修改）：

| 代号 | 对应角色 | SHA256 | 修复策略说明 |
| :--- | :--- | :--- | :--- |
| `ctrl_21c851e8` | 封板交付控制版 | `21c851e840d6554274b770af511badf783c2b57c1cfbc03cc0d6e52817fca667` | 与封板 `src/solution_template.hip` 逐字节一致 |
| `cand_targeted` | 局部定点修复候选 | `9b8dc8e66b15770aafdfa0b339f5985eed0c127d00bb034456d23ca43b6d8423` | 仅修改原 3 个小矩阵反例命中的 `csr_vector4_tile`（顺序 `double`）与 `csr_small_4wave_vector4`（重行带 `k_split_ok` 误差界+`double`，轻行调 `accum_fp64_p4` `double`） |
| `cand_global` | 全 CSR 路径泛化候选 | `e9175df3c09417d34363ecd9eeb7db7275708b1434d7da0e43621626608dcd92` | 在对齐主分派的全部 CSR 核函数上推广顺序 `double`（如 `csr_vector4_tile`、`csr_dual4_p1`、`csr_wave64_narrow64_fast`、`vector4_fast_p4`、`csr_dual4_full_b2_fast`、`csr_quad4_b2_fast`）及带 `k_split_ok` 误差界守卫的 K-split `double`（如 `csr_mid_4wave_2row_vector4`、`csr_small_8wave_dual4_full`、`csr_dual4_partial_fast`、`csr_large_final` 含 BSR 与 8-Wave 重行路径） |

---

## 2. 正确性与对抗边界覆盖率实测（7 项极端反例 + 18 项公开 + 9 套独立验证）

所有三个版本均在 BW 节点通过公开 18 项检查（`pub_18=15/15`, `pub_fails=[]`）；`cand_targeted` 与 `cand_global` 在 9 套独立验证（`stage3_validate`、`dynamic`、`extended`、`fused_mask_probe`、`holdout`、`heavy_tail_probe`、`boundary_probe`、`shape_probe`、`adv_probe`）上均以退出码 `rc=0` 通过（[`phase1_9suites.json`](../evidence/counterexample_ablation/phase1_9suites.json)）。

但在 **7 项高精度/病态抵消对抗用例**（原 4 项小规模反例 + 3 项放大至 `M=1024` 以命中 `csr_large_final` 的同构用例）上，三版本差异如下（[`phase1_adv_isa.json`](../evidence/counterexample_ablation/phase1_adv_isa.json)）：

| 对抗用例（含放大规模） | 命中主分派路径 | `ctrl_21c851e8` | `cand_targeted` | `cand_global` |
| :--- | :--- | :--- | :--- | :--- |
| `fp32_bounded.bin` (`M=3, K=4097, N=1`) | `csr_wave64_scalar_tile2`（`!aligned4`, 已用 `double`） | PASS (`0.000000e+00`) | PASS (`0.000000e+00`) | PASS (`0.000000e+00`) |
| `fp32_aligned.bin` (`M=3, K=4097, N=68`) | `csr_vector4_tile`（`aligned4`, `64<N<=256` 且 `N<128`） | FAIL (`1.953125e-03`) | PASS (`0.000000e+00`) | PASS (`0.000000e+00`) |
| `fp32_bounded_degree759.bin` (`M=8, K=759, N=128`) | `csr_small_4wave_vector4` 轻行（`M<=256`） | FAIL (`1.031579e-03`) | PASS (`0.000000e+00`) | PASS (`0.000000e+00`) |
| `fp64_split.bin` (`M=1, K=1024, N=128`) | `csr_small_4wave_vector4` 4-Wave 重行拆分 | FAIL (`1.000000e+00`) | PASS (`0.000000e+00`) | PASS (`0.000000e+00`) |
| `degree759_large_1024x759x256.bin` (`M=1024, N=256`) | `csr_large_final` 轻行（`M>=640`） | FAIL (`1.031579e-03`) | **FAIL (`1.031579e-03`)** | PASS (`0.000000e+00`) |
| `degree759_bsr_1024x768x256.bin` (`M=1024, N=256`) | `csr_large_final` Dual-4 BSR 路径 | PASS (`2.831325e-05`) | PASS (`2.831325e-05`) | PASS (`0.000000e+00`) |
| `fp64_split_large_1024x1024x256.bin` (`M=1024, N=256`) | `csr_large_final` 8-Wave 重行拆分 | FAIL (`1.000000e+00`) | **FAIL (`1.000000e+00`)** | PASS (`0.000000e+00`) |
| **总计通过数** | — | **2 / 7** | **5 / 7** | **7 / 7** |

结论：`cand_targeted` 虽能让公开集（14 项）测不出降速并消掉原 3 个小用例的报错，但一旦行数放大到 `M=1024`（切换到 `csr_large_final`），同类结构输入立即重新失败（仅 `5/7`）；要泛化覆盖大矩阵，必须采用类似 `cand_global` 的全域修复。

---

## 3. BW 实卡三阶段性能实测对比

### 3.1 公开 14 项（4 轮 × 200 次 `bench_precise`，ABC / CBA / ABC / CBA 交替，[`bench_public_4x200.json`](../evidence/counterexample_ablation/bench_public_4x200.json)）

参考组一致性检验：`baseline_naive_kernel` 跨版本中位耗时比 `cand_targeted/ctrl` 几何均值 `0.99951`、`cand_global/ctrl` 几何均值 `1.00121`（区间 `0.9957..1.0070`），说明实卡时钟与后台状态稳定。

| 公开数据集 | `ctrl` 中位数 (us) | `cand_targeted` (us) | `tgt` 耗时变化 | `cand_global` (us) | `glb` 耗时变化 |
| :--- | ---: | ---: | ---: | ---: | ---: |
| `block_1024x1024x256_d25` | 42.564 | 42.775 | +0.50% | 60.772 | **+42.78%** |
| `extreme_2048x2048x512_d1pct` | 20.773 | 20.661 | -0.54% | 21.261 | +2.35% |
| `longtail_1024x1024x256_d5` | 23.986 | 23.845 | -0.59% | 26.532 | **+10.62%** |
| `misaligned_250x130x40_d30` | 6.643 | 6.636 | -0.10% | 6.706 | +0.95% |
| `uniform_1024x1024x256_d50` | 110.670 | 110.571 | -0.09% | 112.104 | +1.30% |
| `uniform_2048x2048x512_d10` | 154.021 | 154.045 | +0.02% | 160.226 | +4.03% |
| **静态 6 项合计** | **358.66** | **358.53** | **-0.035%** | **387.60** | **+8.069%** |
| **动态 8 帧合计 (`frame_00..07`)** | **56.82** | **56.81** | **-0.019%** | **59.93** | **+5.475%** |
| **公开 14 项总合计** | **415.48** | **415.34** | **-0.033%** | **447.53** | **+7.714%** |
| **公开 14 项几何平均比值 (`ver/ctrl`)** | **1.0000** | — | **0.99931x** | — | **1.07162x** (加速比 `0.93317`) |

注：动态 8 帧单帧（`M=512, K=512, N=128`）下，`cand_global` 均比基线慢 **+4.61% ~ +6.40%**（从 ~7.10 us 升至 ~7.43..7.53 us）。

### 3.2 泛化基准 Holdout-12 与 Shape-64（3 轮 ABC / CBA / ABC 交替，[`bench_gen_3r.json`](../evidence/counterexample_ablation/bench_gen_3r.json)）

| 泛化套件 | `ctrl` 总耗时 (us) | `cand_targeted` 总耗时 / 几何均值比 / 加速比 | `cand_global` 总耗时 / 几何均值比 / 加速比 |
| :--- | ---: | ---: | ---: |
| **Holdout-12** (12 cases) | 1812.44 | 2467.57 us (**+36.146%**), GM `1.26247x` (`0.79210`) | 2713.46 us (**+49.713%**), GM `1.44745x` (`0.69087`) |
| **Shape-64** (64 cases) | 14343.03 | 18045.57 us (**+25.814%**), GM `1.26923x` (`0.78788`) | 22399.62 us (**+56.171%**), GM `1.53468x` (`0.65160`) |

分切片细项：
- **Holdout-12**：
  - `holdout_N128/256/384` 的 `P2` 与 `P3`（均属 `M=65<=256`，命中 `csr_small_4wave_vector4`）在 **两版候选上均大幅变慢 +53.55% ~ +62.25%**（如 `N128_P2: 16.96->27.53us`, `N384_P3: 371.25->584.43us`）。
  - `cand_targeted` 未修改的 `holdout_N512_P2/P3` 与 `tail_N260/N516` 与 `ctrl` 持平（±0.03%），但在 `cand_global` 中分别变慢 `+32.14%`、`+38.37%`、`+57.32%`、`+79.53%`（`tail_N516: 6.50->11.67us`）。
- **Shape-64**：
  - **`M <= 256`（32 cases）**：`cand_targeted` 几何平均变慢 **1.58256x**（总耗时 `6213.41 -> 9701.86 us`，`+56.14%`）；`cand_global` 同样为 **1.58450x**（`9719.24 us`，`+56.42%`）；单例最慢 `shape_M32_N128_P2` 达 `+73.50%` (`16.61 -> 28.81 us`)。
  - **`M > 256`（32 cases）**：`cand_targeted` 仅变动 **+1.79% GM**（`8129.62 -> 8343.71 us`）；`cand_global` 变慢 **1.48642x GM**（`8129.62 -> 12680.37 us`，`+55.98%`）。
  - **Pattern 维度 (`cand_global`)**：`P2` 几何平均 `1.4507x`（总耗时 `+40.74%`），重行 `P3` 几何平均 **`1.6235x`**（总耗时 `+57.10%`）；全集 `64` 项中 `56` 项变慢超过 20%，最坏例 `shape_M512_N320_P3`（命中 `csr_dual4_partial_fast`）耗时从 `373.29 us` 升至 **`753.46 us`（`+101.84%`，耗时翻倍）**。

---

## 4. `gfx936` / `gfx906` ISA 寄存器与性能回退根因分析

两版候选均实现了 **0 VGPR spill / 0 private scratch**（`cand_global` 在 `gfx936`/`gfx906` 上连 `max_sgpr_spill` 也从 6 降为 0），但代价是 **主计算核 VGPR 跨过占有率悬崖** 以及 **缓存命中区间转为受 FP64 算力/指令吞吐限制**：

| 关键内核 (`gfx936`) | `ctrl` VGPR/SGPR | `cand_targeted` VGPR/SGPR | `cand_global` VGPR/SGPR | 主要影响 |
| :--- | :---: | :---: | :---: | :--- |
| `csr_large_final<1/2, false>` | `47 / 82` | `47 / 82` | **`113 / 86`** | VGPR 暴涨至 113，单 SIMD 并发 Wave 上限大幅跌落；`block_1024 (+42.78%)` 与 `longtail (+10.62%)` 直接受创 |
| `csr_dual4_partial_fast<0/1/2>` | `63 / 78(70)` | `63 / 78(70)` | **`125 / 69(70)`** | VGPR 逼近 128 上限，叠加 FP64+`mag` 累加导致 `shape_M512_N320_P3` 等耗时翻倍（`+101.8%`） |
| `csr_quad4_b2_fast<0/1/2>` | `32 / 44(38)` | `32 / 44(38)` | **`84 / 38`** | 跨过 48/64/80 VGPR 档位 |
| `csr_dual4_full_b2_fast<1/2, 8>` | `24 / 46` | `24 / 46` | **`56 / 40`** | `uniform_2048x2048x512_d10` 降速 `+4.03%` |
| `csr_mid_4wave_2row_vector4<1/2>` | `55 / 90` | `55 / 90` | **`60 / 82`** | `dynamic` 8 帧降速 `+4.6%~+6.4%` |
| `csr_small_4wave_vector4<1/2>` | `55 / 86` | **`52 / 55`** | **`52 / 55`** | 虽然 VGPR 反而小降 3 个，但重行与轻行改用 FP64 + `max4_abs`/`__builtin_fabs` 累加后，在 `K=127`（L1/L2 命中）区间触发约 +53%～+73% 算力/发射瓶颈 |

综上，实卡三方对照实验验证了两项核心工程判断：
1. **“仅改局部两条路径，公开 14 项几乎 0% 影响”**：在 `cand_targeted` 公开 14 项实测中得到印证（`-0.033%`），但它存在两个问题——无法泛化到 `M>=640` 的同类放大反例（7 项仅过 5 项），且会令命中 `csr_small_4wave_vector4` 的未见过小矩阵（Holdout `N<=384`、Shape `M<=256`）实测变慢 `+53.55%~+73.50%`。
2. **“在更多分支补上 FP64 + magnitude 守卫须警惕 `longtail` / `holdout_P3` 掉速”**：在 `cand_global` 实测中完全坐实——泛化到全 CSR 路径后，`block_1024` 掉速 `+42.78%`，`longtail` 掉速 `+10.62%`，公开总耗时增加 `+7.71%`，`Holdout-12` 总耗时增加 `+49.71%`（`P3` 降速 `+38%~+57%`），`Shape-64` 总耗时增加 `+56.17%`（`P3` 最慢达 `+101.84%`）。因此封板主干保留 `ctrl_21c851e8` 的 47-VGPR 高占用率设计，并将 FP32 舍入与并行非结合律边界显式记录于 `evidence/adversarial_boundaries/`。
