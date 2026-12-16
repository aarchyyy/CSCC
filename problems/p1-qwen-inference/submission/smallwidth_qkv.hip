#include <hip/hip_runtime.h>
#include <hip/hip_fp16.h>
#include <math.h>
#include <stdint.h>

// Bit formulas verified against all 256 one-hot-derived entries on gfx936.
#define OUT_M(l,j) (((l)>>4)+4*(j))
#define OUT_N(l,j) ((l)&15)

typedef _Float16 H4 __attribute__((ext_vector_type(4)));
typedef float F4 __attribute__((ext_vector_type(4)));

// Meta: (macroN/16) | staggerU<<8 | strideShift<<16 | GSU<<24.
__device__ __forceinline__ int start_chunk_meta(int tile_n, int meta, int loops) {
    int stagger = (meta >> 8) & 255;
    int shift = (meta >> 16) & 15;
    int macro = (meta & 255) * 16;
    if (!stagger) return 0;
    while ((stagger << shift) > loops) stagger >>= 1;
    return stagger ? (((tile_n * 16 / macro) & (stagger - 1)) << shift) : 0;
}

__device__ __forceinline__ int start_chunk_const(int tile_n, int macro_n, int stagger, int shift, int loops) {
    if (!stagger) return 0;
    while ((stagger << shift) > loops) stagger >>= 1;
    return stagger ? (((tile_n * 16 / macro_n) & (stagger - 1)) << shift) : 0;
}

template<int K>
__device__ __forceinline__ void load_pair_m(
    const _Float16* __restrict__ x, const _Float16* __restrict__ w,
    int m, int m_tile, int tile_n, int k_offset, H4& a, H4& b)
{
    int lane = threadIdx.x & 63;
    int row = m_tile * 16 + (lane & 15);
    int col = tile_n * 16 + (lane & 15);
    int kk = k_offset + (lane >> 4) * 4;
    H4 ax = {0, 0, 0, 0};
    if (row < m) ax = *reinterpret_cast<const H4*>(x + row * K + kk);
    H4 bw = *reinterpret_cast<const H4*>(w + col * K + kk);
    a = bw;
    b = ax;
    return;
}

template<int K, int S>
__device__ __forceinline__ F4 part_dot_m(
    const _Float16* __restrict__ x, const _Float16* __restrict__ w,
    int m, int m_tile, int tile_n, int part, int meta)
{
    constexpr int loops = K / 32 / S;
    int begin = start_chunk_meta(tile_n, meta, loops);
    F4 acc = {0.0f, 0.0f, 0.0f, 0.0f};
    H4 a0, b0, a1, b1;
    int g0 = part + begin * S;
    load_pair_m<K>(x, w, m, m_tile, tile_n, g0 * 32, a0, b0);
    load_pair_m<K>(x, w, m, m_tile, tile_n, g0 * 32 + 16, a1, b1);
    for (int it = 0; it < loops; ++it) {
        H4 na0, nb0, na1, nb1;
        if (it + 1 < loops) {
            int gn = part + ((it + 1 + begin) % loops) * S;
            load_pair_m<K>(x, w, m, m_tile, tile_n, gn * 32, na0, nb0);
            load_pair_m<K>(x, w, m, m_tile, tile_n, gn * 32 + 16, na1, nb1);
        }
        acc = __builtin_amdgcn_mmac_f32_16x16x16f16(a0, b0, acc);
        acc = __builtin_amdgcn_mmac_f32_16x16x16f16(a1, b1, acc);
        if (it + 1 < loops) {
            a0 = na0; b0 = nb0; a1 = na1; b1 = nb1;
        }
    }
    return acc;
}

// ============================================================================
// PART A: SHORT PREFILL KERNELS (Batch = 1, M = 2..64, 0-ULP Bitwise Exact)
// ============================================================================

template<int SK>
__global__ __launch_bounds__(256) void unified_prefill_qkv_rope_kv2_slot_kernel(
    const _Float16* __restrict__ x,
    const _Float16* __restrict__ w,
    const _Float16* __restrict__ bias,
    const __half* __restrict__ cos_p,
    const __half* __restrict__ sin_p,
    const int64_t* __restrict__ slot_ptr,
    __half* __restrict__ out_q,
    __half* __restrict__ k_cache2_base,
    __half* __restrict__ v_cache2_base,
    int m, int max_cache_len, int qmeta, int kmeta, int vmeta)
{
    int m_tile = blockIdx.x;
    int blk = blockIdx.y; // 0..71
    int lane = threadIdx.x & 63;
    int wave = threadIdx.x >> 6; // 0..3

    const int64_t slot = slot_ptr ? slot_ptr[0] : 0;
    const int64_t slot_offset = slot * 2 * max_cache_len * 128;
    __half* k_cache2 = k_cache2_base + slot_offset;
    __half* v_cache2 = v_cache2_base + slot_offset;

    __shared__ float smem0[4 * 256];
    __shared__ float smem1[4 * 256];

    if (blk < 48) {
        int tile0 = (blk >> 2) * 8 + (blk & 3);
        int tile1 = tile0 + 4;
        if (wave < 2) {
            int my_tile = (wave == 0) ? tile0 : tile1;
            F4 acc = part_dot_m<1536, 1>(x, w, m, m_tile, my_tile, 0, qmeta);
            float* dst = (wave == 0) ? smem0 : smem1;
            #pragma unroll
            for (int j = 0; j < 4; ++j) dst[lane * 4 + j] = acc[j];
        }
        __syncthreads();
        if (wave == 0) {
            #pragma unroll
            for (int j = 0; j < 4; ++j) {
                int row = m_tile * 16 + OUT_M(lane, j);
                if (row < m) {
                    int col0 = tile0 * 16 + OUT_N(lane, j);
                    int col1 = tile1 * 16 + OUT_N(lane, j);
                    float av = smem0[lane * 4 + j];
                    float zv = smem1[lane * 4 + j];
                    if (bias) { av += (float)bias[col0]; zv += (float)bias[col1]; }
                    __half ah = __float2half_rn(av);
                    __half zh = __float2half_rn(zv);
                    int h12 = col0 >> 7;
                    int d = col0 & 127;
                    int idx = (h12 * m + row) * 128 + d;
                    __half lo1 = __float2half_rn(__half2float(ah) * __half2float(cos_p[row * 128 + d]));
                    __half lo2 = __float2half_rn(-__half2float(zh) * __half2float(sin_p[row * 128 + d]));
                    __half hi1 = __float2half_rn(__half2float(zh) * __half2float(cos_p[row * 128 + d + 64]));
                    __half hi2 = __float2half_rn(__half2float(ah) * __half2float(sin_p[row * 128 + d + 64]));
                    out_q[idx]      = __float2half_rn(__half2float(lo1) + __half2float(lo2));
                    out_q[idx + 64] = __float2half_rn(__half2float(hi1) + __half2float(hi2));
                }
            }
        }
    } else if (blk < 56) {
        int k_blk = blk - 48;
        int tile0 = (k_blk >> 2) * 8 + (k_blk & 3);
        int tile1 = tile0 + 4;
        const _Float16* wk = w + 1536 * 1536;
        if constexpr (SK == 1) {
            if (wave < 2) {
                int my_tile = (wave == 0) ? tile0 : tile1;
                F4 acc = part_dot_m<1536, 1>(x, wk, m, m_tile, my_tile, 0, kmeta);
                float* dst = (wave == 0) ? smem0 : smem1;
                #pragma unroll
                for (int j = 0; j < 4; ++j) dst[lane * 4 + j] = acc[j];
            }
            __syncthreads();
            if (wave == 0) {
                #pragma unroll
                for (int j = 0; j < 4; ++j) {
                    int row = m_tile * 16 + OUT_M(lane, j);
                    if (row < m) {
                        int col0 = tile0 * 16 + OUT_N(lane, j);
                        int col1 = tile1 * 16 + OUT_N(lane, j);
                        float av = smem0[lane * 4 + j];
                        float zv = smem1[lane * 4 + j];
                        if (bias) { av += (float)bias[1536 + col0]; zv += (float)bias[1536 + col1]; }
                        __half ah = __float2half_rn(av);
                        __half zh = __float2half_rn(zv);
                        int h2 = col0 >> 7;
                        int d = col0 & 127;
                        int64_t idx = ((int64_t)h2 * max_cache_len + row) * 128 + d;
                        __half lo1 = __float2half_rn(__half2float(ah) * __half2float(cos_p[row * 128 + d]));
                        __half lo2 = __float2half_rn(-__half2float(zh) * __half2float(sin_p[row * 128 + d]));
                        __half hi1 = __float2half_rn(__half2float(zh) * __half2float(cos_p[row * 128 + d + 64]));
                        __half hi2 = __float2half_rn(__half2float(ah) * __half2float(sin_p[row * 128 + d + 64]));
                        k_cache2[idx]      = __float2half_rn(__half2float(lo1) + __half2float(lo2));
                        k_cache2[idx + 64] = __float2half_rn(__half2float(hi1) + __half2float(hi2));
                    }
                }
            }
        } else {
            F4 a0 = part_dot_m<1536, 4>(x, wk, m, m_tile, tile0, wave, kmeta);
            F4 a1 = part_dot_m<1536, 4>(x, wk, m, m_tile, tile1, wave, kmeta);
            #pragma unroll
            for (int j = 0; j < 4; ++j) {
                smem0[wave * 256 + lane * 4 + j] = a0[j];
                smem1[wave * 256 + lane * 4 + j] = a1[j];
            }
            __syncthreads();
            if (wave == 0) {
                #pragma unroll
                for (int j = 0; j < 4; ++j) {
                    int row = m_tile * 16 + OUT_M(lane, j);
                    if (row < m) {
                        int col0 = tile0 * 16 + OUT_N(lane, j);
                        int col1 = tile1 * 16 + OUT_N(lane, j);
                        float av = smem0[lane*4+j] + smem0[256+lane*4+j] + smem0[512+lane*4+j] + smem0[768+lane*4+j];
                        float zv = smem1[lane*4+j] + smem1[256+lane*4+j] + smem1[512+lane*4+j] + smem1[768+lane*4+j];
                        if (bias) { av += (float)bias[1536 + col0]; zv += (float)bias[1536 + col1]; }
                        __half ah = __float2half_rn(av);
                        __half zh = __float2half_rn(zv);
                        int h2 = col0 >> 7;
                        int d = col0 & 127;
                        int64_t idx = ((int64_t)h2 * max_cache_len + row) * 128 + d;
                        __half lo1 = __float2half_rn(__half2float(ah) * __half2float(cos_p[row * 128 + d]));
                        __half lo2 = __float2half_rn(-__half2float(zh) * __half2float(sin_p[row * 128 + d]));
                        __half hi1 = __float2half_rn(__half2float(zh) * __half2float(cos_p[row * 128 + d + 64]));
                        __half hi2 = __float2half_rn(__half2float(ah) * __half2float(sin_p[row * 128 + d + 64]));
                        k_cache2[idx]      = __float2half_rn(__half2float(lo1) + __half2float(lo2));
                        k_cache2[idx + 64] = __float2half_rn(__half2float(hi1) + __half2float(hi2));
                    }
                }
            }
        }
    } else {
        int tile = blk - 56;
        const _Float16* wv = w + 1792 * 1536;
        if constexpr (SK == 1) {
            if (wave == 0) {
                F4 acc = part_dot_m<1536, 1>(x, wv, m, m_tile, tile, 0, vmeta);
                #pragma unroll
                for (int j = 0; j < 4; ++j) {
                    int row = m_tile * 16 + OUT_M(lane, j);
                    if (row < m) {
                        int col = tile * 16 + OUT_N(lane, j);
                        float av = acc[j];
                        if (bias) av += (float)bias[1792 + col];
                        int h2 = col >> 7;
                        int d = col & 127;
                        v_cache2[((int64_t)h2 * max_cache_len + row) * 128 + d] = __float2half_rn(av);
                    }
                }
            }
        } else {
            F4 acc = part_dot_m<1536, 4>(x, wv, m, m_tile, tile, wave, vmeta);
            #pragma unroll
            for (int j = 0; j < 4; ++j) smem0[wave * 256 + lane * 4 + j] = acc[j];
            __syncthreads();
            if (wave == 0) {
                #pragma unroll
                for (int j = 0; j < 4; ++j) {
                    int row = m_tile * 16 + OUT_M(lane, j);
                    if (row < m) {
                        int col = tile * 16 + OUT_N(lane, j);
                        float av = smem0[lane*4+j] + smem0[256+lane*4+j] + smem0[512+lane*4+j] + smem0[768+lane*4+j];
                        if (bias) av += (float)bias[1792 + col];
                        int h2 = col >> 7;
                        int d = col & 127;
                        v_cache2[((int64_t)h2 * max_cache_len + row) * 128 + d] = __float2half_rn(av);
                    }
                }
            }
        }
    }
    return;
}

__global__ __launch_bounds__(256) void sdpa_causal_gqa2_prefill_slot_kernel(
    const __half* __restrict__ q,
    const __half* __restrict__ k_cache2_base,
    const __half* __restrict__ v_cache2_base,
    const int64_t* __restrict__ slot_ptr,
    __half* __restrict__ out,
    int m, int max_cache_len)
{
    const int h12 = blockIdx.x;   // 0..11
    const int h2 = h12 / 6;       // 0..1
    const int q_tile = blockIdx.y;
    const int tid = threadIdx.x;
    const int lane = tid & 63;
    const int wave = tid >> 6;    // 0..3

    constexpr float sqrt_scale = 0.29730177875068026f;
    const int64_t slot = slot_ptr ? slot_ptr[0] : 0;
    const int64_t slot_offset = slot * 2 * max_cache_len * 128;

    __shared__ _Float16 qs_lds[16][128];
    __shared__ __half scores_lds[16][64];
    __shared__ _Float16 probs_lds[16][64];

    const __half* q_head = q + (int64_t)h12 * m * 128;
    const __half* k_head = k_cache2_base + slot_offset + (int64_t)h2 * max_cache_len * 128;
    const __half* v_head = v_cache2_base + slot_offset + (int64_t)h2 * max_cache_len * 128;

    for (int idx = tid; idx < 16 * 128; idx += 256) {
        int r = idx >> 7;
        int d = idx & 127;
        int q_row = q_tile * 16 + r;
        if (q_row < m) {
            qs_lds[r][d] = (_Float16)__float2half_rn(__half2float(q_head[q_row * 128 + d]) * sqrt_scale);
        } else {
            qs_lds[r][d] = (_Float16)0;
        }
    }
    for (int idx = tid; idx < 16 * 64; idx += 256) {
        probs_lds[0][idx] = (_Float16)0;
    }
    __syncthreads();

    int num_s_tiles = q_tile + 1;
    for (int s_tile = wave; s_tile < num_s_tiles; s_tile += 4) {
        F4 acc = {0.0f, 0.0f, 0.0f, 0.0f};
        int s_col = s_tile * 16 + (lane & 15);
        int r_local = lane & 15;
        int k_grp = (lane >> 4) * 4;
        #pragma unroll
        for (int k_step = 0; k_step < 128; k_step += 16) {
            H4 b_q = *reinterpret_cast<const H4*>(&qs_lds[r_local][k_step + k_grp]);
            H4 a_k = {0, 0, 0, 0};
            if (s_col < m) {
                const __half* kp = k_head + s_col * 128 + k_step + k_grp;
                #pragma unroll
                for (int u = 0; u < 4; ++u) {
                    a_k[u] = (_Float16)__float2half_rn(__half2float(kp[u]) * sqrt_scale);
                }
            }
            acc = __builtin_amdgcn_mmac_f32_16x16x16f16(a_k, b_q, acc);
        }
        #pragma unroll
        for (int j = 0; j < 4; ++j) {
            int r = OUT_M(lane, j);
            int c = s_tile * 16 + OUT_N(lane, j);
            if (c < m) {
                scores_lds[r][c] = __float2half_rn(acc[j]);
            }
        }
    }
    __syncthreads();

    for (int r = wave; r < 16; r += 4) {
        int q_row = q_tile * 16 + r;
        if (q_row < m) {
            float val = (lane <= q_row) ? __half2float(scores_lds[r][lane]) : -INFINITY;
            float max_val = val;
            #pragma unroll
            for (int offset = 32; offset > 0; offset >>= 1) {
                float other = __shfl_xor(max_val, offset, 64);
                if (other > max_val) max_val = other;
            }
            float e = (lane <= q_row) ? expf(val - max_val) : 0.0f;
            float sum_val = e;
            #pragma unroll
            for (int offset = 32; offset > 0; offset >>= 1) {
                sum_val += __shfl_xor(sum_val, offset, 64);
            }
            if (lane < m) {
                probs_lds[r][lane] = (lane <= q_row) ? (_Float16)__float2half_rn(e / sum_val) : (_Float16)0;
            }
        }
    }
    __syncthreads();

    for (int d_tile = wave; d_tile < 8; d_tile += 4) {
        F4 acc = {0.0f, 0.0f, 0.0f, 0.0f};
        int d_col = d_tile * 16 + (lane & 15);
        int p_row = lane & 15;
        int s_grp = (lane >> 4) * 4;
        for (int s_step = 0; s_step < m; s_step += 16) {
            H4 b_p = *reinterpret_cast<const H4*>(&probs_lds[p_row][s_step + s_grp]);
            H4 a_v = {0, 0, 0, 0};
            #pragma unroll
            for (int u = 0; u < 4; ++u) {
                int s_idx = s_step + s_grp + u;
                if (s_idx < m) {
                    a_v[u] = (_Float16)v_head[s_idx * 128 + d_col];
                }
            }
            acc = __builtin_amdgcn_mmac_f32_16x16x16f16(a_v, b_p, acc);
        }
        #pragma unroll
        for (int j = 0; j < 4; ++j) {
            int r = OUT_M(lane, j);
            int q_row = q_tile * 16 + r;
            int d = d_tile * 16 + OUT_N(lane, j);
            if (q_row < m) {
                out[q_row * 1536 + h12 * 128 + d] = __float2half_rn(acc[j]);
            }
        }
    }
    return;
}

template<int K, int S>
__global__ __launch_bounds__(S * 64) void fast_proj_96wg_kernel(
    const _Float16* __restrict__ x, const _Float16* __restrict__ w, __half* __restrict__ y, int m, int meta)
{
    int m_tile = blockIdx.x;
    int tile_n = blockIdx.y; // 0..95
    int lane = threadIdx.x & 63;
    int part = threadIdx.x >> 6;
    F4 acc = part_dot_m<K, S>(x, w, m, m_tile, tile_n, part, meta);
    if constexpr (S > 1) {
        __shared__ float smem[S * 256];
        #pragma unroll
        for (int j = 0; j < 4; ++j) smem[part * 256 + lane * 4 + j] = acc[j];
        __syncthreads();
        if (part == 0) {
            #pragma unroll
            for (int j = 0; j < 4; ++j) {
                float s = smem[lane * 4 + j];
                #pragma unroll
                for (int p = 1; p < S; ++p) s += smem[p * 256 + lane * 4 + j];
                acc[j] = s;
            }
        }
    }
    if (part == 0) {
        #pragma unroll
        for (int j = 0; j < 4; ++j) {
            int row = m_tile * 16 + OUT_M(lane, j);
            int col = tile_n * 16 + OUT_N(lane, j);
            if (row < m) y[row * 1536 + col] = __float2half_rn(acc[j]);
        }
    }
    return;
}

__global__ __launch_bounds__(128) void parallel_gate_up_silu_kernel(
    const _Float16* __restrict__ x, const _Float16* __restrict__ w, __half* __restrict__ y, int m, int meta)
{
    int m_tile = blockIdx.x;
    int tile_n = blockIdx.y; // 0..559
    int lane = threadIdx.x & 63;
    int wave = threadIdx.x >> 6; // 0 = gate, 1 = up
    const _Float16* w_ptr = (wave == 0) ? w : (w + 8960 * 1536);
    F4 acc = part_dot_m<1536, 1>(x, w_ptr, m, m_tile, tile_n, 0, meta);
    __shared__ float sg[256], su[256];
    float* dst = (wave == 0) ? sg : su;
    #pragma unroll
    for (int j = 0; j < 4; ++j) dst[lane * 4 + j] = acc[j];
    __syncthreads();
    if (wave == 0) {
        #pragma unroll
        for (int j = 0; j < 4; ++j) {
            int row = m_tile * 16 + OUT_M(lane, j);
            int col = tile_n * 16 + OUT_N(lane, j);
            if (row < m) {
                __half gh = __float2half_rn(sg[lane * 4 + j]);
                __half uh = __float2half_rn(su[lane * 4 + j]);
                float gf = __half2float(gh);
                __half sh = __float2half_rn(gf / (1.0f + expf(-gf)));
                y[row * 8960 + col] = __float2half_rn(__half2float(sh) * __half2float(uh));
            }
        }
    }
    return;
}

// ============================================================================
// PART B: POSITION-INDEPENDENT SINGLE & BATCHED DECODE KERNELS (B = 1..16)
//         0-ULP Bitwise Exact to M=1 Single-Request Decode!
// ============================================================================

__global__ __launch_bounds__(256) void fused_qkv_rope_kv2_m1batch_slot_kernel(
    const _Float16* __restrict__ x,        // [B, 1536]
    const _Float16* __restrict__ w,        // [2048, 1536]
    const _Float16* __restrict__ bias,     // [2048]
    const __half* __restrict__ cos_b,      // [B, 128] (already gathered for positions[b]!)
    const __half* __restrict__ sin_b,      // [B, 128]
    const int64_t* __restrict__ positions, // [B]
    const int64_t* __restrict__ slots,     // [B] -> KV slot index 0..max_slots-1
    __half* __restrict__ out_q,            // [B, 12, 128]
    __half* __restrict__ k_cache2,         // [max_slots, 2, max_cache_len, 128]
    __half* __restrict__ v_cache2,         // [max_slots, 2, max_cache_len, 128]
    int m, int max_cache_len)
{
    int lane = threadIdx.x & 63;
    int part = threadIdx.x >> 6; // 0..3 (GSU=4)
    int blk = blockIdx.y;        // 0..71
    constexpr int K = 1536;
    constexpr int DEPTH_U = 16;
    constexpr int S = 4;
    constexpr int loops = K / DEPTH_U / S; // 24

    bool is_v = (blk >= 56);
    bool is_k = (blk >= 48 && blk < 56);
    int col_offset = is_v ? 1792 : (is_k ? 1536 : 0);
    int local_blk = is_v ? (blk - 56) : (is_k ? (blk - 48) : blk);
    int tile0 = is_v ? local_blk : ((local_blk >> 2) * 8 + (local_blk & 3));
    int tile1 = tile0 + 4;

    const _Float16* w_base = w + col_offset * K;
    F4 acc0 = {0.0f, 0.0f, 0.0f, 0.0f};
    F4 acc1 = {0.0f, 0.0f, 0.0f, 0.0f};

    int row_load = blockIdx.x * 16 + (lane & 15);
    int c0 = tile0 * 16 + (lane & 15);
    int c1 = tile1 * 16 + (lane & 15);

    H4 ax_cur = {0, 0, 0, 0}, bw0_cur, bw1_cur = {0, 0, 0, 0};
    {
        int kk0 = part * DEPTH_U + (lane >> 4) * 4;
        if (row_load < m) ax_cur = *reinterpret_cast<const H4*>(x + row_load * K + kk0);
        bw0_cur = *reinterpret_cast<const H4*>(w_base + c0 * K + kk0);
        if (!is_v) bw1_cur = *reinterpret_cast<const H4*>(w_base + c1 * K + kk0);
    }

    for (int it = 0; it < loops; ++it) {
        H4 ax_nxt = {0, 0, 0, 0}, bw0_nxt, bw1_nxt = {0, 0, 0, 0};
        if (it + 1 < loops) {
            int kkn = (part + (it + 1) * S) * DEPTH_U + (lane >> 4) * 4;
            if (row_load < m) ax_nxt = *reinterpret_cast<const H4*>(x + row_load * K + kkn);
            bw0_nxt = *reinterpret_cast<const H4*>(w_base + c0 * K + kkn);
            if (!is_v) bw1_nxt = *reinterpret_cast<const H4*>(w_base + c1 * K + kkn);
        }
        acc0 = __builtin_amdgcn_mmac_f32_16x16x16f16(bw0_cur, ax_cur, acc0);
        if (!is_v) {
            acc1 = __builtin_amdgcn_mmac_f32_16x16x16f16(bw1_cur, ax_cur, acc1);
        }
        if (it + 1 < loops) {
            ax_cur = ax_nxt; bw0_cur = bw0_nxt; bw1_cur = bw1_nxt;
        }
    }

    __shared__ float smem0[4 * 256];
    __shared__ float smem1[4 * 256];
    #pragma unroll
    for (int j = 0; j < 4; ++j) {
        smem0[part * 256 + lane * 4 + j] = acc0[j];
        if (!is_v) smem1[part * 256 + lane * 4 + j] = acc1[j];
    }
    __syncthreads();

    if (part == 0) {
        #pragma unroll
        for (int j = 0; j < 4; ++j) {
            int row = blockIdx.x * 16 + OUT_M(lane, j);
            if (row < m) {
                float s0 = smem0[lane * 4 + j] + smem0[256 + lane * 4 + j] + smem0[512 + lane * 4 + j] + smem0[768 + lane * 4 + j];
                int col0 = tile0 * 16 + OUT_N(lane, j);
                if (bias) s0 += (float)bias[col_offset + col0];
                __half h0 = __float2half_rn(s0);

                const int64_t pos = positions[row];
                const int64_t slot = slots ? slots[row] : row;
                if (is_v) {
                    int h2 = col0 >> 7;
                    int d = col0 & 127;
                    v_cache2[((slot * 2 + h2) * max_cache_len + pos) * 128 + d] = h0;
                } else {
                    float s1 = smem1[lane * 4 + j] + smem1[256 + lane * 4 + j] + smem1[512 + lane * 4 + j] + smem1[768 + lane * 4 + j];
                    int col1 = tile1 * 16 + OUT_N(lane, j);
                    if (bias) s1 += (float)bias[col_offset + col1];
                    __half h1 = __float2half_rn(s1);

                    int h_idx = col0 >> 7;
                    int d = col0 & 127;
                    const __half* cs_row = cos_b + row * 128;
                    const __half* sn_row = sin_b + row * 128;
                    float f0 = __half2float(h0);
                    float f1 = __half2float(h1);
                    __half lo1 = __float2half_rn(f0 * __half2float(cs_row[d]));
                    __half lo2 = __float2half_rn(-f1 * __half2float(sn_row[d]));
                    __half hi1 = __float2half_rn(f1 * __half2float(cs_row[d + 64]));
                    __half hi2 = __float2half_rn(f0 * __half2float(sn_row[d + 64]));
                    __half rot0 = __float2half_rn(__half2float(lo1) + __half2float(lo2));
                    __half rot1 = __float2half_rn(__half2float(hi1) + __half2float(hi2));
                    if (is_k) {
                        int64_t base = ((slot * 2 + h_idx) * max_cache_len + pos) * 128 + d;
                        k_cache2[base]      = rot0;
                        k_cache2[base + 64] = rot1;
                    } else {
                        int64_t base = (row * 12 + h_idx) * 128 + d;
                        out_q[base]      = rot0;
                        out_q[base + 64] = rot1;
                    }
                }
            }
        }
    }
    return;
}

// Position-independent Ragged 12-Head 512-Thread Decode Attention (supports up to MAX_S = 1024):
// - Launches dim3(12, bsz), dim3(512) -> 6x more CUs active than 2-head grid (120 blocks on 80 CUs at B=10)
// - Vectorized H4 K loads + 2-stage software-prefetched PV loop + 0-ULP wave64 butterfly softmax
__global__ __launch_bounds__(512, 2) void sdpa_decode_h12_512t_prefetch_kernel(
    const __half* __restrict__ q,          // [B, 12, 128]
    const __half* __restrict__ k_cache2,   // [max_slots, 2, max_cache_len, 128]
    const __half* __restrict__ v_cache2,   // [max_slots, 2, max_cache_len, 128]
    const int64_t* __restrict__ positions, // [B] -> S = positions[b] + 1
    const int64_t* __restrict__ slots,     // [B] -> slot = slots[b]
    __half* __restrict__ out,              // [B, 1536]
    int max_cache_len)
{
    constexpr int MAX_S_STRIDE = 1032;
    constexpr float sqrt_scale = 0.29730177875068026f;

    const int h_q = blockIdx.x;        // 0..11
    const int h_kv = h_q / 6;          // 0 or 1
    const int b = blockIdx.y;          // 0..B-1
    const int tid = threadIdx.x;       // 0..511
    const int lane = tid & 63;
    const int wave = tid >> 6;         // 0..7

    const int S = static_cast<int>(positions[b]) + 1;
    const int64_t slot = slots ? slots[b] : b;
    const int num_s_tiles = (S + 15) >> 4;
    const int padded_S = num_s_tiles << 4;

    __shared__ _Float16 qs_row[128];
    __shared__ _Float16 sp_row[MAX_S_STRIDE];

    if (tid < 128) {
        float qv = __half2float(q[(b * 12 + h_q) * 128 + tid]);
        qs_row[tid] = (_Float16)__float2half_rn(qv * sqrt_scale);
    }
    if (tid < 16) {
        int tail_c = S + tid;
        if (tail_c < padded_S) {
            sp_row[tail_c] = (_Float16)0;
        }
    }
    __syncthreads();

    const int q_row = lane & 15;
    const int k_grp = (lane >> 4) * 4;
    H4 b_q_reg[8];
    #pragma unroll
    for (int ks = 0; ks < 8; ++ks) {
        if (q_row == 0) {
            b_q_reg[ks] = *reinterpret_cast<const H4*>(&qs_row[ks * 16 + k_grp]);
        } else {
            b_q_reg[ks] = {0, 0, 0, 0};
        }
    }

    const _Float16* k_base = reinterpret_cast<const _Float16*>(k_cache2 + ((slot * 2 + h_kv) * max_cache_len) * 128);
    for (int s_tile = wave; s_tile < num_s_tiles; s_tile += 8) {
        F4 acc = {0.0f, 0.0f, 0.0f, 0.0f};
        int s_col = s_tile * 16 + (lane & 15);
        if (s_col < S) {
            const _Float16* kp_row = k_base + (int64_t)s_col * 128 + k_grp;
            H4 rk0 = *reinterpret_cast<const H4*>(kp_row + 0 * 16);
            H4 rk1 = *reinterpret_cast<const H4*>(kp_row + 1 * 16);
            H4 rk2 = *reinterpret_cast<const H4*>(kp_row + 2 * 16);
            H4 rk3 = *reinterpret_cast<const H4*>(kp_row + 3 * 16);
            H4 rk4 = *reinterpret_cast<const H4*>(kp_row + 4 * 16);
            H4 rk5 = *reinterpret_cast<const H4*>(kp_row + 5 * 16);
            H4 rk6 = *reinterpret_cast<const H4*>(kp_row + 6 * 16);
            H4 rk7 = *reinterpret_cast<const H4*>(kp_row + 7 * 16);
            H4 rks[8] = {rk0, rk1, rk2, rk3, rk4, rk5, rk6, rk7};
            #pragma unroll
            for (int ks = 0; ks < 8; ++ks) {
                H4 a_k;
                #pragma unroll
                for (int u = 0; u < 4; ++u) {
                    a_k[u] = (_Float16)__float2half_rn((float)rks[ks][u] * sqrt_scale);
                }
                acc = __builtin_amdgcn_mmac_f32_16x16x16f16(a_k, b_q_reg[ks], acc);
            }
        }
        if (lane < 16) {
            int c = s_tile * 16 + lane;
            if (c < S) {
                sp_row[c] = (_Float16)__float2half_rn(acc[0]);
            }
        }
    }
    __syncthreads();

    if (wave == 0) {
        float lmax = -INFINITY;
        for (int c = lane; c < S; c += 64) {
            float v = (float)sp_row[c];
            if (v > lmax) lmax = v;
        }
        #pragma unroll
        for (int offset = 32; offset > 0; offset >>= 1) {
            float other = __shfl_xor(lmax, offset, 64);
            if (other > lmax) lmax = other;
        }
        float lsum = 0.0f;
        for (int c = lane; c < S; c += 64) {
            lsum += expf((float)sp_row[c] - lmax);
        }
        #pragma unroll
        for (int offset = 32; offset > 0; offset >>= 1) {
            lsum += __shfl_xor(lsum, offset, 64);
        }
        for (int c = lane; c < S; c += 64) {
            float e = expf((float)sp_row[c] - lmax);
            sp_row[c] = (_Float16)__float2half_rn(e / lsum);
        }
    }
    __syncthreads();

    const _Float16* v_base = reinterpret_cast<const _Float16*>(v_cache2 + ((slot * 2 + h_kv) * max_cache_len) * 128);
    const int d_col = wave * 16 + (lane & 15);
    const int p_row = lane & 15;
    const int s_grp = (lane >> 4) * 4;
    F4 acc_v = {0.0f, 0.0f, 0.0f, 0.0f};

    H4 cur_av = {0, 0, 0, 0}, cur_bp = {0, 0, 0, 0};
    if (S > 0) {
        if (p_row == 0) cur_bp = *reinterpret_cast<const H4*>(&sp_row[s_grp]);
        int sb = s_grp;
        if (sb + 3 < S) {
            cur_av[0] = v_base[(int64_t)(sb + 0) * 128 + d_col];
            cur_av[1] = v_base[(int64_t)(sb + 1) * 128 + d_col];
            cur_av[2] = v_base[(int64_t)(sb + 2) * 128 + d_col];
            cur_av[3] = v_base[(int64_t)(sb + 3) * 128 + d_col];
        } else {
            #pragma unroll
            for (int u = 0; u < 4; ++u) {
                if (sb + u < S) cur_av[u] = v_base[(int64_t)(sb + u) * 128 + d_col];
            }
        }
    }
    for (int s_step = 0; s_step < S; s_step += 16) {
        H4 nxt_av = {0, 0, 0, 0}, nxt_bp = {0, 0, 0, 0};
        if (s_step + 16 < S) {
            int nsb = s_step + 16 + s_grp;
            if (p_row == 0) nxt_bp = *reinterpret_cast<const H4*>(&sp_row[nsb]);
            if (nsb + 3 < S) {
                nxt_av[0] = v_base[(int64_t)(nsb + 0) * 128 + d_col];
                nxt_av[1] = v_base[(int64_t)(nsb + 1) * 128 + d_col];
                nxt_av[2] = v_base[(int64_t)(nsb + 2) * 128 + d_col];
                nxt_av[3] = v_base[(int64_t)(nsb + 3) * 128 + d_col];
            } else {
                #pragma unroll
                for (int u = 0; u < 4; ++u) {
                    if (nsb + u < S) nxt_av[u] = v_base[(int64_t)(nsb + u) * 128 + d_col];
                }
            }
        }
        acc_v = __builtin_amdgcn_mmac_f32_16x16x16f16(cur_av, cur_bp, acc_v);
        cur_av = nxt_av;
        cur_bp = nxt_bp;
    }
    if (lane < 16) {
        out[b * 1536 + h_q * 128 + d_col] = __float2half_rn(acc_v[0]);
    }
    return;
}

template<int K, int N_COLS, int DEPTH_U, int S, int MACRO_N, int STAGGER, int SHIFT>
__global__ __launch_bounds__(S * 64) void mmac_m1_fast_kernel(
    const _Float16* __restrict__ x,
    const _Float16* __restrict__ w,
    __half* __restrict__ y,
    int m)
{
    int m_tile = blockIdx.x;
    int tile_n = blockIdx.y;
    int lane = threadIdx.x & 63;
    int part = threadIdx.x >> 6;
    constexpr int loops = K / DEPTH_U / S;
    int begin = start_chunk_const(tile_n, MACRO_N, STAGGER, SHIFT, loops);
    F4 acc = {0.0f, 0.0f, 0.0f, 0.0f};

    H4 a0, b0, a1, b1;
    {
        int g0 = part + begin * S;
        load_pair_m<K>(x, w, m, m_tile, tile_n, g0 * DEPTH_U, a0, b0);
        if constexpr (DEPTH_U == 32) {
            load_pair_m<K>(x, w, m, m_tile, tile_n, g0 * DEPTH_U + 16, a1, b1);
        }
    }
    for (int it = 0; it < loops; ++it) {
        H4 na0, nb0, na1, nb1;
        if (it + 1 < loops) {
            int gn = part + ((it + 1 + begin) % loops) * S;
            load_pair_m<K>(x, w, m, m_tile, tile_n, gn * DEPTH_U, na0, nb0);
            if constexpr (DEPTH_U == 32) {
                load_pair_m<K>(x, w, m, m_tile, tile_n, gn * DEPTH_U + 16, na1, nb1);
            }
        }
        acc = __builtin_amdgcn_mmac_f32_16x16x16f16(a0, b0, acc);
        if constexpr (DEPTH_U == 32) {
            acc = __builtin_amdgcn_mmac_f32_16x16x16f16(a1, b1, acc);
        }
        if (it + 1 < loops) {
            a0 = na0; b0 = nb0;
            if constexpr (DEPTH_U == 32) { a1 = na1; b1 = nb1; }
        }
    }
    if constexpr (S > 1) {
        __shared__ float smem[S * 256];
        #pragma unroll
        for (int j = 0; j < 4; ++j) smem[part * 256 + lane * 4 + j] = acc[j];
        __syncthreads();
        if (part == 0) {
            #pragma unroll
            for (int j = 0; j < 4; ++j) {
                float sum = smem[lane * 4 + j];
                #pragma unroll
                for (int p = 1; p < S; ++p) sum += smem[p * 256 + lane * 4 + j];
                acc[j] = sum;
            }
        }
    }
    if (part == 0) {
        #pragma unroll
        for (int j = 0; j < 4; ++j) {
            int row = m_tile * 16 + OUT_M(lane, j);
            int col = tile_n * 16 + OUT_N(lane, j);
            if (row < m && col < N_COLS) {
                y[row * N_COLS + col] = __float2half_rn(acc[j]);
            }
        }
    }
    return;
}

// ============================================================================
// Full-80-CU 0-ULP Split-K Down_proj (GSU=8) + DPP/Nontemporal GateUpSiLU (B=1..16)
// ============================================================================

__device__ __forceinline__ float dpp_shl_f32(float x, int dpp_ctrl) {
    int xi = __float_as_int(x);
    int yi;
    if (dpp_ctrl == 8)      yi = __builtin_amdgcn_mov_dpp(xi, 0x108, 0xf, 0xf, false);
    else if (dpp_ctrl == 4) yi = __builtin_amdgcn_mov_dpp(xi, 0x104, 0xf, 0xf, false);
    else if (dpp_ctrl == 2) yi = __builtin_amdgcn_mov_dpp(xi, 0x102, 0xf, 0xf, false);
    else                    yi = __builtin_amdgcn_mov_dpp(xi, 0x101, 0xf, 0xf, false);
    return __int_as_float(yi);
}

__device__ __forceinline__ float wave64_sum_down_dpp(float v) {
    v += __shfl_xor(v, 32, 64);
    v += __int_as_float(__builtin_amdgcn_ds_swizzle(__float_as_int(v), 0x401f));
    v += dpp_shl_f32(v, 8);
    v += dpp_shl_f32(v, 4);
    v += dpp_shl_f32(v, 2);
    v += dpp_shl_f32(v, 1);
    return v;
}

// ============================================================================
// PART C: 0-ULP COALESCED-LDS MATRIX-CORE KERNELS (DECODE B=1..16 & PREFILL M=2..64)
//         - Zero VGPR spill (ScratchSize = 0 across all kernels)
//         - 100% 0-ULP Bitwise Exact to Official PyTorch F.linear
// ============================================================================

// 1. Single-Wave 8KB-LDS Gate+Up+SiLU*Up (560x128: 7.000 blocks/CU, 0 tail wave, B=1..4 Decode)
__global__ __launch_bounds__(128, 4) void gu_mmac_sw_only_k128_lb4_kernel(
    const _Float16* __restrict__ x,
    const _Float16* __restrict__ w_gu,
    __half* __restrict__ out,
    int m, int meta)
{
    constexpr int K = 1536;
    constexpr int INTER = 8960;
    constexpr int loops = 48;

    const int tile_n = blockIdx.x;
    const int m_tile = blockIdx.y;
    const int tid = threadIdx.x;
    const int wave = tid >> 6;
    const int lane = tid & 63;

    const int begin = start_chunk_meta(tile_n, meta, loops);

    __shared__ H4 s_w[32][32]; // 8,192 B -> 7 blocks/CU * 8,192 B = 57,344 B <= 64 KB!

    const int load_r = tid >> 2;
    const int load_k8 = (tid & 3) * 2;
    const int64_t w_row = (load_r < 16)
        ? (int64_t)(tile_n * 16 + load_r)
        : (int64_t)(INTER + tile_n * 16 + (load_r - 16));
    const _Float16* w_row_base = w_gu + w_row * K;

    const int mmac_r = wave * 16 + (lane & 15);
    const int row_x = m_tile * 16 + (lane & 15);
    const int mmac_k = lane >> 4;
    const int k_sub = mmac_k * 4;
    const _Float16* x_row_ptr = (row_x < m) ? (x + (int64_t)row_x * K + k_sub) : nullptr;

    F4 acc = {0.0f, 0.0f, 0.0f, 0.0f};

    for (int outer = 0; outer < 12; ++outer) {
        int c0 = ((outer * 4 + 0 + begin) % loops) * 32;
        int c1 = ((outer * 4 + 1 + begin) % loops) * 32;
        int c2 = ((outer * 4 + 2 + begin) % loops) * 32;
        int c3 = ((outer * 4 + 3 + begin) % loops) * 32;

        const H4* wp0 = reinterpret_cast<const H4*>(w_row_base + c0) + load_k8;
        const H4* wp1 = reinterpret_cast<const H4*>(w_row_base + c1) + load_k8;
        const H4* wp2 = reinterpret_cast<const H4*>(w_row_base + c2) + load_k8;
        const H4* wp3 = reinterpret_cast<const H4*>(w_row_base + c3) + load_k8;

        H4 w00 = __builtin_nontemporal_load(wp0 + 0), w01 = __builtin_nontemporal_load(wp0 + 1);
        H4 w10 = __builtin_nontemporal_load(wp1 + 0), w11 = __builtin_nontemporal_load(wp1 + 1);
        H4 w20 = __builtin_nontemporal_load(wp2 + 0), w21 = __builtin_nontemporal_load(wp2 + 1);
        H4 w30 = __builtin_nontemporal_load(wp3 + 0), w31 = __builtin_nontemporal_load(wp3 + 1);

        __syncthreads();
        int sw_mask = load_r & 7;
        s_w[load_r][0  + ((load_k8 + 0) ^ sw_mask)] = w00; s_w[load_r][0  + ((load_k8 + 1) ^ sw_mask)] = w01;
        s_w[load_r][8  + ((load_k8 + 0) ^ sw_mask)] = w10; s_w[load_r][8  + ((load_k8 + 1) ^ sw_mask)] = w11;
        s_w[load_r][16 + ((load_k8 + 0) ^ sw_mask)] = w20; s_w[load_r][16 + ((load_k8 + 1) ^ sw_mask)] = w21;
        s_w[load_r][24 + ((load_k8 + 0) ^ sw_mask)] = w30; s_w[load_r][24 + ((load_k8 + 1) ^ sw_mask)] = w31;
        __syncthreads();

        int mr_mask = mmac_r & 7;
        int c_arr[4] = {c0, c1, c2, c3};
        #pragma unroll
        for (int u = 0; u < 4; ++u) {
            int base = u * 8;
            H4 a0 = s_w[mmac_r][base + (mmac_k ^ mr_mask)];
            H4 a1 = s_w[mmac_r][base + ((mmac_k + 4) ^ mr_mask)];
            H4 b0 = {0, 0, 0, 0}, b1 = {0, 0, 0, 0};
            if (x_row_ptr) {
                b0 = *reinterpret_cast<const H4*>(x_row_ptr + c_arr[u]);
                b1 = *reinterpret_cast<const H4*>(x_row_ptr + c_arr[u] + 16);
            }
            acc = __builtin_amdgcn_mmac_f32_16x16x16f16(a0, b0, acc);
            acc = __builtin_amdgcn_mmac_f32_16x16x16f16(a1, b1, acc);
        }
    }

    __syncthreads();
    __half* s_gate_h = reinterpret_cast<__half*>(&s_w[0][0]);
    if (wave == 0) {
        #pragma unroll
        for (int j = 0; j < 4; ++j) s_gate_h[lane * 4 + j] = __float2half_rn(acc[j]);
    }
    __syncthreads();
    if (wave == 1) {
        #pragma unroll
        for (int j = 0; j < 4; ++j) {
            int row = m_tile * 16 + OUT_M(lane, j);
            int col = tile_n * 16 + OUT_N(lane, j);
            if (row < m) {
                __half gh = s_gate_h[lane * 4 + j];
                __half uh = __float2half_rn(acc[j]);
                float gf = __half2float(gh);
                __half sh = __float2half_rn(gf / (1.0f + expf(-gf)));
                out[row * INTER + col] = __float2half_rn(__half2float(sh) * __half2float(uh));
            }
        }
    }
    return;
}

// 2. 4-Chunk Unrolled 12KB-LDS Gate+Up+SiLU*Up (B=5..16 Decode & M=2..16 Prefill, 0-ULP)
__global__ __launch_bounds__(128, 4) void gu_mmac_lds_k128_lb4_kernel(
    const _Float16* __restrict__ x,
    const _Float16* __restrict__ w_gu,
    __half* __restrict__ out,
    int m, int meta)
{
    constexpr int K = 1536;
    constexpr int INTER = 8960;
    constexpr int loops = 48;

    const int tile_n = blockIdx.x;
    const int m_tile = blockIdx.y;
    const int tid = threadIdx.x;
    const int wave = tid >> 6;
    const int lane = tid & 63;

    const int begin = start_chunk_meta(tile_n, meta, loops);

    __shared__ H4 s_w[32][32];
    __shared__ H4 s_x[16][32];

    const int load_r = tid >> 2;
    const int load_k8 = (tid & 3) * 2;
    const int64_t w_row = (load_r < 16)
        ? (int64_t)(tile_n * 16 + load_r)
        : (int64_t)(INTER + tile_n * 16 + (load_r - 16));
    const _Float16* w_row_base = w_gu + w_row * K;

    const int x_r = tid >> 3;
    const int x_k4 = tid & 7;
    const int g_xr = m_tile * 16 + x_r;

    const int mmac_r = wave * 16 + (lane & 15);
    const int mmac_xr = lane & 15;
    const int mmac_k = lane >> 4;

    F4 acc = {0.0f, 0.0f, 0.0f, 0.0f};

    for (int outer = 0; outer < 12; ++outer) {
        int c0 = ((outer * 4 + 0 + begin) % loops) * 32;
        int c1 = ((outer * 4 + 1 + begin) % loops) * 32;
        int c2 = ((outer * 4 + 2 + begin) % loops) * 32;
        int c3 = ((outer * 4 + 3 + begin) % loops) * 32;

        const H4* wp0 = reinterpret_cast<const H4*>(w_row_base + c0) + load_k8;
        const H4* wp1 = reinterpret_cast<const H4*>(w_row_base + c1) + load_k8;
        const H4* wp2 = reinterpret_cast<const H4*>(w_row_base + c2) + load_k8;
        const H4* wp3 = reinterpret_cast<const H4*>(w_row_base + c3) + load_k8;

        H4 w00 = __builtin_nontemporal_load(wp0 + 0), w01 = __builtin_nontemporal_load(wp0 + 1);
        H4 w10 = __builtin_nontemporal_load(wp1 + 0), w11 = __builtin_nontemporal_load(wp1 + 1);
        H4 w20 = __builtin_nontemporal_load(wp2 + 0), w21 = __builtin_nontemporal_load(wp2 + 1);
        H4 w30 = __builtin_nontemporal_load(wp3 + 0), w31 = __builtin_nontemporal_load(wp3 + 1);

        H4 xv0 = {0, 0, 0, 0}, xv1 = {0, 0, 0, 0}, xv2 = {0, 0, 0, 0}, xv3 = {0, 0, 0, 0};
        if (g_xr < m) {
            const _Float16* x_base = x + g_xr * K;
            xv0 = *(reinterpret_cast<const H4*>(x_base + c0) + x_k4);
            xv1 = *(reinterpret_cast<const H4*>(x_base + c1) + x_k4);
            xv2 = *(reinterpret_cast<const H4*>(x_base + c2) + x_k4);
            xv3 = *(reinterpret_cast<const H4*>(x_base + c3) + x_k4);
        }

        __syncthreads();
        int sw_mask = load_r & 7;
        s_w[load_r][0  + ((load_k8 + 0) ^ sw_mask)] = w00; s_w[load_r][0  + ((load_k8 + 1) ^ sw_mask)] = w01;
        s_w[load_r][8  + ((load_k8 + 0) ^ sw_mask)] = w10; s_w[load_r][8  + ((load_k8 + 1) ^ sw_mask)] = w11;
        s_w[load_r][16 + ((load_k8 + 0) ^ sw_mask)] = w20; s_w[load_r][16 + ((load_k8 + 1) ^ sw_mask)] = w21;
        s_w[load_r][24 + ((load_k8 + 0) ^ sw_mask)] = w30; s_w[load_r][24 + ((load_k8 + 1) ^ sw_mask)] = w31;

        int sx_mask = x_r & 7;
        s_x[x_r][0  + (x_k4 ^ sx_mask)] = xv0;
        s_x[x_r][8  + (x_k4 ^ sx_mask)] = xv1;
        s_x[x_r][16 + (x_k4 ^ sx_mask)] = xv2;
        s_x[x_r][24 + (x_k4 ^ sx_mask)] = xv3;
        __syncthreads();

        int mr_mask = mmac_r & 7;
        int mx_mask = mmac_xr & 7;
        #pragma unroll
        for (int u = 0; u < 4; ++u) {
            int base = u * 8;
            H4 a0 = s_w[mmac_r][base + (mmac_k ^ mr_mask)];
            H4 b0 = s_x[mmac_xr][base + (mmac_k ^ mx_mask)];
            H4 a1 = s_w[mmac_r][base + ((mmac_k + 4) ^ mr_mask)];
            H4 b1 = s_x[mmac_xr][base + ((mmac_k + 4) ^ mx_mask)];
            acc = __builtin_amdgcn_mmac_f32_16x16x16f16(a0, b0, acc);
            acc = __builtin_amdgcn_mmac_f32_16x16x16f16(a1, b1, acc);
        }
    }

    __syncthreads();
    __half* s_gate_h = reinterpret_cast<__half*>(&s_w[0][0]);
    if (wave == 0) {
        #pragma unroll
        for (int j = 0; j < 4; ++j) s_gate_h[lane * 4 + j] = __float2half_rn(acc[j]);
    }
    __syncthreads();
    if (wave == 1) {
        #pragma unroll
        for (int j = 0; j < 4; ++j) {
            int row = m_tile * 16 + OUT_M(lane, j);
            int col = tile_n * 16 + OUT_N(lane, j);
            if (row < m) {
                __half gh = s_gate_h[lane * 4 + j];
                __half uh = __float2half_rn(acc[j]);
                float gf = __half2float(gh);
                __half sh = __float2half_rn(gf / (1.0f + expf(-gf)));
                out[row * INTER + col] = __float2half_rn(__half2float(sh) * __half2float(uh));
            }
        }
    }
    return;
}

// 3. 4-Wave Weight-Sharing Prefill Gate+Up+SiLU*Up (M=17..64, reads 1.54 GB weights ONCE for M<=32, 0-ULP)
__global__ __launch_bounds__(256, 4) void prefill_gu_m32_lds_k64_kernel(
    const _Float16* __restrict__ x,
    const _Float16* __restrict__ w_gu,
    __half* __restrict__ out,
    int m, int meta)
{
    constexpr int K = 1536;
    constexpr int INTER = 8960;
    constexpr int loops = 48;

    const int tile_n = blockIdx.x;
    const int m_pair = blockIdx.y;
    const int base_m = m_pair * 32;
    const int tid = threadIdx.x;
    const int wave = tid >> 6;
    const int lane = tid & 63;

    const int begin = start_chunk_meta(tile_n, meta, loops);

    __shared__ H4 s_w[32][16];
    __shared__ H4 s_x[32][16];

    const int load_r = tid >> 3;
    const int load_sub = (tid & 7) * 2;
    const int64_t w_row = (load_r < 16)
        ? (int64_t)(tile_n * 16 + load_r)
        : (int64_t)(INTER + tile_n * 16 + (load_r - 16));
    const _Float16* w_row_base = w_gu + w_row * K;
    const int g_xr = base_m + load_r;

    const int is_up = wave >> 1;
    const int sub_m = wave & 1;
    const int mmac_wr = is_up * 16 + (lane & 15);
    const int mmac_xr = sub_m * 16 + (lane & 15);
    const int mmac_k = lane >> 4;

    F4 acc = {0.0f, 0.0f, 0.0f, 0.0f};

    for (int outer = 0; outer < 24; ++outer) {
        int c0 = ((outer * 2 + 0 + begin) % loops) * 32;
        int c1 = ((outer * 2 + 1 + begin) % loops) * 32;
        int ck = (load_sub < 8) ? c0 : c1;
        int k8 = load_sub & 7;

        const H4* wp = reinterpret_cast<const H4*>(w_row_base + ck) + k8;
        H4 w0 = __builtin_nontemporal_load(wp + 0);
        H4 w1 = __builtin_nontemporal_load(wp + 1);

        H4 x0 = {0, 0, 0, 0}, x1 = {0, 0, 0, 0};
        if (g_xr < m) {
            const H4* xp = reinterpret_cast<const H4*>(x + g_xr * K + ck) + k8;
            x0 = xp[0];
            x1 = xp[1];
        }

        __syncthreads();
        int mask = load_r & 7;
        s_w[load_r][(load_sub & 8) + ((k8 + 0) ^ mask)] = w0;
        s_w[load_r][(load_sub & 8) + ((k8 + 1) ^ mask)] = w1;
        s_x[load_r][(load_sub & 8) + ((k8 + 0) ^ mask)] = x0;
        s_x[load_r][(load_sub & 8) + ((k8 + 1) ^ mask)] = x1;
        __syncthreads();

        int mr_mask = mmac_wr & 7;
        int mx_mask = mmac_xr & 7;
        #pragma unroll
        for (int u = 0; u < 2; ++u) {
            int base = u * 8;
            H4 a0 = s_w[mmac_wr][base + (mmac_k ^ mr_mask)];
            H4 b0 = s_x[mmac_xr][base + (mmac_k ^ mx_mask)];
            H4 a1 = s_w[mmac_wr][base + ((mmac_k + 4) ^ mr_mask)];
            H4 b1 = s_x[mmac_xr][base + ((mmac_k + 4) ^ mx_mask)];
            acc = __builtin_amdgcn_mmac_f32_16x16x16f16(a0, b0, acc);
            acc = __builtin_amdgcn_mmac_f32_16x16x16f16(a1, b1, acc);
        }
    }

    __syncthreads();
    __half* s_gate_h = reinterpret_cast<__half*>(&s_w[0][0]);
    if (wave < 2) {
        #pragma unroll
        for (int j = 0; j < 4; ++j) s_gate_h[wave * 256 + lane * 4 + j] = __float2half_rn(acc[j]);
    }
    __syncthreads();
    if (wave >= 2) {
        #pragma unroll
        for (int j = 0; j < 4; ++j) {
            int row = base_m + sub_m * 16 + OUT_M(lane, j);
            int col = tile_n * 16 + OUT_N(lane, j);
            if (row < m) {
                __half gh = s_gate_h[sub_m * 256 + lane * 4 + j];
                __half uh = __float2half_rn(acc[j]);
                float gf = __half2float(gh);
                __half sh = __float2half_rn(gf / (1.0f + expf(-gf)));
                out[row * INTER + col] = __float2half_rn(__half2float(sh) * __half2float(uh));
            }
        }
    }
    return;
}

// 4. Double-Buffered 64B-Coalesced LDS Down Split-8 (GSU=8, B <= 4 Decode, 0 spill, 0-ULP)
__global__ __launch_bounds__(128, 5) void down_split8_lds_dbuf_kernel(
    const _Float16* __restrict__ x,
    const _Float16* __restrict__ w,
    float* __restrict__ part_out,
    int m, int meta)
{
    constexpr int K = 8960;
    constexpr int N_COLS = 1536;
    constexpr int S = 8;
    constexpr int loops = 35;

    const int pair_n = blockIdx.x;
    const int tile0 = pair_n * 2;
    const int part = blockIdx.y;
    const int m_tile = blockIdx.z;
    const int tid = threadIdx.x;
    const int wave = tid >> 6;
    const int lane = tid & 63;

    const int begin = start_chunk_meta(tile0, meta, loops);

    __shared__ H4 s_w[32][9];
    __shared__ H4 s_x[16][9];

    const int load_r = tid >> 2;
    const int load_k8 = (tid & 3) * 2;
    const _Float16* w_row_base = w + (int64_t)(tile0 * 16 + load_r) * K;

    const int x_r = tid >> 3;
    const int x_k4 = tid & 7;
    const int g_xr = m_tile * 16 + x_r;

    const int mmac_r = wave * 16 + (lane & 15);
    const int mmac_xr = lane & 15;
    const int mmac_k = lane >> 4;

    F4 acc = {0.0f, 0.0f, 0.0f, 0.0f};
    {
        int kk0 = (part + begin * S) * 32;
        const H4* wp0 = reinterpret_cast<const H4*>(w_row_base + kk0) + load_k8;
        H4 w0 = __builtin_nontemporal_load(wp0 + 0);
        H4 w1 = __builtin_nontemporal_load(wp0 + 1);
        H4 xv = {0, 0, 0, 0};
        if (g_xr < m) xv = *(reinterpret_cast<const H4*>(x + g_xr * K + kk0) + x_k4);
        s_w[load_r][load_k8 + 0] = w0;
        s_w[load_r][load_k8 + 1] = w1;
        s_x[x_r][x_k4] = xv;
        __syncthreads();
    }

    for (int it = 0; it < loops; ++it) {
        H4 nw0, nw1, nxv = {0, 0, 0, 0};
        if (it + 1 < loops) {
            int kkn = (part + ((it + 1 + begin) % loops) * S) * 32;
            const H4* wpn = reinterpret_cast<const H4*>(w_row_base + kkn) + load_k8;
            nw0 = __builtin_nontemporal_load(wpn + 0);
            nw1 = __builtin_nontemporal_load(wpn + 1);
            if (g_xr < m) nxv = *(reinterpret_cast<const H4*>(x + g_xr * K + kkn) + x_k4);
        }
        H4 a0 = s_w[mmac_r][mmac_k];
        H4 b0 = s_x[mmac_xr][mmac_k];
        H4 a1 = s_w[mmac_r][mmac_k + 4];
        H4 b1 = s_x[mmac_xr][mmac_k + 4];
        acc = __builtin_amdgcn_mmac_f32_16x16x16f16(a0, b0, acc);
        acc = __builtin_amdgcn_mmac_f32_16x16x16f16(a1, b1, acc);
        if (it + 1 < loops) {
            __syncthreads();
            s_w[load_r][load_k8 + 0] = nw0;
            s_w[load_r][load_k8 + 1] = nw1;
            s_x[x_r][x_k4] = nxv;
            __syncthreads();
        }
    }

    float* dst_base = part_out + (int64_t)part * m * N_COLS;
    int my_tile = tile0 + wave;
    #pragma unroll
    for (int j = 0; j < 4; ++j) {
        int row = m_tile * 16 + OUT_M(lane, j);
        int col = my_tile * 16 + OUT_N(lane, j);
        if (row < m) dst_base[row * N_COLS + col] = acc[j];
    }
    return;
}

// 5. 5-Chunk Unrolled Coalesced-LDS Down Split-8 (7 outer loops, B=5..16 Decode & M=2..16 Prefill, 0-ULP)
__global__ __launch_bounds__(128, 4) void down_split8_lds_k160_lb4_kernel(
    const _Float16* __restrict__ x,
    const _Float16* __restrict__ w,
    float* __restrict__ part_out,
    int m, int meta)
{
    constexpr int K = 8960;
    constexpr int N_COLS = 1536;
    constexpr int S = 8;
    constexpr int loops = 35;

    const int pair_n = blockIdx.x;
    const int tile0 = pair_n * 2;
    const int part = blockIdx.y;
    const int m_tile = blockIdx.z;
    const int tid = threadIdx.x;
    const int wave = tid >> 6;
    const int lane = tid & 63;
    const int begin = start_chunk_meta(tile0, meta, loops);

    __shared__ H4 s_w[32][40];
    __shared__ H4 s_x[16][40];

    const int load_r = tid >> 2;
    const int load_k8 = (tid & 3) * 2;
    const _Float16* w_row_base = w + (int64_t)(tile0 * 16 + load_r) * K;
    const int x_r = tid >> 3;
    const int x_k4 = tid & 7;
    const int g_xr = m_tile * 16 + x_r;
    const int mmac_r = wave * 16 + (lane & 15);
    const int mmac_xr = lane & 15;
    const int mmac_k = lane >> 4;

    F4 acc = {0.0f, 0.0f, 0.0f, 0.0f};
    for (int outer = 0; outer < 7; ++outer) {
        H4 w0[5], w1[5], xv[5];
        #pragma unroll
        for (int u = 0; u < 5; ++u) {
            int ck = (part + ((outer * 5 + u + begin) % loops) * S) * 32;
            const H4* wp = reinterpret_cast<const H4*>(w_row_base + ck) + load_k8;
            w0[u] = __builtin_nontemporal_load(wp + 0);
            w1[u] = __builtin_nontemporal_load(wp + 1);
            xv[u] = {0, 0, 0, 0};
            if (g_xr < m) xv[u] = *(reinterpret_cast<const H4*>(x + g_xr * K + ck) + x_k4);
        }
        __syncthreads();
        int sw_mask = load_r & 7;
        int sx_mask = x_r & 7;
        #pragma unroll
        for (int u = 0; u < 5; ++u) {
            int base = u * 8;
            s_w[load_r][base + ((load_k8 + 0) ^ sw_mask)] = w0[u];
            s_w[load_r][base + ((load_k8 + 1) ^ sw_mask)] = w1[u];
            s_x[x_r][base + (x_k4 ^ sx_mask)] = xv[u];
        }
        __syncthreads();
        int mr_mask = mmac_r & 7;
        int mx_mask = mmac_xr & 7;
        #pragma unroll
        for (int u = 0; u < 5; ++u) {
            int base = u * 8;
            H4 a0 = s_w[mmac_r][base + (mmac_k ^ mr_mask)];
            H4 b0 = s_x[mmac_xr][base + (mmac_k ^ mx_mask)];
            H4 a1 = s_w[mmac_r][base + ((mmac_k + 4) ^ mr_mask)];
            H4 b1 = s_x[mmac_xr][base + ((mmac_k + 4) ^ mx_mask)];
            acc = __builtin_amdgcn_mmac_f32_16x16x16f16(a0, b0, acc);
            acc = __builtin_amdgcn_mmac_f32_16x16x16f16(a1, b1, acc);
        }
    }
    float* dst_base = part_out + (int64_t)part * m * N_COLS;
    int my_tile = tile0 + wave;
    #pragma unroll
    for (int j = 0; j < 4; ++j) {
        int row = m_tile * 16 + OUT_M(lane, j);
        int col = my_tile * 16 + OUT_N(lane, j);
        if (row < m) dst_base[row * N_COLS + col] = acc[j];
    }
    return;
}

// 6. 4-Wave Weight-Sharing Prefill Down Split-8 (M=17..64, reads 0.77 GB weights ONCE for M<=32, 0-ULP)
__global__ __launch_bounds__(256, 3) void prefill_down_m32_lds_k160_kernel(
    const _Float16* __restrict__ x,
    const _Float16* __restrict__ w,
    float* __restrict__ part_out,
    int m, int meta)
{
    constexpr int K = 8960;
    constexpr int N_COLS = 1536;
    constexpr int S = 8;
    constexpr int loops = 35;

    const int pair_n = blockIdx.x;
    const int tile0 = pair_n * 2;
    const int part = blockIdx.y;
    const int m_pair = blockIdx.z;
    const int base_m = m_pair * 32;
    const int tid = threadIdx.x;
    const int wave = tid >> 6;
    const int lane = tid & 63;

    const int begin = start_chunk_meta(tile0, meta, loops);

    __shared__ H4 s_w[32][40];
    __shared__ H4 s_x[32][40];

    const bool is_x_loader = (tid >= 128);
    const int sub_tid = tid & 127;
    const int load_r = sub_tid >> 2;
    const int load_k8 = (sub_tid & 3) * 2;
    const _Float16* ptr_base = is_x_loader
        ? ((base_m + load_r < m) ? (x + (int64_t)(base_m + load_r) * K) : nullptr)
        : (w + (int64_t)(tile0 * 16 + load_r) * K);

    const int sub_tile = wave & 1;
    const int sub_m = wave >> 1;
    const int mmac_wr = sub_tile * 16 + (lane & 15);
    const int mmac_xr = sub_m * 16 + (lane & 15);
    const int mmac_k = lane >> 4;

    F4 acc = {0.0f, 0.0f, 0.0f, 0.0f};

    for (int outer = 0; outer < 7; ++outer) {
        H4 v0[5], v1[5];
        #pragma unroll
        for (int u = 0; u < 5; ++u) {
            int ck = (part + ((outer * 5 + u + begin) % loops) * S) * 32;
            if (ptr_base) {
                const H4* p = reinterpret_cast<const H4*>(ptr_base + ck) + load_k8;
                if (is_x_loader) {
                    v0[u] = p[0]; v1[u] = p[1];
                } else {
                    v0[u] = __builtin_nontemporal_load(p + 0);
                    v1[u] = __builtin_nontemporal_load(p + 1);
                }
            } else {
                v0[u] = {0, 0, 0, 0}; v1[u] = {0, 0, 0, 0};
            }
        }
        __syncthreads();
        int mask = load_r & 7;
        H4 (*dst_lds)[40] = is_x_loader ? s_x : s_w;
        #pragma unroll
        for (int u = 0; u < 5; ++u) {
            int base = u * 8;
            dst_lds[load_r][base + ((load_k8 + 0) ^ mask)] = v0[u];
            dst_lds[load_r][base + ((load_k8 + 1) ^ mask)] = v1[u];
        }
        __syncthreads();
        int mr_mask = mmac_wr & 7;
        int mx_mask = mmac_xr & 7;
        #pragma unroll
        for (int u = 0; u < 5; ++u) {
            int base = u * 8;
            H4 a0 = s_w[mmac_wr][base + (mmac_k ^ mr_mask)];
            H4 b0 = s_x[mmac_xr][base + (mmac_k ^ mx_mask)];
            H4 a1 = s_w[mmac_wr][base + ((mmac_k + 4) ^ mr_mask)];
            H4 b1 = s_x[mmac_xr][base + ((mmac_k + 4) ^ mx_mask)];
            acc = __builtin_amdgcn_mmac_f32_16x16x16f16(a0, b0, acc);
            acc = __builtin_amdgcn_mmac_f32_16x16x16f16(a1, b1, acc);
        }
    }

    float* dst_base = part_out + (int64_t)part * m * N_COLS;
    int my_tile = tile0 + sub_tile;
    #pragma unroll
    for (int j = 0; j < 4; ++j) {
        int row = base_m + sub_m * 16 + OUT_M(lane, j);
        int col = my_tile * 16 + OUT_N(lane, j);
        if (row < m) dst_base[row * N_COLS + col] = acc[j];
    }
    return;
}

// 7. 192-Block Coalesced-LDS Decode o_proj Split-4 (GSU=4, B=1..16, 0 spill, 0-ULP)
__global__ __launch_bounds__(128, 5) void o_proj_split4_lds_k96_kernel(
    const _Float16* __restrict__ x,
    const _Float16* __restrict__ w,
    float* __restrict__ part_out,
    int m)
{
    constexpr int K = 1536;
    constexpr int N_COLS = 1536;
    constexpr int S = 4;
    constexpr int loops = 12;

    const int pair_n = blockIdx.x;
    const int tile0 = pair_n * 2;
    const int part = blockIdx.y;
    const int tid = threadIdx.x;
    const int wave = tid >> 6;
    const int lane = tid & 63;

    const int begin = start_chunk_const(tile0, 32, 32, 2, loops);

    __shared__ H4 s_w[32][24];
    __shared__ H4 s_x[16][24];

    const int load_r = tid >> 2;
    const int load_k8 = (tid & 3) * 2;
    const _Float16* w_row_base = w + (int64_t)(tile0 * 16 + load_r) * K;
    const int x_r = tid >> 3;
    const int x_k4 = tid & 7;
    const int mmac_r = wave * 16 + (lane & 15);
    const int mmac_xr = lane & 15;
    const int mmac_k = lane >> 4;

    F4 acc = {0.0f, 0.0f, 0.0f, 0.0f};

    #pragma unroll
    for (int outer = 0; outer < 4; ++outer) {
        int c0 = (part + ((outer * 3 + 0 + begin) % loops) * S) * 32;
        int c1 = (part + ((outer * 3 + 1 + begin) % loops) * S) * 32;
        int c2 = (part + ((outer * 3 + 2 + begin) % loops) * S) * 32;

        const H4* wp0 = reinterpret_cast<const H4*>(w_row_base + c0) + load_k8;
        const H4* wp1 = reinterpret_cast<const H4*>(w_row_base + c1) + load_k8;
        const H4* wp2 = reinterpret_cast<const H4*>(w_row_base + c2) + load_k8;

        H4 w00 = __builtin_nontemporal_load(wp0 + 0), w01 = __builtin_nontemporal_load(wp0 + 1);
        H4 w10 = __builtin_nontemporal_load(wp1 + 0), w11 = __builtin_nontemporal_load(wp1 + 1);
        H4 w20 = __builtin_nontemporal_load(wp2 + 0), w21 = __builtin_nontemporal_load(wp2 + 1);

        H4 xv0 = {0, 0, 0, 0}, xv1 = {0, 0, 0, 0}, xv2 = {0, 0, 0, 0};
        if (x_r < m) {
            const _Float16* xb = x + x_r * K;
            xv0 = *(reinterpret_cast<const H4*>(xb + c0) + x_k4);
            xv1 = *(reinterpret_cast<const H4*>(xb + c1) + x_k4);
            xv2 = *(reinterpret_cast<const H4*>(xb + c2) + x_k4);
        }

        __syncthreads();
        int sw_mask = load_r & 7;
        s_w[load_r][0  + ((load_k8 + 0) ^ sw_mask)] = w00; s_w[load_r][0  + ((load_k8 + 1) ^ sw_mask)] = w01;
        s_w[load_r][8  + ((load_k8 + 0) ^ sw_mask)] = w10; s_w[load_r][8  + ((load_k8 + 1) ^ sw_mask)] = w11;
        s_w[load_r][16 + ((load_k8 + 0) ^ sw_mask)] = w20; s_w[load_r][16 + ((load_k8 + 1) ^ sw_mask)] = w21;

        int sx_mask = x_r & 7;
        s_x[x_r][0  + (x_k4 ^ sx_mask)] = xv0;
        s_x[x_r][8  + (x_k4 ^ sx_mask)] = xv1;
        s_x[x_r][16 + (x_k4 ^ sx_mask)] = xv2;
        __syncthreads();

        int mr_mask = mmac_r & 7;
        int mx_mask = mmac_xr & 7;
        #pragma unroll
        for (int u = 0; u < 3; ++u) {
            int base = u * 8;
            H4 a0 = s_w[mmac_r][base + (mmac_k ^ mr_mask)];
            H4 b0 = s_x[mmac_xr][base + (mmac_k ^ mx_mask)];
            H4 a1 = s_w[mmac_r][base + ((mmac_k + 4) ^ mr_mask)];
            H4 b1 = s_x[mmac_xr][base + ((mmac_k + 4) ^ mx_mask)];
            acc = __builtin_amdgcn_mmac_f32_16x16x16f16(a0, b0, acc);
            acc = __builtin_amdgcn_mmac_f32_16x16x16f16(a1, b1, acc);
        }
    }

    float* dst_base = part_out + (int64_t)part * m * N_COLS;
    int my_tile = tile0 + wave;
    #pragma unroll
    for (int j = 0; j < 4; ++j) {
        int row = OUT_M(lane, j);
        int col = my_tile * 16 + OUT_N(lane, j);
        if (row < m) dst_base[row * N_COLS + col] = acc[j];
    }
    return;
}

template<int S>
__global__ __launch_bounds__(256) void postgsu_reduce_vec4_kernel(
    const float* __restrict__ part_out,
    __half* __restrict__ y,
    int total_vec4)
{
    int idx4 = blockIdx.x * 256 + threadIdx.x;
    if (idx4 >= total_vec4) return;
    const float4* p4 = reinterpret_cast<const float4*>(part_out);
    float4 sum = p4[idx4];
    #pragma unroll
    for (int p = 1; p < S; ++p) {
        float4 v = p4[p * total_vec4 + idx4];
        sum.x += v.x;
        sum.y += v.y;
        sum.z += v.z;
        sum.w += v.w;
    }
    __half out_h[4] = {
        __float2half_rn(sum.x),
        __float2half_rn(sum.y),
        __float2half_rn(sum.z),
        __float2half_rn(sum.w),
    };
    reinterpret_cast<uint2*>(y)[idx4] = *reinterpret_cast<const uint2*>(out_h);
    return;
}

__device__ __forceinline__ float wave64_sum_up_dpp(float v) {
    v += dpp_shl_f32(v, 1);
    v += dpp_shl_f32(v, 2);
    v += dpp_shl_f32(v, 4);
    v += dpp_shl_f32(v, 8);
    v += __int_as_float(__builtin_amdgcn_ds_swizzle(__float_as_int(v), 0x401f));
    v += __shfl_xor(v, 32, 64);
    return v;
}

// 8. Fused PostGSU<S> + Residual Add + Exact RMSNorm (eliminates 56 kernel launches & HBM roundtrips/step, 0-ULP!)
template<int S, int BW>
__global__ __launch_bounds__(BW) void postgsu_add_rmsnorm_exact_1536_kernel(
    const float* __restrict__ part_out,
    const __half* __restrict__ residual,
    const __half* __restrict__ w,
    __half* __restrict__ residual_out,
    __half* __restrict__ norm_out,
    int total_vec4,
    float eps)
{
    constexpr int ITERS = (384 + BW - 1) / BW;
    const int64_t row = blockIdx.x;
    const int tid = threadIdx.x;
    const float4* p4 = reinterpret_cast<const float4*>(part_out);
    const uint2* row_res4 = reinterpret_cast<const uint2*>(residual + row * 1536);
    const uint2* w4 = reinterpret_cast<const uint2*>(w);
    uint2* row_res_out4 = reinterpret_cast<uint2*>(residual_out + row * 1536);
    uint2* row_norm_out4 = reinterpret_cast<uint2*>(norm_out + row * 1536);

    float v0 = 0.0f, v1 = 0.0f, v2 = 0.0f, v3 = 0.0f;
    uint2 cached[ITERS];

    #pragma unroll
    for (int it = 0; it < ITERS; ++it) {
        int idx = tid + it * BW;
        if (idx < 384) {
            int g_idx4 = static_cast<int>(row) * 384 + idx;
            float4 fsum = p4[g_idx4];
            #pragma unroll
            for (int p = 1; p < S; ++p) {
                float4 pv = p4[p * total_vec4 + g_idx4];
                fsum.x += pv.x;
                fsum.y += pv.y;
                fsum.z += pv.z;
                fsum.w += pv.w;
            }
            __half hh[4] = {
                __float2half_rn(fsum.x),
                __float2half_rn(fsum.y),
                __float2half_rn(fsum.z),
                __float2half_rn(fsum.w),
            };
            uint2 raw_res = row_res4[idx];
            const __half* hr = reinterpret_cast<const __half*>(&raw_res);

            __half sum_h[4];
            #pragma unroll
            for (int k = 0; k < 4; ++k) {
                sum_h[k] = __hadd(hr[k], hh[k]);
            }
            uint2 packed = *reinterpret_cast<const uint2*>(sum_h);
            cached[it] = packed;
            row_res_out4[idx] = packed;

            float f0 = __half2float(sum_h[0]);
            float f1 = __half2float(sum_h[1]);
            float f2 = __half2float(sum_h[2]);
            float f3 = __half2float(sum_h[3]);
            v0 += f0 * f0;
            v1 += f1 * f1;
            v2 += f2 * f2;
            v3 += f3 * f3;
        }
    }
    float sum = ((v0 + v1) + v2) + v3;

    __shared__ float shared[BW];
    shared[tid] = sum;
    __syncthreads();

    if (BW >= 256) {
        if (tid < 128) shared[tid] += shared[tid + 128];
        __syncthreads();
    }
    if (BW >= 128) {
        if (tid < 64) shared[tid] += shared[tid + 64];
        __syncthreads();
    }

    __shared__ float s_inv;
    if (tid < 64) {
        float wsum = (BW >= 64) ? shared[tid] : ((tid < BW) ? shared[tid] : 0.0f);
        wsum = wave64_sum_up_dpp(wsum);
        if (tid == 0) {
            const float factor = 1.0f / 1536.0f;
            const float mean = wsum * factor;
            s_inv = (float)(1.0 / sqrt((double)(mean + eps)));
        }
    }
    __syncthreads();
    const float inv = s_inv;

    #pragma unroll
    for (int it = 0; it < ITERS; ++it) {
        int idx = tid + it * BW;
        if (idx < 384) {
            uint2 packed = cached[it];
            uint2 w_vec = w4[idx];
            const __half* hs = reinterpret_cast<const __half*>(&packed);
            const __half* hw = reinterpret_cast<const __half*>(&w_vec);
            __half out_h[4];
            #pragma unroll
            for (int k = 0; k < 4; ++k) {
                __half x_norm = __float2half_rn(__half2float(hs[k]) * inv);
                out_h[k] = __float2half_rn(__half2float(hw[k]) * __half2float(x_norm));
            }
            row_norm_out4[idx] = *reinterpret_cast<const uint2*>(out_h);
        }
    }
    return;
}

// 9. Zero-Spill 4-Chunk Unrolled Coalesced-LDS LM-Head ([B, 1536] x [151936, 1536]^T, B=1..16, 0-ULP!)
__global__ __launch_bounds__(128, 3) void lm_head_lds_k128_lb3_kernel(
    const _Float16* __restrict__ x,
    const _Float16* __restrict__ w,
    __half* __restrict__ y,
    int m)
{
    constexpr int K = 1536;
    constexpr int N_COLS = 151936;

    const int pair_n = blockIdx.x; // 0..4747
    const int tile0 = pair_n * 2;
    const int tid = threadIdx.x;   // 0..127
    const int wave = tid >> 6;
    const int lane = tid & 63;

    __shared__ H4 s_w[32][32];
    __shared__ H4 s_x[16][32];

    const int load_r = tid >> 2;
    const int load_k8 = (tid & 3) * 2;
    const _Float16* w_row_base = w + (int64_t)(tile0 * 16 + load_r) * K;
    const int x_r = tid >> 3;
    const int x_k4 = tid & 7;
    const int mmac_r = wave * 16 + (lane & 15);
    const int mmac_xr = lane & 15;
    const int mmac_k = lane >> 4;

    F4 acc = {0.0f, 0.0f, 0.0f, 0.0f};

    for (int outer = 0; outer < 12; ++outer) {
        int c0 = (outer * 4 + 0) * 32;
        int c1 = (outer * 4 + 1) * 32;
        int c2 = (outer * 4 + 2) * 32;
        int c3 = (outer * 4 + 3) * 32;

        const H4* wp0 = reinterpret_cast<const H4*>(w_row_base + c0) + load_k8;
        const H4* wp1 = reinterpret_cast<const H4*>(w_row_base + c1) + load_k8;
        const H4* wp2 = reinterpret_cast<const H4*>(w_row_base + c2) + load_k8;
        const H4* wp3 = reinterpret_cast<const H4*>(w_row_base + c3) + load_k8;

        H4 w00 = __builtin_nontemporal_load(wp0 + 0), w01 = __builtin_nontemporal_load(wp0 + 1);
        H4 w10 = __builtin_nontemporal_load(wp1 + 0), w11 = __builtin_nontemporal_load(wp1 + 1);
        H4 w20 = __builtin_nontemporal_load(wp2 + 0), w21 = __builtin_nontemporal_load(wp2 + 1);
        H4 w30 = __builtin_nontemporal_load(wp3 + 0), w31 = __builtin_nontemporal_load(wp3 + 1);

        H4 xv0 = {0, 0, 0, 0}, xv1 = {0, 0, 0, 0}, xv2 = {0, 0, 0, 0}, xv3 = {0, 0, 0, 0};
        if (x_r < m) {
            const _Float16* xb = x + x_r * K;
            xv0 = *(reinterpret_cast<const H4*>(xb + c0) + x_k4);
            xv1 = *(reinterpret_cast<const H4*>(xb + c1) + x_k4);
            xv2 = *(reinterpret_cast<const H4*>(xb + c2) + x_k4);
            xv3 = *(reinterpret_cast<const H4*>(xb + c3) + x_k4);
        }

        __syncthreads();
        int sw_mask = load_r & 7;
        s_w[load_r][0  + ((load_k8 + 0) ^ sw_mask)] = w00; s_w[load_r][0  + ((load_k8 + 1) ^ sw_mask)] = w01;
        s_w[load_r][8  + ((load_k8 + 0) ^ sw_mask)] = w10; s_w[load_r][8  + ((load_k8 + 1) ^ sw_mask)] = w11;
        s_w[load_r][16 + ((load_k8 + 0) ^ sw_mask)] = w20; s_w[load_r][16 + ((load_k8 + 1) ^ sw_mask)] = w21;
        s_w[load_r][24 + ((load_k8 + 0) ^ sw_mask)] = w30; s_w[load_r][24 + ((load_k8 + 1) ^ sw_mask)] = w31;

        int sx_mask = x_r & 7;
        s_x[x_r][0  + (x_k4 ^ sx_mask)] = xv0;
        s_x[x_r][8  + (x_k4 ^ sx_mask)] = xv1;
        s_x[x_r][16 + (x_k4 ^ sx_mask)] = xv2;
        s_x[x_r][24 + (x_k4 ^ sx_mask)] = xv3;
        __syncthreads();

        int mr_mask = mmac_r & 7;
        int mx_mask = mmac_xr & 7;
        #pragma unroll
        for (int u = 0; u < 4; ++u) {
            int base = u * 8;
            H4 a0 = s_w[mmac_r][base + (mmac_k ^ mr_mask)];
            H4 b0 = s_x[mmac_xr][base + (mmac_k ^ mx_mask)];
            H4 a1 = s_w[mmac_r][base + ((mmac_k + 4) ^ mr_mask)];
            H4 b1 = s_x[mmac_xr][base + ((mmac_k + 4) ^ mx_mask)];
            acc = __builtin_amdgcn_mmac_f32_16x16x16f16(a0, b0, acc);
            acc = __builtin_amdgcn_mmac_f32_16x16x16f16(a1, b1, acc);
        }
    }

    int my_tile = tile0 + wave;
    #pragma unroll
    for (int j = 0; j < 4; ++j) {
        int row = OUT_M(lane, j);
        int col = my_tile * 16 + OUT_N(lane, j);
        if (row < m) y[(int64_t)row * N_COLS + col] = __float2half_rn(acc[j]);
    }
    return;
}

// Optional M=1 SIMT DPP reserve (enabled only when DECODE_B1_DPP=1)
__global__ __launch_bounds__(256, 4) void gate_up_gemv_silu_single_dpp_kernel(
    const __half* __restrict__ x,
    const __half* __restrict__ w,
    __half* __restrict__ out)
{
    constexpr int input_size = 1536;
    constexpr int inter = 8960;
    const int row = blockIdx.x;
    const int tid = threadIdx.x;
    const _Float16* wg_p = reinterpret_cast<const _Float16*>(w + (int64_t)row * input_size + tid);
    const _Float16* wu_p = reinterpret_cast<const _Float16*>(w + (int64_t)(row + inter) * input_size + tid);

    float a[6], wg[6], wu[6];
    #pragma unroll
    for (int k = 0; k < 6; ++k) a[k] = __half2float(x[tid + k * 256]);
    #pragma unroll
    for (int k = 0; k < 6; ++k) {
        wg[k] = (float)__builtin_nontemporal_load(wg_p + k * 256);
        wu[k] = (float)__builtin_nontemporal_load(wu_p + k * 256);
    }

    float gate = 0.0f, up = 0.0f;
    #pragma unroll
    for (int k = 0; k < 6; ++k) {
        gate = fmaf(a[k], wg[k], gate);
        up   = fmaf(a[k], wu[k], up);
    }
    gate = wave64_sum_down_dpp(gate);
    up   = wave64_sum_down_dpp(up);

    __shared__ float shared_gate[4], shared_up[4];
    if ((tid & 63) == 0) {
        shared_gate[tid >> 6] = gate;
        shared_up[tid >> 6]   = up;
    }
    __syncthreads();
    if (tid == 0) {
        float g = (shared_gate[0] + shared_gate[1]) + (shared_gate[2] + shared_gate[3]);
        float u = (shared_up[0] + shared_up[1]) + (shared_up[2] + shared_up[3]);
        g = __half2float(__float2half_rn(g));
        u = __half2float(__float2half_rn(u));
        float silu = g / (1.0f + expf(-g));
        out[row] = __float2half_rn(__half2float(__float2half_rn(silu)) * u);
    }
    return;
}

extern "C" {

// Short-prefill attention: unified QKV+RoPE+KV2 + Causal SDPA (+ optional 96-WG o_proj if w_o != nullptr)
int run_prefill_attn_full(
    const void* x, const void* w_qkv, const void* b_qkv, const void* w_o,
    const void* cos_p, const void* sin_p, const void* slot_ptr,
    void* q_scratch, void* attn_scratch, void* k_cache2, void* v_cache2, void* out,
    int m, int max_cache_len, int qm, int km, int vm, int om, hipStream_t st)
{
    int sk = (km >> 24) & 15;
    int sv = (vm >> 24) & 15;
    if (!x || !w_qkv || !cos_p || !sin_p || !q_scratch ||
        !k_cache2 || !v_cache2 || !out || m < 2 || m > 64 || ((qm >> 24) & 15) != 1 ||
        sk != sv || (sk != 1 && sk != 4)) {
        return (int)hipErrorInvalidValue;
    }
    if (sk == 1) {
        hipLaunchKernelGGL((unified_prefill_qkv_rope_kv2_slot_kernel<1>), dim3((m + 15) / 16, 72), dim3(256), 0, st,
                           (const _Float16*)x, (const _Float16*)w_qkv, (const _Float16*)b_qkv,
                           (const __half*)cos_p, (const __half*)sin_p, (const int64_t*)slot_ptr,
                           (__half*)q_scratch, (__half*)k_cache2, (__half*)v_cache2, m, max_cache_len, qm, km, vm);
    } else {
        hipLaunchKernelGGL((unified_prefill_qkv_rope_kv2_slot_kernel<4>), dim3((m + 15) / 16, 72), dim3(256), 0, st,
                           (const _Float16*)x, (const _Float16*)w_qkv, (const _Float16*)b_qkv,
                           (const __half*)cos_p, (const __half*)sin_p, (const int64_t*)slot_ptr,
                           (__half*)q_scratch, (__half*)k_cache2, (__half*)v_cache2, m, max_cache_len, qm, km, vm);
    }
    hipError_t e = hipGetLastError();
    if (e != hipSuccess) return (int)e;

    void* sdpa_dst = w_o ? attn_scratch : out;
    hipLaunchKernelGGL(sdpa_causal_gqa2_prefill_slot_kernel, dim3(12, (m + 15) / 16), dim3(256), 0, st,
                       (const __half*)q_scratch, (const __half*)k_cache2, (const __half*)v_cache2,
                       (const int64_t*)slot_ptr, (__half*)sdpa_dst, m, max_cache_len);
    e = hipGetLastError();
    if (e != hipSuccess || !w_o) return (int)e;

    hipLaunchKernelGGL((fast_proj_96wg_kernel<1536, 1>), dim3((m + 15) / 16, 96), dim3(64), 0, st,
                       (const _Float16*)attn_scratch, (const _Float16*)w_o, (__half*)out, m, om);
    return (int)hipGetLastError();
}

// Legacy QKV+RoPE entrypoint (kept for standalone component edge tests)
int run_qkv_rope(
    const void* x, const void* w, const void* b, const void* cos_p, const void* sin_p,
    void* q, void* k, void* v, int m, int qm, int km, int vm, hipStream_t st)
{
    int sk = (km >> 24) & 15;
    int sv = (vm >> 24) & 15;
    if (!x || !w || !cos_p || !sin_p || !q || !k || !v || m < 2 || m > 64 ||
        ((qm >> 24) & 15) != 1 || sk != sv || (sk != 1 && sk != 4)) {
        return (int)hipErrorInvalidValue;
    }
    if (sk == 1) {
        hipLaunchKernelGGL((unified_prefill_qkv_rope_kv2_slot_kernel<1>), dim3((m + 15) / 16, 72), dim3(256), 0, st,
                           (const _Float16*)x, (const _Float16*)w, (const _Float16*)b,
                           (const __half*)cos_p, (const __half*)sin_p, nullptr,
                           (__half*)q, (__half*)k, (__half*)v, m, m, qm, km, vm);
    } else {
        hipLaunchKernelGGL((unified_prefill_qkv_rope_kv2_slot_kernel<4>), dim3((m + 15) / 16, 72), dim3(256), 0, st,
                           (const _Float16*)x, (const _Float16*)w, (const _Float16*)b,
                           (const __half*)cos_p, (const __half*)sin_p, nullptr,
                           (__half*)q, (__half*)k, (__half*)v, m, m, qm, km, vm);
    }
    return (int)hipGetLastError();
}

// Short-prefill 0-ULP Coalesced-LDS MLP (+ optional fused PostGSU<8>+Add+RMSNorm when residual & norm_w provided!)
int run_prefill_mlp_full(
    const void* x, const void* w_gate_up, const void* w_down,
    const void* residual, const void* norm_w,
    void* inter_scratch, void* part_scratch, void* out, void* norm_out,
    int m, int gate_meta, int down_meta, float eps, hipStream_t st)
{
    if (!x || !w_gate_up || !w_down || !inter_scratch || !part_scratch || !out || m < 2 || m > 64 ||
        ((gate_meta >> 24) & 15) != 1 || ((down_meta >> 24) & 15) != 8 || (down_meta & 255) < 2) {
        return (int)hipErrorInvalidValue;
    }
    if (m <= 16) {
        hipLaunchKernelGGL(gu_mmac_lds_k128_lb4_kernel, dim3(560, 1), dim3(128), 0, st,
                           (const _Float16*)x, (const _Float16*)w_gate_up, (__half*)inter_scratch, m, gate_meta);
        hipError_t e = hipGetLastError();
        if (e != hipSuccess) return (int)e;

        hipLaunchKernelGGL(down_split8_lds_k160_lb4_kernel, dim3(48, 8, 1), dim3(128), 0, st,
                           (const _Float16*)inter_scratch, (const _Float16*)w_down, (float*)part_scratch, m, down_meta);
    } else {
        int m_pairs = (m + 31) / 32;
        hipLaunchKernelGGL(prefill_gu_m32_lds_k64_kernel, dim3(560, m_pairs), dim3(256), 0, st,
                           (const _Float16*)x, (const _Float16*)w_gate_up, (__half*)inter_scratch, m, gate_meta);
        hipError_t e = hipGetLastError();
        if (e != hipSuccess) return (int)e;

        hipLaunchKernelGGL(prefill_down_m32_lds_k160_kernel, dim3(48, 8, m_pairs), dim3(256), 0, st,
                           (const _Float16*)inter_scratch, (const _Float16*)w_down, (float*)part_scratch, m, down_meta);
    }
    hipError_t e = hipGetLastError();
    if (e != hipSuccess) return (int)e;

    int total_vec4 = (m * 1536) >> 2;
    if (residual && norm_w && norm_out) {
        if (m <= 2) {
            hipLaunchKernelGGL((postgsu_add_rmsnorm_exact_1536_kernel<8, 256>), dim3(m), dim3(256), 0, st,
                               (const float*)part_scratch, (const __half*)residual, (const __half*)norm_w,
                               (__half*)out, (__half*)norm_out, total_vec4, eps);
        } else if (m <= 4) {
            hipLaunchKernelGGL((postgsu_add_rmsnorm_exact_1536_kernel<8, 128>), dim3(m), dim3(128), 0, st,
                               (const float*)part_scratch, (const __half*)residual, (const __half*)norm_w,
                               (__half*)out, (__half*)norm_out, total_vec4, eps);
        } else {
            hipLaunchKernelGGL((postgsu_add_rmsnorm_exact_1536_kernel<8, 64>), dim3(m), dim3(64), 0, st,
                               (const float*)part_scratch, (const __half*)residual, (const __half*)norm_w,
                               (__half*)out, (__half*)norm_out, total_vec4, eps);
        }
        return (int)hipGetLastError();
    }

    hipLaunchKernelGGL((postgsu_reduce_vec4_kernel<8>), dim3((total_vec4 + 255) / 256), dim3(256), 0, st,
                       (const float*)part_scratch, (__half*)out, total_vec4);
    return (int)hipGetLastError();
}

int run_decode_attn_full(
    const void* x, const void* w_qkv, const void* b_qkv, const void* w_o,
    const void* cos_b, const void* sin_b, const void* positions, const void* slots,
    const void* residual, const void* norm_w,
    void* q_scratch, void* attn_scratch, void* part_scratch,
    void* k_cache2, void* v_cache2, void* out, void* norm_out,
    int bsz, int max_cache_len, float eps, hipStream_t st)
{
    if (!x || !w_qkv || !w_o || !cos_b || !sin_b || !positions || !q_scratch || !attn_scratch ||
        !part_scratch || !k_cache2 || !v_cache2 || !out || bsz < 1 || bsz > 16 ||
        max_cache_len < 2 || max_cache_len > 1024) {
        return (int)hipErrorInvalidValue;
    }
    hipLaunchKernelGGL(fused_qkv_rope_kv2_m1batch_slot_kernel, dim3(1, 72), dim3(256), 0, st,
                       (const _Float16*)x, (const _Float16*)w_qkv, (const _Float16*)b_qkv,
                       (const __half*)cos_b, (const __half*)sin_b,
                       (const int64_t*)positions, (const int64_t*)slots,
                       (__half*)q_scratch, (__half*)k_cache2, (__half*)v_cache2, bsz, max_cache_len);
    hipError_t e = hipGetLastError();
    if (e != hipSuccess) return (int)e;

    hipLaunchKernelGGL(sdpa_decode_h12_512t_prefetch_kernel, dim3(12, bsz), dim3(512), 0, st,
                       (const __half*)q_scratch, (const __half*)k_cache2, (const __half*)v_cache2,
                       (const int64_t*)positions, (const int64_t*)slots,
                       (__half*)attn_scratch, max_cache_len);
    e = hipGetLastError();
    if (e != hipSuccess) return (int)e;

    hipLaunchKernelGGL(o_proj_split4_lds_k96_kernel, dim3(48, 4), dim3(128), 0, st,
                       (const _Float16*)attn_scratch, (const _Float16*)w_o, (float*)part_scratch, bsz);
    e = hipGetLastError();
    if (e != hipSuccess) return (int)e;

    int total_vec4 = (bsz * 1536) >> 2;
    if (residual && norm_w && norm_out) {
        hipLaunchKernelGGL((postgsu_add_rmsnorm_exact_1536_kernel<4, 256>), dim3(bsz), dim3(256), 0, st,
                           (const float*)part_scratch, (const __half*)residual, (const __half*)norm_w,
                           (__half*)out, (__half*)norm_out, total_vec4, eps);
        return (int)hipGetLastError();
    }

    hipLaunchKernelGGL((postgsu_reduce_vec4_kernel<4>), dim3((total_vec4 + 255) / 256), dim3(256), 0, st,
                       (const float*)part_scratch, (__half*)out, total_vec4);
    return (int)hipGetLastError();
}

int run_decode_mlp_full(
    const void* x, const void* w_gate_up, const void* w_down,
    const void* residual, const void* norm_w,
    void* inter_scratch, void* part_scratch, void* out, void* norm_out,
    int bsz, int use_b1_dpp, float eps, hipStream_t st)
{
    if (!x || !w_gate_up || !w_down || !inter_scratch || !part_scratch || !out || bsz < 1 || bsz > 16) {
        return (int)hipErrorInvalidValue;
    }
    constexpr int M1_GU_META = 2 | (32 << 8) | (2 << 16) | (1 << 24);
    constexpr int M1_DN_META = 2 | (32 << 8) | (2 << 16) | (8 << 24);

    if (bsz == 1 && use_b1_dpp) {
        hipLaunchKernelGGL(gate_up_gemv_silu_single_dpp_kernel, dim3(8960), dim3(256), 0, st,
                           (const __half*)x, (const __half*)w_gate_up, (__half*)inter_scratch);
    } else if (bsz <= 4) {
        hipLaunchKernelGGL(gu_mmac_sw_only_k128_lb4_kernel, dim3(560, 1), dim3(128), 0, st,
                           (const _Float16*)x, (const _Float16*)w_gate_up, (__half*)inter_scratch, bsz, M1_GU_META);
    } else {
        hipLaunchKernelGGL(gu_mmac_lds_k128_lb4_kernel, dim3(560, 1), dim3(128), 0, st,
                           (const _Float16*)x, (const _Float16*)w_gate_up, (__half*)inter_scratch, bsz, M1_GU_META);
    }
    hipError_t e = hipGetLastError();
    if (e != hipSuccess) return (int)e;

    if (bsz <= 4) {
        hipLaunchKernelGGL(down_split8_lds_dbuf_kernel, dim3(48, 8, 1), dim3(128), 0, st,
                           (const _Float16*)inter_scratch, (const _Float16*)w_down, (float*)part_scratch, bsz, M1_DN_META);
    } else {
        hipLaunchKernelGGL(down_split8_lds_k160_lb4_kernel, dim3(48, 8, 1), dim3(128), 0, st,
                           (const _Float16*)inter_scratch, (const _Float16*)w_down, (float*)part_scratch, bsz, M1_DN_META);
    }
    e = hipGetLastError();
    if (e != hipSuccess) return (int)e;

    int total_vec4 = (bsz * 1536) >> 2;
    if (residual && norm_w && norm_out) {
        hipLaunchKernelGGL((postgsu_add_rmsnorm_exact_1536_kernel<8, 256>), dim3(bsz), dim3(256), 0, st,
                           (const float*)part_scratch, (const __half*)residual, (const __half*)norm_w,
                           (__half*)out, (__half*)norm_out, total_vec4, eps);
        return (int)hipGetLastError();
    }

    hipLaunchKernelGGL((postgsu_reduce_vec4_kernel<8>), dim3((total_vec4 + 255) / 256), dim3(256), 0, st,
                       (const float*)part_scratch, (__half*)out, total_vec4);
    return (int)hipGetLastError();
}

int run_lm_head_k128(const void* x, const void* w, void* y, int m, hipStream_t st) {
    if (!x || !w || !y || m < 1 || m > 16) return (int)hipErrorInvalidValue;
    hipLaunchKernelGGL(lm_head_lds_k128_lb3_kernel, dim3(4748), dim3(128), 0, st,
                       (const _Float16*)x, (const _Float16*)w, (__half*)y, m);
    return (int)hipGetLastError();
}

} // extern "C"
