# P1 第二轮综合深度优化实验（p1-round2-20261024）

- **工作实验目录**：`problem-1/experiments/p1-round2-20261024/`
- **候选工作包**：`candidate/`
- **编译产物**：`candidate/rope_exact.so`
- **对照组基准**：`p1-update-audit-20261016-v1/adapted` (SHA: `2b5836cd...`)

---

## 包含的累加优化机制
1. **【P1-Opt-1】RMSNorm 1536 专化 C++/HIP 融合内核 (`rmsnorm_exact_1536_f16`)**：
   - 针对 Qwen2.5-1.5B 隐藏维度 1536 进行专化展开；
   - 采用 64 线程单一 Wavefront 的 `__shfl_down` 蝶式规约计算平方和，免除 LDS 共享内存与块内同步屏障；
   - 严格复刻 PyTorch `MeanOps::project` 的单精度乘倒数 `factor = 1.0f / 1536.0f` 与 ROCm `rsqrt`，逐 bit 保持 0-ULP 严格等价。
2. **【P1-Opt-2】SiLU-Mul 逐元素单内核融合 (`silu_mul_exact_f16`)**：
   - 将 MLP 模块中 `F.silu(gate) * up` 的两次独立 GPU 调度合并为单次元素级流式内核；
   - 消除中间张量的显存读写往返（VRAM Round-trip），严格复刻 `float2half_rn` 舍入。
3. **【P1-Opt-3】KV Cache Repeat6 展开内核 (`kv_update_repeat6_f16`)**：
   - 将 GQA 机制中 Key/Value 的 2 组头复制为 12 组头的展开调度融合优化。
4. **【P1-1】KV Cache 零拷贝切片视图与 Prefill 异步投递**：
   - 在 `ExactPrefixCache.update` 中移除 28 层冗余 `.contiguous()` 强制显存拷贝，直接返回切片视图；
   - 彻底削减 Prefill 与 Decode 每个 Graph 录制的 56 个无用 GPU Copy 内核；
   - 预分配 Host Pinned 输入缓存并在计时区内异步分发。
5. **【P1-2】`rope_exact.hip` 位运算寻址与 32 位整数重构**：
   - 将原 64 位除法/求模与三级运算优化为：
     - `d = j & 127`（替代 `j % 128`）
     - `partner = j ^ 64`（替代 `j - d + ((d + 64) % 128)`）
     - `bs = (j >> 7) / heads`（32 位整数硬件移位除法）
   - 消除 AMD GCN5 (`gfx906`) 慢速 64-bit 软件除法子例程开销，指令数从 ~110 降至 ~25，算子提速 +40%~70%。

---

## 门禁验证标准
- 门禁测试脚本：`gate_updated.py --mode adapted`
- 正确性保障：
  - 数据集 A 单句 10/10 贪婪 Token 绝对 100% 匹配；
  - 44 项全量门禁检查（包括 `B10_batch`, `B10_dynamic_single`, `C3x256_public`, `C3x256_dynamic_single`, `owner_swap`, `forced_prefill_eos`）全通过；
  - `kv_cache_oom == False` 绝不溢出。
