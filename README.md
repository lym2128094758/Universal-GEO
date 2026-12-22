# 通用 GEO · WP01

V1.0 基线采用 Python 3.12 模块化单体和方案零。当前入口只读取本地包元数据。工程版本与策略版本独立。

## 本地运行

使用 Git、uv 和 Python 3.12。在仓库根目录打开 PowerShell。如果 uv 安装在用户目录且未加入 PATH，先执行 `$env:Path = "$env:USERPROFILE\.local\bin;$env:Path"`。提交代码的终端也需要能找到 uv。

```powershell
uv sync --locked
uv run --locked pre-commit install
uv run --locked python -m geo
uv run --locked pytest -q
uv run --locked pre-commit run --all-files
```

示例输出包含项目名 universal-geo、版本 0.1.0 和 Python 版本。两项测试分别验证模块入口和数据库静态配置。

## 容器验收

目标环境为 WSL2 Ubuntu 24.04 和 Docker Compose v2。首次启动前将 .env.example 复制为 .env，在本机填写随机 POSTGRES_PASSWORD。端口 5432 仅绑定本机。首次创建数据卷时执行 init.sql。

```powershell
docker compose config --quiet
docker compose up -d --wait db
docker compose exec -T db psql -U geo -d geo -v ON_ERROR_STOP=1 -c "SHOW server_version" -c "SELECT extname, extversion FROM pg_extension"
docker inspect --format '{{.HostConfig.Memory}}' (docker compose ps -q db)
docker compose run --rm migrate
docker compose run --rm smoke
docker compose down
```

核对主版本 18、vector 和 btree_gist 两项扩展、内存上限 2147483648 字节及 pytest 结果。已有数据卷可通过 `docker compose exec -T db psql -U geo -d geo -v ON_ERROR_STOP=1 -f /docker-entrypoint-initdb.d/01-extensions.sql` 复核扩展。

## 工程约定

main 采用受保护分支约定，开发分支经检查和评审后合并。远端保护规则待配置。依赖以 uv.lock 为准。

冻结依据见 E:\RAG\phase9 下的 01 总架构与技术基线全书、02 执行落地总手册 V1.0。核心策略默认 S2_CANDIDATE_DSL，保留 NO_OP 和补料请求。真实效果需按 L1、L2、L3 分层取证，工程测试不触发生命周期变化。

[环境记录](docs/env.md) · [遗留问题](docs/dev_issues_log.md)

## WP02 / WP03 数据库与健康检查

启动 PG 18 后，在当前终端通过本地配置设置 GEO_DATABASE_URL，格式为
`postgresql+psycopg://<用户>:<密码>@127.0.0.1:5432/geo`。
含特殊字符的用户名和密码须按 URL 规则编码。

```powershell
uv sync --locked
uv run --locked alembic upgrade head
uv run --locked alembic current
uv run --locked uvicorn geo.api.main:app
```

`GET /system/health` 在 PostgreSQL 18 可连接、完整修订的基础表可见且 vector 已启用时返回 200，数据库未就绪时返回 503。
在专用 PG 18 测试实例设置 GEO_TEST_ADMIN_DATABASE_URL 后运行 `uv run --locked pytest -q`。
集成测试使用具有建库、安装扩展和配置角色权限的测试管理员，为每个测试创建和清理独立随机数据库。
应用部署使用获准加入 role_prod_app 的独立登录账号。应用须在完成身份校验后为租户操作设置事务级 geo.tenant_id。

WP03 当前修订为 `0004_wp03_acceptance`。它应用可重复执行的 scripts/db_roles.sql 和 scripts/db_seed.sql。研究角色的项目数据库权限限于 geo_discovery。已有本地连接变量时，`python scripts/docker_database.py` 可执行同一升级入口。

PostgreSQL 18.7 实库通过迁移往返及数据库专项测试。Docker 与 2 GiB 限额为 NEEDS_ENVIRONMENT_TEST。

[数据库设计与验证记录](docs/ddl_verification.md)

[收尾策略审计说明](docs/strategy_transition_audit.md) · [契约枚举登记](docs/enum_registry.md) · [Docker 验收命令](docs/docker_acceptance.md)

## WP04 项目与文章管理

WP04 数据结构对应 `0005_wp04_content`。先执行 `uv run --locked alembic upgrade head`，再运行 FastAPI。项目与文章接口使用事务内租户上下文，写接口要求 Idempotency-Key。开发身份配置、支持的导入格式及验收结果见 [WP04 验收说明](docs/wp04_acceptance.md)。

## WP05 原始数据与版本保存

WP05 修订为 `0006_wp05_retention`。文章导入保存未经改写的正文对象，版本完整性接口核验对象、P0 清单及父链。默认使用本地 data/objects，可用 GEO_OBJECT_ROOT 配置存储根目录。对象存储、云端设置、快照与测试见 [存储契约](docs/storage_contract.md) 和 [WP05 验收说明](docs/wp05_acceptance.md)。

## WP06 知识库

WP06 基础修订为 `0007_wp06_knowledge`，当前修订为 `0008_wp06b_governance`。KnowledgeService 提供项目级知识库、P0 资料导入、切片及来源化检索。资料审核、双时态、撤权和生产混合检索见 [WP06-B 验收](docs/wp06b_acceptance.md)。

开发审签配置使用 GEO_DEV_MATERIAL_REVIEWERS，JSON 对象按租户 UUID 配置 actor 和长度至少 32 的独立随机 token。审签接口同时要求 WP04 Bearer、X-GEO-Review-Token 和 Idempotency-Key，正式身份绑定待部署。

## WP07 统一模型接口

当前修订为 `0009_wp07_llm`。内部模型网关提供配置快照、授权检查、成本预占与结算。租户可经已授权的 `GET /system/costs` 查看本租户统计。离线 mock 和本地模型见 [模型契约](docs/llm_adapter_contract.md)、[验收报告](docs/wp07_acceptance.md)。

## WP08 文章解析与特征提取

升级至 `0011_wp08_feature_scope` 后，可通过 `POST /articles/{article_id}/diagnose` 分析已保留原件的指定版本。使用与文章管理相同的租户身份，提供 `Idempotency-Key`，并在 JSON 中传 `project_id`、`article_version_id`。接口同步返回 IR、冻结掩码、AX 和 20 项特征结果。新增版本化作用域、证据物理维度和 PIT 读取门禁，见 [第十阶段工程对齐](docs/phase10_engineering_alignment.md)。

状态为 `PARTIALLY_IMPLEMENTED`。本地实库链路和固定样例已验证。冻结模型、真实查询与策略实验证据、网页观测和目标部署环境仍需验收。参见 [WP08 验收记录](docs/wp08_acceptance.md) 和 [特征验收矩阵](docs/feature_dictionary_v1.md)。

## WP09 策略目录

升级至 `0012_wp09_registry` 后，通过租户认证访问 `GET /strategies` 和 `GET /strategies/{strategy_id}`。目录包含 18 条候选策略与 62 项操作定义。应用侧提供类型化 GEO-DSL、图检查、PIT 特征解释及复核门控。旧用法 `STR_01` 支持目录查询，返回规范 `STR_CORE_0001`。当前正式生产策略为 0。 [WP09 验收](docs/wp09_acceptance.md)

## WP10 方案零决策引擎

升级至 `0013_wp10_decisions` 后，租户可用 `POST /optimization-runs` 提交项目、文章版本和 WP08 诊断快照。请求需要 `Idempotency-Key`，返回可查询的 `run_id`。在 `GET /optimization-runs/{run_id}` 查询状态或决策结果。离线模式可生成决策交接，正式执行与发布未开放。 [WP10 验收](docs/wp10_acceptance.md)

## WP11 结构化优化计划

升至 0014 后，通过 POST /optimization-runs/{id}/plan 从已落盘的 WP10 决策归档 V1.0 OptimizationPlan。审阅员可用 POST /optimization-runs/{id}/approve-plan 批准、拒绝或收窄计划并创建新修订。离线计划及审阅与生产执行、发布资格分别记录。 [WP11 验收](docs/wp11_acceptance.md)

## WP12 隔离预览

WP12-A 和 WP12-B1 通过已审核计划生成局部 Patch 或技术工单。程序候选与原稿可逐项对照，候选保持待核验。预览需由服务端启用项目级隔离权限。 [WP12-A](docs/wp12a_acceptance.md) · [WP12-B1](docs/wp12b1_acceptance.md)
