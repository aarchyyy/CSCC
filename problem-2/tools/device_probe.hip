#include <hip/hip_runtime.h>
#include <cstdio>
int main() {
    int count = 0;
    if (hipGetDeviceCount(&count) != hipSuccess || count == 0) return 1;
    for (int i = 0; i < count; ++i) {
        hipDeviceProp_t p{};
        if (hipGetDeviceProperties(&p, i) != hipSuccess) return 2;
        printf("device=%d name=%s arch=%s warpSize=%d CU=%d memory=%zu LDS=%zu maxThreads=%d clockKHz=%d memoryClockKHz=%d busBits=%d\n",
               i, p.name, p.gcnArchName, p.warpSize, p.multiProcessorCount,
               p.totalGlobalMem, p.sharedMemPerBlock, p.maxThreadsPerBlock,
               p.clockRate, p.memoryClockRate, p.memoryBusWidth);
        printf("maxGridSize=%d,%d,%d maxThreadsDim=%d,%d,%d\n",
               p.maxGridSize[0], p.maxGridSize[1], p.maxGridSize[2],
               p.maxThreadsDim[0], p.maxThreadsDim[1], p.maxThreadsDim[2]);
    }
    return 0;
}
