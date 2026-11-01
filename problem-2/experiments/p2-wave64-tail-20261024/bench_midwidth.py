import subprocess, re, json, fcntl, os

LOCK = "/root/private_data/p2-workspace-20261008/.p2-test.lock"
CAND = "/root/private_data/p2-wave64-tail-20261024/matched/candidate/build/matched_bench"
CTRL = "/root/private_data/p2-wave64-tail-20261024/matched/control/build/matched_bench"
CASES_DIR = "/root/private_data/p2-midwidth-feasibility-20261022/cases"
cases = ["wmh01_n260_mixed", "wmh11_n384_longtail", "wmh19_n508_mixed", "wmh24_n127_mixed", "et_dt03_n256_dense_sorted"]

fd = os.open(LOCK, os.O_CREAT | os.O_RDWR)
fcntl.flock(fd, fcntl.LOCK_EX)

def run_bench(bin_path, case):
    path = f"{CASES_DIR}/{case}.bin"
    out = subprocess.check_output([bin_path, "200", path], text=True)
    m = re.search(r"PRECISION\s+(\{.*?\})", out)
    if m:
        return float(json.loads(m.group(1))["candidate_ms"])
    return None

header = "%-30s %-14s %-14s %-10s" % ("CASE", "CONTROL (ms)", "CANDIDATE (ms)", "SPEEDUP")
print("=" * len(header))
print(header)
print("-" * len(header))
for case in cases:
    ctrl_times = []
    cand_times = []
    for _ in range(3):
        t_cand = run_bench(CAND, case)
        t_ctrl = run_bench(CTRL, case)
        if t_cand and t_ctrl:
            cand_times.append(t_cand)
            ctrl_times.append(t_ctrl)
    med_ctrl = sorted(ctrl_times)[len(ctrl_times)//2]
    med_cand = sorted(cand_times)[len(cand_times)//2]
    speedup = med_ctrl / med_cand if med_cand > 0 else 0
    row = "%-30s %-14.4f %-14.4f %-10.3fx" % (case, med_ctrl, med_cand, speedup)
    print(row)
print("=" * len(header))
