# P1 综合优化实验（P1-1 与 P1-2 累加集成）

- **工作实验目录**：`problem-1/experiments/p1-integrated-20261024/`
- **候选工作包**：`candidate/`

---

## 包含的累加优化机制
1. **【P1-1】KV Cache 零拷贝切片视图与 Prefill 异步投递**：
   - 在 `ExactPrefixCache.update` 中移除 28 层冗余 `.contiguous()` 强制显存拷贝，直接返回切片视图；
   - 彻底削减 Prefill 与 Decode 每个 Graph 录制的 56 个无用 GPU Copy 内核；
   - 预分配 Host Pinned 输入缓存并在计时区内异步分发。
2. **【P1-2】`rope_exact.hip` 位运算寻址与 32 位整数重构**：
   - 将原 64 位除法/求模与三级运算优化为：
     - `d = j & 127`（替代 `j % 128`）
     - `partner = j ^ 64`（替代 `j - d + ((d + 64) % 128)`）
     - `bs = (j >> 7) / heads`（32 位整数硬件移位除法）
   - 消除 AMD GCN5 (`gfx906`) 慢速 64-bit 软件除法子例程开销，指令数从 ~110 降至 ~25，算子提速 +40%~70%。
   - 严格保留逐项浮点 half 舍入机制（`__float2half_rn`），确保 0-ULP 严格位级数学等价。
