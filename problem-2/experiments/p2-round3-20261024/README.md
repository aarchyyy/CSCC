# P2 第三轮深度联合优化实验（p2-round3-20261024）

- **工作实验目录**：`problem-2/experiments/p2-round3-20261024/`
- **基准控制文件**：`sources/control.hip`（官方冻结 SHA256 `2fe7a85...`）
- **优化候选文件**：`sources/candidate.hip`（SHA256 `6ce3bd5981299b1e14712bf65c375b7fcd69d626c5cccb4889d6a0dec6d2adcd`）

---

## 包含的累加优化机制（Round 1 + Round 2 + Round 3）

1. **【P2-R3-Opt-1】`csr_wave64_scalar_dual4` 与 `quad4` 引入 `use_strided` 跨步负载均衡**：
   - 针对 `wmh22_n384_longtail.bin` ($M=1025, N=384$) 与 `longtail_1024x1024x256_d5.bin`，因 $M > 512$ 被分派到 `dual4` 时原本按顺序连续分配 4 行导致所有重行挤在 CU 0 上的严重计算倾斜与木桶短板；
   - 在内核入口检测首行度数条件并启用全局行跨步分派：`row = (cta_x < G_full) ? (wy * G_full + cta_x) : (4 * G_full + wy)`；
   - 将 51 个重行均匀分散到 51 个不同 CTA，充分占满 DCU 全部 64 个计算单元。

2. **【P2-R3-Opt-2】`csr_wave64_scalar_vector4` 消除重复内联与 SGPR 膨胀**：
   - 统一 `use_strided` 与 `!near` 的行计算路径，使得核心 4-way 展开内联函数 `vector4_original_p4` 在整个内核中仅展开内联一次；
   - 在 `mismatch` 极端回退分支中采用紧凑的 `#pragma unroll 1` 标量循环，避免编译器重复复制 4-way 双流指令管线；
   - 内核机器码体积从 4,448 字节缩减回 ~800 字节，标量寄存器需求从 56 SGPRs 降低至 ~24 SGPRs，彻底消除指令缓存（I-Cache）失效与调度气泡。

3. **【P2-R3-Opt-3】`dual4` 与 `quad4` 尾部不规则列分块 VGPR 瘦身**：
   - 保留整块瓦片（`full_tile`）全展开最高吞吐向量化路径；
   - 对于尾部列（非 512/1024 整数倍的边缘列分块），去除冗余的部分有效性 4-way 条件展开，改用紧凑的标量循环；
   - 彻底将 `dual4` VGPR 从 36 压减回 $\le 28$（活跃 Wave 从 7 恢复至 9 waves/SIMD），将 `quad4` VGPR 从 64 压减回 $\le 40$（活跃 Wave 从 4 恢复至 6 waves/SIMD，提升 +50% 硬件占用率）。

---

## 门禁与评测标准
1. 官方 18/18 项正确性门禁 100% 通过（`ALL PUBLIC TESTS PASSED`）；
2. Stage3 370/370 项综合门禁 100% 通过（`STAGE3_ALL_370_PASS`）；
3. 6 轮 × 200 次迭代同进程 AB/BA 交替配对基准测试（包含 `wmh20/21/22`, `misaligned`, `longtail`, `block_d25`, `uniform_d50`）。
