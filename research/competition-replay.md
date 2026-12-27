# GEO-COMPETITION-001 原始记录与复现

原始输入和回执位于 `D:/gpt/outputs/GEO-COMPETITION-001`。源正文、受限模型请求、引用及策略候选只在授权本地路径留存。每个阶段的无正文汇总提交至私有仓库。原来源和许可见 [研究来源复核](phase15-source-audit.md)、[语料登记](../REAL_DATASET_STATUS.md)、[MDN 授权说明](https://developer.mozilla.org/en-US/docs/MDN/Writing_guidelines/Attrib_copyright_license)。

|工作包|本机输入或结果|复现模块|
|---|---|---|
|139|原 BUILD-118 冻结面板，dataset117；`BUILD-139/competition-private-local.json`| `python -m scripts.run_competition139 --help` |
|140|dataset117，原 BUILD-135 的 MDN 固定版本与历史稿；`BUILD-140/freeze-v2`、`authored-intents-private-local.json`| `python -m scripts.freeze_competition140 --help`、`python -m scripts.audit_competition_intents140 --help` |
|141|BUILD-140 冻结队列；`BUILD-141/formal-private-local.json`、`excerpt-private-local.json`| `python -m scripts.evaluate_competition141 --help`，先用 Studio 阶段生成正式候选，再进行模型阶段 |
|142|BUILD-139 已落盘的完整本机生成；`BUILD-142/replayed-metrics-private-local.json`、`failures-private-local.json`| `python -m scripts.grade_competition142 --help` |
|143|BUILD-140 冻结队列和 BUILD-138 已保存嵌套对照；`BUILD-143/recheck-v2/state-traces-private-local.json`、`shadow-input-private-local.json`| `python -m scripts.plan_competition143 --help` |
|144|BUILD-143 的已核验候选键与覆盖；`BUILD-144/shadow-replay-private-local.json`| `python -m scripts.replay_competition144 --help`，使用聚合回执中的 UTC 快照时间 |
|145|BUILD-139 和 BUILD-141 的只读回执；`BUILD-145/prepared-private-local.json`、`full-article-results-private-local.json`、`pytest-full.xml`| `python -m scripts.check_full_competition145 --help`，先索引后模型；`python -m scripts.assemble_competition145 research/results` 重建逐项矩阵 |

BUILD-139、BUILD-141、BUILD-145 使用本机模型即可运行。实库调用由现有测试管理员环境变量创建一次性 PostgreSQL 数据库。全文研究的授权来自本地已固定的开源源料，沿用 Studio 的工作台版本和 WP13 核验。BM25 程序可在相同输入回放。Qwen 可按已保存应答直接重评分。重新生成时应记录设备、对应权重版本、种子和差异。

失败库保留原稿、引用上下文、分配及响应，只对授权本机实验目录开放。外部仓库只读取计数、状态和哈希索引。

完整 MDN 留出适用性核对使用 `python -m scripts.replay_full_applicability145 --help`。本机 `BUILD-145/full-applicability` 留存 70 个家族的正式执行、拒绝与原稿，对应精确引用证据仍使用第一批 4 个配对家族。
