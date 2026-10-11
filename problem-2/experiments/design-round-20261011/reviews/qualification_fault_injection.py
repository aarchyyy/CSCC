#!/usr/bin/env python3
"""Local temporary-copy parser controls; original evidence is never modified."""
import argparse
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile

ROUND = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("independent_matched", Path(__file__).with_name("analyze_qualification.py"))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def alter_one(lines, prefix, transform):
    out = list(lines)
    index = next(i for i, line in enumerate(out) if line.startswith(prefix + " "))
    record = json.loads(out[index][len(prefix) + 1:])
    transform(record)
    out[index] = prefix + " " + json.dumps(record)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("--out", type=Path, default=ROUND / "reviews/qualification-parser-negative-controls.json")
    args = parser.parse_args()
    original = args.log.read_text().splitlines()
    original_sha = hashlib.sha256(args.log.read_bytes()).hexdigest()
    first_case = next(json.loads(x[len("PRECISION "):])["file"] for x in original if x.startswith("PRECISION "))
    variants = {"unmodified_control": original}
    variants["drop_whole_case_all_processes"] = [x for x in original if not (
        x.startswith(("PRECISION ", "MATCHED_POSTCHECK ")) and json.loads(x.partition(" ")[2])["file"] == first_case)]
    variants["drop_all_postchecks"] = [x for x in original if not x.startswith("MATCHED_POSTCHECK ")]
    variants["drop_all_wrapper_success_markers"] = [x for x in original if x != "MATCHED_ALL_DATASETS_PASSED"]
    variants["drop_qualification_success"] = [x for x in original if x != "QUALIFICATION_PASS"]
    variants["duplicate_qualification_success"] = original + ["QUALIFICATION_PASS"]
    duplicate = list(original)
    index = next(i for i, line in enumerate(duplicate) if line.startswith("PRECISION "))
    duplicate.insert(index + 1, duplicate[index])
    variants["duplicate_precision_row"] = duplicate
    variants["wrong_iterations"] = alter_one(original, "PRECISION", lambda x: x.update(iters=199))
    variants["negative_time"] = alter_one(original, "PRECISION", lambda x: x.update(candidate_ms=-1))
    variants["nan_time"] = alter_one(original, "PRECISION", lambda x: x.update(candidate_ms=float("nan")))
    variants["old_precision_scope"] = alter_one(original, "PRECISION", lambda x: x.update(mode="old_precision_mode"))
    variants["nonnull_naive_baseline"] = alter_one(original, "PRECISION", lambda x: x.update(baseline_ms=1.0))
    variants["finite_false_with_pass_true"] = alter_one(original, "MATCHED_POSTCHECK", lambda x: x.update(finite=False))
    variants["guards_false_with_pass_true"] = alter_one(original, "MATCHED_POSTCHECK", lambda x: x.update(guards=False))
    variants["error_above_tolerance_with_pass_true"] = alter_one(original, "MATCHED_POSTCHECK", lambda x: x.update(max_error=x["tolerance"] + 1))
    variants["inflated_checker_tolerance"] = alter_one(original, "MATCHED_POSTCHECK", lambda x: x.update(tolerance=10.0))
    variants["wrong_warmups"] = alter_one(original, "MATCHED_MODE", lambda x: x.update(warmups=6))
    variants["naive_baseline_timed"] = alter_one(original, "MATCHED_MODE", lambda x: x.update(naive_baseline_timed=True))
    variants["process_exit_nonzero"] = alter_one(original, "QUALIFY_PROCESS_END", lambda x: x.update(exit_code=1))
    variants["process_end_wrong_version"] = alter_one(original, "QUALIFY_PROCESS_END", lambda x: x.update(version="not_the_active_version"))
    variants["wrong_begin_order"] = alter_one(original, "QUALIFY_PROCESS_BEGIN", lambda x: x.update(order=1))
    variants["wrong_source_sha"] = alter_one(original, "QUALIFY_PROCESS_BEGIN", lambda x: x["receipt"].update(source_sha256="0" * 64))
    variants["wrong_binary_sha"] = alter_one(original, "QUALIFY_PROCESS_BEGIN", lambda x: x["receipt"].update(binary_sha256="0" * 64))
    variants["wrong_cmake_sha"] = alter_one(original, "QUALIFY_PROCESS_BEGIN", lambda x: x["receipt"].update(cmake_sha256="0" * 64))

    def unsafe_normalization(record):
        receipt = record["receipt"]
        unsafe = "\n".join(x for x in receipt["flags"].splitlines() if not x.startswith("HIP_INCLUDES"))
        receipt["compile_flags_sha256"] = hashlib.sha256(unsafe.encode()).hexdigest()
    variants["arbitrary_include_removal_normalization"] = alter_one(original, "QUALIFY_PROCESS_BEGIN", unsafe_normalization)
    variants["printed_plan_wrong_input_sha"] = alter_one(original, "QUALIFICATION_PLAN", lambda x: x["cases"][0].update(sha256="0" * 64))
    variants["orchestrator_exit_nonzero"] = original
    results = {}
    builds = module.recorded_build_receipts()
    with tempfile.TemporaryDirectory(prefix="p2-matched-evidence-controls-") as tmp:
        for name, lines in variants.items():
            folder = Path(tmp) / name
            folder.mkdir()
            log = folder / "run.log"
            log.write_text("\n".join(lines) + "\n")
            (folder / "command.sh").write_bytes((args.log.parent / "command.sh").read_bytes())
            (folder / "exit-code.txt").write_text("1\n" if name == "orchestrator_exit_nonzero" else "0\n")
            try:
                report = module.audit(log, builds=builds)
                accepted, reason = True, report["status"]
            except (ValueError, KeyError, OSError, SyntaxError, json.JSONDecodeError) as error:
                accepted, reason = False, str(error)
            expected = name == "unmodified_control"
            if accepted != expected:
                raise RuntimeError("Unexpected control outcome: " + name + " " + reason)
            results[name] = dict(accepted=accepted, expected=expected, result=reason)
    if hashlib.sha256(args.log.read_bytes()).hexdigest() != original_sha:
        raise RuntimeError("Original evidence changed during local audit")
    output = dict(status="QUALIFICATION_PARSER_CONTROLS_PASS", original_log=str(args.log),
                  original_sha256=original_sha, audit_scope="local parser only; not GPU numerical negative control",
                  control_count=len(results), parser_sha256=hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest(),
                  controls=results)
    args.out.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({k: output[k] for k in ("status", "control_count", "original_sha256", "audit_scope")}))


if __name__ == "__main__":
    main()
