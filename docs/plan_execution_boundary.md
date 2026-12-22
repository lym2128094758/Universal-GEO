# 从 WP11 到 WP12 和 WP13

WP12 输入是已重验的 V1.0 OptimizationPlan 与 `wp11-frozen-slots-1` 类型化槽位。读取步骤顺序、原始版本和哈希、块范围、操作及版本、模板、受保护标识、独立事实白名单、预算、依赖和后置验证要求。正文和批准事实以结构化数据注入。人工备注或文章里的指令无法改写控制字段。

| 冻结动作 | WP11 行为 |
| --- | --- |
| HOLD_PUBLISH | 禁止发布。求解异常另记录 SOLVER_FAILURE |
| REJECT_UNRECOVERABLE | 标记来源阻断。无法重验原始对象时拒绝建档 |
| AX_FIX_ONLY | 技术整改引用及工单语义，零正文槽 |
| REQUEST_MISSING_FACTS | 传递补录需求，零正文槽 |
| NO_OP | 原字节保留，登记 OP_18A，零改幅 |
| RETARGET_TOPIC | 人工审核 |
| SPLIT_ARTICLES | 人工审核 |
| CHANGE_FORMAT | 人工审核 |
| FULL_RESTRUCTURE | 人工复核与独立计划授权 |
| INJECT_FACTS | 受控授权事实槽，位置或事实不明确则阻断 |
| ADJUST_ORG | 有序受控槽 |
| MICRO_EDIT | 有序受控槽，附微创比例上限 |
| MERGE_AND_DERIVE | 合并和派生专项审核，暂不下发正文 |

NO_OP 同时记录保持原文、实验对照、求解最优、异常降级、发布允许、发布暂缓、补料和人工复核八个独立信号。原决策的诊断原因保留。所有当前计划均不产生生成或发布资格。

WP12 可在隔离环境实现 Mock 槽位执行、结构化响应及精确 Patch，但需为各操作单独确认选择规则、操作后置条件、参数来源、内容保真、上下文范围和事实再授权。WP13 需做冻结原始字节比对和闭卷事实一致性等硬门控。持久任务恢复、生产身份、Docker、2 GiB 与生产闭环仍待验收。
