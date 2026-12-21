# 策略生命周期与审批

复用 WP02 状态枚举和状态边、WP03 审批证据 查询、锁及同事务审计触发器。种子导入只写 S2，符合当前缺少项目实验的事实。WP09 读取状态与失效理由，审批入口继续由可信维护身份调用。

```mermaid
flowchart LR
    S0 --> S1 --> S2 --> S3 --> S4 --> S5 --> S6 --> S7 --> S8 --> S9 --> S10 --> S11
    S3 --> S12
    S4 --> S12
    S5 --> S12
    S6 --> S12
    S7 --> S11
    S11 --> S7
    S11 --> S8
    S11 --> S12
    S11 --> S13 --> S5
```

S0 LATENT_PATTERN，S1 HYPOTHESIS，S2 CANDIDATE_DSL，S3 NOVELTY_AUDIT，S4 OFFLINE_L1，S5 SIM_RAG_L2，S6 LIVE_RCT_L3，S7 CONDITIONAL_CANARY，S8 PRODUCTION，S9 MONITORING，S10 DECAY_ALERT，S11 REVERIFY_OR_REVISE，S12 RETIRED_NEGATIVE，S13 DORMANT_ARCHIVE。线上值包含规范的 S 前缀和下划线，例如 `S8_PRODUCTION`。S12 无出边，S13 经匹配审批和项目 L1、L2 证据返回 S5。附录 H 建议的额外 S1/S2→S12 与当前冻结状态图冲突，保持原图并等待负责人确认。

NO_OP 的身份为系统保护动作。其种子定义仍在 S2，内置 OP_18A 可以按对照语义原样返回字节。没有模型调用或实体自动变更。永久 S8 与普通 S8→S9 的制度冲突待批准，当前以系统保护类别独立处理。可以记录误触发及诊断原因。

审计日志、审批实验结果和策略定义按原触发器保留。新增审计视图只暴露普通业务读取所需的状态和时间。历史读以入库日期及已应用状态日志做截点查询。
