# P2 第二轮综合深度优化实验（p2-round2-20261024）

- **工作实验目录**：`problem-2/experiments/p2-round2-20261024/`
- **基准控制文件**：`sources/control.hip`（官方冻结 SHA256 `2fe7a85...`）
- **优化候选文件**：`sources/candidate.hip`（SHA256 `111182a49f6680cd1cb4f675c13757939d49a8b4890f04d6232a4fa303e6ce44`）

---

## 包含的累加优化机制
1. **【P2-Opt-1】全网格无惩罚邻接双行寄存器合并 + 聚簇重行跨步负载均衡 (`csr_wave64_scalar_vector4`)**：
   - 保持主机端启动网格 `grid((size_t(M) + 3) / 4, (size_t(N) + 255) / 256)` 与 `block(64, 4)` 完全不变；
   - **聚簇重行跨步负载均衡**：当首行度数 $\ge 256$ 且 $\ge 4$ 倍全表平均度时触发跨步分发，彻底平摊 longtail / wmh22 的长尾倾斜；
   - **邻接双行寄存器合并 (`near == true`)**：检测相邻两行稀疏列模式一致时，奇数 Wave 立即退出释放硬件槽位，偶数 Wave 共享 B 矩阵 `float4` 载入，直接完成两行点积累加（减少 50% 的全局显存带宽读请求）；
   - **零等待回退**：若后续列出现 mismatch，先计算完毕 row0 并立即写出释放 `acc0` 寄存器，避免编译器调度插入 `vmcnt(0)` 等待；
   - **零退化保底 (`!near && !use_strided`)**：普通稀疏矩阵保持 1 Wave = 1 Row，无任何分支降速与性能回退。
2. **【P2-Opt-2】`kernel_fused_mask_scalar` 升级为 Wave64 行标量化与双列分块 (`tile2`)**：
   - 将原 `block(32, 8)`（导致 64 线程物理 Wavefront 跨越两行破坏 SIMT 一致性）重构为 `block(64, 4)` 与 `grid((M+3)/4, (N+127)/128)`；
   - 每个 Wavefront 专属于单一矩阵行，处理 128 个列分块（`acc0` 与 `acc1`）；
   - 彻底启用 SMEM 标量行广播 `readfirstlane(row_index)` 与整束一致无分支循环。
3. **【P2-1 ~ P2-4 原有累加基线】**：
   - Wave64 dual4 标量化与分派器补全；
   - quad4 尾块分支外提与 `full_tile3/1` 纯向量流水；
   - 掩码 GEMM 尾字段快速位掩码截断。

---

## 门禁与评测标准
1. 官方 18/18 项正确性门禁 100% 通过（`ALL PUBLIC TESTS PASSED`）；
2. Stage3 370/370 项综合门禁 100% 通过（`STAGE3_ALL_370_PASS`）；
3. 6 轮 × 200 次迭代同进程 AB/BA 交替配对基准测试（包含 `wmh20/21/22`, `misaligned`, `longtail`, `block_d25`, `uniform_d50`）。
