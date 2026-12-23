# GEO-MODEL-001-A · Intern InkStone 隔离接入

端砚 TokenPlan 文档确认 OpenAI Chat Completions、账户共享 RPM/TPM，以及按输入缓存命中、输入未命中和输出 Token 结算墨点。实际模型清单与限额以登录后的账户为准。公网资料未确认 GET /models 免费，也未逐模型确认服务端 JSON Schema、对象模式、SSE usage、模型快照字段或生成速度。公开模型目录不写入账户注册表。另见[端砚用量与控制台](https://discovery.intern-ai.org.cn/token-plan/home)、[接口指南](https://discovery.intern-ai.org.cn/token-plan/home?dockey=07-agent-tools.md)和[模型与计费](https://discovery.intern-ai.org.cn/token-plan/home?dockey=04-model-limits-and-pricing.md&tabIndex=3)。

## 配置密钥

在项目根目录的当前 PowerShell 中运行 `& .\scripts\Set-GeoInternEnvironment.ps1`，在隐藏输入提示中填写 TokenPlan Key。确认账户可用模型后加 `-Model <准确模型ID>`。脚本设置本会话的 GEO_INTERN_API_KEY、GEO_INTERN_BASE_URL、GEO_INTERN_MODEL，关闭会话便不再继承。配置模板仅引用变量名。外发地址固定为端砚官方 v1，拒绝自定义宿主和重定向，禁用系统 HTTP 代理继承。

等端砚确认该账户的 GET /v1/models 无墨点计费后，运行 `uv run --offline python scripts/geo_intern_models.py --confirmed-no-charge`。命令只返回模型 ID，无生成回退。参数是明确的操作确认，无法替代供应商确认。未确认免费时可直接从官方控制台查看该账户模型。

## 真实生成预备

1. 使用隔离项目，在服务端账户映射模型获得的确切 ID，并按实际型号/价格生效和过期时间由管理员登记 llm_models、llm_prices，billing_unit=INK_POINT。单独记录租户的墨点日、月及任务限额。默认没有价格、预算及模型授权数据。
2. 以 configs/models/inkstone-isolated.example.json 为模板冻结单供应商路由。示例 16384/1200 和 6 RPM 属于本地初始约束。设置项目白名单和配置文件路径前审批测试租户、素材与精确请求指纹。端砚与原 DeepSeek 路径保持独立。
3. WP12 当前复用语义模板及闭合候选集合，在已批准的单个槽内调用模型，响应按严格 Schema 解析后再做内容匹配、Patch 与 WP13 核验。模型和原请求内容不得越过保护槽。WP12 端砚使用 prompt 约束与本地 Schema，线上流式和原生 JSON 能力留待探针。
4. 普通文本和 SSE 接口在网关层通过契约测试。已收到内容的中断流和含混 5xx 进入待对账，不自动重发。429 遵守 Retry-After 和网关截止期限，外发授权逐次确认。额度共享及多进程限制由服务端与账户提供，单机路由限流不代表账户全局限速。
5. 同一价格版本内，输入缓存维度未知按官方缓存未命中费率记账，Token 缺失或请求状态未知则保留待对账。CNY 及墨点分别列示，墨点值由 Token 与目录价格计算，控制台为实际扣减依据。
6. PLAN-002-R1 的续轮当前只接受现有确定性操作。端砚受控单轮回执可由 WP13 核验，外部生成的连续多轮执行仍未开放。未扩大可执行策略或发布能力。

任何真实生成须另行批准模型、素材、试验预算、次数、输出去向和独立审核。建议第一步用授权合成文本各做一次短文本、结构化和流式探针，留存脱敏响应及对账。通过后再试实际文章的小范围槽。
