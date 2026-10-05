#!/usr/bin/env python3
"""Render the frozen evidence report. Requires final decision and real auxiliary results."""
import hashlib
import json
from pathlib import Path
from html import escape
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, Table, TableStyle
from reportlab.graphics.shapes import Drawing, Rect, Line, String
import fitz

REPO = Path(__file__).resolve().parents[2]
DELIVERY = Path(__file__).resolve().parents[1]
FRONT = REPO / 'experiments/frontier-round-20261004-052536'
DEEP = REPO / 'experiments/deep-round-20261003-103108'
# REPO is problem-2; intentionally read immutable experiment evidence directly.
load = lambda p: json.loads(p.read_text())
digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    old = load(DEEP / 'results.json')
    q = load(FRONT / 'final-paired/q01-shortfast-20261005/paired-results.json')
    decision = load(FRONT / 'decision.json')
    aux = load(FRONT / 'paired-barrier-diagnostics/q01-barrier6-20261005/independent-paired-results.json')
    clean = load(DELIVERY / 'clean-build-review.json')
    assert decision['formal_source_sha256'] == digest(REPO / '第二题/测试代码/solution_template.hip')
    assert decision['promotion'] is False, 'Rewrite report around any different final decision.'
    assert clean['pass'] is True
    pdfmetrics.registerFont(TTFont('Chinese', '/System/Library/Fonts/STHeiti Light.ttc', subfontIndex=0))
    pdfmetrics.registerFont(TTFont('ChineseBold', '/System/Library/Fonts/STHeiti Medium.ttc', subfontIndex=0))
    navy = colors.HexColor('#17344E'); teal = colors.HexColor('#167B88')
    body = ParagraphStyle('body', fontName='Chinese', fontSize=10.4, leading=17.1,
                          textColor=navy, spaceAfter=9, wordWrap='CJK', alignment=TA_LEFT)
    small = ParagraphStyle('small', parent=body, fontSize=8.7, leading=13, spaceAfter=5)
    title = ParagraphStyle('title', parent=body, fontName='ChineseBold', fontSize=21, leading=29, spaceAfter=19)
    sub = ParagraphStyle('sub', parent=body, fontName='ChineseBold', fontSize=12.2, leading=19, spaceAfter=9)
    pages = []; md_pages = []
    def page(t, blocks):
        flow = [Paragraph(escape(t), title)]
        md = ['# ' + t]
        for block in blocks:
            if isinstance(block, tuple):
                kind, value = block
                if kind == 'subtitle':
                    flow.append(Paragraph(escape(value), sub)); md.append('## ' + value)
                elif kind == 'bars':
                    flow.append(bars(value, navy, teal)); flow.append(Spacer(1, 10))
                    md.extend('- ' + label + ': ' + format(v, '.6f') + '×' for label, v in value)
                elif kind == 'table':
                    table = Table([[Paragraph(escape(str(c)), small) for c in row] for row in value],
                                  colWidths=[177, 83, 83, 100], repeatRows=1, hAlign='LEFT')
                    table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#EAF1F6')),
                       ('VALIGN',(0,0),(-1,-1),'TOP'),('BOTTOMPADDING',(0,0),(-1,-1),7),
                       ('TOPPADDING',(0,0),(-1,-1),7),('LINEBELOW',(0,0),(-1,0),.6,teal),
                       ('LINEBELOW',(0,1),(-1,-1),.25,colors.HexColor('#DDE6EB'))]))
                    flow.append(table); flow.append(Spacer(1, 12))
                    md.extend(' / '.join(map(str, row)) for row in value)
                else: raise ValueError(kind)
            else:
                flow.append(Paragraph(escape(block), body)); md.append(block)
        pages.append(flow); md_pages.append('\n\n'.join(md))

    public = [c for c in old['cases'] if c['panel']=='public-fixed' and c['scope']=='precision_event_batch']
    public.sort(key=lambda c:c['case'])
    labels = {'block_1024x1024x256_d25.bin':'Block N256',
              'extreme_2048x2048x512_d1pct.bin':'Extreme N512',
              'longtail_1024x1024x256_d5.bin':'Longtail N256',
              'misaligned_250x130x40_d30.bin':'N40',
              'uniform_1024x1024x256_d50.bin':'Uniform N256',
              'uniform_2048x2048x512_d10.bin':'Uniform N512'}
    aux_cases = aux.get('cases', [])
    def ratio(c): return c['paired_speedups']['median']
    page('动态 CSR SpMM：实现、优化与验收', [
        ('subtitle','第二题技术报告 · 2026-10-05 · 最终冻结版本'),
        '本实现针对行主序 fp32 的 C=A×B，使用 HIP/C++17 自主编写 CSR SpMM。通过形状与对齐条件选择四条无状态路径：小尺寸 float4+p4、小尺寸标量预载、宽尺寸双 float4、宽尺寸协作读取 CSR。每次有效调用只发射一个 kernel，保留输入 CSR 的逐项累加顺序。',
        '最终提交保留 composite_r2p4_dual4_coop，源码 SHA256 为 '+decision['formal_source_sha256']+'。本轮长行 LDS 候选只保留为研究证据，未移植进正式源码。',
        '相对上一轮已优化 p4，正式组合的公开六例主指标为 1.043621×，独立十二例留出为 1.610160×；六轮独立进程配对，每进程 200 次。公开正确性 18/18 通过。上述数值是本地验收指标，不是官方评分或隐藏集收益预测。',
        '后续 frontier 轮在独立冻结后检验长行候选：公开主指标 '+format(q['primary']['geomean_of_case_median_paired_speedups'],'.6f')+'×、新十二例留出 '+format(q['independent_holdout']['geomean_of_case_median_paired_speedups'],'.6f')+'×。收益集中于孤立超长行，同时存在短行退化和动态计时警示，因此冻结较稳健的正式组合。',
        '实测平台：海光 Z200SM_80，gfx906、wave64、64 CU；DTK 25.04 / dcc 24.10、clang 15、HIP 6.1、CMake 3.26.3。具体版本以随包环境与构建日志为准。'])
    page('1. 问题定义与输入契约', [
        'A 为 M×K CSR 稀疏矩阵，B 为 K×N 行主序稠密矩阵，输出 C 为 M×N。令 begin=row_ptr[r]、end=row_ptr[r+1]，则 C[r,j]=Σ values[p]×B[col_idx[p],j]，p 按 begin 到 end-1 的原始顺序推进。',
        '有效输入要求 row_ptr 单调、起点与存储有效，列索引在 [0,K) 内；允许空行、重复列和未排序列。输出覆盖有效 C，不要求调用者先清零；空行写零。B/C 及 CSR 数组由调用者维护有效设备存储，算子不承担无效 CSR 修复。',
        '公开接口没有 nnz 参数，不能在 host 根据 nnz 做零矩阵特判。host 只依据 M、N 和 B/C 指针对齐分派，不读取设备 CSR 内容；K 规定合法索引范围，不参与运行时预处理。M≤0 或 N≤0 时直接返回。',
        '动态稀疏意味着同一地址上的 row_ptr、col_idx、values、B 每次调用都可能更新。因此本实现不按地址缓存、不依赖首次分类、不复用旧行统计，不进行离线排序或格式转换。',
        '地址乘法使用 size_t，避免行主序乘积在 32 位整数中溢出。所有累计为 fp32，不使用 fast-math；保留 p 次序并不等价于跨编译器、跨硬件保证逐位相同，仍需按官方容差与 finite 检查。',
        '提交主体为 ns_spmm。模板选做接口 ns_spmm_fused_mask 保留原 no-op，未实现、未计入验收或性能结论。'])
    page('2. 线程映射与四条分派路径', [
        '每个 block 使用 dim3(32,8)，共 256 线程。threadIdx.y 对应八个 CSR 行之一，threadIdx.x 为 32-lane 逻辑组内 lane。gfx906 wave64 包含两个逻辑组；需要 shuffle 时显式使用 width=32，避免相邻行混合。',
        ('table', [['分派条件','每 lane 输出','列 tile','实现'],
         ['N≤256，B/C 16B 对齐，N%4=0','4','128','vector4+p4'],
         ['其余 N≤256','2 个跨步列','64','Regs2+p4'],
         ['N>256，B/C 16B 对齐，N%4=0','两组 float4','256','dual4+p1'],
         ['其余 N>256','8 个跨步列','256','cooperative CSR']]),
        '第一条路径 j=(blockIdx.y×32+lane)×4；第二条与第四条 j=blockIdx.y×32×Regs+lane+q×32。双 float4 的 j0=blockIdx.y×256+lane×4，j1=j0+128。网格分别按 Rows=8 和对应列 tile 向上取整。',
        '相邻 lane 访问相邻输出列或相邻完整向量，以便合并 B/C 访存。同一输出只由一个线程持有；无需 atomic，也没有不同 block 合并 partial 的数值风险。',
        '分派仅使用通用形状和对齐条件，没有数据集名称、答案、特定矩阵 ID。N40 虽名为 misaligned，它的 N 可被 4 整除且设备分配地址对齐时实际走小向量路径，不能仅按文件名判断。'])
    page('3. 安全向量化与预载', [
        ('subtitle','小矩阵：vector4+p4 与标量 Regs2+p4'),
        'float4 载入要求 B/C 基址 16B 对齐且 N%4=0。由此每行步长也是 16B 的整数倍；j 是 4 的倍数，j<N 就意味着 j..j+3 全部有效。host 条件不满足时走标量路径，不能仅凭 hipMalloc 通常对齐忽略偏移指针。',
        'p4 一次预载四项 values、列索引及独立 B 行，随后按 w0、w1、w2、w3 依次更新每个输出。它增加独立内存请求与指令层面的并行机会，但不把四项相加为 partial，不改变原始累加顺序。尾部不足四项使用原逐项循环。',
        ('subtitle','宽矩阵：dual4+p1'),
        '每个 lane 保持 acc0、acc1 两个 float4，按同一 CSR 项读取两组 B 向量。与一组向量相比，减少对应输出列重复遍历 CSR 的组织开销，并提供更多独立累计。每组分别保护：j1<N 才读取和写回第二组。',
        '宽路径采用 p1；实测滚动 p2 或无条件展开 p4 出现回退。寄存器增多会限制可并行驻留的 wave，预载的收益必须与资源成本配对验证，不能从源代码“更少循环”直接推导更快。',
        '保留原 small vector4+p4，是因为其公开路径已经稳定；组合只替换有独立证据的 fallback 和宽路径。'])
    page('4. 宽 fallback 的协作 CSR 读取', [
        '每个 32-lane 逻辑组按最多 32 个 CSR 项处理一段。lane<count 的线程各自读取 ci[base+lane] 与 values[base+lane]；之后 k 从 0 到 count-1，width32 shuffle 广播第 k 项，所有输出线程消费同一个 column 与 weight。',
        '其目标是减少同一行多 lane 各自重复载入 CSR 索引和值的组织成本。每 lane 持有八个跨步输出累计，B 仍按输出列访问；这不减少 SpMM 的数学项数，也不保证实际 HBM 字节量减少。缓存、编译器广播与 shuffle 开销都影响净收益。',
        '参与通信的 lane 不能因为 j≥N 提前 return。宽 N 的尾部仍参加每次 shuffle，只在 B 访问和 C store 时检查 j<N；无效行以 begin=end=0 跳过项循环。逻辑组内 loop count 一致，width32 隔离 wave64 内的两行。',
        '对每个 acc[q]，base 递增、k 递增严格等价于原 p 顺序。因此重复列、未排序列和不同 p 的正负抵消均按输入顺序处理。无 LDS、无 CTA barrier、无额外 kernel、无 scratch 分配。',
        '实际计时 ELF 的 coop kernel 为 26 VGPR / 44 SGPR，LDS、private 与 spill 为零，存在 ds_bpermute 交换指令。该静态资源证据说明实际生成了什么；不能单独证明动态 occupancy 或瓶颈原因。'])
    page('5. 公平实验与评价口径', [
        '所有比较先校验正确性，再计时。每条对比冻结 source、CMake、编译 flags、数据 SHA、分派条件、主指标和轮数，之后才打开新留出 GPU 测量；已经暴露的留出只作回归，不再调整 guard。控制与候选在同一卡、同一数据和同一计时边界串行执行。',
        '六个独立进程 pair 按 AB、BA、AB、BA、AB、BA 平衡顺序，每进程静态 benchmark 200 次。对 case i、轮次 r，s(i,r)=t_control(i,r)/t_candidate(i,r)；取每 case 六个比值中位 s(i)，主指标 exp(mean(log(s(i))))。大于 1 表示候选更快。',
        '单独保留两侧时延中位之比和逐轮 GM，但它们不是上述主指标。precision reporter 的 baseline_ms 是框架朴素实现，不能拿来当 p4 或当前正式版本的时延；两侧均使用各自 candidate_ms。',
        '公开固定顺序、公开随机顺序、原单文件入口、tuning、fresh holdout、旧回归、动态 event/wall/serial、冷启动分别报告。动态每进程三次 frame repeat，不能冒充每帧 200 个独立样本；cold init、分配、H2D 与首次完整调用也分开。',
        '持续退化 flag 定义为 case 配对中位 s<1/1.05，且至少 4/6 pair 延迟增加超过 5%。这是需要审查的信号，既不自动删候选，也不自动晋升；默认实现要有跨样本稳定收益与合理的最坏情况保护。未知官方权重，不构造加权官方分数。',
        '实际 flags 双方相同：-O3 -DNDEBUG -std=gnu++17，gfx906/gfx926/gfx928/gfx936 四架构及相同 LLVM inline 选项，无 fast-math。'])
    page('6. 正式组合：公开六例结果', [
        '比较基准为旧 p4 控制 9ce92a56…，候选为最终 55363c42…；这不是相对未优化 naive 的倍数。公开主指标 1.043620535×，六个逐轮 GM 范围 1.039672～1.047626，全部为独立进程 pair。',
        ('bars',[(labels[c['case']],ratio(c)) for c in public]),
        ('table',[['公开 case','p4 μs','正式 μs','配对中位']]+[[labels[c['case']],f"{c['control_process_medians_us']['median']:.3f}",f"{c['winner_process_medians_us']['median']:.3f}",f"{ratio(c):.6f}×"] for c in public]),
        '时延两列分别为各侧六进程中位；最后一列为六个同轮比值的中位，不能直接由前两列相除重建。N512 两例对应已改变 dual4 路径，配对 GM 1.146431×；其余四例 GM 0.995726×，没有隐藏 longtail 的约 1.25% 速度下降（延迟约 +1.27%）。',
        'N40 固定 0.996001×、随机 0.998098×、原单文件 1.000000×，没有证据证明该例稳定提速；不同旧运行的绝对时间不能混用。'])
    page('7. 正式组合：泛化、动态与正确性', [
        ('bars',[('Public fixed / p4',old['primary']['geomean_of_case_median_paired_speedups']),('Fresh holdout12 / p4',old['independent_holdout']['geomean_of_case_median_paired_speedups']),('Dynamic public serial',1.0018654965786307),('Dynamic 56 serial',1.6582612993330594)]),
        '独立留出十二例 GM 1.610160×，最差 case 0.996148×；逐轮 GM 1.604326～1.620266。样本覆盖短行、密行、block、多层行长、孤立长行及非 4 倍数 N。N63、N131、N320 等修改路径有稳定收益，不能把自造样本分布当成隐藏集。',
        '两侧均通过 111 项静态、56 项同地址动态、90 项指针偏移、四组 stream 检查、14 项抵消/幅值压力，以及公开、调优、留出和旧回归数据。原 run_all 在两侧六轮中均为 18/18。检查有限输出、CPU 参考容差、写入 guard 与调用者 stream，不只看汇总 PASS。',
        '旧正式晋升保留一项不利观测：deep_dynamic_N260_0 空帧 event 配对 0.783581×，4/6 延迟慢超 5%；后续 serial 1.010294×。预定首次完整调用专项以相同四帧做六 pair×200，共 9600 次检查，空帧 1.065160×、无持续 flag。',
        '该专项并未复现原 56 帧全部前序、warmup 和 error-query 时序，因此不能解释原 event 现象的原因或抹去它。冷启动也未证明稳定收益。报告保留这些边界，以完整证据接受正式组合的残余风险。'])
    page('8. 长行研究：数值安全的 raw staging', [
        'frontier 轮先审计内存复用建议，再围绕真实瓶颈做消融。宽 scalar fallback 的孤立超长行可能只由一个逻辑组持续工作，CTA 其他行很早结束。候选尝试让 CTA 协作预载 owner 长行所需的原始 B 与 weight，增加载入并行机会，仍由 owner 按原 p 顺序累计。',
        '在当前 CTA 八行中选择最大行长 max 和第二大 second，仅当 max≥1024 且 max≥4×second 时 staging。每段八个 CSR 项，所有 256 线程协作填充 dense[8][8][32] 与 weights[8]，owner 按 p 次序消费；段间同步保护共享存储。所有行信息每次从当前设备输入获得。',
        'shortfast 在前面增加 CTA 一致判断：row_ptr[last]-row_ptr[first]<1024。有效单调 CSR 中，CTA 总 nnz 小于 1024 推出任一行都无法满足绝对长行阈值；因此全部线程可在 barrier 前执行普通协作行路径并一致 return。这是充分条件，不是靠样本 ID 特判。',
        '该候选 SHA 为 9029ad10…，实际 wide kernel 34 VGPR / 58 SGPR，静态 LDS 8256 字节、private/spill 为零。早返回跳过 staging barrier，但静态 LDS 与资源配置仍存在。短行回退不能仅凭这一事实直接归因于 occupancy。',
        'float32 partial 分段归约曾在抵消输入丢失 1、在有限原顺序输入产生 NaN/Inf，已拒绝；raw staging 预载未舍入乘积与独立 weight，保留原顺序，避免同类算法改写。'])
    page('9. 长行候选：冻结后的最终验收', [
        '本页全部相对正式 55363c42…，与上一节 p4 比较分母不同。冻结选择后执行 166 个 core 进程与七条机器状态记录，共 13176 条原始计时值；独立解析检查计划、退出码、source/EXE/flags/data SHA 和覆盖，不用最佳轮次替换主指标。',
        ('bars',[(x['panel'],x['geomean_of_case_median_paired_speedups']) for x in q['panels'] if x['scope']=='precision_event_batch']),
        '公开随机顺序 '+format(next(x for x in q['panels'] if x['panel']=='public-random')['geomean_of_case_median_paired_speedups'],'.6f')+'×；原单文件入口 '+format(next(x for x in q['panels'] if x['panel']=='public-original-single')['geomean_of_case_median_paired_speedups'],'.6f')+'×。公开六个分派路径均未改，近 1× 应解释为未观察到稳定整体提速。',
        '新留出 fh07_n1027_isolated 为 2.349146×，但 fh06_n511_dense 为 0.968767×、fh12_n259_empty_short 为 0.964868×。因此 1.066650× 的留出 GM 主要由孤立超长行收益驱动，并非普遍加速。排除唯一 fh07 后其余十一例 GM 为 0.992774×，仅作为收益集中度诊断，不替换冻结主指标。第二组共享结构留出接近 1×，没有新增 shared-B 路径。',
        '所有冻结正确性门禁通过，包括额外 324、312、216 项结构/长行/partial 压力与 14 个数值样本；两侧原公开入口六轮均为 18/18。正确性通过是必要条件，不能代替默认版本的性能取舍。'])
    page('10. 最坏情况与最终冻结决定', [
        'q01 动态公开 serial 为 1.007780×，56 项 serial 为 1.056608×；但 event 中 deep_dynamic_N127_0、deep_dynamic_N260_0、next_wide_dynamic_0 分别为 0.886587×、0.870950×、0.912452×，出现三项持续 flag；instrumented wall 有两项，serial 没有。N127 的源码路径未改，不能武断认定候选算法是所有 event 波动的原因。',
        '冷启动 N40 与 N512 的 first_call 配对约 1.089142×、1.146616×，两例算子源码均未变；初始化和系统波动明显，不能据此宣称实现改善了首调。稳态完整调用约 0.999777×、0.997548×。',
        '在 core 后，按选择时预先写定的补充协议，对四个已暴露的 empty/mixed-short 诊断进行六 pair×200。它只复核已知短行代价，不加入主指标、不充当新留出，也不调整 guard。逐 case 结果见下方。',
        *[c['case']+': '+format(c['median_paired_ratio'],'.6f')+'×；延迟变化 '+format((1/c['median_paired_ratio']-1)*100,'+.2f')+'%。' for c in aux_cases],
        'empty259 六个 pair 全部延迟慢超 5%；empty513 四个 pair 慢超 5%，其第三、第四 pair 比值仅 0.411611×、0.430605×，均完整保留。两个 empty 达持续 flag，两个 mixed 未达。严重单 pair 的原因没有证明，不能删除为异常点或直接归因 LDS。',
        '最终决定：保留正式 55363c42…，不将 shortfast 设为默认。依据是跨样本收益集中、公开持平、正常短行路径存在可复现成本，以及动态不利值需要保留；不是“超过 5% 一票否决”，也不是认为长行技术毫无价值。',
        '保留 raw staging 的研究源码、完整原值和可复现实验。没有官方稀疏分布支持时，不以未知长行占比为默认实现下注；下一轮若继续，需新机制与新未暴露留出，不能继续调本轮 guard。'])
    page('11. 淘汰实验与有效经验', [
        '共享 B：匹配首四项不足以证明整行相同，必须验证全部需要的 CI；错误共享可能输出错误。合法检查、额外 barrier、LDS 以及分派成本曾抵消局部复用收益；共享结构的正/负配对样本和不同密度均需验收，未接受建议文档中的代理带宽结论。',
        'wave64 两行复用与 wavepair：扩大通信范围、同步或共享排程有跨 case 回退。32-lane 子组隔离与完整尾部参与是正确性边界；不能把“wave64 硬件”直接等同“应该 64 线程处理一行”。',
        'fullcols、Rows 改动、NT store、无条件 p2/p4：改变输出覆盖或驻留资源，部分短行/密行/宽 N 提速但其他场景下降；保留实测失败，不组合所有局部赢家。wide p2/p4 曾公开慢 12%～22%，dual4 滚动 p2 不如 p1 稳。',
        'fp32 split：孤立长行可达局部数倍收益，但改变加法结合次序；公开 PASS 仍在强抵消与溢出样本失败。调度 guard 无法修复其运算语义，直接放弃作为当前提交路径。',
        'raw staging p4/p8/fresh/emptyfast/shortfast：p8 长行更快；fresh 去掉初始 barrier 却增加实际指令和短行成本；emptyfast 修复空行但混合短行仍回退；shortfast 折中后经最终留出证明收益依然集中。因此不再盲目堆展开或共享存储。',
        '有效经验是：预载与协作只移动原始数据，输出累加顺序不变；只在合法形状/对齐边界分派；机器代码与性能原值共同决定取舍。实验成功记录和失败记录同样是最终交付的证据。'])
    page('12. 性能模型与结论边界', [
        '有效计算量为 2×nnz×N FLOP，GFLOP/s=有效 FLOP/算子时间。逻辑 B 需求为 4×nnz×N byte，它把每个数学引用都计一次；由于缓存复用与广播，不等于实际 HBM 读取量，也不能用该比值证明达到或超过硬件带宽。',
        '公开 extreme N512 正式有效吞吐约 373.384 GFLOP/s，uniform N512 约 480.591 GFLOP/s；相应旧 p4 为 320.002 与 426.481。工作量完全相同，时延下降才是改善依据；这些数值不是硬件峰值利用率。',
        '计数器校准中 WriteSize 与逻辑写入较吻合，而 Fetch 映射未解决、约为逻辑读的四分之一；VALU 计数反映 active-lane，并不能当 ALU busy。曾观察 M2048 Fetch 增加约 14.16%，所以报告不宣称所有收益来自 HBM 流量减少。',
        '静态 ISA 说明 vector/shuffle/资源的实际生成结果；register/LDS 大小不能直接给出动态 occupancy。负面消融只能排除本轮测过的实现与参数，不能证明接近硬件理论上限。',
        '未验证的范围：官方隐藏分布与权重、其他 DCU/ROCm 硬件性能、全成本 rocSPARSE 对比、在线结构复用、选做 fused-mask。正式实现没有调用第三方 SpMM/GEMM 高性能库，也未把包装成本排除后冒充全调用收益。',
        '收敛依据：已有稳定、独立验收的无状态组合；后续核心机制经消融和最终留出审查，新增候选的收益与代价不足以支撑默认换版。因此冻结当前成果，同时保留数值安全长行研究，不以预算用尽或达到物理上限作为结论。'])
    page('13. 复现、来源与提交核验', [
        '提交包包含完整 HIP/C++17 源码、原 CMakeLists.txt、build.sh、README、技术报告、公开验证与六轮配对脚本、参考源和确定性数据生成器。无二进制可执行文件，无登录凭据；公开数据使用组织方提供的 数据集/，不将 Mac 的编译结果当作 DCU 验收。',
        '环境加载 DTK/HIP 后，在提交目录运行 bash build.sh --out /tmp/new-build，再运行 python3 scripts/verify_public.py --data-dir /path/to/数据集 --out /tmp/new-public。脚本固定静态 200 次。复现 p4→final 或 final→longstage 使用 scripts/reproduce_pairs.py，六轮 AB/BA、200 次迭代、同轮两侧 solution 时延；详细命令和生成器参数在 README。',
        '最终干净构建在原 DCU 的新目录执行，检查 source/CMake/header/evaluator/script 字节、四架构 flags、公开 18/18 以及输出完整性；审查记录 clean-build-review.json 的 pass 为 true。随包清单逐项 SHA256，解压后先核对 SHA256SUMS。',
        '证据索引：evidence/deep-final/ 为正式晋升的冻结 plan、六轮原值和独立复算；evidence/frontier-final/ 为 q01 plan、173 条进程/状态记录及独立复算；evidence/barrier-final/ 为四例预定补充协议与 48 条配对原值；保留所有不利值。计时范围、源版本和指标公式随证据保存。',
        '赛题与接口来源为组织方 第二题/赛题说明.md、ns_spmm.h 和 test_spmm.hip；正式内核为本项目自主实现。HIP 学习参考以 AMD 官方 Programming Model、Memory management、Warp cross-lane functions 为主；GE-SpMM 等论文作为方法学习，不调用其库作为实现。',
        '可查参考：AMD HIP Programming Model，https://rocm.docs.amd.com/projects/HIP/en/latest/understand/programming_model.html；HIP C++ Language Extensions（shuffle width），https://rocm.docs.amd.com/projects/HIP/en/latest/how-to/hip_cpp_language_extensions.html。学习文档已于 2026-10-05 核验链接；latest 文档不是目标 DTK 支持的替代证明。',
        '归档完整 source SHA256：'+decision['formal_source_sha256']+'。正式 CMake SHA256：16854971592e6722b1649be6b0289bb1d16dc45b116767b82a87d232ab62bd1a。报告中所有倍数注明比较对象，未经实测的官方排名、得分与峰值声明均不作结论。'])
    out = DELIVERY / 'submission/report.pdf'; out.parent.mkdir(parents=True, exist_ok=True)
    (DELIVERY / 'submission/report.md').write_text('\n\n---\n\n'.join(md_pages)+'\n')
    story=[]
    for i, flow in enumerate(pages):
        if i: story.append(PageBreak())
        story.extend(flow)
    def footer(canvas, doc):
        canvas.saveState(); canvas.setStrokeColor(colors.HexColor('#DDE6EB')); canvas.line(47,43,548,43)
        canvas.setFont('Chinese',8); canvas.setFillColor(navy)
        canvas.drawString(47,29,'第二题 · 最终冻结 · 55363c42 · 2026-10-05')
        canvas.drawRightString(548,29,str(doc.page)); canvas.restoreState()
    doc=SimpleDocTemplate(str(out),pagesize=A4,rightMargin=53,leftMargin=53,topMargin=49,bottomMargin=58,
                          title='动态CSR SpMM技术报告',author='',pageCompression=1)
    doc.build(story,onFirstPage=footer,onLaterPages=footer)
    pdf=fitz.open(out); assert len(pdf)<=20, len(pdf)
    qa=DELIVERY/'qa/report';qa.mkdir(parents=True,exist_ok=True)
    texts=[]
    for i,p in enumerate(pdf):
        p.get_pixmap(matrix=fitz.Matrix(1.5,1.5)).save(qa/f'page-{i+1:02d}.png')
        texts.append(p.get_text())
    (qa/'text.txt').write_text('\n\n'.join(texts))
    review={'page_count':len(pdf),'planned_sections':len(pages),'pdf_sha256':digest(out),
            'source_sha256':decision['formal_source_sha256'],'pdf_bytes':out.stat().st_size,
            'rendered_pages':len(texts),'visual_review':'pending','font':'embedded STHeiti TrueType',
            'generator':'reportlab, rendered with PyMuPDF'}
    (qa/'review.json').write_text(json.dumps(review,ensure_ascii=False,indent=2)+'\n')
    assert len(pdf)==len(pages),'Unexpected pagination; inspect and fix before delivery.'
    print(json.dumps(review,ensure_ascii=False))

def bars(values, navy, teal):
    width=480; height=28*len(values)+38; d=Drawing(width,height)
    maximum=max(1.2,max(v for _,v in values)*1.12); x0=155; w=280
    for i,(label,value) in enumerate(values):
        y=height-31-i*28
        d.add(String(0,y+3,label,fontName='Chinese',fontSize=8.8,fillColor=navy))
        d.add(Rect(x0,y,w,15,fillColor=colors.HexColor('#EDF3F6'),strokeColor=None))
        d.add(Rect(x0,y,w*value/maximum,15,fillColor=teal if value>=1 else colors.HexColor('#AD6943'),strokeColor=None))
        d.add(String(x0+w+5,y+3,f'{value:.6f}×',fontName='Chinese',fontSize=8.2,fillColor=navy))
    x=x0+w/maximum
    d.add(Line(x,22,x,height-8,strokeColor=navy,strokeWidth=.7))
    d.add(String(x-6,5,'1×',fontName='Chinese',fontSize=8,fillColor=navy))
    return d

if __name__=='__main__':main()
