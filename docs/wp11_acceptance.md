# WP11 结构化优化计划验收

**CONDITIONALLY_PASSED**。离线决策至正式 V1.0 计划、审核、覆盖和不可变归档链路通过隔离 PostgreSQL 验证。生产执行及发布继续关闭。WP10 在 213 项回归通过后独立提交为 `423e0e1d98ec9609e297fcdd259d0e261ec222de`。WP11 保留工作区，未推送。

## 工程证据与交付

- 冻结 15 项逐项验收，附实现、直接测试和缺口。[需求矩阵](wp11_requirement_matrix.md)
- [V1.0 字段矩阵与 JSON Schema](optimization_plan_contract.md)、[API 与审阅](plan_review_contract.md)、[审批及事实授权](plan_fact_authorization.md)、[预算](plan_budget.md)、[13 类动作与执行边界](plan_execution_boundary.md)。
- 62 项原子操作均保留原 ID，已登记八类编辑槽选择规则，四项 AX 操作只提供工单绑定，OP_18A 仍为唯一字节恒等能力。[逐项归属](wp11_operation_execution_mapping.md)
- R1 32 条基线边、18 个兼容谓词和 62 项操作逐项核对。17 候选边、6 语义变化、7 研究候选、87 参数和插件特征均未主动引入。[研究对齐](wp11_phase11a_r1_alignment.md)
- 新增 `optimization_plans`、`optimization_plan_reviews`，绑定已归档的 `generation_runs`，复用 `audit_logs`。增量迁移 `0014_wp11_plans` 强制 RLS、复合外键、父子修订、追加审计及审阅唯一性。
- 真实实库竞争覆盖构建、双审阅争用、批准与拒绝互斥、旧修订拒绝、同键回放、同键换体、事务失败回滚。普通审核保留原决策机制，覆盖审计另记 human_override 与 NULL 概率。
- 资料撤权、授权期限、版本变更、策略暂停、原稿哈希不一致时拒绝旧计划；允许对已通过的只读范围查看修订。冻结正文仍在 P0 对象中，计划只开放精确授权槽。

## 文件清单

| 类型 | 文件 |
| --- | --- |
| 决策和审核 | src/geo/decision/plan_models.py、src/geo/decision/plan_builder.py、src/geo/application/plan_review.py、src/geo/api/routes/plans.py |
| 数据库 | src/geo/infrastructure/db/repos/plan_repo.py、migrations/versions/0014_wp11_plans.py、migrations/versions/0014_wp11_plans.sql |
| 契约与核查 | configs/optimization_plan_v1.schema.json、scripts/audit_wp11_r1.py、scripts/export_wp11_acceptance.py |
| 测试 | tests/unit/test_plan_builder.py、tests/integration/test_wp11_plans.py、tests/integration/test_wp11_plan_boundaries.py |
| 交付文档 | docs/wp11_requirement_matrix.md、docs/wp11_acceptance.md、docs/optimization_plan_contract.md、docs/plan_review_contract.md、docs/plan_fact_authorization.md、docs/plan_budget.md、docs/plan_execution_boundary.md、docs/wp11_operation_execution_mapping.md、docs/wp11_phase11a_r1_alignment.md |
| 修改 | src/geo/api/main.py、README.md、docs/dev_issues_log.md |

## 交接与缺口

WP12 可以在隔离环境开始消费受控槽位，并以 Mock 回归精确 Patch、预算复算、数据与指令分离和事实再授权。其前置事项还包括结构化输出 Schema、操作选择和依赖细化、正式身份、固定评审样本、部署及资源验收。语义案例召回和冻结的批量请求不在本轮。复杂 HTML 编辑、跨段结构编辑、备选操作选择规则、研究参数、成本标定和发布硬门控仍待后续。

## 实测命令与结果

| 命令 | 实测 |
| --- | --- |
| WP10 独立提交前 pytest tests -q --tb=short | 213 通过，0 失败，0 跳过 |
| Alembic heads、current、upgrade head、downgrade 0013_wp10_decisions、upgrade head、current | PostgreSQL 18.7 临时数据库往返成功，唯一 head 为 0014_wp11_plans |
| PostgreSQL 基线及隔离查询 | 18 S2、32 边、总交互权重 0、61 DEFINITION_ONLY 及 1 BYTE_IDENTITY，两表强制 RLS |
| pytest tests/unit -q | 98 通过 |
| pytest tests/integration -q --junitxml WP11_实库集成_junit.xml | 69 通过，含 WP10 15 个案例与 WP11 新增实库验证 |
| pytest tests/architecture -q | 2 通过 |
| pytest tests -q --tb=short | 244 通过，0 失败，0 跳过 |
| ruff check .、uv lock --check、git diff --check、Detect secrets | 通过。扫描 25 个变更路径，额外核对 22 个新增文件的行尾空格 |
| python scripts/audit_wp11_r1.py、JSON Schema 校验和生成文件对比 | 通过 |
| python scripts/export_wp11_acceptance.py | 20 个专项结果均映射至通过的实库断言 |

第一次独立数据库核查时将操作状态误读为独立列，随后改用已冻结的 definition 字段重跑，迁移和核查全部通过。临时库清理完成。Docker、2 GiB 和正式部署标记 NEEDS_ENVIRONMENT_TEST。

## 演示结果

演示以虚构业务资料和真实数据库为基础。A 考研培训首段摘要通过审阅。B 消费电子缺少参数来源并生成补料需求。C 工业设备保留原文和冻结范围。三份计划执行和发布资格均为 false。展示用问题为场景描述，比较案例另将 comparison 意图用于 WP10 决策。三篇原文、版本、特征、候选、决策、计划和审阅 JSON 及中文报告保存到 D:/gpt/outputs/通用GEO_WP11/。
