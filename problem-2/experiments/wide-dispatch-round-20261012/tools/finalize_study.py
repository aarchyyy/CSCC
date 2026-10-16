#!/usr/bin/env python3
"""Replace R2 study status from strict actual final evidence; never runs PDF/GPU."""
import argparse
import hashlib
import importlib.util
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

ROUND = Path(__file__).resolve().parents[1]
START = '<!-- evidence-status:start -->'
END = '<!-- evidence-status:end -->'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--finalize', action='store_true', required=True)
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location('study_final_report', ROUND/'tools/build_final_report.py')
    report = importlib.util.module_from_spec(spec)
    old = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        spec.loader.exec_module(report)
    finally:
        sys.dont_write_bytecode = old
    evidence = report.validate_inputs(SimpleNamespace(
        paired=ROUND/'reviews/final-paired-independent.json',
        auxiliary=ROUND/'reviews/final-auxiliary-independent.json',
        decision=ROUND/'reviews/final-delivery-decision.json',
        isa=ROUND/'reviews/matched-actual-isa.json'))
    paired, aux, env = (evidence[k] for k in ('paired', 'aux', 'environment'))
    source = report.SOURCES[report.CANDIDATE]
    public, holdout = (paired['panels'][k] for k in ('public', 'holdout'))
    cold_n40 = next(c for c in aux['cold_first_call_wall']['per_case'] if c['case'] == report.N40)
    steady_n40 = next(c for c in aux['steady_serial_wall']['per_case'] if c['case'] == report.N40)
    worst_public, worst_holdout = (paired['cases'][p['worst_case']] for p in (public, holdout))
    status = '\n'.join([
        START,
        '本轮真实最终验收与交付审查已通过。此结论限于记录实例、冻结输入和计时范围；不构成获奖或任意隐藏分布保证。',
        f'- 最终源码 SHA256：`{source}`。',
        f'- 验收冻结 SHA256：`{report.FREEZE_SHA}`。',
        f'- 六对 AB/BA × 200：预声明剔除未改N40的公开五例 GM `{evidence["sensitivity"]:.6f}×`，约 `{100*(evidence["sensitivity"]-1):.2f}%` 吞吐提升、等效延迟下降 `{100*(1-1/evidence["sensitivity"]):.2f}%`；六个pair GM范围 `{min(evidence["sensitivity_pairs"]):.6f}..{max(evidence["sensitivity_pairs"]):.6f}`。冻结后新seed holdout20 GM `{holdout["equal_case_gm"]:.6f}×`。共12进程、312条event timing/postcheck。',
        f'- 完整公开六例冻结主指标 `{public["equal_case_gm"]:.6f}×` 保留，但N40路径未改且六对速度比 `{min(paired["cases"][report.N40]["raw_speedups"]):.3f}..{max(paired["cases"][report.N40]["raw_speedups"]):.3f}`，其额外表观贡献不归因优化；主张改善采用上面的五例敏感性口径。',
        f'- 公开最差：`{public["worst_case"]}`，中位延迟变化 `{worst_public["median_delay_percent"]:+.3f}%`；留出最差：`{holdout["worst_case"]}`，中位延迟变化 `{worst_holdout["median_delay_percent"]:+.3f}%`。完整六对和每项回退理由均保留。',
        '- 同实例两侧官方18/18和各6项性能；各111 static、56 dynamic、90 offset与4 stream families；候选数值22/22；负控6次预期失败/16次通过且真实exit1；边界24/24；新解压冻结源码复现包完整18正确性与6性能均有原始日志及退出码。最终含PDF的ZIP另行封装并核对代码字节，不将二者混称。',
        f'- 辅助wall范围独立报告：cold-first GM `{aux["cold_first_call_wall"]["equal_case_geometric_mean"]:.6f}×`，steady serial `{aux["steady_serial_wall"]["equal_case_geometric_mean"]:.6f}×`，dynamic-after-update `{aux["dynamic_first_after_update_wall"]["equal_case_geometric_mean"]:.6f}×`；不混入event GM。',
        f'- N40实际代价：cold-first六对均慢、中位延迟 `+{100*(1/cold_n40["median_of_six_paired_ratios"]-1):.3f}%`、pair `{cold_n40["delay_over_10_percent_pairs"]}` 超过10%；serial-wall六对均慢、中位延迟 `+{100*(1/steady_n40["median_of_six_paired_ratios"]-1):.3f}%`。不与event表观改善抵消；较大module仅为未验证假设。面向重复SpMM event主目标保留此已量化成本，首次调用敏感场景保留553回滚。',
        f'- 接受实例：`{env["instance_id"]}`，Pod `{env["pod"]}`，`{env["card"]}/{env["arch"]}`、wave{env["wavefront_size"]}、{env["compute_units"]} CU，DTK `{env["dtk"]}`，HIP `{env["hip_library"]}`。',
        f'- 实际 matched ELF：`{paired["receipts"][report.CANDIDATE]["binary_sha256"]}`；源码、flags、实际ELF与ISA提取均绑定。',
        '- 原始证据：`evidence/final-paired-independent.json`、`evidence/final-auxiliary-independent.json`、`evidence/final-delivery-decision.json`、`evidence/matched-actual-isa.json`及其绑定的run.log/exit-code.txt。包SHA在顶层交付清单核对，文内不写自引用ZIP哈希。',
        END,
    ])
    folder = ROUND/'reviews/study'
    writes = {}
    for name in ('模拟答辩.md','学习路径.md'):
        path = folder/name
        text = path.read_text()
        if text.count(START) != 1 or text.count(END) != 1:
            raise ValueError('Missing/duplicate evidence status section: '+name)
        begin, end = text.index(START), text.index(END)+len(END)
        writes[path] = text[:begin]+status+text[end:]
    writes[folder/'给老师的进展.md'] = f'''# 给老师的进展（最终验收版）

老师您好，第二题目前已完成这一轮冻结验收。相对我们此前的正式优化版本553，六对AB/BA、每次200次调用中，预先声明剔除未改路径N40的公开五例等权几何平均为{evidence["sensitivity"]:.4f}×，约{100*(evidence["sensitivity"]-1):.1f}%吞吐提升，等效延迟下降约{100*(1-1/evidence["sensitivity"]):.1f}%；六对结果稳定在{min(evidence["sensitivity_pairs"]):.4f}..{max(evidence["sensitivity_pairs"]):.4f}×。冻结后新种子的20例研究留出为{holdout["equal_case_gm"]:.4f}×。这些是本次设备和输入面板的工程结果，研究留出不代表官方隐藏分布。

完整公开六例的冻结主指标为{public["equal_case_gm"]:.4f}×，原样保留。不过N40路径没有修改，六对表观速度比从{min(paired["cases"][report.N40]["raw_speedups"]):.3f}到{max(paired["cases"][report.N40]["raw_speedups"]):.3f}，有明显时序波动；我们不把这部分额外贡献当作确定的内核优化，采用前面的五例口径说明改善。

本轮保留了适合宽度的一行一wave64及CSR标量元数据路径，并对CTA内孤立重行采用带误差界及原序double重算回退的FP64分段计算。上一候选虽有较高综合收益，但N320和N260动态重行持续回退，已拒绝交付；当前版本把aligned 256<N<512恢复为原dual-float4路径，随后先冻结源码，再用新seed验收。

控制和最终候选在同一实例均通过官方18/18、动态/偏移/非默认流等扩展门禁；候选还通过22项数值、24项边界，保留了无guard版本6次预期数值失败的负控证据。新解压的冻结源码复现包已实际编译并完成18项正确性和6项性能验证；最终含PDF的ZIP另行封装，核对其代码与已测源码包逐字一致。公开最差项为{public["worst_case"]}，中位延迟变化{worst_public["median_delay_percent"]:+.2f}%；留出最差项中位延迟变化{worst_holdout["median_delay_percent"]:+.2f}%，所有回退都在报告中保留并说明。

N40还有独立范围的实际代价：冷首调用六对都慢，中位延迟+{100*(1/cold_n40["median_of_six_paired_ratios"]-1):.2f}%，其中3对超过10%；serial调用加stream wait中位延迟+{100*(1/steady_n40["median_of_six_paired_ratios"]-1):.2f}%，六对都慢。我们面向冻结的重复SpMM event主目标接受并披露这些成本，不用整体均值或未知hidden权重掩盖；首次调用敏感场景保留553回滚。较大module是否导致这项成本还没有因果验证。

提交材料包含HIP/C++源码、编译脚本、技术报告、复现命令、原始证据及哈希，并准备了源码对应的模拟答辩和八节点学习路径。目前缺少官方隐藏评分与对手成绩，因此不能估算可靠的获奖概率；我们能给出的是可复现的收益、适用范围和失败边界。
'''
    out=ROUND/'reviews/study-finalization.json'
    if out.exists():
        raise ValueError('Refusing to overwrite study-finalization evidence')
    before = {str(p.relative_to(ROUND)): sha(p) for p in writes}
    for path,text in writes.items():
        with path.open('w') as handle:
            handle.write(text)
    review = dict(schema='problem2_final_study_update_v1',created_utc=datetime.now(timezone.utc).isoformat(),
                  source_sha256=source,freeze_sha256=report.FREEZE_SHA,
                  status='REAL_FINAL_EVIDENCE_BOUND_STUDY_READY',pdf_authored=False,remote_commands=False,
                  evidence=evidence['inputs'],before=before,
                  after={str(p.relative_to(ROUND)): sha(p) for p in writes})
    out.write_text(json.dumps(review,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(dict(status=review['status'],source_sha256=source,files=list(review['after'])),ensure_ascii=False))


if __name__=='__main__':
    try:
        main()
    except (ValueError, KeyError, OSError, SyntaxError, json.JSONDecodeError) as exc:
        raise SystemExit('FINAL_STUDY_REFUSED '+str(exc))
