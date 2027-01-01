# 六模块功能矩阵

<!-- review:start -->
**013 · 正文改稿和严格引用实测 · 公开 main 9b4719b4，012 阶段性验收通过**　[逐族结果](research/results/core-research013/families.csv) · 完成 906 个冲突槽审计，研发四版文章生成、原位完整证据突出和时间承接复核。不同范围双父两问均可见且证据完整由 0 族增至 1 族。
<!-- review:end -->

## GEO-CORE-BREAKTHROUGH-003 · V4-BT003.5

文章分析能给出关系观察与证据定位；查询绑定仍缺开放题充分证明；策略装配有 7 类新组件在自然稿入排；收益模型仅作折外回放；安全核验可识别部分跨句风险；反馈与生命周期仍隔离，无生产更新。[实测边界](research/review/core-breakthrough003/15.md)。

## V4-BT002.2

事实图与段落正式记录、十类短答、十二类可逆组件和权限链已执行。复杂表注、跨段语义、独立收益与业务长期记录待验证。 [验收证据](research/review/core-breakthrough002/16.md)

## 第四代联合验收

[六模块实测矩阵](research/review/engine-v4/capabilities.csv)。查询、诊断、编辑、核验、模拟、影子回滚已运行，真实客户收益和生产自动升级仍缺证据。


[输入输出、原始子模块和流程图](SYSTEM_ARCHITECTURE.md) · [结构化矩阵](research/designer-review/system_inventory.json)。表名来自迁移，包含关联表。研究回放并不一定写这些表。各模块仍缺独立生产业务验收。

|模块与代码|验证到哪一步|接口或登记|模拟范围|缺口和依赖|
|---|---|---|---|---|
|[文章理解与知识库](src/geo/studio/query_evidence.py)|按版本定位和限定抽取，10 篇可诊断|网页快照导入、外部事实确认接口|冲突场景仅隔离演练|跨来源裁决、双时态历史完整性仍需来源授权和人工判断|
|[策略执行与治理](src/geo/build_strategy/engine.py)|18 条注册，42 项操作有执行器|版本更新、审核及状态迁移|过期与重新激活回放|缺全策略自然稿可执行证明，依赖审签、版本与证据等级|
|[优化决策与收益](src/geo/build_planning/search.py)|276 族离线比较，MVP 87 个绑定计划|生产价值与平台权重输入|CP-SAT、DP、组合与反事实归因|缺独立目标、实测转移和跨期收益，需同池随机对照|
|[生成与独立核验](src/geo/studio/mvp_drafts.py)|79 族实改，语义正式采用 0|复核登记、授权补充与保存接口|合成等价与危险挑战，排版保存恢复 2 篇|需要可信签审、跨句核验、版本回滚及独立自然稿标签|
|[实验与平台观测](src/geo/build_lab/mvp_engine.py)|六配置实跑，2552 行，39 份快照可解析|发布、抓取、索引及人工观测登记|模拟突变、反操纵和功效研究|真实发布、收录和商业引用未验收，需外部授权和独立观测|
|[学习与策略发现](src/geo/build_learning/research.py)|同源及跨来源回放，业务入训 0|审批、归档、撤回及再验证|离线反馈、漂移警报、策略发现|缺长期反馈、独立验证与可回滚在线更新，未经人工审批不晋级|

## 容易遗漏的边界

- [资料治理](migrations/versions/0008_wp06b_governance.sql)与[并列事实](src/geo/studio/parallel_facts.py)。来源可用时间、事实有效时间和入库版本要分别核查，不能从单条记录推导完整双时态裁决。动态特征随上下文变化，见[查询范围](migrations/versions/0011_wp08_feature_scope.sql)。
- [S0–S13](src/geo/domain/state_machines.py)从潜在规律、假设与审计进入离线、模拟、实网、灰度、生产与监测。S10 告警后转 S11，S12 负面退役无出口，S13 休眠须回 S5，不能直接恢复生产。策略更新须保留版本证据与审批。[历史缺口](research/review/history/11a-r1-08.md)
- [选择与组合](research/review/mvp001/selector.md) · [求解、回退和奖励](research/review/mvp001/13_dynamic_planning.md) · [组合可识别性](research/review/history/11a-r1-09.md)。反事实和 Shapley 只能解释所测臂，不能消除缺臂及选择偏差。
- [实验统计](research/review/mvp001/16_reproduction_guide.md)以族为单位，预注册仍需基于最小可检测效应估计功效。[漂移与学习](research/review/mvp001/14_learning_status.md)无真实平台因果结论。[反操纵与收录](src/geo/studio/mvp_publish.py)只检查快照与登记，事实安全仍由独立核验和授权把关。
