// probe_device.hip — 打印 DCU 关键硬件参数
//
// warpSize 决定后续所有按 32-lane 分组的设计是否需要重排；
// l2CacheSize 决定"B 是否常驻 L2"这一核心判断是否成立。

#include <hip/hip_runtime.h>
#include <cstdio>

int main() {
    int devs = 0;
    if (hipGetDeviceCount(&devs) != hipSuccess) { printf("hipGetDeviceCount 失败\n"); return 1; }
    printf("hipGetDeviceCount = %d\n", devs);

    for (int d = 0; d < devs; ++d) {
        hipDeviceProp_t p;
        if (hipGetDeviceProperties(&p, d) != hipSuccess) { printf("  dev %d: hipGetDeviceProperties 失败\n", d); continue; }
        printf("\n[dev %d] %s\n", d, p.name);
        printf("  warpSize                    = %d\n", p.warpSize);
        printf("  multiProcessorCount (CU 数) = %d\n", p.multiProcessorCount);
        printf("  maxThreadsPerBlock          = %d\n", p.maxThreadsPerBlock);
        printf("  maxThreadsPerMultiProcessor = %d\n", p.maxThreadsPerMultiProcessor);
        printf("  regsPerMultiprocessor       = %d\n", p.regsPerMultiprocessor);
        printf("  sharedMemPerBlock           = %zu B\n", (size_t)p.sharedMemPerBlock);
        printf("  sharedMemPerMultiprocessor  = %zu B\n", (size_t)p.sharedMemPerMultiprocessor);
        printf("  l2CacheSize                 = %d B (%.2f MB)\n", p.l2CacheSize, p.l2CacheSize / 1048576.0);
        printf("  totalGlobalMem              = %.2f GB\n", p.totalGlobalMem / 1073741824.0);
        printf("  clockRate                   = %d kHz (%.2f GHz)\n", p.clockRate, p.clockRate / 1e6);
        printf("  memoryClockRate             = %d kHz\n", p.memoryClockRate);
        printf("  memoryBusWidth              = %d bit\n", p.memoryBusWidth);
        // 常驻 wavefront 数 = CU 数 × 每 CU 最大 wavefront 数；后者由占用率决定，
        // 这里给出一个上界估计供网格规模设计参考
        if (p.warpSize > 0)
            printf("  >> 常驻 wave 上界估计        = %d\n", p.multiProcessorCount * (p.maxThreadsPerMultiProcessor / p.warpSize));
    }
    return 0;
}
