#!/usr/bin/env python3
"""Evidence-driven candidate report; pending acceptance is printed explicitly."""
import hashlib,json,math,shutil
from html import escape
from pathlib import Path
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,PageBreak,Table,TableStyle
from reportlab.graphics.shapes import Drawing,Rect,Line,String
import fitz

R=Path(__file__).resolve().parents[1]
P=R/'artifacts/candidate-package'
OUT=R/'artifacts/output/pdf'
QA=R/'artifacts/qa/report'
def main():
    status=json.loads((P/'STATUS.json').read_text())
    assert status['qualified'] is False and status['promotion'] is False
    source=hashlib.sha256((P/'测试代码/solution_template.hip').read_bytes()).hexdigest()
    assert source==status['candidate_source_sha256']
    d=json.loads((R/'reviews/qualification-screen-independent.json').read_text())['panels'][0]
    assert d['scope']=='combination_screen' and d['pairs']==2
    pdfmetrics.registerFont(TTFont('Chinese','/System/Library/Fonts/STHeiti Light.ttc',subfontIndex=0))
    pdfmetrics.registerFont(TTFont('ChineseBold','/System/Library/Fonts/STHeiti Medium.ttc',subfontIndex=0))
    navy=colors.HexColor('#17344E');teal=colors.HexColor('#167B88');muted=colors.HexColor('#536778')
    body=ParagraphStyle('body',fontName='Chinese',fontSize=10.3,leading=17,spaceAfter=11,textColor=navy,wordWrap='CJK')
    small=ParagraphStyle('small',parent=body,fontSize=8.4,leading=13,spaceAfter=4)
    title=ParagraphStyle('title',parent=body,fontName='ChineseBold',fontSize=21,leading=28,spaceAfter=18)
    sub=ParagraphStyle('sub',parent=body,fontName='ChineseBold',fontSize=12,leading=19,spaceAfter=10)
    pages=[];md=[]
    def page(heading,blocks):
        f=[Paragraph(escape(heading),title)];text=['# '+heading]
        for block in blocks:
            if isinstance(block,tuple):
                k,v=block
                if k=='sub':f.append(Paragraph(escape(v),sub));text.append('## '+v)
                elif k=='table':
                    widths=v[0];rows=v[1]
                    t=Table([[Paragraph(escape(str(c)),small) for c in row] for row in rows],colWidths=widths,repeatRows=1,hAlign='LEFT')
                    t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#EAF1F6')),('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),7),('BOTTOMPADDING',(0,0),(-1,-1),7),('LINEBELOW',(0,0),(-1,0),.6,teal),('LINEBELOW',(0,1),(-1,-1),.25,colors.HexColor('#DDE6EB'))]))
                    f.extend([t,Spacer(1,13)]);text.extend(' / '.join(map(str,row)) for row in rows)
                elif k=='bars':f.extend([v,Spacer(1,10)]);text.append('图：公开各例两对比值中位数；原始数值见公开筛选证据。')
                else:raise ValueError(k)
            else:f.append(Paragraph(escape(block),body));text.append(block)
        pages.append(f);md.append('\n\n'.join(text))
    page('动态 CSR SpMM：设计升级审查报告',[
        ('sub','第二题 · 2026-10-11 · 候选待最终验收'),
        '本报告记录从已验证正式版出发，重新审查元数据路径、长行负载和数值安全后得到的设计升级候选。它是技术审查稿，不是新的最终提交或获奖证明。',
        '当前正式版仍为55363c42…；候选wave64_fp64_guarded的SHA256为 '+source+'。正式文件与原Oct5交付ZIP没有替换。',
        '两项保留机制：对齐N≥128采用whole-wave64行映射与标量CSR载入；宽标量fallback针对孤立重行采用受误差界保护的FP64分段归约。其余输入走安全回退，动态同地址输入每次重新读取。',
        '已完成组合两对AB/BA×200筛选、22次数值压力调用、111静态与56动态样本，以及偏移、多stream检查。仍缺冻结后的六对与新12例holdout GPU测量、完整官方18项候选入口、阈值边缘和冷启动补充验收。',
        '最终六对曾在执行前退出69：授权命名空间无Pod。用户随后恢复容器，实际卡变为Z100SM，hipMalloc(128)在libgalaxyhip段错误，原正式控制退出139，尚未进入kernel。候选仍未晋级，环境修复后沿RUNBOOK续跑，源和guard不按holdout调参。'])
    page('1. 问题与数值契约',[
        'CSR（Compressed Sparse Row，压缩稀疏行）表示M×K的A：row_ptr给每行的非零区间，col_idx给列号，values给权重；B为K×N行主序，C为M×N。C[r,j]=Σ values[p]×B[col_idx[p]×N+j]，p从row_ptr[r]到row_ptr[r+1]-1。',
        'API参数顺序为M,N,K，数据文件头顺序为M,K,N,nnz。允许空行、重复列、未排序列；列号须在[0,K)，CSR须合法，存储须足够。地址乘法使用size_t。输出覆盖有效范围，空行写零，M≤0或N≤0直接返回。',
        '公开参考实现按原p顺序用double累加后转float。判据为全局max_error≤1e-3+1e-4×max_abs(reference)。扩展验收另查finite、dirty-C是否全覆盖和两端哨兵；不能让NaN在max比较中被忽略。',
        '原FP32按序与double参考并非任意有限输入都能满足容差。FP64分段也不自动等价于原顺序double。我们保留真实数值反例，区分现有门禁范围和无限输入的数学保证。',
        '每次调用只发一个kernel，不按指针缓存稀疏模式，不排序或格式转换，不在host读取设备nnz，不分配scratch，不调用第三方高性能SpMM/GEMM。所有kernel使用调用者stream。选做fused_mask仍为模板no-op，未纳入成果。'])
    page('2. 线程映射与分派',[
        ('table',([170,89,89,123],[['条件','block','N tile','机制'],['对齐、N%4=0、128≤N≤256','64×4','256','whole-wave float4+p4'],['对齐、N%4=0、N>256','64×4','512','whole-wave dual float4'],['对齐、N%4=0、N<128','32×8','128','原small vector4+p4'],['其余N≤256','32×8','64','原Regs2+p4'],['其余N>256','32×8','256','cooperative CSR / guarded FP64']])),
        '对齐指B/C基址均为16B整数倍；N%4=0保证行步长对齐。float4的j为4倍数，j<N便保证整个向量有效。不满足条件使用标量访问，包括偏移指针；不能凭文件名misaligned判断实际分派。',
        'Group64将一个完整wave用于一行。block有四个wave；宽路径每lane持有两组float4，j1=j0+256，第二组独立边界保护。N512从原两个列tile变为一个tile。',
        'Group32 fallback仍是一个wave含两行、width32 shuffle隔离相邻行。宽尾tile中j≥N的lane仍参与元数据通信，只屏蔽B读取与C写回。',
        '这项改动同时改变行组、tile和元数据指令路径。变体净收益可实测，但不能把所有性能提升单独归因于SGPR；尚无对三因素完全隔离的消融实验。'])
    page('3. 标量 CSR 元数据路径',[
        '旧Group32在同一wave中有两个行号，编译器难以将ci/value组织为一个wave统一标量读取。简单把Group改64不保证标量化；历史Group64被否决不能证明这个具体设计无价值。',
        '新kernel在列掩码之前对row_index调用__builtin_amdgcn_readfirstlane，整个wave只对应同一行。元数据随后由标量路径服务，各lane仍沿自己的输出列gather B。非零项消费顺序保持原p顺序；p4只预载后依次更新，不形成四项partial。',
        ('table',([176,75,75,75,70],[['实际matched gfx906 kernel','VGPR','SGPR','LDS B','private B'],['whole-wave vector4','26','32','0','0'],['whole-wave dual4','22','24','0','0'],['guarded FP64 wide8','41','62','18464','0']])),
        '实际计时ELF提取到了vector4的v_readfirstlane和s_load_dword/x2/x4，以及dual4的v_readfirstlane和s_load_dword/x2；它们不是单独探针或未使用源文件的汇编。源码、wrapper、实际binary、flags和CMake的SHA均在evidence绑定。',
        '这些是静态代码生成和资源证据。它们不直接证明动态occupancy、cache命中率或访存瓶颈。新的公开收益同时包含减少列tile与映射变化，保持这一归因边界。'])
    page('4. 孤立重行的 CTA 内分段',[
        '只改宽标量fallback。每CTA处理8行，先统一检查CTA非零总数；总数<1024时按原cooperative路径快速拒绝，避免多余barrier执行。随后读取八行长度，选择最大行及次大行。',
        '触发条件：最大行度≥1024，且最大行度≥4×次大行度。一个owner对应唯一重行；8个行槽分担它，普通行仍由自己的slot按原FP32顺序计算。成簇重行通常拒绝分段，这不是跨CTA的全局负载均衡。',
        '第s槽计算区间[begin+floor(degree×s/8), begin+floor(degree×(s+1)/8))。各段不重叠、无间隙；用size_t计算边界，支持非8倍长度。无效尾行slot仍参与owner的分段工作和CTA barrier。',
        '每slot保留8个double partial；LDS partial为8×8×32×8=16384B，绝对量8×32×8=2048B，lengths32B，合计18464B。barrier后owner以固定segment次序归约，只有owner写它的C。无atomics、第二kernel或额外设备allocation。',
        '静态LDS和最大寄存器分配属于整个kernel。即使某CTA被guard拒绝，资源成本仍存在；不能宣称fallback完全零开销。短行、新空行和阈值附近必须在最终留出及动态测试中观察。'])
    page('5. 数值保护与实际反例',[
        'float权重和B值先转double再相乘；有限FP32乘积可在double中精确表示，但不同double加法顺序仍可能丢失小量。例如2^100、-2^100和1跨段分布，无门禁分段会得0，原p顺序参考为1。',
        'kernel同时累计double partial和绝对乘积量。用degree和double epsilon构造保守差异界E=4×eps_double×degree×sum_abs，再加入双方转float的舍入界与次正规量项。绝对量将该lane的8个输出一并覆盖，选择更保守。',
        '只有bound≤0.0005的输出接受分段结果；其他输出按原p顺序double重算并转float。0.0005低于公开绝对容差底线0.001，避免依赖未知全局norm。证明假设是合法有限输入、IEEE操作以及当前未启用重关联的编译配置；不能省去实卡转换与finite门禁。',
        '实际组合v2：11类×正反2序=22/22通过，包含旧FP32消失小量、partial溢出、double跨段抵消、巨大精确乘积、未排序重复列、cluster拒绝、尾行与weight/B次正规数转换。输出哨兵与finite均查。',
        '真实无门禁负控：相同22调用中三类强抵消×正反2次，共6次max_error=1、容差约0.0011而失败；其余16通过，exit1保留。不能把负控的外层失败洗成通过。新增degree1023/1024/1025与ratio255/256/257、M7/8/9/17的24调用validator仅本地CPU和语法通过，GPU待验。'])
    labels={'block_1024x1024x256_d25.bin':'Block N256','extreme_2048x2048x512_d1pct.bin':'Extreme N512','longtail_1024x1024x256_d5.bin':'Longtail N256','misaligned_250x130x40_d30.bin':'N40','uniform_1024x1024x256_d50.bin':'Uniform N256','uniform_2048x2048x512_d10.bin':'Uniform N512'}
    public=[(k,c) for k,c in d['cases'].items() if c['panel']=='public']
    chart=Drawing(471,242);left=118;width=272;scale=width/1.7
    chart.add(String(0,228,'public case',fontName='Chinese',fontSize=9,fillColor=muted))
    for i,(name,c) in enumerate(public):
        y=197-i*29;x=c['speedup_median']
        chart.add(String(0,y+5,labels[name],fontName='Chinese',fontSize=9,fillColor=navy))
        chart.add(Rect(left,y,x*scale,17,fillColor=teal if x>=1 else muted,strokeColor=None))
        chart.add(String(left+x*scale+6,y+4,f'{x:.3f}x',fontName='Chinese',fontSize=9,fillColor=navy))
    chart.add(Line(left+scale,34,left+scale,218,strokeColor=muted,strokeWidth=.6))
    chart.add(Line(left,34,left+width,34,strokeColor=muted,strokeWidth=.6))
    for tick in [0,.5,1,1.5]:
        x=left+tick*scale
        chart.add(Line(x,31,x,37,strokeColor=muted,strokeWidth=.6))
        chart.add(String(x-5,17,f'{tick:.1f}',fontName='Chinese',fontSize=8,fillColor=muted))
    chart.add(String(left,0,'control/candidate paired median ratio (x)',fontName='Chinese',fontSize=9,fillColor=navy))
    excluded=[c['speedup_median'] for k,c in public if 'misaligned_' not in k]
    sens=math.exp(sum(math.log(x) for x in excluded)/len(excluded))
    page('6. 公开筛选：逐例而非只看总分',[
        ('sub','组合筛选，2对AB/BA×200，matched完整调用；不是final成绩'),('bars',chart),
        '图源：evidence/qualification-screen-independent.json；2026-10-11T10:19Z UTC。显示逐case两对比值的中位数，竖线1.0表示持平。',
        f'六例等权GM为{d["panels"]["public"]["equal_case_gm"]:.6f}×；去掉源码未改的N40后敏感性GM为{sens:.6f}×。block中位delay为4.87%；极稀疏、longtail、两个uniform均改善。',
        'N40两对比值约0.978×与1.631×，候选与控制有11微秒/19微秒级短调用波动。不能宣称对这条未改路径作出了30%优化；必须靠最终六对和独立cold/wall来判断。',
        '单独Group64在另一个同口径precision screen里六例GM1.191884，block速度比0.943494、extreme1.470108、longtail1.328026、uniform2561.166946、uniform5121.311214。不同入口和历史不能混成更漂亮的分数。'])
    tuning=[(k,c) for k,c in d['cases'].items() if c['panel']=='tuning']
    rows=[['tuning case','M/K/N','两对中位比值']]
    specs=json.loads((R/'data/design-specifications.json').read_text())
    manifest=json.loads((R/'data/tuning/manifest.json').read_text())
    by={c['file']:c for c in manifest['cases']}
    for k,c in tuning:
        e=by[k];shape=e.get('shape',{})
        # The frozen manifest uses top-level M/K/N; avoid inventing dimensions.
        dims='/'.join(str(e[z]) for z in ['M','K','N']) if 'M' in e else '/'.join(str(shape[z]) for z in ['M','K','N'])
        rows.append([k.replace('.bin',''),dims,f'{c["speedup_median"]:.4f}x'])
    page('7. 新 tuning 与收益分布',[
        ('table',([259,95,117],rows)),
        f'组合tuning10例GM为{d["panels"]["tuning"]["equal_case_gm"]:.6f}×，最差空行例delay约3.01%。孤立重行degree4099/16387、非对齐N257/N777约7.21×/7.31×，是特定分派场景收益，不是通用SpMM都能七倍。',
        '这十例参与过筛选，不能当独立验收。最初冻结的新holdout有12例、13,955,932字节，含新的degree24773/8191重行、排序/未排序稠密、cluster、small scalar、N320/N768以及degree1023/1024边界。',
        'holdout source与guard在生成前冻结；当前没有它的GPU成绩。输入字节逐文件SHA、CSR合法性及original-p顺序double spot metadata已本地/remote严格核对。Python不同版本sum算法产生过诊断metadata漂移，改用显式顺序double加法核对；未放宽任何输入hash。'])
    page('8. 失利机制与诊断边界',[
        ('table',([134,83,254],[['机制','公开screen GM','处置与依据'],['CSR NT load','0.994124x','未获净收益；builtin也不保证hint真的生效。'],['N tile分相','0.874065x','N512明显回退，完整计入额外launch。'],['ordered prefetch8','0.836010x','block/longtail大幅回退，small VGPR增至56。'],['dense-K LDS tile','0.663230x','uniform256约0.533x，未达到单例探针目标。'],['broad coop float4','1.052861x','N40波动与其它例回退使GM难代表净收益。'],['balanced small coop','1.008673x','block约0.866x，新tuning也无广泛收益。']])),
        '失败指当前这些具体实现，不是证明所有预取、共享或稠密tile在硬件上不可行。公开uniform列序未排序；K块推进的original-p游标会等待未来块或回退global，不能直接套“8倍复用”理想模型。',
        'gather-only改成XOR会改变指令、依赖和寄存器成本。longtail的XOR甚至更慢，不能把它叫内存地板。same-nnz行均匀化从约161微秒降至52微秒，支持负载/局部性设计空间，但它同时改变行边界和cache访问，不能唯一归因。',
        '空kernel同循环测约15-16微秒，而另一次N40约11微秒；不是可直接扣掉的普适launch地板。用户估计4MB L2未用于事实判断，旧探针有8MB记录，当前没有重新核实容量。FP32/FP64峰值和hidden比例同样未据估计当实测。',
        'NT hint语义参考：Clang Language Extensions，https://clang.llvm.org/docs/LanguageExtensions.html，__builtin_nontemporal_load章节。实测和汇编以随包日志与实际ELF记录为准。'])
    page('9. 实验协议与待验门禁',[
        '控制和候选由受保护同一评测器、header、CMake编译。-O3、C++17、相同四个gfx目标、相同DTK LLVM选项；没有fast-math。实际raw flags各自带不同绝对include目录，保留各自hash，仅规范化该源码目录后检查共同编译配置。',
        'matched入口包含不改动的原test_spmm，复用5次warmup与完整launch_ns的HIP event计时，不测naive baseline。C偏移16B保留float4对齐，计时后逐项与double参考比较并查finite、首尾哨兵。计时过程也保留真实退出码。',
        '最终主计划为6对AB/BA交替，每对2个独立process，每process×200，公开6例和freshholdout12例固定相同case顺序。每case取六个control/candidate比值的中位，再按case等权几何平均。source/wrapper/flags/CMA/data freeze必须吻合。',
        '独立解析器严格核对每process mode、begin/end、receipt、postcheck、precision、全case成功标记和完整case×pair库存。27次parser正负控（1正26负）按预期，不能漏掉慢例、重复行或非零exit仍算成功。',
        '待补充六对cold与同地址更新后的首调用：first call与runtime/init/allocation/H2D分开，wall/serial与event分开，外部prepare及检查不计入operator interval。它们不能被扩展correctness通过代替。'])
    page('10. 恢复、晋级与交付边界',[
        '最后一次有效实验平台为Z200SM_80/gfx906、wave64、64CU，正式控制18/18通过。Pod消失后用户重新恢复，目前为Z100SM：hipMalloc128 SIGSEGV，未改正式控制exit139，正确性/性能均0项。最新诊断outer exit0只是capture，不能当allocation通过。必须修复授权环境，不能改接旧共享账号或自动新建收费实例。',
        '恢复顺序：runtime allocation smoke→同一正式控制18/18→候选完整18/18→阈值24调用→冻结六对公开+holdout→独立完整解析→cold/dynamic补充→新解压包编译验收。不同image、flags或binary漂移必须建立新的真实记录，不能覆盖旧receipt。',
        '预先选择公开GM≥1.05、去N40敏感性GM≥1.05、新holdoutGM≥1.05，并逐pair审查回退。持续重大delay须明确解释或拒绝；不能根据未知hidden权重自动为所有回退辩护。未通过时保留553，源码不按已打开holdout继续调参。',
        '本包包含HIP/C++17源、原CMake、portable隔离复现脚本、候选报告和学习材料；包状态明确CANDIDATE_NOT_FINAL。只有全部门禁完成才更新新final，冻结SHA与ZIP，保留旧正式交付。',
        '可复现工程收益并不等于获奖概率、官方评分或硬件理论上限。现有数据能否定“只能做原类微调已完全封顶”的强说法，但不能证明所有设计还有确定的二到四倍收益。'])
    page('11. 学习与答辩的验收路径',[
        ('table',([61,172,238],[['节点','知识与代码','通过标准'],['1','CSR / file与API维度','手算两行输出与B地址；解释空行和重复列。'],['2','CPU参考与容差','重现FP32/FP64顺序反例，独立查NaN。'],['3','HIP / stream / grid','画N与M尾部、追调用者stream及offset。'],['4','float4 / p4 / dual4','证明对齐和tail有效，区别预载与partial。'],['5','wave64 / SGPR / ISA','从readfirstlane追到真实s_load，解释tile变化。'],['6','重行拆分 / LDS / barrier','手算8段边界与owner唯一写入，解释18464B税。'],['7','误差保护 / fallback','解释bound与0.0005，不说double天然安全。'],['8','实验协议 / 交付审计','从raw配对重算GM，指出退化与待验范围。']])),
        'study/模拟答辩.md提供16个代码问题和追问，学习路径.md为每节点列前置、读代码、手算、动手和口头通过标准。以能现场解释代码与证据为目标，而不是背诵稿件。',
        '推荐现场演练：从ns_spmm跟踪aligned N512，再换非对齐N513孤立重行，走过guard、partial、barrier、误差界、重算和stream。打开一份raw log重算改善项与回退项，指出screen、freshholdout和正式baseline的区别。'])
    OUT.mkdir(parents=True,exist_ok=True);QA.mkdir(parents=True,exist_ok=True)
    story=[]
    for i,p in enumerate(pages):
        if i:story.append(PageBreak())
        story.extend(p)
    def footer(canvas,doc):
        canvas.saveState();canvas.setFont('Chinese',8);canvas.setFillColor(muted)
        canvas.drawString(52,29,'第二题设计升级候选审查 · 未通过最终验收 · 2026-10-11')
        canvas.drawRightString(A4[0]-52,29,str(doc.page));canvas.restoreState()
    path=OUT/'problem2-candidate-review.pdf'
    SimpleDocTemplate(str(path),pagesize=A4,leftMargin=52,rightMargin=52,topMargin=49,bottomMargin=49,title='第二题设计升级候选审查',author='参赛实现技术报告').build(story,onFirstPage=footer,onLaterPages=footer)
    doc=fitz.open(path);assert len(doc)<=20
    assert len(doc)==len(pages),'An intended page overflowed; review layout.'
    texts=[]
    for i,page in enumerate(doc):
        texts.append(page.get_text());page.get_pixmap(matrix=fitz.Matrix(1.3,1.3)).save(QA/f'page-{i+1:02}.png')
    (QA/'extracted.txt').write_text('\n'.join(texts))
    (P/'report.md').write_text('\n\n---\n\n'.join(md)+'\n')
    shutil.copyfile(path,P/'report.pdf')
    review=dict(page_count=len(doc),max_pages=20,source_sha256=source,pdf_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),scope='candidate report; real screening evidence, final acceptance pending',rendered_pages=len(doc),visual_review='pending',fonts='STHeiti embedded TrueType',generator='reportlab5 / PyMuPDF1.28')
    (QA/'review.json').write_text(json.dumps(review,indent=2)+'\n');print(json.dumps(review))
if __name__=='__main__':main()
