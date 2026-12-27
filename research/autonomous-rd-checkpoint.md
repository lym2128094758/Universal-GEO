# GEO-AUTONOMOUS-RD-001 研发与证据检查点

本轮按 BUILD-155 至 220 的专项队列执行。专项队列逐项记录状态。跨序号完成实验意味着交付了对应证据，具体工作包以验收记录为准。

|研究问题|本机观察|适用范围|
|---|---|---|
|旧语义候选在哪停止|11 次调用中 8 个改稿可重建，首停分别为 WP13 6、局部事实保护 1、独立确认 1。普通改稿 12/12 被拦。|历史回放的 gate 一致，独立人工等价评估仍缺。|
|扩大自然文章诊断|旧 70 族有 57 族发现带位置线索，新 30 族有 17 族。工作台有独立的布局读取入口。|词面、结构和授权预检，尚缺自然文体和查询证据盲审。|
|策略是否可自主执行|18 条策略、62 个操作登记。42 个有正文编辑执行器路径，28 个有 Studio 正文路径，23 个归属 10 策略的自动候选资格路径。|以既有 70 篇完整自然文档计只有 OP_11A 有 1 个正式保存实证。|
|新自然来源能否生成真实候选|六个留出来源族发起 12 次本地生成，3 处字符串变化，含一次简繁字形替换。旧分派偏离参考段，[后续复核](section-review-build222.md)。|六主题各一个冻结合法槽位。没有盲评、保存或平台结果。|
|是否能用不同安全编辑构造配对|54 个有独立 WP13 通过的四臂自然族。原标题及标题修复各 20 族证据可见，换段及两操作组合各 21 族可见。每项相对原稿的提升来自同 1 族，未见交互。|自然全文投影，选择两个合法编辑的可行子集。修复标题与换段都是保真结构操作，独立质量和平台仍缺。|
|本地独立核验是否充分|520 组开发模板、48 组独立编写的对照模板。挑战集中 48 个危险例和 48 个预期等价例均被拦，独立 NLI 自身把 10 个危险例判为双向蕴含。|模型可补充排查，所有新自由改稿仍需要独立复核。|
|候选能否改进证据|24 个自然摘录族有 98 次通过 WP13 的布局候选。共同检索测量 80 次持平、18 次下降，分层保留器 24 族均保留原稿。|同布置和词面证据口径。无平台、业务或因果增益样本。|
|多轮规划是否带来增益|24 个摘录族重放 394 个状态，7 个族有异质观测。贪心、CP-SAT、滚动二步、束搜索和穷举最后结果均为 23 平、1 降。|两步、同种布局操作、共同计分。可观察效用有差异，事后最好的改稿仍无超过原稿。|
|真实来源竞争与检索|123 个自然全篇投影，357 个源生问题，冻结 50 开发族与 73 留出族。六主题各一族多规模 BM25 120 个观测，另有 BGE-M3、RRF 和词面重排 120 个观测。固定、重检索及保持编号的目标移除三协议共 18 次 Qwen 调用。|Qwen 有 15 次结构化解析，严格答案片段且同源引文三协议都为 0。问题由章节模板生成，且严格片段无法识别等价意译。|
|策略反馈和治理|按时点冻结反馈 8 个开发槽、7 个有效校准族、16 个留出族推荐修改为 0。24 族随机化影子仅 1 次选改稿且实得 0。10 种漂移情景各模拟 40 次。从 6 个观察到下降的来源族提炼了一张待验研究卡。|历史决策没有随机倾向，真实业务训练为 0，影子研究卡无正式登记写入。|
|三步、五步实际正文转移|54 族重解析并双重检查，全部到达三步，52 族到达五步。三步较原稿 1 增 53 平。五步预算的实际结果 2 增、51 平、1 降。|固定顺序尝试及重解析，来源为四臂可行子集。无三步五步不同算法对照，结果不支持多轮一律优越。|
|两种离线生成与盲序质量对照|Qwen3 8B 与 Qwen2.5 1.5B 各 18 次，共同严格引用指标均 0。三份改稿的左右互换和同一输入对照共 9 次判断，5 次可解析，无稳定候选偏好。|同供应方的不同模型、相同上下文和评分，不能分离代际和参数规模。人工盲评尚缺。|
|从完整文章到本地交接|六主题共 12 个公开来源全篇文本对照均产生 WP13 通过的格式候选，自动留用为 0。独立检查回读 123 个来源、357 个分派、120 个上下文分派、18 个回答回执及 12 个补丁。|核对版本、计数、别名和字面证据。跨库语义重复和人类盲审仍缺。|

## 结果与复现

- [历史候选首停](results/autonomous-failure-build159.json) · [诊断](results/autonomous-diagnosis-build167.json) · [62 项操作](results/autonomous-operation-matrix-build168.csv)
- [六主题合法槽位语义重放](results/autonomous-natural-semantic-build176.json) · [NLI 小样](results/autonomous-chinese-nli-build179.json) · [带约束语义重跑](results/autonomous-anchored-rewrite-build180.json) · [对抗对照](results/autonomous-safety-benchmark-build181.json) · [保留策略](results/autonomous-retention-build184.json)
- [数据和许可登记](autonomous-dataset-registry-build186.md) · [来源与纳入](results/autonomous-wiki-corpus-build187.json) · [难度与分派](results/autonomous-original-difficulty-build189.json)
- [竞争条件](results/autonomous-competition-build190.json) · [四种检索方式](results/autonomous-retrieval-build191.json) · [两步规划](results/autonomous-layout-planning-build200.json)
- [影子校准](results/autonomous-shadow-feedback-build204.json) · [离线分派](results/autonomous-propensity-build205.json) · [漂移](results/autonomous-drift-build208.json) · [待验候选](results/autonomous-discovery-build209.json)
- [原文位置问答与结论前置适用性](results/autonomous-grounded-edits-build171.json) · [54 族四臂比较](results/autonomous-factorial-build196.json)
- [两个离线模型同协议](results/autonomous-two-models-build192.json) · [九次盲序质量比较](results/autonomous-quality-build183.json) · [正文多步转移](results/autonomous-transitions-build197.json)
- [长文事实核验](results/autonomous-verification-load-build211.json) · [实际 Chromium 源布局](results/autonomous-source-layout-browser-build213.json)
- [完整文章对照汇总](results/autonomous-showcase-build214.json) · [审计](results/autonomous-evidence-audit-build218.json)

自然语料在准备时保存完整原始 HTML、修订 ID 和逐页署名。实验使用独立文本投影，归档在授权本机。可复算入口包括 `scripts/geo_research_runner.py`、`scripts/autonomous_public_corpus187.py` 和 `scripts/autonomous_evidence_audit218.py`。复现公开计数时使用同一批固定原件，重新访问最新修订会构成新实验。

研发优先级是判清独立事实等价和误拒、取得合法跨来源盲评和比较真正不同的安全编辑操作。当前模型指标适合呈现短上下文下的检索与引用失败，不支持平台采用、改稿收益或策略优越性主张。

第二模型使用发布者的 Apache-2.0 GGUF 制品，固定上游修订和校验摘要。实验只在本机进行。[Qwen 发布资料](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/tree/91cad51170dc346986eccefdc2dd33a9da36ead9)
