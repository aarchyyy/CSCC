#!/usr/bin/env python3
"""Build independent stage-2 candidates from the immutable p4 control.

No compiler or accelerator invocation. Refuse to overwrite generated files.
"""
from pathlib import Path
import difflib
import hashlib
import json

OUT = Path(__file__).resolve().parent
CONTROL = OUT.parent / "control" / "solution_template.hip"
source = CONTROL.read_text()
expected = "9ce92a56bc4fe9202508806f60088de052849bd2d506d3fa1f5125014d956f38"
assert hashlib.sha256(CONTROL.read_bytes()).hexdigest() == expected


def add4(acc, weight, dense, indent="        "):
    return "\n".join(f"{indent}{acc}.{c} += {weight} * {dense}.{c};" for c in "xyzw")


def adjacent_kernel(depth):
    name = f"csr_adjacent4_p{depth}"
    prefix = f"""
// Four adjacent scalar outputs; each component has its own bounds check.
// Base-pointer/row-stride alignment is deliberately not assumed.
__global__ void {name}(
    int M, int N, const int* __restrict__ rp, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    float* __restrict__ C) {{
    const size_t row = size_t(blockIdx.x) * Rows + threadIdx.y;
    const size_t first = (size_t(blockIdx.y) * Group + threadIdx.x) * 4;
    if (row >= size_t(M) || first >= size_t(N)) return;
    float acc[4] = {{}};
    const int end = rp[row + 1];
    int p = rp[row];
"""
    chunk = ""
    if depth > 1:
        chunk += f"    // Preserve each output's original p addition order.\n    for (; end - p >= {depth}; p += {depth}) {{\n"
        for t in range(depth):
            chunk += f"        const float w{t} = val[p + {t}];\n"
            chunk += f"        const size_t b{t} = size_t(ci[p + {t}]) * size_t(N);\n"
            chunk += f"        float dense{t}[4] = {{}};\n"
        chunk += "        #pragma unroll\n        for (int q = 0; q < 4; ++q) {\n            const size_t j = first + size_t(q);\n            if (j < size_t(N)) {\n"
        for t in range(depth):
            chunk += f"                dense{t}[q] = B[b{t} + j];\n"
        chunk += "            }\n        }\n        #pragma unroll\n        for (int q = 0; q < 4; ++q) {\n            if (first + size_t(q) < size_t(N)) {\n"
        for t in range(depth):
            chunk += f"                acc[q] += w{t} * dense{t}[q];\n"
        chunk += "            }\n        }\n    }\n"
    suffix = """    for (; p < end; ++p) {
        const float a = val[p];
        const size_t b = size_t(ci[p]) * size_t(N);
        #pragma unroll
        for (int q = 0; q < 4; ++q) {
            const size_t j = first + size_t(q);
            if (j < size_t(N)) acc[q] += a * B[b + j];
        }
    }
    #pragma unroll
    for (int q = 0; q < 4; ++q) {
        const size_t j = first + size_t(q);
        if (j < size_t(N)) C[row * size_t(N) + j] = acc[q];
    }
}
"""
    return name, prefix + chunk + suffix


def dual_step(t, indent="        "):
    # The two dense vectors are scoped to one CSR item; they do not span p items.
    step = f"{indent}{{\n{indent}    const float4 d0 = *reinterpret_cast<const float4*>(B + b{t} + j0);\n"
    step += f"{indent}    if (valid1) {{\n{indent}        const float4 d1 = *reinterpret_cast<const float4*>(B + b{t} + j1);\n"
    step += add4("acc0", f"w{t}", "d0", indent + "        ") + "\n"
    step += add4("acc1", f"w{t}", "d1", indent + "        ") + "\n"
    step += f"{indent}    }} else {{\n" + add4("acc0", f"w{t}", "d0", indent + "        ") + "\n"
    step += f"{indent}    }}\n{indent}}}\n"
    return step


def dual_kernel(mode):
    name = f"csr_dual4_{mode}"
    prefix = f"""
// Host dispatch guarantees aligned B/C and an N stride divisible by four.
// Each group is tested separately: every issued float4 is complete and aligned.
__global__ void {name}(
    int M, int N, const int* __restrict__ rp, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    float* __restrict__ C) {{
    const size_t row = size_t(blockIdx.x) * Rows + threadIdx.y;
    const size_t j0 = size_t(blockIdx.y) * (Group * 8) + size_t(threadIdx.x) * 4;
    const size_t j1 = j0 + Group * 4;
    if (row >= size_t(M) || j0 >= size_t(N)) return;
    const bool valid1 = j1 < size_t(N);
    float4 acc0{{0.f, 0.f, 0.f, 0.f}};
    float4 acc1{{0.f, 0.f, 0.f, 0.f}};
    const int end = rp[row + 1];
    int p = rp[row];
"""
    chunk = ""
    if mode in ("rollp2", "csrp2"):
        chunk = "    // Only two CSR addresses/weights are kept ahead.\n    for (; end - p >= 2; p += 2) {\n"
        for t in range(2):
            chunk += f"        const float w{t} = val[p + {t}];\n        const size_t b{t} = size_t(ci[p + {t}]) * size_t(N);\n"
        if mode == "csrp2":
            chunk += "        // Consume both output groups for p0, release dense values, then p1.\n"
            chunk += dual_step(0) + dual_step(1)
        else:
            chunk += "        // Consume a small column group before loading the other group.\n        {\n"
            for t in range(2):
                chunk += f"            const float4 d{t} = *reinterpret_cast<const float4*>(B + b{t} + j0);\n"
            for t in range(2):
                chunk += add4("acc0", f"w{t}", f"d{t}", "            ") + "\n"
            chunk += "        }\n        if (valid1) {\n"
            for t in range(2):
                chunk += f"            const float4 d{t} = *reinterpret_cast<const float4*>(B + b{t} + j1);\n"
            for t in range(2):
                chunk += add4("acc1", f"w{t}", f"d{t}", "            ") + "\n"
            chunk += "        }\n"
        chunk += "    }\n"
    tail = "    for (; p < end; ++p) {\n        const float w0 = val[p];\n        const size_t b0 = size_t(ci[p]) * size_t(N);\n"
    tail += dual_step(0)
    tail += "    }\n    *reinterpret_cast<float4*>(C + row * size_t(N) + j0) = acc0;\n    if (valid1) *reinterpret_cast<float4*>(C + row * size_t(N) + j1) = acc1;\n}\n"
    return name, prefix + chunk + tail


def launch(name, columns, helper):
    return f"""void {helper}(int M, int N, const int* rp, const int* ci,
        const float* val, const float* B, float* C, hipStream_t stream) {{
    const dim3 grid((size_t(M) + Rows - 1) / Rows,
                   (size_t(N) + {columns} - 1) / {columns});
    const dim3 block(Group, Rows);
    hipLaunchKernelGGL({name}, grid, block, 0, stream,
                       M, N, rp, ci, val, B, C);
}}
"""


def insert(kernel, helper):
    marker = "\n}\ntemplate<int Regs> void launch_registers"
    assert source.count(marker) == 1
    result = source.replace(marker, "\n" + kernel + marker, 1)
    marker = 'extern "C" void ns_spmm(int M'
    assert result.count(marker) == 1
    return result.replace(marker, helper + marker, 1)


generated = {}
for depth in (1, 2, 4):
    name, kernel = adjacent_kernel(depth)
    text = insert(kernel, launch(name, 128, "launch_adjacent4"))
    old = "else launch_registers<2>(M, N, rp, ci, val, B, C, stream);"
    assert text.count(old) == 1
    text = text.replace(old, "else launch_adjacent4(M, N, rp, ci, val, B, C, stream);")
    text = text.replace("    // Identical scalar dispatch and implementation to the measured adaptive.",
                        "    // Wide scalar path is unchanged; small-N fallback uses adjacent columns.")
    generated[f"adj4_p{depth}"] = (text, {
        "path": "N <= 256 after unchanged original float4 guard fails",
        "columns_per_thread": 4, "column_tile": 128,
        "csr_chunk": depth, "dense_vectors": False,
        "unchanged": ["aligned N<=256 divisible-by-four float4+p4", "N>256 Regs8"],
    })

for mode in ("p1", "rollp2", "csrp2"):
    name, kernel = dual_kernel(mode)
    text = insert(kernel, launch(name, 256, "launch_dual4"))
    marker = "    // Identical scalar dispatch and implementation to the measured adaptive."
    assert text.count(marker) == 1
    guard = """    if (N > 256 && N % 4 == 0 && aligned) {
        launch_dual4(M, N, rp, ci, val, B, C, stream);
        return;
    }
"""
    text = text.replace(marker, guard + marker)
    generated[f"dual4_{mode}"] = (text, {
        "path": "N>256 && N%4==0 && B/C base addresses 16-byte aligned",
        "columns_per_thread": 8, "column_tile": 256,
        "csr_chunk": 1 if mode == "p1" else 2,
        "dense_vectors": True,
        "dense_schedule": {"p1": "two groups for one CSR item", "rollp2": "two p items for first group, then second group", "csrp2": "two CSR addresses/weights preloaded, each p item consumed separately"}[mode],
        "unchanged": ["all N<=256 paths", "wide odd/non-multiple-of-four widths", "wide offset base pointers"],
    })

manifest = {
    "control_sha256": expected, "control_file": "../control/solution_template.hip",
    "candidate_count": len(generated), "shared": {
        "group": 32, "rows": 8, "threads": 256, "arithmetic": "fp32, original per-output p order",
        "addressing": "size_t row, column and B/C offsets", "stream": "caller supplied",
        "state": "none", "allocations": "none", "scratch": "none", "fused_mask": "unchanged unimplemented optional interface",
        "validation_status": "source audit only; no compilation or GPU evidence",
    }, "candidates": {},
}
paths = [OUT / "stage2-manifest.json"]
for key in generated:
    paths += [OUT / f"{key}.hip", OUT / f"{key}.diff"]
assert not any(path.exists() for path in paths), "Refuse to overwrite a frozen candidate"
for key, (text, info) in generated.items():
    candidate = OUT / f"{key}.hip"
    candidate.write_text(text)
    delta = "".join(difflib.unified_diff(source.splitlines(True), text.splitlines(True), fromfile="p4_control.hip", tofile=f"{key}.hip"))
    (OUT / f"{key}.diff").write_text(delta)
    info.update({"file": candidate.name, "sha256": hashlib.sha256(candidate.read_bytes()).hexdigest(), "diff_file": f"{key}.diff", "diff_sha256": hashlib.sha256(delta.encode()).hexdigest()})
    manifest["candidates"][key] = info
(OUT / "stage2-manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
print(json.dumps({key: value["sha256"] for key, value in manifest["candidates"].items()}, indent=2))
