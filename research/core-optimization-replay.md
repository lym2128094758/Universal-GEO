# 核心优化专项复现

本机路径是 `D:/gpt/outputs/GEO-CORE-OPTIMIZATION-001`。真实原稿与改稿、逐篇诊断、模型请求响应、来源上下文、资格材料及完整 HTML 或 Markdown 报告在本机。远程提交源码、方法、脱敏结果和能力矩阵。

|工作包|复现入口|关键证据|
|---|---|---|
|146| `python -m scripts.audit_core_optimization146 --help` |旧正式实库的 70 个族及 1,260 行矩阵，新候选器和独立冻结 DSL 并行回放|
|147–148| `python -m scripts.evaluate_core_diagnostics --help` |带来源位置的 70 族新诊断、四类机会与阻断，独立稿件记录|
|149–150| [Studio 核心语义入口](../src/geo/studio/core_rewrite.py) 和 [正式工作台路由](../src/geo/studio/flow.py) |A/C 的成熟计划、B 的本机工作台隔离候选、WP12 补丁与严格留用|
|151| `python -m scripts.audit_semantic_guard151 --help` |14 组手工构造边界，独立三类 NLI 检查库存及缺测|
|152| `python -m scripts.run_core_optimization152 --help` |使用 BUILD-117 本机语料和 BUILD-140 冻结集合排除已用族，先完成冻结及隔离实库，然后运行本机模型|
|153| `python -m scripts.show_core_optimization153 --help` |用 BUILD-135 的 MDN 原版本，排除此前 100 个目标及已知实测路径。依次运行 freeze、model、citations、structural、render，并用 `--excerpt` 附真实负收益对照|
|154| `python -m scripts.check_core_shadow154 --help` |安全可比候选与可识别性，训练／测试互斥，正式权重无写入|

复现需要原工程虚拟环境、本机隔离 PostgreSQL 和已安装 Qwen 量化权重。优先使用 `GEO_TEST_ADMIN_DATABASE_URL` 指定环回 PostgreSQL。源材料索引见 [BUILD-140 研究语料](competition-study.md)。完整自然稿出处和证据位置见本机报告，相关软件文档及源码示例沿用其上游许可。第三方正文、模型原始回执与版本生成物无仓库副本。
