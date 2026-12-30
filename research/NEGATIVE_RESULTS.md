# 失败与不显著结果

<!-- review:start -->
**GEO-CORE-RESEARCH-007 · 同族多策略观测与独立盲评 · 公开 main b94b485**　45 份新提案均在检索前止步，44 份有多重阻力。历史第三问 12 份改稿中，8 份前移后原段退出上下文，3 份完整请求未变。R016、R118 的胜负都来自未入选稿。
<!-- review:end -->

|观察|可复查的证据|边界|
|---|---|---|
|文章命中饱和，切片召回反向|[EXP-002](review/history/GEO-EXP-002.md)，旧池 RRF Recall@3 从 97.50% 降至 78.33%|分母随冗余切片扩大|
|语义错误曾通过|[EXEC-R1](review/history/GEO-EXEC-001-R1.md)、[R2](review/history/GEO-EXEC-001-R2.md)|修后返回零槽，不能称成功改写|
|有效计划无法续轮|[PLAN-002](review/history/GEO-PLAN-002.md)，17 次二轮被拒；810 组首轮中 10 下降|[修订](review/history/GEO-PLAN-002-R1_EXEC-002.md)隔离二改 6 篇、三改 0|
|生成后仍有失败|[模型热修](review/history/GEO-MODEL-002-R2-HOTFIX.md)有 236 次供应商限流记录|请求总量不等于成功返回|
|短答优于复杂搜索|[规划数据](review/mvp001/planning.csv)，短答均值高于 DP|代理最优并非真实回答最优|
|普通 GEO 或原稿获胜|[逐族](review/article-cases/contrasts.csv) 区分 A2 与 A1|F001/A3 跨问损失，F002/A2 胜 A5|
|引用未提升|[主统计](results/mvp_engine.json)，25 到 22，校正 p 约 0.491|只有 62 个成对族|
|模型真实生成，语义写入 0|[漏斗](review/mvp001/07_decision_funnel.csv)及[误阻](review/mvp001/12_human_review_status.md)|未获独立人工证据|
