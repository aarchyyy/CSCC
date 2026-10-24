# P1 第三轮深度联合优化实验（p1-round3-20261024）

- **工作实验目录**：`problem-1/experiments/p1-round3-20261024/`
- **候选工作包**：`candidate/`
- **编译产物**：`candidate/rope_exact.so`
- **对照组基准**：`p1-update-audit-20261016-v1/adapted` (SHA: `2b5836cd...`)

---

## 包含的累加优化机制（Round 1 + Round 2 + Round 3）

1. **【P1-R3-Opt-1】0 显存开销 Decode 步 GEMV 联合打包 (`_packed_gate_up`)**：
   - 将 `gate_proj.weight` 与 `up_proj.weight` 在 runner 构建时拼接为连续权重张量 `(17920, 1536)`；
   - 原参数对象重新绑定为该连续张量的 `.narrow()` 视图并强制垃圾回收与显存清理，**显存开销严格为 0 字节**；
   - Decode 单 token 步 (`M=1`) 触发单个 `F.linear(x, _packed_gate_up)` 融合 GEMV，每步减少 28 次独立内核启动；
   - 结果直接切片指针送入 `silu_mul_exact_f16` 融合算子。

2. **【P1-R3-Opt-2】12 头专化 `ExactPrefixCache` 与 Strided `kv_update_repeat6_f16`**：
   - 预分配完整 12 头的 K/V Cache `(28, 1, 12, capacity, 128)`；
   - 在 HIP 内核中一步完成当前步的 Key/Value 跨步写入及 2 头到 12 头的硬件级重复，消除 PyTorch 层的 `index_copy_` 与每层每次调用的 `repeat_kv` 内存复制；
   - `apply_repeat_kv` 检测到头数满足 12 直接返回张量视图。

3. **【P1-R3-Opt-3】残差相加与层归一化融合算子 (`forward_add_rmsnorm`)**：
   - 在 Attention 后的残差连接与 Post-Attention RMSNorm 之间实现单内核融合；
   - 寄存器直接累加输入残差并写出供下一阶段使用，同时在 LDS/寄存器内单 Wave 蝶式归约计算方差并归一化输出；
   - 消除每层单独的 `aten::add` 显存往返与内核启动。

4. **【P1-R3-Opt-4】RoPE (cos, sin) 静态查找表预计算切片**：
   - Runner 构建时一次性预计算完整长度的旋转位置编码表；
   - Prefill 阶段直接根据实际宽度静态切片，Decode 阶段直接按位置选取，完全消除运行时的动态三角函数计算与每步 7 次 GPU 内核启动。

5. **【P1-R3-Opt-5】分块批量解码图回放与 D2H 传输合并 (`CHUNK = 16`)**：
   - 在 `_step` 录制中将产生的 token 同步写入 GPU 预分配的 `token_history` 缓冲区；
   - 解码循环按 16 步为块进行 Graph Replay，单次批量 D2H 读取 token 列表并进行 EOS 扫描，消除逐 token 主机-设备 PCIe 强同步开销。

---

## 门禁验证标准
- 门禁测试脚本：`gate_updated.py --mode adapted`
- 正确性保障：
  - 数据集 A 单句 10/10 贪婪 Token 绝对 100% 匹配；
  - 44 项全量门禁检查全通过；
  - `kv_cache_oom == False` 绝不溢出。
