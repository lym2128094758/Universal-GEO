# 策略与原子操作状态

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

[中文数量与主体复核](research/han-counts-build224.md)。保真改写检查中文数量和明确主体的对应关系。疑似复合名词另列复核标记。保留顺序保护与独立事实核验。新增研究与核验能力没有改变注册和正式留用计数。

## BUILD-223

[受限句内改写与反例](research/clause-controls-build223.md)。STR_CORE_0003 增加研究用句内约束和整稿复查。通用保真核验增加中文数字与量词变化检查，六次生成均未正式保存。策略和原子操作注册数不变。

## BUILD-221 至 222

[章节定位与改稿复核](research/section-review-build222.md)。STR_CORE_0003 的研究改写路径增加明示章节约束。保真改写增加因果前件遗漏风险检查，空白或单纯加粗变化不能成为语义改稿。注册数和正式留用数均未增加。

## BUILD-168 路由复核

逐项审查 18 策略和 62 操作，42 有正文编辑执行器路径，28 有工作台正文路径，23 可进入自动候选且覆盖 10 条策略。原 70 篇正式记录中仅 OP_11A 一族保存。候选资格、事实通过、实际保存和测得收益分别计量。详见 [逐项矩阵](research/results/autonomous-operation-matrix-build168.csv)。

|登记口径|当前工程证据|
|---|---|
|18 条策略|注册完整。继续沿用冻结策略定义、版本及审批路由。|
|62 项原子操作|注册和路由完整。28 项在本机工作台正文规划或重规划实际触达；逐项记录适用条件、核验、回退和证据。|
|关键前置与核验|OP_13A 留存只读绑定，OP_13D 对量化候选做全文冲突复核。|
|授权补充|OP_13B 补量化原句，OP_13C 依完整来源、独家、人工脱敏标记及同一主体补匿名案例。|
|参数表|OP_04A 在人工指定和单策略实验中触达，OP_13A 绑定后仅允许工作台对一个同源同版段落生成同指标同单位的 GFM 表格。独立整稿验证逐行来源，人工接受后保存新版本。单指标审核可逐行回看原稿。BUILD-093 增加同一授权段落的多指标表格并逐格核验，工作台通过六行业复验。[多指标结果](research/results/parameter-matrix-build093.json)|
|表注|OP_04C 的执行器核对确切行、数值、单位、工况全文和来源。需要前置 OP_04A。BUILD-092 已通过实库和 Chromium，现行文章必须对应已裁决 OP_04A 生成版本，表注再经独立整稿核验和人工保存。[表注接线结果](research/results/table-note-flow-build092.json)|
|事实诊断|BUILD-094 核对跨段关系和来源，作为只读复核依据。18 条策略及 26 项正文触达口径沿用。|
|定义与引用|OP_05A 可按授权的完整定义原句进行确定性候选编辑。OP_08B 仅使用逐字支持当前句子的完整来源记录。两者均经隔离实库保存 v2。|
|多轮编排|BUILD-096 验证 OP_09A 后接四个不同位置的 OP_15E，独立核验与固定观测贯穿五轮。两类操作仍按原 ID 计入 26 项。|
|收益门控|BUILD-097 区分六类收益，要求候选观测范围及完整度一致。策略和工作台召回仍沿用原口径。|
|冻结基准|BUILD-098 已给策略对照准备 120 个六行业文章族，工作台触达仍为 26 项，策略效果及因果收益另行观测。|
|全链路对照|BUILD-099 已按同文、同查询和同竞争材料验证八组。实际正文触达仍为 26 项，六个样本的推荐稿均保留原文。|
|系统验收|BUILD-100 复验 26 项正文路由的登记、实验和权限分层，保留 18 条策略、62 项原子操作的原有统计口径。[综合验收记录](research/results/system-acceptance-build100.json)|
|查询核验|BUILD-101 将可信查询交给独立核验。裸问句需人工复核。已有和有据问答保留原裁决，正式策略与 26 项路由口径沿用。[查询回声复验](research/results/query-grounding-build101.json)|
|多指标表注|BUILD-102 扩展现有 OP_04A→OP_04C，在同版同源表格中定位唯一工况列并保存第 3 版。[多指标表注实库复验](research/results/matrix-note-build102.json)|
|已有问答修订|OP_03C 已在限定人工入口保存 v2。完整问答证据与单独的原答授权同源同版。[问答实库复验](research/results/faq-repair-build103.json)|
|参数摘要|OP_02B 在限定人工入口对同一主体的完整工况句逐字摘录。OP_02A 与 WP13 分别给出原文坐标。[摘要实库复验](research/results/extractive-summary-build103.json)|
|替代证据|OP_15E 仍须同版标题实体和可定位术语关系。逐字一致的多份有效来源可选一份绑定，替代来源另行登记。[多源规划复验](research/results/term-providers-build104.json)|
|扩大实验|BUILD-105 追加六行业各一篇常规页和表格页，28 项正文路由的冻结覆盖口径继续沿用。[未见组扩展复验](research/results/panel-summary-build105.json)|
|地点问答|OP_03C 仍走独立核验。完整授权还须匹配已知地点问句的主体、事项与地点。[地点问答复验](research/results/qa-location-build106.json)|
|人工评审|BUILD-107 已接入方法匿名的双审回执校验和一致性，生产资格仍取决于实际独立人工结果。[独立评审输入](research/panel-build105-protocol.md)|
|影子漂移|BUILD-108 对五个连续有效配对执行恢复判断。真实晋级仍需要批准。[漂移窗口复验](research/results/drift-window-build108.json)|
|影子快照|BUILD-109 双格式导出已核对，中断重试及旧文件修复保持已有授权与血缘。[影子快照复验](research/results/shadow-export-build109.json)|
|系统稳定性|BUILD-110 已独立回归策略、工作台和 PostgreSQL 诊断队列。[最新源码回归与负载](research/results/system-regression-build110.json)|
|影子样本切分|BUILD-111 复验冲突观测和其关联证据的训练验证边界。[观测冲突复验](research/results/snapshot-collision-build111.json)|
|影子审批|BUILD-112 同一写入事务重新检查模型资格与选择修订，独立授权来自合成回执。[影子审批复验](research/results/research-approval-build112.json)|
|检索候选血缘|工作台决策后，实验回执区分真实候选、原稿回退及执行缺测。[候选与回退清点](research/results/retrieval-provenance-build113.json)|
|检索收益区间|BUILD-114 分别报告原稿满覆盖、缺测与实际改稿可估范围。[覆盖饱和与可辨识区间](research/results/headroom-build114.json)|
|已知工程缺口|OP_10A 的候选涉及原命题遗漏，保持人工复核。复杂表格、跨段或跨指标表格仍待实证。|
|正式生命周期|S0–S13 的变化有审核流程；合成影子与生产样本资格分开。|

[62 项工程矩阵](research/results/operations-build095.csv) · [策略及执行器目录](src/geo/build_strategy/) · [核心工作队列](CORE_DEVELOPMENT_QUEUE.md)

“实际正文触达”统计进入规划或执行路径的操作。独立安全核验、人工接受、真实平台收益和正式启用单独取证。

BUILD-116 分析 OP_01B 与 OP_11A 的实际修改，未补足主比较中缺失的证据。[逐题根因审计](research/results/zero-gain-build116.json)

真实来源实验层已接入带证据区间和相关性标签的文档池，策略效果仍需独立验证。[导入及许可](REAL_DATASET_STATUS.md)

既有正文路由仍为 28 项。局部换段是在实验程序中独立执行，效果按检索与回答协议验证。[模型分析](MODEL_FAILURE_ANALYSIS.md)

BUILD-138 的 STR_CORE_0004（OP_04A/OP_04C）新增精确公开参数授权投影，12 组公开真实来源事实派生稿分别生成和接受 v2/v3。现有独家事实保持独立授权。正文实际路由仍为 28 项。[实库及生成](research/epa-comparison-build138.md)

BUILD-141 正式自动推荐在 4 个留出完整 MDN 族中触发并保存 1 个 OP_11A，3 个原稿保留。完整全文 A/B 的有效字面引文持平。8 个留出摘录族的实验换段各 1 增、7 平，正式策略与实验换段的计数单列。

[18 条策略效果矩阵](research/results/competition-strategy-matrix-build145.csv) · [62 项操作逐条矩阵](research/results/competition-operation-matrix-build145.csv) · [专项实验](research/competition-study.md)

BUILD-145 补充实库核对。对 70 个冻结完整 MDN 留出族运行指定标题策略与正式自动推荐，均为 1 个安全保存 v2、69 个无触发。引用对照仍以原先运行的 4 个独立全文族为分母。[正式适用性统计](research/results/competition-full-applicability-build145.json)

BUILD-146 · 70×18 逐项审计。A5 无人工策略筛选，正式局部候选器只出现 OP_11A，模型语义编辑为零。 [正式路径及缺口](research/core-optimization-audit-build146.md)

GEO-CORE-OPTIMIZATION-001 · 10 条策略有可能进入既有自动模式，共 23 项候选正文路由。原 70 族中实证只有 OP_11A。真实本机语义仅在研究槽检验，生产策略未新增计数。 [五条研究策略结果](research/results/core-five-strategies-build150.json)

BUILD-155 · 本阶段审查研究发行，策略与事实授权证据仍按既有作用域记录。 [同步规范](docs/github-sync.md)

GEO-AUTONOMOUS-RD-001 · 已回读公开研究快照，复核旧语义失败、21 类可溯源诊断、原文约束的开放生成和独立中文 NLI。真实语义正式留用仍为 0。 [诊断](research/results/autonomous-diagnosis-build167.json) · [安全实测](research/results/autonomous-safety-benchmark-build181.json)
