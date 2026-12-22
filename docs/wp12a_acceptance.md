# WP12-A 隔离生成验收

**CONDITIONALLY_PASSED**。使用已审核的 V1.0 计划，经 WP07 Mock 返回生成真实局部 Patch，重建可查询但不进入常规最新版本的候选。OP_18A 保留原字节，不调用模型、不创建候选。账本写入尝试、版本、冻结哈希、预算及审阅 ID。

隔离 PostgreSQL 18.7 的 0016 升级、回滚至 0015 和再升级均成功。WP09 库存 18/32/62 保持。OP_02B 已接通真实工程的 Mock 适配器。无付费或真实模型调用。发布未开放。外层数据库提交中断后的对象对账、正式身份绑定、独立执行器及部署待后续。

历史回归继续保留。第一次验收发现重复段落的纯前缀插入被误计为全块替换，已修复公共前后缀对齐并重新验证。6 个事实错误回归和范围超限的负向测试均通过。正式外部模型 Schema 只允许 replace 与 insert_after。

[冻结验收矩阵](wp12_requirement_matrix.md) · [执行器](generation_executor_contract.md) · [补丁](patch_engine.md) · [事实验证](generation_fact_guard.md) · [标识](generation_labeling.md)
