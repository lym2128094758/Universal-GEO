# 研发进度

**BUILD-371**　12 族配对、每臂五份同行业竞争片段的 BM25、BGE-M3/pgvector、RRF 及词项重排完成 480 个预算观测。另设三竞争来源的生成实验，按真实提示去重，逐字归引与回答采用单列，缺人工金标不赋正确率。

**BUILD-361**　180 族单文 BM25 自然段 256 预算下，目标句可见 140→165，完整段 118→38。移除问句仅 146，保留整段版 158、完整段 132。换用第二问时整段版 122→90（165 族）。只支持同查询可见性结论。

**BUILD-351**　20 类合成关系共 520 对，独立性按模板解释。危险侧 WP13 通过 26 份，均为有顺序约束的调序。双向蕴含误判 247 份。分层核验阻断 263 份、复核 257 份，安全侧全部转审。尚无自动语义放行依据。

**BUILD-337**　12 族 × 4 臂 × 2 个本机模型分派 96 次。32 次无可用段，64 次推理中 43 次契约失败、16 次截断、1 次未改、3 次保护项变化、1 次待审。保留失败分母，正式采纳为零。

**BUILD-327**　180 个新文章族中，旧入口 177 族只提出标题操作。隔离执行器在 141 族提出 258 稿，其中 97 族有多稿。133 份问答通过 WP13 且答句逐字回指原文，是否回答正确、限定完整仍待复核。自动留用 0。

**BUILD-317**　新取 246 个许可明确的修订快照，经历史身份、结构、五字重合与可定位问题筛选，保留六行业 180 个新文章族、345 个正文模板问题。沿用 WP08 句与事实，按章节和冻结区绑定 UTF-8 位置。词面关联只作为候选证据，不确认事实。14 项测试通过。

**BUILD-309**　[论文和开源实现核对](research/rd3-literature309.md)。复跑 CNGEO 七个已审查的指标函数，三组构造检查通过。建立本机对照提示、限定来源和闭合字段解析，拒绝无来源引文及跨段替换。适配实验不等同于论文原结果。

**BUILD-301**　第三轮从 d0014a9 接续。按摘要复核旧 193 篇记录，69 篇无动作，20 篇章节阻断，100 篇零收益，4 篇缺测。05C 等动作扫描到段落但未获绑定事实，只有 OP_11A 产出正式候选。66 次本机生成回执与 414 个换段已重计，不能当作新增样本。见 research/results/rd3-audit301.json。

**BUILD-300**　[本机抽取复验](research/results/rd2-answers300.json)在 15 个单块下降族上，材料逐字归属均为 15/15，指定首句命中原稿 10、多轮 8。自编 13 个危险例中 6 个被 NLI 误判为双向蕴含，4 种显式关系新增影子提示，不授权保存。已查看样本转为开发回归。BUILD-297 修复版独立解包全量 1,449 项通过，新增关系检查 12 项通过。仍缺自然盲标、正式改稿收益、真实平台与业务证据。

**BUILD-297**　独立解包首轮 1,442 通过、1 失败。定位到复现脚本依赖 Git，已修复并通过 4 项针对性检查。无历史时保留运行源码摘要，提交信息标缺失。见 research/rd2-reproduction.md。完整包复验另记本机验收。

**BUILD-293**　两套本地模型分别实跑 18 次。首模型改用逐对核验后结论不变。第二模型原协议 18 次均格式拒收，另存单一 JSON 外框剥离对照，2 份需复核，0 自动留用。实机 Chromium 已检查 12 个自编场景及陈旧版本拒绝，局部候选只读。工作台 JS 保留于本机包。

**BUILD-287**　按族哈希分开 61 份先验和 62 份回放，证据覆盖分别损失 8 份和 3 份。行业先验高度收缩，不能据此排行业名次。核对 14 态、21 条边与 196 对转移。离线模拟和顺序敏感性检查未修改正式权重，拒绝对确定性分派作因果估计。

**BUILD-279**　123 族在自然段 256 Token 下，按原文位置合并已装填块后，完整可见由 29 降至 18。原先 15 次单块损失中只有 4 次能靠合并找回。八种规划方法使用同一两步预算及词面对齐预测，七种主动方法均只选 2 份换段，净改善为零。87 族同位置四臂的换段贡献均值为 −0.115，标题及交互均为零。开发回放，不作平台推断。

**BUILD-271**　[123 族检索对照](research/rd2-visibility271.md)共 7,380 行。自然段 256 Token 的单块参考段可见由 29 降至 14。完整报告保留负结果与未改动样本。36 项关联测试通过。接续核查跨块覆盖、适用范围与规划差异。

**BUILD-263**　同六个历史片段在四种粒度复验，22 个可执行上下文有 4 个判断受批次影响，集中于一个数量删减例。默认逐对推理，显式成批实验禁用按单对复用的缓存。两组整章超长缺测。[粒度与批次](research/results/rd2-granularity263.json)

**BUILD-251**　同六族三臂离线运行 18 次，普通润色、普通 GEO、锚点压缩分别 1、2、2 份待复核。正式留用均为零。[生成与耗时](research/results/rd2-model251.json)。完整事实 ID 对齐仍缺。

**BUILD-243**　工作台新增只读候选对照、按版本读取、原文保留、字节边界、局部范围与 WP13 核验。仅在可证实的 Markdown 片段上做研究比较，复杂 HTML 和未闭合围栏弃选。10 项候选测试、1 项 Chromium 联调通过，12 类自编场景另验接口。

**BUILD-233**　WP08 现有文内事实投影新增数量归属、来源版本、字节与依赖。193 篇历史文中 76 篇得到 153 条候选事实，新并列句式自然命中 0。原 87 组调序获影子证明，1,752 组配错全部拦截，正式规则未放宽。46 项通过。[回放](research/results/rd2-graph233.json)

**BUILD-225**　[第二轮正式路径审计](research/rd2-audit225.md)。隔离实库 193 篇中 124 篇仅触发标题修改，20 篇阻断，100 篇零分，4 篇收益缺测，推荐留用 0。24 项关联测试通过。接续优先验证文内证据与可保真改写。

## BUILD-224

[中文数量与主体复核](research/han-counts-build224.md)。BUILD-223 精确源码 9b97caf 全量 1,396 项通过。新增 20 项测试后，BUILD-224 相关回归共 88 项通过。复算 116 个数量干预和 1,848 组简单并列句。

## BUILD-223

[受限句内改写与反例](research/clause-controls-build223.md)。23 项新增测试，68 项相关测试通过。离线模型生成 6 次，片段和整段方向对照共 12 组。原始回执留本机。

## BUILD-221 至 222

[章节定位与改稿复核](research/section-review-build222.md)。在工作台规划和执行前校验章节、查询和冻结范围。已复核 3 份历史稿、714 次选段及 12 份新模型回执。19 项新增回归包含工作台接口，合计 45 项关联测试通过。

## GEO-AUTONOMOUS-RD-001 源码与实验检查点

BUILD-155 至 BUILD-220 的专项按证据逐项登记。已测的晚序号工作包包括 BUILD-214 和 BUILD-218，尚未完成的前序工作包继续显示缺测。专项证据由 [研发检查点](research/autonomous-rd-checkpoint.md) 统一入口，细分状态以本机专项队列为准。

已补齐 123 份固定自然来源、六主题竞争、两步正文同预算对照、六题材本机候选复核与影子时点回放。正式保留真实语义稿为零。下一阶段需要优先处理事实误拒和同一自然任务上不同安全操作的比较。

当前本机部署 BUILD-086，研发进度至 BUILD-154。指定私有仓库已完成首次同步。局部任务、待验收项目与历史日志分别在 [核心队列](CORE_DEVELOPMENT_QUEUE.md)、[执行状态](ACTIVE_WORK_PACKAGE.md) 和 [历史进度](SYSTEM_BUILD_PROGRESS.md)。

|阶段|已完成内容|主要证据|
|---|---|---|
|WP01–WP13|框架、数据库、对象保留、知识、模型接口、特征、策略、决策、计划、生成、独立核验|[工程手册](docs/wp-engineering-guide.md)|
|BUILD-001–064|离线工作台、独立复算、浏览器、草稿、历史回放及单页 OCR|[历史进度](SYSTEM_BUILD_PROGRESS.md)|
|BUILD-065–070|精确回归、冻结架构矩阵、版本化局部收益、62 项审计、真实五问、实际两步规划|[架构和证据](ARCHITECTURE.md)|
|BUILD-071–077|Qwen 对照、受权实验、影子资格、真实原稿联验、固定检索、独家量化与生成采用|[实验状态](EXPERIMENT_STATUS.md)|
|BUILD-078–083|跨段数值单位冲突、评价 v2、文章族统计、策略归因与长文竞争|[复现索引](research/README.md)|
|BUILD-084–086|共同时间预算、真实负收益前置、先行词分歧、完整脱敏案例|[总设计师报告](MASTER_REPORT.md)|
|BUILD-087|严格校验表格逐行来源；单位、条件和主体反例拒绝；整稿写入门仍阻断|[表格投影回执](research/results/table-projection-build087.json)|
|BUILD-088|单段同源同版参数表通过独立整稿核验，实库人工保存 v2，保留自动推荐限制与撤权保护|[实库结果](research/results/table-write-build088.json)|
|BUILD-089|候选审核呈现逐行原文，真实浏览器验证版本、码点位置与历史回读|[浏览器结果](research/results/table-review-build089.json)|
|BUILD-090|表注执行器拦截主体子串和错误数值等 13 种输入，正例待整稿人工复核|[表注结果](research/results/table-note-build090.json)|
|BUILD-091|独立核验按确切原表行和有效授权对齐表注，证明源区间并保留整稿门|[实测](EXPERIMENT_STATUS.md)|
|BUILD-092|两次人工裁决在实库保存 v2、v3，验证撤权、时效、同名、改序与浏览器历史|[集成结果](research/results/table-note-flow-build092.json)|
|BUILD-093|六行业工作台多指标表格，独立逐格核查与人工接纳，保留缺项|[多指标结果](research/results/parameter-matrix-build093.json)|
|BUILD-094|在保存版本对齐跨段事实、授权和源区间，复验真实五问|[脱敏复验](research/results/article-facts-build094.json)|
|BUILD-095|逐条审计 62 项，授权定义与就近引用实际接受，正文触达 26 项|[操作审计](research/results/operation-audit-build095.json)|
|BUILD-096|真实正文三至五步、配对时间与节点和累计编辑成本，复核撤权与回退|[预算对照](research/results/document-planning-build096.json)|
|BUILD-097|六类收益登记、观测掩码、六种评分对照及三切分五预算消融|[收益审计](research/results/reward-audit-build097.json)|
|BUILD-098|120 篇六行业合成文章、1,080 问、九种意图，按族与模板冻结|[数据清单](research/corpus/manifest-build098.json)|
|BUILD-099|八组真实工作台及本机模型对照，三检索三切分五预算，区分候选与保留稿|[全链路统计](research/results/pipeline-build099-summary.json)|
|GEO-GITHUB-001|仓库入口、历史清查、版本脱敏和可重复同步|[同步规范](docs/github-sync.md)|

每个独立任务以真实能力、运行证据和缺测范围更新此表、总报告、实验和操作矩阵。更新时间和提交可由 Git 核对。

BUILD-100 完成综合离线验收。BUILD-100 精确冻结源码 `e5cfcca` 全量通过 1,241 项，独立工作台通过 6 项，独立解压通过 16 项。正文应用与 BUILD-099 一致，引文集成夹具复验只含书目信息的拒绝、完整授权成功和撤销。数据库迁移从 0026 到空再回到 0026，三线程短时恢复完成 24 次诊断。 [综合验收记录](research/results/system-acceptance-build100.json)

BUILD-101 将查询回声纳入独立 WP13。工作台使用规划任务或保存版本的查询。六族裸问句都从 PASS 转为人工复核，24 条原有对照结论一致。精确摘要、授权时效、冻结与补丁相关回归共 19 项通过。 [查询回声复验](research/results/query-grounding-build101.json)

BUILD-102 在隔离 PostgreSQL 完成多指标表 v2 到同版表注 v3。两个不同指标和工况经人工保存，独立核验回指表格行和对应列。另有八个权限、条件和数据反例，相关回归 28 项通过，含原表注 Chromium 流程。 [多指标表注实库复验](research/results/matrix-note-build102.json)

BUILD-103 已接入同源同版的 OP_03C。已有问句的纯宣传占位答句可由完整授权原答替换，经独立核验、人工接受后保存 v2。工作台正文路由增至 27 项，41 项关联回归通过。OP_02B 已复现抽取式摘要候选，独立核验因新增断言及重复断言阻断。摘要尚未接入保存。 [问答实库复验](research/results/faq-repair-build103.json)

BUILD-103 的 OP_02B 在隔离实库从 OP_02A 读取封闭格式要点，独立核验逐句绑定原文和完整工况。人工接受后保存第 2 版。实际正文路由为 28 项。已复验错量值、错单位、删工况、异常上下文和冻结，摘要及联动回归 51 项通过。 [摘要实库复验](research/results/extractive-summary-build103.json)

BUILD-104 在隔离实库复验同一标题实体前置与多条等价术语证据。四类方法在五步与共同预算下均达到 0.50 局部覆盖增益，各保留 94 个编辑字符。撤权后原计划返回 409，重新规划可使用仍有效的同义证据。相反术语关系被阻断。35 项关联回归通过。 [多源规划复验](research/results/term-providers-build104.json)

BUILD-105 冻结了六行业 12 篇常规页和表格页，共 108 问。Qwen 完成 36 次本机响应，2 个候选通过独立核验。两类检索视图共 77,760 条观测。RRF 自然段 256 Token 主比较 G04 对原稿覆盖差为 0.0000，共 96 个配对问。已生成 36 组方法匿名的人工评审材料，独立人工标签待回收。 [未见组扩展复验](research/results/panel-summary-build105.json)

BUILD-106 复验问答字面有据但答非所问的情形。可信地点问句新增同主体、同事项和明确地点检查。授权答句无地点、答错事项、涉及其他主体或用途不明确时转人工复核。实际工作台保留原稿，第 1 版未增加新版本。49 项关联回归通过。 [地点问答复验](research/results/qa-location-build106.json)

BUILD-107 已为 36 个匿名评审组生成固定批次回执模板。校验双审编号、批次、原文区间、重复条目和缺测。只有完整双审才计算一致性。10 项验证通过，合成三例得到选择一致性 2/3、Cohen κ 0.50。实际人工回执仍为零。 [独立评审输入](research/panel-build105-protocol.md)

BUILD-108 复验影子漂移的缺测和恢复边界。交替缺测、末尾缺测和仅四个连续有效配对均不满足恢复条件，五个连续有效配对可形成研究恢复信号。仿真统一按 21 至 60 的检测器编号估计注入期延迟，重新运行四档各 60 次。34 项关联测试通过。 [漂移窗口复验](research/results/drift-window-build108.json)

BUILD-109 将影子快照的 DuckDB 与 Parquet 在同一暂存区核对后发布。144 条合成回执复验中断重试、两个并发导出、旧单文件修复和索引损坏拒绝。行负载、索引列及冻结快照摘要均复验，29 项关联测试通过。 [影子快照复验](research/results/shadow-export-build109.json)

BUILD-110 验收精确源码 `7148d30`，全量 1,299 项和独立端到端 15 项通过。持续 180.0 秒，3 个工作线程完成 105 个诊断。两次受控断连后队列排空，连接全部归还。入队至完成的 P95 为 423 毫秒。 [最新源码回归与负载](research/results/system-regression-build110.json)

BUILD-111 修正影子快照中冲突标识的输入顺序依赖。所有有效冲突版本的文章族和源版本均参与切分检查，冲突版本本身全数排除。720 种排列产出同一快照，保留唯一与冲突无关的样本。10 项关联测试通过。 [观测冲突复验](research/results/snapshot-collision-build111.json)

BUILD-112 在隔离 PostgreSQL 复验双审期间撤权和并行选择。签名解析后重新核对精确模型、审批请求和选择版本，撤权或过期审批均被识别。原三次选择与回退可以复现，撤权后两个关联模型失效。19 项关联回归通过。 [影子审批复验](research/results/research-approval-build112.json)

BUILD-113 对 BUILD-105 两视图 77,760 行复算候选来源及分母，冻结主比较逐项一致。G07 候选视图使用 2 个已核验改稿和 10 个原稿回退，G05/G06 均用原稿回退。新回执明确区分无候选、未执行、未完成及未通过核验，19 项关联测试通过。 [候选与回退清点](research/results/retrieval-provenance-build113.json)

BUILD-114 复算 45 个检索窗口。主比较的 96 个原稿可观测问中，53 个已满覆盖，43 个有提升空间，另有 12 个缺测。G07 的两个已核验改稿覆盖 16 个配对问，其中 7 个可提升，观测差仍为零。实际改稿仅两个文章族，区间留空。20 项关联测试通过。 [覆盖饱和与可辨识区间](research/results/headroom-build114.json)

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

BUILD-155 · 本机正式历史继续保存，公开研究快照以逐文件白名单投影。 [同步规范](docs/github-sync.md)

GEO-AUTONOMOUS-RD-001 · 已回读公开研究快照，复核旧语义失败、21 类可溯源诊断、原文约束的开放生成和独立中文 NLI。真实语义正式留用仍为 0。 [诊断](research/results/autonomous-diagnosis-build167.json) · [安全实测](research/results/autonomous-safety-benchmark-build181.json)
