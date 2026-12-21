# WP02 / WP03 数据库设计与验证

**当前 WP03 结论为 CONDITIONALLY_PASSED。** 本地实库验收见下文「0004 正式验收」。容器验收仍为 NEEDS_ENVIRONMENT_TEST。此前各修订段落保留对应阶段的记录。

WP01 的本地 Python 示例和两项冒烟测试已复跑通过。WP01-ENV-01 保持 OPEN。Docker 与 WSL2 验收仍待完成。本轮使用 Windows 本机的临时 PostgreSQL 18.7 实例验证数据库，Docker Compose 仍是基线部署方式。

## 模块与配置

`geo.domain` 保存 14 个状态值，`geo.shared.contracts` 保存带版本的基础记录模型，`geo.application` 提供就绪检查用例，`geo.infrastructure.db` 封装 PostgreSQL 连接，`geo.api` 装配 FastAPI 单体。数据库和迁移从环境变量 GEO_DATABASE_URL 读取连接信息。应用会话采用 UTC。持久化时间使用 TIMESTAMPTZ 与 TSTZRANGE。Pydantic 拒绝无时区的时间值。

## 首个 Alembic 修订

`0001_core_foundation` 创建 `geo_core`、空的 `geo_discovery` 和以下八张基础表。

| 表 | 用途 |
|---|---|
| tenants | 租户与隔离配置 |
| client_materials | 事实、观点、营销三类原始资料与来源级别 |
| content_portfolios | 项目以基线内容组合实体表示 |
| source_articles | 原始对象地址、内容指纹、同源家族及项目关联 |
| article_versions | 同租户、同文章的不可变版本链，记录原文与派生版本 |
| factual_claims | 双时态事实，使用 PG 18 WITHOUT OVERLAPS |
| geo_strategies | 以 strategy_id、version_num 保留基线主键，另存 strategy_version，并确保其在策略内唯一 |
| controlled_experiments | 实验登记，允许在冻结前留空 preregistration_hash，填入后须为 64 位小写十六进制 |

SQL 取自 01 卷 9B-2 DDL 的对应表定义。补充租户组合外键、版本与策略定义保护、事实来源外键和预注册哈希字段。策略初始状态依据项目规则为 S2_CANDIDATE_DSL。策略定义修改须登记新版本。实际升迁与实验锁定规则由后续工作包实现。

事实来源必须关联同租户、同来源级别且属于事实区的 client_materials 记录。文章版本独立保存，生成稿没有通往事实表的写入流程。资料入库仍需执行来源审查，防止上游把生成内容误标为事实区资料。

租户表启用并强制 RLS，通过事务内 geo.tenant_id 隔离。应用写入、可信身份到租户上下文的绑定及部署角色授权待实现。数据库超级用户能够绕过 RLS。当前应用只暴露数据库健康检查。

## 验证

在独立 PostgreSQL 18.7 实例执行 upgrade head、downgrade base、再次 upgrade head。集成测试按用例创建并清理临时数据库，验证基础表、Alembic 版本、健康检查、项目及原文血缘、事实区来源约束、时间区间冲突、策略版本保护、实验登记 CRUD 和非超级用户 RLS 读取隔离。测试数据为临时夹具。

`uv run --locked pytest -q` 得到 8 项通过，Starlette TestClient 报告 1 条 HTTPX 弃用警告。Ruff、Detect secrets 和锁文件检查通过。实库查询确认修订 0001_core_foundation 与 btree_gist 已安装。

## 完整修订 0002_core_baseline

在 0001 基础上增建 32 张基线逻辑表，`geo_core` 共 40 张逻辑表。`ai_responses_default` 是为按采集时间分区的父表增加的物理默认分区。保留 `geo_discovery` schema 和两张二期空预留表。

PostgreSQL 18.7 实库验证了从 0001 升到 0002、退回 0001、再次升到 0002，以及新库升级、回到 base 和重建。扩展包含 btree_gist、pgcrypto 和 pgvector 0.8.7。pgvector 的 `halfvec` 距离查询已实测。

三个 NOLOGIN 组角色采用显式授权。role_prod_app 可在自己的租户范围读写文章等基础记录，事实表和策略生命周期为只读。role_trainer_ro 和 role_discovery_ro 读取公共目录，私有事实不可读。role_discovery_ro 可在 geo_discovery 内创建对象。该授权范围比基线 DDL 的示意性全表 SELECT 更窄，以落实基线的私有事实授权要求。测试验证跨租户读写拦截。现有配置继续使用 geo.tenant_id。降级保留集群级组角色与扩展。

generation_runs 按基线 §4.3 约束探索概率。种子只登记教育和 DeepSeek。16 个契约按 §7.2 的冻结 JSON 样例进行往返验证，样例保存在测试夹具中。说明表与 JSON 不一致处保留示例中的发现等级后缀、name 和负收缩率。动作、漏斗和归因的完整代码表待确认，目前验证为非空字符串。共用 tenant_id 和 trace_id 在原示例缺字段处允许省略，生产边界的身份强制校验待接入。

策略的 14 状态迁移守卫按图 12 的边和项目的 L1/L2/L3 完成条件实现。现阶段守卫接收调用方已核验的证据引用，可信证据查询、状态变更事务与审计写入待接入。当前无策略升迁。端口协议、统一错误信封及日志脱敏仍待完成。

Docker、WSL2、容器内存限额和索引负载压测待实测。GEO-047 保持 OPEN。

## 收尾修订 0003_transition_evidence

0003 保留 40 张基线逻辑表，增加 strategy_transition_evidence，并复用 audit_logs。状态服务查询批准记录与项目实验，校验策略、实验版本和因果证据要求，提交成功或拒绝审计。详情见 [策略审计说明](strategy_transition_audit.md) 和 [枚举登记](enum_registry.md)。Compose 运行与 2 GiB 限额实效为 NEEDS_ENVIRONMENT_TEST，见 [Docker 验收说明](docker_acceptance.md)。

## 0004 正式验收

在 Windows 本地临时 PostgreSQL **18.7** 上执行。测试以管理员创建独立测试库，用有效的非超级用户组角色执行权限断言。Compose 与 Docker 引擎均未参与。

| 项目 | 实际结果 |
|---|---|
| Alembic | `upgrade head → downgrade -1 → upgrade head` 均退出 0。current 依次为 `0004_wp03_acceptance`、`0003_transition_evidence`、`0004_wp03_acceptance`。新库升降级至 base 也通过。 |
| 结构 | 精确比对 40 个 9B-2 表名，全部存在。另有审计证据支撑表及默认物理分区，目录查询合计 42 个表对象。geo_discovery 存在且初始对象数为 0。 |
| 扩展 | btree_gist 1.8、pgcrypto 1.4、vector 0.8.7。halfvec 距离为 1.0。 |
| 角色 | 三角色均为 NOLOGIN、NOSUPERUSER、NOBYPASSRLS。生产角色使用 geo_core 受限读写，训练角色只读公共目录，研究角色在两个应用 schema 中仅访问 geo_discovery。越权语句返回 SQLSTATE 42501。 |
| RLS | 21 个策略。表清单中所有带 tenant_id 的租户表均启用并强制 RLS。生产角色未设置上下文时读写受限，租户 A 无法读取、更新或插入租户 B 的数据，A 的本租户可写。 |
| CHECK 与类型 | 随机探索省略或传 NULL、负数、0、超过 1 均返回 23514。非法字符串返回 22P02。确定性模型或规则、人工覆盖与概率不匹配时返回 23514。随机概率 0.5 和 1.0 写入成功。 |
| 双时态 | DDL 为 `PRIMARY KEY (claim_id, valid_period WITHOUT OVERLAPS)`。同一事实的两个时间范围同时重叠返回 23P01。有效期重叠而系统期分离也返回 23P01。相邻有效期可写，空区间被拒。 |
| 种子 | education、deepseek 均存在。重复执行两次恢复缺失键且无重复，保留现有目录自定义名称。 |
| 测试 | `pytest tests/db -q` 17 passed，`pytest tests -q` 61 passed。两次均有 1 条既有 Starlette TestClient 弃用警告。 |
| 其他命令 | `ruff check .` 全通过。已用临时实例的 GEO_DATABASE_URL 运行 `python scripts/docker_database.py`，退出 0。 |

### 与 9B-2 §3.4 的核对

| 原设计 | 实际实现 | 差异原因及后续影响 |
|---|---|---|
| 40 张 geo_core 表、空 geo_discovery。ai_responses 按采集时间范围分区 | 保留全部基线表；另有 ai_responses_default 物理分区及 strategy_transition_evidence 支撑表、状态审计触发器和单次消费唯一索引 | 分区调度前可落盘，批准证据可审计。WP04 依赖的表结构可用。 |
| 原件及父版本使用单字段外键 | 加入同租户的项目、原件、父版本组合外键；要求父版本更早、版本 0 为人类原文；版本追加写，原文指纹须为 SHA-256 格式 | 防止跨租户或跨文章版本血缘。WP04 创建关联记录时需传入对应租户。 |
| 事实来源可空，按 material_id 引用 | 来源必填，绑定同租户事实区和同来源等级。双时态原写法保留，有效范围约束不依赖 sys_period | 避免来源缺失及生成稿回流。无需采用等价排他约束。后续事实历史写入须遵守有效区间零重叠。 |
| 策略键为 strategy_id 和 version_num，默认 S0 | 保留原键，另增唯一的 strategy_version，默认 S2。策略定义不可覆盖，状态更新绑定审批与审计 | 执行核心策略候选规则，保留策略版本血缘。 |
| 实验登记预注册 JSON；探索概率 DDL 主要限制随机探索 | 增加可空 SHA-256 格式预注册哈希列，按设计 §4.3 补齐确定性、贪心及人工覆盖的概率约束 | 支持冻结与实验机制审计。 |
| 示例用 app.current_tenant_id，部分表启用 RLS | 保留既有 geo.tenant_id 事务级键，21 张含租户键的表启用并强制 RLS | 保持已验证接口。WP04 须从可信身份在每次事务绑定该键。 |
| 角色授权示例允许训练、研究读取整个 geo_core | 生产角色按表和列最小授权，训练角色仅只读公共目录，研究角色限制在 geo_discovery。降级一阶恢复 0003 的研究目录读权限 | 符合本轮权限要求与私有事实治理。后续数据导出需要单独按授权开通。 |
| 扩展与角色作为依赖 | 扩展按使用顺序安装。迁移降级保留集群级角色及已安装扩展；0003 有审计或批准数据时会拒绝删除它们 | 避免向下迁移时删除共享依赖或审批证据。一阶回退 0004 已验证。 |
| 配置表由实施阶段登记 | 迁移和 db_seed.sql 以稳定键登记 education 与 deepseek | 可自动重放，保留本地目录更改。 |

### 待验证

Docker CLI 不可用，`docker compose version` 返回命令不存在。WSL 状态查询退出 50，当前会话无管理员权限。Docker 启动和健康检查、容器内完整迁移与访问回归、2 GiB 限额实效均为 NEEDS_ENVIRONMENT_TEST。目标环境的部署登录账号、负载与索引压测尚未验收。pg_jieba 不属于 §3.4 实际迁移 DDL，相关扩展另行验证。

WP04 可在隔离的 PostgreSQL 18 开发环境开始。其依赖的租户、项目、原文与版本表已验证。部署须等待容器与登录身份验收。
