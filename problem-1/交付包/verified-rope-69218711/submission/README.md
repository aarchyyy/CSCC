# 第一题 RoPE 已测版本

当前采用 RoPE 融合，入口 SHA256：`6921871189594600b66753d8d6c0704c182ff5c50c9374b191254cb8ff305a00`。保留原 027 的两路独立推理、图形状和计时，仅替换满足条件的 RoPE 算子；不接入 gate/up 拼接。必须完整复制本目录的七个生产文件，不能只上传 submission.py。

在新账号 Z200SM_80、gfx906:sramecc+:xnack-、16368MiB、Torch2.4.1 / Transformers4.46.3 / HIP6.1.25065，使用原完整 evaluate.py、A/B/C=10/10/3，三个独立进程的中位数为：TTFT 39.522326ms，TPOT 27.573472ms，Prefill 265.672622tokens/s，Decode 50.339229tokens/s。本轮新测027的Decode中位为48.782515tokens/s，提升3.191132%；不与旧账号历史值混算。

原评测每轮A10/10、无OOM；另有A单条/批量、B同卡实时原生对照、敏感请求双路、混合/重复、0/1/3/16 token、64/65/193长度、EOS和C3×256完整输出门槛。详见evidence。C没有官方token参考，本轮对同卡原生单条完整输出一致。正式目录的单次原始完整评测接入验收已通过，A10/10、无OOM、生产字节及原官方输入/模型后检全部通过，见evidence/canonical-acceptance.json。

本包的 HIP 库仅在上述架构及软件环境实测。运行时会检查架构和源码/库SHA；无需启动时编译，不安装/升级依赖。若比赛更换架构或运行镜像，需要单独重建验证，不能直接宣称本包兼容。三轮初始化为151.23–156.11秒；按提供脚本不计入四项请求指标，另行记录。

运行：将本目录放到已有比赛code/submission目录，执行 `bash submission/run.sh --submission submission`。脚本读取现有模型、评测脚本和数据，清除旧优化环境变量并使用已验默认配置，完整校验七个生产文件。结果写入新建logs目录，不覆盖已有记录。默认 `bash submission/run.sh` 会依次独立运行原baseline及本包；`--quick`仅用于快速检查，不能替代完整成绩。性能测量期间不要运行其他GPU测试。

results_submission.json是按时间顺序保存的RoPE第1轮原结果，保持真实远程team/model路径，并非中位数；三轮原结果全部在evidence。results_baseline.json与historical-baseline来自旧027包中保存的历史官方baseline，未伪装成本轮新测。此次配对控制是027优化版本，不能误当官方baseline。

C阶段Torch峰值allocated为3006.53MiB，reserved为4626MiB，包含模型和常驻图；没有单独测得KV cache显存峰值，也不是整卡峰值。正确性和性能已经提供证据，但全场best未知，无法据此计算最终归一化分数或保证奖项。

这是代码及实验记录包；技术报告需在后续对话基于新版本更新，旧027的report不自动移入。原027代码、报告与历史结果完整保存在相邻verified-027d8596包。完整原始日志/trace归档及取舍见工作区第一小题/实验/20261011-final-validation。未替用户提交比赛材料。

正式目录接入单次结果：TTFT 38.639208ms、TPOT 27.052978ms、Prefill 271.744702tokens/s、Decode 50.217816tokens/s。此轮用于验证目录与包装，不加入注册三轮中位数。远程完整027回滚目录：`/root/private_data/第一题/(小)第一题/code/logs/rollback-027-before-rope-j18g9g8m/submission`。
