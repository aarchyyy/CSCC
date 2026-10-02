# 第二题设计文档：DCU 动态稀疏矩阵乘算子 ns_spmm

日期：2026-10-02
赛题：NS-SpMM-DCU-2026（基于海光 DCU 的神经-符号融合大模型动态稀疏矩阵乘算子）
目标硬件：海光 DCU（ROCm/DTK，HIP 编程模型）
本地开发环境：Windows 10 + MinGW g++ 15.2.0（**无 hipcc / ROCm**）
远程验证环境：SCNet 超算互联网，武汉，容器实例（用户手动操作）

---

## 1. 问题定义

实现两个 C 风格接口（见 `测试代码/ns_spmm.h`，不得修改）：

```cpp
void ns_spmm(int M, int N, int K, const int* row_ptr, const int* col_idx,
             const float* values, const float* B, float* C, hipStream_t stream);
void ns_spmm_fused_mask(int M, int N, int K, const float* W, const float* B,
                        const unsigned int* mask_words, float* C, hipStream_t stream);
```

`C[M×N] = A[M×K] × B[K×N]`，A 为 CSR 稀疏（行主序），B/C 行主序稠密，fp32。

### 1.1 性能瓶颈判断（本设计的核心依据）

公开数据集的关键量级：

| 用例 | M | K | N | nnz | 密度 | B 大小 |
|---|---:|---:|---:|---:|---:|---:|
| uniform_1024x1024x256_d50 | 1024 | 1024 | 256 | 524288 | 50% | 1 MB |
| uniform_2048x2048x512_d10 | 2048 | 2048 | 512 | 419430 | 10% | 4 MB |
| extreme_2048x2048x512_d1pct | 2048 | 2048 | 512 | 41943 | 1% | 4 MB |
| longtail_1024x1024x256_d5 | 1024 | 1024 | 256 | 52429 | 5% | 1 MB |
| block_1024x1024x256_d25 | 1024 | 1024 | 256 | 262144 | 25% | 1 MB |
| misaligned_250x130x40_d30 | 250 | 130 | 40 | 9750 | 30% | 20 KB |

**B 矩阵只有 20 KB – 4 MB，基本常驻 L2。** 因此 baseline 的瓶颈不是 DRAM 带宽，而是：

- baseline 每处理一个非零元 `p`，整条 warp 要把整行 B（N 个 float）流一遍；
- 访存总量 `nnz × N × 4` 字节，浮点运算 `2 × nnz × N`；
- **算术强度恒为 0.5 FLOP/Byte**，纯访存受限。

**推论 1（决定优化方向）**：主循环是 O(nnz·N)，所以任何 **O(nnz) 或 O(M+K) 的在线预处理都近乎免费**（便宜 N 倍，N = 40~512）。CSR→按列重排这类"在线重排"收益远超其成本，且不违反"不得依赖一次性全局预处理"（该约束禁止的是 *一次性* 全局预处理，允许轻量 *在线* 预处理）。

**推论 2（最大收益来源）**：M 方向复用。同一个列 k 被多行引用（50% 密度下平均 512 行），当前这份 B 行被重复搬运 512 次。若按列分组后处理，B 流量可降到 `~1/density` 之一。

**推论 3（计时口径）**：`test_spmm.hip` 的 `time_ms` 把 `ns_spmm` 整个调用计入。因此 **`ns_spmm` 内不得出现 hipMalloc / hipMemcpy / hipDeviceSynchronize**，否则每次调用的分配与拷贝开销会直接吃掉加速比。必须使用进程内 grow-only 缓存 + 设备侧转换 kernel。

### 1.2 数据分布特征

- **uniform**：行长度均匀，瓶颈纯访存。
- **longtail**：前 5% 行占 60% 非零（头部 ~617 nnz/行 vs 尾部 ~21 nnz/行，30× 失衡）→ 需要行切分 / 负载均衡。
- **block**：16×16 块稀疏（`generate_dataset.py` 中 `block=16` 且连续列）→ BSR 路径有优势。
- **extreme**：1% 密度，纯访存受限，预处理占比上升 → 预处理必须便宜。
- **misaligned**：M=250, K=130, N=40，非 16/32 倍数 → 边界安全。

---

## 2. 约束（设计红线）

1. **不得修改** `测试代码/ns_spmm.h` 与 `测试代码/test_spmm.hip`。
2. **不得调用**第三方 SpMM/GEMM 库（rocSPARSE / hipBLAS 等）作为实现主体。
3. `ns_spmm` 内**零** hipMalloc / hipMemcpy / hipDeviceSynchronize / 流同步。
4. 在线预处理复杂度必须 ≤ O(nnz + M + K)，且为设备侧 kernel。
5. 边界必须安全：M/K/N 任意值、空行（`row_ptr[i]==row_ptr[i+1]`）、N 非 4 倍数、`col_idx` **不保证有序**、N < 32 的窄矩阵。
6. 不得针对评测用例特判或硬编码。
7. 所有临时显存必须可跨调用复用且能随规模增长（grow-only），且线程安全。

---

## 3. 目录结构

```
problem-2/
├── 测试代码/                  # 官方材料，除 solution_template.hip 外一律不动
├── 交付包/<hash>/             # 最终提交物
│   ├── submission/            # ns_spmm_impl.hip（参赛实现）+ 版本说明
│   ├── report.md              # 技术报告
│   ├── README.md              # 复现说明
│   └── bench/                 # 性能分析脚本
├── 仿真/                      # 本地 CPU 仿真 harness（不进交付包）
│   ├── hip_mock.hpp           # HIP 子集 → CPU 语义映射
│   ├── local_test.cpp         # 驱动官方 test_spmm.hip 的入口
│   └── run_local.sh           # 一键本地正确性
├── docs/superpowers/specs/    # 本设计文档
└── 优化线索与远程环境.md        # 实验台账
```

**交付包对 .hip 文件的组织**：参赛实现全部写在 `submission/ns_spmm_impl.hip`。评测时把它复制为 `测试代码/solution_template.hip`（覆盖官方模板的空实现）即可编译。这样交付包与赛题"只替换 ns_spmm 实现"的约束一致，也便于与官方材料做 diff。

---

## 4. 内核分层（路线 A：分层推进）

### Phase A1 —— 正确性闭环 + 低风险优化

| 内核 | 说明 |
|---|---|
| `csr_spmm_vec` | 通用主力：warp/行 + `float4` 向量化 N 分块 + 每线程多累加器（提高 ILP）+ 预计算行基址（消除 baseline 每 (p,j) 重复的 `col_idx[p]*N+j` 地址运算） |
| `csr_spmm_rowsplit` | 长尾专用：对 `nnz > threshold` 的行做行切分，段结果 atomicAdd 归约，消除 30× 负载失衡 |
| `fused_mask_kernel` | `ns_spmm_fused_mask`：位图按字展开，跳过 mask=0 的列，不物化 CSR |

目标：6 静态 + 8 动态 + 4 内置全 PASS，加速比 1.5–2.5×。风险低。

### Phase A2 —— M 方向复用（核心提分项）

| 内核 | 说明 |
|---|---|
| `csr_reorder` | 在线 CSR→按列重排：按列计数 + 前缀和 + 散列，O(nnz)，设备侧 |
| `spmm_kwin` | k-window 处理：smem 缓存 B 的列面板（KB×N_TILE），块内多行共享同一份 B 面板，寄存器累加，出口一次写 C |

预期 3–5×。风险中：需要在线重排 + 多个 kernel 协同。

### Phase A3 —— 自适应分派

按 (密度, 行长分布, N, K) 在 CSR / row-split / BSR / dense 路径间自动选择；
`block` 数据集走 BSR，高密度小矩阵考虑自研 dense GEMM（禁止用第三方库，自研允许）。
附加性能解析模型并与实测对比。

---

## 5. 本地 CPU 仿真 harness

### 5.1 为什么建

无 hipcc / ROCm，本地无法编译 HIP。远程轮次昂贵（用户手动在浏览器终端操作、贴结果回来）。harness 用于在本地把**索引数学、边界处理、动态帧一致性**全部跑一遍。

**关键设计决策：harness 直接编译官方 `test_spmm.hip`（一字不改）**，因此本地的 PASS/FAIL 判定逻辑、容差（atol=1e-3, rtol=1e-4）、CPU double 参考实现与远程完全一致，本地结论可直接外推到远程。

### 5.2 HIP 语义 → CPU 映射

| HIP 构造 | CPU 映射 |
|---|---|
| `hipMalloc/hipFree` | `malloc/free`（CPU 地址空间统一） |
| `hipMemcpy` | `memcpy`，方向参数仅校验 |
| `hipLaunchKernelGGL(k, grid, block, shmem, stream, ...)` | 逐 block **顺序**执行；block 内每线程一个 `std::thread` |
| `blockIdx/threadIdx/blockDim/gridDim` | `thread_local dim3`，由启动器按线程设置 |
| `__syncthreads()` | 按 block 计数的 `Barrier`（mutex + condvar，带 generation 防伪唤醒） |
| `__syncwarp()` | 按 warp（32 线程）计数的子屏障 |
| `__shfl_down_sync` 等 | warp 级 `volatile` 暂存数组 + warp 屏障，跨线程读写 |
| `__shared__ T a[N]` | 宏展开为 `static T a[N]`，见 5.3 的限制 |
| `atomicAdd(float*)` | 全局 `std::mutex` 保护的读-改-写（仅正确性，不求速度） |
| `__ldg(p)` | `*(p)` |
| `__global__/__device__/__forceinline__` 等 | 空宏 |
| `hipEvent*` | `std::chrono::steady_clock`，**本地数值无性能意义** |
| `hipDeviceSynchronize` | 空操作（每次启动后已 join 全部线程） |

### 5.3 已知限制（必须在文档中显式声明，避免过度信任本地结论）

1. **`__shared__` 用 `static` 模拟**：该数组是函数级静态，跨 block **不复位**。因为 harness 顺序执行 block，且本设计的内核一律"先完整写、再 sync、再读"，语义等价。**若将来写出依赖 shared 初值的 kernel，此模拟会失真。**
2. **无并行竞态检测**：线程真实并发执行，能暴露大部分 race，但非形式化验证。
3. **性能数值无意义**：线程创建与屏障开销远大于真实 GPU，本地只跑 `--correctness-only`。
4. **不覆盖 DCU 特有行为**：LDS bank conflict、wavefront 大小、MFMA 指令、显存带宽特性均无法在本地验证，必须远程实测。

### 5.4 本地验证范围

- 官方 4 个内置合成用例（`uniform_50pct` / `extreme_99pct` / `longtail` / `misaligned`）
- 6 个静态数据集 + 8 个动态帧
- 补充边界用例：空矩阵（nnz=0）、全空行、N=1、K=1、N 非 4 倍数、`col_idx` 乱序

---

## 6. 验证闭环

```
本地 harness 跑正确性  →  用户贴到远程跑 run_all.sh  →  拿回 PASS + 加速比  →  下一 Phase
```

**每轮远程必须一次拿到三样东西**：① 全部用例 PASS/FAIL；② 逐用例加速比；
③ 失败用例的 `max_abs_err` 与首个出错位置（若失败）。

---

## 7. 风险与对策

| 风险 | 对策 |
|---|---|
| 远程 DCU 容器不可用 | 用户网页控制台启动；第一条命令只做 `nvidia-smi` 等价物（`rocm-smi`）+ `hipcc --version` 探活 |
| 在线重排引入索引 bug | 本地 harness 全覆盖；A1 先不引入重排，A2 再引入且独立验证 |
| 预处理开销吃掉收益 | 在远程 bench 里对比"有重排 / 无重排"两条路径的实测耗时 |
| `__shared__ static` 模拟失真 | 5.3 已声明；A2 的 smem 内核在远程单独验证正确性 |
| 加速比在隐藏集上退化 | 自适应分派 + 每类分布都在公开集上单独验证，不追求单一分布的最优 |

---

## 8. 交付物清单

| 编号 | 内容 | 位置 |
|---|---|---|
| 1 | 源代码（HIP/C++） | `交付包/<hash>/submission/ns_spmm_impl.hip` |
| 2 | 编译脚本 | 沿用官方 `测试代码/CMakeLists.txt`（不改），交付包内附说明 |
| 3 | 技术报告 | `交付包/<hash>/report.md` |
| 4 | 复现说明 | `交付包/<hash>/README.md` |
| 5 | 性能分析脚本 | `交付包/<hash>/bench/` |
