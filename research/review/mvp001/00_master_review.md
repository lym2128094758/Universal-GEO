# GEO-MVP-001 复核顺序

[40 项交付及 15 本工作簿映射](deliverables.md) · [隔离多轮全文与退回记录](../article-cases/multi-round.md)

基线 BUILD-501，工程 0.1.0，迁移 0026_studio。建议只做内部辅助审稿。冻结验收的 1,503 个全量测试、后续 16 项定向复验和去重后的 1,505 个标识是不同口径。[验收记录](01_acceptance.json) · [阶段报告](../../MVP_ACCEPTANCE.md)

1. 先读 [W05 全文](../article-cases/W05.md) 和 [W08 原稿保留](../article-cases/W08.md)，再看 [正反对照](02_article_comparison.md)、[篇次](03_article_comparison.json) 和 [11 稿争议](04_semantic_edit_review.md)。
2. 沿 [策略](05_strategy_execution_matrix.csv) → [操作](06_operation_execution_matrix.csv) → [100 族漏斗](07_decision_funnel.csv) → [逐候选判定](drafts.csv) 找到 6 个入选族。[选择器审计](selector.md)
3. 用 [逐题记录](08_experiment_results.csv) 和 [分组](09_engine_comparison.csv) 核对 [实验配置](protocol.json)、[逐次成本](calls.csv) 及 [288 个配对比较](../../results/mvp_engine.json)。主比较严格引用从 25/124 减至 22/124。
4. 检查 [合成对照](10_safety_verification.csv)、[失败案例](11_failure_cases.md)、[人工状态及误阻](12_human_review_status.md)、[规划](13_dynamic_planning.md) 和 [影子学习](14_learning_status.md)。
5. [阻塞项](15_remaining_problems.md) · [复算指南](16_reproduction_guide.md) · [文件校验](17_evidence_manifest.json) · [总入口](../../../DESIGNER_START_HERE.md)。

页面中的结论基于历史本机实验。公开数据允许重算统计，不包含受限正文、题面、标准答案文本、提示、原始响应和模型权重。
