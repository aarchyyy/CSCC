#include <hip/hip_runtime.h>
#include <cstddef>
#include <cstdint>
#define ns_spmm diag_spmm_a
#define ns_spmm_fused_mask diag_mask_a
#include "ns_spmm.h"
namespace diag_variant_a {
#include "source_a.hip"
}
#undef ns_spmm_fused_mask
#undef ns_spmm
