# WP13-A 核验结果

保留冻结 VerificationResult V1.0 代码及其有限数值字段。隔离接口返回具名 DeterministicResult 投影及诊断元数据。字段同名时沿用契约含义。rerank_delta 为 null，edit_ratio 或 shrink_ratio 无法计算时为 null。该投影不能充当完整的正式门禁契约。run_id 指 WP12 生成尝试，独立 decision_id 为数据库 generation_runs 外键。overall_pass 固定 false，deterministic_status 独立。

POST /article-versions/{id}/verify 需要项目、隔离权限、审阅凭证与 Idempotency-Key。GET /article-versions/{id}/verification-reports 采用同一作用域。通过核验记录可读原因、结构状态、事实及级联冲突。
