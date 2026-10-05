"""Generate isolated full-column/full-row specializations from the frozen control."""
from pathlib import Path
import hashlib
import json

root = Path(__file__).resolve().parents[1]
source = (root / "control/solution_template.hip").read_text()

def function(name):
    start = source.index("__global__ void " + name + "(")
    brace = source.index("{", start)
    depth = 1
    end = brace + 1
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[start:end]

v = function("csr_vector4_tile").replace("csr_vector4_tile(", "csr_vector4_full(")
v = v.replace("if (row >= size_t(M) || j >= size_t(N)) return;",
              "if constexpr (!FullRows) { if (row >= size_t(M)) return; }")
d = function("csr_dual4_p1").replace("csr_dual4_p1(", "csr_dual4_full(")
d = d.replace("if (row >= size_t(M) || j0 >= size_t(N)) return;",
              "if constexpr (!FullRows) { if (row >= size_t(M)) return; }")
d = d.replace("const bool valid1 = j1 < size_t(N);", "constexpr bool valid1 = true;")
extra = "\n// Full-column specialization: host guarantees N%128 or N%256 and exact grid.\n"
extra += "template<bool FullRows>\n" + v + "\n\ntemplate<bool FullRows>\n" + d + "\n"
anchor = "\n}\ntemplate<int Regs> void launch_registers"
assert source.count(anchor) == 1
base = source.replace(anchor, extra + anchor)

def dispatch(small, wide, rows):
    snippets = []
    for active, tile, upper, kernel in [(small, 128, "N <= 256", "csr_vector4_full"),
                                        (wide, 256, "N > 256", "csr_dual4_full")]:
        if not active:
            continue
        launch = f"hipLaunchKernelGGL(({kernel}<false>), grid, block, 0, stream, M, N, rp, ci, val, B, C);"
        if rows:
            launch = f"if (M % Rows == 0) hipLaunchKernelGGL(({kernel}<true>), grid, block, 0, stream, M, N, rp, ci, val, B, C);\n        else " + launch
        snippets.append(f"""
    if ({upper} && N % {tile} == 0 && aligned) {{
        const dim3 grid((size_t(M)+Rows-1)/Rows, size_t(N)/{tile});
        const dim3 block(Group, Rows);
        {launch}
        return;
    }}
""")
    return "".join(snippets)

host_anchor = "    if (N <= 256 && N % 4 == 0 && aligned) {"
assert base.count(host_anchor) == 1
meta = {}
for name, small, wide, rows in [("fullcols_small", True, False, False),
                                 ("fullcols_wide", False, True, False),
                                 ("fullcols_both", True, True, False),
                                 ("fullcols_fullrows", True, True, True)]:
    out = base.replace(host_anchor, dispatch(small, wide, rows) + host_anchor)
    path = root / "candidates" / (name + ".hip")
    with path.open("x") as f:
        f.write(out)
    meta[name] = {"sha256": hashlib.sha256(out.encode()).hexdigest(),
                  "full_small": small, "full_wide": wide, "full_rows": rows}
with (root / "candidates/fullcols-manifest.json").open("x") as f:
    json.dump(meta, f, indent=2)
    f.write("\n")
print(json.dumps(meta, indent=2))
