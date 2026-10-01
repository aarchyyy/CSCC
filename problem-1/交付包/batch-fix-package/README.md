# 批处理修复部署包

将本压缩包上传到远程 `/root/private_data/`，解压后执行：

```bash
python3 batch-fix-package/install.py \
  --code-root '/root/private_data/第一题/(小)第一题/code' --verify
```

安装器校验随包 SHA256，在 code/ 内创建新的 `submission_batch_fixed_随机字符/`。
不会覆盖原 submission、模型、baseline、数据、参考或结果，不会安装/升级依赖。

安装后会自动：
1. 检查 DCU 环境和模型文件。
2. 验证当前 baseline 与已有参考一致，再验证修复版单条、批量与 baseline 一致。
3. 仅当前两步通过后运行 quick 性能评测。

终端会打印安装目录和 `logs/batch-fix-随机字符/` 日志目录。
成功需看到 `BATCH CORRECTNESS: PASS`，随后性能评测 `STATUS: PASS`，且退出码为 0。
若失败，原程序仍可使用；不要删除或重建参考答案。

请保留 correctness.json、correctness.log、quick.log（如已生成）以及 results_submission_quick.json（如已生成）。
这些文件用来判断数值一致性和实际加速；测试失败时可能没有 quick 结果。

默认模型仍为 Qwen2.5-1.5B-Instruct，批次上限 4，token 预算 4096。
默认首 token 语义明确兼容旧 baseline，标准模式未经参考口径统一不要用于比赛评分。
本次绕过 vLLM/FlashAttention 的失败路径，采用 PyTorch math SDPA 批处理；没有修复第三方扩展的二进制兼容性。

本机使用微型随机 Qwen2 完成 CPU 回归测试；真实海光 DCU fp16 正确性、OOM 和速度须由上述命令验收。不得将旧的 9.75 倍结果当作本版本实测值。

若调整参数，需要重新跑正确性与 quick：

```bash
MAX_BATCH_SIZE=2 MAX_BATCH_TOKENS=4096 bash '/实际安装目录/verify_remote.sh'
```

完整评测使用安装器打印的实际路径；与 quick 保持相同环境变量设置。
