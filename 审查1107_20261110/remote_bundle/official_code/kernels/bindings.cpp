// bindings.cpp —— pybind11 封装，将 .hip 内核暴露给 PyTorch
// 通过 torch.utils.cpp_extension.load 编译（ROCm/DCU 环境自动使用 hipcc）。
#include <torch/extension.h>
#include <ATen/cuda/CUDAContext.h>
#include <hip/hip_runtime.h>

// .hip 文件中声明的 extern "C" 入口
extern "C" {
    void rmsnorm_fwd(void* out, const void* inp, const void* residual,
                     const void* weight, int rows, int cols, float eps,
                     int has_residual, hipStream_t stream);
    void rope_fwd(void* q, void* k, const void* pos, int seq, int nhead,
                  int nkv_head, int dim, float theta_base, hipStream_t stream);
    void silu_mul_fwd(const void* gate, const void* up, void* out,
                      int n, hipStream_t stream);
}

static hipStream_t cur_stream() {
    return at::cuda::getCurrentHIPStream();
}

// y = rmsnorm(x + residual) * weight
torch::Tensor rmsnorm(torch::Tensor x, torch::Tensor weight,
                      c10::optional<torch::Tensor> residual, double eps) {
    TORCH_CHECK(x.is_cuda() && x.scalar_type() == torch::kHalf, "x 必须为 CUDA fp16");
    TORCH_CHECK(x.is_contiguous(), "x 必须连续");
    auto out = torch::empty_like(x);
    bool has_res = residual.has_value() && residual->defined();
    rmsnorm_fwd(out.data_ptr(), x.data_ptr(),
                has_res ? residual->data_ptr() : nullptr,
                weight.data_ptr(),
                (int)x.size(0), (int)x.size(1), (float)eps,
                has_res ? 1 : 0, cur_stream());
    return out;
}

// 对 Q/K 做 RoPE 原地旋转，pos 为 [seq] 的 int32 位置索引
void rope(torch::Tensor q, torch::Tensor k, torch::Tensor pos,
          int nhead, int nkv_head, double theta_base) {
    TORCH_CHECK(q.is_cuda() && q.scalar_type() == torch::kHalf);
    TORCH_CHECK(k.is_cuda() && k.scalar_type() == torch::kHalf);
    rope_fwd(q.data_ptr(), k.data_ptr(), pos.data_ptr<int>(),
             (int)q.size(0), nhead, nkv_head, (int)q.size(2),
             (float)theta_base, cur_stream());
}

// out = silu(gate) * up
torch::Tensor silu_mul(torch::Tensor gate, torch::Tensor up) {
    TORCH_CHECK(gate.is_cuda() && gate.scalar_type() == torch::kHalf);
    TORCH_CHECK(up.sizes() == gate.sizes(), "gate 与 up 形状一致");
    auto out = torch::empty_like(gate);
    silu_mul_fwd(gate.data_ptr(), up.data_ptr(), out.data_ptr(),
                 (int)gate.numel(), cur_stream());
    return out;
}

PYBIND11_MODULE(TORCH_EXTENSION_NAME, m) {
    m.def("rmsnorm", &rmsnorm, "融合 RMSNorm（可选残差）");
    m.def("rope", &rope, "融合 RoPE（GQA 感知）");
    m.def("silu_mul", &silu_mul, "融合 silu(gate)*up");
}
