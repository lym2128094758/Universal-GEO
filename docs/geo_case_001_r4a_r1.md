# GEO-CASE-001-R4A-R1

## 语义隔离版本

新决策默认使用 `source-semantic-r4a-r1-v2` 与操作版本 1.1.0。旧档案继续按 1.0.0 复算。重新产生历史计划须在受控测试应用中启用 `wp12_semantic_legacy_replay`。0001 仅移动唯一、显式、自足的结论句。0002 没有非重复合格摘要时保留原文。0014 仍执行原文标签补丁，WP13 仅对精确绑定、独立重算后字节一致的展示前缀进行剥离。旧事实比较、安全门和冻结策略图仍运行。

## 默认关闭的外部通道

- 现有隔离项目与审阅身份约束仍适用。`/optimization-runs/{run_id}/generate` 只有显式提供 `external_material_id` 才尝试外部模型，必须绑定当前文章版本。仅允许新版语义计划的单个批准槽。
- 由独立部署管理员配置 `GEO_WP12_EXTERNAL_CONFIG`（可信本机 JSON 路径）及 `GEO_WP12_EXTERNAL_PROJECTS`（逗号分隔的 `tenant_uuid/project_uuid`）。复用 `configs/deepseek_r4a.example.json` 的配置结构和环境凭据引用。使用固定官方 DeepSeek HTTPS 端点及 JSON object；数据库批准细化到请求指纹及材料 ID。
- 审批人使用 `make_request` 从已审计划、本槽原文及授权证据复建请求，固定模型名和材料 ID 后通过 `request_fingerprint` 计算授权指纹。数据库仍要求有效价格、任务/日/月预算、租户外发许可及有效授权。输出经过 WP07 结构化校验和 WP12 精确补丁。外发后撤权会丢弃候选，但已消费调用继续记账。
- WP07 成本账本记录每次尝试。WP12 收据中的 token 和费用对应入稿的成功模型响应；查看全部重试和待对账费用以成本账本为准。已保存的候选幂等回放不重新外发。独立 WP13 核验与发布许可分离。

本轮只运行本地 MockTransport。真实请求 0，真实文章外发 0。外部受控闭集合模式的验证不表示已经具备自由改写能力。

## 语义扩展

`geo.generation.evidence_edit` 提供 L0/L1/L2/L3 范围、声明、字节证据、多对多对齐和独立评定接口。L2/L3 没有运行时授权策略，算法、阈值及服务商行为需另行验证。
