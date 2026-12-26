# 核心模块与冻结工作包的调用关系

工作台 API 使用单用户回环与研究表。正式 WP 接口使用租户、审批身份和正式版本合同。两条链路在文档解析、种子策略合同与证据对齐层共享实现。局部规划、完整决策、授权与写入各有接口语义。

```mermaid
flowchart TD
  UI[研究工作台] --> SA[Studio API]
  WP[正式 WP API] --> WI[WP04 至 WP07 版本 证据 模型适配]
  SA --> SI[Studio 项目 原件 草稿 授权]
  SI --> IR[WP08 文档结构和特征]
  WI --> IR
  IR --> Seed[WP09 冻结策略 操作与关系]
  Seed --> WP10[WP10 租户决策与 WP11 审批计划]
  Seed --> BR[BUILD 局部召回与文稿规划]
  WP10 --> WP12[WP12 受控执行与版本收据]
  BR --> BE[本机确定性操作]
  WP12 --> WP13[WP13 正式核验与核验收据]
  BE --> SV[BUILD 独立规则与草稿裁决]
  WP13 --> SE[共用证据对齐规则]
  SV --> SE
  SV --> EV[局部收益与版本化反馈]
  EV --> L[隔离实验 检索 研究统计]
  WP13 --> L
  L --> LL[影子学习 生命周期建议]
```

## 六模块能力矩阵

|模块|源码与实际入口|可核对实测|尚缺|
|---|---|---|---|
|文章理解与事实|WP04–06 的 article_import、knowledge 与 material_facts 保存租户原件和证据。研究线 article.py 调用 WP08 的 IR 和特征抽取，flow.active_evidence 绑定当前作用域|工作台实库导入、冻结范围、不同项目和撤权验证。GEO-CASE-001 已有五问历史工程证据|跨段指代、多人群、多服务组合金标。当前队列 069 负责重跑|
|策略与执行|migration 0012 与 build_strategy.engine 同用 strategies.loader.load_seed。工作台添加隔离路由，正式 WP11/12 使用 OptimizationPlan、门控与收据|18 条策略、62 个操作及 32 条关系本次逐字段对齐。此前实际计划触达 20 个操作，本机 Qwen 在 046 对 12 个受约束操作各运行一件合成任务|剩余动作的逐项计划执行与反例，人工及技术型操作应保留归属|
|组合规划及收益|WP10 decisions API 走租户候选、规则和 CP-SAT。Studio flow 使用 build_planning 搜索、局部执行和逐轮回归。两条链路当前都能生成可读研究证据|BUILD-006 有冻结小规模穷举、BUILD-002/017 有工作台实际候选与落稿、BUILD-037 有逐轮配对|跨链复用语义仍待分项验证。尚不能用局部命中解释真实平台收益，见 067 和 070|
|生成和核验|WP07 适配与账本保持独立。正式 verify_candidate 与 BUILD 核验共用 evidence_alignment.compare_evidence，正式端另要求精确版本和收据|正式 WP13 独立库核验，工作台逐补丁安全检查以及 046–048 本机 Qwen 合成回执。历史回放是已有回执|专用中文 NLI、神经重排和独立人工终审|
|实验与平台观测|build_lab.runner 与 Studio lab2 运行 E0–E6 隔离实验，正式实验表保存实验、观测和分配。obs2 接收历史或合成快照|EXP-001/002 有本地 BM25 与向量等实际检索，历史来源和合成臂分别留存。本机 CPU BGE-M3 已实测|新实网采集、真实平台对照、完整 15 臂统一入口，见 072|
|学习及治理|build_learning 与 Studio lab2_learning 保存资格、影子训练和候选评审。monitor7 与 build_lifecycle 复用生命周期概念，正式状态另走版本化迁移|合成影子训练、实库反馈、局部停用和撤权回放。024 在留出合成集验证漂移|带真实倾向概率的随机观测、人工晋级和真实策略因果收益，见 073|

实测证据分层可查。阶段设计属于研究文档。正式适配器在 MockTransport 下的结果属于模拟链路。历史真实回执回放证实存量响应的一致性。本机模型实跑证实对应样例的执行能力。独立 PostgreSQL 级别需要真实读写测试。本轮真实平台验证留空。

## WP01 至 WP20 兼容盘点

|冻结工作包|现有入口与衔接|
|---|---|
|WP01|pyproject.toml、uv.lock 与 Start-GEO.ps1 提供本机工程环境|
|WP02|geo.api 支持正式 FastAPI 路由，geo.studio 是独立的单用户应用|
|WP03|Alembic 维护正式表及研究表，0026_studio 增量追加，集成测试走临时库|
|WP04|geo.api.routes.articles/projects 管理正式身份和版本，Studio 管理研究版本|
|WP05|article_import 与 ObjectStore 管正式保留链，Studio objects27 和 dr2 管本机原件及恢复|
|WP06|knowledge 与 hybrid_retrieval 管正式知识和 BM25/向量检索，Studio timeline 和 scope2 管局部授权；局部评价复用 WP06 tokenizer|
|WP07|infrastructure.llm 和正式费用账本，Studio local8 提供单机可运行模型，replay18 只读既有回执|
|WP08|document_processing、features 共用文档与特征实现，Studio article.analyze 把共享特征投影给工作台|
|WP09|loader.load_seed 是唯一冻结目录来源，WP09 持久登记，BUILD 投影隔离运行路由|
|WP10|decision 与 decision_worker 保留正式约束决策，build_planning 提供本机多轮候选搜索|
|WP11|plan_review 与 OptimizationPlan 保留正式审批合同，Studio flow_plan 保留研究授权快照|
|WP12|generate_article 和受控计划产生正式隔离候选，build_strategy 按冻结操作 ID 生成研究补丁|
|WP13|verify_candidate 与 build_verify 共享证据对齐，正式收据和研究裁决留在各自边界|
|WP14|Studio 中文工作台覆盖 24 页，研究者操作可在隔离浏览器复验|
|WP15|obs2、observe 与 monitor7 持有导入观测和生命周期信号，真发布与线上复抓待授权|
|WP16|存在正式实验契约与独立 E0–E6 运行器，统一实验对照待队列 072|
|WP17|paper12 和复现包导出脱敏研究信息，正文和历史回执受本机边界限制|
|WP18|自动化测试、隔离 PostgreSQL 和 Chromium 形成独立验收|
|WP19|本机 PostgreSQL 服务与恢复已演练，云端节点及联网部署待核对|
|WP20|历史平台回执已保留，首轮受控真实平台试点需单独授权和设计|

统一顺序为先固定共用输入合同，再收敛重复投影。已确定共用的部分为 WP09 种子策略与操作合同、WP08 文档与特征、WP13 证据对齐、WP06 检索分词。不得把研究版结果直接提升为正式版本。规划器收敛以真实文章配对和小实例独立穷举为准，核验收敛以同一证据、冻结坐标和一组已知反例为准。
