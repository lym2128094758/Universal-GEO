# WP04 项目与文章管理验收

**CONDITIONALLY_PASSED**。开发验收使用 PostgreSQL 18.7 临时实库和本地 FastAPI TestClient。Docker 与 2 GiB 限额继续标记为 NEEDS_ENVIRONMENT_TEST。

## 请求与持久化

配置本地 GEO_DATABASE_URL，执行 `alembic upgrade head`。本地联调通过 GEO_DEV_TENANT_TOKENS 配置 JSON 对象，将预先创建的租户 UUID 映射到长度至少 32 的独立随机令牌。变量仅注入本机进程环境。所有 WP04 请求携带 `Authorization: Bearer <tenant-token>`。缺少有效凭据时返回 403。现有健康检查保留原响应。部署正式身份时在应用依赖边界替换租户解析器，并绑定受限 PostgreSQL 登录账号。

写接口均要求 Idempotency-Key，长度为 1–200 个可打印 ASCII 字符且无空格。请求指纹和响应在写事务内保存，按租户及操作隔离。同键同请求返回原状态码和响应，同键改请求返回 ERR_IDEMPOTENCY_CONFLICT。列表接受 limit（1–100，默认 50）和 offset。

| 方法与路径 | 请求 | 响应 |
|---|---|---|
| POST /projects | name，选填 description、business_type、status、industry_id、brand_id、product_id、target_platform_ids、project_config | 201，项目字段及 project_id、tenant_id、created_at、updated_at |
| GET /projects | limit、offset | 200，项目列表 |
| GET /projects/{project_id} | 路径 UUID | 200，项目详情 |
| PATCH /projects/{project_id} | 路径 UUID 与至少一个项目字段 | 200，更新后的项目 |
| POST /articles/import | JSON 的 project_id、title、input_format、content，追加版本时可传 article_id、parent_version_id | 201 或 200，article 与 deduplicated |
| GET /articles | limit、offset、可选 project_id | 200，当前版本摘要列表 |
| GET /articles/{article_id} | 路径 UUID | 200，文章与当前版本元数据 |
| GET /article-versions/{version_id} | 路径 UUID | 200，指定版本及 content_markdown、raw_content、raw_body_uri、raw_html_uri |

文章元数据包含 source_article_id、project_id、tenant_id、root_family_id、version_id、version_num、parent_version_id、title、summary、content_sha256、source_type、input_format、created_at、updated_at。错误信封包含 code、message、trace_id。载荷或路径格式无效用 ERR_SCHEMA_INVALID（422），陈旧父版本及跨文章内容冲突用该码的 409 响应，租户资源不可访问用 ERR_TENANT_FORBIDDEN（403），数据库暂不可用用 ERR_DATABASE_UNAVAILABLE（503）。

JSON input_format 取 text、markdown 或 html，手动粘贴走同一入口。上传文件可发送原始 UTF-8 文件字节，Content-Type 选 text/plain、text/markdown 或 text/html，project_id 和 title 等字段放查询参数。每篇正文上限 1 MiB。HTML 提取基础文本并保留原始文件字节的 UTF-8 文本。当前 URL 抓取、PDF/复杂 DOM/AX 解析另行验收。

项目沿用 content_portfolios，0005_wp04_content 新增项目字段、租户关联外键、版本哈希索引和一张带 RLS 的幂等请求表。项目创建或更新时检查行业、平台、品牌和产品。处理项目或正文写操作时数据库切换到 role_prod_app，并在同一事务设置 app.current_tenant_id 和现有 RLS 使用的 geo.tenant_id。事务结束复位。项目、品牌、产品与文章访问直接使用 RLS，跨租户 ID 和不存在的 UUID 共用权限响应。文章并发导入按租户加事务锁，使用原始 UTF-8 字节计算 SHA-256；同租户已知内容返回已有关系。初版是版本 0，修订追加在人类原稿或当前父版本之后。原始正文保存在不可变版本元数据，geo-db URI 指向该记录。未导入新版本的既有记录可缺少原始正文或输入格式。

WP03 已冻结修订未编辑。历史验收测试固定其对应修订。新版降级检查 WP04 项目元数据和幂等记录，有数据时停止回退以保护持久数据。

## 验收边界

在 PostgreSQL 18.7 验证 `alembic upgrade head → alembic downgrade -1 → alembic upgrade head`，修订依次为 0005、0004、0005。12 项集成测试、2 项 API 测试和 75 项全量测试通过。Ruff 与 git diff --check 通过。pytest 输出既有的 Starlette TestClient 弃用警告。

租户测试验证了外部品牌关联、项目读写、文章与版本读取及跨租户追加版本均被拒绝。数据库测试在 role_prod_app 下验证空租户上下文不可见、仅可见本租户数据及直接文章更新返回 42501。检查连接归还后两个事务级租户设置均未残留。

本地配置使用开发令牌；生产身份与连接授权、Docker 验证、正式部署、URL 人工取回流程待完成。当前数据模型和实库接口可作为 WP05 原始数据与版本保存的开发依赖。WP05 尚未启动。
