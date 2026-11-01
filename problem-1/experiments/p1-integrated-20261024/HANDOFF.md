# P1 综合优化交接备忘录（HANDOFF）

## 1. 当前状态
- 已完成 P1-1（KV-View 零拷贝视图与 Prefill 异步投递）与 P1-2（RoPE 算子位运算寻址与 32 位整数重构）的累加集成；
- `rope_exact.hip` 已编译为 `rope_exact.so`，SHA256 分别为：
  - `source_sha256`: `3d9a584b241fe9b2c7ccf60f867a52b8d303878438285feca06af34992d0a6be`
  - `library_sha256`: `805b41736298dee7a896251065de9bb29f4da53d59c3d8d6292902a1a336455f`
- `native_027.py` SHA256 为 `3f7dbc2e5682f66eb728097e78953fda9ae3a87b5a3955638d962cf1aa465d6a`；
- `candidate_support.py` 内部 `FROZEN_SHA` 校验通过，模块加载验证成功。

## 2. 核心机理要点
- P1-1: 剔除 28 层 `ExactPrefixCache.update` 中的多余 `.contiguous()`，每个 Graph 减少 56 个中间 GPU Copy Kernel，0-ULP 等价；
- P1-2: 用 `d = j & 127`、`partner = j ^ 64`、32 位移位除法消除 `gfx906` 慢速 64 位软件除法，大幅缩减指令长度，0-ULP 等价。
