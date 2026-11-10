# BW五类HIP算子有限样本独立复核

日期：2026-11-10。本次是新增的真实BW测试，不是历史日志的重命名或对历史测量的追认。未加载Qwen模型、未修改交付实现或官方文件、未运行性能基准；只使用单个Python测试进程。该进程已退出，GPU测试阶段完成。

## 结果

`hip-operator-finite.json` 状态为 `FINITE_SAMPLES_BITWISE_PASS_NOT_GLOBAL_0ULP`：5类算子、21个case、36组输出张量全部逐FP16存储位相同，所有样本max ULP distance=0。总执行时间4.459秒，远程命令退出码0。该结论严格限于以下列出的样本。

- RoPE：3个case，B/S=(1,1),(1,7),(2,65)，Q12头、K2头、head_dim128；BSHD转BHSD的非平凡stride。随机FP32相位*100，复制两半后cos/sin转FP16。独立参考为安装的HF `apply_rotary_pos_emb`；确认每case确实launch自定义HIP且无fallback。
- RMSNorm：6个case，rows=1,2,3,4,5,17，width1536，eps1e-6，覆盖交付HIP rows<=2、<=4、>4三个block-size分支；随机FP16输入与FP16(1+Normal*0.05)权重，参考为未修改的安装版 `Qwen2RMSNorm.forward`。
- Add+RMSNorm：对应上述6个case；先按PyTorch FP16残差相加，再调用独立HF RMSNorm，残差输出和归一化输出均逐位比较。
- SiLU*Up：2个case，rows=1,3，intermediate_width8960；分别直接调用 `silu_mul_exact_f16` 与 `packed_gate_up_silu_mul_exact_f16`，参考 `torch.nn.functional.silu(gate) * up`，两个阶段均保留原生FP16舍入。共6个HIP导出被覆盖。
- KV update+repeat6：4个case，BHSD contiguous和BSHD transpose strided两种输入布局，分别past/q_len=(0,1),(5,7)，max_cache_len32，2->12头，head_dim128；参考HF `repeat_kv(...,6)`后原生slice写入，比较整个缓存含未写入的sentinel区域。

随机种子从110710依次到110724；每个case的seed、形状、stride、参考源代码/源文件哈希、差异计数及ULP定义均保留在JSON。RMSNorm和对应Add+RMSNorm复用同seed/张量，以明确分离相加与归一化结果。

## 当前交付物绑定

环境：BW，gfx936:sramecc+:xnack-，68702699520bytes可见显存，PyTorch2.4.1，HIP6.1.25065，Transformers4.46.3。

本次加载已在隔离目录从当前交付源码编译的 `hip-build-probe/rope_exact.so`：

- 当前交付 `rope_exact.hip` 与 `kernels/rope_exact.hip`：SHA256 `60ef6e2e38513a10f0f8c36507e88ba9a351a68d5fbd24c855d7d3b4c1d7f8fa`。
- 隔离编译库：SHA256 `6e363b11c8110574eea0a2cfe5e9c9eb05d0d14723eea2173c13b366e8cf43ff`。
- 当前交付Python封装 `rope_exact.py`：SHA256 `2697e22ac987a8556beed005fa090dee724707b9acbe4abd00bfa6bbc63a7536`。
- 以上源码/库运行前后哈希完全相同；测试开始时核对构建metadata中的source/library哈希与实际文件相符。
- 构建采用`-O3 -shared -fPIC -fno-fast-math -ffp-contract=off --offload-arch=gfx936:sramecc+:xnack-`，详细命令保留于结果JSON和原先hip-build-proof.json。

文件证据：

- 新测试脚本：`hip_operator_finite_probe.py`。
- 精确远程执行命令：`hip_operator_finite_command.sh`。
- 原始逐case日志：`hip-operator-finite.log`。
- 完整结果与哈希：`hip-operator-finite.json`。

## 与已有材料的区别

检查过项目旧 `第一小题/实验/20261010-rope-restored/operator-evidence/submission/test_rope_operator.py`：只覆盖旧RoPE API `supports/apply`；相关model probe还硬编码Z200和历史源码，不能直接证明当前BW五算子。因此本次新增小规模直接算子测试，不运行历史大型模型/Graph脚本。

另独立读取用户另一助手记录 `.gemini/antigravity/brain/37c3a7c8-4296-49f5-9689-af9b9310610e/.system_generated/steps/149/output.txt`，确有“5类算子diff0/exact=True”的原始stdout。该361-byte输出未提供shape/seed/完整脚本/源码哈希，不能由它推出全域0ULP。`tasks/task-153.log`则是实际Qwen runner的契约边界检查，记录了当前HIP source/library哈希和少量生成/空输入/窗口溢出/混合长度行为，不是5算子完整设计证明。上述历史stdout与本次21case结果是不同证据，不合并成历史复测或同一次实验。

## 结论边界

本次证明：当前交付的这5类HIP算子在所列BW环境、输入分布、形状及有限seed下，实际自定义HIP结果与独立原生HF/PyTorch对照逐存储位相同。

本次不证明所有FP16位模式、所有合法序列位置0..32767、任意形状/stride、特殊值/subnormal、Graph replay或所有硬件均为0ULP；也不证明报告中不存在的 `rope_kv_update_repeat6_decode_f16` 已实现，不证明端到端模型通过或性能加速。报告中“全部合法位置”“100%硬件指令级0ULP”等全称断言仍须降为已测样本范围，或另提供相应证明与覆盖。
