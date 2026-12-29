# 历史研究与复现入口

最新研究为 [BT005 联合验收](review/core-breakthrough005/05.md)。建议从[一篇夜校文章](review/core-breakthrough005/example-school.md)、[45 问](review/core-breakthrough005/answers.md)、[五路线结果](review/core-breakthrough005/04.md)与[复算命令](../REPRODUCE.md)开始。

历史研究见 [BT004 联合验收](review/core-breakthrough004/04.md)、[总设计师四十问](review/core-breakthrough004/answers.md)和[复算说明](../REPRODUCE.md)。本轮仅公开脱敏结果，完整正文仅限授权本机。

[一览表](source-index.csv) 记录本机原件定位、字节数、SHA-256、同步范围及已纳入仓库的路径。同一内容按哈希去重。[第三方文献索引](literature.csv) 只登记题名、标识、来源链接及已有许可记录。

|阶段或系列|库内工程与交付|保留范围|
|---|---|---|
|第九阶段|冻结架构、策略编译和最小可运行面，见 [工程手册](../docs/wp-engineering-guide.md) 与 [架构](../ARCHITECTURE.md)|阶段全书和原始支持材料按索引留本机|
|第十阶段|文章特征、取证边界与 [工程对齐](../docs/phase10_engineering_alignment.md)|两处同内容的全文按摘要去重|
|第十一阶段 A、A-R1、C、D|冻结契约及 [历史执行矩阵](historical/phase11c-operation-mapping.csv)、[核验清单](historical/phase11c-wp13-checklist.md)|版本正文及修订有索引，B 独立原文待定位|
|第十二阶段 R1|文章冻结、前置、动态规划与 [决策契约](../docs/optimization_plan_contract.md)|原研究全文及回放留本机|
|第十三阶段|三层证据、E0–E6、按事实检索及生命周期，见实验代码和文献索引|整编版、初始实验产物与统计源数据有索引|
|第十四阶段|已有研究权重与 [未校准记录](historical/plan002-baseline-crosswalk.md)|正式原文与修订出处未定位|
|WP01–WP13|接口、Alembic、词法上下文、策略与独立核验在仓库源码和测试中|运行数据库与对象保留于本机|
|GEO-EXP|[事实级指标定义](historical/exp002-metric-definitions.md)、[工程映射](historical/exp002-implementation-crosswalk.md) 与实验脚本|原始标签与大结果包留本机|
|GEO-EXEC、GEO-PLAN、GEO-VERIFY|已实现执行器、规划、版本化安全门与相应测试，历史交付按索引查找|真实原稿、私有授权、原始候选均留本机|
|GEO-MODEL 与 BUILD|[实验状态](../EXPERIMENT_STATUS.md)、[进度](../DEVELOPMENT_PROGRESS.md) 与聚合结果|原始请求响应、个人配置、凭据、权重和 ZIP 交接包留本机|

## 可直接复现

- 六行业切分与预算的历史回放。运行 `python scripts/replay_split080.py 检验输出目录`。使用仓库冻结的 Pilot-002／003 输入，输出目录须事先创建。
- 固定收益、安全反例及回退。运行 `python scripts/probe_reward079.py 本机输出.json`。
- 共同预算、负收益前置和四臂策略配对。使用隔离 PostgreSQL 运行 `tests/integration/studio_planning084_pg.py` 与 `test_policy_attribution081_pg.py`。万字共同时间对照使用 `GEO_PLAN_SHARED_MS=1800` 与 `studio_planning082_pg.py`。
- 本机 Qwen 回答采用及先行词验证。只有在现有通过校验的本机权重和运行器可用时执行对应脚本。此类实验写入本机输出，仓库保留配对统计。
- 匿名案例与全文核验。通过隔离数据库运行 `tests/integration/test_redacted086_pg.py` 与 `test_exclusive076_pg.py`。逐项能力的登记点在 [BUILD-086 操作矩阵](results/operations-build086.csv)。

项目账号、个人 Git 身份、真实客户正文、原始模型回执、浏览器数据、数据库、权重、虚拟环境及缓存均不在同步目录。外部论文仅保留出处。验收报告中的统计用于工程和科研复核，生产决策须使用充分的独立证据。

- BUILD-087 单次真实执行器复现。运行 `python -m scripts.probe_table087 本机输出.json`，核对独立表格逐行原文与默认整稿门。
- BUILD-088 用隔离 PostgreSQL 运行 `python -m pytest -q tests/integration/test_table_write088_pg.py`，从 API 复验计划、核验、人工接受和历史版本。[合成实库结果](results/table-write-build088.json)
- BUILD-089 配置本机 Chromium 后运行 `python -m pytest -q tests/integration/studio_table089_browser.py`，复验候选逐行原句、人工保存与历史回读。[浏览器结果](results/table-review-build089.json)
- BUILD-090 运行 `python -m pytest -q tests/unit/test_table_note090.py`，复现表注的逐行证据、十三种负例和整稿回执。[表注结果](results/table-note-build090.json)
- BUILD-091 用 `python -m pytest -q tests/unit/test_table_note091.py` 复验整稿、原表行、原始证据有效期和表注位置。
- BUILD-092 重新读取研究索引中第九至第十三阶段的 13 条本机原件记录，SHA-256 全部一致；第十四阶段正式原文仍缺定位。用 `python -m pytest -q tests/integration/test_table_note092_pg.py tests/integration/studio_table_note092_browser.py` 复验表注接线及历史。[实测](results/table-note-flow-build092.json)
- BUILD-093 用 `python -m pytest -q tests/integration/test_parameter_matrix093_pg.py tests/unit/test_parameter_matrix093.py` 复验六行业、单元格原句、单位工况和缺项。[结果](results/parameter-matrix-build093.json)
- BUILD-094 用 `python -m pytest -q tests/integration/test_article_facts094_pg.py` 复验合成事实图。真实五问沿用隔离本机复现入口，仓库留汇总状态和证据计数。[脱敏复验](results/article-facts-build094.json)
- BUILD-095 运行 `python -m scripts.audit_operations095 本机输出目录` 复算 62 项执行器、独立核验、工作台通用夹具和历史证据。[操作矩阵](results/operations-build095.csv)
- BUILD-096 用 `python -m pytest -q tests/integration/test_document_horizons096_pg.py` 复验 12 类代理、三种正文探查和三个单独预算对照。[预算结果](results/document-planning-build096.json)
- BUILD-097 用 `python -m scripts.audit_reward097 本机结果.json` 复算六类收益登记、六种评分及切分差异。[收益审计](results/reward-audit-build097.json)
- BUILD-098 用 `python -m scripts.build_corpus098 本机目录` 重建六行业的全文、逐问原句与来源区间，生成结果与冻结清单可直接比对。[冻结清单](corpus/manifest-build098.json)
- BUILD-099 用 `python -m scripts.run_pipeline099 本机目录`、`python -m scripts.retrieval_compare099 本机目录`（另一次加 `--verified-candidate`）和 `python -m scripts.summarize_pipeline099 本机目录` 复算。模型及检索后端必须是已验的本地版本。[脱敏统计](results/pipeline-build099-summary.json)

- BUILD-100 系统综合验收及复现基线。[综合验收记录](results/system-acceptance-build100.json)

- BUILD-101 用 `controls(families, bind_queries=True)` 对六行业未见组复算可信查询。[查询回声复验](results/query-grounding-build101.json)

- BUILD-102 重放同版多指标表与表注链路。[多指标表注实库复验](results/matrix-note-build102.json)

- BUILD-103 授权问答修订、出处范围和摘要阻断复现。[问答实库复验](results/faq-repair-build103.json)

- BUILD-103 封闭条件下的参数摘要、冻结和原件复验。[摘要实库复验](results/extractive-summary-build103.json)

- BUILD-104 复验同预算的多源规划、历史撤权回退和冲突控制。[多源规划复验](results/term-providers-build104.json)

- BUILD-105 扩大分层未见组，留存样本摘要、独立核验、检索主比较及[复现协议](panel-build105-protocol.md)。[未见组扩展复验](results/panel-summary-build105.json)

- BUILD-106 用准确授权、其他主体与同主体无关答句复验事实和问答范围。[地点问答复验](results/qa-location-build106.json)

- BUILD-107 固定批次、双审缺测与一致性可复验。[独立评审输入](panel-build105-protocol.md)

- BUILD-108 独立复算影子假阳性、检测延迟和连续恢复。[漂移窗口复验](results/drift-window-build108.json)

- BUILD-109 双格式影子快照、损坏检查和中断恢复。[影子快照复验](results/shadow-export-build109.json)

- BUILD-110 工作台与持续负载。工程根目录运行 `python -m scripts.acceptance110 回执.json --duration 180`。[最新源码回归与负载](results/system-regression-build110.json)

- BUILD-111 独立复算冲突和信号隔离。[观测冲突复验](results/snapshot-collision-build111.json)

- BUILD-112 使用 `python -m scripts.monitor7_eval 回执目录 --temporary-db` 复算影子审批和回退。[影子审批复验](results/research-approval-build112.json)

- BUILD-113 使用冻结 BUILD-105 本机回执运行 `python -m scripts.summarize_panel105 输出目录` 重算候选分母。[候选与回退清点](results/retrieval-provenance-build113.json)

- BUILD-114 用 `python -m scripts.audit_headroom114 本机数据目录 本机汇总.json` 复算全部 45 个检索窗口。[覆盖饱和与可辨识区间](results/headroom-build114.json)

- BUILD-116 从冻结 BUILD-105 回放逐题排名和上下文。 [结果](results/zero-gain-build116.json)

- BUILD-117 正式导入可复现的公开持有数据。 [数据及许可](../REAL_DATASET_STATUS.md)

- BUILD-118 实测严格局部补丁和历史模型失败。 [分析](../MODEL_FAILURE_ANALYSIS.md)

## GEO-COMPETITION-001

[专项实验](competition-study.md) · [综合验收](competition-acceptance-build145.md) · [本机记录与复现](competition-replay.md)
