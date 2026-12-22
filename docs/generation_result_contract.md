# GenerationResult V1.0

result 内为冻结 schema_version、run_id、plan_id、provider_name、model_snapshot_id、prompt_version、edits、cited_fact_ids、token_in、token_out、api_cost_cny 和 latency_ms。操作按 WP11 顺序逐条记录，保持原文允许空 edits。伴随元数据保存计划哈希、修订、决策、父版本、文章家族、输出哈希、Patch、预算、调用方式、审核 ID 和 WP13 待核验状态。

业务接口 token 字段表示本轮真实外部用量，实际为 0。Mock 用量另存在 fixture_usage。无调用时明确 NOT_CALLED。失败保留错误、计划和原稿关联。
