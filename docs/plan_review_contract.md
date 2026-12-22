# WP11 创建与人工审阅

| 方法 | 路径 | 请求 | 响应 |
| --- | --- | --- | --- |
| POST | /optimization-runs/{id}/plan | project_id，Idempotency-Key | 201 首次归档，已存在时返回归档 |
| GET | /optimization-runs/{id}/plan | project_id，选填 plan_id | 当前或历史版本以及四类独立资格 |
| GET | /optimization-runs/{id}/plan/versions | project_id | ID、哈希、修订、父 ID 和创建时间 |
| GET | /optimization-runs/{id}/plan/reviews | project_id，审阅凭证 | 审核轨迹 |
| GET | /optimization-runs/{id}/plan/diff | project_id、派生 plan_id | 前后计划、槽位和预算 |
| POST | /optimization-runs/{id}/approve-plan | project_id、action、plan_id、expected_plan_hash、reason，覆盖时提供 changes | 审阅 ID 和对应计划 |

沿用现有租户 Bearer 认证。审阅端额外通过 `X-GEO-Plan-Review-Token` 校验 `GEO_DEV_PLAN_REVIEWERS` 中精确绑定租户与项目的独立本地审阅员。配置结构是租户 UUID 到审阅员记录数组，记录包含 actor、token、project_ids。正式身份由部署阶段接入。备注仅进入审阅审计，不参与指令构建。

APPROVE、REJECT 和 OVERRIDE 各结束当前待审修订。覆盖只允许收窄目标和预算，生成新的待审子修订并复过全部校验。原计划、父子哈希、快照、字段差异、账号、理由、审阅时间和 trace 均可追溯。只有实际覆盖写入 human_override，概率 NULL。原始决策机制与实验臂原样保留。

请求先锁定租户文章导入与决策归档，随后重新验证对象和当前授权。计划每修订最多一条终态审阅。重试重新校验授权，同键换体返回 ERR_IDEMPOTENCY_CONFLICT，基于旧哈希返回 ERR_PLAN_REVISION_STALE。失败事务整体回滚。审阅期间锁定当前引用的 WP06 事实和资料行。未绑定审阅角色、其他租户或错误项目返回 403。排队决策、版本变化、撤权、失效事实和策略停用返回统一 409 错误信封。

四类返回值独立。计划有效、审阅通过是分别记载的历史行为。执行资格与发布资格继续保持关闭。
