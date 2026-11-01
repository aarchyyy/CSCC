# P2 综合优化实验（P2-1, P2-2, P2-3, P2-4 累加集成）

- **工作实验目录**：`problem-2/experiments/p2-integrated-20261024/`
- **基准控制文件**：`sources/control.hip`（官方冻结 SHA256 `2fe7a85...`）
- **优化候选文件**：`sources/candidate.hip`（SHA256 `c63e8defa980544b0aacf059a13d024558de229c2c2f939b6bdd0d63b08cee06`）

---

## 包含的累加优化机制
1. **【P2-1】Wave64 dual4 标量化补全（P0 级）**：
   - 修复 `ns_spmm` 分派器漏题，使 `M > 512, 256 < N < 512`（如 `wmh20`、`wmh21`）路由至修复后的 `csr_wave64_scalar_dual4`；
   - 修复 `valid1` 跨循环导致整束串行发散的 Bug，引入 `full_tile1` 整束一致判断与循环内谓词。
2. **【P2-2】`csr_wave64_scalar_quad4` 尾块分支三档外提（P1 级）**：
   - 引入整束一致 `full_tile3` 与 `full_tile1`，尾块 $<512$ 列彻底移除 `valid2/3` 判断与寄存器指令。
3. **【P2-3】标量回退路径 `csr_wave64_scalar_tile2` 标量化（P2 级）**：
   - 将原 `launch_registers<2>` 的 `block(32, 8)` 重构为 `csr_wave64_scalar_tile2`（`block(64, 4)` + `readfirstlane`）；
   - 消除物理 Wave64 跨越两行导致的严重 SIMT 行间发散，启用 SMEM 标量行广播与 `full_tile1` 整束无分支快速通道。
4. **【P2-4】`ns_spmm_fused_mask` 尾字段位截断（P2 级）**：
   - 在 `kernel_fused_mask_vector4` 与 `scalar` 中对末尾字执行 `mask &= ((1u << (K & 31)) - 1u)` 预截断，彻底移除所有非零 bit 迭代循环内的 `if (k < K)` 分支开销。
