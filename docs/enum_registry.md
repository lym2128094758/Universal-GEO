# WP02 契约枚举登记

登记版本 **1.0.1**。此版本在 WP02 收尾首次登记，以 CONTRACT SCHEMA 1.0 的冻结示例验证序列化兼容。后续变更须追加版本与变更项，并更新 ENUM_REGISTRY_VERSION。生命周期审计记录写入该版本。

| 字段 | 代码定义 | 冻结依据 |
|---|---|---|
| 动作类型 | ActionType，13 项 | 02 执行手册「第一版冻结的 13 类处置动作空间」 |
| 漏斗阶段 | FunnelStage，四阶段及三种删失标记 | 01 卷 §7.2 契约 15，9B-4 漏斗指标 |
| 归因类型 | AttributionType，verified、inconclusive、confounded、aborted、unattributable | 01 卷 §7.2 契约 15 与 9B-2 归因结果 |
| 策略状态 | StrategyLifecycle，S0–S13 | 01 卷图 12 状态机 7 |
| 证据等级 | EvidenceLevel，E0–E4 | 02 执行手册 §4.2 |
| 实验状态 | ExperimentStatus，7 项 | 01 卷图 12 状态机 5 |
| 失败类型 | FailureType，E01–E10 | 02 执行手册 §11.2 |
| 采集状态 | CollectionStatus，6 项 | 01 卷图 12 状态机 6 |

动作以 02 卷明确冻结清单为准。01 卷叙述中的 MULTI_CARRIER_DERIVE 不另增动作代码，调用方采用 MERGE_AND_DERIVE。NO_OP、REQUEST_MISSING_FACTS、HOLD_PUBLISH、REJECT_UNRECOVERABLE 均在闭集内。

漏斗前三阶段在基线中以文字描述，本次登记代码 WEB_SEARCH_TRIGGERED、INDEXED、RETRIEVED。保留示例 EXPLICITLY_CITED 及基线中已有的删失标记。归因用小写契约值，数据库里的实验归因状态沿用原大写值。实验运行状态与归因结果各自独立。新接入的证据等级、实验状态、失败类型、采集状态字段允许省略，与 1.0 示例兼容。字段出现时未知枚举一律拒绝。

启发式排序分 raw_rank_score 和模型预测 calibrated_uplift 属于候选评估；实际因果估计来自受控实验的 ate_estimate 及置信区间。候选评估禁止接收 ate_estimate。证据等级不能代替项目实验完成记录。
