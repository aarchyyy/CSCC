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

// 384-block 64-byte coalesced LDS down_proj Split-K (GSU=8, B <= 4, 8 waves/SIMD, 0 spill)
__global__ __launch_bounds__(128, 4) void down_split8_lds_coalesced_kernel(
    const _Float16* __restrict__ x,
    const _Float16* __restrict__ w,
    float* __restrict__ part_out,
    int m)
{
    constexpr int K = 8960;
    constexpr int N_COLS = 1536;
    constexpr int S = 8;
    constexpr int loops = K / 32 / S; // 35

    const int pair_n = blockIdx.x; // 0..47
    const int tile0 = pair_n * 2;
    const int part = blockIdx.y;   // 0..7
    const int tid = threadIdx.x;   // 0..127
    const int wave = tid >> 6;     // 0 or 1
    const int lane = tid & 63;

    const int begin = start_chunk_const(tile0, 32, 32, 2, loops);

    __shared__ H4 s_w[32][9]; // 2,304 bytes (+1 H4 skew)
    __shared__ H4 s_x[16][9]; // 1,152 bytes (+1 H4 skew)

    const int load_r = tid >> 2;
    const int load_k8 = (tid & 3) * 2;
    const int x_r = tid >> 3;
    const int x_k4 = tid & 7;

    const int mmac_r = wave * 16 + (lane & 15);
    const int mmac_xr = lane & 15;
    const int mmac_k = lane >> 4;

    F4 acc = {0.0f, 0.0f, 0.0f, 0.0f};
    for (int it = 0; it < loops; ++it) {
        int kk = (part + ((it + begin) % loops) * S) * 32;
        const H4* wp = reinterpret_cast<const H4*>(w + (int64_t)(tile0 * 16 + load_r) * K + kk) + load_k8;
        H4 w0 = __builtin_nontemporal_load(wp + 0);
        H4 w1 = __builtin_nontemporal_load(wp + 1);
        H4 xv = {0, 0, 0, 0};
        if (x_r < m) {
            xv = *(reinterpret_cast<const H4*>(x + x_r * K + kk) + x_k4);
        }
        __syncthreads();
        s_w[load_r][load_k8 + 0] = w0;
        s_w[load_r][load_k8 + 1] = w1;
        s_x[x_r][x_k4] = xv;
        __syncthreads();

        H4 a0 = s_w[mmac_r][mmac_k];
        H4 b0 = s_x[mmac_xr][mmac_k];
        H4 a1 = s_w[mmac_r][mmac_k + 4];
        H4 b1 = s_x[mmac_xr][mmac_k + 4];
        acc = __builtin_amdgcn_mmac_f32_16x16x16f16(a0, b0, acc);
        acc = __builtin_amdgcn_mmac_f32_16x16x16f16(a1, b1, acc);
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

// 384-block double-buffered 2-tile X-sharing down_proj Split-K (GSU=8, B = 5..16, 0 spill)
template<int K, int N_COLS, int S>
__global__ __launch_bounds__(64, 5) void splitk_part_2tile_sharex_kernel(
    const _Float16* __restrict__ x,
    const _Float16* __restrict__ w,
    float* __restrict__ part_out,
    int m)
{
    constexpr int DEPTH_U = 32;
    constexpr int loops = K / DEPTH_U / S;
    const int pair_n = blockIdx.x; // 0..47
    const int tile0 = pair_n * 2;
    const int tile1 = tile0 + 1;
    const int part = blockIdx.y;   // 0..S-1
    const int lane = threadIdx.x;  // 0..63
    const int row_x = lane & 15;
    const int col0 = tile0 * 16 + (lane & 15);
    const int col1 = tile1 * 16 + (lane & 15);
    const int k_sub = (lane >> 4) * 4;
    const int begin = start_chunk_const(tile0, 32, 32, 2, loops);

    F4 acc0 = {0.0f, 0.0f, 0.0f, 0.0f};
    F4 acc1 = {0.0f, 0.0f, 0.0f, 0.0f};

    H4 bx0 = {0, 0, 0, 0}, bx1 = {0, 0, 0, 0};
    H4 aw0_0, aw0_1, aw1_0, aw1_1;
    {
        int kk = (part + begin * S) * 32 + k_sub;
        if (row_x < m) {
            bx0 = *reinterpret_cast<const H4*>(x + row_x * K + kk);
            bx1 = *reinterpret_cast<const H4*>(x + row_x * K + kk + 16);
        }
        aw0_0 = __builtin_nontemporal_load(reinterpret_cast<const H4*>(w + (int64_t)col0 * K + kk));
        aw0_1 = __builtin_nontemporal_load(reinterpret_cast<const H4*>(w + (int64_t)col0 * K + kk + 16));
        aw1_0 = __builtin_nontemporal_load(reinterpret_cast<const H4*>(w + (int64_t)col1 * K + kk));
        aw1_1 = __builtin_nontemporal_load(reinterpret_cast<const H4*>(w + (int64_t)col1 * K + kk + 16));
    }

    for (int it = 0; it < loops; ++it) {
        H4 nbx0 = {0, 0, 0, 0}, nbx1 = {0, 0, 0, 0};
        H4 naw0_0, naw0_1, naw1_0, naw1_1;
        if (it + 1 < loops) {
            int kkn = (part + ((it + 1 + begin) % loops) * S) * 32 + k_sub;
            if (row_x < m) {
                nbx0 = *reinterpret_cast<const H4*>(x + row_x * K + kkn);
                nbx1 = *reinterpret_cast<const H4*>(x + row_x * K + kkn + 16);
            }
            naw0_0 = __builtin_nontemporal_load(reinterpret_cast<const H4*>(w + (int64_t)col0 * K + kkn));
            naw0_1 = __builtin_nontemporal_load(reinterpret_cast<const H4*>(w + (int64_t)col0 * K + kkn + 16));
            naw1_0 = __builtin_nontemporal_load(reinterpret_cast<const H4*>(w + (int64_t)col1 * K + kkn));
            naw1_1 = __builtin_nontemporal_load(reinterpret_cast<const H4*>(w + (int64_t)col1 * K + kkn + 16));
        }
        acc0 = __builtin_amdgcn_mmac_f32_16x16x16f16(aw0_0, bx0, acc0);
        acc0 = __builtin_amdgcn_mmac_f32_16x16x16f16(aw0_1, bx1, acc0);
        acc1 = __builtin_amdgcn_mmac_f32_16x16x16f16(aw1_0, bx0, acc1);
        acc1 = __builtin_amdgcn_mmac_f32_16x16x16f16(aw1_1, bx1, acc1);
        if (it + 1 < loops) {
            bx0 = nbx0; bx1 = nbx1;
            aw0_0 = naw0_0; aw0_1 = naw0_1;
            aw1_0 = naw1_0; aw1_1 = naw1_1;
        }
    }

    float* dst_base = part_out + (int64_t)part * m * N_COLS;
    #pragma unroll
    for (int j = 0; j < 4; ++j) {
        int row = OUT_M(lane, j);
        if (row < m) {
            int c0 = tile0 * 16 + OUT_N(lane, j);
            int c1 = tile1 * 16 + OUT_N(lane, j);
            dst_base[row * N_COLS + c0] = acc0[j];
            dst_base[row * N_COLS + c1] = acc1[j];
        }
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

// 4-way batch-unrolled + row_shl DPP + nontemporal weight Gate+Up+SiLU Batch Kernel (44 VGPRs, 5 waves/SIMD, 0 spill)
__global__ __launch_bounds__(256, 2) void gate_up_gemv_silu_batch_dpp_kernel(
    const __half* __restrict__ x,
    const __half* __restrict__ w,
    __half* __restrict__ out,
    int m)
{
    constexpr int input_size = 1536;
    constexpr int inter = 8960;
    const int col = blockIdx.x;
    const int tid = threadIdx.x;
    const int wave = tid >> 6;
    const int lane = tid & 63;

    const _Float16* wg_p = reinterpret_cast<const _Float16*>(w + static_cast<int64_t>(col) * input_size + tid);
    const _Float16* wu_p = reinterpret_cast<const _Float16*>(w + static_cast<int64_t>(col + inter) * input_size + tid);
    const float wg0 = (float)__builtin_nontemporal_load(wg_p + 0 * 256);
    const float wu0 = (float)__builtin_nontemporal_load(wu_p + 0 * 256);
    const float wg1 = (float)__builtin_nontemporal_load(wg_p + 1 * 256);
    const float wu1 = (float)__builtin_nontemporal_load(wu_p + 1 * 256);
    const float wg2 = (float)__builtin_nontemporal_load(wg_p + 2 * 256);
    const float wu2 = (float)__builtin_nontemporal_load(wu_p + 2 * 256);
    const float wg3 = (float)__builtin_nontemporal_load(wg_p + 3 * 256);
    const float wu3 = (float)__builtin_nontemporal_load(wu_p + 3 * 256);
    const float wg4 = (float)__builtin_nontemporal_load(wg_p + 4 * 256);
    const float wu4 = (float)__builtin_nontemporal_load(wu_p + 4 * 256);
    const float wg5 = (float)__builtin_nontemporal_load(wg_p + 5 * 256);
    const float wu5 = (float)__builtin_nontemporal_load(wu_p + 5 * 256);

    __shared__ float s_gate[16][4];
    __shared__ float s_up[16][4];

    int b = 0;
    for (; b + 3 < m; b += 4) {
        const __half* x0 = x + (b + 0) * input_size + tid;
        const __half* x1 = x + (b + 1) * input_size + tid;
        const __half* x2 = x + (b + 2) * input_size + tid;
        const __half* x3 = x + (b + 3) * input_size + tid;
        float g0 = 0.0f, u0 = 0.0f, g1 = 0.0f, u1 = 0.0f;
        float g2 = 0.0f, u2 = 0.0f, g3 = 0.0f, u3 = 0.0f;

        #define STEP_GU_K(K_IDX, WG, WU) do { \
            float a0 = __half2float(x0[(K_IDX) * 256]); \
            float a1 = __half2float(x1[(K_IDX) * 256]); \
            float a2 = __half2float(x2[(K_IDX) * 256]); \
            float a3 = __half2float(x3[(K_IDX) * 256]); \
            g0 = fmaf(a0, WG, g0); u0 = fmaf(a0, WU, u0); \
            g1 = fmaf(a1, WG, g1); u1 = fmaf(a1, WU, u1); \
            g2 = fmaf(a2, WG, g2); u2 = fmaf(a2, WU, u2); \
            g3 = fmaf(a3, WG, g3); u3 = fmaf(a3, WU, u3); \
        } while (0)
        STEP_GU_K(0, wg0, wu0);
        STEP_GU_K(1, wg1, wu1);
        STEP_GU_K(2, wg2, wu2);
        STEP_GU_K(3, wg3, wu3);
        STEP_GU_K(4, wg4, wu4);
        STEP_GU_K(5, wg5, wu5);
        #undef STEP_GU_K

        g0 = wave64_sum_down_dpp(g0); u0 = wave64_sum_down_dpp(u0);
        g1 = wave64_sum_down_dpp(g1); u1 = wave64_sum_down_dpp(u1);
        g2 = wave64_sum_down_dpp(g2); u2 = wave64_sum_down_dpp(u2);
        g3 = wave64_sum_down_dpp(g3); u3 = wave64_sum_down_dpp(u3);
        if (lane == 0) {
            s_gate[b + 0][wave] = g0; s_up[b + 0][wave] = u0;
            s_gate[b + 1][wave] = g1; s_up[b + 1][wave] = u1;
            s_gate[b + 2][wave] = g2; s_up[b + 2][wave] = u2;
            s_gate[b + 3][wave] = g3; s_up[b + 3][wave] = u3;
        }
    }
    for (; b < m; ++b) {
        const __half* xb = x + b * input_size + tid;
        float g0 = 0.0f, u0 = 0.0f;
        float a0 = __half2float(xb[0 * 256]), a1 = __half2float(xb[1 * 256]);
        float a2 = __half2float(xb[2 * 256]), a3 = __half2float(xb[3 * 256]);
        float a4 = __half2float(xb[4 * 256]), a5 = __half2float(xb[5 * 256]);
        g0 = fmaf(a0, wg0, g0); u0 = fmaf(a0, wu0, u0);
        g0 = fmaf(a1, wg1, g0); u0 = fmaf(a1, wu1, u0);
        g0 = fmaf(a2, wg2, g0); u0 = fmaf(a2, wu2, u0);
        g0 = fmaf(a3, wg3, g0); u0 = fmaf(a3, wu3, u0);
        g0 = fmaf(a4, wg4, g0); u0 = fmaf(a4, wu4, u0);
        g0 = fmaf(a5, wg5, g0); u0 = fmaf(a5, wu5, u0);
        g0 = wave64_sum_down_dpp(g0);
        u0 = wave64_sum_down_dpp(u0);
        if (lane == 0) {
            s_gate[b][wave] = g0;
            s_up[b][wave]   = u0;
        }
    }
    __syncthreads();

    if (tid < m) {
        int r = tid;
        float g = (s_gate[r][0] + s_gate[r][1]) + (s_gate[r][2] + s_gate[r][3]);
        float u = (s_up[r][0] + s_up[r][1]) + (s_up[r][2] + s_up[r][3]);
        g = __half2float(__float2half_rn(g));
        u = __half2float(__float2half_rn(u));
        float silu = g / (1.0f + expf(-g));
        out[r * inter + col] = __float2half_rn(__half2float(__float2half_rn(silu)) * u);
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

int run_prefill_mlp_full(
    const void* x, const void* w_gate_up, const void* w_down,
    void* inter_scratch, void* out,
    int m, int gate_meta, int down_meta, hipStream_t st)
{
    if (!x || !w_gate_up || !w_down || !inter_scratch || !out || m < 2 || m > 64 ||
        ((gate_meta >> 24) & 15) != 1 || ((down_meta >> 24) & 15) != 8) {
        return (int)hipErrorInvalidValue;
    }
    hipLaunchKernelGGL(parallel_gate_up_silu_kernel, dim3((m + 15) / 16, 560), dim3(128), 0, st,
                       (const _Float16*)x, (const _Float16*)w_gate_up, (__half*)inter_scratch, m, gate_meta);
    hipError_t e = hipGetLastError();
    if (e != hipSuccess) return (int)e;

    hipLaunchKernelGGL((fast_proj_96wg_kernel<8960, 8>), dim3((m + 15) / 16, 96), dim3(512), 0, st,
                       (const _Float16*)inter_scratch, (const _Float16*)w_down, (__half*)out, m, down_meta);
    return (int)hipGetLastError();
}

int run_decode_attn_full(
    const void* x, const void* w_qkv, const void* b_qkv, const void* w_o,
    const void* cos_b, const void* sin_b, const void* positions, const void* slots,
    void* q_scratch, void* attn_scratch, void* k_cache2, void* v_cache2, void* out,
    int bsz, int max_cache_len, hipStream_t st)
{
    if (!x || !w_qkv || !w_o || !cos_b || !sin_b || !positions || !q_scratch || !attn_scratch ||
        !k_cache2 || !v_cache2 || !out || bsz < 1 || bsz > 16 || max_cache_len < 2 || max_cache_len > 1024) {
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

    hipLaunchKernelGGL((mmac_m1_fast_kernel<1536, 1536, 32, 4, 32, 32, 2>), dim3(1, 96), dim3(256), 0, st,
                       (const _Float16*)attn_scratch, (const _Float16*)w_o, (__half*)out, bsz);
    return (int)hipGetLastError();
}

int run_decode_mlp_full(
    const void* x, const void* w_gate_up, const void* w_down,
    void* inter_scratch, void* part_scratch, void* out, int bsz, hipStream_t st)
{
    if (!x || !w_gate_up || !w_down || !inter_scratch || !part_scratch || !out || bsz < 1 || bsz > 16) {
        return (int)hipErrorInvalidValue;
    }
    if (bsz == 1) {
        hipLaunchKernelGGL(gate_up_gemv_silu_single_dpp_kernel, dim3(8960), dim3(256), 0, st,
                           (const __half*)x, (const __half*)w_gate_up, (__half*)inter_scratch);
    } else {
        hipLaunchKernelGGL(gate_up_gemv_silu_batch_dpp_kernel, dim3(8960), dim3(256), 0, st,
                           (const __half*)x, (const __half*)w_gate_up, (__half*)inter_scratch, bsz);
    }
    hipError_t e = hipGetLastError();
    if (e != hipSuccess) return (int)e;

    if (bsz <= 4) {
        hipLaunchKernelGGL(down_split8_lds_coalesced_kernel, dim3(48, 8), dim3(128), 0, st,
                           (const _Float16*)inter_scratch, (const _Float16*)w_down, (float*)part_scratch, bsz);
    } else {
        hipLaunchKernelGGL((splitk_part_2tile_sharex_kernel<8960, 1536, 8>), dim3(48, 8), dim3(64), 0, st,
                           (const _Float16*)inter_scratch, (const _Float16*)w_down, (float*)part_scratch, bsz);
    }
    e = hipGetLastError();
    if (e != hipSuccess) return (int)e;

    int total_vec4 = (bsz * 1536) >> 2;
    hipLaunchKernelGGL((postgsu_reduce_vec4_kernel<8>), dim3((total_vec4 + 255) / 256), dim3(256), 0, st,
                       (const float*)part_scratch, (__half*)out, total_vec4);
    return (int)hipGetLastError();
}

} // extern "C"
