# 实验状态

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
