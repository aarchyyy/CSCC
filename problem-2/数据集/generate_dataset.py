#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
generate_dataset.py — 神经-符号融合动态稀疏矩阵乘算子数据集生成器

生成与测试程序 test_spmm.hip 对应的二进制数据集（.bin），小端格式：

    int32 magic  = 0x5053534E ("NSSP")
    int32 version = 1
    int64 M, K, N
    int64 nnz
    int32  row_ptr[M+1]
    int32  col_idx[nnz]
    float  values[nnz]
    float  B[K*N]

稀疏分布类型（模拟神经-符号融合大模型中的动态稀疏）：
    uniform   —— 均匀随机稀疏（近似稠密层剪枝）
    longtail  —— 幂律/长尾行分布（MoE 路由后专家命中不均衡）
    block     —— 结构化块稀疏（规则/路由触发的专家块）
    extreme   —— 极高稀疏（>=99%，动态激活稀疏）
    misaligned—— 边界尺寸（M/K/N 非 16/32 倍数）

用法：
    python generate_dataset.py [--outdir 数据集] [--seed 0]

依赖：numpy（>=1.20）
"""

import os
import struct
import argparse
import numpy as np

MAGIC = 0x5053534E
VERSION = 1


def write_case(path, M, K, N, row_ptr, col_idx, values, B):
    row_ptr = np.asarray(row_ptr, dtype=np.int32)
    col_idx = np.asarray(col_idx, dtype=np.int32)
    values = np.asarray(values, dtype=np.float32)
    B = np.asarray(B, dtype=np.float32).reshape(K, N)
    nnz = col_idx.shape[0]

    with open(path, "wb") as f:
        f.write(struct.pack("<ii", MAGIC, VERSION))
        f.write(struct.pack("<qqqq", M, K, N, nnz))
        row_ptr.tofile(f)
        col_idx.tofile(f)
        values.tofile(f)
        B.tofile(f)
    return nnz


def gen_uniform(rng, M, K, N, density):
    nnz_target = int(M * K * density)
    # 按行均匀采样
    row_ptr = np.zeros(M + 1, dtype=np.int32)
    col_idx = []
    values = []
    cnt = 0
    for i in range(M):
        per = max(0, int(round((nnz_target - cnt) / (M - i))))
        per = min(per, K)
        cols = rng.choice(K, size=per, replace=False).astype(np.int32)
        col_idx.append(cols)
        values.append(rng.uniform(-0.5, 0.5, size=per).astype(np.float32))
        cnt += per
        row_ptr[i + 1] = cnt
    col_idx = np.concatenate(col_idx) if col_idx else np.zeros(0, dtype=np.int32)
    values = np.concatenate(values) if values else np.zeros(0, dtype=np.float32)
    B = rng.uniform(-0.5, 0.5, size=(K, N)).astype(np.float32)
    return row_ptr, col_idx, values, B


def gen_longtail(rng, M, K, N, density):
    # 幂律：少数行占据绝大多数非零元（模拟专家命中不均衡）
    total = int(M * K * density)
    head_frac = 0.05          # 前 5% 行占 60% 非零
    head_rows = max(1, int(M * head_frac))
    head_nnz = int(total * 0.6)
    tail_nnz = total - head_nnz
    tail_rows = M - head_rows

    row_ptr = np.zeros(M + 1, dtype=np.int32)
    col_idx = []
    values = []
    for i in range(M):
        if i < head_rows:
            per = head_nnz // head_rows + (1 if i < head_nnz % head_rows else 0)
        else:
            per = tail_nnz // tail_rows + (1 if (i - head_rows) < tail_nnz % tail_rows else 0)
        per = min(per, K)
        cols = rng.integers(0, K, size=per).astype(np.int32)
        col_idx.append(cols)
        values.append(rng.uniform(-0.5, 0.5, size=per).astype(np.float32))
        row_ptr[i + 1] = row_ptr[i] + per
    col_idx = np.concatenate(col_idx) if col_idx else np.zeros(0, dtype=np.int32)
    values = np.concatenate(values) if values else np.zeros(0, dtype=np.float32)
    B = rng.uniform(-0.5, 0.5, size=(K, N)).astype(np.float32)
    return row_ptr, col_idx, values, B


def gen_block(rng, M, K, N, density, block=16):
    # 结构化块稀疏：以 block x block 为粒度随机保留块
    assert K % block == 0 and M % block == 0
    nb_m = M // block
    nb_k = K // block
    keep = rng.random((nb_m, nb_k)) < density

    row_ptr = np.zeros(M + 1, dtype=np.int32)
    col_idx = []
    values = []
    for i in range(nb_m):
        for r in range(block):
            row = i * block + r
            cnt = 0
            for j in range(nb_k):
                if keep[i, j]:
                    cols = np.arange(j * block, (j + 1) * block, dtype=np.int32)
                    col_idx.append(cols)
                    values.append(rng.uniform(-0.5, 0.5, size=block).astype(np.float32))
                    cnt += block
            row_ptr[row + 1] = row_ptr[row] + cnt
    col_idx = np.concatenate(col_idx) if col_idx else np.zeros(0, dtype=np.int32)
    values = np.concatenate(values) if values else np.zeros(0, dtype=np.float32)
    B = rng.uniform(-0.5, 0.5, size=(K, N)).astype(np.float32)
    return row_ptr, col_idx, values, B


def gen_misaligned(rng, M, K, N, density):
    # 边界尺寸：故意非 16/32 倍数
    return gen_uniform(rng, M, K, N, density)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--outdir", default="数据集")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    os.makedirs(args.outdir, exist_ok=True)
    rng = np.random.default_rng(args.seed)

    cases = {
        "uniform_1024x1024x256_d50":   (gen_uniform,     dict(M=1024, K=1024, N=256, density=0.50)),
        "uniform_2048x2048x512_d10":   (gen_uniform,     dict(M=2048, K=2048, N=512, density=0.10)),
        "extreme_2048x2048x512_d1pct": (gen_uniform,     dict(M=2048, K=2048, N=512, density=0.01)),
        "longtail_1024x1024x256_d5":   (gen_longtail,    dict(M=1024, K=1024, N=256, density=0.05)),
        "block_1024x1024x256_d25":     (gen_block,       dict(M=1024, K=1024, N=256, density=0.25, block=16)),
        "misaligned_250x130x40_d30":   (gen_misaligned,  dict(M=250, K=130, N=40, density=0.30)),
    }

    for name, (fn, kw) in cases.items():
        rp, ci, val, B = fn(rng, **kw)
        path = os.path.join(args.outdir, name + ".bin")
        nnz = write_case(path, kw["M"], kw["K"], kw["N"], rp, ci, val, B)
        print(f"{name:34s}  M={kw['M']:5d} K={kw['K']:5d} N={kw['N']:4d} "
              f"nnz={nnz:10d}  密度={100.0*nnz/(kw['M']*kw['K']):.3f}%  -> {path}")

    # 动态稀疏序列：同一形状，多次调用稀疏模式不同（用于 A5 动态鲁棒性评测）
    dyn_dir = os.path.join(args.outdir, "dynamic")
    os.makedirs(dyn_dir, exist_ok=True)
    M, K, N = 512, 512, 128
    for t in range(8):
        rp, ci, val, B = gen_uniform(rng, M, K, N, density=0.05)
        path = os.path.join(dyn_dir, f"frame_{t:02d}.bin")
        write_case(path, M, K, N, rp, ci, val, B)
    print(f"dynamic sequence: 8 frames (M={M} K={K} N={N}) -> {dyn_dir}/frame_*.bin")


if __name__ == "__main__":
    main()
