# 实验状态

**BUILD-271**　[123 族检索对照](research/rd2-visibility271.md)共 7,380 行。自然段 256 Token 的单块参考段可见由 29 降至 14。完整报告保留负结果与未改动样本。36 项关联测试通过。接续核查跨块覆盖、适用范围与规划差异。

**BUILD-263**　同六个历史片段在四种粒度复验，22 个可执行上下文有 4 个判断受批次影响，集中于一个数量删减例。默认逐对推理，显式成批实验禁用按单对复用的缓存。两组整章超长缺测。[粒度与批次](research/results/rd2-granularity263.json)

**BUILD-251**　同六族三臂离线运行 18 次，普通润色、普通 GEO、锚点压缩分别 1、2、2 份待复核。正式留用均为零。[生成与耗时](research/results/rd2-model251.json)。完整事实 ID 对齐仍缺。

**BUILD-243**　工作台新增只读候选对照、按版本读取、原文保留、字节边界、局部范围与 WP13 核验。仅在可证实的 Markdown 片段上做研究比较，复杂 HTML 和未闭合围栏弃选。10 项候选测试、1 项 Chromium 联调通过，12 类自编场景另验接口。

**BUILD-233**　WP08 现有文内事实投影新增数量归属、来源版本、字节与依赖。193 篇历史文中 76 篇得到 153 条候选事实，新并列句式自然命中 0。原 87 组调序获影子证明，1,752 组配错全部拦截，正式规则未放宽。46 项通过。[回放](research/results/rd2-graph233.json)

**BUILD-225**　[第二轮正式路径审计](research/rd2-audit225.md)。隔离实库 193 篇中 124 篇仅触发标题修改，20 篇阻断，100 篇零分，4 篇收益缺测，推荐留用 0。24 项关联测试通过。接续优先验证文内证据与可保真改写。

## BUILD-224

[中文数量与主体复核](research/han-counts-build224.md)。36 条历史差异中有 9 条出现数量表达变化。123 族自然文章含 26 处疑似复合词歧义。另对 116 族定向改数字，WP13 阻断 43 例、要求复核 73 例，数量检查阻断 116 例。选择依赖同一模式，不能估算总体召回。

## BUILD-223

[受限句内改写与反例](research/clause-controls-build223.md)。对六份模型改稿和六份刻意改错的对照分别做片段和整段双向推理。六个反例里，片段识别 5 个矛盾，整段识别 3 个，数量错误两者都遗漏。只作诊断。

## BUILD-221 至 222

[章节定位与改稿复核](research/section-review-build222.md)。开发集 5/148 → 127/148，原留出集 15/209 → 189/209，均按完整参考段精确匹配。六族正确段落上 R1 三份变更均阻断，R2 六份均未修改。

## GEO-AUTONOMOUS-RD-001 可复算试验

新增自然集含 123 族，357 条源生问题，冻结 73 族留出。六族分别跑 120 个 BM25 多竞争观测、120 个四方法检索观测和 18 次固定、重检索及目标移除生成。当前严格的字面答案与引文共同命中为零。旧六个冻结可编辑槽位另有 12 次本机调用和 3 处字符串差异，复核见上。54 个自然来源族的双操作四臂对照中，精确换段增加 1 族严格词面覆盖，修复标题和交互均持平。

24 个中文摘录族一共 98 个安全格式候选。严格保留策略选择 24 个原稿，其中 18 个候选导致观测下降。全部口径见 [专项汇总](research/autonomous-rd-checkpoint.md)。

正式收益与本机研究结果分列。实际成本、生产运行和真实平台结算尚缺授权观测。

|范围|已有证据|复现入口|
|---|---|---|
|GEO-EXP-001/002、Phase 13|事实级证据去重、五档预算、合成与真实本机检索、指标和来源审查|[研究索引](research/README.md)|
|GEO-EXEC 与 PLAN|冻结、版本化 Patch、撤权后重新规划、等分保留原稿、失败回执|[架构](ARCHITECTURE.md)|
|GEO-VERIFY 与 BUILD-069/074|真实五问的三加六条原文定位；正式与工作台均保留原稿|隔离测试 `tests/integration/studio_case069_pg.py`；真实输入另行提供|
|GEO-MODEL 历史|留存历史请求 460 条，候选 112 份；实际扣费缺测|[保留与复现范围](research/README.md)|
|BUILD-075|固定文章与证据，BM25、BGE-M3+pgvector、RRF 可回读；另有相同原稿零差对照| `tests/integration/test_retrieval075_pg.py`|
|BUILD-077/085|本机 Qwen 两次回答采用复测及歧义诊断。原始请求与响应留在本机| `scripts/probe_answer077.py`、`scripts/probe_coreference085.py` |
|BUILD-080|六行业 24 族；12 族主比较差值 0.1667，族聚类区间 0.0833–0.2813| `scripts/replay_split080.py` |
|BUILD-081–084|真实执行路径归因、可达分支枚举、万字符长文与共同预算| `tests/integration/test_policy_attribution081_pg.py`、`studio_planning082_pg.py`、`studio_planning084_pg.py` |
|BUILD-086|完整独家匿名案例接入与八类负例| `tests/integration/test_redacted086_pg.py` |

BUILD-087 合成参数表的独立投影逐字复核表头、每行指标条件与原文跨度。默认整稿写入门判定保持 BLOCKED。[合成回执](research/results/table-projection-build087.json)

BUILD-088 按真实工作台接口执行九个合成场景。正例通过独立整稿核验、同分保留原稿，经人工指定第 1 轮后保存 v2。六类输入在计划入口排除。异单位候选由 WP13 拒绝，规划后撤权由执行入口拒绝。实际平台效果缺测。[实库结果](research/results/table-write-build088.json)

BUILD-089 用 Chromium 在隔离 PostgreSQL 上从实际规划进入候选审查。含非 BMP 字符的 v1 原稿逐行区间与 WP13 回执一致，人工另存 v2。随后打开历史，逐行证据仍对应 v1。[浏览器结果](research/results/table-review-build089.json)

BUILD-090 用已授权的完整表注复现执行器。正例生成候选并可逆回退，整稿核验回执为 REVIEW_REQUIRED；主体子串、数值、单位、未授权等 13 种控制均不改变原文。[表注结果](research/results/table-note-build090.json)

BUILD-091 同一表注在默认核验下为 REVIEW_REQUIRED。提供独立原表行对齐和唯一有效授权后，完整候选通过原有整稿核验。13 种控制涵盖缺绑定、错主体、授权失效、原稿摘要、补丁和冻结、条件及数值篡改，均未获得通过结论。复现入口为 `python -m pytest -q tests/unit/test_table_note091.py`。

BUILD-092 隔离 PostgreSQL 执行 16 个合成场景。普通和带年份工况各完成一次表格与表注接受。12 个控制在计划阶段排除，规划后撤权与接受前撤权各挡住一次写入。真实 Chromium 完成 v1 到 v3 两次裁决并回读两次历史。[集成结果](research/results/table-note-flow-build092.json)

BUILD-093 六行业各一个合成文章实例通过多指标表格规划、执行、整稿核验和人工保存。另有不同单位、不同工况、重复属性、缺授权、证据范围不完整和冻结六种控制。独立核验拒绝把缺项填零、调换值或主体、篡改单元格状态。[多指标结果](research/results/parameter-matrix-build093.json)

BUILD-094 隔离 PostgreSQL 核对双时态授权与正文绑定、跨段价格、时间区间、人群、服务否定和表文冲突。真实 GEO-CASE-001 保留原文及 24 个冻结区，第三问、第四问逐条核对三类人群和六项服务的位置与摘要，当前版五轮均保留原文。[脱敏复验](research/results/article-facts-build094.json)

BUILD-095 重跑 62 项合成执行，42 项构成修改候选，其中受约束路由使用模拟响应。通用工作台夹具召回 12 项，独立核验通过 3 项。独立实库另复验完整定义与就近精确引文的人工保存、主体错配、片段、撤权和冻结，共 9 个场景。[分层审计](research/results/operation-audit-build095.json)

BUILD-096 在同一合成文章、查询和授权下，运行 12 类代理与二、三、五步正文探查。全约束 15 路，单独时间、节点和字符约束再执行 12 路。正文探查记录逐态重新分析及固定证据；代理节点为模型决策访问，正文节点为实际候选核验尝试。五步同一案例多个方法达到 0.50，保留 94 字符，未观测实际平台。[预算对照](research/results/document-planning-build096.json)

BUILD-097 比较旧代理、归一化诊断、硬门控、每编辑字符收益、五预算平均和多目标排序。17 个合成案例覆盖原稿、事实篡改、查询泄漏和重复记功；另有 30 个 BM25 切分配对。长稿前移原句在固定宽度切分的 120–2048 Token 五档都有差异，在自然段和结构章节切分下均为零。实验权重保持研究用途，平台、因果和实际业务缺测。[收益审计](research/results/reward-audit-build097.json)

BUILD-098 冻结 120 个不同题材的文章族、1,080 条问题和逐条原文证据。其中 942 条有源证据，18 条含冲突需复核，120 条不可回答。最长 22,543 汉字，六篇超过一万汉字，最大不同文档汉字八元组重合度 0.251。参考标签为合成。[数据清单](research/corpus/manifest-build098.json)

BUILD-099 固定六个未见文章族、54 问、相同展示扰动和竞争材料。G01–G03 各生成六份独立核验通过的候选；G04 保留原稿。真实本机 Qwen 三组各六次，G05、G06 无独立通过，G07 三次通过且保持输入。两类视图各 19,440 条检索记录，主要指标配对数 48，覆盖率差为零。独立人工金标、实际结算和平台效果未测。[全链路统计](research/results/pipeline-build099-summary.json)

已登记的历史合成语料可做复算。未见测试集、跨行业正式外推、独立人工标签与平台因果验证继续等待相应观测。

BUILD-100 精确冻结源码 `e5cfcca` 全量通过 1,241 项，独立工作台通过 6 项，独立解压通过 16 项。正文应用与 BUILD-099 一致，引文集成夹具复验只含书目信息的拒绝、完整授权成功和撤销。数据库迁移从 0026 到空再回到 0026，三线程短时恢复完成 24 次诊断。 独立复算 24 族 1,200 条历史配对观测，256 Token 主比较的覆盖差为 0.1667。八臂模型和检索结果仍限六个合成未见族。[综合验收记录](research/results/system-acceptance-build100.json)

BUILD-101 将查询回声纳入独立 WP13。工作台使用规划任务或保存版本的查询。六族裸问句都从 PASS 转为人工复核，24 条原有对照结论一致。精确摘要、授权时效、冻结与补丁相关回归共 19 项通过。 已有问答和有效授权答句通过专项。无可信查询时沿用独立事实核验。语义问题匹配尚缺独立标注。[查询回声复验](research/results/query-grounding-build101.json)

BUILD-102 在隔离 PostgreSQL 完成多指标表 v2 到同版表注 v3。两个不同指标和工况经人工保存，独立核验回指表格行和对应列。另有八个权限、条件和数据反例，相关回归 28 项通过，含原表注 Chromium 流程。 候选单位、来源、版本、条件和无数据单元格，以及撤权后的规划、运行、接受均受控。[多指标表注实库复验](research/results/matrix-note-build102.json)

BUILD-103 已接入同源同版的 OP_03C。已有问句的纯宣传占位答句可由完整授权原答替换，经独立核验、人工接受后保存 v2。工作台正文路由增至 27 项，41 项关联回归通过。 已复验同作用域、同来源版本、授权撤销、真实原断言保留和自动模式隔离。OP_02B 已复现抽取式摘要候选，独立核验因新增断言及重复断言阻断。摘要尚未接入保存。 [问答实库复验](research/results/faq-repair-build103.json)

BUILD-103 的 OP_02B 在隔离实库从 OP_02A 读取封闭格式要点，独立核验逐句绑定原文和完整工况。人工接受后保存第 2 版。实际正文路由为 28 项。已复验错量值、错单位、删工况、异常上下文和冻结，摘要及联动回归 51 项通过。 通用摘要候选仍受独立重复与证据检查。[摘要实库复验](research/results/extractive-summary-build103.json)

BUILD-104 在隔离实库复验同一标题实体前置与多条等价术语证据。四类方法在五步与共同预算下均达到 0.50 局部覆盖增益，各保留 94 个编辑字符。撤权后原计划返回 409，重新规划可使用仍有效的同义证据。相反术语关系被阻断。35 项关联回归通过。 该对照限一组合成正文和四个术语，代理及实作节点分别解释。[多源规划复验](research/results/term-providers-build104.json)

BUILD-105 冻结了六行业 12 篇常规页和表格页，共 108 问。Qwen 完成 36 次本机响应，2 个候选通过独立核验。两类检索视图共 77,760 条观测。RRF 自然段 256 Token 主比较 G04 对原稿覆盖差为 0.0000，共 96 个配对问。已生成 36 组方法匿名的人工评审材料，独立人工标签待回收。 用独立人工审查、真实平台和业务标签继续区分规则通过与因果效果。[未见组扩展复验](research/results/panel-summary-build105.json)

BUILD-106 复验问答字面有据但答非所问的情形。可信地点问句新增同主体、同事项和明确地点检查。授权答句无地点、答错事项、涉及其他主体或用途不明确时转人工复核。实际工作台保留原稿，第 1 版未增加新版本。49 项关联回归通过。 复验限明确句式。[地点问答复验](research/results/qa-location-build106.json)

BUILD-107 已为 36 个匿名评审组生成固定批次回执模板。校验双审编号、批次、原文区间、重复条目和缺测。只有完整双审才计算一致性。10 项验证通过，合成三例得到选择一致性 2/3、Cohen κ 0.50。实际人工回执仍为零。 标签接收和统计入口锁定匿名批次。[独立评审输入](research/panel-build105-protocol.md)

BUILD-108 复验影子漂移的缺测和恢复边界。交替缺测、末尾缺测和仅四个连续有效配对均不满足恢复条件，五个连续有效配对可形成研究恢复信号。仿真统一按 21 至 60 的检测器编号估计注入期延迟，重新运行四档各 60 次。34 项关联测试通过。 结论适用于隔离影子流和合成注入窗口。[漂移窗口复验](research/results/drift-window-build108.json)

BUILD-109 将影子快照的 DuckDB 与 Parquet 在同一暂存区核对后发布。144 条合成回执复验中断重试、两个并发导出、旧单文件修复和索引损坏拒绝。行负载、索引列及冻结快照摘要均复验，29 项关联测试通过。 复验使用合成影子样本，真实业务入训为零。[影子快照复验](research/results/shadow-export-build109.json)

BUILD-110 验收精确源码 `7148d30`，全量 1,299 项和独立端到端 15 项通过。持续 180.0 秒，3 个工作线程完成 105 个诊断。两次受控断连后队列排空，连接全部归还。入队至完成的 P95 为 423 毫秒。 当前证据来自单机隔离队列。[最新源码回归与负载](research/results/system-regression-build110.json)

BUILD-111 修正影子快照中冲突标识的输入顺序依赖。所有有效冲突版本的文章族和源版本均参与切分检查，冲突版本本身全数排除。720 种排列产出同一快照，保留唯一与冲突无关的样本。10 项关联测试通过。 本次实证来自合成记录。[观测冲突复验](research/results/snapshot-collision-build111.json)

BUILD-112 在隔离 PostgreSQL 复验双审期间撤权和并行选择。签名解析后重新核对精确模型、审批请求和选择版本，撤权或过期审批均被识别。原三次选择与回退可以复现，撤权后两个关联模型失效。19 项关联回归通过。 所有审批复验来自合成双审。[影子审批复验](research/results/research-approval-build112.json)

BUILD-113 对 BUILD-105 两视图 77,760 行复算候选来源及分母，冻结主比较逐项一致。G07 候选视图使用 2 个已核验改稿和 10 个原稿回退，G05/G06 均用原稿回退。新回执明确区分无候选、未执行、未完成及未通过核验，19 项关联测试通过。 候选视图为含原稿回退的分配比较，并行登记候选真实覆盖。[候选与回退清点](research/results/retrieval-provenance-build113.json)

BUILD-114 复算 45 个检索窗口。主比较的 96 个原稿可观测问中，53 个已满覆盖，43 个有提升空间，另有 12 个缺测。G07 的两个已核验改稿覆盖 16 个配对问，其中 7 个可提升，观测差仍为零。实际改稿仅两个文章族，区间留空。20 项关联测试通过。 区间报告至少需要六个合格文章族。按候选是否改稿分组所得差异只用于描述。[覆盖饱和与可辨识区间](research/results/headroom-build114.json)

BUILD-116 复算 43 个问题和 344 个臂内观测。43 条缺失证据均排在前五之外，G01/G02 逐题选择同一修改稿，G03 的标题调整未补足覆盖。[逐题根因审计](research/results/zero-gain-build116.json)

BUILD-117 核对并导入 CMRC 2018、MIRACL 中文和 BEIR SciFact 共 15,255 条真实来源文档记录，另纳入 CNGEO 的 600 条发布题。总计 17,777 条可追溯问题或主张，已验证真实用户日志数为零，文章域名及发表时间缺口保留。[导入及许可](REAL_DATASET_STATUS.md)

BUILD-118 对齐 36 条历史 Qwen 响应与端砚 460 条尝试记录。本机新对照使用 12 个真实来源文章族。Qwen 整篇改写 12 个候选均被独立核验阻断，Qwen 局部选边界与确定性换段各 12 个实际改稿通过。独立人工错误标签待回收。[模型分析](MODEL_FAILURE_ANALYSIS.md)

BUILD-119 · 12 族实测 432 条检索观察、48 次本机生成。RRF/256 覆盖差 +16.7 个百分点，文章族区间包含零，固定来源目标引文 5/12 对 5/12，重新检索为 11/12 对 10/12。 [真实来源实验框架](RESEARCH_EXPERIMENTS.md)

BUILD-120 · 独立预览运行全量验收稳定源码，DR2 在临时库逐表核对旧库 80 张表，隔离迁移回退和 Chromium 六行业合成演示已通过。 [独立工作台预览](docs/real-preview-build120.md)

BUILD-121 · 隔离实库对 12 个中文维基文章族完成 216 次筛查。18 项注册策略在这组窄文章样本均无可执行计划，效果缺测。 [注册策略适用性筛查](STRATEGY_EFFECTS.md)

BUILD-122 · 按发布修订和哈希回读 3,610 条英文匿名真实搜索问题，全部带简答。该批没有正文关联、相关性或查询时间。 [真实搜索日志来源补充](REAL_DATASET_STATUS.md)

BUILD-123 · 回放 108 问、八臂共 864 条。G04 新实库复跑找到 24 个首步候选，完成 48 个状态探查，均未超过原稿；G07 两份通过稿的选稿增益仍为零。 [21 层链路审计](OPTIMIZATION_EFFECTIVENESS.md)

BUILD-124 · 两份历史检索视图的原稿覆盖在 9 问不同。按各自原稿对照后，七臂正式保留视图均零差，G04–G06 无核验改稿估计。统计程序区分零方差、缺测及计划功效。 [文章族统计与配对功效](research/family-statistics-build124.md)

BUILD-125 · 核对 11 个官方 Git HEAD。隔离执行 CNGEO 七个作者度量函数，复验引文度量、整问聚类及零分母缺测。五套本机数据用途校验和 11,102 文章族隔离通过。 [第十五阶段作者复核与语料登记](research/phase15-source-audit.md)

BUILD-126 · 30 个六行业合成族。移动完整证据使 BM25/256 有 25 族改善，重复证据也能取得同样覆盖收益但全部被 WP13 阻断。首轮 30 族正式编辑入口均因实体锚点未通过。 [阳性及反操纵诊断](research/controls-build126.md)

BUILD-127 · 12 个真实来源文章族，在三切分、三检索和五档预算共 2,160 条分配。自然段 RRF/256 两族改善，章节或固定窗口相同预算均持平。 [五档预算联合真实评测](RESEARCH_EXPERIMENTS.md)

BUILD-128 · 优先使用原一级标题与完整结论中逐字共有的实体。30 族实库复跑均能生成正式候选，29 份需跨段复核、1 份阻断，自动选稿仍保留原文。 [结论前置实体锚点修复](research/conclusion-anchor-build128.md)

BUILD-129 · 冻结 12 族、288 次规划分配。单步、静态组合、滚动、Beam、有界分支和小规模穷举对主观察同得两族改善，暂无多轮优势。 [真实正文同预算规划](research/real-state-planning-build129.md)

BUILD-130 · 12 条公开数据编辑血缘实际关联 48 次本机生成。仓库同意守卫排除全部正式训练样本，确定性倾向概率为空。S0–S13 执行暂停观察回放。 [真实来源影子血缘](research/feedback-build130.md)

BUILD-131 · 24 个开发族拟合，冻结 12 族验证，家族无交集。BM25/256 测试族三增九平，三种预测均没有正的 95% 保守下界。观察视图三份换段稿进入 Pareto 前沿。 [14 维收益登记与保守校准](research/gain-calibration-build131.md)

BUILD-132 · 12 族×七组合×两额度×五个顺序臂共 840 个隔离实库分配。672 个实编分配在第一操作前止步，正式策略协同和顺序收益暂不可估。 [七组正式策略组合可执行性](research/factorial-build132.md)

BUILD-133 · DuRetrieval 公开 dev 本机核对 2,000 条百度搜索问题、9,839 条判断、100,001 条段落记录。48 问 BM25 小候选池实测已留回执。 [真实中文搜索与检索判断](research/duretrieval-build133.md)

BUILD-134 · 回读 36 个冻结盲评组和 72 个规则裁决，为双审补充风险误放、误阻断及规则计数。两份独立人审仍待回执。阶段验收逐题公布。 [科研验收与独立审核](research/real-v2-acceptance.md)

BUILD-135 · 从 MDN 中文原稿预先筛选 19 个标题跳级例和 24 个负对照。正式 OP_11A 的 19 个互异改稿均通过独立 WP13 并保存到隔离工作台 v2；各族标题覆盖持平。 [正式标题策略真实正文](research/mdn-strategy-build135.md)

BUILD-136 · 精确源码 6fd1816 全量 1,324 项与独立联调 6 项通过。本机 8792 隔离预览验证六行业 Chromium 版本回读，旧工作台及旧预览可访问。 [已全量回归的隔离预览](docs/real-preview-build136.md)

BUILD-137 · 七套已接入来源及七类用途核对。24 个开发族与冻结 12 测试族无交集。新增中文搜索问题与既有来源在规范化后零命中，跨域、日期和语义近似仍缺可确认观测。 [统一数据与基准登记](research/registry-leakage-build137.md)

BUILD-138 · EPA 公共数据派生 12 组工作台稿，12 份表格与 12 份同版表注均通过独立 WP13。6 个独立来源族的 96 次本机回答全部以原段落正确引用，表和表注未见引用增益。 [公开真实参数、工作台与引用对照](research/epa-comparison-build138.md)

## GEO-COMPETITION-001

BUILD-139 · 4 个开发族，3/5/10/20 篇真实竞争摘录，A/B/C 及删除协议，92 次 Qwen 本机回答。各规模的有效目标字面引用持平。 [多来源竞争协议](research/results/competition-build139.json)

BUILD-140 · 100 个自然摘录族、300 条人工阅读问题，开发和留出各 1000 竞争摘录。另有 100 个完整 MDN 族和十类独立编写题。 [冻结自然语料和挑战题](research/results/competition-corpus-build140.json)

BUILD-141 · 完整文章正式队列 4 族，1 个自动选中的 OP_11A 保存 v2。局部换段对照保留已验证的原稿回退与候选效果。 [单策略及正式自动优化](research/results/competition-single-build141.json)

BUILD-142 · 原始输出做逐条字面来源和答案锚点重评分，按族比较，保留失败库及独立语义缺测。 [引文与信息采用独立重放](research/results/competition-metrics-build142.json)

BUILD-143 · 七组正式操作对已核查。14 个留出摘录族的九种同预算选法中，随机与主要搜索均为 2 增 12 平。 [依赖图与九类规划对照](research/results/competition-planning-build143.json)

BUILD-144 · 9/5/14 族互斥。影子选择最多实观 1 增 13 平，18 策略沙盒扫描。 [冻结影子收益回放](research/results/competition-shadow-build144.json)

BUILD-145 · 整理六模块、18 条策略、62 个操作、失败与复现索引。全文 A/B 有效字面引用持平，32 次本机回答有 30 次可解析。校正消融锚点从 3/4 到 0/4。 [多来源竞争综合验收](research/competition-acceptance-build145.md)

BUILD-145 补充实库核对。对 70 个冻结完整 MDN 留出族运行指定标题策略与正式自动推荐，均为 1 个安全保存 v2、69 个无触发。引用对照仍以原先运行的 4 个独立全文族为分母。[正式适用性统计](research/results/competition-full-applicability-build145.json)

BUILD-146 · 70×18 逐项审计。A5 无人工策略筛选，正式局部候选器只出现 OP_11A，模型语义编辑为零。 [正式路径及缺口](research/core-optimization-audit-build146.md)

## GEO-CORE-OPTIMIZATION-001

BUILD-147 · 12 类规则线索，70 族观察到六类和 171 个位置，冻结特征保留。 [文章智能诊断](research/results/core-diagnostics-build147.json)

BUILD-148 · 四类机会独立分流，隔离实库验证缺费用和安全标题可以同时进入各自路径。 [作用域化编辑机会](research/results/core-opportunities-build148.json)

BUILD-149 · A/C 使用已治理正式路线。B 由真实本机模型产出局部正文，经 WP12 补丁和独立 WP13。 [三种优化模式和隔离局部模型改写](research/core-optimization-acceptance-build154.md)

BUILD-150 · 12 摘录、12 完整族，三条研究策略发生真实生成，两条缺实际执行。 [五条策略原文状态回放](research/results/core-five-strategies-build150.json)

BUILD-151 · 14 组构造样本执行局部守卫与 WP13；8 个构造危险全阻断，5 个待审。 [独立语义事实守卫](research/results/core-semantic-guard-build151.json)

BUILD-152 · 12 个新鲜摘录族开始 A–F 实测，原稿、普通模型、普通 GEO、单步正式、局部研究候选和多轮正式分臂。 [自然文章端到端对照](research/results/core-natural-build152.json)

BUILD-153 · 12 个新完整自然文档和另列负收益摘录，生成 HTML、Markdown 与完整本机案卷。 [全文报告和真实候选案例](research/results/core-full-dossier-build153.json)

BUILD-154 · 8 个影子拟合族、16 个留出族，五基线实跑。复杂规划优势无可识别证据。 [影子决策与收益可识别性](research/results/core-shadow-build154.json)

BUILD-155 · 公开入口通过精确摘要和默认拒绝测试，历史研究分支独立保留。 [同步规范](docs/github-sync.md)

GEO-AUTONOMOUS-RD-001 · 已回读公开研究快照，复核旧语义失败、21 类可溯源诊断、原文约束的开放生成和独立中文 NLI。真实语义正式留用仍为 0。 [诊断](research/results/autonomous-diagnosis-build167.json) · [安全实测](research/results/autonomous-safety-benchmark-build181.json)
