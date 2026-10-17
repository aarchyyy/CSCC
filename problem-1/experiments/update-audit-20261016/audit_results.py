#!/usr/bin/env python3
"""Independently audit a fetched update-audit experiment; no GPU or torch.

Usage: python3 audit_results.py --root remote-evidence --out results-audit.json
The evidence root must retain remote relative paths: logs/, evidence/, data/,
remote-input-manifest.json, and the small source files enumerated by its files.
Original remote model/original paths are not reread locally; the remote runner's
postflight assertion is retained as an attestation, not a second local hash.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import statistics
import sys

HERE = Path(__file__).resolve().parent
METRICS = ("ttft_ms", "tpot_ms", "prefill_tokens_per_sec", "decode_tokens_per_sec")
LOWER_BETTER = {"ttft_ms", "tpot_ms"}
EXPECTED_ORDER = ["dump-standard-reference", "frozen-legacy-gate", "frozen-standard-gate",
                  "adapted-full-output-gate", "baseline-trial-1", "adapted-trial-1",
                  "adapted-trial-2", "baseline-trial-2", "baseline-trial-3", "adapted-trial-3"]


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class Audit:
    def __init__(self, root):
        self.root = root
        self.report = {"status": "RUNNING", "evidence_root": str(root), "checks": [],
                       "artifact_sha256": {}, "auditor_sha256": sha(Path(__file__)),
                       "scope": "Independent local evidence audit; no new GPU execution"}

    def require(self, condition, label, details=None):
        self.report["checks"].append(dict(name=label, passed=bool(condition), details=details))
        if not condition:
            raise AssertionError(label + (": " + repr(details) if details is not None else ""))

    def path(self, relative):
        path = self.root / relative
        self.require(path.is_file(), "artifact exists: " + str(relative))
        self.report["artifact_sha256"][str(relative)] = sha(path)
        return path

    def read(self, relative):
        return json.loads(self.path(relative).read_text())

    def check_number(self, value, label, positive=False):
        self.require(type(value) in (int, float) and math.isfinite(value)
                     and (value > 0 if positive else value >= 0), label, repr(value))

    def rows(self, item, label, expected_count=None):
        rows = item["rows"]
        self.require(isinstance(rows, list) and len(rows) == len(item["prompts"]), label + " row/prompt count")
        if expected_count is not None:
            self.require(len(rows) == expected_count, label + " expected row count", len(rows))
        count = item.get("max_new_tokens", 128)
        for index, row in enumerate(rows):
            self.require(isinstance(row["tokens"], list) and len(row["tokens"]) <= count
                         and all(type(token) is int for token in row["tokens"]), label + f"[{index}] token structure")
            self.require(type(row["prompt_len"]) is int and row["prompt_len"] > 0, label + f"[{index}] prompt length")
            for key in ("ttft_s", "total_s"):
                self.check_number(row[key], label + f"[{index}] finite {key}")
            self.require(row["total_s"] >= row["ttft_s"], label + f"[{index}] total covers TTFT")
        return rows

    def compare_rows(self, actual, expected, label):
        self.require(len(actual) == len(expected), label + " row count")
        for index, (left, right) in enumerate(zip(actual, expected)):
            self.require(left["tokens"] == right["tokens"] and left["prompt_len"] == right["prompt_len"],
                         label + f"[{index}] complete token and prompt-length equality")

    @staticmethod
    def trimmed(tokens, eos):
        return tokens[:tokens.index(eos) + 1] if eos is not None and eos in tokens else tokens

    def correctness(self, reference, rows, eos):
        self.require(len(reference) == len(rows) == 10, "correctness independently checks all 10 rows")
        matched, mismatches = 0, []
        for index, (expected, row) in enumerate(zip(reference, rows)):
            expected, actual = self.trimmed(expected, eos), self.trimmed(row["tokens"], eos)
            if expected == actual:
                matched += 1
            else:
                first = next((i for i, pair in enumerate(zip(expected, actual)) if pair[0] != pair[1]),
                             min(len(expected), len(actual)))
                mismatches.append(dict(sample_index=index, first_token_index=first,
                    expected=expected[first] if first < len(expected) else None,
                    actual=actual[first] if first < len(actual) else None,
                    reference_length=len(expected), generated_length=len(actual)))
        return dict(matched=matched, total=10, match_rate=matched / 10, first_mismatches=mismatches)

    def audit_gate(self, mode, reference):
        gate = self.read(f"evidence/gates-{mode}.json")
        expected_status = {"frozen-legacy": "EXPECTED_LEGACY_INCOMPATIBLE",
                           "frozen-standard": "FROZEN_STANDARD_DYNAMIC_A10_PASS",
                           "adapted": "ADAPTED_ALL_CORRECTNESS_GATES_PASS"}[mode]
        self.require(gate["mode"] == mode and gate["status"] == expected_status, mode + " final status")
        self.require(gate["runner_closed"] is True, mode + " runner closed")
        self.require(gate["sources_data_reference_unchanged"] is True
                     and gate["source_sha256_before"] == gate["source_sha256_after"], mode + " source/data/reference hashes unchanged")
        self.require(bool(gate["checks"]) and all(row["passed"] is True for row in gate["checks"]), mode + " every recorded gate passes")
        for relative, digest in gate["source_sha256_before"].items():
            self.require(sha(self.path(relative)) == digest, mode + " locally fetched source matches gate: " + relative)
        self.require(gate["reference_metadata"] == reference["metadata"], mode + " same standard reference metadata")
        a_rows = self.rows(gate["results"]["A10_single"], mode + " A10", 10)
        computed = self.correctness(reference["tokens"], a_rows, reference.get("eos_token_id"))
        self.require(gate["A_correctness"] == computed, mode + " A correctness independently recomputed", computed)
        expected_semantics = "legacy_baseline" if mode == "frozen-legacy" else "standard"
        self.require(gate["setup"]["semantics"] == expected_semantics, mode + " selected semantics")
        self.require(computed["matched"] < 10 if mode == "frozen-legacy" else computed["matched"] == 10,
                     mode + " expected compatibility observation")
        self.check_number(gate["runner_initialization_s"], mode + " finite initialization", positive=True)
        self.check_number(gate["elapsed_s"], mode + " finite gate elapsed", positive=True)
        if mode != "adapted":
            self.require(gate.get("pool_closed") is None and gate["setup"]["pool_setup"] is None,
                         mode + " audited without graphs")
            return dict(status=gate["status"], correctness=computed, initialization_s=gate["runner_initialization_s"])

        self.require(gate["pool_closed"] is True, "adapted pool closed")
        setup = gate["setup"]
        self.require(setup["prefix_prefill_graph"] is True and setup["pool_setup"]["lanes"] == 2,
                     "adapted standard two-lane prefill graph setup")
        owners = setup["owners"]
        self.require(len(owners) == 2 and len({row["owner_thread_id"] for row in owners}) == 2
                     and all(row["owner_thread_id"] == row["prefill_owner_thread_id"]
                             and row["capacity"] == 192 and row["decode_shapes"] == 191
                             and row["prefill_shapes"] == 64 for row in owners), "adapted exact retained owners and shape counts")
        results = gate["results"]
        expected_labels = {"A10_single", "B10_batch", "B10_dynamic_single", "C3x256_public", "C3x256_dynamic_single",
                           "prefill_width64_65", "width64_65_dynamic", "capacity192_count3", "capacity192_count3_dynamic",
                           "capacity192_count4", "capacity192_count4_dynamic", "mixed_repeated", "mixed_repeated_dynamic",
                           "owner_swap_dynamic", "owner_swap_forward", "owner_swap_reversed", "eos_prefill_probe",
                           "forced_prefill_eos_public", "forced_prefill_eos_dynamic"}
        expected_labels |= {f"short_count{count}{suffix}" for count in (0, 1, 3, 16) for suffix in ("", "_dynamic")}
        self.require(set(results) == expected_labels, "adapted complete expected result-label set", sorted(results))
        validated = {label: self.rows(item, label) for label, item in results.items()}
        pairs = [("B10_batch", "B10_dynamic_single"), ("C3x256_public", "C3x256_dynamic_single"),
                 ("prefill_width64_65", "width64_65_dynamic"), ("mixed_repeated", "mixed_repeated_dynamic"),
                 ("forced_prefill_eos_public", "forced_prefill_eos_dynamic")]
        pairs += [(f"capacity192_count{count}", f"capacity192_count{count}_dynamic") for count in (3, 4)]
        pairs += [(f"short_count{count}", f"short_count{count}_dynamic") for count in (0, 1, 3, 16)]
        for left, right in pairs:
            self.compare_rows(validated[left], validated[right], left + " versus dynamic")
        self.compare_rows(validated["owner_swap_forward"], validated["owner_swap_dynamic"], "forward owner order")
        self.compare_rows(validated["owner_swap_reversed"], validated["owner_swap_dynamic"][::-1], "reversed owner order")
        self.require(len(validated["B10_batch"]) == 10 and len(validated["C3x256_public"]) == 3,
                     "adapted B10 and C3 result counts")
        self.require(all(len(row["tokens"]) == 256 for row in validated["C3x256_public"]), "C3 complete 256-token outputs")
        self.require(gate["synthetic_prompt_widths"] == {"width64": 64, "width65": 65, "width190": 190}, "exact synthetic prompt widths")
        stats = results["prefill_width64_65"]["last_batch_stats"]
        self.require(stats.get("graph_requests") == 2 and stats.get("prefill_graph_requests") == 1
                     and stats.get("prefill_eager_requests") == 1, "64/65 graph/eager dispatch")
        for count, expected_graph in ((3, 1), (4, 0)):
            stats = results[f"capacity192_count{count}"]["last_batch_stats"]
            self.require(stats.get("graph_requests") == expected_graph
                         and stats.get("dynamic_single_requests") == 1 - expected_graph, f"capacity count{count} dispatch")
        stats = results["C3x256_public"]["last_batch_stats"]
        self.require(stats.get("dynamic_single_requests") == 3 and stats.get("graph_requests") == 0, "C3 singleton fallback dispatch")
        for label in ("owner_swap_forward", "owner_swap_reversed"):
            stats = results[label]["last_batch_stats"]
            self.require(stats.get("graph_requests") == 2 and stats.get("graph_lanes") == 2, label + " exercises both lanes")
        eos = gate["forced_eos"]
        self.require(eos["restored"] is True and eos["original"] == reference["eos_token_id"], "forced EOS restored")
        self.require(all(row["tokens"] == [eos["temporary"]] for label in ("forced_prefill_eos_public", "forced_prefill_eos_dynamic")
                         for row in validated[label]), "first-token EOS included and no extra output")
        self.require(all(not row["tokens"] and row["ttft_s"] == row["total_s"] == 0
                         for label in ("short_count0", "short_count0_dynamic") for row in validated[label]), "count0 exact empty zero-time return")
        return dict(status=gate["status"], correctness=computed, complete_comparisons=len(pairs) + 2,
                    initialization_s=gate["runner_initialization_s"], owners=owners,
                    memory_after_gates=gate["memory_after_gates"])

    def idle(self, snapshot, label):
        output = snapshot["smi"]
        utilization = re.findall(r"(?:HCU|DCU|GPU) use \(\%\):\s*([\d.]+)", output)
        memory = re.findall(r"vram Total Used Memory \(MiB\):\s*(\d+)", output)
        self.require(len(utilization) == len(memory) == 1 and float(utilization[0]) <= 5
                     and int(memory[0]) <= 256, label + " idle snapshot", dict(use=utilization, memory=memory))

    def run(self):
        manifest = self.read("remote-input-manifest.json")
        local_expected = json.loads((HERE / "input-manifest.json").read_text())
        self.require(all(manifest["files"].get(key) == value for key, value in local_expected.items()),
                     "remote manifest agrees with pre-upload local source hashes")
        for relative, digest in manifest["files"].items():
            self.require(sha(self.path(relative)) == digest, "fetched protected file SHA: " + relative)
        protected = self.read("protected-original-expected.json")
        self.require(manifest["original"] == protected["original"] and manifest["model"] == protected["model"],
                     "remote protected original/model map agrees with pre-upload expectations")
        execution = self.read("logs/execution.json")
        self.require(execution["status"] == "UPDATED_STANDARD_FULL_GATES_AND_THREE_FULL_EVALUATOR_PAIRS_PASS"
                     and execution["protected_postflight"] == "PASS" and execution["trials"] == 3, "remote final/postflight status")
        self.require([step["label"] for step in execution["steps"]] == EXPECTED_ORDER, "preregistered complete execution order")
        self.idle(execution["before"], "experiment start")
        self.idle(execution["after"], "experiment finish")
        for step in execution["steps"]:
            self.require(step["status"] == "PASS" and step["returncode"] == 0, step["label"] + " exit zero")
            self.check_number(step["process_wall_s"], step["label"] + " finite process wall", positive=True)
            self.idle(step["idle_before"], step["label"])
        reference = self.read("data/dataset_A_reference.json")
        self.require(sha(self.root / "data/dataset_A_reference.json") == execution["new_reference_sha256"], "new reference SHA matches execution")
        metadata = reference["metadata"]
        self.require(metadata["schema_version"] == 2 and metadata["generator"] == "transformers.generate.pure_greedy.v2"
                     and metadata["max_new_tokens"] == 128 and metadata["dtype"] == "float16", "standard pure-greedy schema2 reference")
        self.require(metadata == execution["new_reference_metadata"] and len(reference["tokens"]) == 10, "reference metadata and row count")
        self.require(metadata["dataset_sha256"] == sha(self.path("data/dataset_A_correctness.jsonl")), "reference bound to fetched dataset A")
        self.report["reference_metadata"] = metadata
        self.report["gates"] = {mode: self.audit_gate(mode, reference) for mode in ("frozen-legacy", "frozen-standard", "adapted")}
        measurements = {mode: [] for mode in ("baseline", "adapted")}
        steps = {step["label"]: step for step in execution["steps"]}
        for mode in measurements:
            for trial in range(1, 4):
                label = f"{mode}-trial-{trial}"
                result_path = f"logs/{label}-results.json"
                result = self.read(result_path)
                step = steps[label]
                self.require(step["result"] == result and step["result_sha256"] == sha(self.root / result_path), label + " result object and hash bound")
                correct = result["correctness"]
                self.require(result["team"] == mode and result["model"] == reference["model"],
                             label + " expected submission and unified model")
                self.require(correct["matched"] == correct["total"] == 10 and correct["match_rate"] == 1.0
                             and not correct.get("first_mismatches") and result["kv_cache_oom"] is False, label + " A10 and no C OOM")
                perf = result["performance"]
                self.require(perf["batch_size"] == 10, label + " batch count10")
                for metric in METRICS:
                    self.check_number(perf[metric], label + " finite positive " + metric, positive=True)
                output = self.path(f"logs/{label}.log").read_text()
                markers = ("[1/4 正确性] 开始，共 10 条", "[1/4 正确性] 10/10", "[2/4 顺序性能] 开始，共 10 条",
                           "[2/4 顺序性能] 10/10", "[3/4 批处理吞吐（10 条）] 开始", "[3/4 批处理吞吐（10 条）] 完成",
                           "[4/4 长上下文显存（3 条）] 开始", "[4/4 长上下文显存（3 条）] 完成", "STATUS: PASS")
                self.require(all(marker in output for marker in markers), label + " complete original progress10/10/3 and PASS")
                decoder = json.JSONDecoder()
                stdout_results = []
                for match in re.finditer(r"(?m)^\{", output):
                    try:
                        candidate, _ = decoder.raw_decode(output[match.start():])
                    except json.JSONDecodeError:
                        continue
                    if isinstance(candidate, dict) and {"correctness", "performance", "kv_cache_oom"} <= set(candidate):
                        stdout_results.append(candidate)
                self.require(stdout_results == [result], label + " raw stdout JSON exactly matches saved result")
                self.require("Traceback (most recent call last)" not in output and "STATUS: FAIL" not in output,
                             label + " no raw error/FAIL")
                if mode == "adapted":
                    self.require("semantics=standard" in output and "prefix_graph_lanes=2" in output
                                 and "prefix_prefill_graph=True" in output and "prefix_clear_kv=False" in output,
                                 label + " standard accelerated defaults confirmed")
                measurements[mode].append({metric: perf[metric] for metric in METRICS})
        self.report["measurements"] = measurements
        self.report["summary"] = {mode: {metric: {
            "median": statistics.median(row[metric] for row in rows),
            "min": min(row[metric] for row in rows), "max": max(row[metric] for row in rows),
            "range_over_median_percent": (max(row[metric] for row in rows) - min(row[metric] for row in rows))
                 / statistics.median(row[metric] for row in rows) * 100}
            for metric in METRICS} for mode, rows in measurements.items()}
        pairs = []
        for trial in range(3):
            pair = dict(trial=trial + 1, order=["baseline", "adapted"] if trial != 1 else ["adapted", "baseline"], metrics={})
            for metric in METRICS:
                baseline, adapted = measurements["baseline"][trial][metric], measurements["adapted"][trial][metric]
                ratio = baseline / adapted if metric in LOWER_BETTER else adapted / baseline
                pair["metrics"][metric] = dict(baseline=baseline, adapted=adapted,
                    raw_value_change_percent=(adapted / baseline - 1) * 100,
                    improvement_percent=((1 - adapted / baseline) if metric in LOWER_BETTER else (adapted / baseline - 1)) * 100,
                    speedup=ratio)
            pairs.append(pair)
        self.report["pairs"] = pairs
        self.report["median_comparisons"] = {}
        for metric in METRICS:
            baseline = self.report["summary"]["baseline"][metric]["median"]
            adapted = self.report["summary"]["adapted"][metric]["median"]
            self.report["median_comparisons"][metric] = dict(baseline=baseline, adapted=adapted,
                speedup=(baseline / adapted if metric in LOWER_BETTER else adapted / baseline),
                improvement_percent=((1 - adapted / baseline) if metric in LOWER_BETTER else (adapted / baseline - 1)) * 100,
                median_paired_improvement_percent=statistics.median(pair["metrics"][metric]["improvement_percent"] for pair in pairs),
                all_three_pairs_improved=all(pair["metrics"][metric]["improvement_percent"] > 0 for pair in pairs))
        self.report["evidence_limits"] = [
            "Three independent processes per version and three paired trials; spread is descriptive, not a confidence interval or significance test.",
            "Aggregate performance JSON is independently checked against raw stdout and ratios/medians are recomputed. Official evaluator does not persist per-request B timing rows, so TTFT/TPOT input-level recomputation is unavailable.",
            "Gate timing values are correctness-gate measurements, excluded from performance summaries.",
            "C complete tokens are compared with live dynamic singleton, not an official C token reference.",
            "10/11 legacy metrics use different token semantics, TPOT denominator, and reference; do not use direct old/new speedup ratios.",
            "No official ranking or normalized total score follows from these local repeated measurements.",
            "Original remote paths and model hashes were checked by the remote protected postflight; local audit verifies fetched isolated source/data/reference, not remote live state.",
            "Model fingerprint is a lightweight configuration/file-list fingerprint; it does not replace full model hashes.",
            "No production installation is authorized or performed by this audit script.",
        ]
        self.report["status"] = "PASS_INDEPENDENT_GATES_AND_THREE_PAIRED_UPDATED_EVALUATIONS"
        return self.report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=HERE / "remote-evidence")
    parser.add_argument("--out", type=Path, default=HERE / "independent-results-audit.json")
    args = parser.parse_args()
    audit = Audit(args.root.resolve())
    try:
        result = audit.run()
    except (OSError, AssertionError, KeyError, TypeError, ValueError) as error:
        result = audit.report
        result.update(status="FAIL_INDEPENDENT_AUDIT", error=repr(error))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
    print(json.dumps(dict(status=result["status"], checks=len(result["checks"]),
                          output=str(args.out), summary=result.get("summary"),
                          median_comparisons=result.get("median_comparisons"), error=result.get("error")),
                     ensure_ascii=False, indent=2, allow_nan=False))
    return 0 if result["status"].startswith("PASS_") else 1


if __name__ == "__main__":
    sys.exit(main())
