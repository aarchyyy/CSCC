#!/usr/bin/env python3
"""Author a final report only from re-audited real logs and an explicit decision.

No remote commands or GPU work are performed. --validate-only is read-only.
The PDF skill's exactly-once operation marker is the caller's responsibility.
See build_final_report.README.md for the delivery-decision contract.
"""
import argparse
import hashlib
import importlib.util
import json
import math
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from html import escape
from pathlib import Path

ROUND = Path(__file__).resolve().parents[1]
WORKSPACE = ROUND.parents[2]
CONTROL = 'current_control'
CANDIDATE = 'wave64_fp64_guarded'
EXPECTED_SOURCES = {
    CONTROL: '55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0',
    CANDIDATE: 'd429c2634b07251ef19c70bd63a21531747ac7d10024f625937c112065b77acc',
}
# Loaded only after a real frozen source/protocol has been checked.
SOURCES = {}
FREEZE_SHA = None
PARENT_ROUND = ROUND.parent / 'design-round-20261011'
N40 = 'misaligned_250x130x40_d30.bin'
LABELS = {
    'block_1024x1024x256_d25.bin': 'Block N256',
    'extreme_2048x2048x512_d1pct.bin': 'Extreme N512',
    'longtail_1024x1024x256_d5.bin': 'Longtail N256',
    N40: 'N40 (路径未改)',
    'uniform_1024x1024x256_d50.bin': 'Uniform N256',
    'uniform_2048x2048x512_d10.bin': 'Uniform N512',
}
GATE_COUNTS = {
    'runtime': {},
    'official_control': {'correctness_pass': 18, 'benchmarks': 6},
    'official_candidate': {'correctness_pass': 18, 'benchmarks': 6},
    'suite_control': {'static_cases': 111, 'dynamic_frames': 56, 'offset_cases': 90, 'stream_families': 4},
    'suite_candidate': {'static_cases': 111, 'dynamic_frames': 56, 'offset_cases': 90, 'stream_families': 4},
    'numeric_positive': {'calls': 22, 'passed': 22},
    'numeric_negative': {'calls': 22, 'expected_failures': 6, 'passed': 16},
    'boundary': {'calls': 24, 'passed': 24},
    'archive_rebuild': {'correctness_pass': 18, 'benchmarks': 6},
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def strict_json(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, 'Duplicate JSON key: ' + key)
            result[key] = value
        return result

    def reject(value):
        raise ValueError('Nonfinite JSON constant: ' + value)

    return json.loads(Path(path).read_text(), object_pairs_hook=unique, parse_constant=reject)


def resolve_input(value):
    path = Path(value).expanduser()
    if not path.is_absolute():
        choices = [WORKSPACE / path, ROUND / path]
        path = next((p for p in choices if p.is_file()), choices[0])
    return path.resolve(strict=True)


def bound_evidence(record):
    path = resolve_input(record['path'])
    require(sha(path) == record['sha256'], 'Evidence hash differs: ' + str(path))
    return path


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)


def import_parser(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


def positive(value, label):
    require(type(value) in (float, int) and math.isfinite(value) and value > 0,
            'Invalid positive metric: ' + label)
    return value


def gm(values):
    values = list(values)
    require(values, 'Cannot aggregate an empty case set')
    return math.exp(statistics.mean(math.log(positive(x, 'GM input')) for x in values))


def close(a, b, label):
    require(math.isclose(a, b, rel_tol=1e-11, abs_tol=1e-12), 'Metric does not recompute: ' + label)


def read_log_gate(name, gate, environment):
    expected_status = 'EXPECTED_FAIL_PASS' if name == 'numeric_negative' else 'PASS'
    require(gate['status'] == expected_status and gate['evidence_kind'] == 'saved_runner_logs',
            'Gate is not actual accepted execution: ' + name)
    require(gate['instance_id'] == environment['instance_id'], 'Gate instance differs: ' + name)
    require(gate['counts'] == GATE_COUNTS[name]
            and all(type(x) is int for x in gate['counts'].values()), 'Gate count inventory differs: ' + name)
    path = bound_evidence({'path': gate['log'], 'sha256': gate['log_sha256']})
    raw = path.read_text()
    require('SYNTHETIC' not in raw.upper(), 'Synthetic gate log: ' + name)
    expected_exit = 1 if name == 'numeric_negative' else 0
    require(type(gate['outer_exit_code']) is int and gate['outer_exit_code'] == expected_exit,
            'Wrong saved execution exit: ' + name)
    exit_path = path.parent / 'exit-code.txt'
    require(exit_path.is_file() and exit_path.read_text().strip() == str(expected_exit),
            'Missing/mismatched runner exit file: ' + name)
    if name == 'runtime':
        require(raw.splitlines().count('RUNTIME_GATE_PASS') == 1 and 'HIP_ALLOCATION_FREE_PASS' in raw,
                'Runtime allocation gate is incomplete')
        require(environment['pod'] in raw, 'Runtime gate does not identify the accepted Pod')
    elif name.startswith('official_'):
        version = CONTROL if name.endswith('control') else CANDIDATE
        metas = [json.loads(line[len('P2_META '):]) for line in raw.splitlines() if line.startswith('P2_META ')]
        require(len(metas) == 1 and metas[0]['source_sha256'] == SOURCES[version], 'Official source differs')
        require(len(re.findall(r'正确性:\s*PASS\b', raw)) == 18
                and len(re.findall(r'性能:\s*ns_spmm=', raw)) == 6
                and raw.splitlines().count('ALL PUBLIC TESTS PASSED') == 1
                and raw.splitlines().count('P2_EXIT 0') == 1, 'Official full entry is incomplete: ' + name)
    elif name.startswith('suite_'):
        require('VALIDATION_PASS static_cases=111 dynamic_frames=56 default_suite=1' in raw
                and raw.splitlines().count('SUITE_PASS') == 1
                and len(re.findall(r'^PASS alignment_probe N=', raw, re.M)) == 90
                and len(re.findall(r'^PASS delayed_nondefault_stream_dependency ', raw, re.M)) == 4
                and len(re.findall(r'^PASS two_independent_nondefault_streams ', raw, re.M)) == 4
                and 'DEVICE name=' + environment['card'] in raw, 'Expanded suite inventory differs: ' + name)
        require(gate['source_sha256'] == SOURCES[CONTROL if name.endswith('control') else CANDIDATE],
                'Reviewed suite source identity differs')
    elif name in ('numeric_positive', 'numeric_negative', 'boundary'):
        marker = 'FP64_BOUNDARY_CASE ' if name == 'boundary' else 'FP64_STRESS_CASE '
        rows = [dict(re.findall(r'(\w+)=([^\s]+)', line)) for line in raw.splitlines() if line.startswith(marker)]
        require(len(rows) == gate['counts']['calls'] and len({(r['name'], r['order']) for r in rows}) == len(rows),
                'Duplicate/missing numerical case: ' + name)
        require(all(r['finite'] == '1' and r['guards'] == '1' for r in rows), 'Numerical finite/guard failure')
        if name == 'numeric_negative':
            fail = [(r['name'], r['order']) for r in rows if r['pass'] == '0']
            expected = {(case, order) for case in ('fp64_loss_2p100', 'fp64_loss_tail_4097', 'large_exact_double_product')
                        for order in ('0', '1')}
            require(set(fail) == expected and len(fail) == 6 and 'FP64_SPLIT_STRESS_FAIL cases=11 orders=2' in raw,
                    'Negative control did not fail in exactly the expected cases')
        else:
            require(all(r['pass'] == '1' for r in rows) and raw.splitlines().count('EXTRA_PASS') == 1,
                    'Numerical/boundary positive gate incomplete')
            require(SOURCES[CANDIDATE] in raw, 'Numerical gate lacks candidate receipt')
    else:
        require(gate['source_sha256'] == SOURCES[CANDIDATE] and gate['fresh_extraction'] is True,
                'Fresh archive execution identity differs')
        require(gate['independent_review_pass'] is True, 'Archive full output review did not pass')
        require(gate['evidence'], 'Archive independent review evidence is required')
        for evidence in gate['evidence']:
            bound_evidence(evidence)
    return {'name': name, 'path': str(path), 'sha256': sha(path), 'counts': gate['counts'], 'status': gate['status']}


def parse_isa(path, paired, freeze):
    isa = strict_json(path)
    for version in SOURCES:
        receipt = isa['summaries'][version]['receipt']
        require(receipt['source_sha256'] == SOURCES[version]
                and receipt['binary_sha256'] == paired['receipts'][version]['binary_sha256'] == freeze['binaries'][version]
                and receipt['compile_flags_sha256'] == freeze['compile_flags_sha256'],
                'ISA is not from the byte-identical frozen matched ELF: ' + version)
    resources = {}
    for raw in isa['notes'][CANDIDATE]:
        target = re.search(r'amdhsa.target:\s*(.*)', raw)
        if not target or 'gfx906' not in target.group(1):
            continue
        for block in raw.split('  - .args:')[1:]:
            name = re.search(r'^\s*\.name:\s*(\S+)', block, re.M)
            if not name:
                continue
            keys = ('vgpr_count', 'sgpr_count', 'group_segment_fixed_size', 'private_segment_fixed_size', 'wavefront_size')
            fields = {key: re.search(r'^\s*\.' + key + r':\s*(\d+)', block, re.M) for key in keys}
            require(all(fields.values()), 'Incomplete actual ELF resource notes')
            resources[name.group(1)] = {k: int(v.group(1)) for k, v in fields.items()}
    kernels = []
    for token, label in (('csr_wave64_scalar_vector4', 'wave64 vector4'),
                         ('csr_wave64_scalar_dual4', 'wave64 dual4'),
                         ('csr_fp64_heavy_wide8', 'guarded FP64 wide8')):
        matches = [k for k in isa['summaries'][CANDIDATE]['kernels'] if token in k['name']]
        require(len(matches) == 1, 'ISA target kernel missing/duplicated')
        kernel = matches[0]
        resource = resources[kernel['name']]
        counts = kernel['instruction_counts']
        require(counts.get('v_readfirstlane_b32', 0) > 0 and counts.get('s_load_dwordx2', 0) > 0,
                'Actual readfirstlane/scalar-load evidence missing')
        kernels.append(dict(label=label, name=kernel['name'], instructions=kernel['static_instructions'],
                            readfirstlane=counts['v_readfirstlane_b32'], scalar_loads={k: v for k, v in counts.items() if k.startswith('s_load_')},
                            **resource))
    return isa, kernels


def validate_inputs(args):
    global SOURCES, FREEZE_SHA
    freeze_path = ROUND / 'acceptance-freeze.json'
    freeze = strict_json(freeze_path)
    require(freeze['candidates'] == EXPECTED_SOURCES and freeze['frozen'] is True, 'Wrong source freeze')
    SOURCES = dict(freeze['candidates'])
    FREEZE_SHA = sha(freeze_path)
    require(freeze['round'] == ROUND.name and freeze['protocol']['pairs'] == 6
            and freeze['protocol']['iters'] == 200 and freeze['protocol']['panels'] == ['public', 'holdout']
            and freeze['fixture_counts']['public'] == 6 and freeze['fixture_counts']['fresh_holdout'] == 20
            and freeze['fresh_holdout_generated_at_freeze'] is False, 'Wrong R2 final protocol/inventory')
    require(sha(ROUND / 'control/solution_template.hip') == SOURCES[CONTROL]
            and sha(ROUND / 'candidates/wave64_fp64_guarded.hip') == SOURCES[CANDIDATE], 'Frozen source changed')
    paired_path, aux_path, decision_path, isa_path = map(resolve_input, (args.paired, args.auxiliary, args.decision, args.isa))
    decision = strict_json(decision_path)
    require(decision['schema'] == 'problem2_final_delivery_decision_v1' and decision['allow_delivery'] is True
            and decision['qualified'] is True and decision['synthetic'] is False and decision['decision'] == 'PROMOTE_D429',
            'Decision does not allow real final delivery')
    require(decision['candidate_source_sha256'] == SOURCES[CANDIDATE]
            and decision['control_source_sha256'] == SOURCES[CONTROL]
            and decision['freeze_sha256'] == FREEZE_SHA, 'Decision source/freeze identity differs')
    require(isinstance(decision['created_utc'], str)
            and datetime.fromisoformat(decision['created_utc'].replace('Z', '+00:00')).utcoffset() is not None,
            'Decision requires an explicit timezone-aware timestamp')
    require(decision['paired_review_sha256'] == sha(paired_path)
            and decision['auxiliary_review_sha256'] == sha(aux_path), 'Decision does not bind the actual independent reviews')
    paired_doc, aux = strict_json(paired_path), strict_json(aux_path)
    require(len(paired_doc['panels']) == 1, 'Require exactly the final frozen six-pair review')
    paired = paired_doc['panels'][0]
    require(paired['status'] == 'MATCHED_EVIDENCE_PASS' and paired['scope'] == 'final_acceptance'
            and paired['pairs'] == 6 and paired['iterations'] == 200 and paired['process_count'] == 12
            and paired['row_count'] == 312 and set(paired['panels']) == {'public', 'holdout'},
            'Screen/incomplete measurement is not frozen final acceptance')
    qual_parser = import_parser('final_report_qualification_parser', ROUND / 'reviews/analyze_qualification.py')
    paired_log = resolve_input(paired['log'])
    require('SYNTHETIC' not in paired_log.read_text().upper(), 'Synthetic paired log cannot qualify')
    # Preserve the same path spelling because the parser emits it into its JSON.
    reaudited = qual_parser.audit(paired_log, True)
    reaudited['log'] = paired['log']  # Keep recorded spelling; resolved file bytes were re-audited.
    require(canonical(reaudited) == canonical(paired), 'Paired JSON differs from complete raw-log re-audit')
    require(aux['schema'] == 'frozen_auxiliary_independent_review_v1' and aux['parser_pass'] is True
            and aux['evidence_kind'] == 'saved_runner_logs' and aux['event_primary_metric_included'] is False
            and aux['source_sha256'] == SOURCES and aux['freeze_sha256'] == FREEZE_SHA,
            'Synthetic/incomplete auxiliary diagnostics cannot qualify')
    aux_parser = import_parser('final_report_auxiliary_parser', ROUND / 'reviews/analyze_auxiliary.py')
    reaudited_aux = aux_parser.analyze(resolve_input(aux['measure_evidence']['path']), resolve_input(aux['build_evidence']['path']))
    require(canonical(reaudited_aux) == canonical(aux), 'Auxiliary JSON differs from complete raw-log re-audit')
    cases = paired['cases']
    for panel, expected_count in (('public', 6), ('holdout', 20)):
        selected = [c for c in cases.values() if c['panel'] == panel]
        require(len(selected) == expected_count and paired['panels'][panel]['case_count'] == expected_count,
                'Final case inventory differs: ' + panel)
        for c in selected:
            require(len(c['raw_speedups']) == 6, 'Incomplete six-pair case')
            close(statistics.median(c['raw_speedups']), c['speedup_median'], 'paired median')
        close(gm(c['speedup_median'] for c in selected), paired['panels'][panel]['equal_case_gm'], panel + ' GM')
    require(cases[N40]['panel'] == 'public', 'Missing unchanged-N40 sensitivity case')
    sensitivity = gm(c['speedup_median'] for name, c in cases.items() if c['panel'] == 'public' and name != N40)
    sensitivity_pairs = [gm(c['raw_speedups'][i] for name,c in cases.items()
                            if c['panel'] == 'public' and name != N40) for i in range(6)]
    close(sensitivity, paired['public_without_N40']['equal_case_gm'], 'predeclared sensitivity GM')
    for i,value in enumerate(sensitivity_pairs):
        close(value, paired['public_without_N40']['per_pair'][i]['equal_case_geometric_mean'], 'sensitivity pair')
    acceptance = freeze['acceptance']
    require(paired['panels']['public']['equal_case_gm'] >= acceptance['public_gm_min']
            and paired['panels']['holdout']['equal_case_gm'] >= acceptance['fresh_holdout_gm_min']
            and sensitivity >= acceptance['public_gm_without_unchanged_N40_min'], 'Frozen performance thresholds did not pass')
    environment = decision['environment']
    required_environment = ('instance_id', 'pod', 'card', 'arch', 'wavefront_size', 'compute_units', 'dtk', 'hip_library')
    require(all(environment.get(k) not in (None, '') for k in required_environment)
            and environment['same_instance_verified'] is True and environment['arch'] == 'gfx906'
            and type(environment['wavefront_size']) is int and environment['wavefront_size'] == 64
            and type(environment['compute_units']) is int and environment['compute_units'] > 0,
            'Missing accepted same-instance environment identity')
    require(environment['evidence'], 'Environment review evidence is required')
    for item in environment['evidence']:
        bound_evidence(item)
    require(set(decision['gates']) == set(GATE_COUNTS), 'Missing/extra final delivery gate')
    gates = [read_log_gate(name, decision['gates'][name], environment) for name in GATE_COUNTS]
    regression = decision['regression_review']
    require(regression['accepted'] is True and regression['all_cases_and_pairs_reviewed'] is True
            and isinstance(regression['justification'], str) and regression['justification'].strip()
            and len(regression['justification']) <= 400,
            'Per-case/per-pair regression review is not complete')
    reviews = {(item['scope'], item['case']): item for item in regression['case_reviews']}
    require(len(reviews) == len(regression['case_reviews']), 'Duplicate regression disposition')
    needed = {('event', name) for name, c in cases.items() if any(x < 1 for x in c['raw_speedups'])}
    for scope in ('cold_first_call_wall', 'steady_serial_wall', 'dynamic_first_after_update_wall'):
        needed.update((scope, c['case']) for c in aux[scope]['per_case']
                      if any(p['candidate_delay_fraction'] > 0 for p in c['pairs']))
    require(needed <= set(reviews), 'Every measured regression needs an explicit disposition')
    for key in needed:
        item = reviews[key]
        require(item['disposition'] in ('accepted_with_rationale', 'measurement_variation') and item['rationale'].strip(),
                'Unresolved regression: ' + str(key))
    isa, kernels = parse_isa(isa_path, paired, freeze)
    manifest = strict_json(ROUND / 'data/holdout/manifest.json')
    require(len(manifest['cases']) == 20, 'Fresh holdout manifest must contain twenty cases')
    return dict(freeze=freeze, paired=paired, aux=aux, decision=decision, environment=environment, gates=gates,
                sensitivity=sensitivity, sensitivity_pairs=sensitivity_pairs, isa=isa, kernels=kernels, holdout_manifest=manifest,
                inputs={str(p): sha(p) for p in (freeze_path, paired_path, aux_path, decision_path, isa_path,
                    PARENT_ROUND/'reviews/screens-strict.json', PARENT_ROUND/'reviews/final-delivery-decision.json',
                    ROUND/'reviews/screen-independent.json', ROUND/'reviews/final-main-regression-review.json',
                    ROUND/'reviews/final-main-regression-review.md', ROUND/'reviews/final-combined-regression-review.json',
                    ROUND/'reviews/final-combined-regression-review.md', ROUND/'reviews/study/模拟答辩.md',
                    ROUND/'reviews/study/学习路径.md', ROUND/'reviews/study/给老师的进展.md')},
                regression_reviews=reviews)


def author(args, evidence):
    # Imports are delayed so validation/help do not require authoring libraries.
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, Table, TableStyle
    from reportlab.graphics.shapes import Drawing, Rect, Line, String
    import fitz

    package = Path(args.package_dir).resolve()
    output = Path(args.pdf_output).resolve()
    qa = Path(args.qa_dir).resolve()
    artifacts = (ROUND / 'artifacts').resolve()
    require(package.is_relative_to(artifacts) and package.name.startswith('final-package'), 'Package output must be a new final-package path')
    require(output.is_relative_to(artifacts / 'output/pdf') and output.name.startswith('problem2-final-report'), 'Unexpected PDF output path')
    require(qa.is_relative_to(artifacts / 'qa') and 'final' in qa.name, 'Unexpected final QA path')
    require(sha(package / '测试代码/solution_template.hip') == SOURCES[CANDIDATE], 'Final package source is not frozen d429')
    targets = (output, package / 'report.md', package / 'report.pdf')
    require(not qa.exists() and all(not p.exists() for p in targets), 'Refusing to overwrite existing report/QA artifacts')
    pdfmetrics.registerFont(TTFont('FinalChinese', args.font_regular, subfontIndex=0))
    pdfmetrics.registerFont(TTFont('FinalChineseBold', args.font_bold, subfontIndex=0))
    navy, teal, muted = (colors.HexColor(x) for x in ('#17344E', '#167B88', '#536778'))
    body = ParagraphStyle('final_body', fontName='FinalChinese', fontSize=10.1, leading=16.3, spaceAfter=10, textColor=navy, wordWrap='CJK')
    small = ParagraphStyle('final_small', parent=body, fontSize=8.0, leading=11.8, spaceAfter=3)
    title = ParagraphStyle('final_title', parent=body, fontName='FinalChineseBold', fontSize=20, leading=27, spaceAfter=16)
    sub = ParagraphStyle('final_sub', parent=body, fontName='FinalChineseBold', fontSize=12, leading=18, spaceAfter=9)
    pages, markdown = [], []

    def page(heading, blocks):
        flow, text = [Paragraph(escape(heading), title)], ['# ' + heading]
        for block in blocks:
            if not isinstance(block, tuple):
                flow.append(Paragraph(escape(block), body)); text.append(block)
                continue
            kind, value = block
            if kind == 'sub':
                flow.append(Paragraph(escape(value), sub)); text.append('## ' + value)
            elif kind == 'table':
                widths, rows = value
                table = Table([[Paragraph(escape(str(c)), small) for c in row] for row in rows], colWidths=widths, repeatRows=1, hAlign='LEFT')
                table.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#EAF1F6')),
                    ('VALIGN', (0, 0), (-1, -1), 'TOP'), ('TOPPADDING', (0, 0), (-1, -1), 5),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 5), ('LINEBELOW', (0, 0), (-1, 0), .6, teal),
                    ('LINEBELOW', (0, 1), (-1, -1), .25, colors.HexColor('#DDE6EB'))]))
                flow.extend([table, Spacer(1, 10)])
                text.extend(' / '.join(map(str, row)) for row in rows)
            elif kind == 'drawing':
                drawing, description = value
                flow.extend([drawing, Spacer(1, 10)]); text.append(description)
            else:
                raise ValueError('Unknown report block: ' + kind)
        pages.append(flow); markdown.append('\n\n'.join(text))

    paired, aux, decision, env = (evidence[k] for k in ('paired', 'aux', 'decision', 'environment'))
    cases = paired['cases']
    public = [(name, c) for name, c in cases.items() if c['panel'] == 'public']
    holdout = [(name, c) for name, c in cases.items() if c['panel'] == 'holdout']
    pub_gm = paired['panels']['public']['equal_case_gm']; hold_gm = paired['panels']['holdout']['equal_case_gm']
    dated = decision['created_utc']
    page('动态 CSR SpMM：最终技术报告', [
        ('sub', '第二题 · 冻结版本d429 · 独立证据与交付决定'),
        f'相对正式控制553，预声明剔除未改路径N40的公开五例GM为{evidence["sensitivity"]:.6f}×，约{100*(evidence["sensitivity"]-1):.2f}%吞吐提升、等效延迟下降{100*(1-1/evidence["sensitivity"]):.2f}%。冻结后新holdout20例GM为{hold_gm:.6f}×。这些是同一冻结协议六对AB/BA×200的记录实例结果。',
        f'完整公开六例冻结主指标为{pub_gm:.6f}×，但N40源码路径未改，六对表观速度比{min(cases[N40]["raw_speedups"]):.3f}..{max(cases[N40]["raw_speedups"]):.3f}且时序变化明显，其额外贡献不能归因于本轮内核优化；保留完整值和敏感性值，宣传采用后者。',
        '保留两项设计：对齐128≤N≤256或N≥512时whole-wave64行映射及标量CSR元数据载入；宽标量fallback用受误差界保护的FP64分段归约处理CTA内孤立重行。小N和其他分支保留原有路径。',
        '交付源码 SHA256：' + SOURCES[CANDIDATE],
        '对照源码 SHA256：' + SOURCES[CONTROL],
        '验收冻结 SHA256：' + FREEZE_SHA,
        f'接受实例：{env["instance_id"]}；Pod {env["pod"]}；设备{env["card"]}/{env["arch"]}。交付决定时间（UTC）：{dated}。',
        '官方正确性、扩展动态/偏移/stream、数值正负控、边界、辅助作用域及新解压包运行由交付JSON绑定实际日志。隐藏数据分布、官方评分、名次与获奖结果未知；工程交付通过不构成获奖保证。'])
    page('1. 计算与数值契约', [
        '稀疏矩阵乘稠密矩阵（Sparse Matrix-Dense Matrix Multiplication，SpMM）：C[M,N]=A[M,K]×B[K,N]。压缩稀疏行（Compressed Sparse Row，CSR）中row_ptr[r]..row_ptr[r+1]是行r的非零区间，col_idx[p]是B的行号。',
        '一个输出：C[r,j]=Σ values[p]×B[col_idx[p]×N+j]，p按原CSR顺序消费。B/C为行主序；API前三维为M,N,K，文件头为M,K,N。重复列重复累加，列序可以未排序，空行输出零。',
        '合法输入要求CSR边界和列号有效、数组存储足够，地址乘法先转换size_t。M≤0或N≤0直接返回。有效输出每次覆盖，不能依赖C旧值；动态同地址调用必须重新读取输入。',
        '公开参考按原p顺序double累加后转float；允许max_error≤0.001+0.0001×max_abs(reference)。扩展门禁额外检查finite、dirty-C覆盖和两端哨兵。NaN的比较可能不更新max_error，所以必须独立查finite。',
        '单次调用一个kernel、使用caller stream；无指针缓存、排序或格式转换，无host端读取设备nnz，无scratch分配，无第三方SpMM/GEMM。可选ns_spmm_fused_mask保持模板no-op，未计入成果。'])
    dispatch = [['输入条件', 'block / N tile', '实现'],
        ['B/C 16B对齐，N%4=0，128≤N≤256', '64×4 / 256', 'wave64 vector4+p4'],
        ['同样对齐，N≥512', '64×4 / 512', 'wave64 dual float4+p1'],
        ['同样对齐，256<N<512', '32×8 / 256', '原dual float4+p1'],
        ['同样对齐，N<128', '32×8 / 128', '原small vector4+p4'],
        ['其余N≤256', '32×8 / 64', '原Regs2+p4'],
        ['其余N>256', '32×8 / 256', 'guarded FP64 / coop fallback']]
    diagram = Drawing(471,150)
    for y, label, description in [(109,'wave64','一行 / lane0..63 / 每lane四列'),(53,'dual4','同一行 / j0=lane×4 / j1=j0+256')]:
        diagram.add(String(0,y+12,label,fontName='FinalChineseBold',fontSize=10,fillColor=navy))
        for lane in range(8):
            diagram.add(Rect(72+lane*46,y,43,28,fillColor=colors.HexColor('#EAF1F6'),strokeColor=teal))
            diagram.add(String(77+lane*46,y+9,f'{lane*8}..{lane*8+7}',fontName='FinalChinese',fontSize=8,fillColor=navy))
        diagram.add(String(72,y-16,description,fontName='FinalChinese',fontSize=9,fillColor=muted))
    page('2. 分派与线程负责的输出', [('table',([205,100,166],dispatch)),
        ('drawing',(diagram,'图：whole-wave路径的行与列映射。block含四个wave，各处理一行。')),
        'float4的起始j为4倍数；N%4=0与16B基址共同保证向量访问有效。偏移4B走标量，偏移16B仍可对齐。whole-wave dual4第二组独立检查j1<N。N512从原两个列tile变为一个；aligned N260/N320回原32-lane dual4，避免不足一个512列tile的已观察回退。',
        'Group32标量fallback一wave含两行，width32 shuffle隔离行组。M/N尾线程屏蔽无效B/C访问，但仍参与需要的元数据通信和CTA同步。'])
    isa_rows = [['实际gfx906 kernel', 'VGPR', 'SGPR', 'LDS B', 'private B', '静态指令']]
    for k in evidence['kernels']:
        isa_rows.append([k['label'],k['vgpr_count'],k['sgpr_count'],k['group_segment_fixed_size'],k['private_segment_fixed_size'],k['instructions']])
    page('3. readfirstlane 的实际 ELF 证据', [
        'block.x=64使同wave的threadIdx.y与row_index相同；在输出列mask之前调用__builtin_amdgcn_readfirstlane，向编译器显式表达wave共享行号。CSR的row_ptr、ci和value随后可走标量寄存器与标量读取；B仍按lane的输出列gather。',
        ('table',([176,46,46,72,64,67],isa_rows)),
        'ISA来源为reviews/matched-actual-isa.json及绑定的真实提取日志。它提取的是matched完整计时入口，不是单独probe。生成器逐版核对source、normalized flags与binary SHA；本次最终matched ELF与冻结及此前提取对象逐字节相同。',
        '候选 matched ELF：' + paired['receipts'][CANDIDATE]['binary_sha256'],
        'control matched ELF：' + paired['receipts'][CONTROL]['binary_sha256'],
        'vector4/dual4实际指令含v_readfirstlane及s_load_dword/x2（vector4还含x4）。仅出现s_load不够，kernarg也通过标量指令载入；地址数据流审计必须区分参数与CSR循环。',
        '静态VGPR/SGPR、LDS与指令证据不直接证明动态occupancy、cache命中或HBM流量。新实现同时改变行组、tile与元数据路径；未做完全隔离三因素的消融，不能把全部收益归因于SGPR。'])
    page('4. 孤立重行：分段、同步与回退', [
        '宽标量kernel每CTA八行，先统一检查当前CTA总nnz；总数<1024就执行原cooperative路径并在第一处barrier前退出。否则发布八行长度、同步，并选最大行及次大行。',
        '最大行度≥1024且≥4×次大行度才拆分唯一owner。成簇重行往往拒绝；它解决CTA内孤立重行，不是跨CTA全局负载均衡。其他行由原slot按原FP32顺序计算。',
        '第s槽处理[begin+floor(degree×s/8), begin+floor(degree×(s+1)/8))。边界相接、无遗漏，size_t防止中间乘法溢出；M尾槽仍协助owner，不能提前从kernel返回。',
        '各slot累加八个double partial，同时累计绝对乘积量，向LDS发布后第二次同步。owner按固定segment顺序归约并唯一写C；非owner此后退出，没有后续CTA barrier。',
        'LDS为16384B partial+2048B绝对量+32B长度，共18464B，实际ELF notes再次确认。即使guard拒绝，kernel静态LDS和最大寄存器分配仍存在；不能称fallback零开销。aligned路径为另一个kernel且LDS为0。',
        '有限FP32操作数先转double再乘，乘积可精确表示；double加法顺序仍可能改变checker参考。差异界E=4×eps_double×degree×sum_abs，再加双方转float的舍入及次正规项；bound≤0.0005才接受，其他输出按原p顺序double重算。',
        '0.0005小于0.001绝对容差底线。推导依赖合法有限输入、IEEE操作和冻结的不重关联编译配置；不宣称任意有限CSR的所有原FP32回退都满足checker。'])
    counts = decision['gates']
    gate_rows = [['同实例实际门禁', '库存 / 结果'],
        ['官方完整入口：control / candidate',f'{counts["official_control"]["counts"]["correctness_pass"]}/18与{counts["official_candidate"]["counts"]["correctness_pass"]}/18；各6项性能'],
        ['扩展套件：control / candidate','各111 static / 56 dynamic / 90 offset / 4 stream families'],
        ['guarded 数值正例',f'{counts["numeric_positive"]["counts"]["passed"]}/{counts["numeric_positive"]["counts"]["calls"]}'],
        ['ungated 数值负控',f'{counts["numeric_negative"]["counts"]["expected_failures"]}次预期FAIL / {counts["numeric_negative"]["counts"]["passed"]}次PASS / exit1'],
        ['阈值与尾CTA',f'{counts["boundary"]["counts"]["passed"]}/{counts["boundary"]["counts"]["calls"]}'],
        ['新解压包运行','编译及独立审查PASS / 18正确性 / 6性能']]
    page('5. 数值反例与正确性门禁', [('table',([231,240],gate_rows)),
        '真实反例是2^100、-2^100与1跨段分布：无门禁分段结果0，而原p顺序参考1。另有尾行4097、巨大精确double乘积；三类各正反两序，共六次明确FAIL，max_error=1、容差约0.0011，finite与哨兵仍通过。',
        '保留负控exit1及全部22条观察，不能洗成成功；它说明误差保护在可触发反例中确有作用。正例覆盖FP32消失小量/溢出、FP64抵消、未排序重复列、cluster拒绝、尾行与次正规转换。',
        '边界覆盖degree1023/1024/1025，最大/次大比率边缘255/256/257，以及M7/8/9/17。case逐条finite、guard、input unchanged与reference核验。',
        '每项最终数量取自交付JSON，并核对绑定原始日志与保存退出码；控制与候选同实例的独立门禁不能由旧Z100失败、历史Z200结果或parser synthetic自测替代。'])
    chart = Drawing(471,236); left=127; width=277
    max_ratio=max(1.5,max(c['speedup_median'] for _,c in public)*1.14);scale=width/max_ratio
    for index,(name,c) in enumerate(public):
        y=199-index*28;value=c['speedup_median']
        chart.add(String(0,y+5,LABELS.get(name,name),fontName='FinalChinese',fontSize=8.6,fillColor=navy))
        chart.add(Rect(left,y,value*scale,16,fillColor=teal if value>=1 else muted,strokeColor=None))
        chart.add(String(left+value*scale+5,y+4,f'{value:.3f}x',fontName='FinalChinese',fontSize=8,fillColor=navy))
    chart.add(Line(left+scale,36,left+scale,223,strokeColor=muted,strokeWidth=.6))
    chart.add(String(left,12,'control / candidate：六对比值的中位数',fontName='FinalChinese',fontSize=9,fillColor=navy))
    pub_rows=[['公开case','中位比值','delay %','六对范围']]
    for name,c in public:
        pub_rows.append([LABELS[name],f'{c["speedup_median"]:.5f}x',f'{c["median_delay_percent"]:+.2f}',f'{min(c["raw_speedups"]):.3f}..{max(c["raw_speedups"]):.3f}'])
    page('6. 公开六例与 N40 敏感性', [('drawing',(chart,'图：final event公开六例；N40原样保留但不归因优化，竖线1.0为持平。')),
        ('table',([167,92,78,134],pub_rows)),
        f'保守解释采用预声明的去N40五例GM={evidence["sensitivity"]:.6f}×：吞吐提升{100*(evidence["sensitivity"]-1):.2f}%，等效延迟下降{100*(1-1/evidence["sensitivity"]):.2f}%；六个pair GM范围{min(evidence["sensitivity_pairs"]):.6f}..{max(evidence["sensitivity_pairs"]):.6f}。完整六例GM={pub_gm:.6f}×保留，两项均过冻结1.05门槛。',
        f'N40代码路径未变，表观速度比从{min(cases[N40]["raw_speedups"]):.3f}到{max(cases[N40]["raw_speedups"]):.3f}；不能把其贡献算成确定的新算法收益，时序波动的具体成因未测明。block六对均慢、中位+{cases["block_1024x1024x256_d25.bin"]["median_delay_percent"]:.3f}%是明确代价；不能因GM通过而隐去。',
        '正delay表示候选更慢。速度比x的吞吐提升是100×(x-1)%，延迟下降是100×(1-1/x)%，不能混用；保留全部pair与独立first/steady wall口径，不删不利轮次、不混入框架naive baseline。'])
    metadata={c['file']:c for c in evidence['holdout_manifest']['cases']}
    hold_rows=[]
    for name,c in holdout:
        m=metadata[name];shape=m if 'M' in m else m['shape']
        hold_rows.append([name.removesuffix('.bin'),'/'.join(str(shape[k]) for k in ('M','K','N')),f'{c["speedup_median"]:.4f}x',f'{c["median_delay_percent"]:+.2f}'])
    worst=paired['panels']['holdout']
    hold_header=['冻结后新holdout case','M / K / N','中位比值','delay %']
    page('7. 冻结后新 holdout 二十例（1/2）', [('table',([239,103,73,56],[hold_header]+hold_rows[:10])),
        f'新holdout等case GM={hold_gm:.6f}×；最差例为{worst["worst_case"]}，中位delay={worst["worst_median_delay_percent"]:+.2f}%。source、guard、dispatch及6对×200协议先冻结，再生成新seed输入并首次测量。',
        '旧轮十二例已经用于设计，只能合入exposed tuning22；本页起的二十例使用新独立seed，不能把同名旧文件的成绩复制过来。'])
    page('7. 冻结后新 holdout 二十例（2/2）', [('table',([239,103,73,56],[hold_header]+hold_rows[10:])),
        '新面板含孤立重行、排序/未排序、cluster、小标量、degree1023/1024边界及N288/352/384/448/480/512/640/516；用于核验中宽分派边界的泛化，不代表hidden分布。',
        '输入逐文件SHA与CSR合法性保留；reference元数据按原p显式double相加核对。首次测量后不再改本轮source/guard/dispatch；重测同一面板也不能再次称作未暴露holdout。'])
    regression_rows=[]
    for name,c in cases.items():
        ratios=c['raw_speedups'];prefix='P ' if c['panel']=='public' else 'H '
        regression_rows.append([prefix+LABELS.get(name,name.removesuffix('.bin')),f'{c["median_delay_percent"]:+.2f}',sum(x<1 for x in ratios),','.join(str(i) for i,x in enumerate(ratios) if 1/x-1>.1) or '无',f'{min(ratios):.3f}..{max(ratios):.3f}'])
    regression_header=['case (P公开 / H留出)','中位delay %','慢pair / 6','>10% pair','比值min..max']
    page('8. 全 case 与每个 pair 的回退审查（1/2）', [('table',([226,70,59,54,62],[regression_header]+regression_rows[:13])),
        '每pair delay=100×(candidate/control-1)；表中列出六对中的慢pair与>10%延迟pair，不用总GM掩盖局部退化。完整control/candidate时间和逐pair值保留在独立JSON与raw log。'])
    page('8. 全 case 与每个 pair 的回退审查（2/2）', [('table',([226,70,59,54,62],[regression_header]+regression_rows[13:])),
        decision['regression_review']['justification'],
        f'N127保留原small-scalar路径：中位delay +{cases["dh08_n127_small_scalar.bin"]["median_delay_percent"]:.3f}%，六对delay%为' + ', '.join(f'{100*(1/x-1):+.2f}' for x in cases['dh08_n127_small_scalar.bin']['raw_speedups']) + '。AB三对改善、BA三对回退，属顺序相关观察，成因未测明；两对>10%仍保留，未当作六对持续退化。',
        '每个曾变慢的event及辅助case均须在交付决定给出明确理由；缺一项就拒绝authoring。已冻结规则拒绝无法解释的六对均>10%回退及持续N260 dynamic帧>10%回退；未知hidden权重不能为持续回退自动辩护。'])
    cold_n40 = next(c for c in aux['cold_first_call_wall']['per_case'] if c['case'] == N40)
    steady_n40 = next(c for c in aux['steady_serial_wall']['per_case'] if c['case'] == N40)
    aux_rows=[['独立wall scope / case','六对中位比值','>10% pair']]
    for scope,label in (('cold_first_call_wall','first'),('steady_serial_wall','steady'),('dynamic_first_after_update_wall','dynamic')):
        for c in aux[scope]['per_case']:
            aux_rows.append([label+' / '+LABELS.get(c['case'],c['case'].removesuffix('.bin')),f'{c["median_of_six_paired_ratios"]:.5f}x',','.join(map(str,c['delay_over_10_percent_pairs'])) or '无'])
    page('9. Cold / serial / dynamic 的独立作用域', [('table',([292,101,78],aux_rows)),
        f'三项独立等case GM：first={aux["cold_first_call_wall"]["equal_case_geometric_mean"]:.6f}×；steady serial={aux["steady_serial_wall"]["equal_case_geometric_mean"]:.6f}×；dynamic first={aux["dynamic_first_after_update_wall"]["equal_case_geometric_mean"]:.6f}×。未合入主event指标，未冻结这些scope的性能通过阈值。',
        f'N40 cold-first六对均慢，中位速度比{cold_n40["median_of_six_paired_ratios"]:.6f}×、延迟+{100*(1/cold_n40["median_of_six_paired_ratios"]-1):.3f}%，pair{cold_n40["delay_over_10_percent_pairs"]}超过10%；serial-wall六对也均慢，中位延迟+{100*(1/steady_n40["median_of_six_paired_ratios"]-1):.3f}%。这是保留方案的实际代价，不与N40 event表观收益抵消；较大module只是未验证的成因假设。',
        'cold first是新进程首次ns_spmm加requested非默认stream wait，加载、runtime/init、allocation、H2D与检查在外。steady是first后5次warmup及200次serial call+wait的中位数。',
        'dynamic是同地址四个N260更新帧，各200次外部upload/poison/sync后的首次operator+wait，不用HIP events；准备与核验在外。48个进程、冷7416次验证及动态9600次测量验证由原日志解析器完整核对。',
        'N260四帧已恢复原dual4，本轮各帧中位近持平且24个pair均无>10%延迟，旧约41%持续回退未复现；仍保留小幅反向pair。面向冻结的重复event主目标接受量化首调用成本，首次调用敏感场景保留553回滚；不以未知hidden权重或综合GM掩盖成本。',
        'aux ELF未列入acceptance-freeze，而是由成功build bundle与measure逐字节receipt绑定。dynamic日志没有reference_inf；parser检查finite error≤所记录tolerance，不能宣称独立重算非零帧全部global tolerance。requested-stream功能依赖仍由stage3门禁支持。'])
    env_rows=[['环境字段','真实接受实例记录']]+[[label,str(env[key])] for label,key in (
        ('instance / Pod','instance_id'),('Pod','pod'),('card / target','card'),('arch','arch'),
        ('wavefront / CU','wavefront_size'),('compute units','compute_units'),('DTK','dtk'),('HIP library','hip_library'))]
    page('10. 同实例环境与复现计时协议', [('table',([126,345],env_rows)),
        '接受证据来自10月16日北京时间08:12至08:41的运行；主测量与辅助测量前后Pod UID、源码和ELF一致。17:25查询时平台已创建另一Pending Pod，未沿用旧就绪结论。归档日志未直接回传UID，其实例关联依据紧邻前检查及唯一Pod路由；归档计时不计入主指标。',
        '两侧受保护相同evaluator/header/CMake，-O3、C++17、gfx906/gfx926/gfx928/gfx936，相同DTK LLVM选项，无fast-math。每版raw flags含不同include目录，规范化仅替换构建源码目录，再校验共同flags SHA。',
        '主指标完整ns_spmm event call：5warmup，default-stream HIP events，C偏移16B及两端哨兵，计时前后完整double参考与finite核验。naive baseline不计时，baseline相关字段为null。',
        '六对AB BA AB BA AB BA；每对两独立进程，两侧固定相同case顺序，每process×200。每case先取六个control/candidate比值中位，再按case等权GM。source、wrapper、matched CMake、flags、actual ELF、data和protected manifest严格绑定。'])
    screen=strict_json(PARENT_ROUND/'reviews/screens-strict.json')
    historical={name:report for panel in screen['panels'] for name,report in panel['reports'].items()}
    failures=[['历史筛选机制 (不是final)','公开screen GM','处置']]
    for name,label,reason in [('csr_nt_load','CSR NT load','无净收益；hint语义与代码生成须分开'),
        ('n_tile_phases','N tile分相','额外launch计入；N512回退'),('ordered_prefetch8','ordered p8','依赖/寄存器成本抵消预取'),
        ('dense_k_reuse','dense-K LDS','未排序CSR的游标等待/回退global'),('coop_float4','broad coop float4','跨case回退，N40波动影响总GM')]:
        failures.append([label,f'{historical[name]["equal_case_gm"]:.6f}x',reason])
    prior=strict_json(PARENT_ROUND/'reviews/final-delivery-decision.json')
    require(prior['decision'] == 'REJECT_421_KEEP_553' and prior['allow_delivery'] is False, 'Parent rejection record missing')
    page('11. 失败机制与包内复现', [('table',([155,87,229],failures)),
        '旧421虽有公开GM 1.194623×与旧留出GM 1.794457×，仍因N320约13%和N260 heavy dynamic约41%的六对持续回退而拒绝。本轮仅以通用宽度条件恢复aligned 256<N<512的原dual4；未改旧轮源码、guard、freeze或成绩。',
        '这些数字由历史screen JSON读取，单独标为筛选证据，未进入最终主指标。失败说明当前具体实现没有净收益，不证明所有预取、共享或dense tile在硬件上不可行。',
        'gather-only改XOR会改变指令、依赖及寄存器，不能称内存地板；same-nnz行均匀化同时改变行边界和cache，不能唯一归因于负载。空kernel的其他测次也不能作为可普遍扣除的launch常数。',
        '实卡新解压运行的是冻结源码source-check ZIP；最终含PDF和文档ZIP另行封装，须校验其代码、验证器和数据与已测源码包逐字一致。先python3 scripts/reproduce.py verify，再./build.sh --out <新目录>；每次结果独立保存。',
        '配对命令：python3 scripts/reproduce.py paired --panel public --data-dir <官方数据目录> --out <新目录> --pairs 6 --iters 200；holdout命令更换--panel holdout并省去--data-dir。gates在独立--out目录重放数值/动态/offset/stream。',
        'public便携命令直接执行原evaluator，逐进程检查18正确性与6性能；框架naive baseline不同于本报告553控制。复现新结果不得拼接到旧screen或本次final六对。'])
    questions = [
        '1. C=A×B的形状是什么？文件M,K,N如何变为API M,N,K？',
        '2. 给一行CSR，现场手算C[r,j]；重复列和空行如何处理？',
        '3. N512、lane37的两组float4负责哪些列？为何N260现在走原dual4？',
        '4. N40/124/128/256/257/260及4B偏移各进入哪个dispatch？',
        '5. readfirstlane何时合法？在block(32,8)直接使用会错哪半行？',
        '6. 怎样从actual matched ELF区分kernarg与CSR的s_load？',
        '7. p4预载与多个partial sum有何区别？是否保持更新顺序？',
        '8. 为什么两个FP32数的double精确乘积仍不保证归约安全？',
        '9. difference_bound包含什么？为什么0.0005不依赖全局norm？',
        '10. degree与最大/次大条件选谁？cluster为何通常拒绝？',
        '11. degree1031的八段边界如何写？谁唯一写owner输出？',
        '12. 两处barrier为何不死锁？M/N尾线程能否提前return？',
        '13. 18464B LDS来自哪些数组？guard false能免去静态成本吗？',
        '14. dynamic/offset/非默认stream分别检验哪种失败机制？',
        '15. event / cold-first / serial / dynamic-first各计入什么？',
        '16. 对真实回退如何解释？为何六对GM不能推断hidden评分或获奖？']
    page('12. 模拟答辩：十六个代码问题', [('sub','每次抽三问，先回答，再在源码/真实日志中定位')]+questions+[
        '完整study/模拟答辩.md按16问提供手算、应答要点及追问；最终源码与证据以包内冻结d429及final JSON为准。不得背screen数字冒充最终结果。',
        '最后五分钟：沿aligned N512跟踪ns_spmm→whole-wave；再换非对齐N513孤立重行，走guard、partial、barrier、bound与重算。打开一份raw log解释改善与回退各一项。'])
    study=[['节点','读代码与练习','口头通过标准'],['1 CSR/形状','ns_spmm.h、loader、cpu_ref；手算两行','维度顺序、B/C地址、空行重复列'],
        ['2 owner/tile','wave64 vector4/dual4与wide scalar','画M/N尾与每输出唯一owner'],['3 dispatch','ns_spmm与各launch；改变N及offset','当场分类全部路径、指出caller stream'],
        ['4 SGPR/ISA','readfirstlane、actual ELF数据流','区分参数/CSR载入、静态/动态证据'],['5 数值保序','p4、checker、FP32/FP64反例','重现抵消、容差、NaN漏检'],
        ['6 guarded重行','select_owner、两barrier、bound','手算8段、解释LDS成本及double重算'],['7 动态/stream','同地址更新、offset、两流依赖','说明每门禁检验的失效模式'],
        ['8 实验/交付','raw六对、GM、freeze与manifest','复算一例与GM、解释回退和未知范围']]
    page('13. 八节点学习路径与结论边界', [('table',([93,194,184],study)),
        'study/学习路径.md每节点包含前置、读代码、手算、动手和口头标准。按读→手算→独立副本练习→口述推进；官方输入、evaluator、冻结源码与交付包作为只读。目标是现场独立解释代码和证据。',
        '本报告证明冻结实现于记录实例/输入面板、指定compiler与计时scope下的工程结果。没有测量动态occupancy、cache hit或完整HBM流量；没有证明硬件理论上限；没有官方hidden形状、权重、分数或对手成绩。',
        'FP64仅用于wide scalar中满足孤立度条件的owner；普通回退仍是原FP32。任意强抵消/非法CSR不在通过门禁所证明的全域保证中。不同card/image/compiler需重新建证据链，不能沿用本次结果。',
        '复现索引：acceptance-freeze.json；evidence/final-paired-independent.json；evidence/final-auxiliary-independent.json；evidence/final-delivery-decision.json；evidence/matched-actual-isa.json；真实run.log/exit-code与全包manifest。',
        '源与guard在新holdout前冻结，最终依据实际六对、全case回退审查和独立门禁作交付决定。旧控制与旧交付保留以供回滚；本报告不把工程目标与获奖保证等同。'])
    require(len(pages) == 16, 'Unexpected report design page count')
    output.parent.mkdir(parents=True, exist_ok=True)
    qa.parent.mkdir(parents=True, exist_ok=True)
    temp_root=artifacts/'tmp/pdfs';temp_root.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='final-report-', dir=temp_root) as temp:
        temp=Path(temp);pdf=temp/'report.pdf';render=temp/'render';render.mkdir()
        story=[]
        for index,flow in enumerate(pages):
            if index:story.append(PageBreak())
            story.extend(flow)
        def footer(canvas,doc):
            canvas.saveState();canvas.setFont('FinalChinese',8);canvas.setFillColor(muted)
            canvas.drawString(52,29,'第二题最终技术报告 · 冻结d429 · 独立日志证据');canvas.drawRightString(A4[0]-52,29,str(doc.page));canvas.restoreState()
        SimpleDocTemplate(str(pdf),pagesize=A4,leftMargin=52,rightMargin=52,topMargin=48,bottomMargin=49,
                          title='第二题动态CSR SpMM最终技术报告',author='参赛实现技术报告').build(story,onFirstPage=footer,onLaterPages=footer)
        document=fitz.open(pdf)
        require(len(document)==len(pages) and len(document)<=20,'An intended page overflowed or page limit was exceeded')
        texts=[];bbox_checks=[]
        for index,p in enumerate(document):
            text=p.get_text();require(text.strip() and '\ufffd' not in text,'Missing/replacement PDF text')
            require(len(p.get_text('blocks'))>1,'Empty report page')
            blocks=p.get_text('blocks')
            inside=all(b[0]>=35 and b[1]>=25 and b[2]<=A4[0]-35 and b[3]<=A4[1]-20 for b in blocks)
            require(inside,'Extracted text outside page-safe bounds: '+str(index+1))
            texts.append(text);bbox_checks.append(dict(page=index+1,text_blocks_inside_page=True))
        poppler=shutil.which('pdftoppm')
        if poppler:
            subprocess.run([poppler,'-r','110','-png',str(pdf),str(render/'page')],check=True,capture_output=True)
            images=sorted(render.glob('page-*.png'))
            require(len(images)==len(document),'Poppler did not render every page')
            for index,png in enumerate(images):png.rename(render/f'qa-{index+1:02}.png')
            renderer='pdftoppm 110dpi'
        else:
            for index,p in enumerate(document):p.get_pixmap(matrix=fitz.Matrix(1.5,1.5)).save(render/f'qa-{index+1:02}.png')
            renderer='PyMuPDF 108dpi; Poppler unavailable'
        (render/'extracted.txt').write_text('\n\n'.join(texts))
        review=dict(schema='problem2_final_report_qa_v1',created_utc=datetime.now(timezone.utc).isoformat(),
                    page_count=len(document),max_pages=20,rendered_pages=len(document),renderer=renderer,
                    visual_review='pending_manual_page_by_page_inspection',source_sha256=SOURCES[CANDIDATE],
                    freeze_sha256=FREEZE_SHA,pdf_sha256=sha(pdf),inputs=evidence['inputs'],text_bounds=bbox_checks,
                    qualification='real saved runner logs re-audited; explicit PROMOTE_D429 decision accepted',
                    fonts='STHeiti embedded TrueType',generator_sha256=sha(Path(__file__)))
        (render/'review.json').write_text(json.dumps(review,ensure_ascii=False,indent=2)+'\n')
        # Publish only after all evidence, pagination, text-bounds and render checks pass.
        qa.mkdir(exist_ok=False)
        for path in render.iterdir():shutil.copyfile(path,qa/path.name)
        for path in (output, package/'report.pdf'):
            with path.open('xb') as handle:handle.write(pdf.read_bytes())
        with (package/'report.md').open('x') as handle:handle.write('\n\n---\n\n'.join(markdown)+'\n')
    return review


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--paired',type=Path,default=ROUND/'reviews/final-paired-independent.json')
    parser.add_argument('--auxiliary',type=Path,default=ROUND/'reviews/final-auxiliary-independent.json')
    parser.add_argument('--decision',type=Path,default=ROUND/'reviews/final-delivery-decision.json')
    parser.add_argument('--isa',type=Path,default=ROUND/'reviews/matched-actual-isa.json')
    parser.add_argument('--package-dir',type=Path,default=ROUND/'artifacts/final-package')
    parser.add_argument('--pdf-output',type=Path,default=ROUND/'artifacts/output/pdf/problem2-final-report.pdf')
    parser.add_argument('--qa-dir',type=Path,default=ROUND/'artifacts/qa/final-report')
    parser.add_argument('--font-regular',default='/System/Library/Fonts/STHeiti Light.ttc')
    parser.add_argument('--font-bold',default='/System/Library/Fonts/STHeiti Medium.ttc')
    parser.add_argument('--validate-only',action='store_true',help='Re-audit evidence and decision without creating files.')
    args=parser.parse_args()
    evidence=validate_inputs(args)
    if args.validate_only:
        print(json.dumps(dict(status='FINAL_REPORT_INPUTS_PASS',source_sha256=SOURCES[CANDIDATE],
                              public_gm=evidence['paired']['panels']['public']['equal_case_gm'],
                              public_gm_without_N40=evidence['sensitivity'],
                              holdout_gm=evidence['paired']['panels']['holdout']['equal_case_gm']),ensure_ascii=False))
    else:
        print(json.dumps(author(args,evidence),ensure_ascii=False))


if __name__=='__main__':
    try:
        main()
    except (ValueError,KeyError,OSError,SyntaxError,json.JSONDecodeError) as error:
        raise SystemExit('FINAL_REPORT_REFUSED '+str(error))
