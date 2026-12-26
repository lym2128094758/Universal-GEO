# BUILD-076 · IN_PROGRESS

BUILD-075 · 把固定证据检索差分接入工作台与运行记录 · TESTED。冻结必要原文证据、同一查询和竞争版本，复用 WP06 BM25、真实本机 BGE-M3、pgvector 与 RRF。三种方法在合成非零对照的 120 和 256 预算覆盖差均为 1，2048 为 0，NO_OP 对照为零。工作台现场保存并重开，同一运行数据库回读一致。重排、外部观测和实际费用缺测，参数消融列 077。

从 CORE_DEVELOPMENT_QUEUE.json 开始接续，使用独立 PostgreSQL，保留已生成的失败复现和验收证据。
