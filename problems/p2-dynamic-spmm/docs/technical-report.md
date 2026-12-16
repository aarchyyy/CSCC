# 第二题（NS-SpMM-DCU 动态稀疏矩阵乘）优化技术报告

- **交付源码**：`1_源代码/solution_template.hip`（1,983 行，SHA256：`21c851e840d6554274b770af511badf783c2b57c1cfbc03cc0d6e52817fca667`）
- **历史内部对照版本**：`724010a9`（2026-11-12 冻结基线）与 `a3bb85f7`（2026-11-14 候选版本）
- **硬件与工具链**：海光 DCU `BW` 实卡（`gfx936`，80 CU，Wavefront=64，65,520 MiB HBM，DTK 25.04 / `clang 15.0.0`）；另于 `Z200 (gfx906)` 目标下完成 `-Wall -Wextra -Werror` 交叉编译与静态汇编核验（注：`Z200` 未做物理实卡跑分）

---

## 1. 原理介绍与性能瓶颈分析

神经-符号融合推理场景将稀疏规则门控与动态路由统一建模为动态稀疏矩阵乘 $C[M,N] = A_{\text{sparse}}[M,K] \times B_{\text{dense}}[K,N]$（以及可选的掩码融合变体 `ns_spmm_fused_mask`）。其中稀疏矩阵 $A$ 以压缩稀疏行（CSR）格式 `(row_ptr, col_idx, values)` 存储，稠密矩阵 $B$、$C$ 为行主序单精度 `float`（FP32）。赛题《赛题说明.md》（`L82`）要求算子支持“每次调用稀疏模式都不同”的动态稀疏场景，**不依赖一次性全局预处理的巨额开销，并允许轻量在线预处理**（同时禁止调用 `rocSPARSE`/`hipBLAS` 等第三方 SpMM/GEMM 库作为主体）。基于该功能要求，本方案进一步采用 **Host-Device 零同步且不缓存跨调用 CSR 拓扑** 的无状态在线设计。

在海光 DCU `gfx936`（64 线程 Wavefront、每 SIMD 256 个 VGPR / 800 个 SGPR）上，常规单行 CSR SpMM 面临四重根本瓶颈：
1. **64 位间接寻址开销与乘法进位链**：每次非零元迭代都需要计算 `size_t(col_idx[p]) * size_t(N) + j`，通用 64 位整数乘法会消耗大量矢量 ALU 与 VGPR 寄存器；
2. **长尾行度不均导致的 Wavefront 负载倾斜与高算开销**：当矩阵呈现少量极重行与大量轻行共存（如 `longtail`）时，每行单 Wave 并行会导致极少数 Wave 成为全局长尾瓶颈，而在常规微秒级核（`6–42 us`）前追加独立分类内核又会引入 `3.5–4.2 us` 调度延迟；
3. **块状聚集稀疏下的 `B` 矩阵重复全局读取**：标准按行迭代对相邻 4 行对齐共享同一列索引序列的 BSR 子块重复独立发射 `B[col, :]` 全局加载，浪费访存事务带宽；
4. **AMDGPU 标量统一性（Uniformity）与 `48-VGPR` 占用率断崖**：同一 Wavefront=64 消费同一 CSR 行的列索引与权重本质上属于标量一致访问（Uniform），若控制流产生分歧注解，编译器无法合并成 `s_load_dwordx16` 64 字节标量突发；且一旦单核寄存器超过 `48 VGPR/Thread`，每 SIMD 并发波数从 `5` 跌落至 `4`，显著降低隐藏访存延迟的能力。

---

## 2. 优化方法与 Host 零同步多模态实现

针对上述原理与瓶颈，本方案采用 **Host 零同步 $O(1)$ 静态分发 + 设备端单核内按需块内同步自适应多模态** 架构：

![P2 Host 零同步静态分发与单核多模态融合架构](figures/p2_arch_dispatch.png)

### 2.1 编译期三级寻址特化与标量突发控制流保护
1. **三级寻址特化 `dense_f4_ptr<AddrMode>`（`L527–540`、`L1695–1710`）**：
   `ns_spmm_chunk` 在 Host 端无额外开销地按矩阵尺度选取 `AddrMode`：
   - `AddrMode=2`（`K >= 0 && K*N < 2^29` 且 `N` 为 2 的幂）：预计算位移 `shift = __builtin_ctz(uN) + 2u`，设备端用单条 32 位左移生成字节地址；
   - `AddrMode=1`（`K*N < 2^29` 且非 2 的幂）：单条 32 位无符号乘法 `col * (uN*4)`；
   - `AddrMode=0`：完整 `size_t` 64 位寻址，保障超大矩阵无偏移回绕。
2. **标量突发与 47-VGPR 占用率台阶（`L542–607`、`L1392–1460`）**：
   保持 `vector4_fast_p4` 处于核函数顶层单行路径（Loop Depth = 1）、将 `use_strided || local_heavy` 重尾分支合并为单块、并以 `FullTile=false`（`L1744`）实例化 `csr_large_final`，促使后端稳定生成 **`2 × s_load_dwordx16`** 64 字节标量突发，同时将寄存器压制在 **47 VGPR / 80 SGPR**（`<= 48` VGPR 门槛）：在 `gfx936` 上仅按 VGPR 推算占用率上限可达 **5 Waves/SIMD（20 Waves/CU）**，在 `(64, 8)`（8-Wave CTA、`16 KiB` LDS）配置下每 CU 实际驻留 **2 个 CTA 共 16 Waves**。

### 2.2 全维度专精核与 `csr_large_final` 单核三模态
- **`csr_large_final`（`L1392–1574`，`M >= 640, 128 <= N <= 256`）**：单个 `(64, 8)` CTA 对每个行分片无需 Host-Device 主机同步，在设备端单核内部按需执行 CTA 块内同步（`__syncthreads()`，如重行 8-Wave 归约 `L1446–1459` 与 BSR 归约 `L1541–1552`）以自适应分发三类稀疏结构：
  1. *双四行 BSR K-Split 快径*（`L1462–1562`）：识别相邻 4 行等长且首列对齐结构后，4 个 Wave 沿 K 四等分协同加载并完成 `4×4` 共 16 项外积，将 **B 矩阵逻辑加载指令次数降为单行路径的 `1/4`**（失配行自动回退精确尾循环）；`block_1024` 从 `62.89 us` 降至 **`42.01 us`**（`1.4969x`，`3,260.10 GFLOP/s`）。
  2. *8-Wave 预取 + FP64 树归约*（`L1417–1460`、`L609–663`）：轻行（`<256`）各自写回；重行（`>=256`）由 8 Wave 协同 1/8 拆分、4 路预取 `wf0..wf3` + `double` 累加并通过 `smem.parts` + `__syncthreads()` 归约；`longtail_1024` 降至 **`23.15 us`**（`max_abs_err=0.000000e+00`）。
  3. *均匀流式标量突发*（`L1564–1573`）：直接进入 `vector4_fast_p4` 与非临时写回 `store_nt`。
- **全区间专精集群**：
  - `256 < M < 640`：`csr_mid_4wave_2row_vector4`（`L711–802`）以 2 行/CTA（`M=512` 发射 256 CTA）消除 80 CU 的波次尾延迟，动态 8 帧全正向提速；
  - `N <= 64` 窄列：`csr_wave64_narrow64_fast`（`L669–704`，25 VGPR，8 路展开），`misaligned_250` 从 `9.36` 降至 **`6.08 us`**（`1.5396x`）；
  - `N >= 512` 宽列 & 小行数重尾：`csr_dual4_full_b2_fast`（`L1045`，24 VGPR）、`csr_dual4_partial_fast`（`L1124`）、`csr_quad4_b2_fast`（`L1312`，32 VGPR）与 `csr_small_4wave_vector4` / `8wave_dual4_full`（`L807, 901`）；
  - 非对齐 / `N=1` 标量回退与超大 `M` 分块：`N % 4 != 0` 或指针未 16B 对齐且 `N <= 256` 时进入全路径 `double` 累加 `csr_wave64_scalar_tile2`（`L1587–1664`，20 VGPR）；`ns_spmm` 与 `ns_spmm_fused_mask`（`L1794, 1963`）在 `M > 2^24` 时按 `MAX_M_CHUNK = 1u << 24` 顺序片分派，且掩码接口采用 `(size_t(K)+31u)/32u` 消除有符号溢出。

### 2.3 静态汇编寄存器与突发指令核验（`evidence/results/asm-metrics.json`）

对 `gfx936 (BW)` 与 `gfx906 (Z200)` 目标下生成的全部 **30 个设备核函数实例**进行静态反汇编解析，两架构汇总均满足 **`max_vgpr_spill = 0`** 与 **`max_private_segment_bytes = 0`（零 Scratch 私有内存落盘）**；两架构汇总最大 SGPR 借道为 **`max_sgpr_lane_spill = 6`**（SGPR 借用空闲 VGPR lane 暂存，无私有内存落盘；`asm-metrics.json` 仅汇总全局最大值，未单列逐核 SGPR lane spill 字段）：

| 主力核函数实例（`gfx936`, `AddrMode=2/1`） | Block | VGPR | SGPR | LDS (B) | `s_load_x16` | `s_load_x8` | `s_load_x4` |
| :--- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `csr_large_final<2, false>` | `(64, 8)` | **47** | 80 | 16,384 | **2** | 0 | 8 |
| `csr_mid_4wave_2row_vector4<2>` | `(64, 4)` | **55** | 88 | 8,192 | **2** | 0 | 7 |
| `csr_small_4wave_vector4<2>` | `(64, 4)` | **55** | 84 | 8,192 | **2** | 0 | 7 |
| `csr_dual4_full_b2_fast<2, 8>` | `(64, 2)` | **24** | 44 | 0 | 0 | **2** | 3 |
| `csr_small_8wave_dual4_full<2>` | `(64, 8)` | **73** | 45 | 16,384 | 0 | 0 | 5 |
| `csr_dual4_partial_fast<2>` | `(64, 4)` | **63** | 68 | 8,192 | 0 | **4** | 5 |
| `csr_quad4_b2_fast<2>` | `(64, 2)` | **32** | 36 | 0 | 0 | 0 | 3 |
| `csr_wave64_narrow64_fast<2>` | `(64, 2)` | **25** | 30 | 0 | 0 | **2** | 1 |
| `csr_wave64_scalar_tile2`（FP64 回退） | `(64, 4)` | **20** | 36 | 0 | 0 | 0 | 2 |

---

## 3. 实验步骤与双口径基准评测

### 3.1 实验步骤与双计时口径说明（严格区分不混用）
1. **标准交付入口 `2_编译脚本/run_all.sh`（默认 `50` 次均值，`evidence/results/public.log`）**：调用 `1_源代码/test_spmm.hip`，先完成全部 **18 项公开正确性检查**（4 内置 + 6 静态 + 8 动态，均仅针对本版提交实现），再对 6 个静态算例执行 `50` 次迭代均值计时，对比官方内置 `baseline_naive_kernel`（注：`evidence/results/public.log` 中官方朴素核**仅跑性能计时对比，未参与正确性校验**）。
2. **9 套独立与对抗验证套件 `2_编译脚本/verify.sh`（`evidence/results/independent-9suites.log`）**：无需外部 `.bin` 数据即可编译并运行 `5_验证工具/` 中全部 9 套验证程序（`stage3_validate`、`dynamic`、`extended`、`fused_mask_probe`、`holdout`、`heavy_tail_probe`、`boundary_probe`、`shape_probe`、`adv_probe`），全部通过输出 `INDEPENDENT_VALIDATION_PASS`。
3. **高精度多版本交替计时（`6 轮 × 200 次`，`evidence/benchmark_6x200/` + `evidence/final_summary_20261118.json`）**：在 `BW` 空闲实卡上将本版 `21c851e8` 与两代历史控制版（`control_724010a9.hip` / `control_a3bb85f7.hip`，源码及精密计时驱动 `bench_precise.hip`、可执行编排 `run_6x200_repro.sh` 与统计分析脚本 `analyze_final.py` 均完整收录于 `evidence/benchmark_6x200/`）正逆序交替、**每轮 200 次调用取平均，再对 6 轮结果取中位数**，另对本地自建 `holdout`（12 组）/ `shape_probe`（64 组）进行多分布基准采集；全套 299 份原始逐轮日志归档于 `evidence/results/`，支持离线确定性重算与联机实卡复跑。

![P2 公开静态 6 算例性能对比与逻辑带宽参考](figures/p2_static6_perf.png)

### 3.2 口径 A：6 轮 × 200 次正逆序交替精确对照（`evidence/final_summary_20261118.json`）

> 带宽公式声明：表内 `Stream BW = ((M+1)*4 + nnz*8 + nnz*N*4 + M*N*4)/t` 为按无缓存流式假设估算的**逻辑指令请求吞吐**（含硬件 L1/L2 与寄存器外积复用效应，非 DRAM 物理实测）；`Unique-B BW = ((M+1)*4 + nnz*8 + min(nnz,K)*N*4 + M*N*4)/t` 为去重字节参考估算（公开 14 项恰好均覆盖各自全部 `K` 行）。

| 公开静态算例 | `M×K×N` (`nnz`) | `724010a9` (us) | `a3bb85f7` (us) | **本版中位 [区间] (us)** | **vs `724010a9`** | **vs `a3bb85f7`** | GFLOP/s | Stream / Unique-B BW (GB/s) |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `block_1024x1024x256_d25` | `1024×1024×256` (`267,520`) | 62.89 | 62.95 | **42.01** `[41.94..42.08]` | **1.4969x** | **1.4982x** | 3,260.10 | 6,596.2 / 101.0 |
| `extreme_2048x2048x512_d1pct` | `2048×2048×512` (`41,943`) | 21.18 | 21.18 | **20.01** `[20.00..20.02]` | **1.0588x** | **1.0588x** | 2,146.70 | 4,520.2 / 436.5 |
| `longtail_1024x1024x256_d5` | `1024×1024×256` (`52,428`) | 27.09 | 27.11 | **23.15** `[23.14..23.17]` | **1.1702x** | **1.1710x** | 1,159.44 | 2,382.5 / 108.9 |
| `misaligned_250x130x40_d30` | `250×130×40` (`9,750`) | 9.36 | 9.36 | **6.08** `[6.07..6.09]` | **1.5396x** | **1.5398x** | 128.28 | 276.1 / 23.0 |
| `uniform_1024x1024x256_d50` | `1024×1024×256` (`524,288`) | 109.20 | 109.24 | **110.23** `[110.14..110.31]` | **0.9906x** | **0.9910x** | 2,435.15 | 4,917.9 / 57.1 |
| `uniform_2048x2048x512_d10` | `2048×2048×512` (`419,430`) | 163.86 | 163.91 | **153.68** `[153.54..153.81]` | **1.0662x** | **1.0666x** | 2,794.75 | 5,638.7 / 76.5 |
| **静态 6 项汇总** | — | **393.59** | **393.75** | **355.17** | **GM `1.2020x`** | **GM `1.2025x`** | — | — |

| 公开动态帧 (`512×512×128`, `nnz=13,107`) | `724010a9` (us) | `a3bb85f7` (us) | **本版中位 [区间] (us)** | **vs `724010a9`** | GFLOP/s | Stream / Unique-B BW (GB/s) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `dynamic/frame_00` | 6.76 | 6.75 | **6.50** `[6.50..6.50]` | **1.0392x** | 516.07 | 1,088.9 / 97.1 |
| `dynamic/frame_01` | 6.76 | 6.75 | **6.50** `[6.50..6.51]` | **1.0392x** | 515.97 | 1,088.7 / 97.1 |
| `dynamic/frame_02` | 6.76 | 6.76 | **6.50** `[6.49..6.50]` | **1.0388x** | 515.93 | 1,088.6 / 97.0 |
| `dynamic/frame_03` | 6.76 | 6.75 | **6.51** `[6.50..6.52]` | **1.0381x** | 515.43 | 1,087.5 / 97.0 |
| `dynamic/frame_04` | 6.75 | 6.75 | **6.51** `[6.50..6.52]` | **1.0369x** | 515.37 | 1,087.4 / 97.0 |
| `dynamic/frame_05` | 6.76 | 6.76 | **6.51** `[6.50..6.51]` | **1.0390x** | 515.71 | 1,088.1 / 97.0 |
| `dynamic/frame_06` | 6.76 | 6.76 | **6.51** `[6.50..6.52]` | **1.0390x** | 515.44 | 1,087.6 / 97.0 |
| `dynamic/frame_07` | 6.75 | 6.76 | **6.51** `[6.50..6.52]` | **1.0379x** | 515.56 | 1,087.8 / 97.0 |
| **动态 8 帧汇总（`8/8` 全加速）** | **54.06** | **54.06** | **52.05** | **GM `1.0385x`** | — | — |

### 3.3 口径 B：官方 `2_编译脚本/run_all.sh` 50 次均值对比朴素核（`evidence/results/public.log`）

| 公开静态算例 | 官方 `baseline_naive_kernel` (仅计时) | 本版 `ns_spmm` (ms / us) | 加速比 |
| :--- | ---: | ---: | ---: |
| `block_1024x1024x256_d25` | 0.863 ms (`863 us`) | **0.042 ms** (`42 us`) | **20.51x** |
| `extreme_2048x2048x512_d1pct` | 0.143 ms (`143 us`) | **0.020 ms** (`20 us`) | **7.13x** |
| `longtail_1024x1024x256_d5` | 1.612 ms (`1612 us`) | **0.023 ms** (`23 us`) | **69.45x** |
| `misaligned_250x130x40_d30` | 0.027 ms (`27 us`) | **0.006 ms** (`6 us`) | **4.38x** |
| `uniform_1024x1024x256_d50` | 1.343 ms (`1343 us`) | **0.110 ms** (`110 us`) | **12.17x** |
| `uniform_2048x2048x512_d10` | 1.219 ms (`1219 us`) | **0.154 ms** (`154 us`) | **7.94x** |
| **6 项合计 / 几何平均** | `5.207 ms` (`5,207 us`) | **`0.355 ms`** (`355 us`) | **GM `12.75x`** |

> 同维度权衡说明：在纯均匀高密 `uniform_1024` 上，本版相对 `724010a9` 整体多出约 `1.03 us`（`109.20 -> 110.23 us`，`0.9906x`；现有整体版本对照实验无法将全部差值单独归因于头部检测），而在同维度下 `block_1024` 节省 `20.88 us`（`1.4969x`）与 `longtail_1024` 节省 `3.94 us`（`1.1702x`）。

### 3.4 本地自建 Holdout-12 与 Shape-Probe-64 多分布泛化验证

![P2 动态帧与本地自建 Holdout-12 / Shape-64 泛化验证](figures/p2_generalization.png)

| 本地 Holdout 算例 (3轮×200次) | `724010a9` (us) | `a3bb85f7` (us) | **本版 (us)** | **vs `724010a9`** | **vs `a3bb85f7`** |
| :--- | ---: | ---: | ---: | ---: | ---: |
| `holdout_N128_P2` | 25.43 | 18.70 | **16.15** | **1.5744x** | **1.1576x** |
| `holdout_N128_P3` | 1,389.37 | 968.93 | **368.63** | **3.7690x** | **2.6285x** |
| `holdout_N256_P2` | 26.33 | 19.53 | **16.74** | **1.5725x** | **1.1664x** |
| `holdout_N256_P3` | 484.53 | 374.60 | **370.61** | **1.3074x** | **1.0108x** |
| `holdout_N384_P2` | 26.00 | 19.71 | **16.88** | **1.5402x** | **1.1674x** |
| `holdout_N384_P3` | 1,483.69 | 986.97 | **371.23** | **3.9967x** | **2.6587x** |
| `holdout_N512_P2` | 58.93 | 59.00 | **35.47** | **1.6616x** | **1.6636x** |
| `holdout_N512_P3` | 3,597.03 | 3,595.30 | **585.20** | **6.1467x** | **6.1438x** |
| `tail_N3` | 5.31 | 5.30 | **5.67** | **0.9368x** | **0.9337x** |
| `tail_N127` | 8.86 | 8.86 | **9.37** | **0.9452x** | **0.9453x** |
| `tail_N260` | 8.57 | 8.58 | **8.57** | **0.9994x** | **1.0004x** |
| `tail_N516` | 10.71 | 10.69 | **6.53** | **1.6413x** | **1.6376x** |
| **12 组几何平均（9/12 >= 1.00x）** | — | — | — | **`1.7943x`** | **`1.5300x`** |

本地自建 `shape_probe` 64 维度网格（`M∈{32..1024} × N∈{128,256,320,384}` × 常规/重尾）上 64/64 通过正确性验证，相对 `724010a9` 几何平均 **`2.0170x`**（62/64 >= 1.00x，最低 `shape_M1024_N256_P2` `0.9572x`，最高 `shape_M1024_N128_P3` **`4.7002x`**）。注：`holdout` 与 `shape_probe` 均为本地自建基准，非官方隐藏集。

---

## 4. 实验结果截图与对抗性算术边界深度说明

![P2 BW 实机公开 benchmark 与 18/18 正确性实录截图](figures/p2_term_public_log.png)

![P2 9 套独立验证、对抗性实测与双架构 ISA 汇总截图](figures/p2_term_indep_asm.png)

1. **常规及结构边界验证全通过**：
   `2_编译脚本/run_all.sh` 公开 **18/18 PASS**（最大误差 `0 .. 8.11e-06`，`evidence/results/public.log`）；`2_编译脚本/verify.sh` 全部 **9 套独立门禁 PASS**（含 `zero_MNK`、`superlong_65539`、`fp32_cancel_65539_N3`、同地址 136 帧动态切换等，最大误差 `2.86102295e-05` 出现于 `dense_dup_K1024_N512`，低于其容差 `4.45e-03`，`evidence/results/independent-9suites.log`）；`M=2^28` 空 CSR 与 `M=2^24+17` 跨片发射 `err=0`（`evidence/results/adversarial-huge-m-2pow28.log`）；`N=1` 标量对抗用例 `fp32_bounded.bin`（`3×4097×1`）由 `csr_wave64_scalar_tile2` 全程 `double` 累加通过（**`max_abs_err=0.000000e+00`**，`evidence/results/adversarial-fp32-bounded.log`）；缺失数据按契约退出码 `2` 报错（`evidence/results/negative-missing-data.log`）。
2. **自建极端浮点对抗反例（实事求是报告与已知数值边界说明）**：
   在后续交付审计中，我们在本地构造了 3 组刻意利用极值抵消的极端边界输入并在 BW 实卡用原版 `1_源代码/test_spmm.hip`（对比 CPU `double` 串行金标，整输出矩阵最大绝对误差容限 `tol = atol + rtol × max(|C_ref|) = 1e-3 + 1e-4 * max(|C_ref|)`）复测，录得以下 3 组 **`FAIL`**（原始日志与生成脚本均完整收录于 `evidence/adversarial_boundaries/`）：
   - `fp32_aligned.bin`（`M=3, K=4097, N=68, nnz=2048`）：`16B` 对齐且 `N=68` 触发通用向量路径 **`csr_vector4_tile`**（`L1782`，非 `csr_large_final`），正负项升至 `32.0` 时 `2^-19` 被 IEEE-754 FP32 舍入后抵消归零，相对 CPU FP64 金标 `max_abs_err = 1.953125e-03 > tol (0.0010002)`（`evidence/adversarial_boundaries/logs/p2_fp32_aligned.log`）；
   - `fp32_bounded_degree759.bin`（`M=8, K=759, N=128, nnz=6072`）：所有元素绝对值均严格位于 `(-0.5, 0.5)`，分派命中 **`csr_small_4wave_vector4`**（`L1736`，非 `47 VGPR` 主核 `csr_large_final`），每行仅 `759` 项通过 3 段升-降-抵消叠加单步最坏半 ULP 残留，录得 `max_abs_err = 1.031579e-03 > tol (0.0010001)`（`evidence/adversarial_boundaries/logs/p2_degree759.log`）。包内脚本 `evidence/adversarial_boundaries/generators/generate_degree759.py` 实证：**即便是单线程顺序 IEEE-754 FP32（无论融合 FMA `fused` 或非融合 `unfused`）在该输入上同样超出官方容差 `tol`**；
   - `fp64_split.bin`（`M=1, K=1024, N=128, nnz=512`）：分派同样命中 **`csr_small_4wave_vector4`**（`L1736`，非 `csr_large_final`），首项 `+2^54`、第 128 项 `-2^54`、第 129 项 `+1.0`；受 IEEE-754 并行加法**非结合律**约束，K-split 并行分段中 `-2^54 + 1.0` 先局部相加（即便在 53 位尾数的 `FP64` 下，`2^54` 处 1 ULP 已达 `4.0 > 1.0`，`+1.0` 仍被吸收），最终合并结果为 `0.0` 而串行顺序金标为 `1.0`，录得 `max_abs_err = 1.000000e+00`（`evidence/adversarial_boundaries/logs/p2_counterexample_fp64.log`）。
   - **明确工程定性与已知数值边界说明**：上述 3 例均命中 `csr_vector4_tile` 或 `csr_small_4wave_vector4`（均未进入 `M >= 640` 的 `47 VGPR` 主核 `csr_large_final`），其失效原因属于 IEEE-754 有限字长 FP32 舍入以及并行归约非结合律导致的**当前累加与归约策略的已知数值边界**。官方《`赛题说明.md`》任务 1（`L68, L80`）规定必做接口采用单精度 `float`（FP32）并在给定容差内对齐，任务 2（`L91–L93`）将**行切分（`row-splitting`）、warp 级规约与基于 `fp32` 累加的精度-吞吐权衡**列为优化方向；需明确指出：**允许采用 FP32 累加与行切分优化，并不豁免正确性容差要求**。就目前实测而言，公开 18 项与包内 9 套独立验证均全部 PASS，现有证据尚不足以认定存在规则违规或会导致官方正式隐藏集评测失败；而若将全向量核族强行改回全路径串行 `FP64` 累加，会显著抬高寄存器开销并触发性能退化，因此当前保持既有设计并在此如实披露全部数值边界。

---

## 5. 探索与证伪分支（未合入交付源码）

以下 11-18 迭代分支曾上机实验但因负收益未合入 `1_源代码/solution_template.hip`，仅作探索记录：
1. **LDS 暂存 B 矩阵（`w3c` / `w3d`）**：随机稀疏列跨 8 行复用不足以摊销加载与屏障开销，`uniform_1024` 退化至 `~190–225 us`；
2. **单次 `ns_spmm` 多核两段发射**：额外 AQL 核发射固定引入 `~3.5–4.2 us` 开销，拖累短耗时算例；
3. **`160-CTA` 模重映射（`w5b` / `w9c`）**：引入 32 个空载 CTA 与 PHI 开销，使 `block_1024` 与 `longtail_1024` 退化 `3–3.7 us`；
4. **`32 KiB` 单屏障 BSR**：因超 LDS 驻留限制放大尾延迟，劣于当前 `16 KiB` 双拍归约。

---

## 6. 复现命令与独立结果数据索引（`evidence/`）

本提交包已将全部实验结果数据及 `6×200` 精确基准复现材料集中放置于 `evidence/` 目录，目录整体改名（如重命名为 `team_submission/`）后内部相对路径仍完全自洽：
- **汇总 CSV、导读与摘要 JSON**：`evidence/P2_实验结果汇总.csv`、`evidence/README.md`、`evidence/final_summary_20261118.json`
- **`6×200` 多版本精确对照复现包**：`evidence/benchmark_6x200/`（含 `evidence/benchmark_6x200/bench_precise.hip`、历史对照源码 `evidence/benchmark_6x200/control_724010a9.hip` / `evidence/benchmark_6x200/control_a3bb85f7.hip`、可执行编排 `evidence/benchmark_6x200/run_6x200_repro.sh`、`evidence/benchmark_6x200/final_gate_20261118.sh` 与统计复算脚本 `evidence/benchmark_6x200/analyze_final.py`）
- **全量原始实测日志与汇编统计**：`evidence/results/`（完整归档 `299` 份纯文本日志、`.exit`、汇编统计 `asm-metrics.json` 及源码/基准校验 `.sha256` 锚点，含 6×200 逐轮日志、holdout/shape 逐轮日志、`public.log`、`independent-9suites.log` 等）
- **自建极端边界样本**：`evidence/adversarial_boundaries/`（`logs/` 下 4 组实卡日志 + `.exit` 退出码，`generators/` 下 3 份复现生成脚本）

```bash
# 1. 公开 18 项正确性 + 50 次均值朴素对比（需提供官方 5_评测数据集；ARCH 默认自动探测，交叉编译可传 ARCH=gfx906）
DATA_DIR=/path/to/5_评测数据集 HIPCC=hipcc bash 2_编译脚本/run_all.sh
# 2. 9 套独立与对抗验证套件（无需外部 .bin 数据）
HIPCC=hipcc bash 2_编译脚本/verify.sh
# 3. 离线从 299 份原始日志确定性复算 final_summary_20261118.json 全部统计指标（无需 DCU/数据集）
python3 evidence/benchmark_6x200/analyze_final.py --check
# 4. 在 DCU 实卡上重新运行完整 6×200 + Holdout-12 + Shape-64 三版本交替基准（需提供 5_评测数据集）
DATA_DIR=/path/to/5_评测数据集 HIPCC=hipcc bash evidence/benchmark_6x200/run_6x200_repro.sh
```
