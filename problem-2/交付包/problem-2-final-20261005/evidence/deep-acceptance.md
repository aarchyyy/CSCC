# qualified-coop6 独立受限验收

独立复算通过，六轮主指标及独立留出已证明稳定正收益；默认换版结论仍等待已知空CSR动态帧的专项首次 call+wait 诊断。不能声称所有 case/口径无退化。冻结候选、guard、主指标与留出选择均未修改，本复核没有启动 GPU，也没有改正式文件。

冻结赢家 composite_r2p4_dual4_coop，SHA 55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0；p4_control SHA 9ce92a56bc4fe9202508806f60088de052849bd2d506d3fa1f5125014d956f38。plan SHA af45d690cad9f8c86691af74b6a2c01992a95efe629546ff7f7d694e826998f6。

## 证据完整性和正确性

独立工具仅从 plan/selection/原始 .log/.command.json/.exit 重算，随后才读 paired-results.json 比对；全部结果一致，允许的浮点计算差异为相对2e-12、绝对1e-10，没有任何差异项。结果保存 independent-qualified-coop6-compared.json。

完整120个计时进程、12个r0正确性进程、7个环境快照；6轮AB/BA平衡，各pair输入与顺序一致，来源命令/退出0/log SHA都匹配；12696原始值、276 case/scope和22 panel/scope完整。任务时间依序，六轮每轮20个进程完整。原18/18公开检查在每侧每轮原入口均通过；r0两侧111静态、56同地址动态、90合法偏移、4组延迟/独立双stream/default stream，以及public6/tuning16/新holdout12/已知regression28/额外numerical14都通过。新赢家没有stage4 gate，extra_correctness_gate明确为null；原stage3强验证未被替换。

## 冻结主指标和各口径

以下均为同轮control/winner配对，每case取六轮速度比中位数，再等case几何平均；非跨阶段或不同wrapper混算。速度比大于1表示候选更快。

- public-fixed precision主指标：1.0436205351802623×，速度增加4.3621%，相对延迟降低4.1797%。六轮GM为1.04738654/1.03967215/1.04338256/1.04312118/1.04762597/1.04275407，全部正收益；轮间GM CV=0.2654%。
- public-random precision：1.044568180042521×。public-original-single：1.044373451339545×，保留其舍入精度，未替代主指标。
- independent holdout12：1.61016048557747×，相对延迟降低37.8944%；六轮GM为1.61309072/1.60608432/1.60432558/1.60700214/1.61697511/1.62026558，全部正收益，GM CV=0.3673%。没有持续5%退化flag；最差case为mh03_n96_block，0.99614820×（约0.3867%延迟增加），最差单pair0.97585461×。
- tuning16：1.358112381648038×；regression28：1.6354190182317425×。已知28全部只是回归证据，不当独立留出。
- dynamic-public8：event0.99951912×、带events的instrumented wall0.99561625×、独立serial call+wait1.00186550×；没有持续5%flag。
- dynamic-stage3-56：event1.76280697×、instrumented wall1.64170289×、serial call+wait1.65826130×。这是3次/frame/process ×6独立process，不能写成200个独立样本。

这些自定义集GM都各自独立，未按样本数混成所谓官方总分。官方权重/排名和获奖概率不是本轮证据。

## public实际收益来源和小退化

固定precision中，N512 changed2 GM=1.14643149×；extreme=1.16641158×，uniform=1.12679365×，六轮每个pair均增益，先后顺序/随机/单文件口径也支持。unchanged4 GM=0.99572605×，N40单独=0.99600064×。random的changed2/unchanged4/N40分别为1.14577631/0.99736763/0.99809787；原入口分别为1.14621209/0.99689919/1.0。

公开longtail256是应明确保留的小代价：fixed0.98745432×、random0.98823608×、original0.98765432×，约1.2%延迟增加，不能宣称它提升。公开fixed最差单pair0.96771909×，约3.34%延迟增加；没有公开/调优/留出/回归case达到预先定义的持续5%退化flag。这里的5%仅为review flag，不是全局换版硬否决线。

## 唯一持续event退化及异常

唯一review flag是deep_dynamic_N260_0的dynamic_event。源码是M9/K43/N260、全空CSR的一帧，nnz=0；走新的对齐宽N dual4路径。配对event中位速度比0.78358114×（对应延迟增加27.6192%），4/6轮超过5%延迟退化。六轮event速度比0.89814818/1.00999996/0.66901410/0.56953641/2.25675683/0.65909088；control进程中位15.52/16.16/15.20/13.76/26.72/13.92μs，candidate17.28/16.00/22.72/24.16/11.84/21.12μs。

同帧instrumented wall中位0.89985196×（延迟增加11.1294%），其中3/6超过5%慢；独立serial call+wait中位1.01029456×，仅1/6超过5%慢。两口径不是同一次调用：先event围住一次，CPU验证及重新poison后再测serial。因而后一次serial正收益不能证明输入刷新后的第一次调用也无退化，不能直接抹掉event flag。

root正在补一个不改变赢家的已知数据定点诊断：冻结stage3的N260四帧，保留同容量/同指针更新、CPU参考和guards；每次上传刷新后的first call+wait直接计时、无events，刷新后不先调用一次算子；200 repeat ×6 AB/BA配对进程。此诊断待补，原六轮主指标/留出/各scope原值保持。结果用于区分event插桩现象与真实第一次完整调用代价，不用于改guard或再次挑选此批holdout。

r5的control动态短帧整体偏慢：event有14/56、serial有19/56个case较其余五轮自己的中位数慢超过20%；例如N260空帧serial46.87μs，其余control约27.49–29.79μs，winner该轮27.52μs。r5开始的rocm-smi为49C、24W、0%DCU，不能由开始时快照断言测量全程无外部负载，也没有证据确定频率/缓存/host调度原因。全部六轮保留，未因r5有利就删除或选择轮次；dynamic总体GM不可当精确的低噪声硬件机制证据。

## 首次调用与外部准备不能计为算子收益

N40 cold steady serial中位配对0.98688318×，r3/r6有反向大波动；uniformN512 cold steady为1.09884260×，六轮均1.08966–1.10126，稳定正收益。N40 first call配对0.92185386×，uniformN512 first call0.98370664×，本轮没有证明首调提速。

N40首调原始control为2837.044/4761.537/2580.464/2044.163/2937.654/11261.055μs，winner为2869.894/3406.615/9954.343/2390.403/6641.349/2655.254μs。r3 winner的alloc21.408ms和H2D3.662ms也明显高于control10.709ms和1.770ms，说明该进程存在跨准备/首调/稳态的波动；原因未确认。不得把初始化、allocation/H2D或有利的单轮首调当算子稳定收益。

## 目前验收判断

证据完整性、正确性、冻结public主指标、独立holdout稳定收益通过；公开收益主要由两项N512贡献，小N没有显著收益且longtail256略退化。所有original/dynamic/cold成本口径已记录。唯一持续event flag的首个完整调用解释仍待上述专项结果，所以当前不作“全口径无持续退化、默认无条件换版”的结论。候选值得保留，按冻结selection的未解持续退化保护，默认换版先等专项确认；如果专项否定真实完整调用退化，应保留event局限并明确接受小退化取舍，不能改写历史结果。

## 全部中位速度比小于1的逐例复核索引

下面列出全部46个case/scope，不等同46个独立矩阵。setup项是外部准备口径，不计算子优化。完整六轮原值及最差pair保存在独立JSON；仅event空N260一项有持续5%flag。

- cold-N40 / cold_probe_steady_serial_call_wait / misaligned_250x130x40_d30.bin: 0.986883181×；最差pair 0.824139306×；>5%慢 1/6。
- cold-N40 / device_allocation_us / misaligned_250x130x40_d30.bin: 0.998542931×；最差pair 0.500242638×；>5%慢 1/6；外部准备。
- cold-N40 / external_H2D_and_dirty_C_us / misaligned_250x130x40_d30.bin: 0.986650168×；最差pair 0.483254938×；>5%慢 1/6；外部准备。
- cold-N40 / first_call_wait / misaligned_250x130x40_d30.bin: 0.921853858×；最差pair 0.259229966×；>5%慢 3/6。
- cold-uniformN512 / external_H2D_and_dirty_C_us / uniform_2048x2048x512_d10.bin: 0.988120745×；最差pair 0.917941667×；>5%慢 2/6；外部准备。
- cold-uniformN512 / first_call_wait / uniform_2048x2048x512_d10.bin: 0.983706644×；最差pair 0.892397119×；>5%慢 1/6。
- cold-uniformN512 / runtime_and_stream_init_us / uniform_2048x2048x512_d10.bin: 0.983746188×；最差pair 0.945075621×；>5%慢 2/6；外部准备。
- dynamic-public8 / dynamic_event / frame_05.bin: 0.999976140×；最差pair 0.984962379×；>5%慢 0/6。
- dynamic-public8 / dynamic_event / frame_06.bin: 0.996183221×；最差pair 0.992366443×；>5%慢 0/6。
- dynamic-public8 / dynamic_instrumented_wall / frame_00.bin: 0.996024701×；最差pair 0.962798009×；>5%慢 0/6。
- dynamic-public8 / dynamic_instrumented_wall / frame_01.bin: 0.995070383×；最差pair 0.957014157×；>5%慢 0/6。
- dynamic-public8 / dynamic_instrumented_wall / frame_02.bin: 0.986132425×；最差pair 0.967080273×；>5%慢 0/6。
- dynamic-public8 / dynamic_instrumented_wall / frame_04.bin: 0.993101849×；最差pair 0.973571810×；>5%慢 0/6。
- dynamic-public8 / dynamic_instrumented_wall / frame_06.bin: 0.992452071×；最差pair 0.980256137×；>5%慢 0/6。
- dynamic-public8 / dynamic_serial_call_wait / frame_02.bin: 0.999108387×；最差pair 0.969240048×；>5%慢 0/6。
- dynamic-public8 / dynamic_serial_call_wait / frame_05.bin: 0.995620561×；最差pair 0.975991891×；>5%慢 0/6。
- dynamic-stage3-56 / dynamic_event / coop_dynamic_N777_2: 0.979866397×；最差pair 0.954128413×；>5%慢 0/6。
- dynamic-stage3-56 / dynamic_event / deep_dynamic_N260_0: 0.783581140×；最差pair 0.569536415×；>5%慢 4/6；持续flag。
- dynamic-stage3-56 / dynamic_event / next_wide_dynamic_12: 0.984065961×；最差pair 0.726666683×；>5%慢 1/6。
- dynamic-stage3-56 / dynamic_instrumented_wall / coop_dynamic_N777_2: 0.992111363×；最差pair 0.947540219×；>5%慢 2/6。
- dynamic-stage3-56 / dynamic_instrumented_wall / deep_dynamic_N127_0: 0.998643319×；最差pair 0.961868264×；>5%慢 0/6。
- dynamic-stage3-56 / dynamic_instrumented_wall / deep_dynamic_N260_0: 0.899851959×；最差pair 0.705855131×；>5%慢 3/6。
- dynamic-stage3-56 / dynamic_instrumented_wall / next_wide_dynamic_0: 0.990141402×；最差pair 0.965033559×；>5%慢 0/6。
- dynamic-stage3-56 / dynamic_serial_call_wait / deep_dynamic_N127_0: 0.995605026×；最差pair 0.907606921×；>5%慢 1/6。
- dynamic-stage3-56 / dynamic_serial_call_wait / dynamic_12: 0.988177586×；最差pair 0.947662936×；>5%慢 1/6。
- dynamic-stage3-56 / dynamic_serial_call_wait / dynamic_4: 0.990999232×；最差pair 0.970282850×；>5%慢 0/6。
- dynamic-stage3-56 / dynamic_serial_call_wait / dynamic_8: 0.986368601×；最差pair 0.969006056×；>5%慢 0/6。
- dynamic-stage3-56 / dynamic_serial_call_wait / next_wide_dynamic_0: 0.998896903×；最差pair 0.967544987×；>5%慢 0/6。
- dynamic-stage3-56 / dynamic_serial_call_wait / next_wide_dynamic_4: 0.989280165×；最差pair 0.975206612×；>5%慢 0/6。
- dynamic-stage3-56 / dynamic_serial_call_wait / next_wide_dynamic_8: 0.998817841×；最差pair 0.977280000×；>5%慢 0/6。
- holdout12 / precision_event_batch / mh03_n96_block.bin: 0.996148203×；最差pair 0.993059701×；>5%慢 0/6。
- public-fixed / precision_event_batch / block_1024x1024x256_d25.bin: 0.999317619×；最差pair 0.991843887×；>5%慢 0/6。
- public-fixed / precision_event_batch / longtail_1024x1024x256_d5.bin: 0.987454318×；最差pair 0.967719090×；>5%慢 0/6。
- public-fixed / precision_event_batch / misaligned_250x130x40_d30.bin: 0.996000642×；最差pair 0.977642595×；>5%慢 0/6。
- public-original-single / original_single_file_rounded_event_batch / longtail_1024x1024x256_d5.bin: 0.987654321×；最差pair 0.981595092×；>5%慢 0/6。
- public-random / precision_event_batch / longtail_1024x1024x256_d5.bin: 0.988236076×；最差pair 0.973932447×；>5%慢 0/6。
- public-random / precision_event_batch / misaligned_250x130x40_d30.bin: 0.998097875×；最差pair 0.986848085×；>5%慢 0/6。
- public-random / precision_event_batch / uniform_1024x1024x256_d50.bin: 0.999986972×；最差pair 0.997198398×；>5%慢 0/6。
- regression28 / precision_event_batch / h01_n32_dense_newshape.bin: 0.986327156×；最差pair 0.961157286×；>5%慢 0/6。
- regression28 / precision_event_batch / h02_n128_block_incomplete.bin: 0.991607178×；最差pair 0.968967293×；>5%慢 0/6。
- regression28 / precision_event_batch / h03_n256_multitier_newshape.bin: 0.999170730×；最差pair 0.993891707×；>5%慢 0/6。
- regression28 / precision_event_batch / t08_n256_multitier.bin: 0.999075541×；最差pair 0.991062027×；>5%慢 0/6。
- regression28 / precision_event_batch / t18_n256_block_complete.bin: 0.998703910×；最差pair 0.995193035×；>5%慢 0/6。
- regression28 / precision_event_batch / t19_n128_isolated_long.bin: 0.999900116×；最差pair 0.998141179×；>5%慢 0/6。
- tuning16 / precision_event_batch / mt03_n40_block.bin: 0.999050412×；最差pair 0.978003168×；>5%慢 0/6。
- tuning16 / precision_event_batch / mt06_n128_multitier.bin: 0.999918656×；最差pair 0.997126345×；>5%慢 0/6。
