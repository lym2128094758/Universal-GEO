# WP07 模型适配契约

ADR-003 冻结边界由 LLMProviderAdapter 与 ModelGateway 落地。领域和业务只使用规范化模型数据，供应商请求及响应只在适配器处理。

```mermaid
flowchart LR
    A["受信调用方与可信租户"] --> B["ModelGateway"]
    B --> C["路由配置快照与能力检查"]
    C --> D["资料授权"]
    D --> E["预算预占"]
    E --> F["适配器生成或 SSE"]
    F --> G["结算、结果校验与 DTO"]
    G --> H["上层用例"]
```

LLMRequest 包含项目、trace、任务、消息、temperature、最大输出、提示词版本和可选 schema/模型/运行 ID。LLMResponse 保存正文、实际或返回的模型标识、条件性精确快照、响应 ID、耗时和用量。别名不足以证明快照，正式快照要求缺失时拒绝。供应商内部 reasoning 字段和 think 内容不进入结果。用量来源区分 provider、tokenizer、estimate、unknown、mock。未返回 Token 时保留 unknown 或空字段。

JSON 模式按入册能力用原生 schema、原生 JSON 对象或提示词约束。先辨别 JSON 语法，再严格校验 Pydantic 类型、必填、枚举和额外字段。最多修复两次，修复仅再次发送已经授权的请求与固定格式提示。每次独立预算、授权和结算。已有 V1 契约和策略状态保持兼容。

SSE 增量不代表成功。调用方只在看到 final 并校验 finish_reason 后使用整稿。中断、取消和已派发但无完整账单的流保留待对账状态。关闭异步迭代器释放连接。流程使用独立尝试上限。网络层允许明确可重试状态，读超时等投递不确定情形默认不重发。单进程的限速、并发和熔断不是共享部署控制面。

```mermaid
stateDiagram-v2
    CLOSED --> OPEN: 供应商连续失败达阈值
    OPEN --> HALF_OPEN: 冷却期届满且首个探测请求
    HALF_OPEN --> CLOSED: 供应商响应恢复
    HALF_OPEN --> OPEN: 探测失败
```

连接配置及租户授权保存于受控环境和数据库。生成仅提供内部服务入口，公开 HTTP 入口为租户级 GET /system/costs。WP12 可复用此入口，WP08 未启动。
