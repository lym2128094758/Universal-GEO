# WP13-A 确定性事实与文档完整性验收

**CONDITIONALLY_PASSED**。按租户和项目核查已归档候选，重验事实区授权、审批、P0 版本与证据跨度，独立重放补丁和比较完整候选字节。正例支持 9 种限定等价表达，专项目录含 12 项拦截、3 项结构越权、模糊文本过审分流及显式段落/表格冲突。等价样本自动误阻断 0/9，仅表示这 9 个预先定义的例子。

POST /article-versions/{id}/verify 持久化审计和失败根因，GET /article-versions/{id}/verification-reports 提供历史。实库验证同键并发、跨租户、撤权以及生产验证器缺失。0018 绑定既有 verification_audits，保留 RLS、项目范围和 generation_runs 决策外键。受控候选 ledger 继续独立。

已经验证的显式级联覆盖有主体标注的段落、FAQ 语句与表格。隐式指代、大规模属性映射、旧值残留和复杂时间费用条件汇总仍待独立验证。当前所有模式的正式门禁均为未通过，隔离确定性结果单独记录。NLI、重排、反操纵模型均未运行。WP13-B 可在隔离环境开始，需正式中文盲测、核验模型和资源审批。WP14 可先做只读状态、Diff 和审核呈现，发布入口仍依赖完整正式质量门禁及部署验收。

[冻结矩阵](wp13_requirement_matrix.md) · [契约](verification_result_contract.md) · [运行策略](verification_policy.md) · [事实绑定](fact_binding_verification.md) · [文档重放](document_integrity.md)

已实际运行单元、集成、架构、全量 pytest，另执行 Ruff、依赖锁、密钥及 Git 差异检查。全量实测 JUnit 与 12 错例、9 等价结果均保存至交付目录。PostgreSQL 18.7 可丢弃库完成 0018 升级、降至 0017、重新升级。
