# GEO-INFRA-001 冻结需求对应表

| 阶段 | 设计与依赖 | 实现及验收顺序 |
| --- | --- | --- |
| A 基准 | 9B-4 区分文章族、重复观测与平台效果。R2 60 篇含共享短模板。 | 语料版本及分组。用现有文章导入、诊断、WP10 与 WP11 跑基准。 |
| B 记录 | WP10 求解和 WP11 审批。WP17 时间一致性与撤权。 | 以现有事务记录为权威来源。只导出允许字段，校验 PIT 和可回放性。 |
| C 实验 | WP15 发布与反馈依赖 WP05/13，WP16 实验依赖 WP15，WP17 依赖 WP16。 | 隔离状态、预注册、分组、模拟观测及统计。公网采集与发布保持关闭。 |
| D 生命周期 | S0–S13，0019 复核队列，WP10/11 现有策略使用门禁。 | 复用队列租约与去重，新增运营入口与时钟测试。 |

## GEO-INFRA-001 isolation

- A validates the author-written scenarios in `configs/benchmark`. Development and validation are the only splits read by the optimization harness.
- B adds a project-reviewer and server-allowlisted JSONL route at `GET /optimization-runs/{run_id}/learning-record`. A fixed cutoff gives stable bytes while access remains authorized. JSONL carries structured metadata, with raw material, responses, texts, and reviewer identity omitted. Raw audit remains in the existing tenant store. No probability is synthesized.
- C adds append-only simulation tables in incremental revision 0020. SQL sessions set `geo.tenant_id` and `geo.wp11_project_id`. Allocation probabilities are marginal under the configured assignment design, even in a paired design. The phase names map to the existing experimental status enum. The isolated ledger never creates production experiment grants or evidence.
- D adds `python scripts/scan_strategy_lifecycle.py --tenant <uuid> --platform deepseek --model <version>`. To run continually, add `--loop --pause-file <local-file>`. Creating that file pauses scans. Removing it resumes them. Each tick uses a new tenant transaction. The runner only creates review work and interprets no simulated finding as a lifecycle transition.
