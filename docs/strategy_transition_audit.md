# 策略变更取证与审计

0003 增加一张收尾支撑表 strategy_transition_evidence。40 张冻结基线表保留。批准记录绑定 strategy_id、strategy_version 和一条特定迁移边，引用证据工件、证据等级、批准人和批准时间。需要实验的迁移附 L1/L2/L3 实验外键和审批时固定的版本映射。

可信维护流程登记批准记录并调用 apply_strategy_transition。该入口读取并锁定策略与批准记录，随后查询相关 controlled_experiments。每个实验须为 VERIFIED，prereg_config_jsonb 中的 evidence_origin 为 project，并含 experiment_version、experiment_level、treatment_strategy_id、treatment_version。L3 还须有预注册哈希。跨版本、外部文献、未核验或证据不足均会拒绝。需要 E3 确认、E4 复现或重验的迁移依赖批准记录对原始工件的审签。

状态更新与 APPLIED 审计在同一事务提交。数据库触发器要求同一事务中存在与该迁移边匹配的批准证据及成功审计。生产组角色无状态写入或证据查询权限。证据只可成功消费一次。业务拒绝以 REJECTED 单独提交，审计保留申请目标、已查到的证据和批准快照、操作者、时区时间、trace ID 和拒绝原因。审计行禁止更新和删除。存在此类审计或批准记录时拒绝降级。数据库故障导致无法提交时由调用方接收事务错误，避免将状态和审计拆开提交。

审批登记与执行使用可信维护连接，操作者来自调用方的已认证身份。交互式审批接口、维护账号的正式部署和身份接入待后续配置。当前没有项目实验凭证或实际策略升迁。
