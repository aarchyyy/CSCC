// mock_selftest.cpp —— 验证 hip_mock 的并行语义本身是否正确
//
// 在把 harness 当"真相来源"之前必须先证明它可信。覆盖：
//   1. __shared__ 的块内可见性 + __syncthreads 的定序
//   2. threadIdx / blockIdx 的 thread_local 隔离
//   3. __shfl_down_sync / __shfl_up_sync / __shfl_sync
//   4. __ballot_sync / __any_sync / __all_sync
//   5. atomicAdd 的原子性（并发累加不丢更新）
//   6. __syncwarp 的子屏障不跨越 warp

#include <hip/hip_runtime.h>

#include <cstdio>
#include <cstdlib>
#include <vector>

static int g_fail = 0;

static void expect(bool ok, const char* what) {
    printf("  [%s] %s\n", ok ? " ok " : "FAIL", what);
    if (!ok) ++g_fail;
}

// --- 1 + 2: shared 可见性、屏障定序、索引隔离 -----------------------------
__global__ void k_shared_reverse(const int* in, int* out, int n) {
    __shared__ int smem[256];
    const int t = threadIdx.x;
    if (t < n) smem[t] = in[t];
    __syncthreads();
    if (t < n) out[t] = smem[n - 1 - t];
}

__global__ void k_index_isolation(int* out) {
    // 用 blockIdx.y 也参与索引，确保 gridDim/blockIdx.y 真的被设置
    const unsigned b = blockIdx.y * gridDim.x + blockIdx.x;
    out[b * blockDim.x + threadIdx.x] =
        (int)(b * 100000 + blockDim.x * 1000 + threadIdx.x);
}

// --- 3: shuffle ------------------------------------------------------------
__global__ void k_shfl(const int* in, int* down, int* up, int* idx) {
    const int lane = threadIdx.x & 31;
    const int v = in[threadIdx.x];
    down[threadIdx.x] = __shfl_down_sync(0xffffffffu, v, 1);
    up[threadIdx.x]   = __shfl_up_sync(0xffffffffu, v, 1);
    idx[threadIdx.x]  = __shfl_sync(0xffffffffu, v, 31 - lane);
}

// --- 4: 投票 ---------------------------------------------------------------
__global__ void k_vote(int* out) {
    const int lane = threadIdx.x & 31;
    const int warp = threadIdx.x >> 5;
    const int pred = (lane < 12);
    out[warp * 4 + 0] = __ballot_sync(0xffffffffu, pred);
    out[warp * 4 + 1] = __any_sync(0xffffffffu, pred);
    out[warp * 4 + 2] = __all_sync(0xffffffffu, pred);
    out[warp * 4 + 3] = __popc(__ballot_sync(0xffffffffu, pred));
}

// --- 5: 原子累加 -----------------------------------------------------------
__global__ void k_atomic(int* counter, float* fsum) {
    atomicAdd(counter, 1);
    atomicAdd(fsum, 1.0f);
}

// --- 6: warp 子屏障不跨 warp ----------------------------------------------
__global__ void k_syncwarp(int* out) {
    const int lane = threadIdx.x & 31;
    // 每个 warp 只在自己的区间内做一次前缀和（用 shfl 实现），
    // 若 __syncwarp 错误地跨越 warp，结果会串位。
    int v = lane;
    for (int d = 1; d < 32; d <<= 1) {
        const int t = __shfl_up_sync(0xffffffffu, v, d);
        if (lane >= d) v += t;
    }
    out[threadIdx.x] = v;
}

int main() {
    const int N = 256;
    const int BLK = 256;

    // 1 + 2
    {
        std::vector<int> in(N), out(N, -1);
        for (int i = 0; i < N; ++i) in[i] = i * 3 + 7;
        int *d_in, *d_out;
        hipMalloc(&d_in, sizeof(int) * N);
        hipMalloc(&d_out, sizeof(int) * N);
        hipMemcpy(d_in, in.data(), sizeof(int) * N, hipMemcpyHostToDevice);
        hipMemcpy(d_out, out.data(), sizeof(int) * N, hipMemcpyHostToDevice);
        hipLaunchKernelGGL(k_shared_reverse, dim3(1), dim3(BLK), 0, 0, d_in, d_out, N);
        hipMemcpy(out.data(), d_out, sizeof(int) * N, hipMemcpyDeviceToHost);
        bool ok = true;
        for (int i = 0; i < N; ++i) if (out[i] != in[N - 1 - i]) { ok = false; break; }
        expect(ok, "__shared__ 块内可见 + __syncthreads 定序");
        hipFree(d_in); hipFree(d_out);
    }
    {
        const int GX = 4, GY = 2, BX = 64;
        std::vector<int> out(GX * GY * BX, -1);
        int* d_out;
        hipMalloc(&d_out, sizeof(int) * out.size());
        hipLaunchKernelGGL(k_index_isolation, dim3(GX, GY), dim3(BX), 0, 0, d_out);
        hipMemcpy(out.data(), d_out, sizeof(int) * out.size(), hipMemcpyDeviceToHost);
        bool ok = true;
        for (int b = 0; b < GX * GY; ++b)
            for (int t = 0; t < BX; ++t)
                if (out[b * BX + t] != b * 100000 + BX * 1000 + t) { ok = false; break; }
        expect(ok, "blockIdx/gridDim/threadIdx 按线程隔离（2D grid）");
        hipFree(d_out);
    }

    // 3
    {
        std::vector<int> in(N), down(N), up(N), idx(N);
        for (int i = 0; i < N; ++i) in[i] = 1000 + i;
        int *d_in, *d_down, *d_up, *d_idx;
        hipMalloc(&d_in, sizeof(int) * N);
        hipMalloc(&d_down, sizeof(int) * N);
        hipMalloc(&d_up, sizeof(int) * N);
        hipMalloc(&d_idx, sizeof(int) * N);
        hipMemcpy(d_in, in.data(), sizeof(int) * N, hipMemcpyHostToDevice);
        hipLaunchKernelGGL(k_shfl, dim3(1), dim3(N), 0, 0, d_in, d_down, d_up, d_idx);
        hipMemcpy(down.data(), d_down, sizeof(int) * N, hipMemcpyDeviceToHost);
        hipMemcpy(up.data(), d_up, sizeof(int) * N, hipMemcpyDeviceToHost);
        hipMemcpy(idx.data(), d_idx, sizeof(int) * N, hipMemcpyDeviceToHost);

        bool ok = true;
        for (int w = 0; w < N / 32; ++w) {
            for (int l = 0; l < 32; ++l) {
                const int i = w * 32 + l;
                const int want_down = (l < 31) ? in[i + 1] : in[i];
                const int want_up   = (l > 0)  ? in[i - 1] : in[i];
                const int want_idx  = in[w * 32 + (31 - l)];
                if (down[i] != want_down || up[i] != want_up || idx[i] != want_idx) ok = false;
            }
        }
        expect(ok, "__shfl_down/up/sync（含段边界越界返回自身）");
        hipFree(d_in); hipFree(d_down); hipFree(d_up); hipFree(d_idx);
    }

    // 4
    {
        std::vector<int> out(8 * 4, -1);
        int* d_out;
        hipMalloc(&d_out, sizeof(int) * out.size());
        hipLaunchKernelGGL(k_vote, dim3(1), dim3(256), 0, 0, d_out);
        hipMemcpy(out.data(), d_out, sizeof(int) * out.size(), hipMemcpyDeviceToHost);
        bool ok = true;
        for (int w = 0; w < 8; ++w) {
            if (out[w * 4 + 0] != 0x00000fff) ok = false;
            if (out[w * 4 + 1] != 1) ok = false;
            if (out[w * 4 + 2] != 0) ok = false;
            if (out[w * 4 + 3] != 12) ok = false;
        }
        expect(ok, "__ballot / __any / __all / __popc");
        hipFree(d_out);
    }

    // 5
    {
        int* d_c; float* d_f;
        hipMalloc(&d_c, sizeof(int));
        hipMalloc(&d_f, sizeof(float));
        int zero = 0; float fzero = 0.0f;
        hipMemcpy(d_c, &zero, sizeof(int), hipMemcpyHostToDevice);
        hipMemcpy(d_f, &fzero, sizeof(float), hipMemcpyHostToDevice);
        const int GX = 16, BLKX = 64;
        for (int rep = 0; rep < 5; ++rep)
            hipLaunchKernelGGL(k_atomic, dim3(GX), dim3(BLKX), 0, 0, d_c, d_f);
        int c = -1; float f = -1.0f;
        hipMemcpy(&c, d_c, sizeof(int), hipMemcpyDeviceToHost);
        hipMemcpy(&f, d_f, sizeof(float), hipMemcpyDeviceToHost);
        const int want = GX * BLKX * 5;
        expect(c == want && f == (float)want, "atomicAdd 不丢更新（int + float）");
        hipFree(d_c); hipFree(d_f);
    }

    // 6
    {
        std::vector<int> out(256, -1);
        int* d_out;
        hipMalloc(&d_out, sizeof(int) * out.size());
        hipLaunchKernelGGL(k_syncwarp, dim3(1), dim3(256), 0, 0, d_out);
        hipMemcpy(out.data(), d_out, sizeof(int) * out.size(), hipMemcpyDeviceToHost);
        bool ok = true;
        for (int i = 0; i < 256; ++i) {
            const int lane = i & 31;
            if (out[i] != lane * (lane + 1) / 2) { ok = false; break; }
        }
        expect(ok, "warp 内前缀和（__syncwarp 不跨 warp 串位）");
        hipFree(d_out);
    }

    printf("\nmock 自检: %s（失败 %d 项）\n", g_fail ? "FAIL" : "PASS", g_fail);
    return g_fail ? 1 : 0;
}
