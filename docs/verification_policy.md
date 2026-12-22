# 核验运行政策

离线研究启用文档、事实、来源与显式级联。受控实验和生产仍需要独立 NLI、重排和反操纵门禁。三个验证器都记 NOT_RUN，rerank_delta 为 null。状态优先级依次为 BLOCKED、REVIEW_REQUIRED、INSUFFICIENT_EVIDENCE、VERIFIER_UNAVAILABLE、PASS。报告只开放隔离项目。审核人员不能通过请求关闭门禁，正式发布关闭。

检查与持久化通过独立保存点处理。失败状态作为结果记入审计和 failure_cases，成功提交后返回。整笔数据库事务故障的跨事务恢复仍需额外设施。
