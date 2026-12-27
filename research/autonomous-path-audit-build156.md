# BUILD-156 六模块实际路径核对

|模块|正式工作台和数据入口|研究或隔离调用|已有执行证据|缺口|
|---|---|---|---|---|
|原件、理解、知识|Studio `article.parse_snapshot/analyze` 和 `flow.resources`；应用 `article_diagnosis.diagnose/write_snapshot`、WP06 检索|原始导入、结构稿、事实图和公开语料脚本|隔离库版本保存、源位置、Markdown 标题真实稿|Studio 直接原文特征和应用数据库快照来源不同；无权事实和语义归属保持未知|
|策略|Studio `flow.choices` 到原子执行器；核心应用 `strategy_candidates.evaluate_catalog` 到 DSL|BUILD-146 两边分开回放，逐项审计 62 项|70×18，能进自动模式的理论路由 23；实证只选中 OP_11A|冻结 DSL 结果并未统一喂给 Studio；若以下线旧逻辑替代会变更权限|
|规划|Studio `flow.decide/document_plan`；应用计划与审批 `decision_run` 和 `plan_review`|搜索、独立实库和合成负前置|小候选同预算可复现、核心 70 族只出现一个正式候选|观测收益与全局最优证明仍需区分；缺同族可比较多安全候选|
|生成和核验|Studio `flow.audit_candidate/feedback`；WP12/13 的独立提案、补丁、审批|Studio `core_rewrite.execute` 本机语义研究、应用隔离研究运行|真实 Qwen 11 次局部调用和 8 个改稿，0 正式采用|语义生成与独立充分确认之间仍存在断点|
|检索实验|Studio retrieval 实验与 `build_planning.local_evaluation`；公开实验无上线调用|BM25/BGE/RRF、固定源、重检索与竞争|BUILD-139 至 145 配对，真实本机生成持平；局部换段一例正|平台因果缺测、自然行业不足，部分样本只证明词面证据|
|学习和治理|Studio 条件化反馈、WP09/WP10 及影子 warehouse/lifecycle|同源切分、影子漂移与组合回放|本机影子真实检索回放，正式权重未改|没有业务证据、独立留用的语义改稿不足以比较学习效果|

同一字段名在不同入口代表不同层次。Studio `plan.actions` 是发现的可执行槽，`report.operations` 是求解选择。核验通过的轮次也可能因为无净收益而不成为推荐检查点。详细逐项入口在 [BUILD-146](core-optimization-audit-build146.md)。正式语义、模型可用、实测收益分别登记。

自动模式使用的单元测试、PostgreSQL 路径以及可复现实验分别见 [核心优化验收](core-optimization-acceptance-build154.md) 和 [竞争验收](competition-acceptance-build145.md)。
