#!/usr/bin/env python3
"""Require all 18 public correctness cases before six static 200-iteration runs."""
import argparse
from pathlib import Path
import re

from repro_common import (ROOT, build_target, checked_command, data_inventory,
                          environment_commands, new_output, public_data,
                          require, source_inventory, write_json)


def check_correctness(log, expected):
    summaries = re.findall(r"正确性汇总:\s*(\d+)/(\d+)\s*通过", log)
    require(summaries == [(str(expected), str(expected))], "correctness summary is missing or incomplete")
    require(len(re.findall(r"正确性:\s*PASS\b", log)) == expected and not re.search(r"正确性:\s*FAIL\b", log),
            "individual correctness PASS count differs")
    require(len(re.findall(r"^\[case\] ", log, re.MULTILINE)) == expected, "public case count differs")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, required=True, help="external official directory: six static and eight dynamic .bin files")
    parser.add_argument("--out", type=Path, help="must not exist; default unique temporary directory")
    parser.add_argument("--jobs", type=int, default=2)
    args = parser.parse_args()
    require(args.jobs > 0, "--jobs must be positive")
    sources = source_inventory()
    base, static, dynamic = public_data(args.data_dir)
    data = data_inventory(base, static + dynamic)
    out = new_output(args.out, "public")
    records = []
    result = dict(schema_version=1, source_sha256=sources, data_dir=str(base), data=data,
                  expected_correctness=dict(builtins=4, static=6, dynamic=8, total=18), benchmark_iters=200)
    try:
        environment_commands(out, records)
        executable, build = build_target(out, "final", ROOT / "测试代码/solution_template.hip", "test_spmm", records, args.jobs)
        result["build"] = build
        check_correctness(checked_command(out, "correct-builtins", [executable, "--correctness-only"], records), 4)
        for index, path in enumerate(static + dynamic):
            log = checked_command(out, f"correct-file-{index:02d}", [executable, "--correctness-only", path], records)
            check_correctness(log, 1)
        result["correctness_passed"] = 18
        for index, path in enumerate(static):
            log = checked_command(out, f"bench-static-{index:02d}", [executable, "--bench", path, "--iters", 200], records)
            require(len(re.findall(r"性能:\s*ns_spmm=", log)) == 1, "missing original static benchmark output")
        require(data_inventory(base, static + dynamic) == data, "external data changed during run")
        require(source_inventory() == sources, "bundled sources changed during run")
        result.update(status="PASS", static_benchmark_processes=6)
        print(f"PUBLIC PASS 18/18; static bench 6 x 200 iterations\nEVIDENCE {out}")
    except Exception as error:
        result.update(status="FAIL", error=str(error))
        raise
    finally:
        result["commands"] = records
        write_json(out / "public-evidence.json", result)


if __name__ == "__main__":
    main()
