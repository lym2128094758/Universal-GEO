# WP06 知识库与资料导入契约

WP06-B 的生产入口使用受审资料和事实授权过滤。早期 KnowledgeService 搜索保留为开发阶段接口。正式召回规则见 [混合检索契约](hybrid_retrieval_contract.md)。

## 数据与接口

`KnowledgeService` 在已验证的 PostgreSQL 事务内提供 create_knowledge_base、ingest_document、ingest_directory、list_documents、get_document、list_chunks、search_chunks 和 get_ingestion_job。调用者使用 role_prod_app，并绑定 geo.tenant_id 与 app.current_tenant_id。知识库必须属于指定项目。知识库 ID 不是授权凭据。

迁移 0007 添加六张含租户键及强制 RLS 的表。

| 表 | 作用 |
|---|---|
| knowledge_bases | 项目内的知识库路由 |
| knowledge_documents | 知识库内按 source_article_id 去重 |
| knowledge_document_versions | 将文档绑定到原文版本及 WP05 原始对象清单，同时作为来源关系 |
| knowledge_chunks | 版本内序号、章节、原文切片、切片哈希、估算 token 数 |
| knowledge_chunk_embeddings | halfvec(1024)、模型名、维度、供应商版本和 mock 标记 |
| knowledge_ingestion_jobs | 导入状态、失败阶段、错误码和完成时刻 |

WP06 复用已安装的 pgvector 和标准 halfvec(1024) 维度。知识库索引与现存事实、训练及观测数据各自保留来源和权限语义。跨表组合外键约束租户、项目、原文和版本。代码不写入 factual_claims。禁止自动将导入资料提升为已验证事实。

## 导入与失败

单篇可提交 ArticleImport、已有文章版本 UUID 或已有 WP05 原始对象 URI，三者择一。URI 仅用于查找当前租户和项目的已登记对象。目录批量由可信内部调用者提供允许根目录，按文件名稳定处理最多 100 个一级目录条目，拒绝超出根目录的批次，忽略符号链接与不支持的扩展名。类型依据文件后缀、提交格式或 P0 记录。输入为 UTF-8 纯文本、Markdown 或 HTML。批量不接受远程文件地址。

单篇导入先创建任务，再在保存点内校验来源版本、P0 对象哈希与长度、根版本和全部父边。服务调用 WP05 读取原始对象。新提交的文章同时使用 WP05 导入流程。随后切片、验证向量并写入版本来源关系、切片和向量。已入库的同一版本也先复核原始对象，再返回现存知识版本。事务锁和唯一键防止同知识库同版本重复写入。不同版本各自保留原文来源。

阶段失败会回滚保存点，返回 failed 或 backfill_required 任务。调用方须提交外层事务以保留失败记录。首次原文写入后数据库事务失败可能遗留未引用的对象，并沿用 WP05 对账待办。底层数据库连接失效时无法保证落失败任务。

只有经过 P0 留存校验的版本可进入知识库。历史内联版本无对象清单时返回 backfill_required 和 ERR_P0_BACKFILL_REQUIRED，原始资料保持可追溯。

## 切片与检索

切片配置包括 chunk_size、chunk_overlap、min_chunk_size 和 max_chunk_size。切片以 Unicode 码点计长度，包含章节标题。普通正文优先沿空白边界切分。HTML 复用 WP04 的基础文本提取。Markdown 围栏完整保留，未闭合或超过硬上限的围栏触发导入失败。min_chunk_size 用于控制短尾合并。token_count 为确定性估算。策略版本含参数摘要，已有版本复用首次入库的切片结果。

EmbeddingProvider 定义 embed_texts、model_name、dimension、provider_version 和 is_mock。本轮使用明确标记为 mock 的本地词元散列向量。所有向量进入数据库前检查 1024 维、有限、非零及批次条数。查询仅比较相同模型、版本和 mock 标记的向量。实际读取用 pgvector 余弦距离，支持字面关键词和来源文章筛选。

结果包含 knowledge_base_id、knowledge_chunk_id、source_article_id、article_version_id、root_family_id、chunk_index、source_uri、content_sha256、chunk_sha256 和 similarity。余弦得分仅用于检索。测试使用 mock 向量，不产生真实模型效果或项目实验证据。
