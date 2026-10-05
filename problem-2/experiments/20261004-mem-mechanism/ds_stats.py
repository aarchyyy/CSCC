#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""解析公开数据集 .bin，统计决定 SpMM 访存行为的结构量。
   不属于提交物，仅用于分析。"""
import struct, sys, os
import numpy as np

DATASETS = [
    "block_1024x1024x256_d25.bin",
    "extreme_2048x2048x512_d1pct.bin",
    "longtail_1024x1024x256_d5.bin",
    "misaligned_250x130x40_d30.bin",
    "uniform_1024x1024x256_d50.bin",
    "uniform_2048x2048x512_d10.bin",
]

def load(path):
    with open(path, "rb") as f:
        magic, ver = struct.unpack("<ii", f.read(8))
        assert magic == 0x5053534E, hex(magic)
        M, K, N, nnz = struct.unpack("<qqqq", f.read(32))
        rp = np.frombuffer(f.read(4*(M+1)), dtype=np.int32)
        ci = np.frombuffer(f.read(4*nnz),   dtype=np.int32)
        val= np.frombuffer(f.read(4*nnz),   dtype=np.float32)
        B  = np.frombuffer(f.read(4*K*N),   dtype=np.float32)
    return M, K, N, nnz, rp, ci, val, B

def main(root):
    print(f"{'数据集':34s} {'有序行%':>8s} {'重复列%':>8s} {'行长 中位':>9s} {'最大':>7s} "
          f"{'行长CV':>8s} {'唯一B行':>9s} {'B行复用':>8s}")
    print("-" * 105)
    for name in DATASETS:
        p = os.path.join(root, name)
        if not os.path.exists(p):
            print(f"{name:34s}  (缺)")
            continue
        M, K, N, nnz, rp, ci, val, B = load(p)

        # 每行是否已排序
        starts = rp[:-1]; lens = np.diff(rp)
        sorted_rows = 0; dup_nnz = 0
        for i in range(M):
            if lens[i] <= 1:
                sorted_rows += 1; continue
            seg = ci[starts[i]:starts[i]+lens[i]]
            if np.all(seg[1:] > seg[:-1]):
                sorted_rows += 1
            elif np.all(seg[1:] >= seg[:-1]):
                dup_nnz += int(np.sum(seg[1:] == seg[:-1]))
        uniq_rows = len(np.unique(ci))          # 被触及的 B 行数
        reuse = nnz / uniq_rows if uniq_rows else 0

        L = lens[lens > 0]
        cv = L.std() / L.mean() if len(L) and L.mean() else 0
        print(f"{name:34s} {100.0*sorted_rows/M:8.1f} {100.0*dup_nnz/max(nnz,1):8.2f} "
              f"{int(np.median(L)):9d} {int(L.max()):7d} {cv:8.2f} "
              f"{uniq_rows:9d} {reuse:8.1f}")

    print()
    print("='有序行%'：列索引严格递增的行占比 → 决定能否用二分定位 k 切片")
    print("  '行长CV'：行长变异系数 → 决定负载均衡难度")
    print("  'B行复用'：平均每个 B 行被多少个非零元使用 → 共享内存切片的复用上界")
    print()

    # k 切片的非零元分布：切片内平均每行有多少非零（决定切片法是否划算）
    print("k 切片可用性（切片边长 Ks 内，平均每行的非零元个数）")
    print(f"{'数据集':34s} " + " ".join(f"{('Ks=%d'%ks):>9s}" for ks in (16, 32, 64, 128)))
    print("-" * 78)
    for name in DATASETS:
        p = os.path.join(root, name)
        if not os.path.exists(p): continue
        M, K, N, nnz, rp, ci, val, B = load(p)
        row = np.repeat(np.arange(M, dtype=np.int64), np.diff(rp).astype(np.int64))
        cells = []
        for ks in (16, 32, 64, 128):
            ns = (K + ks - 1) // ks
            # 每个 (行, 切片) 单元里的非零元个数
            cell = row * ns + (ci // ks)
            cnt = np.bincount(cell, minlength=M * ns)
            per_cell = cnt.mean()
            occupied = (cnt > 0).mean()
            cells.append(f"{per_cell:9.2f}")
        print(f"{name:34s} " + " ".join(cells))

if __name__ == "__main__":
    root = sys.argv[1] if len(sys.argv) > 1 else "."
    main(root)
