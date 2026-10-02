// hip_runtime.h —— HIP 子集的 CPU 仿真实现（本地调试用，不参与交付）
//
// 目的：让官方 test_spmm.hip 与参赛实现一字不改地用 g++ 编译并在 CPU 上运行，
//       从而在本地验证索引数学、边界处理与动态帧一致性。
//
// 语义映射与已知限制见 docs/superpowers/specs/2026-10-02-ns-spmm-design.md §5。
//
// 核心机制：
//   · 逐 block 顺序执行；block 内每线程一个 std::thread；
//   · blockIdx/threadIdx/blockDim/gridDim 为 thread_local；
//   · __syncthreads() = 按 block 计数的屏障；__syncwarp() = 按 warp 计数的子屏障；
//   · __shfl_* / __ballot_sync 经 warp 级共享暂存数组 + 屏障实现；
//   · __shared__ 展开为 static（见下方声明处的限制说明）。
//
// 【限制】本地仿真只用于正确性，性能数值无意义（线程创建/屏障开销远大于真实 GPU）。

#pragma once
#ifndef NS_SPMM_HIP_MOCK_HPP
#define NS_SPMM_HIP_MOCK_HPP

#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <chrono>
#include <condition_variable>
#include <memory>
#include <mutex>
#include <thread>
#include <utility>
#include <vector>

// ===========================================================================
// 0. 修饰符（必须在任何使用它们的地方之前定义）
// ===========================================================================

#define __global__
#define __device__
#define __host__
#define __forceinline__ inline
#define __launch_bounds__(...)
// 与真实 HIP 一致：变参宏，这样 HIP_KERNEL_NAME(kernel<A,B>) 这种带逗号的
// 模板实参列表（外层再加一层括号）也能正常工作。
#define HIP_KERNEL_NAME(...) __VA_ARGS__

// 【限制】__shared__ 展开为函数级 static：
//   · 块内所有线程共享同一份 —— 语义正确；
//   · 跨 block 不复位 —— 因本仿真逐 block 顺序执行，且内核一律"先完整写、再
//     __syncthreads、再读"，语义等价；
//   · 不支持运行时尺寸（`extern __shared__`），内核必须用编译期常量尺寸。
#define __shared__ static

// ===========================================================================
// 1. 基础类型
// ===========================================================================

// 构造函数必须是 constexpr：否则 `inline thread_local dim3` 需要动态初始化，
// 生成的 TLS init 函数在 MinGW 上不会被 COMDAT 合并，导致多 TU 链接期重复定义。
struct dim3 {
    unsigned x, y, z;
    constexpr dim3(unsigned x_ = 1, unsigned y_ = 1, unsigned z_ = 1)
        : x(x_), y(y_), z(z_) {}
};

struct float2 { float x, y; };
struct float4 { float x, y, z, w; };
struct int4   { int   x, y, z, w; };

// 向量构造器（真实 HIP 提供，内核会用到）
__forceinline__ float2 make_float2(float x, float y) { return float2{x, y}; }
__forceinline__ float4 make_float4(float x, float y, float z, float w) {
    return float4{x, y, z, w};
}
__forceinline__ float4 make_float4(float v) { return float4{v, v, v, v}; }
__forceinline__ int4 make_int4(int x, int y, int z, int w) { return int4{x, y, z, w}; }

using hipStream_t = void*;
using hipError_t  = int;
using hipEvent_t  = void*;

enum hipErrorConstant { hipSuccess = 0 };
enum hipMemcpyKind {
    hipMemcpyHostToHost     = 0,
    hipMemcpyHostToDevice   = 1,
    hipMemcpyDeviceToHost   = 2,
    hipMemcpyDeviceToDevice = 3,
    hipMemcpyDefault        = 4,
};

// ===========================================================================
// 2. 线程索引 / 屏障基础设施
// ===========================================================================

class HipBarrier {
public:
    explicit HipBarrier(int n) : n_(n), count_(0), gen_(0) {}
    HipBarrier(HipBarrier&& o) noexcept : n_(o.n_), count_(0), gen_(0) {}
    HipBarrier(const HipBarrier&) = delete;
    HipBarrier& operator=(const HipBarrier&) = delete;

    void wait() {
        if (n_ <= 1) return;
        std::unique_lock<std::mutex> lk(m_);
        const int g = gen_;
        if (++count_ == n_) { count_ = 0; ++gen_; cv_.notify_all(); }
        else cv_.wait(lk, [&] { return gen_ != g; });
    }

private:
    std::mutex m_;
    std::condition_variable cv_;
    int n_, count_, gen_;
};

// warp 内跨线程暂存区（__shfl_* / __ballot_sync 用）
struct HipWarpShared {
    float f[32];
    int i[32];
    unsigned int u[32];
};

inline thread_local dim3 blockIdx;
inline thread_local dim3 threadIdx;
inline thread_local dim3 blockDim;
inline thread_local dim3 gridDim;

inline thread_local HipBarrier* hip_tls_block_bar = nullptr;
inline thread_local HipBarrier* hip_tls_warp_bar  = nullptr;
inline thread_local HipWarpShared* hip_tls_warp_sh = nullptr;
inline thread_local int hip_tls_lane = 0;

__forceinline__ int hip_mock_lane() { return hip_tls_lane; }

inline void hip_mock_syncthreads() {
    if (hip_tls_block_bar) hip_tls_block_bar->wait();
}
inline void hip_mock_syncwarp() {
    if (hip_tls_warp_bar) hip_tls_warp_bar->wait();
}

#define __syncthreads() hip_mock_syncthreads()
#define __syncwarp(...) hip_mock_syncwarp()

// ===========================================================================
// 4. warp 级原语
// ===========================================================================

// 注意：以下实现中所有 lane 都必须执行相同次数的屏障调用，
//       因此分支不得跨越屏障 —— 越界情形在屏障之后用三元表达式选择。
#define HIP_SHFL_IMPL(TYPE, FIELD, CONV, BACK)                                 \
    __forceinline__ TYPE __shfl_sync(unsigned, TYPE v, int src, int width = 32) { \
        HipWarpShared* sh = hip_tls_warp_sh;                                    \
        const int lane = hip_tls_lane;                                          \
        sh->FIELD[lane] = CONV(v);                                              \
        hip_tls_warp_bar->wait();                                               \
        const int base = lane & ~(width - 1);                                   \
        const TYPE r = BACK(sh->FIELD[base + ((src % width) + width) % width]); \
        hip_tls_warp_bar->wait();                                               \
        return r;                                                               \
    }                                                                           \
    __forceinline__ TYPE __shfl_down_sync(unsigned, TYPE v, unsigned d, int width = 32) { \
        HipWarpShared* sh = hip_tls_warp_sh;                                    \
        const int lane = hip_tls_lane;                                          \
        sh->FIELD[lane] = CONV(v);                                              \
        hip_tls_warp_bar->wait();                                               \
        const int base = lane & ~(width - 1);                                   \
        const int sub  = (lane - base) + (int)d;                                \
        const TYPE r = (sub < width) ? BACK(sh->FIELD[base + sub]) : v;         \
        hip_tls_warp_bar->wait();                                               \
        return r;                                                               \
    }                                                                           \
    __forceinline__ TYPE __shfl_up_sync(unsigned, TYPE v, unsigned d, int width = 32) { \
        HipWarpShared* sh = hip_tls_warp_sh;                                    \
        const int lane = hip_tls_lane;                                          \
        sh->FIELD[lane] = CONV(v);                                              \
        hip_tls_warp_bar->wait();                                               \
        const int base = lane & ~(width - 1);                                   \
        const int sub  = (lane - base) - (int)d;                                \
        const TYPE r = (sub >= 0) ? BACK(sh->FIELD[base + sub]) : v;            \
        hip_tls_warp_bar->wait();                                               \
        return r;                                                               \
    }

HIP_SHFL_IMPL(float, f, (float), (float))
HIP_SHFL_IMPL(int,   i, (int),   (int))
HIP_SHFL_IMPL(unsigned int, u, (unsigned int), (unsigned int))

#undef HIP_SHFL_IMPL

// __shfl_sync 的 X 形式（按字节/半字），本赛题用不到，提供以免链接失败
__forceinline__ float  __shfl_xor_sync(unsigned m, float v, int laneMask, int w = 32) {
    return __shfl_sync(m, v, hip_tls_lane ^ laneMask, w);
}
__forceinline__ int    __shfl_xor_sync(unsigned m, int v, int laneMask, int w = 32) {
    return __shfl_sync(m, v, hip_tls_lane ^ laneMask, w);
}

__forceinline__ unsigned __ballot_sync(unsigned, int pred) {
    HipWarpShared* sh = hip_tls_warp_sh;
    const int lane = hip_tls_lane;
    sh->u[lane] = pred ? 1u : 0u;
    hip_tls_warp_bar->wait();
    unsigned m = 0;
    for (int i = 0; i < 32; ++i) m |= (sh->u[i] << i);
    hip_tls_warp_bar->wait();
    return m;
}

__forceinline__ int __all_sync(unsigned, int pred) {
    return __ballot_sync(0xffffffffu, pred) == 0xffffffffu;
}
__forceinline__ int __any_sync(unsigned, int pred) {
    return __ballot_sync(0xffffffffu, pred) != 0u;
}

__forceinline__ int __popc(unsigned x) { return __builtin_popcount(x); }
__forceinline__ int __ffs(int x)       { return __builtin_ffs(x); }
__forceinline__ int __clz(unsigned x)  { return x ? __builtin_clz(x) : 32; }

// ===========================================================================
// 5. 原子操作（仅保证正确性，不求性能）
// ===========================================================================

namespace hip_mock_detail {
inline std::mutex& atomic_mutex() {
    static std::mutex m;
    return m;
}
}  // namespace hip_mock_detail

__forceinline__ float atomicAdd(float* p, float v) {
    std::lock_guard<std::mutex> lk(hip_mock_detail::atomic_mutex());
    const float old = *p;
    *p = old + v;
    return old;
}
__forceinline__ int atomicAdd(int* p, int v) {
    std::lock_guard<std::mutex> lk(hip_mock_detail::atomic_mutex());
    const int old = *p;
    *p = old + v;
    return old;
}
__forceinline__ unsigned int atomicAdd(unsigned int* p, unsigned int v) {
    std::lock_guard<std::mutex> lk(hip_mock_detail::atomic_mutex());
    const unsigned int old = *p;
    *p = old + v;
    return old;
}
__forceinline__ int atomicMax(int* p, int v) {
    std::lock_guard<std::mutex> lk(hip_mock_detail::atomic_mutex());
    const int old = *p;
    *p = old > v ? old : v;
    return old;
}
__forceinline__ int atomicCAS(int* p, int cmp, int v) {
    std::lock_guard<std::mutex> lk(hip_mock_detail::atomic_mutex());
    const int old = *p;
    if (old == cmp) *p = v;
    return old;
}

// ===========================================================================
// 6. 内核启动
// ===========================================================================

// 【限制】逐 block 顺序执行；block 内每线程一个 std::thread。
//         因此本仿真只适合跑正确性，不能用来测性能。
template <class Kernel, class... Args>
inline void hip_mock_launch(Kernel kernel, dim3 grid, dim3 block,
                            size_t /*shmem*/, hipStream_t /*stream*/, Args... args) {
    const int nthreads = (int)(block.x * block.y * block.z);
    if (nthreads <= 0) return;
    const int nwarps = (nthreads + 31) / 32;

    for (unsigned bz = 0; bz < grid.z; ++bz)
    for (unsigned by = 0; by < grid.y; ++by)
    for (unsigned bx = 0; bx < grid.x; ++bx) {
        HipBarrier block_bar(nthreads);

        std::vector<std::unique_ptr<HipBarrier>> warp_bars;
        warp_bars.reserve(nwarps);
        for (int w = 0; w < nwarps; ++w) {
            const int cnt = (nthreads - w * 32) < 32 ? (nthreads - w * 32) : 32;
            warp_bars.emplace_back(new HipBarrier(cnt));
        }
        std::vector<HipWarpShared> warp_sh((size_t)nwarps);   // 值初始化 → 全 0

        std::vector<std::thread> ts;
        ts.reserve((size_t)nthreads);
        for (int t = 0; t < nthreads; ++t) {
            ts.emplace_back([&, t] {
                const int tx = t % (int)block.x;
                const int ty = (t / (int)block.x) % (int)block.y;
                const int tz = t / (int)(block.x * block.y);
                blockIdx  = dim3(bx, by, bz);
                threadIdx = dim3((unsigned)tx, (unsigned)ty, (unsigned)tz);
                blockDim  = block;
                gridDim   = grid;

                hip_tls_lane     = t % 32;
                hip_tls_block_bar = &block_bar;
                hip_tls_warp_bar  = warp_bars[t / 32].get();
                hip_tls_warp_sh   = &warp_sh[(size_t)(t / 32)];

                kernel(args...);
            });
        }
        for (auto& th : ts) th.join();
    }
}

#define hipLaunchKernelGGL(kernel, grid, block, shmem, stream, ...) \
    hip_mock_launch(kernel, grid, block, shmem, stream, ##__VA_ARGS__)

// ===========================================================================
// 7. 运行时 API
// ===========================================================================

template <class T>
inline hipError_t hipMalloc(T** ptr, size_t bytes) {
    *ptr = (T*)std::malloc(bytes ? bytes : 1);
    return *ptr ? hipSuccess : 1;
}
inline hipError_t hipFree(void* p) { std::free(p); return hipSuccess; }

inline hipError_t hipMemcpy(void* dst, const void* src, size_t bytes, hipMemcpyKind) {
    std::memcpy(dst, src, bytes);
    return hipSuccess;
}
inline hipError_t hipMemset(void* dst, int value, size_t bytes) {
    std::memset(dst, value, bytes);
    return hipSuccess;
}
inline hipError_t hipMemsetAsync(void* dst, int value, size_t bytes, hipStream_t) {
    std::memset(dst, value, bytes);
    return hipSuccess;
}
inline hipError_t hipDeviceSynchronize() { return hipSuccess; }

inline const char* hipGetErrorString(hipError_t e) {
    return e == hipSuccess ? "hipSuccess" : "hipMockError";
}

struct HipEventMock { std::chrono::steady_clock::time_point t; };

inline hipError_t hipEventCreate(hipEvent_t* e) {
    *e = new HipEventMock();
    return hipSuccess;
}
inline hipError_t hipEventDestroy(hipEvent_t e) {
    delete static_cast<HipEventMock*>(e);
    return hipSuccess;
}
// stream 带默认实参，与真实 HIP 一致：既有单参调用点，也有显式传 stream 的调用点。
inline hipError_t hipEventRecord(hipEvent_t e, hipStream_t = nullptr) {
    static_cast<HipEventMock*>(e)->t = std::chrono::steady_clock::now();
    return hipSuccess;
}
inline hipError_t hipEventSynchronize(hipEvent_t) { return hipSuccess; }
inline hipError_t hipEventElapsedTime(float* ms, hipEvent_t a, hipEvent_t b) {
    const auto d = static_cast<HipEventMock*>(b)->t - static_cast<HipEventMock*>(a)->t;
    *ms = std::chrono::duration<float, std::milli>(d).count();
    return hipSuccess;
}

// ===========================================================================
// 设备查询 —— 只为让 bench/probe_device.hip 能在本地过一遍语法。
//
// 【这个结构体是故意"缺字段"的】
//   它按 DTK 25.04 的实际字段集定义：没有 regsPerMultiprocessor，
//   也没有 sharedMemPerMultiprocessor（那个版本叫 maxSharedMemoryPerMultiProcessor）。
//   探针里那套 SFINAE 正是为这种缺字段的版本准备的 ——
//   本地能编过，就说明"字段不存在"那条分支是活的，这正是远程第一次编译失败的原因。
//
// 【数值一律是假的】
//   warpSize=32 是 x86 主机编出来的，不是 DCU 的 64。
//   本地跑探针看到的任何带宽数字都没有意义 —— 探针只在远程运行。
// ===========================================================================
struct hipDeviceProp_t {
    char   name[256];
    char   gcnArchName[256];
    int    warpSize;
    int    multiProcessorCount;
    int    maxThreadsPerBlock;
    int    maxThreadsPerMultiProcessor;
    size_t sharedMemPerBlock;
    size_t maxSharedMemoryPerMultiProcessor;
    int    l2CacheSize;
    size_t totalGlobalMem;
    int    clockRate;
    int    memoryClockRate;
    int    memoryBusWidth;
};

inline hipError_t hipGetDeviceCount(int* n) { *n = 1; return hipSuccess; }
inline hipError_t hipSetDevice(int) { return hipSuccess; }

inline hipError_t hipGetDeviceProperties(hipDeviceProp_t* p, int) {
    std::memset(p, 0, sizeof(*p));
    std::strcpy(p->name, "cpu-mock (非 DCU，数值无意义)");
    std::strcpy(p->gcnArchName, "mock");
    p->warpSize                    = 32;
    p->multiProcessorCount         = 1;
    p->maxThreadsPerBlock          = 1024;
    p->maxThreadsPerMultiProcessor = 1024;
    p->sharedMemPerBlock           = 49152;
    p->maxSharedMemoryPerMultiProcessor = 65536;
    p->l2CacheSize                 = 1024 * 1024;
    p->totalGlobalMem              = (size_t)4 << 30;
    p->clockRate                   = 1000000;
    p->memoryClockRate             = 1000000;
    p->memoryBusWidth              = 128;
    return hipSuccess;
}

#endif  // NS_SPMM_HIP_MOCK_HPP
