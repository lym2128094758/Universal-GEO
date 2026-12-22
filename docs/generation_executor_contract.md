# 隔离执行器接口

POST /optimization-runs/{id}/generate 接收 project_id、plan_id、expected_plan_hash 与 Idempotency-Key。GET /article-versions/{id}/diff 接收 project_id。两接口要求本地对象存储、服务器拥有的 app.state.wp12_isolated_projects 租户项目白名单及有效项目审阅凭证。普通配置默认关闭。客户端输入无法配置执行器或 provider。

服务检查策略模式、审批、当前修订、P0、特征及事实授权。24 小时为隔离审阅有效期。候选 system_generated 不纳入常规最新文章、原稿去重或事实库。GET /generation-executors 展示 62 项操作、版本、类型和实际能力，生产能力全部关闭。

成功、保持原文和失败有不同持久记录。复用 PostgreSQL 决策及文章锁。失败的对象与迁移以隔离环境验证为准。外部对象存储未启用，进程崩溃和外层提交故障后需另接持久对账。
