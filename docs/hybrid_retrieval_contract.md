# BM25 与向量混合检索

生产默认 keyword_only，允许 corpus_zone 为 fact、case 或 external。生成事实依据限定 fact。research 在生产入参和 SQL 候选层拒绝。按租户、项目、知识库与来源当前授权过滤后，fact 区还要求有当前有效、已确认且正文切片包含的原文证据。返回的 fact_evidence 给出认知 ID、原句和源码点位置。完整 chunk_text 是上下文，后续生成须使用获准的事实原句与事实 ID。

```mermaid
flowchart TD
    T["租户与项目"] --> S["SQL 区域、授权、时态、来源过滤"]
    S --> B["可见候选上计算 BM25"]
    S --> V["相同向量空间的 pgvector 余弦"]
    B --> R["按 chunk ID 融合 RRF"]
    V --> R
    R --> E["独立召回 + 融合排名 + 来源证据"]
```

## 方案与参数

本地 PostgreSQL 18.7 可用扩展查询只找到 vector 和 btree_gist，pg_jieba、pg_textsearch 均未列出。首版用进程内 BM25 计算当前事务可见语料的文档频次、长度及饱和项。无需独立服务或持久 Python 索引。后续可对比可部署的 PostgreSQL BM25/中文扩展及托管方案。保留 exact pgvector 排序。初值 k1=1.2、b=0.75、RRF k=60、候选硬上限 5000，均为待标定工程参数。超过候选上限时拒绝整次请求，避免用任意截断语料计算 IDF。

分词器 wp06b-cjk-dictionary-v1 保留汉字、相邻词元及小词典，英文术语、数字、年份和 GE-2026 等带连字符编号保留为完整词元。切片为 deterministic-v2，保留章节面包屑、Markdown 表格和普通 HTML 表格列含义，超长围栏、超长表格、合并单元格或嵌套 HTML 表格待预处理。token_count 是估算值。旧切片保留，可在新知识库用同一原始对象复建。正文切片的定位使用版本、章节和切片序号；事实证据额外具有精确原文位置。

支持 keyword_only、vector_only、hybrid，返回独立两路分数与排名，以及可重算的 RRF 分数。实时 SQL 校验权限和撤权状态，内存仅接收已授权候选。向量只比较模型名、版本、维度和 mock 标记全部一致的空间。同为 1024 维的模型互不混用。mock 只能在显式 evaluation 模式用于链路验证。真实检索质量、分词参数和资源预算留待后续样本实测。
