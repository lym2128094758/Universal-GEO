# WP09 种子策略验收矩阵

18 条定义均通过 L1–L3 及静态保护字段校验。全部入库为 S2_CANDIDATE_DSL。证据列显示冻结资料的参考等级，项目效果均待验。NO_OP 的 E4_BASELINE 标签指实验对照用途。运行时资格另由租户、证据、复核和执行器门控。

| 策略 ID | 原冻结名称 | 历史别名 | 操作数 | 当前谓词依赖 | 参考证据 | 状态 | 执行资格和余项 |
| --- | --- | --- | ---: | --- | --- | --- | --- |
| STR_CORE_0001 | 结论前置 | STR_01 | 3 | ctx.existing_conclusion, ctx.protected_genre, ctx.protected_lead, x_art.F_ART_08 | E1 | S2 | 离线候选，编辑执行器和项目实验待完成 |
| STR_CORE_0002 | 结构化摘要 | STR_02 | 4 | ctx.char_count, ctx.has_structured_summary, ctx.high_traffic, ctx.protected_lead | E1 | S2 | 离线候选，编辑执行器和项目实验待完成 |
| STR_CORE_0003 | 独立问答块 | STR_03 | 3 | ctx.uncovered_subquery, x_art.F_ART_12 | E1 | S2 | 离线候选，编辑执行器和项目实验待完成 |
| STR_CORE_0004 | 横向参数对比 | STR_04 | 4 | query.intent_type, x_art.F_ART_11 | E1 | S2 | 离线候选，编辑执行器和项目实验待完成 |
| STR_CORE_0005 | 事实定义句 | STR_05 | 3 | ctx.has_definition, query.intent_type | E1 | S2 | 离线候选，编辑执行器和项目实验待完成 |
| STR_CORE_0006 | 数值与条件绑定 | STR_06 | 3 | x_art.F_ART_06, x_art.F_ART_09 | E1 | S2 | 离线候选，编辑执行器和项目实验待完成 |
| STR_CORE_0007 | 时效与年份锚定 | STR_07 | 3 | x_art.F_ART_06, x_art.F_ART_13 | E1 | S2 | 离线候选，编辑执行器和项目实验待完成 |
| STR_CORE_0008 | 证据就近引用 | STR_08 | 3 | ctx.has_price, x_art.F_ART_07, x_art.F_ART_09 | E1 | S2 | 离线候选，编辑执行器和项目实验待完成 |
| STR_CORE_0009 | 实体名称明确化 | STR_09 | 5 | x_art.F_ART_03 | E2 | S2 | 离线候选，编辑执行器和项目实验待完成 |
| STR_CORE_0010 | 段落语义自包含 | STR_10 | 3 | x_art.F_ART_15 | E1 | S2 | 离线候选，编辑执行器和项目实验待完成 |
| STR_CORE_0011 | 层级标题重构 | STR_11 | 3 | ctx.protected_heading, x_art.F_ART_10 | E1 | S2 | 离线候选，编辑执行器和项目实验待完成 |
| STR_CORE_0012 | 问题覆盖补充 | STR_12 | 3 | x_sem.F_QRY_02 | E1 | S2 | 离线候选，编辑执行器和项目实验待完成 |
| STR_CORE_0013 | 缺失事实补充 | STR_13 | 4 | ctx.unique_fact_gap | E1 | S2 | 离线候选，编辑执行器和项目实验待完成 |
| STR_CORE_0014 | 适用边界与限制条件 | STR_14 | 3 | ctx.requires_boundary | E1 | S2 | 离线候选，编辑执行器和项目实验待完成 |
| STR_CORE_0015 | 关键术语规范 | STR_15 | 5 | ctx.terminology_conflict | E1 | S2 | 离线候选，编辑执行器和项目实验待完成 |
| STR_CORE_0016 | 技术可读性改善（AX） | STR_16 | 4 | x_ax.F_AX_01 | E1 | S2 | 候选技术建议，执行器及生产观测待接入 |
| STR_CORE_0017 | 事实冲突消解 | STR_17 | 3 | ctx.disputed_facts, ctx.superseded_conflict, x_art.F_ART_16 | E2 | S2 | 离线候选，编辑执行器和项目实验待完成 |
| STR_CORE_0018 | 保持原文不修改（NO_OP） | STR_18 | 3 | 无 | E4_BASELINE | S2 | OP_18A 原字节返回，保护动作制度待批 |

[版本化策略配置](../configs/strategies/) · [作用域与有效期](strategy_expiration.md)
