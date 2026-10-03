#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成边界数据集（官方 .bin 格式），供本地仿真与远程验证使用。

官方格式（小端）见 test_spmm.hip 文件头：
    int32 magic = 0x5053534E ("NSSP")
    int32 version = 1
    int64 M, K, N
    int64 nnz
    int32 row_ptr[M+1]
    int32 col_idx[nnz]
    float values[nnz]
    float B[K*N]

只依赖标准库，不依赖 numpy。
"""

import os
import random
import struct
import argparse

MAGIC = 0x5053534E
VERSION = 1


def write_case(path, M, K, N, rows, B):
    """rows: list of (cols, vals) 每行的列索引与数值（长度须一致）"""
    row_ptr = [0] * (M + 1)
    col_idx = []
    values = []
    for i, (cols, vals) in enumerate(rows):
        col_idx.extend(cols)
        values.extend(vals)
        row_ptr[i + 1] = len(col_idx)
    nnz = len(col_idx)

    with open(path, "wb") as f:
        f.write(struct.pack("<ii", MAGIC, VERSION))
        f.write(struct.pack("<qqqq", M, K, N, nnz))
        f.write(struct.pack("<%di" % (M + 1), *row_ptr))
        if nnz:
            f.write(struct.pack("<%di" % nnz, *col_idx))
            f.write(struct.pack("<%df" % nnz, *values))
        if K * N:
            f.write(struct.pack("<%df" % (K * N), *B))
    return nnz


def rand_B(rng, K, N):
    return [rng.uniform(-0.5, 0.5) for _ in range(K * N)]


def rand_row(rng, K, n, sort=True, unique=True):
    if unique and n <= K:
        cols = rng.sample(range(K), n)
    else:
        cols = [rng.randrange(K) for _ in range(n)]
    if sort:
        cols.sort()
    vals = [rng.uniform(-0.5, 0.5) for _ in cols]
    return cols, vals


def build(name, M, K, N, rng, row_fn):
    rows = [row_fn(rng, i, K) for i in range(M)]
    B = rand_B(rng, K, N)
    return name, M, K, N, rows, B


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--outdir", default=None)
    ap.add_argument("--seed", type=int, default=20261002)
    args = ap.parse_args()

    here = os.path.dirname(os.path.abspath(__file__))
    outdir = args.outdir or os.path.join(here, "edge_data")
    os.makedirs(outdir, exist_ok=True)
    rng = random.Random(args.seed)

    cases = []

    # --- 空 / 退化尺寸 ---------------------------------------------------
    cases.append(build("edge_zero_nnz", 64, 64, 32, rng,
                       lambda r, i, K: ([], [])))

    cases.append(build("edge_k0", 8, 0, 4, rng,
                       lambda r, i, K: ([], [])))

    cases.append(build("edge_n1", 64, 64, 1, rng,
                       lambda r, i, K: rand_row(r, K, 8)))

    cases.append(build("edge_single_row", 1, 128, 64, rng,
                       lambda r, i, K: rand_row(r, K, 40)))

    cases.append(build("edge_single_col", 128, 1, 64, rng,
                       lambda r, i, K: rand_row(r, K, 1)))

    cases.append(build("edge_m7", 7, 64, 64, rng,
                       lambda r, i, K: rand_row(r, K, 10)))

    # --- 非对齐尺寸（N / M 非 32、4 的倍数）-------------------------------
    cases.append(build("edge_n37", 50, 64, 37, rng,
                       lambda r, i, K: rand_row(r, K, 12)))

    cases.append(build("edge_n100", 64, 64, 100, rng,
                       lambda r, i, K: rand_row(r, K, 12)))

    cases.append(build("edge_n3", 64, 64, 3, rng,
                       lambda r, i, K: rand_row(r, K, 12)))

    cases.append(build("edge_m63_n65", 63, 65, 65, rng,
                       lambda r, i, K: rand_row(r, K, 9)))

    # --- 稀疏结构异常 ----------------------------------------------------
    # 大量全空行（模拟符号规则未触发的块）
    def mostly_empty(r, i, K):
        if i % 16 == 0:
            return rand_row(r, K, 20)
        return ([], [])
    cases.append(build("edge_all_empty_rows", 256, 128, 32, rng, mostly_empty))

    # col_idx 每行降序（不保证有序 —— 关键：任何"按列窗口"的实现都必须处理）
    cases.append(build("edge_unsorted_cols", 128, 256, 64, rng,
                       lambda r, i, K: rand_row(r, K, 30, sort=False)))

    # 行内重复列索引（CSR 中合法，参考实现按累加处理）
    def dup_cols(r, i, K):
        cols = [r.randrange(max(K, 1)) for _ in range(24)]
        return cols, [r.uniform(-0.5, 0.5) for _ in cols]
    cases.append(build("edge_dup_cols", 64, 32, 32, rng, dup_cols))

    # 单行极长（触发行切分路径：8192 个非零在 32 行里只集中在第 0 行）
    def one_long_row(r, i, K):
        if i == 0:
            return rand_row(r, K, min(8192, K))
        return rand_row(r, K, 2)
    cases.append(build("edge_long_row", 32, 8192, 32, rng, one_long_row))

    # 极端长尾：4096 行中前 8 行占绝大部分非零
    def extreme_tail(r, i, K):
        if i < 8:
            return rand_row(r, K, 400)
        if i % 7 == 0:
            return rand_row(r, K, 3)
        return ([], [])
    cases.append(build("edge_extreme_tail", 4096, 512, 32, rng, extreme_tail))

    # 宽 B、窄 A（N 远大于 K，访存模式与公开集不同）
    cases.append(build("edge_wide_B", 128, 32, 1024, rng,
                       lambda r, i, K: rand_row(r, K, 16)))

    # 稠密（100% 密度，检验 dense 路径与 CSR 路径的交叉点）
    cases.append(build("edge_dense", 128, 128, 64, rng,
                       lambda r, i, K: rand_row(r, K, K)))

    total = 0
    for name, M, K, N, rows, B in cases:
        path = os.path.join(outdir, name + ".bin")
        nnz = write_case(path, M, K, N, rows, B)
        total += 1
        print("%-24s M=%-5d K=%-5d N=%-5d nnz=%-8d" % (name, M, K, N, nnz))
    print("共 %d 个边界用例 -> %s" % (total, outdir))


if __name__ == "__main__":
    main()
