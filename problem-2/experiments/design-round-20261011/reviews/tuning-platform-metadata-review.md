# Tuning manifest 平台差异：输入完全相同，诊断 double 求和不同

此次远端生成完成后 raw manifest SHA 与本地不同，门禁及时拒绝继续，没有把新数据拿去 GPU 计时。本审查不改冻结生成器、spec或任何 `.bin`，也不连接远端。

原本地 manifest SHA 为 `2960c7629ec29b59c7bdc5597fd0a68cb8b46f4cb0d3ff5dcd6cc317784c43f3`，只读取得的远端 manifest SHA 为 `499456567b4c443f537e3ec36b85083129187124c1ec9c0683337ed388590a4b`。二者10项 `.bin` SHA以及 rp/ci/values/B四段SHA全部一致；本地实际文件重新读取、解析及hash与两个manifest都一致。源SHA、specSHA、参数、seed、所有CSR统计、尺寸、nnz和已舍入的参考fp32全部一致。

完整递归比较发现45个差异，全部仅在 `/cases/[i]/double_reference_spots/[j]/double_reference`。最大绝对差为 `5.5067062021407764e-14`。删除这个确切叶子后，其余完整JSON逐值一致；不能扩大到忽略整个spots/metadata或宽泛放行任何float误差。

随后从本地真实 `.bin` 逐点复算99个spots，验证：

- 本地 Python 3.14.7 的 `sum(terms)` 逐位等于99/99本地 diagnostic double值。
- 显式 `acc=0.0; for term in terms: acc+=term` 逐位等于99/99远端 diagnostic double值。
- 两种结果最终舍入为fp32后，与99/99两个manifest的 `reference_rounded_fp32` 都一致。

这些是对实际数据的实证，说明此差异来自未舍入诊断参考的求和口径，输入数据本身没有漂移。原生成器保证的 `.bin` 字节在本轮两个环境下确实一致；完整 metadata JSON的跨Python求和语义一致性则未成立，不能继续把 raw manifest 完全一致当作输入一致的唯一标准。

额外生成了**派生只读视图** `tuning-sequential-metadata-manifest.json`：从冻结本地manifest复制全部字段，只把确有差异的45个 `double_reference` 值换成基于真实输入显式顺序double复算的值，其余54个保留原JSON类型（空行builtin sum原本为整数0）。用与原生成器相同JSON序列化后，该文件与取得的远端manifest **整个序列化字节逐字节一致**，SHA正是上面的`499456...`。这比“所有double差异小于容差就放行”更严格；可让root通过这个已经证明的派生完整SHA进行metadata门禁。

`tuning-platform-metadata-review.json` 记录全部10项和99个spot的原值、显式顺序oracle、builtin sum、math.fsum以及45个差异路径。它仅审查远端manifest里的binary SHA；远端文件实体仍应由root独立重hash或在远端运行冻结生成器 `--verify-existing` 并检查退出0，然后每次新data screen前严格验证每个binary hash。这个检查不能由manifest本身替代。

未来holdout也应先固定候选/guard/计时协议，再打开生成；届时若只有同一类CPU参考metadata差异，需要再次从对应真实输入逐点证明并保留派生视图，不能把本轮10项的差异许可直接泛化。完整官方CPU reference、GPU correctness和数值恶例均不受此metadata兼容处理影响。
