# 七大状态机

冻结依据为 9B-1 §8.1。现状与目标分别记录。

| 状态机 | 代码或持久化 | 测试与缺口 |
| --- | --- | --- |
| 文档处理 | article_import / article_diagnosis | 导入与诊断集成；完整状态转换待对齐 |
| 优化任务 | decision_worker / decision_repo | WP10/11 集成；自动恢复待验 |
| 内容审核 | plan_review / verify_candidate | WP11 与 WP13-A 集成；正式审核身份待部署 |
| 发布 | 基线 published_pages | WP15 发布与回抓待实现 |
| 实验 | 基线实验表与 ExperimentPlan | 生命周期证据守卫已验；WP16 实验运行器待实现 |
| 反馈采集 | 基线采集表与枚举 | WP15 采集运行与归档待实现 |
| 策略生命周期 | domain/state_machines.py、strategy_transitions.py、0003 | test_strategy_transitions；批准、实验和审计。复核工单另记 |

## 策略冻结图参考

- S0_LATENT_PATTERN → S1_HYPOTHESIS
- S1_HYPOTHESIS → S2_CANDIDATE_DSL
- S2_CANDIDATE_DSL → S3_NOVELTY_AUDIT
- S3_NOVELTY_AUDIT → S12_RETIRED_NEGATIVE, S4_OFFLINE_L1
- S4_OFFLINE_L1 → S12_RETIRED_NEGATIVE, S5_SIM_RAG_L2
- S5_SIM_RAG_L2 → S12_RETIRED_NEGATIVE, S6_LIVE_RCT_L3
- S6_LIVE_RCT_L3 → S12_RETIRED_NEGATIVE, S7_CONDITIONAL_CANARY
- S7_CONDITIONAL_CANARY → S11_REVERIFY_OR_REVISE, S8_PRODUCTION
- S8_PRODUCTION → S9_MONITORING
- S9_MONITORING → S10_DECAY_ALERT
- S10_DECAY_ALERT → S11_REVERIFY_OR_REVISE
- S11_REVERIFY_OR_REVISE → S12_RETIRED_NEGATIVE, S13_DORMANT_ARCHIVE, S7_CONDITIONAL_CANARY, S8_PRODUCTION
- S12_RETIRED_NEGATIVE → 终态
- S13_DORMANT_ARCHIVE → S5_SIM_RAG_L2

研究图只用于核对，执行以仓库守卫为准。

0019 复核工单是与策略生命周期并行的运营记录，状态为 PENDING、RUNNING、DONE、FAILED。测试见 tests/integration/test_strategy_review_queue.py。生命周期仍以原迁移与证据守卫为准。常驻调度与生产版事件传播属于待完成项。
