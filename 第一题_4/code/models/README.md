# 复用已有模型

本包不重复附带约3GB权重。请保留已有的完整 `Qwen2.5-1.5B-Instruct` 模型目录。

方式一：放入本目录，形成 `code/models/Qwen2.5-1.5B-Instruct/config.json`。

方式二：模型只保留一份，运行前设置：

```bash
export MODEL_PATH=/实际路径/Qwen2.5-1.5B-Instruct
```

每次参考生成和评测会根据 `config/model_integrity.json` 完整核验原始文件。
不能只复制config/tokenizer而遗漏权重，也不能使用3B/7B或另一revision替换。
