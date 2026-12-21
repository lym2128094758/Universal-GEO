# WP06 知识库与资料导入验收

**CONDITIONALLY_PASSED**，范围为本轮指定的内部知识库、资料导入、切片、向量及来源化检索。PostgreSQL 18.7 在 Windows 临时实库运行。历史版本回填、生产部署、真实模型、真实 COS/S3 和 Docker 继续待验收。

## 验证内容

- 按租户和项目建立知识库。已有版本、已有对象 URI、上传和可信目录批量均复用 WP05。纯文本、Markdown 和 HTML 受支持。
- 实际读取原始对象，校验 SHA-256、长度、根版本与父边。旧版本缺对象清单时写入 backfill_required。篡改对象时任务失败。
- 维度不匹配时保留失败任务，清除同一尝试的文章、知识文档、切片和向量记录。改用合规 provider 后重试成功，重复导入沿用原知识版本。
- PostgreSQL 实算 halfvec 余弦相似度。结果携带来源版本、文章族、对象 URI 和哈希。应用校验项目及来源。数据库拒绝空租户写入，对外租户任务更新影响零行。
- 只新增 0007。此前冻结迁移和 WP01–WP05 已有契约保持可用。

| 命令 | 实际结果 |
|---|---|
| alembic upgrade head | 0007_wp06_knowledge |
| pytest tests/integration -q | 27 passed |
| pytest tests/storage -q | 13 passed |
| pytest tests -q | 103 passed，1 条既有 Starlette TestClient 弃用警告 |
| ruff check . | 通过 |
| git diff --check | 通过 |

真实模型、Docker 和 COS/S3 为 NEEDS_ENVIRONMENT_TEST。当前仅使用 MockEmbedding 和本地文件。沿用 WP05 的生产身份、2 GiB 限额验证、旧对象回填及孤立对象对账限制。

冻结手册另外列出的资料三区分治、事实审核、双时态补录、撤权和 BM25 不在本轮附件的内部知识库接口范围内，仍待实现。WP07 可进入统一大模型接口开发。当前未新增真实模型或启动 WP07。
