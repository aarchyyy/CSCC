#!/usr/bin/env python3
"""Create Chinese audit reports and an isolated seven-file candidate package.

Reads evidence only; never installs into production or edits prior reports.
Run only after audit_results.py has produced its final PASS result.
Existing deliverables are refused instead of overwritten.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import statistics
import sys
import zipfile

HERE = Path(__file__).resolve().parent
REPORT_DATE = "2026-10-17"
FINAL_STATUS = "PASS_INDEPENDENT_GATES_AND_THREE_PAIRED_UPDATED_EVALUATIONS"
SCREEN_PASS = "STANDARD_REAL_BATCH_FULL_OUTPUT_SCREEN_PASS_NOT_THREE_TRIAL_ACCEPTANCE"
METRICS = ("ttft_ms", "tpot_ms", "prefill_tokens_per_sec", "decode_tokens_per_sec")
LABELS = {"ttft_ms": ("TTFT 首 token 延迟", "ms", "降低"),
          "tpot_ms": ("TPOT 后续每 token 延迟", "ms", "降低"),
          "prefill_tokens_per_sec": ("Prefill 吞吐", "tokens/s", "提高"),
          "decode_tokens_per_sec": ("Decode 批处理吞吐", "tokens/s", "提高")}


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load(path):
    return json.loads(Path(path).read_text())


def require(condition, message):
    if not condition:
        raise ValueError(message)


def finite(value, positive=False):
    return type(value) in (int, float) and math.isfinite(value) and (value > 0 if positive else value >= 0)


def number(value):
    return f"{value:.6f}"


def link(label, target, base):
    relative = Path(os.path.relpath(Path(target), Path(base))).as_posix()
    return f"[{label}](<{relative}>)"


def screen_review(screen, remote_root, graph_median):
    require(screen.get("status") in ("FAIL", SCREEN_PASS), "真实 batch 筛查尚无可解释终态")
    before, after = screen.get("source_sha256_before", {}), screen.get("source_sha256_after", {})
    require(before and before == after and screen.get("protected_postflight") == "PASS"
            and screen.get("runner_closed") is True, "筛查来源/清理/原目录后检未闭环")
    # Absolute remote evidence paths are mapped to the fetched relative layout.
    remote_prefix = Path(load(HERE / "upload-metadata.json")["remote_root"])
    for absolute, expected in before.items():
        relative = Path(absolute).relative_to(remote_prefix)
        local = remote_root / relative
        require(local.is_file() and sha(local) == expected, "筛查来源未完整取回或哈希不符: " + str(relative))
    a_correct = screen.get("A_correctness")
    batch = screen.get("results", {}).get("B10_batch128")
    require(screen["status"] != SCREEN_PASS or batch is not None, "筛查 PASS 缺少 B10 记录")
    result = dict(status=screen["status"], valid=False, promising=False,
                  stage=screen.get("stage"), error=screen.get("error"),
                  mismatches=screen.get("B_complete_token_mismatches", []),
                  A_correctness=a_correct,
                  runner_closed=screen["runner_closed"], protected_postflight=screen["protected_postflight"])
    if batch:
        tokens = sum(len(row["tokens"]) for row in batch["rows"])
        wall, measured = batch["api_wall_s"], batch["decode_tokens_per_sec"]
        require(len(batch["rows"]) == 10 and finite(wall, True) and finite(measured, True), "筛查 B10 数量或时间异常")
        recomputed = tokens / wall
        require(tokens == batch["emitted_tokens"] and math.isclose(recomputed, measured, rel_tol=1e-12),
                "筛查吞吐不能由 token 数和完整 API 墙钟复算")
        calls = batch["chunk_calls"]
        require(any(row["batch_size"] == 4 for row in calls)
                and all(1 <= row["batch_size"] <= 4 for row in calls), "筛查没有实际 batch4 调用证据")
        result.update(api_wall_s=wall, emitted_tokens=tokens, decode_tokens_per_sec=recomputed,
                      graph_median_decode_tokens_per_sec=graph_median,
                      descriptive_ratio_to_graph_median=recomputed / graph_median,
                      last_batch_stats=batch["last_batch_stats"], chunk_calls=calls)
        oracle = screen.get("results", {}).get("B10_dynamic_single128", {}).get("rows", [])
        independently_wrong = []
        result["oracle_complete"] = len(oracle) == 10
        if len(oracle) == 10:
            for index, (actual, expected) in enumerate(zip(batch["rows"], oracle)):
                if actual["tokens"] != expected["tokens"] or actual["prompt_len"] != expected["prompt_len"]:
                    independently_wrong.append(index)
        result["independent_mismatch_samples"] = independently_wrong if len(oracle) == 10 else None
        if screen["status"] == SCREEN_PASS:
            require(a_correct and a_correct.get("matched") == a_correct.get("total") == 10,
                    "筛查 PASS 与 A10 单条证据冲突")
            require(screen.get("B_throughput_valid_only_for_screening") is True and len(oracle) == 10
                    and not independently_wrong and not result["mismatches"], "筛查 PASS 与完整 token 证据冲突")
            require(all(check["passed"] is True for check in screen["checks"])
                    and len(screen["results"]["C3x256_no_OOM"]["rows"]) == 3, "筛查 PASS 缺少 C3 或存在失败门槛")
            result["valid"] = True
            result["promising"] = recomputed > graph_median
        else:
            require(screen["status"] == "FAIL", "未知筛查终态，需人工解释")
    return result


def screen_text(review):
    if not review.get("decode_tokens_per_sec"):
        a_correct = review.get("A_correctness")
        a_note = (f"A单条记录为 {a_correct.get('matched')}/{a_correct.get('total')}，"
                  if a_correct else "A单条正确性尚未形成完整结果，")
        return (f"真实 batch 筛查终态为 `{review['status']}`，停在 `{review['stage']}`。"
                + a_note + f"尚无可用 B10 吞吐；错误记录：`{review.get('error')}`。这不影响已独立通过的双路 Graph 六次评测，"
                "也不能说明已遍历所有 batch 实现。")
    stats = review["last_batch_stats"]
    common = (f"另用 standard 语义、关闭 Graph、保留真实 batch4 和原数值保护，执行了一次独立筛查。"
              f"B10 共输出 {review['emitted_tokens']} tokens，完整 generate_batch API 墙钟 "
              f"{number(review['api_wall_s'])} s，复算吞吐 {number(review['decode_tokens_per_sec'])} tokens/s；"
              f"实际 chunk 调用证明存在 batch4，回退统计为 `{json.dumps(stats, ensure_ascii=False, sort_keys=True)}`。"
              "计时包含 tokenizer、数值保护、重算及 chunk 观察开销；没有将这次筛查混入任何三轮中位数。"
              "筛查吞吐计时前只执行A10，而主Graph完整evaluate在批量吞吐前还执行B10顺序生成；"
              "预热路径和设备状态不同，筛查与Graph中位数的大小比较仅作探索线索，不能当作严格配对加速比。")
    if not review["valid"]:
        mismatches = review.get("mismatches", [])
        detail = ""
        if mismatches:
            first = mismatches[0]
            detail = (f" 首个报告差异位于 B 样本 {first.get('sample_index')}、输出位置 {first.get('first_token_index')}，"
                      f"实际 token {first.get('actual_token')}，单条参考 token {first.get('expected_token')}。")
        mismatched = review.get("independent_mismatch_samples")
        if mismatched:
            explanation = f"{len(mismatched)} 个样本的完整 token/输入长度与 live singleton 不一致。" + detail
        elif mismatched == []:
            explanation = "B10 完整 token 对照一致，但整个筛查仍未通过；不能把 B10 通过扩大为完整验收。"
        else:
            explanation = "B10 live singleton 完整对照尚未完成，不能判定批量输出与单条一致。"
        return common + (f" **筛查失败**，阶段 `{review['stage']}`；" + explanation
                         + f" 错误记录：`{review.get('error')}`。该速度未通过整套门槛，不是可提交成绩；后续阶段是否执行以原始 JSON 为准。"
                         "因此不接入此真实 batch 路径，也不据此宣称当前 Graph 已是所有方案中的最优。")
    if review["promising"]:
        conclusion = ("**PROMISING，需补验**：单次筛查吞吐高于本轮 Graph 三轮中位数，"
                      "值得安排独立进程的三对完整新版评测，并覆盖与 Graph 相同的所有输出门槛。"
                      "单次筛查与三轮中位数的比较只是筛选线索，不能直接宣布替换 Graph 或已获得三轮收益。")
    else:
        conclusion = ("该路径通过本次输出筛查，但单次吞吐没有超过 Graph 三轮中位数。"
                      "当前没有足够证据接入它；一次筛查不能证明所有真实 batch 方案都不如 Graph。")
    return common + " A10、B10 完整 token 对照及 C3 无 OOM 筛查通过。" + conclusion


def build_reports(audit, screen, gate, files, audit_path, screen_path, remote, out_dir):
    legacy = audit["gates"]["frozen-legacy"]["correctness"]["matched"]
    standard = audit["gates"]["frozen-standard"]["correctness"]["matched"]
    checks = len(gate["checks"])
    require(checks == 44 and gate["status"] == "ADAPTED_ALL_CORRECTNESS_GATES_PASS", "预期 44 项 adapted 门槛未全部返回")
    metrics = []
    detailed = []
    for key in METRICS:
        label, unit, direction = LABELS[key]
        base, candidate = audit["summary"]["baseline"][key], audit["summary"]["adapted"][key]
        comparison = audit["median_comparisons"][key]
        change = comparison["improvement_percent"]
        improvement = f"{direction} {number(change)}%" if change >= 0 else f"相反方向变化 {number(-change)}%"
        metrics.append(f"- {label}：新版 baseline {number(base['median'])} → 候选 {number(candidate['median'])} {unit}，"
                       f"中位数相对变化为{improvement}，加速比 {number(comparison['speedup'])}×。")
        pair_changes = " / ".join(f"{pair['metrics'][key]['improvement_percent']:+.6f}%" for pair in audit["pairs"])
        detailed.append(f"- {label}：baseline 中位 {number(base['median'])} {unit}，"
                        f"范围 {number(base['min'])}…{number(base['max'])}，极差/中位 {number(base['range_over_median_percent'])}%；"
                        f"候选中位 {number(candidate['median'])} {unit}，范围 {number(candidate['min'])}…{number(candidate['max'])}，"
                        f"极差/中位 {number(candidate['range_over_median_percent'])}%；"
                        f"第 1/2/3 对改善幅度 {pair_changes}，配对改善中位 "
                        f"{number(comparison['median_paired_improvement_percent'])}%，中位数加速比 "
                        f"{number(comparison['speedup'])}×。")
    metric_text, detailed_text = "\n".join(metrics), "\n".join(detailed)
    metadata = audit["reference_metadata"]
    screen_paragraph = screen_text(screen)
    package_name = "standard-rope-candidate-20261017.zip"
    references = "\n".join([
        "- " + link("最终独立复算 JSON", audit_path, out_dir),
        "- " + link("真实 batch 单次筛查 JSON", screen_path, out_dir),
        "- " + link("完整 execution 记录", remote / "logs/execution.json", out_dir),
        "- " + link("44 项候选门槛及完整输出", remote / "evidence/gates-adapted.json", out_dir),
        "- " + link("容量覆盖源码推导", HERE / "capacity-opportunity.md", out_dir),
        "- " + link("更新 diff 与源码说明", HERE / "diff-audit/source_diff_report.md", out_dir),
    ])
    summary = f"""# 第一题更新检查与独立候选验证

报告日期：{REPORT_DATE}，实验跨越 2026-10-16 至 2026-10-17。新版生成语义修复后，原冻结实现按其默认 legacy 语义、关闭 Graph 的隔离单条对照为 **{legacy}/10**；切换 standard 的原动态单条路径为 **{standard}/10**。这里计数是 token 序列一致数，不是回答内容准确率；前者也不是原生产默认 Graph 路径的新实测。保留原 RoPE 数学、双路 Graph、metadata-only KV 和通用 Prefill Graph 的独立候选通过 **44 项输出/配置门槛与 6 次完整新版 evaluate**。生产目录尚未安装候选，旧交付物保留。

## 更新修复了什么

旧 baseline 丢掉 prefill 已产生的第一个输出 token，首 token 为 EOS 时还继续 decode；新版先记录首 token，再执行至多 `max_new_tokens-1` 次 decode。标准参考改由 Transformers `model.generate` 独立生成，显式关闭采样和 repetition penalty；增加模型/数据/软件/设备指纹，拒绝旧格式或环境不匹配的参考。TPOT 分母改为后续 token 数 `max(len(tokens)-1,0)`，并增加首个错误 token 的诊断。

因此旧实现不能原样沿用新参考。RoPE、双路缓存和图回放本身仍可复用，迁移需要修正默认语义与 Prefill Graph 首 token/步数处理。此次在独立目录生成了 schema2 新参考，未覆盖生产数据或旧参考。

## 新版三轮结果

以下全部来自同一新版评测口径，每个版本三个独立进程；顺序为 baseline→候选 / 候选→baseline / baseline→候选。每次实际 A10、B 顺序10/批量10、C3，无 OOM、退出 0。

{metric_text}

三轮范围和逐对幅度见 [完整验证报告](validation-report.md)。这些是本次环境中的重复实测，不是组委会统一复测排名，也没有归一化总分。旧 10 月 11 日成绩使用 legacy 输出及旧 TPOT 口径，不能与上述数字直接计算新旧增益。

## 是否出现新的更好方案

{screen_paragraph}

另有一个源码上确定的新覆盖机会：容量192、输出128时，legacy 只支持 prompt≤64，standard 支持 prompt≤65。65-token 输入仍使用 eager prefill，但后续127次 decode 可以进入现有 Graph。本轮检查了64/65×3及190×3/4容量门槛；没有真实65×128的专项配对性能测量，不宣称该形状已获得收益。

## 候选包与当前状态

已生成 `{package_name}`，内含 `submission/` 下完整七文件、README、source-manifest 和本次 validation-report。七文件均与本轮取回的远程候选逐字节一致。生产目录未安装；这是可复核候选包，不是已向组委会提交的材料。

本次只改变 `native_027.py` 和 `candidate_support.py`，其余五文件保持原字节。`submission.py` 的 SHA256 仍为 `{files['submission.py']}`，单看入口哈希不能区分新旧版本；部署必须使用整套七文件与完整 manifest。不要只上传入口，也不要混用旧 support/native。候选依赖已有 HIP/Transformers 环境及目标架构匹配的 RoPE 库。

## 可核验来源

{references}
"""
    report = f"""# 第一题更新完整验证报告

报告日期：{REPORT_DATE}，实验跨越 2026-10-16 至 2026-10-17。结论基于最终独立审计 `{audit['status']}`，共 {len(audit['checks'])} 项独立检查；不修改生产实现、旧报告、原数据或原参考。

## 任务更新与失效原因

1. 修复首 token 遗漏：prefill 的末位置 logits 就产生第一个输出。旧脚本把它送入下一次 forward 后才记录输出，导致序列整体少首 token，并在固定128输出下多执行一次 decode。新脚本输出首 token 后只做127次 decode，首 EOS 立即结束。
2. 修复参考构造的共同错误风险：新版使用独立 Transformers 标准生成，明确 `do_sample=False`、`repetition_penalty=1.0` 并清除温度/top-p/top-k 采样处理，避免 Qwen generation_config 干预纯 logits argmax。
3. 增加参考指纹与旧格式拒绝：schema2 绑定模型清单、数据集 SHA、Torch/Transformers/HIP 版本和设备名；模型权重部分是文件名/大小的轻量指纹，不替代本轮额外完整模型 SHA 后检。
4. 修正 TPOT：TTFT 已覆盖首 token，后续延迟应除以 `len(tokens)-1`。metrics 新增错位样本与首错误 token 位置。

更新包 `3_提交接口约定.md` 内的代码片段仍遗留漏首 token 的旧循环，正文已要求不得遗漏。此次以更新 `code/baseline/baseline.py` 与独立标准参考为准。生成语义修复没有放宽最终 token 一致性，旧转置/量化/真实 batch 的精度风险不能视为自动解除。

## 实际兼容性与完整门槛

- 原冻结 legacy 七文件在隔离新参考下：{legacy}/10，明确记录为预期不兼容；此观察使用关闭 Graph 的动态路径，定位生成语义问题，不把该次运行当生产原默认 Graph 路径的正确性或性能实测。此处计数是 token 序列一致数，不表示回答内容的准确率。
- 同一原实现切换 standard、关闭 Graph：{standard}/10。说明已有数学计算可继续对齐标准参考；单设该开关会关闭原默认加速配置，因此不能作为保持性能的最终迁移。
- 独立候选：A10 单条10/10，44项门槛全过。包含 B10 批量对 live dynamic singleton 完整 token、C3×256动态回退完整 token、64/65 prefill边界、190×3/4容量边界、0/1/3/16输出、混合/重复请求、敏感输入交换两个owner、首EOS及时停止和恢复、来源前后SHA一致以及 runner/pool关闭。
- C完整 token 对照是本轮 live dynamic 控制，不是官方 C token参考；无OOM门槛通过。模型/原目录由远程完整后检保护，本地独立审计复核已取回的隔离源码/数据/参考，未重读实时远程模型。
- 六次完整新版 evaluate：两个版本各三次，A每次10/10、B顺序10/批量10、C3无OOM；原始stdout进度、PASS、结果JSON/哈希、执行顺序与来源绑定均检查。实际公开输入只有10/10/3，CLI上限50/500/10没有凭空增加数据。
- 本次六个独立评测进程直接调用更新后的 `eval/evaluate.py`；没有执行新版 `run.sh` 的完整包装链，不能把上述验收扩大为 run.sh/check_env 全链已运行通过。

## 环境和参考

- 设备名：`{metadata.get('device_name')}`；Torch：`{metadata.get('torch_version')}`；Transformers：`{metadata.get('transformers_version')}`；HIP：`{metadata.get('hip_runtime')}`；dtype：`{metadata.get('dtype')}`。
- 标准参考生成器：`{metadata.get('generator')}`，最大新token：{metadata.get('max_new_tokens')}；参考SHA：`{sha(remote / 'data/dataset_A_reference.json')}`。
- 新参考仅存在本轮隔离目录；生产参考和三份原JSONL保持不变。模型与通用图初始化不在原evaluate四项请求指标分母中，初始化代价单列，未自行分摊或删减请求内工作。

## 三轮统计与配对

每项范围为三轮最小…最大；配对改善幅度按“延迟降低/吞吐提高”为正。加速比按“baseline延迟÷候选延迟”或“候选吞吐÷baseline吞吐”。中位数之比与配对改善中位数分别列出，不混为一项。

{detailed_text}

逐轮原始四项结果和比例保存在独立审计 JSON 的 `measurements`、`pairs` 和 `median_comparisons`。三轮极差只是描述性波动，不是置信区间或统计显著性证明。原 evaluate 只保存聚合性能结果，未输出B逐请求计时行；本地审计将聚合值绑定原始stdout并复算中位数/配对，不能声称从缺失的逐请求行重新计算TTFT/TPOT。

旧10月11日成绩的输出序列、工作步数、参考、TPOT分母与本轮不同；本报告没有将旧值与新值相除。基线同样因修错少执行一次decode，不能把少一次decode称为提交相对基线的新增提速。

## 真实 batch 探索

{screen_paragraph}

这次筛查不构成另一份三轮正式成绩，也没有替代双路 Graph 候选的取舍。若筛查为PROMISING，下一步仍需固定实现、正确性与来源门槛，以及三个独立进程配对原评测；当前脚本不会自动接入或修改生产。

## 新增容量覆盖与优化空间

固定capacity192和max_new_tokens128：旧语义要128次decode，支持prompt≤64；标准语义只需127次decode，支持prompt≤65。Pool在支持请求中分派65-token输入，PrefillGraphBank没有宽65图时退回原Graph.generate执行eager prefill，再使用编号65…191共127次decode图；缓存最大可见长度正好192，没有访问位置192。

本轮真实门槛检查的是64/65×3与190×3/4，另有伪tensor控制流检查。没有针对真实65×128做专项性能配对，因此只能确认源码覆盖扩展及通用边界验证，不能报该形状的速度。EOS提前结束也不改变supports按最坏步数判断的逻辑。

先前MLP转置在旧A6输出index108出现差异，补回首token后对应index109，仍在128输出范围内；这次更新不会自动消除它。原行gate/up拼接、每8步回传、三路和head分块的旧筛查也不能冒充本轮新增通过方案。现有证据支持迁移保留已验RoPE和双路Graph，并对真实batch线索按门槛继续判断，不宣称已达到硬件极限或已经证明全局最好。

## 文件身份与候选交付

仅 `native_027.py` 与 `candidate_support.py` 改变。原 `submission.py` 的SHA保持 `{files['submission.py']}`；新native SHA为 `{files['native_027.py']}`，新support SHA为 `{files['candidate_support.py']}`。因此相同入口SHA并不代表整套代码相同，版本身份以完整七文件manifest为准。

候选包为 `{package_name}`，包含完整七文件、README、source-manifest及本报告副本。所有七文件均从本地adapted复制，并与取回远程adapted逐字节校验；没有修改旧report.md或旧交付包。生产目录尚未安装候选，新参考仍为隔离副本；没有向组委会提交、发布或声称统一复测排名。

## 原始证据

{references}
"""
    package_readme = f"""# 第一题标准语义 RoPE 独立候选

报告日期：{REPORT_DATE}，实验跨越 2026-10-16 至 2026-10-17。此包通过44项完整输出/配置门槛与6次新版完整evaluate，两个版本各三轮。生产尚未安装，未向组委会提交；新参考只在隔离目录生成。

此目录必须整体使用，含七个推理文件；请先核对 source-manifest.json 的每个SHA256。入口submission.py的SHA仍为 `{files['submission.py']}`，新旧身份差别在native/support；不能只上传入口或与旧native/support混用。

七文件为：

""" + "\n".join(f"- `{name}`：`{digest}`" for name, digest in files.items()) + f"""

默认：standard生成语义、双保留线程/流/私有KV、容量192、metadata-only重置、通用prefill宽度1..64、原FP16 RoPE。64之后的支持输入走eager prefill；不超容量的decode使用图。每次forward数值和RoPE的原FP16舍入阶段保持。

依赖已有可工作的HIP/DCU PyTorch与Transformers环境；随包rope_exact.so要求设备架构与rope_exact.build.json一致，不符会拒绝。package不含模型、数据、参考或评测器；验证需使用更新后的官方代码与当前环境标准参考，不使用旧schema参考。

正式验证前应清理旧 TOKEN_SEMANTICS/PREFIX_* 等提交环境变量或明确采用此包默认，避免旧legacy覆盖默认。create_runner(model_id)接口保持；相关指标与证据边界见 validation-report.md。

## 独立复验用法

准备一个独立的完整赛题 `code` 目录，合并官方更新，并保留原有完整 `models/`、`data/` 和 `check_env.py`。本更新包只含部分覆盖文件，不能把该补丁目录直接当成完整运行目录。将本候选包解压到独立位置；以下占位符需替换为真实绝对路径。

```bash
cd "<已合并官方更新的独立完整code目录>"
bash run.sh --submission baseline --model "<模型绝对路径>"
bash run.sh --submission "<解压后的submission绝对路径>" --model "<模型绝对路径>"
```

第一条评测命令使用新版 run.sh 在该独立目录重建当前设备/软件环境匹配的标准参考，并完成 baseline 评测；第二条使用同一模型与参考评测整套候选。请保留完整七文件和相邻manifest，不修改生产目录或复用旧schema参考。

本次实际六个独立进程直接调用了新版 `eval/evaluate.py`，没有运行新版 `run.sh` 的 check_env、参考重建和评测完整包装链。以上是依据更新脚本给出的复验用法，不表示该包装全链已在本轮实测通过。

此包是已测可复核候选，不代表所有优化中全局最优；真实batch单次筛查的结论仍以报告为准。独立审计SHA：`{sha(audit_path)}`。候选zip不包含本次完整原始证据，请保留其对应实验目录。
"""
    return summary, report, package_readme, package_name


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit", type=Path, default=HERE / "independent-results-audit.json")
    parser.add_argument("--remote-root", type=Path, default=HERE / "remote-evidence")
    parser.add_argument("--screen", type=Path)
    parser.add_argument("--out-dir", type=Path, default=HERE / "delivery-standard-rope-20261017")
    args = parser.parse_args()
    remote, out = args.remote_root.resolve(), args.out_dir.resolve()
    screen_path = (args.screen or remote / "evidence/standard-real-batch-screen.json").resolve()
    audit_path = args.audit.resolve()
    audit = load(audit_path)
    require(audit["status"] == FINAL_STATUS and audit["checks"]
            and all(row["passed"] is True for row in audit["checks"]), "最终独立结果尚未PASS")
    for relative, digest in audit["artifact_sha256"].items():
        require((remote / relative).is_file() and sha(remote / relative) == digest,
                "独立审计后证据改变: " + relative)
    # Reports consume recomputed medians; this is a second arithmetic cross-check.
    for mode in ("baseline", "adapted"):
        require(len(audit["measurements"][mode]) == 3, "缺少三个独立进程数据")
        for metric in METRICS:
            values = [row[metric] for row in audit["measurements"][mode]]
            require(all(finite(value, True) for value in values), "指标非有限正值")
            require(audit["summary"][mode][metric]["median"] == statistics.median(values)
                    and audit["summary"][mode][metric]["min"] == min(values)
                    and audit["summary"][mode][metric]["max"] == max(values), "统计摘要复核失败")
    production = load(HERE / "production-before.json")
    require(len(production) == 7 and set(production) == {"candidate_support.py", "native_027.py", "rope_exact.build.json",
            "rope_exact.hip", "rope_exact.py", "rope_exact.so", "submission.py"}, "生产七文件清单不符")
    files = {}
    for name in production:
        require(Path(name).name == name, "不安全的包内路径")
        local, fetched = HERE / "adapted" / name, remote / "adapted" / name
        require(local.is_file() and fetched.is_file() and sha(local) == sha(fetched), "候选与被测远端字节不符: " + name)
        files[name] = sha(local)
    require({name for name in files if files[name] != production[name]} == {"native_027.py", "candidate_support.py"},
            "候选改变范围超出两个已审查文件")
    expected = load(HERE / "adapted-source-manifest.json")["files"]
    require(files == expected, "候选与本地完整manifest不符")
    gate = load(remote / "evidence/gates-adapted.json")
    raw_screen = load(screen_path)
    require(raw_screen.get("reference_metadata") == audit["reference_metadata"], "筛查与三轮评测参考环境不一致")
    review = screen_review(raw_screen, remote, audit["summary"]["adapted"]["decode_tokens_per_sec"]["median"])
    summary, report, readme, zip_name = build_reports(audit, review, gate, files, audit_path, screen_path, remote, out)
    package = out / "candidate" / "submission"
    targets = [out / "README.md", out / "validation-report.md", out / zip_name,
               out / "delivery-manifest.json", package]
    require(not any(path.exists() for path in targets), "输出已存在，请指定新的--out-dir；拒绝覆盖")
    out.mkdir(parents=True, exist_ok=True)
    package.mkdir(parents=True)
    (out / "README.md").write_text(summary)
    (out / "validation-report.md").write_text(report)
    for name in files:
        shutil.copyfile(HERE / "adapted" / name, package / name)
        require(sha(package / name) == files[name], "复制后SHA不符: " + name)
    (package / "README.md").write_text(readme)
    # The self-contained ZIP does not contain the full remote evidence tree.
    # Preserve evidence titles without shipping broken relative hyperlinks.
    package_report = re.sub(r"\[([^\]]+)\]\(<[^>]+>\)", r"\1（见完整实验目录）", report)
    package_report += "\n此ZIP报告副本使用证据标题定位；完整超链接版与原始证据在原实验交付目录。\n"
    (package / "validation-report.md").write_text(package_report)
    source_manifest = dict(variant="standard-two-lane-prefill-graph-rope", files=files,
        changed_files=["candidate_support.py", "native_027.py"], unchanged_entry_sha256=files["submission.py"],
        production_installed=False, independent_audit_sha256=sha(audit_path),
        screen_evidence_sha256=sha(screen_path), validation_report_sha256=sha(out / "validation-report.md"),
        package_validation_report_sha256=sha(package / "validation-report.md"),
        note="Version identity is all seven hashes, not submission.py alone. Reference remains isolated.")
    (package / "source-manifest.json").write_text(json.dumps(source_manifest, ensure_ascii=False, indent=2) + "\n")
    zip_path = out / zip_name
    members = sorted(path for path in package.iterdir() if path.is_file())
    require(len(members) == 10, "包内文件应为七文件加README/manifest/验证报告")
    with zipfile.ZipFile(zip_path, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in members:
            info = zipfile.ZipInfo("submission/" + path.name, date_time=(2026, 10, 17, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, path.read_bytes())
    with zipfile.ZipFile(zip_path) as archive:
        require(set(archive.namelist()) == {"submission/" + path.name for path in members}, "ZIP成员不符")
        for path in members:
            require(archive.read("submission/" + path.name) == path.read_bytes(), "ZIP成员字节不符")
    result = dict(status="REPORT_AND_ISOLATED_SEVEN_FILE_CANDIDATE_PACKAGE_CREATED",
        generator_sha256=sha(Path(__file__)), independent_audit_sha256=sha(audit_path),
        screen_evidence_sha256=sha(screen_path), screen_review=review, production_installed=False,
        files={str(path.relative_to(out)): sha(path) for path in [out / "README.md", out / "validation-report.md", zip_path, *members]})
    (out / "delivery-manifest.json").write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
    print(json.dumps(dict(status=result["status"], out_dir=str(out), zip=str(zip_path), zip_sha256=sha(zip_path),
                          screen_promising=review["promising"], production_installed=False), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError) as error:
        print("REPORT_REFUSED: " + repr(error), file=sys.stderr)
        sys.exit(1)
