# GEO-EXP-002 事实级指标

研究命名空间为 geo-exp002-source-evidence-v1，保留正式 M01–M14 定义。K 为 1、3、5。必要事实集合按查询冻结，所有版本使用相同的来源事实 ID。

| 指标 | 计算 |
| --- | --- |
| Fact Coverage | 前 K 命中的不同必要事实 ÷ 冻结必要事实数 |
| Complete Answer | 非外部资料问题且全部必要事实被检索到，计 1 |
| Redundancy | 必要事实出现次数减去不重复事实数，再除以出现次数 |
| Qualifier Coverage | 命中的不同冻结限定 ID ÷ 需要的限定数 |
| Wrong Entity Rate | 已标错主体证据出现次数 ÷ 正确与错误证据出现次数 |
| Density | 不重复覆盖的必要事实数 ÷ 前 K 切片的检索 tokenizer 计数 |
| Original Retention | 变体命中的原版 Top-K 必要事实 ÷ 原版 Top-K 必要事实数 |
| Contradictory Evidence | Top-K 命中一个已标冲突 ID 计 1 |
| Unsupported Answer Risk | 对需要外部资料的问题，返回的候选里有看似相关声明时提示研究风险 |
| Coverage@ContextBudget | 沿排序取完整切片直到下一段超预算，合计覆盖不同必要事实 |

手算：A、A、B 三个切片各占 5、5、7 token。必要事实为 A、B。Top-3 覆盖为 2/2，重复率为 1/3，密度为 2/17，预算为 10 时覆盖为 1/2。零分母输出 null 和 NOT_APPLICABLE。未知标签、未运行或未取得结果分别为 UNKNOWN、NOT_RUN 和 MISSING。

限定标签以整条原文条件为保护锚，不是逐个单位、时间和地区的独立盲审。冲突指标的本地实现可以消费显式冲突标注，硬集未用无人工复核的同主体矛盾自动推断来测冲突率。Unsupported Answer Risk 是检索风险信号，不能证明生成已产生错误。
在困难基准缺少同主体冲突金标时，Contradictory Evidence 输出 UNKNOWN，避免把未经标注的冲突解释成观测零值。受控用例分别验证有完整冲突金标时的测得 0 和 1。
