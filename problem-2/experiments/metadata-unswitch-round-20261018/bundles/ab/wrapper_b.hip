#include <hip/hip_runtime.h>
#include <cstddef>
#include <cstdint>
#define ns_spmm diag_spmm_b
#define ns_spmm_fused_mask diag_mask_b
#include "ns_spmm.h"
namespace diag_variant_b {
#include "source_b.hip"
}
#undef ns_spmm_fused_mask
#undef ns_spmm
