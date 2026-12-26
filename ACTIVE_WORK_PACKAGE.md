# BUILD-113 · READY

BUILD-112 在隔离 PostgreSQL 复验双审期间撤权和并行选择。签名解析后重新核对精确模型、审批请求和选择版本，撤权或过期审批均被识别。原三次选择与回退可以复现，撤权后两个关联模型失效。19 项关联回归通过。 下一项检查两类检索视图的选稿血缘和缺测分母。

[影子审批复验](research/results/research-approval-build112.json) · [核心队列](CORE_DEVELOPMENT_QUEUE.md)
