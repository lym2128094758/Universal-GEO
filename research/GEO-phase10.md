# 通用 GEO 第十阶段专项研究——文章特征工程、精细化策略库与自主优化决策引擎

> **文档编号**：`GEO-P10-MASTER-V1.0`  
> **研究日期**：2026-12-21  
> **研究角色**：NLP / IR / RAG / GEO / 特征工程 / 组合优化 / 因果推断 / 大模型系统架构师  
> **上游权威冻结基线**：
> - `01_通用GEO总架构与技术基线全书_V1.0.md`（9A-3 统一技术基线、9B-1 契约与状态机、9B-2 数据库设计、9B-3 专业决策/特征/策略库/DSL、9B-4 指标与实验架构、9B-5 技术选型与接口、ADR-001 至 ADR-012）
> - `02_通用GEO执行落地总手册_策略实验与MVP开发_V1.0.md`（策略证据包、10 项指标与 E01–E10 负知识库、WP01–WP20 开发任务拆解与 Codex 提示词）
> **当前工程基线状态**：WP01–WP05 与 WP06-B 已完成至 Alembic `0008_wp06b_governance`（111 项测试通过）；WP06 仍为 `PARTIALLY_IMPLEMENTED`（真实 Embedding 模型尚未验收、向量质量未经真实实验、部分双时态区间拆分与多来源事实裁决未完成）；Docker/真实 COS/生产部署未验收；WP07 准备开发。**本报告严禁将已有工程测试通过等同于 GEO 优化效果已验证。**

---

## 一、研究简报与核心研究问题（Research Brief）

在通用 GEO 项目完成前九阶段架构收敛并推进至 WP07–WP10 关键实施窗口之际，本第十阶段专项研究围绕三个待落地核心工作包（WP08 文章解析与特征提取、WP09 GEO-DSL 与初始策略库、WP10 方案零专业决策引擎）以及其向真实实验与自主学习演进的闭环，冻结以下 **4 个核心研究问题（RQs）**：

- **RQ1（WP08 边界与表征）**：在兼容 `9B-1` `ArticleSnapshot` 契约与 `9B-2` 数据库模式的前提下，如何设计支持字节级冻结块保护、表格行列保真与修改后段落血缘追踪的统一 Document IR？现有 `9B-3` 冻结的 20 项初始特征是否足以支撑专业决策，存在哪些结构/类型缺口与时间泄漏隐患，哪些特征应在首版落地、哪些应延后？
- **RQ2（WP09 策略细粒度与跨平台证据）**：在严格保留 `9B-3` 18 条种子策略 ID 与定义的前提下，全球 2023–2026 年 GEO/RAG/归因原始文献对各策略在不同平台（豆包、DeepSeek、Kimi、文心一言、腾讯元宝、通义千问、ChatGPT、Gemini）提供了何种强度的真实证据？如何将宏观策略拆解为可执行、可验证、可回滚的最小原子操作，并完善冲突图、前置图、S0–S13 生命周期漂移检测与 GEO-DSL 校验？
- **RQ3（WP10 冷启动决策与组合约束求解）**：在真实 T3 因果样本为 0 的首版冷启动阶段，如何构建严格区分“启发式排序分 / 预测收益 / 实测效果 / 因果增量”的可解释排序机制，并以 OR-Tools CP-SAT 实现确定性可复现的多策略组合优化、NO_OP 退避与 13 类风险处置分流？
- **RQ4（实验验证、演进前提与学术边界）**：如何在高噪声（首位翻转率 32%）、双端割裂（App vs Web）与多采用者零和博弈的真实公网环境中科学验证 18 条种子策略，确立从规则决策到 LTR / 上下文老虎机 / 因果推断 / 自动策略发现的统计前提，并界定真正可发表的学术创新边界？

### 证据标签强制规范

本报告所有关键结论均显式标注以下十类证据标签之一：
`【项目冻结基线】` `【原始论文证据】` `【官方技术文档】` `【第三方复现实验】` `【真实平台实验】` `【间接证据】` `【工程设计建议】` `【待验证假设】` `【存在争议】` `【暂无可靠证据】`

---

## 二、既有基线审查前置发现摘要（零静默变更声明）

经逐行核对两份第九阶段主文档（`01_通用GEO总架构与技术基线全书_V1.0.md` 与 `02_通用GEO执行落地总手册_策略实验与MVP开发_V1.0.md`），附件**完整可读，无缺失文件**。但交叉审计在既有冻结基线中发现了 **8 处工程落地前必须显式暴露的内部不一致或技术缺口**（详细变更评估见各相关章节及 [附录O：原始设计与本次研究差异表](file:///e:/RAG/phase10/appendices/附录O_原始设计与本次研究差异表.md)）：

1. **`F_EV_DIR` 向量维度与 `feature_values` 标量列冲突（WP08）**：`9B-3` §2.3 将 12 维 PIT 动态证据打包为 1 行 `F_EV_DIR` 凑成“20 项初始特征”，而 `9B-2` `geo_core.feature_values.numeric_value` 为单标量 `DOUBLE PRECISION`。
2. **`STR_01`–`STR_18` 简写与 `GEO-DSL v1.0` 正则冲突（WP09）**：`9B-3` §3.2 表格使用 `STR_01`–`STR_18`，而 §4.4 JSON Schema 强制 `^STR_(CORE|DISC)_[0-9]{4}$`。
3. **`GEO-DSL v1.0` 谓词递归逻辑缺失（WP09）**：`9B-3` §4.3 文本声明支持 `AND|OR|NOT` 组合谓词，但 §4.4 JSON Schema `$defs.predicate.properties.op` 枚举漏写 `AND/OR/NOT` 与 `children` 子句。
4. **`STR_CORE_0018 (NO_OP)` 实例互斥表不完整（WP09）**：`9B-3` §4.5 实例 5 的 `conflicts_with` 仅列 4 条策略而非全部 16 条内容编辑策略（`STR_CORE_0001`–`0015`, `0017`）。
5. **`DecisionResult.exploration_prob` 必填规则跨文档冲突（WP10）**：`9B-1` 契约 9 称 `exploration_prob` 强制非空，而 `9B-2` `generation_runs` CHECK 约束、`9B-3` §5.3 伪代码与 WP10 开发提示词均强制要求 `deterministic_rule` 下 `exploration_prob` 必须为 `NULL`（以 `9B-2`/`9B-3`/WP10 为准，防污染未来 DR-OPE）。
6. **CP-SAT 求解器确定性参数缺失（WP10）**：`9B-3` §5.3 伪代码未设置 `solver.parameters.num_search_workers = 1` 与固定排序输入键，多线程 portfolio 搜索可能导致跨运行不可复现。
7. **13 类处置动作枚举分散在不同卷中（WP10）**：`9B-1` 契约 9 仅列举了其中 6 个代表值，而完整冻结的 13 类精确枚举定义位于 `02` 手册第二部 `03_GEO第一版MVP产品需求说明书`（L3153）：`NO_OP`、`REJECT_UNRECOVERABLE`、`REQUEST_MISSING_FACTS`、`HOLD_PUBLISH`、`AX_FIX_ONLY`、`MICRO_EDIT`、`ADJUST_ORG`、`INJECT_FACTS`、`FULL_RESTRUCTURE`、`RETARGET_TOPIC`、`CHANGE_FORMAT`、`SPLIT_ARTICLES`、`MERGE_AND_DERIVE`（注：`9B-3` §1.1 将最后一项简写为 `MULTI_CARRIER_DERIVE`，须在 WP10 统一为 `MERGE_AND_DERIVE`）。
8. **“4+2 指标系统”术语在第九阶段附件（含桌面附带版与工作区版）中均未出现（实验设计）**：经全库逐字检索，两份第九阶段主手册均无“4+2”字样；实际冻结口径为 `9B-4` 的 **14 项解耦指标（M01–M14）** 与 `02` 手册第十章的 **10 项核心指标**。第十五章将显式建立“4 核心曝光/引用指标 + 2 事实安全护栏”与 `M01–M14` / 10 项指标的精确映射。
9. **桌面附件版与工作区版核对结论**：经 SHA-256 与标题/正文核对，用户附带的桌面两份文件为 `E:\RAG\phase9\01_通用GEO总架构与技术基线全书_V1.0.md` 与 `02_通用GEO执行落地总手册_策略实验与MVP开发_V1.0.md` 的重排版导出件，核心技术基线内容一致，无新增未读取规范。

---

## 三、全报告六卷完整目录与分卷研究计划

| 卷次 | 文件路径 | 涵盖章节 / 附录 | 核心交付目标 |
| :--- | :--- | :--- | :--- |
| **总纲** | [00_目录与研究计划及完整性审计.md](file:///e:/RAG/phase10/00_目录与研究计划及完整性审计.md) | 研究简报、基线差异总览、全目录、20 章 + 16 附录终审表 | 统筹全卷结构与自检闭环 |
| **第一卷** | [01_第一卷_WP08文章解析与特征工程_第1至3章.md](file:///e:/RAG/phase10/01_第一卷_WP08文章解析与特征工程_第1至3章.md) | 第 1 章 文档中间表示与结构解析<br>第 2 章 文章特征工程（20 项审计 + 7 大类候选 + PIT）<br>第 3 章 特征计算算法选择（13 类算法 8 维对比） | 交付可编码的 Document IR、冻结块保护、PIT 特征快照方案与首版算法选型 |
| **第二卷** | [02_第二卷_WP09精细化策略库_第4至9章.md](file:///e:/RAG/phase10/02_第二卷_WP09精细化策略库_第4至9章.md) | 第 4 章 全球 GEO 优化策略文献调查<br>第 5 章 策略精细化拆解（18 条种子策略完整 36 项策略卡）<br>第 6 章 不同 AI 平台的策略差异（8 平台证据矩阵）<br>第 7 章 策略冲突、组合与执行顺序<br>第 8 章 策略生命周期管理（S0–S13 + 漂移与失效检测）<br>第 9 章 GEO-DSL 设计深化（Schema/实例/非法例/升级） | 交付 18 条可程序化拆解策略卡、8 平台证据矩阵、冲突/前置图与 DSL 校验规范 |
| **第三卷** | [03_第三卷_WP10专业决策引擎_第10至14章.md](file:///e:/RAG/phase10/03_第三卷_WP10专业决策引擎_第10至14章.md) | 第 10 章 文章问题诊断与策略召回（特征-问题-策略矩阵）<br>第 11 章 冷启动策略排序（10 算法对比 + 完整数学公式）<br>第 12 章 多策略组合优化（9 算法对比 + CP-SAT 完整模型与 6 策略算例）<br>第 13 章 NO_OP 与风险处置（13 类处置动作完整决策表）<br>第 14 章 专业决策引擎完整流程（14 步审计 + 7 张 Mermaid 架构图） | 交付可复现、确定性、可解释的方案零决策引擎完整数学与工程规范 |
| **第四卷** | [04_第四卷_真实实验与自主学习_第15至17章.md](file:///e:/RAG/phase10/04_第四卷_真实实验与自主学习_第15至17章.md) | 第 15 章 策略有效性实验（18 策略真实实验 + 4+2 与 M01–M14 对齐）<br>第 16 章 从规则决策到自主策略发现（阶段 A–H 演进与统计前提）<br>第 17 章 新策略自动发现机制（11 类方法 + 12 步安全闭环） | 交付抗混杂真实实验体系、分阶段学习演进门控与自动发现安全闭环 |
| **第五卷** | [05_第五卷_案例工程交付及论文方向_第18至20章.md](file:///e:/RAG/phase10/05_第五卷_案例工程交付及论文方向_第18至20章.md) | 第 18 章 三个完整端到端案例（20 项全要素 + 9B-3 原三案例复核）<br>第 19 章 面向 Codex 的工程实施建议（WP08/WP09/WP10 18 项清单）<br>第 20 章 学术研究与论文创新点（8 方向 12 维严苛审查） | 交付端到端可验证案例、Codex 可执行工程清单与本科生可落地的学术创新路线 |
| **第六卷** | [06_第六卷_全部技术附录合集.md](file:///e:/RAG/phase10/06_第六卷_全部技术附录合集.md) 及 `appendices/附录A–P` | 附录 A 至 附录 P（16 份可独立复用技术附录） | 交付 16 份独立结构化字典、矩阵、Schema、伪代码与文献证据索引 |
| **全本合编** | [通用GEO第十阶段专项研究_完整版.md](file:///e:/RAG/phase10/通用GEO第十阶段专项研究_完整版.md) | 全 6 卷无删节汇编 | 单文件完整归档版本 |

---

## 四、20 章及 16 份附录最终完整性与自动化审计表

> **自动化核验结果**（通过脚本 `audit_phase10.py` 全量实测）：
> - **章节完整度**：第 1–20 章（20/20）、附录 A–P（16/16）全部落盘，缺失章节 `0`；
> - **JSON & Schema 实测校验**：全报告 10 段 JSON 100% 合法解析；`jsonschema.Draft202012Validator` 实测 5 条策略实例 5/5 `PASS`，2 条 Schema 非法反例 2/2 精确拦截；
> - **代码与图表核验**：全报告 5 段 Python 代码 5/5 AST 语法通过；11 张 Mermaid 图表 0 处违规 HTML 标签；第十二章 6 策略 CP-SAT 算例经精确穷举验算最优解 `5600 (STR_CORE_0009 → STR_CORE_0013 → STR_CORE_0001)` 100% 吻合；
> - **禁用缩写扫描**：正文与附录 0 处使用“同上 / 略 / 其余类似 / TODO / TBD”替代核心内容。

| 编号 | 章节 / 附录名称 | 所在文件 | 完整性状态 | 关键交付与审计结论 |
| :--- | :--- | :--- | :--- | :--- |
| 第 1 章 | 文档中间表示与结构解析 | 第一卷 | **完整** | 11 输入格式 + 7 表示对比 + 12 开源工具(9 属性/含许可核验) + 7 难题 + 完整 Document IR JSON |
| 第 2 章 | 文章特征工程 | 第一卷 | **完整** | 20 冻结特征审计(`AUD-F1..F4` 显式披露) + 5 作用域 + 20 冻结 + 28 新增候选(19 列满格) + PIT SQL |
| 第 3 章 | 特征计算算法选择 | 第一卷 | **完整** | 13 类算法 × 8 维矩阵 + 5 问直答 + 适配 WP06 `cpu_fallback` 分阶段升级路径 |
| 第 4 章 | 全球 GEO 优化策略文献调查 | 第二卷 | **完整** | 2023–2026 顶会与中文核查 + 冻结/扩展/无效四分池 + 严格保留 18 种子 ID |
| 第 5 章 | 策略精细化拆解 | 第二卷 | **完整** | 全部 18 条种子策略 × 36 字段完整策略卡 + 59 项原子微操作（零删减、零事实篡改） |
| 第 6 章 | 不同 AI 平台的策略差异 | 第二卷 | **完整** | 8 大平台逐一分析 + 8 问直答 + 严格六值受控策略×平台证据矩阵（区分模拟与实网） |
| 第 7 章 | 策略冲突、组合与执行顺序 | 第二卷 | **完整** | 9 核心工程问题 + Kahn 环检测与拓扑序 + 18 策略初始关系表（标注来源） |
| 第 8 章 | 策略生命周期管理 | 第二卷 | **完整** | 严格沿用 S0–S13（14 状态）+ 10 漂移算法对比 + 9 干扰 + 6 问 + Mermaid 状态图 |
| 第 9 章 | GEO-DSL 设计深化 | 第二卷 | **完整** | 18 项表达审计 + `v1.1-proposal` 扩展 Schema + 5 合法实例(`jsonschema` PASS) + 3 非法例 + DB 映射 |
| 第 10 章 | 文章问题诊断与策略召回 | 第三卷 | **完整** | 9 核心诊断问题 + 20 特征/插件 × 18 策略全映射矩阵 |
| 第 11 章 | 冷启动策略排序 | 第三卷 | **完整** | 10 算法对比 + 4 数值口径严苛分离 + 10 因素冷启动数学模型与敏感性方案 |
| 第 12 章 | 多策略组合优化 | 第三卷 | **完整** | 9 算法实战对比 + 12 维约束 CP-SAT 模型 + 单线程确定性代码 + 6 策略精确验算案例 |
| 第 13 章 | NO_OP 与风险处置 | 第三卷 | **完整** | 精确对齐 `02` 手册 L3153 全部 13 类冻结动作枚举 + 10 风险场景优先级决策表 |
| 第 14 章 | 专业决策引擎完整流程 | 第三卷 | **完整** | 方案零 14 步 × 11 维全审计表 + 全部 7 张规范 Mermaid 架构/流转/时序图 |
| 第 15 章 | 策略有效性实验 | 第四卷 | **完整** | 4+2 与 `M01–M14`/10 指标映射 + 9 混杂控制 + 修正版整群/CUPED 公式 + 预算与失败示例 |
| 第 16 章 | 从规则决策到自主策略发现 | 第四卷 | **完整** | 阶段 A–H 顺序/并行批判 + 每阶段完整 12 维规范 + 基于功效与维度的动态样本估算 |
| 第 17 章 | 新策略自动发现机制 | 第四卷 | **完整** | 11 类发现方法评估 + 12 步安全闭环 Mermaid + 自动化 vs 强制双签名人工红线表 |
| 第 18 章 | 三个完整端到端案例 | 第五卷 | **完整** | 考研/软件(`REQUEST_MISSING_FACTS`+`NO_OP`)/政策级联冲突 × 20 要素 + `9B-3` 原三案例回归复核 |
| 第 19 章 | 面向 Codex 的工程实施建议 | 第五卷 | **完整** | WP08 / WP09 / WP10 各自 18 项可执行工程清单（复用现有库、零冗余重构） |
| 第 20 章 | 学术研究与论文创新点 | 第五卷 | **完整** | 8 大潜在方向 × 12 维审稿人级审查 + 本科生务实论文路线图 |
| 附录 A–P | 全部 16 份可独立复用技术附录 | 第六卷 & `appendices/` | **完整 (16/16)** | 附录 A(20 特征审计)、B(28 候选特征)、C(18 策略卡总表)、D(59 微操作)、E(8 平台矩阵)、F(特征-问题-策略)、G(18×18 冲突前置)、H(S0–S13 守卫)、I(DSL 与非法例)、J(完整数学模型)、K(14 步与 13 动作)、L(14 待验证假设)、M(Codex 清单)、N(15 要素文献证据索引)、O(10 项基线差异 7 要素表)、P(暂缓功能与演进路线) |

---

# 第一卷：WP08 文章解析与特征工程（第 1–3 章）

> **对应工作包**：`WP08（文章解析与特征提取）`  
> **前置工程状态**：WP01–WP05 及 WP06-B 已完成至 Alembic `0008_wp06b_governance`（111 项测试通过）；WP06 处于 `PARTIALLY_IMPLEMENTED`（真实 Embedding 尚未完成验收）。  
> **本卷冻结基线核对范围**：`9B-1` 契约 1（`ArticleSnapshot`）、`9B-2` 数据库表（`source_articles`、`article_versions`、`article_diagnoses`、`feature_registry`、`feature_values`）、`9B-3` 第二章（20 项初始特征与方向符号）、`WP08` 开发任务拆解与 Codex 提示词。

---

## 第一章 文档中间表示与结构解析

### 1.1 多源异构输入格式分析与解析挑战

通用 GEO 系统面向跨行业真实客户资产，输入文章来源高度异构，覆盖至少 **11 类典型结构与格式**`【工程设计建议】`：

1. **纯文本（Plain Text）**：缺少显式标题标签，需依赖空行分段、中文编号模式（如“一、”“（一）”“1.”“1.1”）与短行启发式识别伪标题与列表。
2. **Markdown（CommonMark / GFM）**：包含 ATX/Setext 多级标题、GFM 管道表格、代码块、块引用（`>`）、有序/无序列表、链接与脚注，是系统内部 `article_versions.content_markdown` 的主存储格式`【项目冻结基线】`。
3. **HTML（网页原文 / CMS 导出 / 抓取快照）**：伴随大量导航栏、页脚、广告脚本、CSS 样式、嵌套 `<div>`/`<section>`、语义标签（`<article>`, `<main>`, `<aside>`, `<table>`, `<figure>`, `<figcaption>`, `<dl>/<dt>/<dd>`）以及 `JSON-LD` / Microdata 结构化标记；`source_articles.raw_html_uri` 要求 P0 级无损留存`【项目冻结基线】`。
4. **PDF 提取文本**：存在双栏阅读顺序错乱、跨页表格断裂、页眉页脚/页码混入正文、中文断行产生伪换行符与公式/图表错位等结构退化问题。
5. **表格（Table）**：包含合并单元格（`rowspan`/`colspan`）、多级表头、带单位列头、表题（Caption）与表注（Footnote）；若扁平化为纯文本会彻底摧毁“主体—属性—数值—单位—适用条件”的二维矩阵绑定。
6. **图片说明（Figure & Caption / Alt）**：包含 `<figure>/<figcaption>`、`![alt](src "title")` 及图注中的关键实验结论与数据口径，不能在正文抽取时静默丢弃。
7. **问答结构（FAQ / Q&A）**：包括 `<details>/<summary>`、Schema.org `FAQPage`、问句小标题（`H2/H3` 含“？”/“如何”/“为什么”）以及 `Q:/A:` 或 `问：/答：` 成对结构。
8. **列表结构（Ordered / Unordered / Definition Lists）**：步骤型有序列表具有强顺序语义，参数型定义列表（`<dl>`）隐含键值关系，无序列表常承载对比要点。
9. **引用结构（Citations / Blockquotes / Footnotes）**：包含行内超链接 `<a href>`、角标 `[1]`、文末参考文献列表、`<blockquote>` 直接引语及归属来源说明（如“根据教育部《2026年全国硕士研究生招生工作管理规定》”）。
10. **多级标题（H1–H6 Hierarchy）**：决定文档主题树与切片面包屑（Heading Breadcrumb），直接影响检索切片的上下文自包含性`【间接证据】`（Günther et al., 2024; Aloteibi, 2026）。
11. **复杂嵌套文档**：如列表项内嵌代码块与子表格、引用块内嵌小标题、折叠面板内嵌多段 FAQ 与参数表等复合结构。

---

### 1.2 七种文档表示模型横向深度比较

为避免工程选型停留在概念层面，下表针对通用 GEO 的核心需求（局部微创编辑、字节级冻结保护、表格行列保真、特征抽取、修改后段落血缘追踪与跨格式统一），对比 **7 种主流文档表示范式**`【工程设计建议】`：

| 表示范式 | 核心数据结构 | 语义与层级保真 | 表格行列保真 | 字节级原文回溯 | 局部编辑与冻结适配 | 跨格式统一性 | 本项目选型结论 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **1. DOM Tree（HTML/XML DOM）** | 标签节点树（Element/Text/Attr） | 中（混合表现层与内容层 `<div>`/`<span>` 噪声大） | 高（原生 `<tr>/<td>/rowspan`） | 需记录原始字节偏移（标准 DOM 默认丢空白） | 差（直接改 DOM 易破坏前端样式与脚本） | 差（仅限 HTML/XML，无法原生承载 Markdown/PDF） | **不作核心 IR**；仅作 HTML 解析前置层与 AX 体检输入 |
| **2. AST（Abstract Syntax Tree）** | 语法词法树（如 CommonMark/Tree-sitter 节点） | 高（严格对应语法结构） | 中（依赖 GFM 扩展节点） | **极高**（Tree-sitter / markdown-it token 含精确行/字节 span） | 中（节点粒度过细，行内加粗/链接拆成大量子节点，不适合策略级决策） | 中（HTML AST 与 Markdown AST 节点集异构） | **作底层解析器中间层**；向上归约为块级 IR |
| **3. Document Object Model（办公/富文档模型，如 Docx/ODF OM）** | Run/Paragraph/Style 排版对象树 | 中（重样式轻语义） | 高 | 中（绑定物理文件 XML） | 差（Run 级切分碎片化，中文常被格式切碎） | 差（面向排版而非 Web/AI 抽取） | **拒绝作为核心 IR** |
| **4. 文档块序列（Flat Block Sequence）** | 线性列表 `[Block_0, Block_1, ...]` | 弱（丢失父子嵌套、列表归属与章节包含关系） | 弱（除非特化表格块载荷） | 高（每块可挂 `char_span`） | **高**（极易做 `block_id` 定位与 `immutable_block_ids` 掩码） | 高 | **9B-1 契约 1 的基础雏形**，但纯扁平序列无法完整表达复杂嵌套与跨块引用 |
| **5. 文档层次树（Hierarchical Document Tree）** | 章节/容器节点与叶块组成的有序树 | **极高**（完整表达 H1–H6 与嵌套容器） | 高（表格作为专用子树节点） | 高（叶节点保偏移） | 中高（通过路径或节点 ID 定位） | 高 | **强候选**，但难以直接表达非树形的“主张—脚注/引用—表格”跨节点关联 |
| **6. 图结构表示（Document Graph / Heterogeneous Graph）** | 节点（块/实体/引文/表格单元）+ 多类型边（层级/顺序/引用/指代） | **极高** | 极高 | 中（图序列化与原文重建复杂） | 差（局部编辑需维护复杂图一致性，首版过重） | 高 | **首版过重**；仅保留轻量跨块边（`citation_refs` / `parent_id`） |
| **7. 统一 Document IR（混合层次树 + 线性阅读序块索引 + 轻量引用边）** | **规范化有序块列表**（兼容 `9B-1` `blocks[]`）+ `parent_id`/`heading_path` 树骨架 + 专用结构载荷（表格矩阵/引文表）+ 精确字节/字符偏移 + SHA-256 冻结校验 | **极高** | **极高**（原生二维网格 + 合并单元格展开 + 单位列元数据） | **极高**（`source_span` 精确到 UTF-8 字节起止 + `raw_sha256`） | **极高**（直接兼容 `block_id` 槽位编辑与 1 字节冻结校验） | **极高**（纯文本/MD/HTML/PDF 统一归一化） | **最终推荐方案**`【工程设计建议】`（100% 向后兼容 `9B-1` 契约 1） |

---

### 1.3 成熟开源文档解析工具深度调研

针对 1–2 人小团队与现有 Python 3.12 + RTX 4070 Laptop 8GB / 腾讯云 2C/2GB 硬件约束，下表调研 **12 款开源工具**并逐项核验其官方仓库、开源许可证与中文适用性`【官方技术文档】【工程设计建议】`：

| 项目名称 | 官方仓库 | 开源许可 | 支持格式 | 中文适用性 | 定位精度 | 计算成本 | 是否支持原文回溯 | 是否适合当前项目 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **BeautifulSoup4** | `https://www.crummy.com/software/BeautifulSoup/` | **MIT** | HTML, XML | 高（配合 `lxml`/`html5lib` 处理 UTF-8/GBK） | 中（默认不记录字节偏移，需 `sourceline`/`sourcepos` 且仅部分解析器支持） | 极低（纯 CPU，ms 级） | 弱（反序列化后空白与属性顺序易变） | **适合（WP08 冻结基线已选）**；配合 `lxml` 作 DOM 解析与语义清洗 |
| **lxml** | `https://github.com/lxml/lxml` | **BSD-3-Clause** | HTML, XML | 高（C 语言 `libxml2`，原生 UTF-8） | 中高（支持行号与精确 XPath 定位） | 极低（C 扩展，微秒–毫秒级） | 中（支持 XPath 回溯原始 DOM 节点） | **强烈适合（WP08 冻结基线已选）**；作 HTML 解析底层与 AX DOM 检查 |
| **selectolax** | `https://github.com/rushter/selectolax` | **MIT**（内嵌 `lexbor` 为 **Apache-2.0**） | HTML5 | 高（标准 HTML5 UTF-8） | 中（CSS 选择器快速遍历） | 极低（比 BS4 快 5–30×，内存极低） | 弱（侧重快速抽取而非无损重建） | **适合作为轻量备选**（用于 2C2G 探针端高速 HTML 正文抽取） |
| **Trafilatura** | `https://github.com/adbar/trafilatura` | **Apache-2.0**（v1.8.0+；旧版为 GPLv3+） | HTML（网页正文/表格/评论/元数据） | **高**（实证中文新闻与技术博客去噪优异） | 中（输出保留结构化 XML/Markdown，可保表格与标题） | 极低（纯 CPU，单页 5–20ms） | 中（保留元数据与结构标签，非逐字节回溯） | **强烈推荐新增引入 WP08**；专攻网页正文去噪与静态文本完整度对照（AX 体检） |
| **markdown-it-py** | `https://github.com/executablebooks/markdown-it-py` | **MIT** | Markdown（CommonMark + GFM 表格/任务列表插件） | **极高** | **极高**（Token 流提供精确 `map = [start_line, end_line]` 行级定位） | 极低（纯 CPU，ms 级） | **高**（按原始行号精确切片恢复原文子串与 SHA-256） | **核心必选（WP08 冻结基线已选）**；作 Markdown→Document IR 主引擎 |
| **mistune** | `https://github.com/lepture/mistune` | **BSD-3-Clause** | Markdown（含表格、脚注插件） | 高 | 中（AST 简洁，默认无精确行/字节 span） | 极低（纯 CPU，快于 markdown-it-py） | 弱（缺少内置行号偏移） | 备选（因 `markdown-it-py` 原生带 `token.map` 行号更利于回溯，优先后者） |
| **tree-sitter-markdown** | `https://github.com/tree-sitter-grammars/tree-sitter-markdown` | **MIT** | Markdown | 极高 | **最高**（精确到 UTF-8 `start_byte` / `end_byte` 与行列号） | 极低（C 增量解析） | **极高（逐字节精确无损回溯）** | **高价值可选增强**；若行级回溯不足以支持行内冻结，可引入实现逐字节定位 |
| **Docling (IBM)** | `https://github.com/docling-project/docling` | **MIT** | PDF, DOCX, PPTX, HTML, Markdown, 图片 | 中高（表格/版面模型多语支持，中文复杂扫描件依赖 OCR 后端） | **极高**（内置 `DoclingDocument` 统一层次 IR + `BoundingBox` 坐标 + 表格单元格行列坐标） | 中高（PDF 需版面模型，CPU 秒级 / 本地 GPU 亚秒级；HTML/MD 极轻） | **极高**（每块含 `prov` 页码/bbox/偏移） | **适合作为 PDF/DOCX 扩展解析器**（首版可选插件，**MIT 商用无障碍**，其 `DoclingDocument` IR 架构极具借鉴价值） |
| **Unstructured** | `https://github.com/Unstructured-IO/unstructured` | **Apache-2.0**（开源库；托管 API 另计） | PDF, HTML, MD, DOCX, Email 等 20+ 格式 | 中（默认规则偏英文，中文分句与标题识别需定制） | 中（扁平 `Element[]` + `parent_id` 元数据） | 中（依赖链重，完整安装含 detectron2/poppler） | 中（记录页码与坐标，HTML 字节偏移支持弱） | **不推荐首期核心引入**（依赖过重且扁平模型不如自定义 IR 精准适配冻结块） |
| **MinerU (OpenDataLab)** | `https://github.com/opendatalab/MinerU` | **MinerU Open Source License**（基于 Apache-2.0 附加高营收/高 MAU 商业限制与署名条款） | PDF（学术论文、复杂中文多栏、公式、表格） | **极高**（专为中文复杂版面 PDF 优化） | 高（版面识别 + 公式 LaTeX + 表格 HTML） | 高（需 4–8GB 显存跑版面/公式模型，会与 8GB 显卡本地重排抢显存） | 中（保留中间 `middle.json` 坐标） | **首版暂缓且须规避商业许可风险**（许可证含额外商业附加条款，须登记 `GEO-031` 核查，且显存开销大） |
| **Marker** | `https://github.com/VikParuchuri/marker` | **代码 Apache-2.0**（**部分模型权重为受限商业许可 RAIL-M/自定义条款**） | PDF, EPUB, DOCX, PPTX, HTML | 高（配合 Surya OCR） | 高（输出 Markdown/JSON 树 + bbox） | 高（需 GPU 显存 3–5GB） | 中高（JSON 模式含 bbox） | **首版暂缓**（模型权重商业许可受限 + 本地 8GB 显存紧张） |
| **Playwright (Accessibility Tree)** | `https://github.com/microsoft/playwright-python` | **Apache-2.0** | 动态渲染网页（DOM + Computed Styles + A11y Tree） | 高 | 极高（可比对静态 HTML 与 JS 渲染后 DOM 差异） | 高（启动无头 Chromium 需 300–600MB RAM，**严禁部署于 2C/2GB CVM**） | 高（保留双份快照） | **仅在本地开发机按需用于 AX 深度体检**；首期默认用纯 HTTP 静态特征判定 JS 渲染依赖（轻量低内存） |

> **关键工程裁决**`【工程设计建议】`：WP08 首版核心解析管线严格坚守轻量纯 CPU 路线——**`markdown-it-py`（MIT）+ `lxml`（BSD-3）+ `beautifulsoup4`（MIT）+ `trafilatura`（Apache-2.0，建议新增，零 GPU 依赖）**；PDF/DOCX 客户原稿解析优先预留 **`Docling`（MIT）** 适配器端口（无商业许可雷区），避开 `MinerU`/`Marker` 的附加商业许可条款与 8GB 显存争抢问题。

---

### 1.4 七大核心解析工程难题的系统解决方案

#### 问题 1：如何保持原文章的语义及结构？
采用**“双层保真（Dual-Layer Fidelity）”**架构：
- **底层无损存原件**：`source_articles.raw_html_uri` 与 `raw_body_uri` 在对象存储按原始 UTF-8 字节流 `zstd` 压缩永久归档并校验 `content_sha256`（对齐 `WP05` P0 铁律）`【项目冻结基线】`。
- **上层双视图表示**：Document IR 同时维护（a）**线性阅读序块列表 `blocks[]`**（严格按原文阅读流递增，直接兼容 `9B-1` 契约 1），以及（b）**隐式层次树指针**（`parent_block_id`、`section_id`、`heading_path` 面包屑数组、`nesting_depth`），保留章节包含关系、列表父子缩进、图注与图片绑定、问答对配对关系。

#### 问题 2：如何定位需要修改的段落？
每个语义块分配**确定性内容+结构复合定位符**，支持三重定位：
1. **稳定块主键 `block_id`**：按 `B{seq:04d}`（向后兼容 `9B-1` 的 `B0/B1` 风格，同时支持结构前缀如 `B0`、`B1` 或 `sec1_p2`）标识单版本内的唯一块。
2. **语义路径 `heading_path` 与 `block_type`**：如 `["H1:2027计算机408考研择校指南", "H2:各院校近年复试线对比"]` + `block_type="table"`，使策略条件与优化计划可按语义角色（`lead_paragraph`, `table`, `faq_item`, `heading`）精准寻址。
3. **原文精确区间 `source_span`**：记录 `{start_byte, end_byte, start_line, end_line}`（UTF-8 字节与 1-based 行号），确保任何局部修改均可映射回原稿精确位置。

#### 问题 3：如何保留表格中的行列关系？
严禁将表格扁平化为无分隔纯文本！Document IR 对 `block_type == "table"` 节点强制保存**结构化表格载荷 `table_payload`**：
- `caption`：表题或紧邻前置标题；
- `headers`：支持多级表头的二维数组（`List[List[str]]`），并为每列显式解析 `column_units`（单位，如 `分`、`μm`、`万元/年`）与 `temporal_scope`（年份/口径锚点）；
- `rows`：规范化展开合并单元格（`rowspan`/`colspan` 展开同时保留原始 `span` 坐标），每行表示为 `List[CellObj]`，包含 `{row_idx, col_idx, raw_text, normalized_value, unit, is_header, rowspan, colspan}`；
- `footnotes`：绑定紧跟表格的注释块，防止切片时表注脱落（治理 `F_ART_09` 证据碎片化）；
- `markdown_render`：标准 GFM 表格文本快照，供检索与 diff 展示。

#### 问题 4：如何保留原始引用？
建立**文档级引文注册表 `citations[]` + 块级行内锚点 `inline_citations[]`**：
- 解析阶段提取 HTML `<a href>`、Markdown `[text](url)`、脚注 `[^1]`、学术角标 `[1]` 以及中文权威归属模式（《…》、国标号 `GB/T ...`、机构名+年份），存入独立 `citations` 数组（含 `citation_id`, `raw_anchor`, `target_url`, `source_name`, `source_tier_hint`, `char_offset_in_block`）。
- 同步映射至 `source_articles.original_citations` JSONB 字段`【项目冻结基线】`。
- 当执行 `STR_CORE_0008`（证据就近引用）或局部改写时，通过 `citation_id` 强制验证原稿合法引用未被静默丢弃或张冠李戴（防 `E02`/`E03`）。

#### 问题 5：如何保护不能被模型修改的内容（物理冻结块与字节级保护）？
严格落实现有 WP08 冻结基线要求，构建**四级自动冻结识别 + 字节级加密校验机制**`【项目冻结基线】【工程设计建议】`：
1. **自动冻结规则触发器**：扫描全部块，对命中以下任一条件者默认标记 `is_immutable = true` 并写入 `immutable_block_ids`：
   - **合规与法律条款**：免责声明、隐私政策、医疗/金融风险提示、合同价格承诺、监管批准文号；
   - **官方认证与唯一标识**：CNAS/CMA 检测编号、ISO 认证号、教育部/官方文件文号、ISBN/ISSN/专利号、官方网址与联系方式；
   - **客户手工锁定块**：支持通过注释标签 `<!-- geo:freeze --> ... <!-- /geo:freeze -->` 或 UI 勾选锁定任意块；
   - **核心基准数据表（可选只读锁定）**：标记为 `freeze_policy = "numeric_only"` 时仅允许在表头/表注补充口径与年份，严禁改动数据单元格数值。
2. **字节级保护算法**：对每个冻结块的精确原文 UTF-8 字节串计算 `frozen_sha256 = sha256(raw_bytes)`（同时保存规范化去首尾换行哈希 `normalized_sha256` 用于诊断空白误触）。
3. **物理上下文隔离**：送入下游通用 LLM 的槽位 Prompt 仅开放可编辑 `target_block_ids` 文本，冻结块仅作为**只读上下文片段（带 `[FROZEN_DO_NOT_EDIT]` 围栏）**或直接不开放替换槽位；回写合成新版本时**程序端强制直接沿用原始冻结块字节**，并在 WP13 门控中二次比对 `sha256(new_block_bytes) == frozen_sha256`，哪怕发生 1 字节篡改即刻触发 `ERR_FROZEN_BLOCK_MUTATED` 拦截。

#### 问题 6：如何通过块 ID 实现局部编辑？
采用**“补丁代数（Block-Patch Algebra）”**替代全文生成：
- 任何优化执行均限定为作用于 Document IR 的原子操作集合：`replace_block(block_id, new_text)`、`insert_after(anchor_block_id, new_block)`、`insert_before(anchor_block_id, new_block)`、`update_table_header(block_id, col_idx, new_header)`、`append_section(parent_section_id, blocks)`。
- 禁止生成层直接输出整篇新 Markdown；合成器（Assembler）在内存中对 `DocumentIR` 执行补丁验证（确认 `target_block_id not in immutable_block_ids`、确认单块与全局 `edit_ratio` 不超限）后再渲染为新版 `article_versions.content_markdown` 并生成结构化 `diff_from_parent`。

#### 问题 7：如何在文章修改后继续追踪原始段落（跨版本段落血缘追踪）？
在 `DocumentIR` 每个块中引入**跨版本持久化血缘字段 `lineage`**：
- `origin_block_id`：指向 `v0` 原稿中最初对应的 `block_id`（新插入块标记 `origin_block_id = null`, `created_by_strategy_id = "STR_CORE_0004"`）；
- `parent_version_block_ids`：列表类型，记录由上一版本哪一个或多个块演化而来（支持 1→1 替换、1→N 拆分、N→1 合并）；
- `transform_op`：`UNCHANGED | MODIFIED | SPLIT_FROM | MERGED_FROM | INSERTED | REORDERED`；
- `content_simhash64` / `text_sha256`：支持人工在审校台自由编辑 Markdown（`origin_type = 'human_edited'`）后，通过“精确哈希匹配 → Myers/Difflib 行对齐 → 字符 3-gram Jaccard 匈牙利匹配（阈值 ≥ 0.45）”三阶段自动重建跨版本块级血缘，并写入 `article_versions.diff_from_parent` 与 `lineage_edges`。

---

### 1.5 统一 Document IR 数据结构与完整 JSON 示例

> **兼容性说明**`【工程设计建议】`：本 `DocumentIR v1.0` 严格作为 `9B-1` 契约 1（`ArticleSnapshot`）中 `blocks` 与 `structured_meta` 的超集规范——`blocks[]` 保留 `block_id`、`heading_path`、`text` 三项既有核心字段，增量补充 `block_type`、`parent_block_id`、`source_span`、`is_immutable`、`frozen_sha256`、`table_payload`、`inline_citations` 与 `lineage`，**零破坏已有契约与测试**。

#### 1. 核心数据模型定义（Pydantic v2 风格 Schema 概要）

```python
# 仅作结构契约定义（WP08 src/geo/document_processing/ir.py 规范）
class SourceSpan(BaseModel):
    start_byte: int          # UTF-8 原始字节起始偏移（含）
    end_byte: int            # UTF-8 原始字节结束偏移（不含）
    start_line: int          # 1-based 起始行号
    end_line: int            # 1-based 结束行号

class BlockLineage(BaseModel):
    origin_block_id: str | None = None
    parent_version_block_ids: list[str] = []
    transform_op: Literal["ORIGINAL", "UNCHANGED", "MODIFIED", "INSERTED", "SPLIT_FROM", "MERGED_FROM", "REORDERED"] = "ORIGINAL"
    created_by_strategy_id: str | None = None

class TableCell(BaseModel):
    row_idx: int
    col_idx: int
    text: str
    is_header: bool = False
    rowspan: int = 1
    colspan: int = 1
    unit: str | None = None

class TablePayload(BaseModel):
    caption: str | None = None
    column_headers: list[str]
    column_units: list[str | None]
    rows: list[list[TableCell]]
    footnotes: list[str] = []

class DocumentBlock(BaseModel):
    block_id: str                    # 版本内唯一，如 "B0", "B1"
    order_index: int                 # 线性阅读序 0, 1, 2...
    block_type: Literal[
        "title", "heading", "paragraph", "table", "list",
        "faq_item", "blockquote", "figure_caption", "code", "footnote", "metadata"
    ]
    heading_level: int | None = None # 1..6（仅 heading/title）
    heading_path: str                # 向后兼容 9B-1 字符串格式，如 "H1:标题 > H2:小节"
    heading_breadcrumbs: list[str]   # 结构化面包屑列表
    parent_block_id: str | None = None
    text: str                        # 纯文本/Markdown 语义载荷
    raw_bytes_sha256: str            # 原文精确 UTF-8 字节 SHA-256
    source_span: SourceSpan
    is_immutable: bool = False       # 是否物理冻结块
    freeze_reason: str | None = None # 如 "compliance_clause" | "cert_id" | "user_locked"
    table_payload: TablePayload | None = None
    inline_citation_ids: list[str] = []
    lineage: BlockLineage = BlockLineage()

class DocumentIR(BaseModel):
    ir_version: Literal["1.0"] = "1.0"
    source_article_id: str
    version_num: int
    source_format: Literal["html", "markdown", "plain_text", "pdf_extracted"]
    content_sha256: str
    char_count: int
    blocks: list[DocumentBlock]
    immutable_block_ids: list[str]
    citations: list[dict]            # 规范化引文表
    ax_audit: dict                   # AX 体检摘要（对齐 9B-1 契约 1）
```

#### 2. 完整统一 Document IR JSON 示例（演示数据）

```json
{
  "ir_version": "1.0",
  "source_article_id": "550e8400-e29b-41d4-a716-446655440101",
  "version_num": 0,
  "source_format": "html",
  "content_sha256": "9c2e8a41f7b0d3e5a6c1b2d4e8f0a1b3c5d7e9f1a2b4c6d8e0f2a4b6c8d0e2f4",
  "char_count": 312,
  "immutable_block_ids": ["B2"],
  "blocks": [
    {
      "block_id": "B0",
      "order_index": 0,
      "block_type": "title",
      "heading_level": 1,
      "heading_path": "H1:高精度激光位移传感器自动化产线选型实战",
      "heading_breadcrumbs": ["H1:高精度激光位移传感器自动化产线选型实战"],
      "parent_block_id": null,
      "text": "高精度激光位移传感器自动化产线选型实战",
      "raw_bytes_sha256": "a1b2c3d4e5f60718293a4b5c6d7e8f9011223344556677889900aabbccddeeff",
      "source_span": {"start_byte": 0, "end_byte": 63, "start_line": 1, "end_line": 1},
      "is_immutable": false,
      "freeze_reason": null,
      "table_payload": null,
      "inline_citation_ids": [],
      "lineage": {"origin_block_id": "B0", "parent_version_block_ids": [], "transform_op": "ORIGINAL", "created_by_strategy_id": null}
    },
    {
      "block_id": "B1",
      "order_index": 1,
      "block_type": "paragraph",
      "heading_level": null,
      "heading_path": "H1:高精度激光位移传感器自动化产线选型实战",
      "heading_breadcrumbs": ["H1:高精度激光位移传感器自动化产线选型实战"],
      "parent_block_id": "B0",
      "text": "在精密锂电与半导体检测产线中，选型激光位移传感器需要重点关注重复精度、采样频率与被测表面材质。它在高温与高反光工况下往往表现差异显著。",
      "raw_bytes_sha256": "11223344556677889900aabbccddeeffa1b2c3d4e5f60718293a4b5c6d7e8f90",
      "source_span": {"start_byte": 65, "end_byte": 266, "start_line": 3, "end_line": 3},
      "is_immutable": false,
      "freeze_reason": null,
      "table_payload": null,
      "inline_citation_ids": [],
      "lineage": {"origin_block_id": "B1", "parent_version_block_ids": [], "transform_op": "ORIGINAL", "created_by_strategy_id": null}
    },
    {
      "block_id": "B2",
      "order_index": 2,
      "block_type": "paragraph",
      "heading_level": null,
      "heading_path": "H1:高精度激光位移传感器自动化产线选型实战 > H2:官方检定声明",
      "heading_breadcrumbs": ["H1:高精度激光位移传感器自动化产线选型实战", "H2:官方检定声明"],
      "parent_block_id": "B0",
      "text": "申通测控 LD-500 经 CNAS 认可实验室（证书编号：L12345，检测日期：2026-09-15）实测，在 25℃ 标准白陶瓷靶面下重复精度为 ±0.5 μm。[1]",
      "raw_bytes_sha256": "ffeeddccbbaa009988776655443322110f9e8d7c6b5a4938271605f4e3d2c1b0",
      "source_span": {"start_byte": 268, "end_byte": 438, "start_line": 5, "end_line": 5},
      "is_immutable": true,
      "freeze_reason": "cert_id_and_official_test_claim",
      "table_payload": null,
      "inline_citation_ids": ["CIT_01"],
      "lineage": {"origin_block_id": "B2", "parent_version_block_ids": [], "transform_op": "ORIGINAL", "created_by_strategy_id": null}
    },
    {
      "block_id": "B3",
      "order_index": 3,
      "block_type": "table",
      "heading_level": null,
      "heading_path": "H1:高精度激光位移传感器自动化产线选型实战 > H2:核心型号参数",
      "heading_breadcrumbs": ["H1:高精度激光位移传感器自动化产线选型实战", "H2:核心型号参数"],
      "parent_block_id": "B0",
      "text": "| 型号 | 量程(mm) | 重复精度(μm) | 采样频率(kHz) |\n| --- | --- | --- | --- |\n| LD-500 | 50 | ±0.5 | 50 |",
      "raw_bytes_sha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
      "source_span": {"start_byte": 440, "end_byte": 560, "start_line": 7, "end_line": 9},
      "is_immutable": false,
      "freeze_reason": null,
      "table_payload": {
        "caption": "核心型号参数表",
        "column_headers": ["型号", "量程(mm)", "重复精度(μm)", "采样频率(kHz)"],
        "column_units": [null, "mm", "μm", "kHz"],
        "rows": [
          [
            {"row_idx": 0, "col_idx": 0, "text": "LD-500", "is_header": false, "rowspan": 1, "colspan": 1, "unit": null},
            {"row_idx": 0, "col_idx": 1, "text": "50", "is_header": false, "rowspan": 1, "colspan": 1, "unit": "mm"},
            {"row_idx": 0, "col_idx": 2, "text": "±0.5", "is_header": false, "rowspan": 1, "colspan": 1, "unit": "μm"},
            {"row_idx": 0, "col_idx": 3, "text": "50", "is_header": false, "rowspan": 1, "colspan": 1, "unit": "kHz"}
          ]
        ],
        "footnotes": ["测试条件：25℃ 恒温标准白陶瓷靶面"]
      },
      "inline_citation_ids": [],
      "lineage": {"origin_block_id": "B3", "parent_version_block_ids": [], "transform_op": "ORIGINAL", "created_by_strategy_id": null}
    }
  ],
  "citations": [
    {
      "citation_id": "CIT_01",
      "raw_anchor": "[1]",
      "source_name": "CNAS认可实验室检测报告 L12345",
      "target_url": "https://example.com/reports/L12345.pdf",
      "source_tier_hint": "A"
    }
  ],
  "ax_audit": {
    "http_status": 200,
    "static_text_completeness": 0.96,
    "js_render_required": false,
    "robots_allowed": true,
    "semantic_tag_ratio": 0.78
  }
}
```

---

## 第二章 文章特征工程

### 2.1 既有 20 项冻结特征逐项审计（基线核对与结构缺陷暴露）

经核对 `01_通用GEO总架构与技术基线全书_V1.0.md`（`9B-3` 第二章 2.3 节），冻结基线共定义了 **20 项初始特征**（16 项原文静态 `F_ART_01`–`F_ART_16` + 2 项查询对齐 `F_QRY_01`–`F_QRY_02` + 1 项技术可读性 `F_AX_01` + 1 项 PIT 动态证据组 `F_EV_DIR`）`【项目冻结基线】`。

#### 关键基线审计发现（4 项必须显式声明的工程缺口）

| 审计项 | 原始冻结方案 | 发现的问题 | 新证据 / 工程依据 | 修改建议 | 修改成本 | 兼容性影响 | 是否需实验确认 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **AUD-F1：`F_EV_DIR` 标量/向量类型冲突** | `9B-3` §2.3 将 12 维 PIT 证据（4 维 `e_dir` + 8 维 `e_ctx`）合并为 1 行 `F_EV_DIR` 凑成 20 项特征 | `9B-2` `feature_values.numeric_value` 为单标量 `DOUBLE PRECISION`，无法直接存入 12 维向量；且 `e_dir`（方向 `+1`）与 `e_ctx`（方向 `0`）不能共享单一 `direction_sign` | `9B-2` DDL 核查；`9B-1` 契约 3 已将 `e_dir`(4 维) 与 `e_ctx`(8 维) 拆开 | 在 `feature_manifest_v1.json` 保留逻辑分组名 `F_EV_DIR`，但在 `feature_registry` 与 `feature_values` 中按标准标量展开为 `F_EV_DIR_01`–`04`（`direction_sign = +1`）与 `F_EV_CTX_01`–`08`（`direction_sign = 0`），并允许 `F_EV_DIR_02 (eb_ci_lo)` 单独供方案零消费 | 极低（配置与注册表展开，0.5 人日） | **完全向后兼容**（逻辑 20 项映射为 31 标量存储槽，无需改数据库表结构） | 否（纯工程类型一致性修复） |
| **AUD-F2：WP06 真实 Embedding 尚未验收的冷启动降级缺口** | `F_ART_01` 依赖冻结 `gte-multilingual-base`；`F_QRY_01` 依赖 BM25+向量 RRF；`F_QRY_02` 依赖 `bge-reranker-v2-m3`；`F_ART_16` 依赖闭卷核验模型 | 当前工程进度 WP06 为 `PARTIALLY_IMPLEMENTED`（仅模拟 Embedding，真实模型未验收），直接硬依赖本地 GPU 模型会阻塞 WP08 单测与无 GPU CI | 当前真实工程进度报告（111 项测试基于模拟 Embedding） | 在 WP08 实现 **Tier-0 纯 CPU 确定性降级通道**（`F_ART_01`/`F_QRY_01`/`F_QRY_02`/`F_ART_16` 在无真实模型时提供 BM25/规则/Mock 降级值并打标 `computation_mode = "cpu_fallback" | "neural_verified"`），严禁把降级值静默混入正式训练特征快照 | 低（1 人日） | 向后兼容（符合 WP08 失败替代方案） | 是（真实模型上线后须验证新旧特征分布 PSI） |
| **AUD-F3：缺失关键风险与可读性护栏特征** | 原始 20 项侧重正向结构与事实覆盖，缺少“营销夸张词/绝对化表达密度”“裸事实无来源断言率”“页面自然流量资产档位”的显式特征 ID | Xu et al. (2026) VCR 机制证实营销夸张修辞招致生成式引擎降权惩罚`【原始论文证据】`；SearchPilot/Omio 负例表明高流量页盲加摘要框致自然流量跌 6.5%`【真实平台实验】`；而 `9B-3` 方案零第 6 步与 `STR_02` 禁用条件隐式依赖“高自然流量页”，却未在 20 特征中定义对应特征 ID | `arXiv:2608.11390` (VCR); `arXiv:2610.15033` (Chen & Koudas 2026); `9B-3` §3.2 `STR_02` 与 §5.1 第 6 步 | 保留原始 20 项不动，通过 `feature_registry` 插件机制新增高优先级候选特征（如 `F_RSK_01` 营销绝对化词密度、`F_FACT_02` 无来源断言占比、`F_HIST_01` 历史自然流量资产档位、`F_EXT_01` 数值与条件绑定率），其中极低成本纯规则项建议经审核后纳入 `v1.1` 插件集 | 低（纯规则 1–2 人日） | 完全向后兼容（走 `FeatureExtractorPlugin` 接口，不破坏 `feature_manifest_v1.json` 冻结基线） | 是（需在 30 篇盲测集与首轮试点验证判别力） |
| **AUD-F4：特征作用域归属未在表结构显式区分** | `feature_values` 仅按 `(feature_id, source_article_id, feature_version, as_of_ts)` 唯一约束 | `F_QRY_01/02` 依赖 `query_cluster_id`，`F_EV_DIR/CTX` 依赖 `(strategy_id, platform_id, surface_type)`，若只按 `source_article_id` 设唯一键，同文章多查询/多平台会主键冲突！ | `9B-2` `feature_values` DDL 核查；`9B-3` §2.2 五类来源划分 | 在 `feature_values` 增加可选作用域哈希键 `scope_key TEXT NOT NULL DEFAULT 'article'`（文章级为 `'article'`，查询级为 `'q:{query_cluster_id}'`，策略平台级为 `'s:{sid}:p:{pid}:u:{surface}'`）并更新唯一索引，避免主键碰撞 | 低（1 个 Alembic 迁移） | 需新增 1 列默认值 `'article'`，对已有文章级查询 100% 兼容 | 否（数据库主键约束工程缺陷修复） |

---

### 2.2 特征五大作用域严格切分与防未来泄漏（严禁结果泄漏）

结合特征工程与因果推断规范，任何进入 WP08–WP10 的变量必须严格归属以下 **5 个互斥作用域**，并在代码与数据库层实施硬物理边界隔离`【工程设计建议】`：

1. **文章自身静态特征（Article-Intrinsic Features, `scope = article`）**：仅依赖文章快照 $d_0$ 及发布前既有页面元数据（如标题树、段落长度、实体覆率、表格结构、裸代词率、夸张词密度）。决定时刻 $t_0$ 之前 100% 确定可用。
2. **查询条件交互特征（Query-Article Interaction Features, `scope = article × query_cluster`）**：由文章 $d_0$ 与目标问题簇 $Q$（主问 + Fan-Out 子问）交互计算（如 BM25、RRF 匹配分、Fan-Out 最差 20% 子问重排分、意图匹配度）。
3. **目标平台与载体上下文特征（Platform & Surface Context Features, `scope = platform × surface`）**：描述目标平台当前技术/生态状态（如金丝雀漂移状态 `canary_drift_status`、平台联网倾向先验、访问端 `consumer_app/consumer_web/api`、载体类型）。注意：遵循 `9B-3` §7.1 纪律，未来训练模型时禁止把 `platform_id`/`brand_id` 原始 ID 当作静态特征死记捷径`【项目冻结基线】`。
4. **严格截断的历史反馈与策略证据特征（Point-in-Time Historical Feedback Features, `scope = article/strategy × platform × surface, as_of <= t_0`）**：仅允许聚合 `available_at <= decided_at`（严格小于等于决策时刻）的历史观测（如历史提及率、历史引用率、策略 12 维 PIT 证据、历史策略失败率、时间衰减因子、原稿发布时长）。
5. **结果标签（Outcome Labels, `available_at > decided_at` — 严禁入特征向量！）**：优化稿生成后的实际 Diff、`edit_ratio`、门控结果、T+7/14/30 的引用率/提及率/推荐顺位/自然点击变化与因果增量 $\Delta Y$。**任何结果标签或衍生自未来事件窗口的统计量，一旦流入决策前特征矩阵，即构成致命目标泄漏（Target Leakage）。**

---

### 2.3 原始 20 项冻结特征 + 7 大类新增候选特征完整 19 列字典

> **阅读说明**：依据 Chen & Koudas (2026, `arXiv:2610.15033`) 同站表面特征仅占 2.8% 方差、检索排位占 32% 方差的实证警示`【原始论文证据】`，以及 Tao et al. (2026, `arXiv:2607.15771`) 跨源出现频次、内容契合度与时效半衰期（39/68 天）的中文大样本实证`【原始论文证据】`，本节对全部 **20 项冻结基线特征**与精选 **28 项新增高价值候选特征**（完整覆盖任务书要求的 7 大类，剔除冗余伪特征）逐一给出全部 **19 项工程与数学属性**，无任何空单元格（独立复用版见 [附录A](file:///e:/RAG/phase10/appendices/附录A_原始20项特征审计表.md) 与 [附录B](file:///e:/RAG/phase10/appendices/附录B_新增候选特征字典.md)）。

#### 表 2-1：既有 20 项冻结基线特征全量 19 列审计规格表（保留原始 ID）

| 特征ID | 中文名称 | 英文名称 | 数学定义 | 输入数据 | 输出类型 | 取值范围 | 计算公式 | 推荐算法 | 正负方向 | 是否归一化 | 缺失值处理 | 时间可用性 | 对应策略 | 文献来源 | 已有实验证据 | 计算开销 | 首版进入 | 待验证问题 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `F_ART_01` | 行业主题原型匹配 | Industry Prototype Cosine Similarity | 文章全文向量与目标行业标准原型向量的余弦相似度 | Document IR 全文、行业原型向量 $\mathbf{v}_{\text{ind}}$ | `float` | $[-1, 1]$ | $\cos(\mathbf{v}(d_0), \mathbf{v}_{\text{ind}})$ | `gte-multilingual-base` / `BGE-M3`（无模型时 TF-IDF 降级） | `0`（上下文特征） | 否（余弦自带尺度） | 无行业原型时填 `NaN` + 掩码 `0` | 决策前（$t_0$） | `STR_11`, `STR_15`, 重选主题门控 | `9B-3` §2.3；Chen et al. (2024) BGE-M3 | `【项目冻结基线】`；真实中文 GEO 判别力待验 | 低（GPU 5–15ms / CPU 降级 <5ms） | **是**（支持 CPU 降级） | 行业原型向量如何定期更新以防领域漂移 |
| `F_ART_02` | 文章体裁分类 | Article Genre Category | 将文章映射至 6 类体裁枚举：评测/教程/白皮书/参数页/新闻/问答（另含法律/叙事排异标记） | 标题、结构特征、体裁关键词 | `enum / int` | $\{0,1,2,3,4,5\}$ | $\arg\max_{g} S_{\text{rule}}(d_0, g)$ | 确定性规则打分 + 轻量正则分类器 | `0`（分类特征） | 否（One-Hot/类别编码） | 默认归为 `0`（通用文章）并标记低置信 | 决策前（$t_0$） | 全部策略适用/禁用谓词 | `9B-3` §2.3；Aggarwal et al. (KDD 2024) 分领域异质性 | `【原始论文证据】` 策略效果跨领域显著异质 | 极低（CPU <1ms） | **是** | 混合体裁长文（如评测+教程）是否需改多标签 |
| `F_ART_03` | 标题与首屏实体覆盖率 | Title & Lead Entity Coverage | 核心品牌/产品实体（含标准别名）在 Title/H1 与首段覆盖的比例 | 标题块、首段块、品牌/产品实体词典 $\mathcal{E}$ | `float` | $[0, 1]$ | $\frac{\lvert \mathcal{E}_{\text{hit}}(\text{H1}\cup\text{Lead}) \rvert}{\max(1, \lvert \mathcal{E}_{\text{core}} \rvert)}$ | 实体别名词典 + AC 自动机 / 正则匹配 | `+1`（过低需补，防堆砌） | 否（天然 $[0,1]$） | 未配置实体词典时填 `NaN` 并触发警告 | 决策前（$t_0$） | `STR_09`, `STR_11` | `9B-3` §2.3；Kim et al. (KDD 2026) SAGEO Arena | `【原始论文证据】` 标题/首屏实体强影响首阶段 BM25 召回 | 极低（CPU <1ms） | **是** | 高覆盖与关键词堆砌（Aggarwal −8.3%）的拐点阈值 |
| `F_ART_04` | 实词信息密度 | Content Word Density | 去除中文停用词与标点后的独立实词数与总词数之比（Type-Token 信息密度变体） | Document IR 正文文本 | `float` | $[0, 1]$ | $\frac{\lvert \text{Unique}(\text{ContentWords}(d_0)) \rvert}{\max(1, \lvert \text{Tokens}(d_0) \rvert)}$ | `jieba` 分词 + 停用词表过滤 | `+1`（过高过低均有边界） | 否（天然 $[0,1]$） | 空文本返回 `0.0` | 决策前（$t_0$） | `STR_02`, `STR_13`, 冗余压缩 | `9B-3` §2.3；Shannon 信息密度启发式 | `【间接证据】` 尚无中文真实平台独立消融 | 极低（CPU 2–5ms） | **是** | 长文本长度惩罚效应（TTR 随字数下降，建议附长度归一化 MATTR 检验） |
| `F_ART_05` | 原子事实声明密度 | Atomic Factual Claim Density | 每千字包含的可核验客观断言（含数值/日期/机构/因果/规格）数量 | Document IR 正文分句 | `float` | $[0, +\infty)$ | $\frac{1000 \cdot N_{\text{claim}}(d_0)}{\max(1, L_{\text{char}}(d_0))}$ | 中文分句 + 客观断言句式/实体数值正则（二期可升级轻量分类器） | `+1` | **是**（Log1p 或分位截断至 $[0,1]$） | 短文（<50 字）标记低置信但正常计算 | 决策前（$t_0$） | `STR_13`, `STR_06` | `9B-3` §2.3；Min et al. (EMNLP 2023) FActScore | `【间接证据】` 事实密度与高可信归因正相关，需防虚构事实 | 低（CPU 3–8ms） | **是** | 正则提取相对 LLM 原子拆解在中文上的召回率与误报率 |
| `F_ART_06` | 精确量化数值密度 | Quantitative Metric Density | 每千字含显式计量单位/百分比/区间/年份规格的量化数据密度 | Document IR 正文与表格 | `float` | $[0, +\infty)$ | $\frac{1000 \cdot N_{\text{num\_unit}}(d_0)}{\max(1, L_{\text{char}}(d_0))}$ | 中文数字+计量单位/百分号/容差（`±`）正则 | `+1` | **是**（$\min(1, x / P_{95})$） | 无数值返回 `0.0` | 决策前（$t_0$） | `STR_04`, `STR_06`, `STR_07`, `STR_13` | Aggarwal et al. (KDD 2024) Statistics Addition (+30.6% PAWC) | `【原始论文证据】` 英文模拟正向；`LIVE-GEO` (2026) 警示无源假统计会被核验否决 | 极低（CPU <2ms） | **是** | 区分“真实授权量化数”与“无源估算数”的自动过滤精度 |
| `F_ART_07` | 权威出处显式标注率 | Authoritative Source Attribution Rate | 客观断言句中显式附带 A/B 级权威机构、国标/论文、官方链接或检测报告出处的比例 | 断言句集合、`citations[]`、权威机构/域名等级表 | `float` | $[0, 1]$ | $\frac{N_{\text{claim\_with\_tierAB\_src}}(d_0)}{\max(1, N_{\text{claim}}(d_0))}$ | 句内出处正则 + 链接域名权威等级映射 | `+1` | 否（天然 $[0,1]$） | 无客观断言时返回 `NaN`（不误作 `0`） | 决策前（$t_0$） | `STR_08`, `STR_13` | Aggarwal et al. (KDD 2024) Cite Sources (+27.5% PAWC); `T/CAPT 026—2026` | `【原始论文证据】` 模拟检索与归因中正向；真实多平台效果待验 | 极低（CPU 2ms） | **是** | 中文“权威机构词表”跨行业覆盖完整性 |
| `F_ART_08` | 首段结论前置标志 | Lead Direct Answer Flag | 首段（前 250 字或首 2 块）是否直接给出面向主问题的核心结论 | 首段块、主问题 $q$（可选） | `int (binary)` | $\{0, 1\}$ | $\mathbb{I}[\text{IsDirectConclusion}(\text{Lead}_{250}, q)]$ | 首段位置切片 + 结论句式/实体-结论对齐规则（辅以 BM25 重合） | `+1` | 否 | 文档 <100 字返回 `1`（视作单段直出） | 决策前（$t_0$） | `STR_01`, `STR_02` | Liu et al. (TACL 2024) Lost in the Middle; CNGEO (2026) 结构化摘要 | `【原始论文证据】` 首位注意力偏置显著；真实页面点击率护栏待验 | 极低（CPU 1–2ms） | **是** | 250 字截断阈值在不同文体/平台摘要窗口上的灵敏度 |
| `F_ART_09` | 证据碎片化指数 | Evidence Fragmentation Index | 同主题核心数值、适用前提条件与权威出处分散在不同段落的归一化距离 | 实体/数值/条件/出处所在块索引 | `float` | $[0, 1]$ | $\frac{1}{\lvert \mathcal{G} \rvert}\sum_{g \in \mathcal{G}} \min\!\left(1, \frac{\max_{i,j \in g}\lvert \text{pos}_i - \text{pos}_j \rvert}{D_{\text{norm}}}\right)$（$D_{\text{norm}}=5$ 段） | 同实体共现跨段距离计算 | **`-1`**（越低越好；入模可正向化为 `1 - F_ART_09`） | 否（已截断至 $[0,1]$） | 无多组件证据簇时填 `0.0` | 决策前（$t_0$） | `STR_06`, `STR_08` | Aloteibi (*Information* 2026, `R-80`) Evidence Fragmentation | `【原始论文证据】` 证据跨段分散导致 RAG 召回显著暴跌（0.471） | 低（CPU 3–5ms） | **是** | 跨段实体共指仅靠词面匹配在代词多时会漏检 |
| `F_ART_10` | 标题层级完整度 | Heading Hierarchy Integrity | H1–H3 树结构合规性（无跳级、每 600–800 字有合理小标题）与标题含核心问题词比例的加权和 | `blocks[]` 标题树、核心查询词 | `float` | $[0, 1]$ | $0.5 \cdot S_{\text{tree\_valid}} + 0.5 \cdot S_{\text{heading\_kw\_cov}}$ | IR 标题树深度遍历 + 跳级检测 + 词面覆盖 | `+1` | 否（天然 $[0,1]$） | 纯短文（<400 字）无 H2 时按单层满分 `1.0` | 决策前（$t_0$） | `STR_11` | `9B-3` §2.3；SAGEO Arena (KDD 2026) 结构字段效应 | `【原始论文证据】` 结构化标题增强切片面包屑与检索召回 | 极低（CPU <1ms） | **是** | 修改已有高流量页 H1 对传统 SEO 的潜在负向影响 |
| `F_ART_11` | 结构化参数表格存在与规整度 | Structured Spec Table Quality | 原生 Markdown/HTML 表格存在性、行列完整性及含明确单位列头的比例 | `blocks[]` 中 `table_payload` | `float` | $[0, 1]$ | $\mathbb{I}[N_{\text{tbl}}>0]\cdot(0.4 + 0.3\,R_{\text{wellformed}} + 0.3\,R_{\text{unit\_hdr}})$ | Document IR `table_payload` 解析 | `+1` | 否（天然 $[0,1]$） | 无表格返回 `0.0` | 决策前（$t_0$） | `STR_04`, `STR_14` | `9B-3` §2.3；LIVE-GEO (2026) CORE 结构优先策略 | `【真实平台实验】` 结构化产品参数在实网 Top-1 表现突出 | 极低（CPU <1ms） | **是** | 非对比类叙事文不应因 `F_ART_11=0` 强行插表 |
| `F_ART_12` | 问答结构存在标志 | Explicit FAQ / Q&A Flag | 文档是否包含显式 FAQ 区块或问句小标题（**纯观测，不预设正向**） | 标题块、FAQ 块、Schema `FAQPage` | `int (binary)` | $\{0, 1\}$ | $\mathbb{I}[N_{\text{faq\_block}} > 0 \lor N_{\text{q\_heading}} \ge 2]$ | 问号/疑问词标题正则 + DOM `<details>`/`FAQPage` 检测 | **`0`（严禁预设 `+1`）** | 否 | 无问答返回 `0` | 决策前（$t_0$） | `STR_03` | Chen & Koudas (2026, `arXiv:2610.15033`) | `【存在争议】` 同站内单独加空壳 FAQ 对引用方差解释极低（表面特征合计仅 2.8%） | 极低（CPU <1ms） | **是** | 需区分“高独家事实问答”与“模板空壳 FAQ” |
| `F_ART_13` | 时效与年份显式锚定率 | Temporal & Year Anchor Rate | 含时效敏感数值的段落/表格切片中，同切片内显式包含精确年份或时间口径的比例 | 含时效敏感数值的块集合 $\mathcal{B}_{\text{temp}}$ | `float` | $[0, 1]$ | $\frac{\lvert \{b \in \mathcal{B}_{\text{temp}} : \text{HasYearOrPeriod}(b)\} \rvert}{\max(1, \lvert \mathcal{B}_{\text{temp}} \rvert)}$ | 数值块过滤 + 年份/时间口径正则（如 `2025年`/`2026Q3`/`截至...`） | `+1` | 否（天然 $[0,1]$） | 不含时效敏感数值时返回 `1.0`（无需锚定） | 决策前（$t_0$） | `STR_07` | Tao et al. (2026, `arXiv:2607.15771`) 时效半衰期 39/68 天 | `【真实平台实验】` 中文引擎对时效性显著敏感（尤其高时效查询） | 极低（CPU 1ms） | **是** | 区分“真实数据年份”与“虚假刷最新年份”（防 `E05`） |
| `F_ART_14` | 段间语义冗余与模板噪声比 | Inter-Paragraph Redundancy & Boilerplate Ratio | 段落间 N-gram 重合度与页眉/页脚/导流模板噪声字符占比之和（截断至 1） | `blocks[]` 文本 + Trafilatura 去噪对照 | `float` | $[0, 1]$ | $\min(1, 0.5\,R_{\text{ngram\_dup}} + 0.5\,R_{\text{boilerplate}})$ | 字符 5-gram Jaccard / MinHash + Trafilatura 噪声比 | **`-1`**（越低越好） | 否（天然 $[0,1]$） | 单段文章返回 `0.0` | 决策前（$t_0$） | `STR_11`, 冗余压缩（扩展） | `9B-3` §2.3；RAG 上下文噪声退化研究 | `【间接证据】` 模板噪声挤占检索窗口与注意力预算 | 低（CPU 3–8ms） | **是** | 法律/参数重复引用不应被误判为冗余噪声 |
| `F_ART_15` | 段落语义自包含度 | Paragraph Self-Containedness | 扣除段首裸代词（“它/该方案/上述产品/后者”）无本段实体锚定的指代断裂段占比 | `blocks[]` 正文段落 | `float` | $[0, 1]$ | $1 - \frac{N_{\text{dangling\_anaphora\_para}}}{\max(1, N_{\text{para}})}$ | 段首 30 字裸代词正则 + 本段核心实体存在校验 | `+1` | 否（天然 $[0,1]$） | 无正文段落返回 `1.0` | 决策前（$t_0$） | `STR_10` | Günther et al. (2024) Late Chunking; CNGEO (2026) 段落自足性 | `【间接证据】` 切块丢失上文指代会显著降低稠密检索与抽取质量 | 极低（CPU 1–2ms） | **是** | 中文零指代（省略主语）单靠显式代词正则存在漏检 |
| `F_ART_16` | 闭卷事实可支撑比例 | Closed-Book Fact Support Ratio | 原稿客观断言被租户当前有效 `factual_claims`（`valid_period @> t_0`）直接支撑的比例 | 原稿断言集合、PG 18 `factual_claims`（PIT 截断） | `float` | $[0, 1]$ | $\frac{\lvert \{c \in \mathcal{C}(d_0) : \text{Supported}(c, K_{t_0})\} \rvert}{\max(1, \lvert \mathcal{C}(d_0) \rvert)}$ | 首版：实体+数值精确比对 + BM25；GPU 验收后升级闭卷 MiniCheck/FaStFact | `+1` | 否（天然 $[0,1]$） | 知识库为空时返回 `NaN`（触发补料诊断，严禁冒充 `1.0`） | 决策前（严格 `valid_period @> t_0`） | `STR_17`, `STR_13`, `REQUEST_MISSING_FACTS` | Tang et al. (EMNLP 2024) MiniCheck; Wan et al. (EMNLP 2025) FaStFact; `T/CAPT 026—2026` | `【原始论文证据】` 英文 MiniCheck 达 GPT-4 级核验精度；中文陷阱精度待测（`GEO-032`） | 中（CPU 规则 10ms / 本地 GPU NLI 200–600ms） | **是**（首版规则+数值核验，WP13 接 NLI） | 中文隐式量词与跨段级联冲突（`EditPropBench`）检测精度 |
| `F_QRY_01` | 标题-主问题检索对齐分 | Title-Query Hybrid Retrieval Score | 标题与核心段对主问题 $q$ 的混合检索相关性初分 | 标题+首段、主问题 $q$ | `float` | $[0, 1]$ | $\text{Norm}(\text{RRF}(\text{BM25}(q, d_{\text{core}}), \cos(\mathbf{v}(q), \mathbf{v}(d_{\text{core}}))))$ | PG BM25 + BGE-M3 RRF（WP06 真实模型未验收前降级为纯 BM25 归一化） | `+1` | 是（单调压至 $[0,1]$） | 无主问题 $q$ 时填 `NaN` | 决策前（$t_0$） | `STR_09`, `STR_11`, `STR_01` | Chen & Koudas (2026) 检索排位占 32% 方差; SAGEO Arena (KDD 2026) | `【原始论文证据】` 检索对齐是进入生成池的第一强因子 | 低（CPU BM25 <5ms / GPU 20ms） | **是**（支持 BM25 降级） | WP06 真实向量验收后 RRF 与真网召回相关性 $\rho_{2,3}$ |
| `F_QRY_02` | Fan-Out 最差 20% 子问重排分 | Worst-20% Query Fan-Out Rerank Score | 原稿切片在代理衍生子问簇 $\mathcal{Q}_c$ 中得分最低的 20% 子问重排均值 | 文档切片、Fan-Out 子问列表 $\mathcal{Q}_c$ | `float` | $[0, 1]$ | $\frac{1}{\lceil 0.2\lvert\mathcal{Q}_c\rvert\rceil}\sum_{q' \in \text{Bottom20\%}} \max_{c \in d_0} R(q', c)$ | 本地 `bge-reranker-v2-m3`（无 GPU 时降级为 BM25 子问覆盖均值） | `+1` | 否（Sigmoid 概率输出 $[0,1]$） | 无 Fan-Out 子问时退回 `F_QRY_01` | 决策前（$t_0$） | `STR_12`, `STR_03` | Terra & Cortiz (2026, `arXiv:2612.03698`) Query Fan-Out; Chen & Koudas (2026) | `【原始论文证据】` 真实引擎大量依赖衍生子查询召回 | 中（本地 GPU 80–250ms / CPU 降级 10ms） | **是**（支持 BM25 降级） | 代理生成的 Fan-Out 子问与国产平台内部子问重合度 |
| `F_AX_01` | 代理技术可读性（AX）综合标志 | Agent Experience Accessibility Flag | 页面满足 HTTP 200、无 `robots`/AI 爬虫拦截且静态 HTML 具备核心正文完整性 | 原始 HTTP 响应、robots 规则、HTML 静态正文比 | `int (binary)` | $\{0, 1\}$ | $\mathbb{I}[\text{HTTP}=200 \land \text{RobotsOK} \land R_{\text{static}} \ge 0.70]$ | HTTP 探针 + `robots.txt` 解析 + 静态正文长度/标签占比规则 | `+1`（为 `0` 触发前置短路） | 否 | 纯文本/Markdown 手动上传稿（无 URL）默认 `1` 并标 `source="offline_upload"` | 决策前（$t_0$） | `STR_16`, `AX_FIX_ONLY` | `9B-3` §2.3；官方爬虫文档（OAI-SearchBot/Googlebot/Kimi） | `【官方技术文档】` 不可抓取页面零可能进入实时检索漏斗 | 极低（离线 HTML 检查 <2ms） | **是** | 静态正文完整性阈值 `0.70` 需针对 SPA 框架校准 |
| `F_EV_DIR`（展开为 `F_EV_DIR_01..04` + `F_EV_CTX_01..08`） | 12 维 PIT 策略动态证据组 | 12-Dim Point-in-Time Strategy Evidence Group | 截至 $t_0$ 聚合的 4 维正向方向证据（`eb_uplift_mean`, `eb_ci_lo`, `sim_case_lift`, `neg_fail_rate_30d = -fail_rate_30d`）+ 8 维上下文证据（`eb_ci_hi`, `ci_width`, `log_n_eff`, `recency_decay`, `trend_slope`, `evidence_tier_score`, `sim_case_sim`, `industry_platform_delta`） | PG 18 `controlled_experiments`, `feedback_records`, `failure_cases`（严格 `available_at <= t_0`） | 12 个标量 `float`（修复 `AUD-F1`） | `e_dir`: $[-1,1]$；`log_n_eff`: $[0,+\infty)$；`recency_decay`: $(0,1]$ | 经验贝叶斯收缩估计 + Wilson/Beta 后验下界 + 指数时间衰减 $\exp(-\lambda \Delta t)$ | PostgreSQL 18 PIT 聚合视图 | `F_EV_DIR_01..04`: **`+1`**（全正向化，解 `GEO-038`）；`F_EV_CTX_01..08`: `0` | `log_n_eff` 已对数压缩；其余自然尺度 | 0 实验冷启动时：`eb_ci_lo` 取保守先验 `0.05`、`neg_fail_rate_30d = 0.0`、`log_n_eff = 0.0` | **严格 PIT 截断（`available_at <= decided_at`）** | 全量候选策略排序与降权 | `9B-1` 契约 3；`9B-3` §2.1/2.3；Feast PIT 规范 | `【项目冻结基线】`；二期单调约束核心输入 | 极低（PG 索引视图 <5ms） | **是**（首版消费 `eb_ci_lo` 与 `neg_fail_rate_30d`，二期消费全 12 维） | 冷启动先验 `0.05` 与半衰期 $\lambda$ 需首轮实测标定（`9B3-001`） |

#### 表 2-2：七大类新增高价值候选特征字典（经文献与工程必要性筛选的 28 项候选，完整 19 列）

> **筛选原则**：严守“绝不为凑数而堆砌低价值特征”的工程纪律。以下 28 项候选特征逐一覆盖任务书列举的 7 大调研类别，并明确区分**建议通过 `FeatureExtractorPlugin` 纳入首版补充集（标记“首版插件”）**与**延后至二期/真实数据积累后启用（标记“二期/暂缓”）**。

| 特征ID | 所属类别 | 中文名称 | 英文名称 | 数学定义 | 输入数据 | 输出类型 | 取值范围 | 计算公式 | 推荐算法 | 正负方向 | 归一化 | 缺失值处理 | 时间可用性 | 对应策略 | 文献来源 | 已有实验证据 | 计算开销 | 首版进入 | 待验证问题 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `F_STR_C01` | 1.内容结构 | 平均段落字符长 | Mean Paragraph Length | 正文非空段落的平均字符数（过长不利切块与抽取） | `blocks[]` 段落 | `float` | $[0, +\infty)$ | $\frac{1}{N_p}\sum_{i=1}^{N_p} L(p_i)$ | 字符计数 | `0`（倒 U 型，理想约 120–350 字） | 是（Z-score 或分桶） | 无段落填 `0` | 决策前 | `STR_11`, `STR_02` | `9B-3`；RAG 切块粒度经验 | `【间接证据】` | 极低（<1ms） | **是（首版插件）** | 中文最佳段落长度区间待实测 |
| `F_STR_C02` | 1.内容结构 | 列表结构占比 | List Block Ratio | 有序/无序/定义列表块字符占正文总字符之比 | `blocks[]` 列表块 | `float` | $[0, 1]$ | $\frac{\sum_{b \in \mathcal{B}_{\text{list}}} L(b)}{\max(1, L_{\text{total}})}$ | IR 块类型统计 | `0`（防纯列表碎片化） | 否 | 无列表填 `0.0` | 决策前 | `STR_02`, `STR_11` | CNGEO (2026); Chen & Koudas (2026) | `【存在争议】` 单独列表表面特征方差贡献小 | 极低（<1ms） | **是（首版插件）** | 与体裁交互后的条件增益 |
| `F_STR_C03` | 1.内容结构 | 结构化摘要覆盖率 | Executive Summary Coverage | 文首摘要/要点框覆盖正文核心 H2 主题的比例 | 首部摘要块、H2 列表 | `float` | $[0, 1]$ | $\frac{\lvert \text{Covered}(H_2, \text{Summary}) \rvert}{\max(1, \lvert H_2 \rvert)}$ | 关键词/BM25 覆盖 | `+1`（高流量页受限） | 否 | 无摘要块填 `0.0` | 决策前 | `STR_02` | CNGEO (2026) +18.79%；Omio 负例 (-6.5% 点击) | `【存在争议】` 模拟正向 vs 实网自然点击风险 | 极低（1ms） | **是（首版插件）** | 摘要是否会导致零点击率上升 |
| `F_STR_C04` | 1.内容结构 | 章节独立语义单元率 | Independent Semantic Unit Ratio | 满足“含完整主语实体+明确结论/数据+无段首悬空指代”的独立段落占比 | `blocks[]` 正文块 | `float` | $[0, 1]$ | $\frac{N_{\text{indep\_unit}}}{\max(1, N_{\text{para}})}$ | 规则组合（实体+断言+无裸代词） | `+1` | 否 | 无正文填 `0.0` | 决策前 | `STR_10`, `STR_08` | Aloteibi (2026); Late Chunking (2024) | `【间接证据】` | 极低（2ms） | **是（首版插件）** | 与 `F_ART_15` 共线性需消融检查 |
| `F_SEM_C01` | 2.关键词语义 | 查询核心词正文覆盖率 | Query Core Term Coverage | 主问题去停用词后的核心实词在正文中出现的比例 | 主问题 $q$、正文分词 | `float` | $[0, 1]$ | $\frac{\lvert T(q) \cap T(d_0) \rvert}{\max(1, \lvert T(q) \rvert)}$ | `jieba` 分词集合交集 | `+1` | 否 | 无主问题填 `NaN` | 决策前 | `STR_09`, `STR_12` | CNGEO (2026) 关键词强化 +25.84%；SAGEO (2026) | `【原始论文证据】` 召回底线指标（须防堆砌） | 极低（1ms） | **是（首版插件）** | 覆盖率饱和点及堆砌惩罚上限 |
| `F_SEM_C02` | 2.关键词语义 | 领域专业术语密度 | Domain Terminology Density | 每千字命中行业标准术语词表的去重术语数 | 正文、行业术语表 $\mathcal{V}_{\text{term}}$ | `float` | $[0, +\infty)$ | $\frac{1000 \cdot \lvert \mathcal{V}_{\text{term}} \cap T(d_0) \rvert}{\max(1, L_{\text{char}})}$ | 行业词典 AC 自动机匹配 | `+1`（须防通俗检索词丢失） | 是（分位归一化） | 无行业词表填 `NaN` | 决策前 | `STR_15` | Aggarwal (KDD 2024); CNGEO (2026) +13.48%; SAGEO (2026) BM25 -14% | `【存在争议】` 纯生成正向 vs 纯 BM25 替换掉分 | 极低（1–2ms） | **是（首版插件）** | 中文混合检索下“保留通俗词+补充专业术语”是否消解冲突（`GEO-037`） |
| `F_SEM_C03` | 2.关键词语义 | 实体别名一致与消歧度 | Entity Disambiguation Score | 首次出现简称/缩写时是否给出全称，且全文同一实体命名统一的比例 | 实体提及序列、别名词典 | `float` | $[0, 1]$ | $0.5\,\mathbb{I}[\text{FirstFull}] + 0.5\,(1 - H_{\text{alias}})$ | 实体词典 + 括号全称/简称正则 | `+1` | 否 | 无多别名实体填 `1.0` | 决策前 | `STR_09`, `STR_15` | `9B-3` `STR_09`/`STR_15` | `【工程设计建议】` 尚无独立消融实验 | 极低（2ms） | **是（首版插件）** | 多品牌竞品对比文的实体串名判定 |
| `F_SEM_C04` | 2.关键词语义 | 同义表达覆盖度 | Synonym Expression Coverage | 查询核心概念的常见口语/同义变体在正文中被覆盖的比例 | 正文、查询同义词簇 | `float` | $[0, 1]$ | $\frac{\lvert \text{SynGroupsHit}(d_0) \rvert}{\max(1, \lvert \text{SynGroups}(Q) \rvert)}$ | 同义词表 / 词向量近邻 | `+1` | 否 | 无同义词表填 `NaN` | 决策前 | `STR_12`, `STR_15` | Query Fan-Out (`arXiv:2612.03698`) | `【间接证据】` | 低（规则 2ms / 向量 15ms） | 否（二期） | 同义词表构建维护成本高 |
| `F_SEM_C05` | 2.关键词语义 | 主题集中度 | Topic Coherence / Concentration | 各段落向量与文章质心向量的平均余弦相似度 | 段落向量集 $\{\mathbf{v}(b_i)\}$ | `float` | $[-1, 1]$ | $\frac{1}{N}\sum_{i=1}^N \cos(\mathbf{v}(b_i), \bar{\mathbf{v}})$ | Sentence Embedding（BGE-M3） | `+1`（过低提示需拆分多篇） | 否 | 单段填 `1.0` | 决策前 | `SPLIT_ARTICLES`, `STR_11` | 主题漂移/长文切分理论 | `【间接证据】` | 中（需段落级 Embedding） | 否（待 WP06 真实向量验收后） | 多专题综述文天然集中度偏低 |
| `F_SEM_C06` | 2.关键词语义 | 用户意图匹配度 | User Intent Alignment Score | 文章现有结构与 `QueryContext.intent_type` 所需结构模板的吻合度 | `F_ART_02`, `F_ART_11`, `F_ART_08`, `intent_type` | `float` | $[0, 1]$ | 规则期望模板匹配分（如 `comparison` 需对比表+边界） | 确定性意图-结构矩阵 | `+1` | 否 | 无意图填 `NaN` | 决策前 | `STR_04`, `STR_05`, `STR_14` | `9B-3` 意图谓词 | `【工程设计建议】` | 极低（<1ms） | **是（首版插件）** | 不同意图对结构的真实权重需数据拟合 |
| `F_FCT_C01` | 3.事实证据 | 无来源断言比例 | Unsupported Claim Ratio | 原稿客观断言中既无出处标注又无知识库 `fact_id` 匹配的比例 | 断言集合、`citations[]`、`factual_claims` | `float` | $[0, 1]$ | $\frac{N_{\text{unsourced\_claim}}}{\max(1, N_{\text{claim}})}$ | 断言正则 + 出处/事实库匹配 | **`-1`**（越低越好） | 否 | 无断言填 `0.0` | 决策前（PIT） | `STR_08`, `STR_13`, `REQUEST_MISSING_FACTS` | Liu et al. (EMNLP 2023) 仅 51.5% 句完全支撑; VCR (2026) | `【原始论文证据】` 无源断言触发可核验信用惩罚 | 低（CPU 5ms） | **是（首版插件）** | 行业常识句与需溯源专有断言的边界区分 |
| `F_FCT_C02` | 3.事实证据 | 事实有效期健康度 | Fact Freshness Validity Ratio | 原稿引用的知识库事实中，距 `valid_to` 仍未过期且距发布 < 平台半衰期的比例 | 匹配 `factual_claims` 的 `valid_period`、决策时间 $t_0$ | `float` | $[0, 1]$ | $\frac{\lvert \{f \in \mathcal{F}_{d_0} : t_0 \in \text{valid\_period}(f)\} \rvert}{\max(1, \lvert \mathcal{F}_{d_0} \rvert)}$ | PG 18 双时态区间运算 | `+1` | 否 | 无匹配事实填 `NaN` | 决策前（PIT） | `STR_17`, `STR_07`, `HOLD_PUBLISH` | `9B-2` 双时态设计；Tao et al. (2026) 39/68 天半衰期 | `【真实平台实验】` 过期内容引用衰减显著 | 极低（SQL <2ms） | **是（首版插件）** | 无明确失效期事实的默认衰减曲线 |
| `F_FCT_C03` | 3.事实证据 | 事实冲突计数 | Explicit Fact Conflict Count | 原稿数值/陈述与当前有效 `ACTIVE` 或 `SUPERSEDED` 事实库相矛盾的条数 | 原稿数值、PG `factual_claims` | `int` | $[0, +\infty)$ | $\lvert \{c \in \mathcal{C}(d_0) : \text{Contradicts}(c, K_{t_0})\} \rvert$ | 数值实体精确冲突检测 + 二期 NLI | **`-1`**（>0 强制触发 `STR_17`） | 否（硬门控计数） | 知识库为空填 `NaN` | 决策前（PIT） | `STR_17`, `HOLD_PUBLISH` | `9B-3` `STR_17`；`EditPropBench` (2026) | `【原始论文证据】` 局部矛盾引发跨段级联失真 | 低（规则 5ms / NLI 300ms） | **是（首版规则版）** | 隐式定性矛盾需 NLI 补齐 |
| `F_FCT_C04` | 3.事实证据 | 引用完整率 | Citation Metadata Completeness | 文内引文同时包含“来源主体 + 标题/报告号 + 年份/链接”三要素的比例 | `citations[]` | `float` | $[0, 1]$ | $\frac{1}{\lvert \mathcal{C}_{\text{cit}} \rvert}\sum \frac{\text{FieldsPresent}}{3}$ | 引文结构解析 | `+1` | 否 | 无引文填 `0.0` | 决策前 | `STR_08`, `STR_07` | Gao et al. (EMNLP 2023) ALCE | `【间接证据】` | 极低（<1ms） | **是（首版插件）** | 中文非学术网页引文格式多样性 |
| `F_FCT_C05` | 3.事实证据 | 缺失独家事实缺口数 | Uncited Tier-A/B Unique Fact Count | 租户知识库中与本文实体/问题高度相关、为 A/B 级有效事实但原稿尚未引用的条数 | 混合检索召回的 A/B 级 `factual_claims` vs 原稿 | `int` | $[0, +\infty)$ | $\lvert \mathcal{F}_{AB}(Q, t_0) \setminus \mathcal{F}_{\text{in\_doc}}(d_0) \rvert$ | 实体/混合检索差集计算 | **`-1`**（缺口大表示 `STR_13` 杠杆高） | 是（截断至 $[0,10]$） | 知识库无该实体事实填 `0` | 决策前（PIT） | `STR_13`, `STR_04`, `STR_14` | `9B-3` 信息增益假设；Wu et al. (ICLR 2026) AutoGEO | `【工程设计建议】` 首期核心高杠杆触发器 | 低（PG 混合检索 10–30ms） | **是（首版核心插件）** | 差集判重的语义等价阈值 |
| `F_EXT_C01` | 4.可提取性 | 独立定义句存在与密度 | Canonical Definition Presence | 正文首屏或概念段是否包含“X 是指 / X 是一种 / X 定义为”类独立定义句 | 正文首 3 段及各节首句 | `int / float` | $\{0, 1\}$ | $\mathbb{I}[\exists s \in d_0 : \text{MatchDefPattern}(s, e_{\text{core}})]$ | 定义句式正则 + 核心实体主语校验 | `+1` | 否 | 否返回 `0` | 决策前 | `STR_05` | `9B-3` `STR_05` 触发条件 | `【待验证假设】` | 极低（<1ms） | **是（首版插件）** | 定义句对非定义类提问是否多余 |
| `F_EXT_C02` | 4.可提取性 | 跨段依赖程度 | Cross-Paragraph Dependency Rate | 含显式跨段回指词（“如上所述/前文提到/见下表/上述三点”）的段落占比 | `blocks[]` 段落 | `float` | $[0, 1]$ | $\frac{N_{\text{cross\_ref\_para}}}{\max(1, N_{\text{para}})}$ | 中文跨段回指词表正则 | **`-1`**（越低越利独立切片） | 否 | 单段填 `0.0` | 决策前 | `STR_10`, `STR_08` | Aloteibi (2026) 证据碎片化 | `【间接证据】` | 极低（1ms） | **是（首版插件）** | 正常过渡语与致命信息断裂的区分 |
| `F_EXT_C03` | 4.可提取性 | 事实与主体词距 | Fact-Subject Token Distance | 量化数值与其所属主体实体名称之间的平均字符距离 | 实体位置与数值位置 | `float` | $[0, +\infty)$ | $\frac{1}{N_{\text{num}}}\sum \min_{e}\lvert \text{pos}(v_i) - \text{pos}(e) \rvert$ | 实体-数值最近邻字符距 | **`-1`**（越近越不易归属错位） | 是（$\min(1, d/100)$） | 无数值填 `0.0` | 决策前 | `STR_06`, `STR_10` | `9B-3` 归属防错 `E04` 机理 | `【间接证据】` | 极低（2ms） | 否（二期） | 多主体对比句中最近邻不一定为真主语（需依存句法） |
| `F_EXT_C04` | 4.可提取性 | 数值与单位/条件绑定率 | Value-Unit-Condition Binding Rate | 含精确数值的句子中同时包含计量单位及适用边界/工况条件的比例 | 含数值句集合 | `float` | $[0, 1]$ | $\frac{N_{\text{num+unit+cond}}}{\max(1, N_{\text{num}})}$ | 数值+单位+条件词（在…条件下/针对…/样本量）共现正则 | `+1` | 否 | 无数值填 `1.0` | 决策前 | `STR_06`, `STR_14` | `9B-3` `STR_06`；VCR (`arXiv:2608.11390`) | `【间接证据】` | 极低（2ms） | **是（首版插件）** | 条件词表在跨行业（考研/工业/政策）的泛化覆盖 |
| `F_EXT_C05` | 4.可提取性 | 切片语义完整度 | Chunk Semantic Completeness | 按标准 512-token 切块后，每个切片同时保留标题面包屑与完整句边界的比例 | 模拟切片器输出 | `float` | $[0, 1]$ | $\frac{N_{\text{complete\_chunks}}}{\max(1, N_{\text{chunks}})}$ | 规则切块完整性检测 | `+1` | 否 | 单切片填 `1.0` | 决策前 | `STR_10`, `STR_11` | Günther et al. (2024) Late Chunking | `【间接证据】` | 低（3ms） | 否（二期） | 平台内部真实切块策略不可观测 |
| `F_AX_C01` | 5.可访问性 | HTML 语义标签覆盖率 | Semantic HTML Tag Ratio | `<article>/<main>/<section>/<h1-h6>/<table>/<dl>` 等语义标签包裹的正文字符占比 | 原始 HTML DOM | `float` | $[0, 1]$ | $\frac{L_{\text{in\_semantic\_tags}}}{\max(1, L_{\text{visible\_text}})}$ | `lxml` DOM 树遍历 | `+1` | 否 | 非 HTML 输入填 `NaN` | 决策前 | `STR_16` | SAGEO Arena (KDD 2026) HTML 结构字段 | `【原始论文证据】` 结构标签提升抽取稳定性 | 极低（2ms） | **是（首版插件）** | 与纯 Markdown 渠道（知乎/公众号）无关 |
| `F_AX_C02` | 5.可访问性 | 静态与渲染正文差异比 | Static vs Rendered DOM Divergence | 静态 `curl` HTML 正文长度与无头浏览器渲染后可见正文长度之比（检出 SPA 空壳） | 静态 HTML、（可选）Playwright 渲染 DOM | `float` | $[0, 1]$ | $1 - \frac{L_{\text{static\_main}}}{\max(1, L_{\text{rendered\_main}})}$ | 轻量规则（检出 `<div id="root"></div>` 空壳）或本地 Playwright 对照 | **`-1`**（越高越依赖 JS 渲染） | 否 | 非网页输入填 `0.0` | 决策前 | `STR_16`, `AX_FIX_ONLY` | 官方爬虫文档（AI 爬虫多不执行重度 JS） | `【官方技术文档】` 重度客户端渲染极易被 AI 抓取为空白 | 低（静态规则 <2ms / Playwright 1–3s） | **是（首版用静态空壳规则）** | 复杂 CSR 水合页面需本地 Playwright 抽检确认 |
| `F_RSK_C01` | 6.可读性风险 | 营销夸张与绝对化词密度 | Promotional & Superlative Density | 每千字出现“绝对第一/吊打/100%必过/全网最强/史无前例”等夸张营销与违反广告法词的密度 | 正文文本、反向 VCR 夸张词典 | `float` | $[0, +\infty)$ | $\frac{1000 \cdot N_{\text{promo\_hits}}}{\max(1, L_{\text{char}})}$ | 正则 + 行业合规词典匹配 | **`-1`**（过高触发合规/VCR 降权风险） | 是（截断至 $[0,1]$） | 0 命中填 `0.0` | 决策前 | 反向 VCR 改写、`STR_14`、审核门控 | Xu et al. (2026, `arXiv:2608.11390`) VCR；`02` 手册 `E08` | `【原始论文证据】` 夸大营销触发引擎嫌疑惩罚 | 极低（<1ms） | **是（首版插件）** | 引用他人评价中的形容词需防误杀 |
| `F_RSK_C02` | 6.可读性风险 | 长难句比例 | Long Complex Sentence Ratio | 字符数超过 65 字且不含分号/列表断句的中文长句占总句数之比 | 正文分句 | `float` | $[0, 1]$ | $\frac{\lvert \{s : L(s) > 65\} \rvert}{\max(1, N_{\text{sent}})}$ | 中文标点分句 + 长度统计 | **`-1`** | 否 | 无句子填 `0.0` | 决策前 | 流畅性/可读性优化、`STR_04` | Aggarwal (KDD 2024) Fluency (+28.0% PAWC) | `【原始论文证据】` 流畅性与可读性在英文基准正向 | 极低（<1ms） | **是（首版插件）** | 法律条文与学术定义句天然偏长，需按体裁豁免 |
| `F_RSK_C03` | 6.可读性风险 | 原文核心表达与冻结块占比 | Immutable Core Content Ratio | 物理冻结块字符占全文字符之比（过高时强限可编辑预算） | Document IR `immutable_block_ids` | `float` | $[0, 1]$ | $\frac{\sum_{b \in I_{\text{imm}}} L(b)}{\max(1, L_{\text{total}})}$ | IR 字节计数 | `0`（约束上界输入） | 否 | 无冻结块填 `0.0` | 决策前 | `NO_OP` 护栏、编辑预算计算 | `9B-3` 物理冻结块；SPLICE (2026) | `【工程设计建议】` | 极低（<1ms） | **是（首版插件）** | 当占比 >0.85 时应自动缩减最大编辑幅度 |
| `F_HIST_C01` | 7.平台历史 | 原稿历史自然流量资产档位 | Historical Organic Traffic Tier | 原稿在决策前 30 天内传统自然搜索流量/排名的离散保护档位（0=新稿/零流量，1=中流量，2=高权稳态核心页） | GSC / 百度统计 / 客户录入历史快照（`ts <= t_0`） | `int (ordinal)` | $\{0, 1, 2\}$ | 分位分桶或人工标注资产等级 | 历史流量表 PIT 查询 | `0`（保护护栏，档位 2 严控改幅并倾向 `NO_OP`） | 否 | 新稿/无数据填 `0` | 严格 PIT（$t \le t_0$） | `NO_OP`, `STR_02` 禁用、`STR_11` H1 保护 | SearchPilot 115 项测试（85.2% 无效，Omio 跌 6.5%） | `【真实平台实验】` 盲改高流量页存在真实商业损失风险 | 极低（SQL <1ms） | **是（首版插件）** | 第三方载体（知乎/公众号）无 GSC 时的代理档位定义 |
| `F_HIST_C02` | 7.平台历史 | 历史分端引用率与提及率（PIT） | Historical Surface Citation & Mention Rate | 原稿在决策前最近 $W$ 天（默认 30 天）在指定 `(platform_id, surface_type)` 的历史实测引用率与提及率 | `feedback_records`（严格 `captured_at <= t_0`） | `float` | $[0, 1]$ | $\frac{\sum w_t y_t}{\sum w_t}$（$w_t = e^{-\lambda(t_0-t)}$） | PG 18 PIT 衰减聚合 | `0`（已处高引用稳态倾向 `NO_OP`） | 否 | 冷启动无历史填 `NaN` + `has_history = 0` | **严格 PIT（`captured_at <= t_0`）** | `NO_OP` 高稳态保护 | `9B-3` §5.1 第 6 步；`9B-4` M03/M04 | `【项目冻结基线】` | 极低（SQL <3ms） | **是（首版留空兼容，采集后自动激活）** | 高稳态保护阈值（如引用率 ≥ 0.60）需按行业标定 |
| `F_HIST_C03` | 7.平台历史 | 文章发布龄期与衰减因子 | Article Age & Recency Decay | 决策时刻 $t_0$ 距原稿首次/最近有效发布时间的衰减权重 | `source_articles.original_published_at` | `float` | $(0, 1]$ | $\exp\!\left(-\frac{\ln 2 \cdot \Delta\text{days}_{t_0}}{H_{\text{half}}}\right)$（高时效 $H=39$ 天，常规 $H=68$ 天） | 指数半衰期函数 | `0`（触发时效复审与 `STR_07`/`STR_17`） | 否（天然 $(0,1]$） | 未发布新稿填 `1.0` | 决策前（$t_0$） | `STR_07`, `STR_17` | Tao et al. (2026, `arXiv:2607.15771`) 39/68 天半衰期 | `【真实平台实验】` 中文大样本实测半衰期 | 极低（<1ms） | **是（首版插件）** | 不同行业真实半衰期差异（考研年周期 vs 工业多年周期） |

---

### 2.4 Point-in-Time Correctness（点时间正确性）与数据库快照方案

#### 1. 什么是 Point-in-Time（PIT）Correctness 及其致命风险？
参考工业级特征存储规范（Feast Feature Store Official Documentation）`【官方技术文档】`，**Point-in-Time Correctness** 要求：对于任意决策事件（或离线训练样本）发生的精确时间戳 $t_0$（`decided_at`），输入特征向量 $\mathbf{x}(t_0)$ 中每一个分量所依赖的底层记录，都必须满足：
$$\text{available\_at} \le t_0 \quad \land \quad \text{sys\_start} \le t_0 < \text{sys\_end} \quad \land \quad t_0 \in \text{valid\_period}$$
若违反 PIT 约束，将产生三类致命泄漏：
1. **标签穿越（Outcome Leakage）**：将优化稿上线后 T+14 的引用率或历史平均成功率回算进上线前 $t_0$ 的策略动态证据 `F_EV_DIR`，导致离线 AUC/NDCG 虚高而线上崩溃。
2. **双时态事实穿越（Bitemporal Fact Leakage）**：用 $t_0$ 之后才录入或生效的事实去重算 $t_0$ 时的 `F_ART_16`（闭卷事实可支撑比例），破坏历史决策的可复现性。
3. **文章更新覆写（Overwrite Leakage）**：在原位覆盖表上计算历史特征，无法还原当时看到的文档结构与站点权威度。

#### 2. PostgreSQL 18 强制 PIT 查询与不可变特征快照方案

针对 `AUD-F4` 发现的 `feature_values` 作用域键缺口，建议通过 Alembic 增量迁移在 `geo_core.feature_values` 增加 `scope_key TEXT NOT NULL DEFAULT 'article'` 与 `available_at TIMESTAMPTZ NOT NULL`，并提供严格 PIT 查询模板：

```sql
-- 1. 严格 PIT 特征快照读取（禁止读取 available_at > decided_at 的任何未来记录）
-- 参数: :tenant_id, :source_article_id, :scope_keys (如 ARRAY['article', 'q:...', 's:STR_CORE_0001:p:deepseek:u:consumer_web']), :decided_at
WITH ranked_features AS (
    SELECT
        fv.feature_id,
        fv.scope_key,
        fv.numeric_value,
        fv.as_of_ts,
        fv.available_at,
        fr.direction_sign,
        ROW_NUMBER() OVER (
            PARTITION BY fv.feature_id, fv.scope_key
            ORDER BY fv.as_of_ts DESC, fv.computed_at DESC
        ) AS rn
    FROM geo_core.feature_values fv
    JOIN geo_core.feature_registry fr
      ON fr.feature_id = fv.feature_id
    WHERE fv.source_article_id = :source_article_id
      AND fv.scope_key = ANY(:scope_keys)
      AND fv.as_of_ts <= :decided_at
      AND fv.available_at <= :decided_at
      AND fr.status IN ('ACTIVE', 'SHADOW_BACKFILL')
)
SELECT feature_id, scope_key, numeric_value, direction_sign, as_of_ts
FROM ranked_features
WHERE rn = 1;

-- 2. 严格 PIT 策略动态证据聚合（仅统计在 decided_at 之前已结算且可用之实验观测）
SELECT
    e.treatment_strategy_id AS strategy_id,
    f.platform_id,
    f.surface_type,
    COUNT(*) AS n_settled,
    AVG(f.citation_rate_delta) AS raw_uplift_mean,
    -AVG(CASE WHEN f.guardrail_failed THEN 1.0 ELSE 0.0 END) AS neg_fail_rate_30d
FROM geo_core.feedback_records f
JOIN geo_core.controlled_experiments e
  ON e.experiment_id = f.experiment_id
WHERE f.available_at <= :decided_at
  AND f.label_tier = 'T3_LIVE_CAUSAL_VERIFIED'
  AND f.funnel_status <> 'OBS_CENSORED_PENDING'
GROUP BY e.treatment_strategy_id, f.platform_id, f.surface_type;
```

**不可变决策特征快照落盘规范**`【工程设计建议】`：每次执行 WP10 方案零决策时，将本次实际读入的全部特征键值对（含 `manifest_version`、`feature_values`、`computation_mode`、`as_of_ts` 与 `decided_at`）以不可变 JSONB 写入 `article_diagnoses` 并绑定至 `generation_runs.trace_id`；同时在 CI 中加入**时间穿越红线测试（PIT Leakage Unit Test）**：插入一条 `available_at = decided_at + 1 second` 的极值假特征与未来事实，断言特征读取器返回结果与不插入时 **100% 逐位一致**，任何差异立即触发 `ERR_PIT_VIOLATION` 失败。

---

## 第三章 特征计算算法选择

### 3.1 十三类特征计算算法八维深度比较

基于当前真实硬件约束（本地 RTX 4070 Laptop **8GB 显存**、腾讯云 **2C/2GB 轻量服务器**、1–2 名研发人员、WP06 真实 Embedding 尚未完成验收），下表对 **13 类特征计算算法**按 8 项核心标准开展系统比较`【官方技术文档】【原始论文证据】【工程设计建议】`：

| 算法类别 | 效果（精度/召回） | 计算成本（单篇 ~3,000 字） | 可解释性 | 确定性 | 中文能力 | 本地部署难度（8GB GPU / 纯 CPU） | 所需标注数据 | 对首版 GEO 决策价值 | 首版选型定位 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **1. 规则匹配（AST/DOM/IR 遍历）** | 结构/表格/标题/AX 精度极高（>98%）；语义弱 | 极低（CPU <2ms） | **极高** | **100%** | 极高 | 极低（零外部权重） | 0 | **极高**（承载 AX、标题、表格、冻结块、预算） | **首版绝对主力** |
| **2. 正则表达式（Regex / AC 自动机）** | 数值单位、年份、认证编号、裸代词、夸张词精度高（85%–95%）；隐式语义弱 | 极低（CPU <3ms） | **极高** | **100%** | 高（需维护中文词表与防回溯） | 极低（`re`/`ahocorasick`） | 0（需少量负例调试） | **极高**（承载 `F_ART_03/06/07/12/13/15`、`F_RSK_C01`） | **首版绝对主力** |
| **3. 中文分词（`jieba` / `HanLP`）** | `jieba` 通用切分快且稳；`HanLP` 精度更高但更重 | `jieba` CPU 2–5ms；`HanLP` 轻量 CPU 15–50ms / GPU 更快 | 高 | **100%**（固定词典） | **高**（`jieba` 需加载客户专有实体词典防切碎） | `jieba` 极低（MIT）；`HanLP` 中（Apache-2.0） | 0（可挂载行业自定义词典） | **高**（支撑 `F_ART_04`、BM25、核心词覆盖） | **首版必选 `jieba` + 动态实体词典**（`HanLP` 作二期升级） |
| **4. TF-IDF** | 词面主题匹配与段间去重稳定；无法捕捉同义词 | 极低（CPU 2–5ms） | **高** | **100%** | 高（依赖分词质量） | 极低（`scikit-learn` / 纯 NumPy） | 0（需行业背景语料 IDF） | **中高**（作无 GPU 降级与段间冗余计算） | **首版降级与冗余备选** |
| **5. BM25（`pg_textsearch` / `rank_bm25`）** | 精确实体/型号/专有名词召回极强（SAGEO Arena 证明不可替代） | 极低（PG/CPU <5ms） | **极高** | **100%** | 高（配合中文分词/n-gram） | 极低（WP06-B 已落地 BM25） | 0 | **极高**（`F_QRY_01` 半壁底座 + 词面保真基线） | **首版核心必选（已落地复用）** |
| **6. 命名实体识别（NER：`HanLP` / `spaCy zh`）** | 开放域实体识别 F1 ~85%–92%；垂类新产品型号易漏（OOV） | 中低（CPU 30–120ms / GPU 15ms） | 中高 | 高（固定权重） | `HanLP` 优；`spaCy zh` 依赖 `pkuseg` 一般 | 中（需 200–600MB 内存） | 垂类微调需数百句 | **中**（客户自有品牌/型号用词典比通用 NER 更准！） | **首版不作强依赖**；以客户实体词典为主，二期引入 `HanLP` 补开放实体 |
| **7. 依存句法分析（Dependency Parsing）** | 精准识别主谓宾归属与修饰条件（解决多主体数值归属） | 中（CPU 80–300ms / GPU 20ms） | 高（句法树清晰） | 高 | `HanLP`/`LTP` 成熟，长难网文精度下降 | 中（400–800MB RAM） | 0（预训练） | **低中**（首版可用同句/窗口共现近似替代） | **首版暂缓**（二期按需用于 `F_EXT_C03` 精算） |
| **8. 语义相似度（词汇/MinHash/SimHash）** | 局部重复与近重复检测极准；深层释义弱 | 极低（CPU 2–5ms） | 高 | **100%** | 高（字符 k-shingle 无分词误差） | 极低（纯 Python） | 0 | **高**（`F_ART_14` 冗余 + 自源指纹防火墙） | **首版必选** |
| **9. Sentence Embedding（`BGE-M3` / `gte-multilingual-base`）** | 跨同义词语义匹配与主题原型极强；支持 8K 长文与多语言（Chen et al. ACL 2024） | 低中（本地 GPU 15–50ms；CPU 300–1200ms） | 中（向量空间黑盒） | 高（浮点微差可控） | **极高**（`BGE-M3` 中文顶尖，MIT 许可） | 中（FP16 约 1.2–2.2GB 显存，8GB 卡轻松容纳） | 0（冻结权重） | **高**（支撑 `F_ART_01`、`F_QRY_01` 混合检索、WP06 事实召回） | **WP06 验收后正式接入**（WP08 现阶段通过适配器支持 Mock/BM25 降级） |
| **10. Cross-Encoder 重排器（`bge-reranker-v2-m3`）** | 词元级交互相关性远超 Bi-Encoder，直接捕获检索重排悬崖 | 中（本地 GPU 80–250ms / 20 对；CPU 不可接受） | 中 | 高 | **极高**（568M 参数，Apache-2.0） | 中（FP16 约 1.2–1.5GB 显存；严禁 2C2G 部署） | 0（冻结权重） | **极高**（`F_QRY_02` Fan-Out 最差子问诊断 + WP13 重排门控） | **本地 GPU 验收后首版启用**（单测/CI 用 BM25 Mock 降级） |
| **11. NLI 自然语言推理（中文 DeBERTa-NLI / RoBERTa-NLI）** | 句子级蕴含/矛盾判断良好；跨段复合数值推理仍弱 | 中（GPU 100–300ms） | 中（三分类概率） | 高 | 中高（开源中文 NLI 多偏短句，科学/表格数值弱） | 中（0.8–1.5GB 显存） | 垂类校准需 200+ 对 | **中**（可辅助 `F_FCT_C03`，但不能替代数值精确校验） | **首版不入特征层**；优先与 WP13 闭卷事实核验器统一复用 |
| **12. 事实一致性检测（`MiniCheck` / `FaStFact` 闭卷改造）** | 英文达 GPT-4 级且省 400× 成本（Tang et al. EMNLP 2024）；中文精度待 30 篇陷阱盲测（`GEO-032`） | 中高（GPU 200–800ms / 篇） | 高（逐原子声明输出证据对齐） | 高 | 中（需实测中文数值/量词陷阱） | 中高（770M–7B 量化需 1.5–4.5GB 显存，须与重排分时加载防超 7.2GB） | 需 30 篇中文陷阱集校准阈值 | **极高（主要在 WP13 门控；WP08 首版用轻量数值核验）** | **WP08 用规则/数值初筛，WP13 接入完整闭卷核验** |
| **13. 大模型结构化提取（LLM JSON Extraction）** | 复杂语义缺口、隐式结论与多条件抽取能力最强 | **高**（外部 API 1–5s + 持续 Token 费） | 低中（提示词敏感） | **低**（即使 `temperature=0` 仍存在跨快照与浮点非确定性） | 极高 | 极低（走 `LLMProviderAdapter` API） | 0 | **低（对常规特征提取性价比差，破坏方案零 <500ms 确定性目标）** | **首版严禁用于常规特征提取**（仅保留于资料入库人工辅助抽取候选事实） |

---

### 3.2 五大核心选型问题直答与升级路径

1. **哪些特征可以通过简单规则/正则/分词 100% 解决？（16+ 项，占比 > 80%）**
   - `F_ART_02`（体裁）、`F_ART_03`（标题首屏实体）、`F_ART_04`（实词密度）、`F_ART_05`（断言密度初版）、`F_ART_06`（数值密度）、`F_ART_07`（出处标注率）、`F_ART_08`（首段结论标志）、`F_ART_09`（证据碎片化）、`F_ART_10`（标题层级）、`F_ART_11`（参数表规整度）、`F_ART_12`（问答标志）、`F_ART_13`（年份锚定率）、`F_ART_14`（段间冗余）、`F_ART_15`（段落自包含）、`F_AX_01`（AX 可读性）、以及新增插件特征 `F_STR_C01..04`、`F_SEM_C01..03/06`、`F_FCT_C01/02/04`、`F_EXT_C01/02/04`、`F_AX_C01/02`、`F_RSK_C01..03`、`F_HIST_C01..03`。全部纯 CPU 毫秒级、100% 确定可复现、零 GPU 显存开销。
2. **哪些特征需要传统 NLP 模型（分词 / BM25 / NER / 依存句法）？**
   - `jieba`（挂载租户实体/术语词典）与 `BM25` 是首版刚需（支撑 `F_ART_04`、`F_QRY_01`、`F_SEM_C01/02` 与无 GPU 降级）；`HanLP` NER 与依存句法分析仅在客户文档存在大量未登记开放域实体或复杂多主体归属歧义时作为二期增强。
3. **哪些特征需要 Embedding（双塔稠密向量）？**
   - `F_ART_01`（行业原型匹配）、`F_QRY_01`（混合检索 RRF 的向量半壁）、`F_FCT_C05`（缺失独家事实语义查重）以及二期 `F_SEM_C05`（主题集中度）。**工程纪律**：必须等待 WP06 真实 Embedding 模型（`BGE-M3` 或 `gte-multilingual-base`）在本地 8GB 显卡完成压测验收后再切换 `computation_mode = "neural_verified"`。
4. **哪些特征必须使用具备语义推理能力的模型（Cross-Encoder / 闭卷 NLI）？**
   - `F_QRY_02`（Fan-Out 最差 20% 子问重排分，需 `bge-reranker-v2-m3` 词元级交叉注意力）；`F_ART_16` / `F_FCT_C03` 的深层隐式定性冲突识别（如“业内最高精度”与数值表矛盾，需闭卷 `MiniCheck`/`FaStFact` 改造核）。
5. **哪些特征不值得在第一版实现？**
   - 依赖昂贵外部 LLM API 的每篇特征打分（破坏确定性与 <500ms 决策延迟目标）；全量 Playwright 无头浏览器实时渲染体检（300–600MB 内存不适合 2C/2GB 节点，首版改由静态 HTML 空壳检测替代，仅本地离线按需复核）；依存句法分析特征（`F_EXT_C03`）；需维护庞大人工同义词库的 `F_SEM_C04`；以及依赖大规模历史平台数据的二期特征（如跨平台策略交互历史迁移特征）。

#### 首版选型与后续定量升级触发条件

| 阶段 | 技术组合 | 单篇特征提取耗时目标 | 显存约束 | 触发升级至下一阶段的硬条件 |
| :--- | :--- | :--- | :--- | :--- |
| **V1.0（WP08 交付态，WP06 真实向量未验收前）** | `markdown-it-py` + `lxml` + `bs4` + `trafilatura` + `jieba` + PG BM25 + 正则/规则提取器 + PG PIT 视图 | CPU `< 50 ms`（设计目标） | 0 GB（全量 CI 零 GPU 可跑） | WP06 完成真实 `BGE-M3` 验收且本地 8GB 显存压测（`GEO-026`）峰值 ≤ 7.2 GB |
| **V1.1（WP08+WP13 联调态）** | V1.0 + 冻结 `BGE-M3` + `bge-reranker-v2-m3` + 分时加载闭卷 `MiniCheck` 改造核 | 本地 GPU `< 450 ms`（设计目标） | ≤ 5.5 GB（含分时切换安全裕度） | 积累 ≥ 150–300 组真实 T3 配对数据，且在 30 篇中文陷阱集（`GEO-032`）完成阈值标定 |
| **V2.0（二期模型训练态）** | V1.1 + SHAP 特征筛选 + `feature_manifest_v2.json` + 按需引入 `HanLP` 开放实体/依存特征 | `< 600 ms`（设计目标） | ≤ 7.2 GB | 消融实验证实新增特征使留出盲测集 `NDCG@3` 显著提升且 PSI 稳定 |

---

## 第一卷章节完成自检清单

| 检查项 | 第 1 章 | 第 2 章 | 第 3 章 | 核查结论 |
| :--- | :--- | :--- | :--- | :--- |
| 覆盖任务书全部子要求与比较维度 | 11 输入格式 + 7 表示对比 + 12 开源工具（9 属性）+ 7 难题 + Document IR 完整 JSON | 20 冻结特征审计（4 项基线缺陷显式披露）+ 5 作用域隔离 + 20 冻结 + 28 新增候选（全部 19 列满格）+ PIT SQL 与泄漏测试 | 13 类算法 × 8 维矩阵 + 5 问直答 + 3 阶段升级条件 | **通过** |
| 是否存在空标题、空表格或“略/同上” | 无 | 无 | 无 | **通过** |
| 公式变量是否全部定义 | 适用处已定义 | 所有数学定义与公式变量（$N_p, L, \mathcal{G}, D_{\text{norm}}, H_{\text{half}}$ 等）均显式定义 | 适用处已定义 | **通过** |
| 引用是否全部可定位且核验通过 | Docling(MIT)、MinerU(附加条件)、Trafilatura(Apache-2.0)、markdown-it-py(MIT)、selectolax(MIT/Apache-2.0)、Unstructured(Apache-2.0)、Marker(Apache-2.0/受限权重) | Aggarwal(KDD 2024)、Chen & Koudas(2026)、Tao et al.(2026)、Aloteibi(2026)、Liu(TACL 2024)、Feast Docs | Chen et al.(ACL 2024)、Tang et al.(EMNLP 2024)、Wan et al.(EMNLP 2025) | **通过** |
| 既有基线是否被静默修改 | 否；Document IR 严格向后兼容 `9B-1` 契约 1 | 否；4 项结构缺口（`AUD-F1`–`F4`）均按 7 要素显式披露修改建议 | 否；显式适配 WP06 `PARTIALLY_IMPLEMENTED` 现实 | **通过** |
| 与下一卷衔接点 | Document IR 块类型与 `block_id` 供第二卷 WP09 策略卡 `edit_scope` 与目标块定位引用 | 20 冻结特征与插件特征 ID 供第二卷 GEO-DSL 谓词与策略触发条件直接引用 | 算法计算成本供第二卷策略编辑成本与第三卷决策延迟预算消费 | **连贯** |

---

# 第二卷：WP09 精细化 GEO 策略库专项研究（第 4–9 章）

> **对应工作包**：`WP09（GEO-DSL 与初始策略库）`  
> **冻结基线核对范围**：`9B-3` 第三章（18 条种子策略 `STR_CORE_0001`–`STR_CORE_0018`）、第四章（`GEO-Strategy-DSL v1.0` JSON Schema 与 5 条实例）、`9B-1` 状态机 7（统一 14 状态 `S0_LATENT_PATTERN`–`S13_DORMANT_ARCHIVE`）、`02` 手册第一部（含 3 条历史保留扩展候选 `STR_EXT_0001`–`0003`）、`WP09` 开发任务拆解。  
> **纪律红线声明**：严格保留既有 18 条种子策略的原始 ID 与核心定义，绝不静默替换；所有新增发现的候选策略单独列入扩展候选池；全部 18 条种子策略（除 `STR_CORE_0018 NO_OP` 外）均标明其真实证据边界，严禁将英文模拟环境或中文固定 5 源纯生成结论直接等同于国内全平台实网有效。

---

## 第四章 全球 GEO 优化策略文献调查

### 4.1 2023–2026 全球 GEO、归因与生成式搜索核心文献系统核查

本节基于 KDD、ACL、EMNLP、NeurIPS、ICLR、SIGIR、TACL、《软件学报》及 arXiv 原始论文与公开实验数据，对全球 GEO 策略研究脉络按 **“奠基模拟 → 全管线/多博弈反证 → 诊断与组合优化 → 中文与实网大样本实证 → 归因忠实与对抗安全”** 五大主线开展系统调查与交叉对照`【原始论文证据】`：

1. **奠基模拟范式与表面启发式起跑**：Aggarwal 等人（KDD 2024，`arXiv:2311.09735`）首次提出 GEO 概念与 GEO-Bench（10,000 条多领域查询），在固定 Top-5 检索上下文模拟环境中评估 9 种改写策略`【原始论文证据】`。表 1 结果显示：**直接引语（Quotation Addition）** 提升位置加权词数（PAWC）**+40.9%**（主观印象 +28.0%）、**统计数据增强（Statistics Addition）** **+30.6%**（主观印象 +22.8%）、**流畅性优化（Fluency Optimization）** **+28.0%**、**引用来源（Cite Sources）** **+27.5%**；而传统 SEO 手法 **关键词堆砌（Keyword Stuffing）** 反而录得 **−8.3%** 负向效果`【原始论文证据】`。但表 2 同时揭示了一个长期被商业宣传忽视的结构性约束：当所有候选网页同时采用 GEO 策略时，原 SERP 第 1 名网站的 PAWC 反而相对下降 **−20% 至 −30%**，增益主要流向原排名第 5 位的低排名网页（+90% 至 +115%）`【原始论文证据】`。
2. **多采用者零和博弈与全管线退化反证（批判学派）**：2025–2026 年多项顶会研究直接挑战了早期“封闭上下文单页优化”的乐观外推。Puerto 等人（NeurIPS 2025 Datasets & Benchmarks，`arXiv:2506.11097`，*C-SEO Bench*）在多任务、多采用者竞争场景中测试 54 组对话式 SEO 配置，发现仅 3 组录得显著正增益，上下文检索排位影响力约为最佳文本改写的 **7.7 倍**，且多采用者同时优化会触发显著的零和拥挤效应`【原始论文证据】`。Wu 等人（ICLR 2026，`arXiv:2510.11438`，*AutoGEO*）虽通过偏好挖掘与 GRPO 蒸馏出 `AutoGEO_Mini`，但在全员采用（Global）博弈设定下总体可见度从 20.18 反而跌回 19.23`【原始论文证据】`。Kim 等人（KDD 2026，`arXiv:2602.12187`，*SAGEO Arena*）进一步打破固定上下文假设，构建完整的“检索（BM25/稠密）→ 重排 → 生成”全管线，证实盲目套用生成期改写（如用生僻专业术语替换用户口语词）会导致上游 BM25 检索掉分（术语替换约 −14%）及重排悬崖，主张必须转向 **阶段感知优化（Stage-Aware Optimization）**`【原始论文证据】`。
3. **诊断式微创、组合博弈与实网生存检验**：Tian 等人（NeurIPS 2026，`arXiv:2603.09296`，*AgentGEO*）指出约 **43%** 主题相关网页在生成回答中获得零引用，通过建立四维引用失败诊断分类与 ~5% 局部微创替代盲目全文重写`【原始论文证据】`。Sourirajan 等人（EMNLP 2026，*Beyond the Vacuum*）正式证明单策略独立选择在竞争环境下次优，提出竞争者感知的二阶组合策略选择（Order-2 BOCS），证实策略之间存在显著的**二阶拮抗与协同**`【原始论文证据】`。在真实公网验证层面，Kong 等人（2026，`arXiv:2611.01126`，*LIVE-GEO*）首次将 80 个虚构品牌、18 个产品族的改写稿发布为真实可抓取网页，在 ChatGPT、Gemini 与 Grok 上实测发现：结构优先策略（CORE）取得 66.3%–76.3% 的 Top-1 推荐率，但三大商业引擎对同一品牌选出相同首选产品的一致率仅为 **48.8%–66.3%**，且自动化核查暴露大量启发式“统计数据增强”未通过数值忠实性检查`【真实平台实验】【原始论文证据】`。Chen & Koudas（2026，`arXiv:2610.15033`）基于近 160,000 次回答的同站固定效应分析更给出决定性边界：引擎内部检索排位解释了 **32%** 的同站引用方差，而 FAQ 块、摘要框、Schema 等 14 项页面表面特征合计仅解释 **2.8%**`【原始论文证据】`。
4. **中文生成式搜索与跨端割裂实证**：李彤等人（《软件学报》2026 年第 37 卷第 12 期，*CNGEO*）在 600 道跨领域中文查询、492,000 次生成中评测文心一言（14.60%）、DeepSeek（12.50%）、通义千问（11.29%）与豆包（8.57%），发现固定 5 源纯生成协议下排名前三的策略为 **关键词强化（+25.84%）**、**结构化摘要（+18.79%）** 与 **专业术语增强（+13.48%）**`【原始论文证据】`——但需高度警惕该结论与 SAGEO Arena 全管线检索掉分（−14%）之间存在显著**跨范式冲突**`【存在争议】`。Tao 等人（2026，`arXiv:2607.15771`）在 4 个中文主流平台 × Web/App 双端（8 个界面）采集 160,860 条引文记录，证实整体品牌选出率仅 **8.3%**，高时效查询有效半衰期 **39 天**、低时效查询 **68 天**，约 **13%** 品牌曝光源于参数化记忆而非实时检索，且同一平台 Web 与 App 端信源高度割裂`【真实平台实验】【原始论文证据】`。
5. **归因忠实性、证据碎片化、反操纵与级联传播**：Liu 等人（EMNLP 2023 Findings）审计 Bing Chat、Perplexity 等商业引擎发现仅 **51.5%** 句子被引用完全支撑、仅 **74.5%** 引文真正支持所挂句子`【原始论文证据】`；Gao 等人（EMNLP 2023，*ALCE*）系统化定义了引文召回率与引文精确率`【原始论文证据】`；Liu 等人（TACL 2024，*Lost in the Middle*）揭示 LLM 呈 U 型注意力偏置（首尾强、中间弱），为结论前置提供了机理支撑`【原始论文证据】`；Aloteibi（*Information* 2026）量化了**证据碎片化**可致 RAG 检索召回暴跌 0.471`【原始论文证据】`；Xu、Guo 与 Xiong（2026，`arXiv:2608.11390`）提出可核验内容奖励机制（VCR），说明平台激励方向正从奖励修辞转向惩罚无根据夸大`【原始论文证据】`；Nestaas 等人（ICLR 2025）与 Kumar & Lakkaraju（2024）展示了偏好操纵与战略文本序列（STS）攻击，反向划定了白帽合规系统的安全禁区`【原始论文证据】`；Kruthof（2026，`arXiv:2605.02083`，*EditPropBench*）揭示局部事实更新在 LLM 编辑中导致 **29.5%–85.2%** 的跨段隐式定性表述级联漏改`【原始论文证据】`。

### 4.2 冻结 18 条种子策略 vs 扩展候选 vs 无效/反转策略分池治理

严格遵守冻结基线纪律：以下 18 条核心种子策略（`STR_CORE_0001`–`STR_CORE_0018`）**完整保留原始 ID 与定义**`【项目冻结基线】`，绝不替换为任务书举例的 18 个通用研究方向；同时将调研发现的额外策略与已证实无效/高风险策略独立分池管理：

| 分池类别 | 策略编码与名称 | 与冻结基线关系 | 文献证据状态与处理裁决 |
| :--- | :--- | :--- | :--- |
| **一、冻结 18 条核心种子策略** | `STR_CORE_0001` 结论前置、`0002` 结构化摘要、`0003` 独立问答块、`0004` 横向参数对比、`0005` 事实定义句、`0006` 数值与条件绑定、`0007` 时效与年份锚定、`0008` 证据就近引用、`0009` 实体名称明确化、`0010` 段落语义自包含、`0011` 层级标题重构、`0012` 问题覆盖补充、`0013` 缺失事实补充、`0014` 适用边界与限制条件、`0015` 关键术语规范、`0016` 技术可读性改善(AX)、`0017` 事实冲突消解、`0018` 保持原文不修改(`NO_OP`) | **100% 原封保留**（对齐 `9B-3` §3.2 与 `02` 手册） | 除 `STR_CORE_0018` (`E4_BASELINE`) 外，其余 17 条均定性为待本项目实证验证的初始候选假设（`E1`/`E2`） |
| **二、历史保留扩展候选（3 条）** | `STR_EXT_0001` 直接引语（Quotation Addition）、`STR_EXT_0002` 权威语气（Authoritative Tone）、`STR_EXT_0003` 流畅性与可读性优化（Fluency & Readability） | 保留自 `02` 手册第一部 3.3 节 | `STR_EXT_0001` 在 Aggarwal (KDD 2024) 模拟最高（+40.9%），但须严格核验真实引语防 `E01/E02`；`STR_EXT_0002` 极易滑向夸大营销触发 VCR 惩罚（`arXiv:2608.11390`），列为高风险暂缓；`STR_EXT_0003` 英文正向（+28.0%），中文收益待测 |
| **三、第十阶段新调研扩展候选（4 条）** | `STR_EXT_0004` 分阶段决策矩阵（Stage/Scenario Decision Matrix）、`STR_EXT_0005` 反向 VCR 夸张修辞净化（Promotional Fluff De-hype）、`STR_EXT_0006` 冗余模板压缩（Boilerplate & Redundancy Pruning）、`STR_EXT_0007` 跨源事实口径对齐（Cross-Source Consistency Alignment） | 第十阶段增量建议，**不替换冻结 18 策略** | 分别源自 `LIVE-GEO` 结构优先、VCR (`arXiv:2608.11390`)、RAG 去噪与 Tao et al. (2026) 跨源出现频次实证；作为 `S1_HYPOTHESIS` 储备，不阻塞 WP09 首版上线 |
| **四、已证实无效、负面或效果反转策略（4 类红线/警示）** | ① **关键词堆砌（Keyword Stuffing）**：Aggarwal 表 1 录得 **−8.3% PAWC**；<br>② **空壳模板 FAQ / 盲加摘要框**：Chen & Koudas 表面特征仅解释 2.8% 方差，SearchPilot/Omio 摘要框致高流量页自然点击跌 **−6.5%**；<br>③ **术语盲目替换原口语词**：SAGEO Arena 纯 BM25 掉分 **−14%**；<br>④ **无源假统计 / 偏好操纵注入（STS）**：`LIVE-GEO` 核验失败、VCR 嫌疑惩罚与白帽合规红线 | 直接转化为 `STR_CORE_*` 的禁用谓词与 `S12_RETIRED_NEGATIVE` 墓碑警示 | 禁止入生产池；编码为 WP09/WP10 硬禁止条件与 WP13 拦截规则 |

---

## 第五章 策略精细化拆解（18 条种子策略完整 36 项策略卡与原子微操作）

### 5.1 从宏观策略到“最小可编程原子微操作”的拆解方法论

宏观策略名称（如“关键词优化”“结构化摘要”“术语增强”）无法直接交付程序执行与归因验证，原因有三：(1) 同一宏观名称内部混杂正向机制（如首次出现补全称与缩写）与负向机制（如重复堆砌关键词）；(2) 无法精确定位 Document IR 目标块与量化编辑成本；(3) 失败时无法回滚或诊断具体出错动作`【工程设计建议】`。

因此，本章将全部 **18 条冻结种子策略**拆解为 **59 个最小原子微操作（Atomic Micro-Ops，完整索引见 [附录D](file:///e:/RAG/phase10/appendices/附录D_细粒度策略操作库.md)）**，并逐条给出包含全部 **36 项完整字段**的标准策略卡（所有改写前后示例均严格遵守事实零篡改、不虚构数据与来源的红线，并明确标为 `【演示示例】`）。

---

### 5.2 十八条核心种子策略完整 36 项策略卡（`STR_CORE_0001` 至 `STR_CORE_0009`）

#### 策略卡 01：`STR_CORE_0001` — 结论前置（Lead Direct Answer Synthesis）

| 字段序号与名称 | 完整规格内容 |
| :--- | :--- |
| **1. 策略ID** | `STR_CORE_0001`（历史简写 `STR_01`） |
| **2. 策略名称** | 结论前置（首段直出核心答案） |
| **3. 父策略** | 信息结构层 / 抽取友好化（`LEAD_ANSWER_SYNTHESIS`） |
| **4. 最小操作（细粒度拆解）** | `OP_01A` 首段核心结论提炼前置；`OP_01B` 首段冗余铺垫截短迁移至后文；`OP_01C` 主问题-结论显式主语对齐（共 3 项原子操作） |
| **5. 解决的问题** | 首段大篇幅背景寒暄导致核心结论埋藏在文中/文末，触发 LLM 位置衰减与切片漏摘 |
| **6. 作用机制** | 利用大模型长上下文首位注意力偏置（Primacy Bias）及搜索摘要首屏截断窗口，降低生成抽取成本 |
| **7. 适用文章类型** | 评测、选型指南、教程、白皮书、政策解读（`F_ART_02 ∈ {0,1,2,3,5}`） |
| **8. 适用查询意图** | 全意图（`definition / comparison / howto / troubleshooting / review`） |
| **9. 适用目标平台** | 跨 8 平台通用假设（待分平台实测验证） |
| **10. 所需输入特征** | `F_ART_08`（首段结论标志）、`F_ART_02`（体裁）、`F_ART_03`（首屏实体）、`F_HIST_C01`（流量档） |
| **11. 触发条件** | `F_ART_08 == 0` 且正文后段已存在明确结论句（无须凭空发明结论） |
| **12. 禁止触发条件** | `F_ART_02 ∈ {legal_clause, narrative_story}`；全文字数 `< 200`；或首段被标为物理冻结块 |
| **13. 前置事实要求** | 不需要新增外部事实；结论必须 100% 源自原稿已有已核验论断 |
| **14. 所需证据等级** | `NONE`（仅依赖原稿既有事实，若涉数值须为原文或 `factual_claims` 已有） |
| **15. 操作目标块** | `lead_paragraph`（Document IR 首段或前 2 个非标题段落块） |
| **16. 允许修改范围** | 仅允许在首段前 250 字内重写导语并提炼已有结论，原背景铺垫可后移至第 2 节 |
| **17. 禁止修改范围** | 严禁改动 `immutable_block_ids`、严禁删减核心品牌/型号词、严禁夸大结论语气或添加原稿无依据的新判断 |
| **18. 执行步骤** | ① 从后文抽取已核验主结论句与适用条件；② 在首段前 250 字内按“主语实体 + 核心结论 + 适用前提”重组 2–3 句；③ 保留原文核心实体词与专业术语；④ 校验总改幅 `<= 0.10` 且无新增事实 |
| **19. 修改前示例（演示）** | “随着人工智能与制造业升级，越来越多自动化工厂开始引入精密检测设备。传感器市场品牌众多，很多工程师都在纠结如何选购，今天我们就从历史沿革聊起……（第 6 段才写：对于 25℃ 标准白陶瓷靶面微米级检测，LD-500 重复精度达 ±0.5 μm。）” |
| **20. 修改后示例（演示）** | “**选型核心结论**：针对 25℃ 标准白陶瓷靶面的微米级检测场景，申通测控 LD-500 激光位移传感器可实现 ±0.5 μm 重复精度（CNAS 编号 L12345 实测）；具体选购需结合量程、采样频率与被测表面材质综合评估。下文从原理与参数维度展开说明。” |
| **21. 预期改善的特征** | `F_ART_08`（0→1）、`F_ART_03`（首屏实体覆率上升）、`F_QRY_01`（首屏检索对齐） |
| **22. 必须保持不变的特征** | `F_ART_16`（闭卷事实支撑比不降）、`F_RSK_C03`（冻结块 0 字节改动）、`F_RSK_C01`（夸张词不升） |
| **23. 失败案例** | 将后文“特定工况下达 ±0.5 μm”的限定前提省去，在首段简写为“精度高达 ±0.5 μm”，导致断章取义（`E04`） |
| **24. 副作用** | 削弱品牌故事性或长文叙事过渡；部分信息型页面若首屏剧透全部答案可能降低用户继续向下阅读时长 |
| **25. 冲突策略** | `STR_CORE_0018`（`NO_OP`）；与 `STR_CORE_0002` 作用于同一 `lead_paragraph` 时须串行合并防首屏重复 |
| **26. 协同策略** | `STR_CORE_0009`（实体全称明确）、`STR_CORE_0006`（数值与条件绑定） |
| **27. 前置策略** | 无强前置依赖（若存在事实冲突须先执行 `STR_CORE_0017`；`precedence_rank = 50`） |
| **28. 编辑成本** | `edit_cost = 0.02`；`max_edit_ratio = 0.10`；`max_shrink_ratio = 0.15` |
| **29. 完成判定** | 修改后重新提取 `F_ART_08 == 1`、首段 ≤ 250 字含核心结论、核心实体未丢失、闭卷事实冲突 = 0 |
| **30. 回滚条件** | 触发 `E01/E04` 事实失真、本地重排分较原稿下降超阈值（如 >5%），或上线后自然点击显著下跌 |
| **31. 文献依据** | Liu et al. (TACL 2024) *Lost in the Middle*；李彤等 (《软件学报》2026) *CNGEO* |
| **32. 原始实验数据** | Liu et al. 证实多文档 QA 中答案在首部显著优于中部（U 型曲线）；CNGEO 类似“结构化摘要/要点前置”在固定 5 源纯生成相对提升 +18.79% |
| **33. 证据适用边界** | 属长上下文注意力与纯生成间接/模拟证据，尚未经本项目真实中文多平台独立单因素 RCT 证实 |
| **34. 当前可信程度** | `E1_MECHANISM_HYPOTHESIS`（高机理合理性，待 L3 实测确认）`【间接证据】【待验证假设】` |
| **35. 后续验证实验** | 单因素对照 `STR_CORE_0001` vs `NO_OP`（教育/工业各 ≥20 对，DeepSeek Web + 豆包双端 T+7/14/30） |
| **36. 生命周期与失效条件** | 当前 `S2_CANDIDATE_DSL`（试点转 `S6`）；若确认实验 95% CI 上界 ≤ 0 或自然搜索点击率跌超护栏红线则降级/转 `S11/S13` |

---

#### 策略卡 02：`STR_CORE_0002` — 结构化摘要（Insert Executive Summary）

| 字段序号与名称 | 完整规格内容 |
| :--- | :--- |
| **1. 策略ID** | `STR_CORE_0002`（历史简写 `STR_02`） |
| **2. 策略名称** | 结构化摘要（文首要点框生成与重写） |
| **3. 父策略** | 信息结构层（`INSERT_EXEC_SUMMARY`） |
| **4. 最小操作（细粒度拆解）** | `OP_02A` 核心事实要点抽取；`OP_02B` 文首结构化摘要块插入/前置；`OP_02C` 既有空泛摘要重写与长度控距（≤200 字，3–5 条）；`OP_02D` 摘要适用范围与口径附注（共 4 项原子操作） |
| **5. 解决的问题** | 超长深度文章（>2,500 字）信息密度稀释，AI 检索切块难以在单块内获取全篇骨架与核心事实 |
| **6. 作用机制** | 在文档顶部构造高密度、语义自包含的摘要切片，覆盖各核心 H2 要点并显式标明适用范围 |
| **7. 适用文章类型** | 深度白皮书、长评测、行业研报、政策汇编（`char_count > 2500`） |
| **8. 适用查询意图** | `definition / comparison / review`（信息综览与对比类） |
| **9. 适用目标平台** | CNGEO 在文心/DeepSeek/通义/豆包固定 5 源模拟有效；海外高自然流量页存在点击下跌反例，须分场景谨慎使用 |
| **10. 所需输入特征** | `char_count`、`F_STR_C03`（摘要覆盖率）、`F_HIST_C01`（历史自然流量档）、`F_ART_08` |
| **11. 触发条件** | `char_count > 2500` 且 `F_STR_C03 < 0.50` 且 `F_HIST_C01 < 2`（非高自然流量核心页） |
| **12. 禁止触发条件** | **`F_HIST_C01 == 2`（高自然流量核心页严禁盲加，防 Omio −6.5% 惨剧）**；短文 `< 1500` 字；纯新闻快讯 |
| **13. 前置事实要求** | 摘要每条要点必须严格溯源至正文既有已核验事实，不得总结出正文未提及的推论 |
| **14. 所需证据等级** | `NONE`（仅提炼正文已核验内容） |
| **15. 操作目标块** | `lead_paragraph`（H1 标题之后、正文首节之前插入 `summary` 列表块） |
| **16. 允许修改范围** | 插入 3–5 条要点框（≤200 字），每条绑定具体主语、数据/结论与适用范围 |
| **17. 禁止修改范围** | 严禁改动正文冻结块；严禁写成无信息量的“本文将介绍三个方面”式目录废话 |
| **18. 执行步骤** | ① 扫描正文已调整完毕的各 H2 小节（建议在结构/事实策略之后执行）；② 每节提炼 1 条含具体主体与结论的原子要点；③ 补充 1 句适用范围边界；④ 逐条核验与正文 100% 一致 |
| **19. 修改前示例（演示）** | 3,800 字《2027 计算机 408 考研复习规划指南》无顶部要点框，读者与检索器需翻阅 6 个章节才能汇总参考书目、时间线与目标院校分数门槛 |
| **20. 修改后示例（演示）** | “**核心要点速览（适用对象：2027 届统考 408 考生）**：1. 408 统考包含数据结构、计组、操作系统、计网四科，满分 150 分；2. 依据公开复试公告，文中统计的 6 所样本院校 2025 年一志愿全日制复试线分布在 330–375 分区间；3. 建议分基础（3–6 月）、强化（7–9 月）、真题冲刺（10–12 月）三阶段推进。” |
| **21. 预期改善的特征** | `F_STR_C03`（0→≥0.8）、`F_ART_08`（间接改善）、`F_ART_04`（首屏实词密度） |
| **22. 必须保持不变的特征** | `F_ART_16`（零冲突）、高流量页自然点击护栏 `M13` |
| **23. 失败案例** | 某高流量旅游/攻略站（如 SearchPilot 披露的 Omio 案例）在首屏添加 TL;DR 摘要框，导致传统搜索零点击上升、自然点击率下跌 6.5% |
| **24. 副作用** | 首屏篇幅拉长；在传统 SEO 页面可能分流页面深度点击 |
| **25. 冲突策略** | `STR_CORE_0018`（`NO_OP`）；若同时选中 `STR_CORE_0001` 需合并为统一首屏块避免信息重复 |
| **26. 协同策略** | `STR_CORE_0011`（标题重构完成后提炼摘要）、`STR_CORE_0013`（补齐事实后写入摘要） |
| **27. 前置策略** | 软前置：建议在正文结构与事实补充后执行（`precedence_rank = 55`，晚于 `STR_11/13/04/01`） |
| **28. 编辑成本** | `edit_cost = 0.03`；`max_edit_ratio = 0.10`；`max_shrink_ratio = 0.10` |
| **29. 完成判定** | 摘要长度 ≤ 200 字、覆盖 ≥ 70% 核心 H2 主题、独立可读、闭卷核验 0 幻觉 |
| **30. 回滚条件** | 摘要与正文出现数值/范围不一致，或官网观测窗口内自然点击 `M13` 显著下滑 |
| **31. 文献依据** | 李彤等 (《软件学报》2026) *CNGEO*；SearchPilot (2026) 115 项线上 AI 分割测试；Chen & Koudas (2026) |
| **32. 原始实验数据** | CNGEO 固定 5 源纯生成相对提升 **+18.79%**`【原始论文证据】`；SearchPilot/Omio 实网摘要框自然点击 **−6.5%**`【真实平台实验】`；Chen & Koudas 表明表面摘要框单因素方差解释极低 |
| **33. 证据适用边界** | 仅适合长文低自然流量/新稿或第三方知识载体（知乎/公众号）；严禁无脑套用于官网高点击核心页 |
| **34. 当前可信程度** | `E1_MECHANISM_HYPOTHESIS`（存在跨目标冲突）`【存在争议】` |
| **35. 后续验证实验** | 分层 RCT：长文新稿组 vs 存量中流量组，同时监测 `M04 引用率` 与 `M13 自然点击` |
| **36. 生命周期与失效条件** | `S2_CANDIDATE_DSL`；若实网确认引起 `M13` 负向超 3% 且无显著引用增益，则收窄至仅第三方载体或转 `S12` |

---

#### 策略卡 03：`STR_CORE_0003` — 独立问答块（Append Grounded Q&A）

| 字段序号与名称 | 完整规格内容 |
| :--- | :--- |
| **1. 策略ID** | `STR_CORE_0003`（历史简写 `STR_03`） |
| **2. 策略名称** | 独立问答块（高事实密度 QA 补充） |
| **3. 父策略** | 信息结构层 / 意图覆盖（`APPEND_GROUNDED_QA`） |
| **4. 最小操作（细粒度拆解）** | `OP_03A` 未覆盖 Fan-Out 高频子问筛选；`OP_03B` 事实绑定型单问单答块追加；`OP_03C` 既有空壳营销 FAQ 清理与事实化重写（共 3 项原子操作） |
| **5. 解决的问题** | 正文陈述视角与用户口语追问（如排异题、费用/条件细分题）不对齐，导致子查询召回缺失 |
| **6. 作用机制** | 围绕 `F_QRY_02` 最薄弱子问构造“真实问句 + 直接实证答案 + 边界/出处”的独立自足问答块 |
| **7. 适用文章类型** | 产品页、选型指南、课程介绍、政策问答页 |
| **8. 适用查询意图** | `howto / troubleshooting / comparison`（问答与排异类） |
| **9. 适用目标平台** | 跨平台有条件假设（**高度警惕空壳 FAQ 无效反证**） |
| **10. 所需输入特征** | `F_ART_12`（问答标志）、`F_QRY_02`（Fan-Out 最差 20% 重排分）、`F_FCT_C05`（可用 A/B 级未引事实数） |
| **11. 触发条件** | `F_ART_12 == 0` 且 `F_QRY_02 < 0.50` 且事实库具备支撑该子问的 `verified_qa_fact` |
| **12. 禁止触发条件** | 事实库无对应真实事实支撑（严禁编造空泛客服话术 FAQ）；正文已为纯 Q&A 体裁 |
| **13. 前置事实要求** | 必须由租户 `factual_claims` 提供 `verified_qa_fact`（每条回答 ≥ 1 条有效 `fact_id`） |
| **14. 所需证据等级** | `B` 级及以上（官方公开或实测确认材料） |
| **15. 操作目标块** | `tail_section`（文末独立“常见问题与边界说明”小节） |
| **16. 允许修改范围** | 仅追加 2–4 组高事实密度问答，每组回答 60–150 字且显式绑定主体与口径 |
| **17. 禁止修改范围** | 严禁改动正文冻结块；严禁把已存在于正文首屏的常识原封复制成凑字数 FAQ |
| **18. 执行步骤** | ① 识别 `F_QRY_02` 得分最低的 2–3 条未覆盖子问；② 检索 `FactRepository` 匹配有效 `fact_id`（无匹配则跳过该问）；③ 生成直答型问答对并内联实体全称与出处；④ 校验改幅 `<= 0.12` |
| **19. 修改前示例（演示）** | 考研辅导班介绍文通篇讲师资与大纲，未回答考生高频追问“在职考生能否跟上进度、录播回放保留多久” |
| **20. 修改后示例（演示）** | “**Q：在职备考无法参加直播课，XX 机构 2027 考研 408 全程班是否提供回放及保留期限？**<br>**A**：根据《2027 全程班课程服务协议（v2.1）》，全部直播课在结束 2 小时内生成录播回放，学员账号有效期至 2027 年初试结束后 30 天（不限回看次数），但不包含线下一对一现场答疑。” |
| **21. 预期改善的特征** | `F_QRY_02`（薄弱子问重排分）、`F_ART_12`（0→1，仅高密度有效） |
| **22. 必须保持不变的特征** | `F_ART_16`（100% 闭卷支撑）、`F_ART_14`（段间冗余不上升） |
| **23. 失败案例** | 批量给网页塞入“为什么选我们？因为我们专业靠谱”类空壳 FAQ，Chen & Koudas (2026) 实证此类表面 FAQ 几乎零增量，甚至拉低专业可信度 |
| **24. 副作用** | 若页面退化为纯碎片化 Q&A 列表，在部分强调深度连贯综述的引擎上吸收率反降 |
| **25. 冲突策略** | `STR_CORE_0018`（`NO_OP`） |
| **26. 协同策略** | `STR_CORE_0013`（前置注入事实）、`STR_CORE_0014`（在问答中补充限制边界） |
| **27. 前置策略** | 硬前置：`STR_CORE_0013`（确保事实已确权可用；`precedence_rank = 60`） |
| **28. 编辑成本** | `edit_cost = 0.03`；`max_edit_ratio = 0.12`；`max_shrink_ratio = 0.05` |
| **29. 完成判定** | 新增每条问答均绑定 ≥1 个 `authorized_fact_id`，且薄弱子问本地重排分较原稿提升 |
| **30. 回滚条件** | 出现无源编造回答（`E01`）或冗余比 `F_ART_14` 超过 0.35 |
| **31. 文献依据** | Chen & Koudas (2026, `arXiv:2610.15033`)；Terra & Cortiz (2026, `arXiv:2612.03698`) Query Fan-Out；CNGEO (2026) |
| **32. 原始实验数据** | Chen & Koudas 证实表面 FAQ 块等 14 项特征仅占 2.8% 方差（强约束必须靠“独家事实覆盖 Fan-Out 子问”而非靠 FAQ 外壳）；CNGEO 问答类辅助策略固定 5 源提升约 5.62%–8.9% |
| **33. 证据适用边界** | **严格限定于“补齐未覆盖的高价值真实子问事实”**，严禁作为无事实时的装饰性策略 |
| **34. 当前可信程度** | `E1_MECHANISM_HYPOTHESIS`（条件化有效假设）`【存在争议】【待验证假设】` |
| **35. 后续验证实验** | 三臂对照：`NO_OP` vs `空壳结构 FAQ（反面校验）` vs `事实绑定型 Fan-Out QA` |
| **36. 生命周期与失效条件** | `S2_CANDIDATE_DSL`；若事实绑定型 QA 与空壳 FAQ 均无显著增益则淘汰至 `S12/S13` |

---

#### 策略卡 04：`STR_CORE_0004` — 横向参数对比（Render Spec Table）

| 字段序号与名称 | 完整规格内容 |
| :--- | :--- |
| **1. 策略ID** | `STR_CORE_0004`（历史简写 `STR_04`） |
| **2. 策略名称** | 横向参数对比（结构化参数对照表） |
| **3. 父策略** | 信息结构层 / 数据表格化（`RENDER_SPEC_TABLE`） |
| **4. 最小操作（细粒度拆解）** | `OP_04A` 散落正文参数抽取转 GFM 表格；`OP_04B` 列头显式计量单位与口径规范化；`OP_04C` 表注绑定测试条件与官方出处；`OP_04D` 畸形/跨行合并表格清洗展平（共 4 项原子操作） |
| **5. 解决的问题** | 多型号/多方案的核心量化参数散落于长段文字中，大模型难以准确对齐“对象—维度—数值—单位”，易发生跨行串值错误（`E04`） |
| **6. 作用机制** | 原生 Markdown/HTML 表格在结构上显式锁死行列坐标，显著提升结构优先抽取与多实体对比问答的采纳准确率 |
| **7. 适用文章类型** | 产品参数页、评测对比文、课程班型对比、软件版本对比、政策条件对照 |
| **8. 适用查询意图** | `comparison / review`（对比决策与评测选型） |
| **9. 适用目标平台** | 跨 8 平台高优先级候选（`LIVE-GEO` 实网结构优先策略表现最强） |
| **10. 所需输入特征** | `F_ART_11`（表格规整度）、`F_ART_06`（数值密度）、`query.intent_type`、`F_FCT_C05` |
| **11. 触发条件** | `F_ART_11 < 0.50` 且 `query.intent_type ∈ {comparison, review}` 且具备 ≥ 2 个可比对象或 ≥ 3 项量化维度事实 |
| **12. 禁止触发条件** | 散文/纯观点评论；字数 `< 400`；缺少真实对比参数（严禁为了填满表格单元格编造竞品数据） |
| **13. 前置事实要求** | 必须提供 `numeric_spec` 授权事实（未知竞品单元格必须显式填“官方未公开”，严禁留空猜测或杜撰） |
| **14. 所需证据等级** | `B` 级及以上（A 级官方检测/公告优先） |
| **15. 操作目标块** | `table_insert`（插入于核心参数/选型对比章节内） |
| **16. 允许修改范围** | 构造 ≤ 5 列标准 Markdown 对比表 + 1 行表注（写明测试口径/年份/出处），保留原正文解读 |
| **17. 禁止修改范围** | 严禁改动任何原始数值精度与正负号；严禁篡改冻结数据块；严禁凭空补全缺失竞品参数 |
| **18. 执行步骤** | ① 汇总授权 `numeric_spec` 原子事实；② 统一各列单位写入列头（如 `重复精度(μm)`）；③ 渲染标准 GFM 表格（缺失值显式标“未公开”）；④ 紧贴表格下方添加表注（年份、工况、出处）；⑤ 逐格比对数值与 `factual_claims` 100% 吻合 |
| **19. 修改前示例（演示）** | “基础班学费 3980 元含 120 课时不含 1v1 答疑；尊享班学费 8980 元，课时增加到 220 课时，每月有 2 次 1v1 规划，但两者退费条款均以 2026 版合同为准。” |
| **20. 修改后示例（演示）** | `\| 班型 \| 学费(元) \| 总课时(节) \| 1v1规划频次 \| 退费依据 \|`<br>`\| --- \| --- \| --- \| --- \| --- \|`<br>`\| 2027基础班 \| 3,980 \| 120 \| 无 \| 2026版服务合同 \|`<br>`\| 2027尊享班 \| 8,980 \| 220 \| 2次/月 \| 2026版服务合同 \|`<br>*表注：数据依据 XX 机构 2026 年 10 月公开招生简章（v2.1）。* |
| **21. 预期改善的特征** | `F_ART_11`（0→≥0.9）、`F_ART_09`（碎片化下降）、`F_EXT_C04`（单位条件绑定上升） |
| **22. 必须保持不变的特征** | 全部数值与单位零误差（`E04 = 0`）、冻结块 0 字节改动 |
| **23. 失败案例** | 为了凑齐 3 个竞品对比表，LLM 凭参数记忆填入了竞品早已过时的旧价格，引发虚假宣传与事实门控熔断（`E01/E05`） |
| **24. 副作用** | 列数过多（>6 列）在移动端网页溢出影响人类阅读体验 |
| **25. 冲突策略** | `STR_CORE_0018`（`NO_OP`） |
| **26. 协同策略** | `STR_CORE_0007`（表头年份锚定）、`STR_CORE_0014`（表后补充适用边界） |
| **27. 前置策略** | 硬前置：`STR_CORE_0013`（需先确认授权参数事实已就绪；`precedence_rank = 30`） |
| **28. 编辑成本** | `edit_cost = 0.04`；`max_edit_ratio = 0.15`；`max_shrink_ratio = 0.10` |
| **29. 完成判定** | Document IR 成功解析 `table_payload`、列头含单位、逐格数值闭卷核验 100% 通过 |
| **30. 回滚条件** | 任一单元格数值/归属错误（`E04`）或编造未公开参数（`E01`） |
| **31. 文献依据** | Kong et al. (2026, `arXiv:2611.01126`) *LIVE-GEO*；Aggarwal et al. (KDD 2024) Statistics Addition |
| **32. 原始实验数据** | LIVE-GEO 实网评测中结构优先方案 CORE 在 ChatGPT/Gemini/Grok 达到 66.3%–76.3% Top-1 推荐率`【真实平台实验】`；同时警示数值忠实核验是核心痛点 |
| **33. 证据适用边界** | 仅适用于存在真实可核验多维参数的对比/选型内容；中文六平台单因素净增量待测 |
| **34. 当前可信程度** | `E1_MECHANISM_HYPOTHESIS`（高优先级候选）`【真实平台实验】【间接证据】` |
| **35. 后续验证实验** | 散文参数原稿（`NO_OP`）vs 原事实无损转 GFM 参数表（纯结构单因素对照，剥离新增事实混杂） |
| **36. 生命周期与失效条件** | `S2_CANDIDATE_DSL`；若仅在对比类意图显著有效而在教程类无效，则锁窄适用意图至 `comparison/review` |

---

#### 策略卡 05：`STR_CORE_0005` — 事实定义句（Insert Canonical Definition）

| 字段序号与名称 | 完整规格内容 |
| :--- | :--- |
| **1. 策略ID** | `STR_CORE_0005`（历史简写 `STR_05`） |
| **2. 策略名称** | 事实定义句（规范单句概念定义） |
| **3. 父策略** | 实体层 / 可提取性优化（`INSERT_CANONICAL_DEF`） |
| **4. 最小操作（细粒度拆解）** | `OP_05A` 核心术语/产品“属+种差”标准定义句插入；`OP_05B` 模糊比喻型介绍改为客观定义句；`OP_05C` 首次出现英文缩写与中文全称定义绑定（共 3 项原子操作） |
| **5. 解决的问题** | 文章默认读者已懂核心概念/产品定位，缺少清晰可摘录的“X 是指……”定义句，导致定义类提问难以命中原文 |
| **6. 作用机制** | 构造符合知识图谱三元组与百科抽取模式的单句定义（主体 + 类别 + 核心功能/边界），提升定义类问答直接引用概率 |
| **7. 适用文章类型** | 百科词条、技术白皮书、科普文、新产品/新政策说明 |
| **8. 适用查询意图** | `definition`（定义解释类，“什么是 X”“X 是干什么的”） |
| **9. 适用目标平台** | 跨 8 平台通用假设（尤其适用于百科/技术概念问答） |
| **10. 所需输入特征** | `F_EXT_C01`（独立定义句标志）、`query.intent_type`、`F_ART_03`（首屏实体） |
| **11. 触发条件** | `F_EXT_C01 == 0` 且（`query.intent_type == "definition"` 或文章引入新产品/专有术语） |
| **12. 禁止触发条件** | 严禁擅自改写国家标准/法律法规原文中已冻结的法定定义 |
| **13. 前置事实要求** | 需由 `factual_claims` 或权威标准提供 `official_definition` |
| **14. 所需证据等级** | `A/B` 级（官方标准、产品白皮书或教材定义） |
| **15. 操作目标块** | `lead_paragraph` 或概念首次出现段落首句 |
| **16. 允许修改范围** | 插入或改写 1–2 句标准定义（40–90 字），不改变后文展开逻辑 |
| **17. 禁止修改范围** | 严禁篡改冻结标准定义；严禁把营销口号伪装成客观定义（如“X 是行业最领先的……”） |
| **18. 执行步骤** | ① 定位目标核心概念/产品首现块；② 核查授权 `official_definition`；③ 按“【全称（英文/缩写）】是指用于【场景】的【上位类别】，其核心特征为【客观机制】”构造单句；④ 校验无夸张修饰词 |
| **19. 修改前示例（演示）** | “聊起 408，大家第一反应就是难、卷、四本书厚得像砖头。其实只要方法对，上岸没那么可怕。” |
| **20. 修改后示例（演示）** | “**计算机学科专业基础（科目代码 408）**是指由教育部教育考试院统一命题的全国硕士研究生招生考试计算机类专业初试科目，考试内容涵盖数据结构、计算机组成原理、操作系统与计算机网络四门课程，满分 150 分。针对其覆盖面广的特点，合理规划复习节奏尤为关键。” |
| **21. 预期改善的特征** | `F_EXT_C01`（0→1）、`F_SEM_C03`（实体消歧度）、`F_QRY_01` |
| **22. 必须保持不变的特征** | `F_ART_16`（定义零失真）、`F_RSK_C01`（零营销词） |
| **23. 失败案例** | 对专有技术概念自行发挥定义，与国家标准术语偏差导致行业专家判错（`E01`） |
| **24. 副作用** | 在轻松口语风格的公众号文章中，过于教科书化的定义句略显呆板 |
| **25. 冲突策略** | `STR_CORE_0018`（`NO_OP`） |
| **26. 协同策略** | `STR_CORE_0009`（实体全称明确）、`STR_CORE_0015`（术语统一） |
| **27. 前置策略** | 无强前置依赖（`precedence_rank = 20`） |
| **28. 编辑成本** | `edit_cost = 0.02`；`max_edit_ratio = 0.08`；`max_shrink_ratio = 0.05` |
| **29. 完成判定** | `F_EXT_C01 == 1`、定义句主语为标准全称、闭卷事实零冲突 |
| **30. 回滚条件** | 定义与官方/国标口径不符，或被人工审校判定为营销伪定义 |
| **31. 文献依据** | `9B-3` §3.2；面向信息抽取的定义句识别研究 |
| **32. 原始实验数据** | 目前公开 GEO 论文尚未将“规范定义句”单独做单因素消融实验 |
| **33. 证据适用边界** | 强依赖 `definition` 意图查询；对纯经验分享或情感类查询无显著价值 |
| **34. 当前可信程度** | `E1_MECHANISM_HYPOTHESIS`（`【待验证假设】`） |
| **35. 后续验证实验** | 定义类问题簇（如“什么是 XX”）单因素对照实验 |
| **36. 生命周期与失效条件** | `S2_CANDIDATE_DSL`；若定义类问题簇实测未见引用或采纳率提升则转 `S13` |

---

#### 策略卡 06：`STR_CORE_0006` — 数值与条件绑定（Bind Value & Condition）

| 字段序号与名称 | 完整规格内容 |
| :--- | :--- |
| **1. 策略ID** | `STR_CORE_0006`（历史简写 `STR_06`） |
| **2. 策略名称** | 数值与条件绑定（测试工况/样本量/单位紧邻绑定） |
| **3. 父策略** | 事实内容层 / 抗碎片化（`BIND_VALUE_CONDITION`） |
| **4. 最小操作（细粒度拆解）** | `OP_06A` 孤立数值补齐标准计量单位与精度符号；`OP_06B` 远端测试工况/样本量前移至数值同句；`OP_06C` 相对提升百分比与绝对百分点显式区分（共 3 项原子操作） |
| **5. 解决的问题** | 关键数值与测试条件/样本量分处不同段落，RAG 切片后数值失去前提条件，易被模型误引或被 VCR 机制判为不可核验夸大 |
| **6. 作用机制** | 在单句/单切片内形成完整“主体 + 数值 + 单位 + 工况/样本条件”自足证据单元，阻断切片语义断裂 |
| **7. 适用文章类型** | 评测文、技术白皮书、科研报告、课程通过率/上岸数据说明、政策标准 |
| **8. 适用查询意图** | `comparison / review / troubleshooting` |
| **9. 适用目标平台** | 跨 8 平台高可信度通用假设 |
| **10. 所需输入特征** | `F_ART_06`（数值密度 >0）、`F_ART_09`（证据碎片化 >0.5）、`F_EXT_C04`（数值条件绑定率 <0.7） |
| **11. 触发条件** | `F_ART_06 > 0` 且（`F_ART_09 > 0.50` 或 `F_EXT_C04 < 0.70`）且存在对应 `condition_spec` |
| **12. 禁止触发条件** | 原文与事实库均未记录测试条件/样本量（严禁虚构工况条件）；冻结数据块 |
| **13. 前置事实要求** | 需具备 `condition_spec`（来自正文远端段落或 `factual_claims.scope_conditions`） |
| **14. 所需证据等级** | `B` 级及以上（必须与原始检测/统计口径一致） |
| **15. 操作目标块** | `target_paragraphs`（含裸数值的段落块） |
| **16. 允许修改范围** | 仅在数值所在句补入单位、口径、样本量或测试环境，保持原数值不变 |
| **17. 禁止修改范围** | 严禁编造样本量或实验环境；严禁修改原始数字或将相对百分比改为百分点 |
| **18. 执行步骤** | ① 定位裸数值句（缺单位或条件在 2 段以外）；② 从正文后段或 `scope_conditions` 提取合法条件；③ 在数值同句以括号或状语绑定（如“在 25℃ 标准白陶瓷靶面下，n=50 次实测”）；④ 核验不超改幅 `0.10` 且无事实变化 |
| **19. 修改前示例（演示）** | “该产品响应极快，重复精度达到 0.5，续航提升 30%。”（测试靶面、单位 μm 与对比基准藏在文末附录） |
| **20. 修改后示例（演示）** | “在 25℃ 标准白陶瓷靶面（n=50 次连续采样）条件下，LD-500 重复精度为 ±0.5 μm；在相同 10 kHz 采样模式较上一代 LD-400 实测连续运行时间相对提升 30%（由 8 小时增至 10.4 小时）。” |
| **21. 预期改善的特征** | `F_EXT_C04`（上升）、`F_ART_09`（下降）、`M08 事实正确采纳率`、`M09 引文支撑度` |
| **22. 必须保持不变的特征** | 原始核心数值 100% 一致、冻结块不变 |
| **23. 失败案例** | 误把另一款型号的测试温度条件张冠李戴绑定到当前型号数值上（`E04`） |
| **24. 副作用** | 单个句子信息密度高、句式略长（需配合 `F_RSK_C02` 控制单句 ≤ 65 字） |
| **25. 冲突策略** | `STR_CORE_0018`（`NO_OP`）；与过度极限压缩冗余存在软冲突 |
| **26. 协同策略** | `STR_CORE_0008`（证据就近引用）、`STR_CORE_0007`（年份锚定）、`STR_CORE_0004`（参数表） |
| **27. 前置策略** | 无硬前置（`precedence_rank = 25`） |
| **28. 编辑成本** | `edit_cost = 0.02`；`max_edit_ratio = 0.10`；`max_shrink_ratio = 0.05` |
| **29. 完成判定** | `F_EXT_C04` 提升、`F_ART_09` 降低、闭卷核验全部条件-数值归属正确 |
| **30. 回滚条件** | 条件归属错配（`E04`）或长句比例飙升致可读性显著恶化 |
| **31. 文献依据** | Aloteibi (*Information* 2026) *Evidence Fragmentation*；Xu et al. (2026, `arXiv:2608.11390`) VCR；`LIVE-GEO` (2026) 数值忠实核查 |
| **32. 原始实验数据** | Aloteibi 证实证据跨段分散致召回下降 0.471`【原始论文证据】`；VCR 理论模型表明可核验条件信息提升引擎奖励权重 |
| **33. 证据适用边界** | 仅限含客观量化数据的专业/评测/政策类文本；纯定性叙事不适用 |
| **34. 当前可信程度** | `E1_MECHANISM_HYPOTHESIS`（高事实安全性与机理合理性）`【原始论文证据】【间接证据】` |
| **35. 后续验证实验** | 对比“裸数值稿”与“同句工况绑定稿”在 `M08 事实正确采纳率` 与 `M09 引文支撑度` 上的差异 |
| **36. 生命周期与失效条件** | `S2_CANDIDATE_DSL`；即便引用率提升微弱，只要显著提升 `M08/M09` 忠实度仍可保留为质量保障策略 |

---

#### 策略卡 07：`STR_CORE_0007` — 时效与年份锚定（Inline Temporal Anchor）

| 字段序号与名称 | 完整规格内容 |
| :--- | :--- |
| **1. 策略ID** | `STR_CORE_0007`（历史简写 `STR_07`） |
| **2. 策略名称** | 时效与年份锚定（表头与段首内联精确年份及口径） |
| **3. 父策略** | 证据层 / 时态显式化（`INLINE_TEMPORAL_ANCHOR`） |
| **4. 最小操作（细粒度拆解）** | `OP_07A` 表格标题与列头内联数据年份/季度；`OP_07B` 含时效数据段首补齐“截至 YYYY 年 MM 月”口径；`OP_07C` 相对时间词（“今年/去年/近期”）替换为绝对年份（共 3 项原子操作） |
| **5. 解决的问题** | 正文使用“今年”“最新”“近年”等相对时间词，或表格仅在文首提过一次年份，切片被检索时引擎无法判断数据时效而弃用或误当过期信息 |
| **6. 作用机制** | 在每个含时效数据的独立切片内嵌入精确绝对时间锚点，对齐中文引擎的高时效敏感排序（半衰期 39/68 天） |
| **7. 适用文章类型** | 政策规则、考研/招生分数线、产品报价、行业统计报告、软件版本说明 |
| **8. 适用查询意图** | 时效敏感类全意图（如“2026/2027 年……”“最新……”） |
| **9. 适用目标平台** | 豆包、DeepSeek、Kimi、元宝、通义、文心、ChatGPT、Gemini（中文引擎实证强敏感） |
| **10. 所需输入特征** | `F_ART_13`（年份锚定率 <0.60）、`F_ART_06`（数值密度 >0）、`F_HIST_C03`（文章龄期） |
| **11. 触发条件** | `F_ART_13 < 0.60` 且 `F_ART_06 > 0` 且存在已核验 `temporal_metadata` |
| **12. 禁止触发条件** | **严禁给旧数据伪标最新年份（硬红线 `E05`）**；严禁给无确定年份的估算值强打官方年份标签；与时间无关的经典定理科普 |
| **13. 前置事实要求** | 必须由 `factual_claims.valid_period` 或原件发布时间提供确切 `temporal_metadata` |
| **14. 所需证据等级** | `B` 级及以上（官方公告/报告真实日期） |
| **15. 操作目标块** | `table_and_lead`（表格标题/列头及含时效数据段落首句） |
| **16. 允许修改范围** | 将“今年/最新/近期”替换为真实绝对年份（如“2025 年一志愿全日制”），在表头/段首注明统计截止日期 |
| **17. 禁止修改范围** | 严禁更改数据采集年份以冒充新鲜度；严禁修改冻结合同/公告文本 |
| **18. 执行步骤** | ① 扫描含相对时间词或无年份标注的数值块/表格；② 查询 `factual_claims.valid_period` 确认真实口径；③ 内联绝对年份与范围（如“2025 年复试线”）；④ 校验无 `E05` 伪造新鲜度违规 |
| **19. 修改前示例（演示）** | “| 院校 | 复试线 | 录取人数 | ... 去年复试线整体上浮明显。” |
| **20. 修改后示例（演示）** | “| 院校 | 2025年一志愿全日制复试线(分) | 2025年统考拟录取人数(人) | ... 依据各校研招网公开数据，2025 年样本院校复试线较 2024 年有所上浮。” |
| **21. 预期改善的特征** | `F_ART_13`（<0.6→≥0.9）、`F_FCT_C02`（有效期健康度清晰化） |
| **22. 必须保持不变的特征** | 原始统计数值与真实时间归属（`E05 = 0`） |
| **23. 失败案例** | 将 2024 年旧分数线强行改标为“2026 年最新分数线”以博取时效加权，触发 `E05` 一票否决 |
| **24. 副作用** | 表格列头变长可能在窄屏设备折行 |
| **25. 冲突策略** | `STR_CORE_0018`（`NO_OP`） |
| **26. 协同策略** | `STR_CORE_0004`（参数表）、`STR_CORE_0017`（先消解过期冲突再锚定有效年份） |
| **27. 前置策略** | 无硬前置（若有过期数据须先执行 `STR_CORE_0017`；`precedence_rank = 28`） |
| **28. 编辑成本** | `edit_cost = 0.02`；`max_edit_ratio = 0.08`；`max_shrink_ratio = 0.10` |
| **29. 完成判定** | `F_ART_13 >= 0.85`、消除关键块相对时间词、`E05` 核验为 0 |
| **30. 回滚条件** | 出现时间口径与 `valid_period` 不一致（`E05`） |
| **31. 文献依据** | Tao et al. (2026, `arXiv:2607.15771`) *What Do Chinese-Language Generative Search Engines Cite and Surface?* |
| **32. 原始实验数据** | 160,860 条中文引文实证显示高时效查询被引半衰期仅 **39 天**、低时效查询 **68 天**`【真实平台实验】【原始论文证据】` |
| **33. 证据适用边界** | 仅证明“时效锚定与新鲜度是中文平台显著观测因子”，单改写年份锚点的净因果效应仍待配对实验验证 |
| **34. 当前可信程度** | `E1_MECHANISM_HYPOTHESIS`（强观测实证支撑）`【真实平台实验】【待验证假设】` |
| **35. 后续验证实验** | 考研/政策类文章单因素对照（相对时间表述 vs 切片内联绝对年份口径） |
| **36. 生命周期与失效条件** | `S2_CANDIDATE_DSL`；若跨期到达下一年度（如 2027 年）自动触发 `F_FCT_C02` 复检与刷新提醒 |

---

#### 策略卡 08：`STR_CORE_0008` — 证据就近引用（Relocate Source Near Claim）

| 字段序号与名称 | 完整规格内容 |
| :--- | :--- |
| **1. 策略ID** | `STR_CORE_0008`（历史简写 `STR_08`） |
| **2. 策略名称** | 证据就近引用（权威出处与主张同段聚合） |
| **3. 父策略** | 证据层 / 抗碎片化（`RELOCATE_SOURCE_NEAR`） |
| **4. 最小操作（细粒度拆解）** | `OP_08A` 文末参考出处内联映射至对应主张句；`OP_08B` 权威机构名+报告/标准号+年份三要素补全；`OP_08C` 错配引用剥离修正（共 3 项原子操作） |
| **5. 解决的问题** | 关键主张在正文第 2 段，而数据出处或参考文献堆在文末，RAG 切片只召回第 2 段时失去权威背书，降低引文采信度 |
| **6. 作用机制** | 消除证据碎片化，使单个检索切片同时携带“断言 + 真实权威出处”，既提升归因可信度又防止引擎幻觉挂链 |
| **7. 适用文章类型** | 评测、白皮书、行业研究、政策分析、医学/科普/教育资讯 |
| **8. 适用查询意图** | 全意图（尤以高风险 YMYL、B2B 选型、政策规则为重） |
| **9. 适用目标平台** | 跨 8 平台通用假设（Aggarwal Cite Sources 在模拟环境显著正向） |
| **10. 所需输入特征** | `F_ART_09`（证据碎片化 >0.60）、`F_ART_07`（权威出处标注率 <0.60）、`F_FCT_C04`（引用完整率） |
| **11. 触发条件** | `F_ART_09 > 0.60` 或（`F_ART_07 < 0.60` 且原稿或事实库具备对应真实来源） |
| **12. 禁止触发条件** | **严禁伪造不存在的机构、论文、报告或 URL（硬红线 `E02`）**；严禁把不支持该句子的来源强行挂上（`E03`）；禁止改动冻结法律条款块 |
| **13. 前置事实要求** | 需由 `citations[]` 或 `factual_claims.source_material_id` 提供经核验的真实 `source_citation` |
| **14. 所需证据等级** | `A/B` 级优先（C 级需显式注明为第三方/行业媒体，严禁升级伪装为官方） |
| **15. 操作目标块** | `target_paragraphs`（含未就近溯源的核心断言段） |
| **16. 允许修改范围** | 在断言所在句末或段内以内联括号/自然从句补充真实出处名称、编号与年份 |
| **17. 禁止修改范围** | 严禁杜撰任何链接、标准号或权威背书；严禁删除文末原有完整参考列表 |
| **18. 执行步骤** | ① 识别缺就近出处的客观断言块；② 从文档 `citations[]` 或 `client_materials` 匹配真实支持该断言的出处；③ 在主张同句嵌入“（来源：机构名《文档/报告名》，年份）”；④ 逐条做出处支持度核验（`E03 = 0`） |
| **19. 修改前示例（演示）** | “研究表明，检索排位对同站 AI 引用的方差解释力远高于 FAQ 和 Schema 等表面特征。”（文末第 15 条才列出 Chen & Koudas 2026） |
| **20. 修改后示例（演示）** | “多伦多大学 Chen 与 Koudas（2026，`arXiv:2610.15033`）基于约 16 万次回答的同站固定效应分析显示，引擎内部检索排位解释了 32% 的同站引用方差，而 FAQ 与 Schema 等 14 项页面表面特征合计仅解释 2.8%。” |
| **21. 预期改善的特征** | `F_ART_07`（上升）、`F_ART_09`（下降）、`F_FCT_C04`（引用完整率上升） |
| **22. 必须保持不变的特征** | `E02 = 0`（零伪造来源）、`E03 = 0`（零引用错配）、冻结块不变 |
| **23. 失败案例** | 把一篇仅研究英文模拟环境的论文出处就近挂到“国产六大平台全面有效”的主张后，构成严重来源错配（`E03`） |
| **24. 副作用** | 密集括号出处过多可能轻微打断纯叙事阅读流畅度（建议每段 ≤ 2 处核心出处） |
| **25. 冲突策略** | `STR_CORE_0018`（`NO_OP`） |
| **26. 协同策略** | `STR_CORE_0006`（数值条件绑定）、`STR_CORE_0013`（补充一手事实同步附出处） |
| **27. 前置策略** | 无硬前置（`precedence_rank = 22`） |
| **28. 编辑成本** | `edit_cost = 0.02`；`max_edit_ratio = 0.10`；`max_shrink_ratio = 0.05` |
| **29. 完成判定** | `F_ART_07` 提升、`F_ART_09` 下降、全部新增出处通过 `source_material_id` / URL 真实性核查 |
| **30. 回滚条件** | 检出任一 `E02`（伪造来源）或 `E03`（来源不支持主张） |
| **31. 文献依据** | Aggarwal et al. (KDD 2024) *Cite Sources*；Aloteibi (*Information* 2026) *Evidence Fragmentation*；Liu et al. (EMNLP 2023) |
| **32. 原始实验数据** | Aggarwal 表 1 *Cite Sources* 录得 **+27.5% PAWC**（主观印象 +13.5%）`【原始论文证据】`；Aloteibi 证实证据分散致召回降 0.471`【原始论文证据】` |
| **33. 证据适用边界** | 模拟环境与检索碎片化机理充分，但在国内真实平台（尤以生态内信源偏好明显的平台）的净增益仍待验证 |
| **34. 当前可信程度** | `E1_MECHANISM_HYPOTHESIS`（高优先级候选）`【原始论文证据】【间接证据】` |
| **35. 后续验证实验** | 文末集中参考（`NO_OP`）vs 主张同段就近引用（纯位置重组单因素 RCT） |
| **36. 生命周期与失效条件** | `S2_CANDIDATE_DSL`；若上游外部引用链接失效（404）自动告警并触发出处复审 |

---

#### 策略卡 09：`STR_CORE_0009` — 实体名称明确化（Mirror Entity Meta）

| 字段序号与名称 | 完整规格内容 |
| :--- | :--- |
| **1. 策略ID** | `STR_CORE_0009`（历史简写 `STR_09`） |
| **2. 策略名称** | 实体名称明确化（标题与核心段实体全称及核心查询词显式覆盖） |
| **3. 父策略** | 实体层 / 查询语义层（`MIRROR_ENTITY_META`；对应“关键词优化”的白帽精细化拆解主体） |
| **4. 最小操作（细粒度拆解）** | `OP_09A` 品牌/产品/机构标准全称补全；`OP_09B` 首次出现缩写与中文全称显式绑定；`OP_09C` 标题与首段核心查询实体词对齐；`OP_09D` 主体与核心属性显式绑定；`OP_09E` 关键词堆砌检测与抑制（共 5 项原子操作，严格区别于黑帽 Keyword Stuffing） |
| **5. 解决的问题** | 原稿标题“标题党”或首屏仅用“这款神器/我们机构/该型号”指代，导致 BM25 词面召回丢失与跨引擎实体归属消歧失败 |
| **6. 作用机制** | 在标题、首段与核心小节显式锚定标准实体全称与核心查询实词，打通“BM25 词面召回 + 稠密语义对齐 + 实体知识图谱归属”三道关口，同时硬控词频防堆砌惩罚 |
| **7. 适用文章类型** | 全文体（评测、教程、白皮书、产品页、课程页、政策页） |
| **8. 适用查询意图** | 全意图（含品牌词与无品牌词对比/选型问法） |
| **9. 适用目标平台** | 跨 8 平台基础召回强假设（SAGEO Arena + CNGEO 双向支撑，但须严控堆砌红线） |
| **10. 所需输入特征** | `F_ART_03`（标题与首屏实体覆率 <0.70）、`F_SEM_C01`（查询核心词覆率）、`F_SEM_C03`（实体消歧度） |
| **11. 触发条件** | `F_ART_03 < 0.70` 或 `F_SEM_C01 < 0.65` 或 `F_SEM_C03 < 0.75` |
| **12. 禁止触发条件** | **关键词密度超上限（单核心词在首屏出现 ≥ 3 次或全篇词频密度 > 3.5%，防 Aggarwal −8.3% 关键词堆砌惩罚）**；严禁无依据塞入无关热门品牌蹭流量（防 `E08`） |
| **13. 前置事实要求** | 不新增事实；实体全称/别名严格取自租户 `brands` / `products_services` 标准字典 |
| **14. 所需证据等级** | `NONE`（实体字典核验） |
| **15. 操作目标块** | `metadata_and_headings`（标题 H1、首段 `lead_paragraph` 及首次提及实体的段落） |
| **16. 允许修改范围** | 仅将泛指词（“本产品/该校/该软件”）或残缺简称补全为标准全称（首次附缩写），并在不破坏语法的前提下自然对齐 1–2 个主查询核心词 |
| **17. 禁止修改范围** | 严禁关键词机械重复堆砌；严禁改坏高流量老文既有的核心 SEO H1 词干；严禁修改冻结块 |
| **18. 执行步骤** | ① 比对标题/首段与租户标准实体词典及 `QueryContext` 核心实词；② 替换模糊泛指为“全称（缩写）”；③ 检查词频上限与自然可读性；④ 复测 BM25 分不降反升且改幅 `<= 0.05` |
| **19. 修改前示例（演示）** | 标题：《避坑！这款测距神器你真的选对了吗？》；首段：“很多工厂买了它之后才发现精度不够……” |
| **20. 修改后示例（演示）** | 标题：《高精度激光位移传感器自动化产线选型避坑指南：以申通测控 LD-500 为例》；首段：“在自动化产线选型高精度激光位移传感器（如申通测控 LD-500）时，工程师需优先核查……” |
| **21. 预期改善的特征** | `F_ART_03`（<0.7→1.0）、`F_SEM_C01`（上升）、`F_SEM_C03`（上升）、`F_QRY_01`（BM25 对齐提升） |
| **22. 必须保持不变的特征** | 原文全部客观事实不变、自然可读性不降、不触发反作弊堆砌红线 |
| **23. 失败案例** | 为追求关键词覆盖，在 200 字首段内连续塞入 7 次“考研 408 辅导班推荐”，触发大模型反作弊降权（模拟 Aggarwal −8.3%）且人类观感极差 |
| **24. 副作用** | 若修改高流量存量页的 H1 标题，短期可能引起传统搜索引擎排名重估波动（高流量页优先改首段而不动 H1） |
| **25. 冲突策略** | `STR_CORE_0018`（`NO_OP`）；若与极端压缩冲突则优先保留实体全称 |
| **26. 协同策略** | `STR_CORE_0010`（段落自包含）、`STR_CORE_0011`（标题重构）、`STR_CORE_0015`（术语统一） |
| **27. 前置策略** | 无前置依赖，且是 `STR_10 / STR_11 / STR_15` 的基础前置策略（`precedence_rank = 10`） |
| **28. 编辑成本** | `edit_cost = 0.01`（极低微创成本）；`max_edit_ratio = 0.05`；`max_shrink_ratio = 0.05` |
| **29. 完成判定** | `F_ART_03 >= 0.90`、核心实体密度在安全区间内、BM25 分较原稿持平或上升 |
| **30. 回滚条件** | 触发关键词堆砌检测、核心查询 BM25 掉分或人工判定语义生硬 |
| **31. 文献依据** | Kim et al. (KDD 2026) *SAGEO Arena*；李彤等 (《软件学报》2026) *CNGEO*；Aggarwal et al. (KDD 2024) *Keyword Stuffing* 反证 |
| **32. 原始实验数据** | CNGEO 固定 5 源“关键词强化”相对提升 **+25.84%**（首位）；SAGEO 证实结构/标题词面保真对首阶段检索至关重要；Aggarwal 证实过度堆砌 **−8.3% PAWC**`【原始论文证据】` |
| **33. 证据适用边界** | 混合检索下的“自然实体覆盖 vs 堆砌惩罚”精确拐点尚未在中文真实平台测得（关联 `GEO-037`） |
| **34. 当前可信程度** | `E2_SANDBOX_ONLY`（最高机理确定性的低成本首期基础策略）`【原始论文证据】【存在争议】` |
| **35. 后续验证实验** | 梯度密度对照实验（自然全称 1–2 次 vs 强化 3–4 次 vs 过度堆砌），测定中文混合检索与真实平台拐点 |
| **36. 生命周期与失效条件** | `S2_CANDIDATE_DSL`（试点优先晋级）；若出现某平台对长标题惩罚则分平台动态调整标题长度上限 |

---

### 5.3 十八条核心种子策略完整 36 项策略卡（`STR_CORE_0010` 至 `STR_CORE_0018`）

#### 策略卡 10：`STR_CORE_0010` — 段落语义自包含（Disambiguate Pronoun & Self-Contained Block）

| 字段序号与名称 | 完整规格内容 |
| :--- | :--- |
| **1. 策略ID** | `STR_CORE_0010`（历史简写 `STR_10`） |
| **2. 策略名称** | 段落语义自包含（消除裸代词指代与跨段语义断裂） |
| **3. 父策略** | 表达层 / 可提取性优化（`DISAMBIGUATE_PRONOUN`） |
| **4. 最小操作（细粒度拆解）** | `OP_10A` 段首裸代词（“它/其/该方案/前者/后者”）回填明确实体主语；`OP_10B` 隐式零主语句主语补全；`OP_10C` 跨段回指词（“如上所述/上述指标”）转为独立可解语义（共 3 项原子操作） |
| **5. 解决的问题** | RAG 检索器按段落/固定长度切块后，单独召回某一段落时因缺少上文主语而无法判断“它”指代哪款产品或哪项政策 |
| **6. 作用机制** | 恢复单段落的独立语义完整性（Chunk-Level Self-Containedness），降低切块后稠密编码失真与生成归属张冠李戴风险 |
| **7. 适用文章类型** | 多产品对比长文、深度评测、长篇教程、多条款政策解读 |
| **8. 适用查询意图** | 全意图 |
| **9. 适用目标平台** | 跨 8 平台 RAG 切片通用假设（尤利于 DeepSeek/Kimi 等长文切片抽取） |
| **10. 所需输入特征** | `F_ART_15`（段落语义自包含度 <0.75）、`F_EXT_C02`（跨段依赖率）、`F_STR_C04`（独立语义单元率） |
| **11. 触发条件** | `F_ART_15 < 0.75` 或 `F_EXT_C02 > 0.30` |
| **12. 禁止触发条件** | 单段短文（`< 3` 段）；禁止改动物理冻结块；多主体指代不明确时严禁主观猜测主语（须人工确认） |
| **13. 前置事实要求** | 不新增外部事实；补回的主语必须 100% 唯一对应上文明确先行词 |
| **14. 所需证据等级** | `NONE`（文本内指代消解核验） |
| **15. 操作目标块** | `target_paragraphs`（段首 30 字内含裸代词或跨段回指的段落块） |
| **16. 允许修改范围** | 仅将段首及关键结论句中的裸代词替换为明确实体名，保持句内其余全部事实与数值原样 |
| **17. 禁止修改范围** | 严禁改变原句逻辑关系或事实含义；严禁把同一段内每一句都僵硬重复完整品牌全称 |
| **18. 执行步骤** | ① 检出 `F_ART_15` 标记的指代断裂段；② 回溯上文确定唯一先行实体（若存在歧义则跳过并告警）；③ 仅在段首主句将“它/该方案/后者”替换为标准实体简称/全称；④ 校验改幅 `<= 0.08` 且原句事实 0 变化 |
| **19. 修改前示例（演示）** | （第 4 段段首）“此外，它在高反光镜面金属工况下的读数会出现漂移，因此上述场景建议优先改用共聚焦位移方案。” |
| **20. 修改后示例（演示）** | （第 4 段段首）“此外，**LD-500 激光位移传感器**在高反光镜面金属工况下的读数会出现漂移，因此针对镜面金属测厚场景建议优先改用光谱共聚焦位移方案。” |
| **21. 预期改善的特征** | `F_ART_15`（<0.75→≥0.95）、`F_EXT_C02`（下降）、`F_STR_C04`（上升） |
| **22. 必须保持不变的特征** | 原文事实语义 100% 等价、冻结块不变、实体词频不过度堆砌 |
| **23. 失败案例** | 上文同时讨论 A/B 两款软件，LLM 在第 5 段把“它支持私有化部署”错误消解为不支持私有化的 B 软件，酿成严重事实错误（`E04`） |
| **24. 副作用** | 轻微增加实体重复次数（单段内仅改段首 1 处可有效避免读感机械） |
| **25. 冲突策略** | `STR_CORE_0018`（`NO_OP`） |
| **26. 协同策略** | `STR_CORE_0009`（先确定标准实体全称）、`STR_CORE_0008`（证据同段聚合） |
| **27. 前置策略** | 硬前置：`STR_CORE_0009`（统一实体名称后再回填；`precedence_rank = 35`） |
| **28. 编辑成本** | `edit_cost = 0.015`；`max_edit_ratio = 0.08`；`max_shrink_ratio = 0.05` |
| **29. 完成判定** | `F_ART_15 >= 0.90`、段首裸代词清零、闭卷实体归属核验 0 错误 |
| **30. 回滚条件** | 出现先行词指代错配（`E04`）或重复堆砌告警 |
| **31. 文献依据** | Günther et al. (2024) *Late Chunking*；Aloteibi (2026) *Evidence Fragmentation*；CNGEO (2026) |
| **32. 原始实验数据** | Late Chunking 证实保留指代上下文的切片检索显著优于盲切块`【原始论文证据】`；GEO 单因素真网净效应尚待实测 |
| **33. 证据适用边界** | 在长篇多实体文章上机理价值最高；在仅含单一主体的短文上收益有限 |
| **34. 当前可信程度** | `E1_MECHANISM_HYPOTHESIS`（低风险高合理性微创）`【间接证据】【待验证假设】` |
| **35. 后续验证实验** | 多产品评测长文对照实验（原代词稿 vs 段首实体自包含微创稿） |
| **36. 生命周期与失效条件** | `S2_CANDIDATE_DSL`；若主流引擎全面采用全文档长窗口无切块阅读致单段自包含边际收益归零，则转 `S13` |

---

#### 策略卡 11：`STR_CORE_0011` — 层级标题重构（Restructure Headings）

| 字段序号与名称 | 完整规格内容 |
| :--- | :--- |
| **1. 策略ID** | `STR_CORE_0011`（历史简写 `STR_11`） |
| **2. 策略名称** | 层级标题重构（规范 H1–H3 树并对齐问题维度） |
| **3. 父策略** | 信息结构层（`RESTRUCTURE_HEADINGS`） |
| **4. 最小操作（细粒度拆解）** | `OP_11A` 跳级/伪加粗标题规范化为标准 H2/H3 标签；`OP_11B` 含糊文学小标题（如“结语/那些事”）改为问题维度语义小标题；`OP_11C` 超长无标题正文块（>800 字）按语义主题切分补 H2/H3（共 3 项原子操作） |
| **5. 解决的问题** | 长文无小标题或标题空洞（如“一、概述 二、分析 三、总结”），导致 Document IR 与引擎原生切片面包屑毫无检索信息量 |
| **6. 作用机制** | 构建干净的 H1→H2→H3 语义树，使搜索引擎切块器自动继承高信息量标题面包屑，提升结构字段检索召回 |
| **7. 适用文章类型** | 杂乱长稿、PDF 转出稿、公众号长文、旧版技术文档 |
| **8. 适用查询意图** | 全意图 |
| **9. 适用目标平台** | 跨 8 平台结构基础假设（SAGEO Arena 结构字段效应支撑） |
| **10. 所需输入特征** | `F_ART_10`（标题层级完整度 <0.60）、`F_STR_C01`（平均段落长）、`F_HIST_C01`（自然流量档） |
| **11. 触发条件** | `F_ART_10 < 0.60` 且全文字数 `>= 600` |
| **12. 禁止触发条件** | **高自然流量稳定页（`F_HIST_C01 == 2`）严禁修改页面 URL 与 H1 主标题（仅允许优化 H2/H3）**；短文 `< 500` 字 |
| **13. 前置事实要求** | 不新增事实；小标题必须准确概括其下属段落真实内容，严禁“标题党”超范围概括 |
| **14. 所需证据等级** | `NONE` |
| **15. 操作目标块** | `headings_only`（H2/H3 标题块及超长节分隔点） |
| **16. 允许修改范围** | 修正标题层级跳级（如 H1 直接跳 H4）、将泛化小标题改写为“实体 + 维度/问题”语义标题 |
| **17. 禁止修改范围** | 严禁改动高流量页 H1 与 URL slug；严禁篡改冻结条款编号标题（如“第三条 违约责任”） |
| **18. 执行步骤** | ① 检查 Document IR 标题树跳级与超长无标题区间；② 若 `F_HIST_C01 == 2` 则锁定 H1 为只读；③ 按下属段落核心事实重写空泛 H2/H3（对齐 `QueryContext` 维度词）；④ 校验总改幅 `<= 0.08` |
| **19. 修改前示例（演示）** | `## 二、性能表现`（下属段落实际讲的是“常温精度、温漂特性与采样频率实测参数”） |
| **20. 修改后示例（演示）** | `## 二、LD-500 重复精度、采样频率与温漂特性实测参数` |
| **21. 预期改善的特征** | `F_ART_10`（<0.6→≥0.9）、`F_QRY_01`、`F_EXT_C05`（切片面包屑完整度） |
| **22. 必须保持不变的特征** | 高流量页 H1/URL 零改动、正文事实 100% 不变、冻结块不变 |
| **23. 失败案例** | 对官网核心自然流量页擅自重写 H1 主标题，导致传统 Google/百度核心大词排名下跌 15% |
| **24. 副作用** | 标题过长（>28 字）在目录导航栏显得臃肿 |
| **25. 冲突策略** | `STR_CORE_0018`（`NO_OP`） |
| **26. 协同策略** | `STR_CORE_0009`（实体全称前置）、`STR_CORE_0002`（标题规范后再生成结构化摘要） |
| **27. 前置策略** | 硬前置：`STR_CORE_0009`（`precedence_rank = 15`） |
| **28. 编辑成本** | `edit_cost = 0.02`；`max_edit_ratio = 0.08`；`max_shrink_ratio = 0.05` |
| **29. 完成判定** | `F_ART_10 >= 0.85`、无 H1→H3/H4 跳级、高流量页 H1 哈希未变 |
| **30. 回滚条件** | 高流量页 H1 被误改、标题与下属段落内容不符（`E03`）或自然搜索展示下跌 |
| **31. 文献依据** | Kim et al. (KDD 2026) *SAGEO Arena*；Chen & Koudas (2026) |
| **32. 原始实验数据** | SAGEO Arena 证实标题/结构字段在全管线首阶段检索中起到稳定增益且缓解纯文本改写掉分`【原始论文证据】` |
| **33. 证据适用边界** | 对本身标题规范的成熟稿件边际增益极低，仅针对结构混乱稿件触发 |
| **34. 当前可信程度** | `E1_MECHANISM_HYPOTHESIS`（低风险结构基础设施策略）`【原始论文证据】【间接证据】` |
| **35. 后续验证实验** | 杂乱长稿对照实验（原无/泛标题稿 vs H2/H3 语义标题重构稿） |
| **36. 生命周期与失效条件** | `S2_CANDIDATE_DSL`；持续监测 H2 改写对 `M04 引用率` 与 `M13 自然点击` 双指标影响 |

---

#### 策略卡 12：`STR_CORE_0012` — 问题覆盖补充（Add Subquery Section）

| 字段序号与名称 | 完整规格内容 |
| :--- | :--- |
| **1. 策略ID** | `STR_CORE_0012`（历史简写 `STR_12`） |
| **2. 策略名称** | 问题覆盖补充（面向 Fan-Out 最薄弱子问新增独立小节） |
| **3. 父策略** | 查询语义层 / 信息增益（`ADD_SUBQUERY_SECTION`） |
| **4. 最小操作（细粒度拆解）** | `OP_12A` Fan-Out 最差 20% 子问缺口定位；`OP_12B` 检索授权事实库匹配子问证据；`OP_12C` 新增独立 H2/H3 子问解答小节（共 3 项原子操作） |
| **5. 解决的问题** | 现代生成式搜索引擎会对用户主提问自动展开多条 Query Fan-Out 衍生子查询（仅 ~9% 原词匹配，Terra & Cortiz 2026）；若文章遗漏关键子问维度则无法进入候选池 |
| **6. 作用机制** | 直接弥补文章相对目标问题簇的语义与信息盲区，显著抬升全簇最弱子问的重排分下界，打开进入生成上下文窗口的通道 |
| **7. 适用文章类型** | 选型指南、教程、深度评测、课程/产品综合介绍页 |
| **8. 适用查询意图** | `comparison / howto / troubleshooting / review` |
| **9. 适用目标平台** | 跨 8 平台高杠杆核心候选（对齐 ChatGPT/Gemini/DeepSeek/Kimi 多跳/扇出检索机理） |
| **10. 所需输入特征** | `F_QRY_02`（Fan-Out 最差 20% 子问重排分 <0.45）、`F_FCT_C05`（可用未引独家事实数 >0） |
| **11. 触发条件** | `F_QRY_02 < 0.45` 且 `FactRepository` 中存在支撑该缺失子问的 A/B 级 `subquery_fact` |
| **12. 禁止触发条件** | **事实库无对应真实资料时严禁由 LLM 自行发挥硬写（必须降级为 `REQUEST_MISSING_FACTS`）**；插入子问与原文主题偏离致 `F_SEM_C05` 失焦（应转 `SPLIT_ARTICLES` 拆新文） |
| **13. 前置事实要求** | 强制要求 `subquery_fact` 授权事实白名单（至少 2 条有效原子事实支撑 1 个新增小节） |
| **14. 所需证据等级** | `B` 级及以上 |
| **15. 操作目标块** | `section_insert`（在正文合理逻辑位置插入 1 个新 H2/H3 小节） |
| **16. 允许修改范围** | 新增 1 个 200–400 字独立小节，标题直接对应子问核心维度，段内 100% 绑定授权事实 |
| **17. 禁止修改范围** | 严禁改动既有冻结块；严禁为了覆盖 10 个子问把单篇文章撑成万字大杂烩 |
| **18. 执行步骤** | ① 定位 `F_QRY_02` 最低的 1–2 个高商业价值子问；② 核验租户 `factual_claims` 有充分事实支撑（不足即跳过/报缺料）；③ 依据授权事实生成独立小节（首句直答+数据+条件+出处）；④ 复测 `F_QRY_02` 提升且总改幅 `<= 0.18` |
| **19. 修改前示例（演示）** | 《2027 计算机 408 考研择校指南》只写了院校分数线，完全未覆盖衍生高频子问“跨考 408 无本科实验背景在复试机试中的真实备考门槛” |
| **20. 修改后示例（演示）** | 新增小节 `## 四、跨考生复试机试与项目经历要求（基于 6 所样本院校 2025 复试细则）`：“依据 6 所样本院校 2025 年公开复试工作办法，其中 4 所设有上机编程考核（占比复试总成绩 20%–35%，允许语言含 C/C++/Python），跨考生须至少提前 4 个月完成基础数据结构代码实现训练……”（全引自已入库 A 级官方细则） |
| **21. 预期改善的特征** | `F_QRY_02`（<0.45→≥0.60）、`F_SEM_C06`（意图匹配度上升） |
| **22. 必须保持不变的特征** | 既有主题聚焦度不崩坏、闭卷事实 0 冲突、原核心段落重排分不降 |
| **23. 失败案例** | 缺少真实资料却让 LLM 编造“该软件支持等保四级与国产全栈信创适配”小节，触发 `E01` 严重法律与事实事故 |
| **24. 副作用** | 篇幅增长可能稀释原有单点关键词密度（须经本地重排校验无悬崖掉分） |
| **25. 冲突策略** | `STR_CORE_0018`（`NO_OP`）；与全文极限压缩策略互斥 |
| **26. 协同策略** | `STR_CORE_0013`（前置注入独家事实）、`STR_CORE_0011`（标题结构统一） |
| **27. 前置策略** | 硬前置：`STR_CORE_0013`（`precedence_rank = 40`） |
| **28. 编辑成本** | `edit_cost = 0.05`（较高改幅与审核成本）；`max_edit_ratio = 0.18`；`max_shrink_ratio = 0.05` |
| **29. 完成判定** | 新增小节全句溯源至 `authorized_fact_ids`、本地 `bge-reranker-v2-m3` 目标子问分提升 ≥ 0.10 且主问分不降 |
| **30. 回滚条件** | 触发 `E01/E04` 事实红线，或主问本地重排分下降 > 5% |
| **31. 文献依据** | Terra & Cortiz (2026, `arXiv:2612.03698`) *External Auditing of Query Fan-Out*；Chen & Koudas (2026)；Tian et al. (NeurIPS 2026) *AgentGEO* |
| **32. 原始实验数据** | Chen & Koudas 证实检索排位占 32% 引用方差`【原始论文证据】`；AgentGEO 通过诊断信息缺失并定向修补显著降低 43% 零引用率`【原始论文证据】` |
| **33. 证据适用边界** | 高度依赖代理 Fan-Out 子问是否准确贴合目标真实平台内部扇出逻辑 |
| **34. 当前可信程度** | `E1_MECHANISM_HYPOTHESIS`（高杠杆核心候选）`【原始论文证据】【待验证假设】` |
| **35. 后续验证实验** | 在留出未见监测子问集上验证新增事实小节的泛化引用增益（防过拟合诊断问题集） |
| **36. 生命周期与失效条件** | `S2_CANDIDATE_DSL`；若留出问题集无增益而仅在诊断问题集有效，则说明存在过拟合须重构 Fan-Out 生成器 |

---

#### 策略卡 13：`STR_CORE_0013` — 缺失事实补充（Inject Verified Fact）

| 字段序号与名称 | 完整规格内容 |
| :--- | :--- |
| **1. 策略ID** | `STR_CORE_0013`（历史简写 `STR_13`） |
| **2. 策略名称** | 缺失事实补充（注入租户三区分治 A/B 级一手独家事实） |
| **3. 父策略** | 事实内容层 / 信息增益核心引擎（`INJECT_VERIFIED_FACT`） |
| **4. 最小操作（细粒度拆解）** | `OP_13A` 未引用 A/B 级有效 `fact_id` 差集检索；`OP_13B` 独家统计数据/实测指标受控注入（对应白帽“统计数据增强”）；`OP_13C` 独家官方资质/实证案例/政策原文注入；`OP_13D` 注入后跨段定性表述级联一致性扫描（共 4 项原子操作） |
| **5. 解决的问题** | 全网同质化套话文章在多采用者零和博弈下陷入曝光归零（C-SEO Bench / AutoGEO 证实），缺少大模型预训练语料与竞品所没有的独家增量信息 |
| **6. 作用机制** | 向原稿注入仅存于租户闭卷知识库的高信息熵 A/B 级一手实测/公告事实，打破纯改写零和博弈，同步提供 `M08 事实正确采纳率` 的可归因探针锚点 |
| **7. 适用文章类型** | 全文体（只要租户知识库存在未引用的高质量 A/B 级有效事实） |
| **8. 适用查询意图** | 全意图 |
| **9. 适用目标平台** | 跨 8 平台理论最高杠杆策略（Aggarwal Statistics +30.6% PAWC + VCR 可核验事实奖励机理） |
| **10. 所需输入特征** | `F_FCT_C05`（未引 A/B 级独家事实数 >0）、`F_ART_05`（事实声明密度）、`F_ART_06`（量化数值密度）、`F_FCT_C01`（无来源断言比） |
| **11. 触发条件** | `F_FCT_C05 >= 1` 且对应 `factual_claims` 状态为 `ACTIVE`、`source_tier ∈ {'A', 'B'}`、`valid_period @> decided_at` |
| **12. 禁止触发条件** | **知识库无有效 A/B 级独家事实时严禁触发（必须置 `is_feasible = false`，绝不允许 LLM 编造数据）**；禁止引入 `DISPUTED` / `RETRACTED` / `D` 级非权威传闻或自生成内容（防污染） |
| **13. 前置事实要求** | 强前置：`tier_AB_unique_fact`（显式列出授权 `authorized_fact_ids` 白名单） |
| **14. 所需证据等级** | **`A` 或 `B` 级**（严格排除 `C/D` 级未核实传言） |
| **15. 操作目标块** | `target_paragraphs`（与该事实主题最匹配的非冻结段落） |
| **16. 允许修改范围** | 将授权事实以“主体 + 数值/结论 + 条件 + 出处 + 年份”形式自然融入目标段落，并同步清理同段内原有的空泛模糊形容词（如将“速度很快”替换为授权实测数据） |
| **17. 禁止修改范围** | 严禁篡改授权事实数值、单位与适用条件；严禁修改冻结块；严禁引用 `authorized_fact_ids` 之外的任何数字 |
| **18. 执行步骤** | ① 按 `decided_at` 截断检索租户有效 A/B 级未引事实；② 按与主/子问相关性排序挑选 Top 2–5 条入白名单；③ 受控注入目标块并强制 LLM 返回 `cited_fact_ids`；④ 运行跨段级联扫描检查是否存在与新事实冲突的旧定性描述（防 `EditPropBench` 漏改）；⑤ 通过闭卷原子核验 |
| **19. 修改前示例（演示）** | “本系统在复杂场景下部署很快，客户满意度很高，能帮制造企业大幅省钱。”（全为空泛无源营销词） |
| **20. 修改后示例（演示）** | “依据脱敏交付台账（编号 `DEL-2026-018`，样本为 12 家 500–2,000 人离散制造企业，2025–2026 年验收），该 ERP 标准模块云端版平均上线周期为 42 个工作日，私有化本地版平均为 78 个工作日；具体周期受历史物料主数据清洗体量影响。”（100% 源自已确权 B 级事实库） |
| **21. 预期改善的特征** | `F_ART_05`（上升）、`F_ART_06`（上升）、`F_ART_07`（上升）、`F_FCT_C01`（下降）、`F_FCT_C05`（缺口消除） |
| **22. 必须保持不变的特征** | 闭卷事实准确率 100%、冻结块 0 字节变动、跨段级联冲突 = 0 |
| **23. 失败案例** | 注入新的“上线周期 78 天”事实后，未同步更新文末原有“最快一周全厂上线”的旧营销句，造成文内前后矛盾（`EditPropBench` 级联漏改） |
| **24. 副作用** | 若一次性塞入过多无关细节数据会拉低阅读流畅度与主题聚焦度 |
| **25. 冲突策略** | `STR_CORE_0018`（`NO_OP`）；与无视信息保留的极限压缩策略互斥 |
| **26. 协同策略** | 作为 `STR_03`、`STR_04`、`STR_12`、`STR_14` 的核心事实供给底座，具强正向协同（如 $M_{13,4} > 0$ 待验） |
| **27. 前置策略** | 无硬前置（本身为 `STR_03 / STR_04 / STR_12` 的硬前置；若有冲突先跑 `STR_17`；`precedence_rank = 18`） |
| **28. 编辑成本** | `edit_cost = 0.03`；`max_edit_ratio = 0.15`；`max_shrink_ratio = 0.10` |
| **29. 完成判定** | 全部注入事实均匹配 `authorized_fact_ids`、闭卷核验 0 冲突、跨段级联冲突 = 0、`F_FCT_C05` 下降 |
| **30. 回滚条件** | 任一 `E01/E04` 违规、跨段级联矛盾未清除，或客户撤回对应资料授权（`POST /materials/{id}/revoke`） |
| **31. 文献依据** | Aggarwal et al. (KDD 2024) *Statistics Addition*；Xu et al. (2026) *VCR*；Kruthof (2026) *EditPropBench*；Wu et al. (ICLR 2026) *AutoGEO* |
| **32. 原始实验数据** | Aggarwal 表 1 Statistics Addition 录得 **+30.6% PAWC**（主观印象 +22.8%）；LIVE-GEO 警示无核验统计添加易失真；EditPropBench 证实局部事实注入/修改存在 29.5%–85.2% 跨段级联漏改风险`【原始论文证据】` |
| **33. 证据适用边界** | 核心价值在于“增量一手独家真事实”；若只是搬运全网已有公知数据则无法突破零和博弈 |
| **34. 当前可信程度** | `E1_MECHANISM_HYPOTHESIS`（第一版最具信息论理据的核心主攻策略）`【原始论文证据】【工程设计建议】` |
| **35. 后续验证实验** | 独家事实注入组 vs 同字数无新事实纯润色组 vs `NO_OP` 组（主看 `M04 引用率` 与 `M08 独家事实采纳率`） |
| **36. 生命周期与失效条件** | `S2_CANDIDATE_DSL`；当注入事实进入过期货架（`valid_to < now`）或被竞品大面积复制丧失独特性时触发事实更新提醒 |

---

#### 策略卡 14：`STR_CORE_0014` — 适用边界与限制条件（Insert Boundary Block）

| 字段序号与名称 | 完整规格内容 |
| :--- | :--- |
| **1. 策略ID** | `STR_CORE_0014`（历史简写 `STR_14`） |
| **2. 策略名称** | 适用边界与限制条件（独立列出不适用工况、退化边界与排除前提） |
| **3. 父策略** | 事实内容层 / 反夸大可信度工程（`INSERT_BOUNDARY_BLOCK`） |
| **4. 最小操作（细粒度拆解）** | `OP_14A` 不适用工况/人群显式声明小节插入；`OP_14B` 精度/效果退化边界与前置约束补充；`OP_14C` 替代方案客观指引（共 3 项原子操作） |
| **5. 解决的问题** | 软文通篇只夸优点不提局限，易触发生成式引擎“营销软文降权（VCR 惩罚）”且在用户问“XX 有什么缺点/什么情况不能用”时完全失语 |
| **6. 作用机制** | 以客观中立的边界披露建立高可信信源画像，直接命中“排异/避坑/选型边界”类高转化追问，符合 VCR 可核验信用奖励方向 |
| **7. 适用文章类型** | B2B 工业设备、企业软件、医疗/健康合规科普、金融/保险说明、教育课程选型 |
| **8. 适用查询意图** | `review / troubleshooting / comparison`（评测、排异、避坑选型） |
| **9. 适用目标平台** | 跨 8 平台高可信度候选（尤适 DeepSeek/ChatGPT/Gemini 等重逻辑权衡模型） |
| **10. 所需输入特征** | `F_RSK_C01`（营销词密度）、`F_ART_11`（参数表）、事实库 `boundary_spec` 可用性 |
| **11. 触发条件** | 事实库包含客户授权的 `boundary_spec` 且原稿缺少适用限制/排除条件说明 |
| **12. 禁止触发条件** | **无事实依据时严禁模型擅自编造产品缺陷（可能引发商业名誉与事实事故）**；严禁把负面局限放在全篇第一句（易导致模型只截首句造成误杀） |
| **13. 前置事实要求** | 强制要求经客户审核确认的 `boundary_spec` 原子事实 |
| **14. 所需证据等级** | `A/B` 级（产品应用笔记、官方服务协议排除条款、实验极限测试记录） |
| **15. 操作目标块** | `section_insert`（强制位于核心参数/优势介绍之后，如 `STR_04` 表格之后） |
| **16. 允许修改范围** | 新增 1 个 120–250 字《适用工况与选型边界》小节，客观列出“适用场景 + 不适用边界 + 替代建议” |
| **17. 禁止修改范围** | 严禁置于首段第一句；严禁杜撰未经证实的故障或缺陷；严禁修改冻结合同免责条款 |
| **18. 执行步骤** | ① 校验 `boundary_spec` 授权事实存在；② 确定位于核心参数表或核心优势之后的插入锚点；③ 采用中性工程口吻撰写“适用前提 / 性能退化边界 / 替代路径”；④ 闭卷核验零臆造 |
| **19. 修改前示例（演示）** | 工业激光传感器选型文仅称“LD-500 可广泛应用于各类产线精密测距”，未说明镜面金属与透明玻璃测量的物理局限 |
| **20. 修改后示例（演示）** | 新增小节 `## 适用工况与选型边界`：“依据应用笔记 `AN-2026-04`，LD-500 适用于漫反射陶瓷、哑光金属及橡胶表面微米级测距；**不适用边界**：在高反光镜面不锈钢或透明玻璃材质表面，三角反射光斑易发生镜面偏移导致读数漂移，此类工况建议改选光谱共聚焦位移传感器。” |
| **21. 预期改善的特征** | `F_EXT_C04`（条件绑定上升）、`F_SEM_C06`（排异意图匹配上升）、`M09 引文支撑度` |
| **22. 必须保持不变的特征** | 客户品牌客观正面定位不被首句误伤、零虚构缺陷 |
| **23. 失败案例** | 误将“不适用于透明玻璃”放到全文第一句，导致搜索摘要直接截取“LD-500 不适用于……”产生负面印象（`M11` 情感反转） |
| **24. 副作用** | 客户市场部门初期可能担忧暴露边界影响转化（须通过中性客观措辞 + 明确适用优势前置缓解） |
| **25. 冲突策略** | `STR_CORE_0018`（`NO_OP`） |
| **26. 协同策略** | `STR_CORE_0004`（紧跟参数对比表之后）、`STR_CORE_0006`（数值与工况绑定） |
| **27. 前置策略** | 硬前置：`STR_CORE_0004`（当存在参数表时排在表后；若非对比文则可放宽至软前置，`precedence_rank = 45`） |
| **28. 编辑成本** | `edit_cost = 0.03`；`max_edit_ratio = 0.12`；`max_shrink_ratio = 0.05` |
| **29. 完成判定** | 边界块位于核心参数/优势之后、全部限制均绑定 `boundary_spec` `fact_id`、情感与事实核验通过 |
| **30. 回滚条件** | 出现未授权虚构缺陷（`E01`）或排异类以外查询中品牌情感极性 `M11` 显著转负 |
| **31. 文献依据** | Xu, Guo, & Xiong (2026, `arXiv:2608.11390`) *Mechanism Design for Generative Engines (VCR)*；`9B-3` §3.2 |
| **32. 原始实验数据** | VCR 机制证明可核验且诚实披露条件边界的信源在长期均衡中获更高信任权重`【原始论文证据】`；中文实网单因素净增益待测 |
| **33. 证据适用边界** | 高度契合专业 B2B、教育选型与政策类内容；快消情绪广告类内容不适用 |
| **34. 当前可信程度** | `E1_MECHANISM_HYPOTHESIS`（高长期合规与反夸大价值）`【原始论文证据】【待验证假设】` |
| **35. 后续验证实验** | B2B 选型文配对对照（纯优势介绍 vs 优势+参数表+客观工况边界），分别考察推荐率 `M07` 与情感极性 `M11` |
| **36. 生命周期与失效条件** | `S2_CANDIDATE_DSL`；若产品新一代硬件突破了旧边界，需随双时态事实更新同步修订或撤除旧边界描述 |

---

#### 策略卡 15：`STR_CORE_0015` — 关键术语规范（Normalize Terminology）

| 字段序号与名称 | 完整规格内容 |
| :--- | :--- |
| **1. 策略ID** | `STR_CORE_0015`（历史简写 `STR_15`） |
| **2. 策略名称** | 关键术语规范（统一同义异名并“保留通俗词 + 补充正式术语”） |
| **3. 父策略** | 表达层 / 术语工程（`NORMALIZE_TERMINOLOGY`；对“术语增强”的防掉分精细化拆解） |
| **4. 最小操作（细粒度拆解）** | `OP_15A` 通俗口语旁注补充正式行业标准术语（**严禁删除原口语词**）；`OP_15B` 首次出现英文缩写补齐中文全称；`OP_15C` 全文同义异名统一；`OP_15D` 明显错误专业术语修正；`OP_15E` 术语与上位/下位实体关系补充（共 5 项原子操作） |
| **5. 解决的问题** | 同一篇文章内混用多个非标准别名导致语义分散，或全篇纯大白话缺乏权威专业术语判定信号；同时规避盲目替换口语词引发的 BM25 检索掉分 |
| **6. 作用机制** | 采取 **“增量并存而非覆盖替换（Additive Co-existence）”** 机制——保留用户高频搜索口语词以保 BM25 召回（化解 SAGEO −14% 风险），同时并列引入正式标准术语以获生成阶段权威加分（承接 CNGEO +13.48%） |
| **7. 适用文章类型** | 技术白皮书、B2B 方案、医疗/教育/金融/法律专业文章 |
| **8. 适用查询意图** | 全意图（尤以专业问答与对比评测为重） |
| **9. 适用目标平台** | 跨 8 平台条件化候选（须通过混合检索守住 BM25 底线） |
| **10. 所需输入特征** | `F_SEM_C02`（专业术语密度）、`F_SEM_C03`（实体别名一致度）、`F_QRY_01`（BM25 检索对齐） |
| **11. 触发条件** | 存在同实体多别名混用（`F_SEM_C03 < 0.80`）或核心概念仅有通俗说法缺正式术语（`F_SEM_C02` 偏低） |
| **12. 禁止触发条件** | **严禁用生僻学术词删除/覆盖用户真实搜索的高频口语词（防 SAGEO BM25 −14% 掉分）**；严禁改动品牌注册商标与产品官方型号拼写；面向大众纯通俗科普过度堆砌术语 |
| **13. 前置事实要求** | 依赖租户/行业 `terminology_glossary` 权威术语对照表 |
| **14. 所需证据等级** | `A/B` 级（国标、行业标准词典或官方手册术语表） |
| **15. 操作目标块** | `global_lexical`（非冻结块的术语首现及混用处） |
| **16. 允许修改范围** | 首次出现通俗词时以括号补充正式术语（如“防爆证（Ex d IIC T6 隔爆认证）”）；统一后文混乱别名；修正明显错用术语 |
| **17. 禁止修改范围** | 严禁删除高频用户搜索词；严禁改写冻结块；严禁把普通概念强行“黑话化” |
| **18. 执行步骤** | ① 扫描正文术语别名冲突与可补充的行业标准术语；② 对照 `terminology_glossary` 生成并存替换表；③ 执行“口语词（标准术语）”增量改写并统一混乱别名；④ 本地复测 BM25 得分 ≥ 原稿且改幅 `<= 0.06` |
| **19. 修改前示例（演示）** | “这款测距头精度很稳，不容易受温度影响，也不怎么挑颜色。”（同一文后段又交替称“激光头”“测厚仪”“光电探头”） |
| **20. 修改后示例（演示）** | “这款**激光位移传感器（简称测距探头）**具备优异的**重复精度**与**温度漂移抑制（温漂系数 ±0.01% F.S./℃）**能力，对不同反射率漫反射表面适应性良好。”（后文统一使用“激光位移传感器”） |
| **21. 预期改善的特征** | `F_SEM_C02`（上升）、`F_SEM_C03`（上升）、`F_QRY_01`（不降反升） |
| **22. 必须保持不变的特征** | 用户原口语查询词 BM25 命中率不降、原事实零变更、可读性不恶化 |
| **23. 失败案例** | 将面向考研新手文章里的“考研报录比”“国家线”全部替换成生僻统计学/行政公文词，导致考生口语查询 BM25 召回暴跌（复现 SAGEO −14% 负向） |
| **24. 副作用** | 括号并列术语过多会使行文显得学术化/冗长（限每核心概念首次出现并列 1 次） |
| **25. 冲突策略** | `STR_CORE_0018`（`NO_OP`） |
| **26. 协同策略** | `STR_CORE_0009`（实体全称明确）、`STR_CORE_0005`（标准定义句） |
| **27. 前置策略** | 硬前置：`STR_CORE_0009`（`precedence_rank = 12`） |
| **28. 编辑成本** | `edit_cost = 0.015`；`max_edit_ratio = 0.06`；`max_shrink_ratio = 0.05` |
| **29. 完成判定** | 同实体混用别名清零、本地 BM25 分 ≥ 原稿、无过度“黑话化”人工打回 |
| **30. 回滚条件** | 本地 BM25 或重排分较原稿下降 > 3%，或误改注册商标/型号 |
| **31. 文献依据** | 李彤等 (《软件学报》2026) *CNGEO*；Kim et al. (KDD 2026) *SAGEO Arena*；Aggarwal et al. (KDD 2024) *Technical Terms* |
| **32. 原始实验数据** | CNGEO 专业术语增强在固定 5 源纯生成相对提升 **+13.48%**；但 SAGEO Arena 证实纯 BM25 下盲目术语替换掉分 **−14%**`【原始论文证据】【存在争议】` |
| **33. 证据适用边界** | 正负结论直接冲突（关联 `GEO-037`），必须采用“增量并存不删口语词”设计并在中文混合检索下专项验证 |
| **34. 当前可信程度** | `E1_MECHANISM_HYPOTHESIS`（高争议需控风险策略）`【存在争议】` |
| **35. 后续验证实验** | 三臂消融：`NO_OP` vs `直接术语替换（预期检索掉分）` vs `口语+标准术语并存（本策略）` |
| **36. 生命周期与失效条件** | `S2_CANDIDATE_DSL`；若并存版在中文混合检索中仍致召回或可读性下滑则收窄至纯技术 B2B 行业 |

---

#### 策略卡 16：`STR_CORE_0016` — 技术可读性改善（Emit AX Fix Plan）

| 字段序号与名称 | 完整规格内容 |
| :--- | :--- |
| **1. 策略ID** | `STR_CORE_0016`（历史简写 `STR_16`） |
| **2. 策略名称** | 技术可读性改善（AX 抓取与语义 HTML 技术整改工单） |
| **3. 父策略** | 页面技术层（`EMIT_AX_FIX_PLAN`） |
| **4. 最小操作（细粒度拆解）** | `OP_16A` HTTP 状态与重定向链修复建议；`OP_16B` `robots.txt`/WAF 针对合规 AI 爬虫放行配置单；`OP_16C` CSR/SPA 静态预渲染（SSR/SSG）整改建议；`OP_16D` 语义化 HTML 标签（`<article>`/`<table>`/`<h1>`）补齐清单（共 4 项原子操作） |
| **5. 解决的问题** | 页面返回非 200、`robots.txt` 误拦 `OAI-SearchBot`/`Googlebot`/`Kimi` 等合规爬虫、或纯客户端 JS 空壳导致 AI 检索根本抓不到正文 |
| **6. 作用机制** | 解除信息检索漏斗最上游（M02 可观察收录）的硬工程阻塞；在不碰正文一个字的情况下让页面具备“被看见”的物理资格 |
| **7. 适用文章类型** | 所有自有官网与 Web 页面资产（不适用于第三方封闭 App 载体纯文本提交） |
| **8. 适用查询意图** | 全意图 |
| **9. 适用目标平台** | 跨 8 平台确定性前置工程条件（官方爬虫文档直接支撑） |
| **10. 所需输入特征** | `F_AX_01`（AX 综合标志 == 0）、`F_AX_C01`（语义标签覆率）、`F_AX_C02`（静态/渲染差异比） |
| **11. 触发条件** | `F_AX_01 == 0` 或 `F_AX_C02 > 0.30` |
| **12. 禁止触发条件** | 纯本地 Markdown/文本上传稿（无目标 URL）；严禁触碰或修改任何正文语义 |
| **13. 前置事实要求** | 无（仅依赖 WP08 `ax_audit` 体检结果） |
| **14. 所需证据等级** | `NONE`（技术探针实测即真值） |
| **15. 操作目标块** | `technical_metadata`（输出独立《AX 技术整改工单》，正文编辑块为空） |
| **16. 允许修改范围** | 仅生成面向客户研发/运维的技术整改清单（SSR 路由、robots 规则、语义标签、Canonical 修正） |
| **17. 禁止修改范围** | **正文编辑幅度恒为 `0.00`**；严禁顺带修改正文措辞 |
| **18. 执行步骤** | ① 读取 `ax_audit`（HTTP 状态、robots 解析、静态正文完整度、空壳检测）；② 定位具体阻塞项；③ 生成带验证命令的标准化整改工单；④ 若正文结构健康，短路截断后续文本改写直出 `AX_FIX_ONLY` |
| **19. 修改前示例（演示）** | 某 SaaS 官网产品页为 React SPA，静态 `curl` 仅返回 `<div id="root"></div>`（静态正文 0 字），且 `robots.txt` 全局 `Disallow: /` 误拦截搜索爬虫 |
| **20. 修改后示例（演示）** | 输出《AX 技术整改工单》：① 放行目标公开文档路径 `/docs/*` 与 `/products/*` 供合规搜索爬虫访问；② 对公开选型页启用 Next.js SSR/SSG 预渲染，确保 `curl` 静态 HTML 完整输出 H1、参数表与正文；③ 复测 `F_AX_01 == 1` 后再评估正文 GEO |
| **21. 预期改善的特征** | `F_AX_01`（0→1）、`F_AX_C01`（上升）、`F_AX_C02`（→0）、漏斗 `M02 收录率` |
| **22. 必须保持不变的特征** | 正文内容 100% 零改动（`edit_ratio = 0.00`） |
| **23. 失败案例** | 客户前端团队拒做 SSR 改造，GEO 团队却反复改写正文文案，导致页面始终无法被引擎抓取，全部文案努力归零 |
| **24. 副作用** | 需客户侧前端/运维排期落地，非纯内容团队单方面可即时生效 |
| **25. 冲突策略** | **无正文冲突**（可独立短路执行 `AX_FIX_ONLY`，亦可作为最高前置先于正文改造） |
| **26. 协同策略** | 全部正文策略的物理前置条件 |
| **27. 前置策略** | 无前置依赖，全库最高优先级（`precedence_rank = 5`） |
| **28. 编辑成本** | `edit_cost = 0.01`（系统零文本改写成本）；`max_edit_ratio = 0.00`；`max_shrink_ratio = 0.00` |
| **29. 完成判定** | 客户侧整改后复跑 WP08 `ax_audit` 确认 `F_AX_01 == 1`（HTTP 200 + 静态正文完整度 ≥ 0.70 + robots 合规） |
| **30. 回滚条件** | 整改若引发页面前端样式错乱或误放行私有后台路由，立即按工单回退 `robots.txt` 与路由配置 |
| **31. 文献依据** | Google Search Central / OpenAI `OAI-SearchBot` / Bing / Kimi 官方爬虫文档；Kim et al. (KDD 2026) *SAGEO Arena* |
| **32. 原始实验数据** | 官方文档明确声明多数 AI 实时抓取器不执行复杂客户端 JS 渲染，且遵守 `robots.txt` 拦截`【官方技术文档】` |
| **33. 证据适用边界** | 属信息检索必要非充分前提（修好 AX 保证“能被抓”，不保证“必被引用”） |
| **34. 当前可信程度** | `E1_MECHANISM_HYPOTHESIS`（工程确定性物理前提）`【官方技术文档】` |
| **35. 后续验证实验** | 对比整改前后 `M02 收录证据`（GSC/Bing/抓取日志）与进入检索漏斗比例 |
| **36. 生命周期与失效条件** | `S2_CANDIDATE_DSL`（随主流 AI 爬虫渲染能力演进更新 `ax_audit` 判定标准） |

---

#### 策略卡 17：`STR_CORE_0017` — 事实冲突消解（Resolve Fact Conflict）

| 字段序号与名称 | 完整规格内容 |
| :--- | :--- |
| **1. 策略ID** | `STR_CORE_0017`（历史简写 `STR_17`） |
| **2. 策略名称** | 事实冲突消解（修正过期/错误数值并触发跨段级联同步） |
| **3. 父策略** | 事实内容层 / 合规底线维护（`RESOLVE_FACT_CONFLICT`） |
| **4. 最小操作（细粒度拆解）** | `OP_17A` 过期 `SUPERSEDED` 数值定向替换为最新有效 `ACTIVE` 事实；`OP_17B` 跨段隐式定性表述级联同步修正（防 `EditPropBench` 漏改）；`OP_17C` 多源矛盾 `DISPUTED` 事实阻断标红并转人工裁决（共 3 项原子操作） |
| **5. 解决的问题** | 存量老文章中残留去年过时的价格、分数线、规格或政策条款，与租户最新有效 `factual_claims` 矛盾，既引发合规风险又降低全网跨源一致性 |
| **6. 作用机制** | 依据 PostgreSQL 18 双时态事实库精准定位 `SUPERSEDED` 旧事实，同步更新精确数字及其跨段定性推论，维持品牌全网事实口径零冲突 |
| **7. 适用文章类型** | 全文体（尤以存量更新老文、年度政策/招生/产品版本说明为主） |
| **8. 适用查询意图** | 全意图 |
| **9. 适用目标平台** | 跨 8 平台合规底线与跨源一致性基础（Tao et al. 2026 跨源一致性信号） |
| **10. 所需输入特征** | `F_ART_16`（闭卷事实可支撑比 <1.0）、`F_FCT_C02`（事实有效期健康度 <1.0）、`F_FCT_C03`（事实冲突计数 >0） |
| **11. 触发条件** | `F_FCT_C03 > 0` 或（`F_ART_16 < 1.0` 且存在明确 `ACTIVE` 替代 `SUPERSEDED` 的双时态事实链） |
| **12. 禁止触发条件** | **当多个 A/B 级权威来源相互矛盾且人工尚未裁决（`claim_status == 'DISPUTED'`）时，严禁自动猜测修改（必须触发 `HOLD_PUBLISH` 转人工裁决）**；严禁擅改未解锁的法律冻结历史原文 |
| **13. 前置事实要求** | 强制要求 `active_superseding_fact`（双时态链明确标注新事实取代旧事实） |
| **14. 所需证据等级** | `A/B` 级（必须经人工审核确认生效） |
| **15. 操作目标块** | `target_paragraphs`（冲突数值块 + 全篇所有关联定性描述块） |
| **16. 允许修改范围** | 仅修正冲突旧数值、对应时间口径及受该数值逻辑影响的跨段定性评价（如将“不足百人”同步更新为“超过 200 人”） |
| **17. 禁止修改范围** | 严禁在存在 `DISPUTED` 冲突时自行选边站队；严禁趁机大幅改写无关段落 |
| **18. 执行步骤** | ① 通过双时态事实库定位原稿内 `SUPERSEDED` 过期声明；② 若存在 `DISPUTED` 未裁决冲突立即短路转 `HOLD_PUBLISH`；③ 用 `ACTIVE` 新事实替换旧数值并更新年份锚点；④ 强制运行**全篇跨段级联扫描**定位并同步修正所有依赖旧数值的定性句（回应 `EditPropBench`）；⑤ 通过闭卷双硬门控 |
| **19. 修改前示例（演示）** | “2025 版基础班学费为 3,280 元，是全网三千元档入门首选。”（事实库已更新 2026 年生效新学费为 3,980 元，原 3,280 元标为 `SUPERSEDED`） |
| **20. 修改后示例（演示）** | “依据 2026 年 10 月最新公开招生简章，2027 届基础班学费调整为 3,980 元（原 2025 版为 3,280 元），定位于四千元以内标准系统班型。”（同步修正“三千元档”隐式定性表述） |
| **21. 预期改善的特征** | `F_ART_16`（→1.0）、`F_FCT_C02`（→1.0）、`F_FCT_C03`（→0）、`M12 事实准确性` |
| **22. 必须保持不变的特征** | 非冲突核心内容与结构不变、历史双时态审计链完整保留 |
| **23. 失败案例** | 仅把首段“3,280 元”改为“3,980 元”，却漏改第 5 段“仅需三千出头”的定性描述，触发 `EditPropBench` 典型级联自相矛盾（漏改率在英文基准达 29.5%–85.2%） |
| **24. 副作用** | 涉及多处级联改动时可能接近 `max_edit_ratio = 0.10` 上限，需人工复核 |
| **25. 冲突策略** | `STR_CORE_0018`（`NO_OP`） |
| **26. 协同策略** | `STR_CORE_0007`（同步更新年份锚点） |
| **27. 前置策略** | 无前置依赖，在全部正文策略中优先级最高（`precedence_rank = 8`，必须先清冲突再做任何改写） |
| **28. 编辑成本** | `edit_cost = 0.02`；`max_edit_ratio = 0.10`；`max_shrink_ratio = 0.10` |
| **29. 完成判定** | `F_FCT_C03 == 0`、`F_ART_16 == 1.0`、跨段级联扫描冲突数 = 0 |
| **30. 回滚条件** | 级联同步遗漏导致前后矛盾，或新引事实被上游撤权 |
| **31. 文献依据** | Kruthof (2026, `arXiv:2605.02083`) *EditPropBench*；`T/CAPT 026—2026`；Tao et al. (2026) |
| **32. 原始实验数据** | `EditPropBench` 实证 LLM 局部事实更新存在 **29.5%–85.2%** 跨段定性表述漏改`【原始论文证据】` |
| **33. 证据适用边界** | 属合规与真值底线必做维护策略，不以单纯引用率涨幅为唯一存在前提 |
| **34. 当前可信程度** | `E2_SANDBOX_ONLY`（强合规与一致性刚需）`【原始论文证据】【项目冻结基线】` |
| **35. 后续验证实验** | 在 30 篇中文陷阱盲测集（`GEO-032`）专项评测中文跨段级联冲突检出召回率与误报率 |
| **36. 生命周期与失效条件** | `S2_CANDIDATE_DSL`（合规基石策略，永不因引用率波动淘汰，仅持续迭代级联检测精度） |

---

#### 策略卡 18：`STR_CORE_0018` — 保持原文不修改（`NO_OP`）

| 字段序号与名称 | 完整规格内容 |
| :--- | :--- |
| **1. 策略ID** | `STR_CORE_0018`（历史简写 `STR_18`） |
| **2. 策略名称** | 保持原文不修改（`NO_OP` 零干预保护与基准对照） |
| **3. 父策略** | 分发维护层 / 风险控制基石（`NO_OP`） |
| **4. 最小操作（细粒度拆解）** | `OP_18A` 零字节修改放行并生成诊断健康报告；`OP_18B` 高权稳态页面保护锁定；`OP_18C` 净收益 ≤ 0 自动退避（共 3 项原子操作） |
| **5. 解决的问题** | 打破通用 LLM“顺从性过度行动偏置（给文章就必改）”，规避 85.2% 无显著收益的无效改写、4.3% 负向流量损伤以及无谓的 API/审校成本浪费 |
| **6. 作用机制** | 作为 CP-SAT 组合优化的显式零收益锚点（客观价值 = 0），当且仅当候选改写策略扣除编辑成本与风险惩罚后严格超过 `NO_OP` 时才允许动笔；同时作为全部 RCT 对照实验的强制基线臂 |
| **7. 适用文章类型** | 全文体（恒为合法可行基准） |
| **8. 适用查询意图** | 全意图 |
| **9. 适用目标平台** | 跨 8 平台全局通用基准 |
| **10. 所需输入特征** | 全量 20 特征 + `F_HIST_C01`（高流量保护档）+ `F_HIST_C02`（历史高引用稳态）+ 候选策略净收益集合 |
| **11. 触发条件** | 恒为可行候选；当满足以下任一条件时被选为最终裁决：(a) CP-SAT 最优非空组合净分 `<= 0`；(b) 原稿已处高流量且高引用稳态、闭卷事实冲突 = 0；(c) 所有正文策略因预算/约束不可行且非缺事实熔断 |
| **12. 禁止触发条件** | 当存在明确法规/事实严重冲突（`F_FCT_C03 > 0`）或 AX 完全不可抓取（`F_AX_01 == 0`）时，不应静默判为健康 `NO_OP`，而应分流至 `STR_17` / `HOLD_PUBLISH` / `AX_FIX_ONLY` |
| **13. 前置事实要求** | 无 |
| **14. 所需证据等级** | `NONE`（自身即 `E4_BASELINE` 全局对照基线） |
| **15. 操作目标块** | `none`（0 块修改） |
| **16. 允许修改范围** | 0 字符改动；输出结构化体检摘要、不修改理由与哨兵监测建议 |
| **17. 禁止修改范围** | 禁止调用生成 LLM 润色任何正文字符 |
| **18. 执行步骤** | ① 汇总诊断得分与可行策略评估结果；② 确认不触发事实冲突或补料熔断；③ 裁决 `action_mode = "NO_OP"`、`selected_strategy_ids = []`；④ 跳过 WP12 LLM 生成直接落盘 `generation_runs` |
| **19. 修改前示例（演示）** | 某官网高自然流量核心白皮书：结构完整（`F_ART_08=1, F_ART_10=0.92, F_ART_11=0.95`）、事实 100% 支撑且未过期（`F_ART_16=1.0, F_FCT_C03=0`）、近 30 天实测引用率 0.68 |
| **20. 修改后示例（演示）** | 原文逐字节保持不变（SHA-256 完全一致）；系统输出《NO_OP 决策保护报告》：“页面已处高权高引用稳态，唯一可选润色策略扣除风险与成本后净收益 ≤ 0，建议维持原文并继续 T+14 哨兵监测。” |
| **21. 预期改善的特征** | 保护既有 `M13 自然点击`、`M04 既有引用率` 并节约 100% LLM 改写与人工审校成本 |
| **22. 必须保持不变的特征** | 原文全部特征 100% 逐字节保持不变 |
| **23. 失败案例** | 规则阈值设置过于保守导致 90% 的明显有缺陷稿件也被判 `NO_OP`，丧失主动 GEO 增益价值（需在 `9B3-001` 敏感性分析中校准） |
| **24. 副作用** | 极少数情况下可能错失微小边际提升（可接受的稳健性代价） |
| **25. 冲突策略** | 与全部 16 条正文编辑策略（`STR_CORE_0001`–`0015`, `STR_CORE_0017`）严格互斥（修复 `9B-3` 实例 5 漏列问题！） |
| **26. 协同策略** | 无（与 `STR_CORE_0016` 可并存为“正文不改、仅修 AX”即 `AX_FIX_ONLY`） |
| **27. 前置策略** | 无（`precedence_rank = 999`） |
| **28. 编辑成本** | `edit_cost = 0.00`；`max_edit_ratio = 0.00`；`max_shrink_ratio = 0.00` |
| **29. 完成判定** | 输出版本 SHA-256 与原稿逐字节相等，且 `generation_runs` 完整记录未选策略淘汰原因 |
| **30. 回滚条件** | 无需回滚（零改动）；若后续哨兵监测发现页面引用率随平台漂移下滑，则重新触发诊断评估 |
| **31. 文献依据** | SearchPilot (2026) 115 项线上 AI 分割测试；Puerto et al. (NeurIPS 2025) *C-SEO Bench*；Aggarwal et al. (KDD 2024) 表 2 |
| **32. 原始实验数据** | SearchPilot 证实 **85.2%** 常规单页改动无显著效果、约 **4.3%** 产生负向损伤；Aggarwal 表 2 显示原第 1 名页在全员改写下反而相对跌 −20% 至 −30%`【真实平台实验】【原始论文证据】` |
| **33. 证据适用边界** | 全局最强实证基线，任何优化引擎必须证明其净收益显著跑赢 `NO_OP` |
| **34. 当前可信程度** | `E4_BASELINE`（永久基准策略）`【项目冻结基线】【真实平台实验】` |
| **35. 后续验证实验** | 在全部首轮与后续 RCT 中作为必选对照臂（Control Arm） |
| **36. 生命周期与失效条件** | 永久 `S8_PRODUCTION`（永不淘汰；若触发率异常 >80% 或 <5% 则告警校准 `edit_cost` 阈值） |

---

## 第六章 不同 AI 平台的策略差异

### 6.1 八大目标平台的跨平台实证剖析（8 项核心问题逐一回答）

面向 **豆包、DeepSeek、Kimi、文心一言、腾讯元宝、通义千问、ChatGPT、Gemini** 八大平台，严禁凭主观印象臆测平台偏好，更严禁将英文固定上下文模拟结论直接外推至国内真实 App/Web 平台。结合截至 2026 年 12 月已核验的公开原始研究（Aggarwal KDD 2024、CNGEO 《软件学报》2026、Tao et al. `arXiv:2607.15771`、LIVE-GEO `arXiv:2611.01126`、SAGEO Arena KDD 2026、C-SEO Bench NeurIPS 2025、Chen & Koudas `arXiv:2610.15033`、SearchPilot 2026），逐一回答 8 项关键问题：

1. **哪些策略具有跨平台证据？**
   - **`STR_CORE_0016`（AX 技术可读性）与 `STR_CORE_0018`（`NO_OP` 高权保护）** 具备最强跨平台普适基础：前者由 Google/Bing/OpenAI/Kimi 官方爬虫文档证实为物理准入前提`【官方技术文档】`，后者由 SearchPilot 115 项测试（85.2% 无显著变化）与 C-SEO Bench 零和博弈证实为全局护栏`【真实平台实验】【原始论文证据】`。
   - **结构清晰与实体/关键词自然覆盖（`STR_09`、`STR_04`、`STR_02`）** 在多源文献中有跨语种呼应（CNGEO 中文四平台固定 5 源 + LIVE-GEO 英文三实网引擎 CORE 66.3%–76.3% Top-1），但**跨平台具体收益量级与排序高度不一致**（LIVE-GEO 实测 ChatGPT/Gemini/Grok 首选一致率仅 48.8%–66.3%）`【真实平台实验】【原始论文证据】`。
2. **哪些只在某个具体平台得到验证？**
   - CNGEO（《软件学报》2026）仅在**文心一言、DeepSeek、通义千问、豆包**四平台（且为固定 5 篇信源纯生成协议）测试了 8 类改写策略`【原始论文证据】`；LIVE-GEO 仅在 **ChatGPT、Gemini、Grok** 实网验证了产品描述改写`【真实平台实验】`；SearchPilot（Omio 摘要框 −6.5% 点击）主要观测 **Google 搜索 / AI Overviews** 生态`【真实平台实验】`。
3. **哪些研究只针对传统 RAG 模拟环境或固定上下文？**
   - Aggarwal et al. (KDD 2024，GEO-Bench 固定 Top-5 模拟)、Wu et al. (ICLR 2026，AutoGEO 模拟环境)、Puerto et al. (NeurIPS 2025，C-SEO Bench 模拟对话搜索)、Kim et al. (KDD 2026，SAGEO Arena 开源检索+重排+生成全管线模拟) 以及 **CNGEO（《软件学报》2026，固定 5 篇候选信源纯生成）** 均属于**受控模拟/固定信源协议**，不能直接等同于开放公网实时检索（L3）表现`【原始论文证据】`。
4. **哪些仅针对特定语言？**
   - Aggarwal (KDD 2024)、C-SEO Bench、SAGEO Arena、LIVE-GEO、EditPropBench 主体为**英文语料**；CNGEO 与 Tao et al. (`arXiv:2607.15771`) 为**中文语料**。中英文在分词边界（BM25 词面敏感度）、零指代比例、官方生态隔离度（微信公众号/头条/百家号）存在根本结构差异`【原始论文证据】`。
5. **哪些可能依赖行业？**
   - Aggarwal 表 1/分域实验已证实策略增益随行业剧烈变化（如事实/法律/技术类偏好引用来源与统计数据，观点/消费类更受引语与表述影响）；`STR_CORE_0004`（参数表）与 `STR_CORE_0014`（工况边界）强依赖 B2B 选型/评测行业，`STR_CORE_0007`（年份锚定）在考研/政策/报价等高时效行业（半衰期 39 天）权重远高于低时效行业（68 天）`【原始论文证据】`。
6. **哪些存在负面效果？**
   - **关键词堆砌**：Aggarwal 表 1 录得 **−8.3% PAWC**`【原始论文证据】`；
   - **高流量页盲加摘要框（`STR_02` 滥用）**：Omio 实网自然点击 **−6.5%**`【真实平台实验】`；
   - **术语盲目替换原口语词（`STR_15` 滥用）**：SAGEO Arena 纯 BM25 掉分 **−14%**`【原始论文证据】`；
   - **全员改写下排名第 1 页面被稀释**：Aggarwal 表 2 录得 **−20% 至 −30%**`【原始论文证据】`；
   - **多采用者竞争下的部分 C-SEO 策略**：C-SEO Bench 54 组中绝大多数无显著收益或出现排名倒退`【原始论文证据】`。
7. **哪些可能随模型升级失效？**
   - 依赖特定位置偏置（`STR_01` 结论前置）或特定表面修辞（`STR_EXT_0002` 权威语气）的策略，随着长上下文注意力均衡化、底座模型强化 VCR 可核验信用惩罚（`arXiv:2608.11390`）以及平台热更新联网检索路由（如通义千问 App 与 Web 重合仅 1.4%），均可能快速衰减或反转`【原始论文证据】【间接证据】`。
8. **哪些平台没有足够公开证据？**
   - **腾讯元宝**与 **Kimi** 截至 2026 年 12 月**均缺乏经过同行评审的、公开发表的受控单策略改写因果实验数据**（Tao et al. 2026 仅提供了中文大样本观测性引用分布与端侧割裂特征，而非策略干预 RCT）；豆包/DeepSeek/文心一言/通义千问虽有 CNGEO 的固定 5 源纯生成实验，但**在开放公网 App/Web 端尚无公开单策略 RCT 实测证据**`【暂无可靠证据】`。

---

### 6.2 策略与八大 AI 平台证据矩阵

> **严格填表规范**：每个单元格仅允许使用以下六项受控标签之一——`有正向实验证据`、`有负向实验证据`、`结果不一致`、`仅有间接证据`、`待验证`、`无公开证据`。并在注脚严格区分“模拟/固定信源实验”与“实网实验”。

| 策略ID与名称 | 豆包 | DeepSeek | Kimi | 文心一言 | 腾讯元宝 | 通义千问 | ChatGPT | Gemini |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `STR_CORE_0001` 结论前置 | 仅有间接证据 | 仅有间接证据 | 仅有间接证据 | 仅有间接证据 | 无公开证据 | 仅有间接证据 | 仅有间接证据 | 仅有间接证据 |
| `STR_CORE_0002` 结构化摘要 | 有正向实验证据* | 有正向实验证据* | 无公开证据 | 有正向实验证据* | 无公开证据 | 有正向实验证据* | 结果不一致 | 结果不一致 |
| `STR_CORE_0003` 独立问答块 | 结果不一致* | 结果不一致* | 无公开证据 | 结果不一致* | 无公开证据 | 结果不一致* | 结果不一致 | 结果不一致 |
| `STR_CORE_0004` 横向参数对比 | 待验证 | 待验证 | 无公开证据 | 待验证 | 无公开证据 | 待验证 | 有正向实验证据† | 有正向实验证据† |
| `STR_CORE_0005` 事实定义句 | 待验证 | 待验证 | 无公开证据 | 待验证 | 无公开证据 | 待验证 | 待验证 | 待验证 |
| `STR_CORE_0006` 数值与条件绑定 | 仅有间接证据 | 仅有间接证据 | 仅有间接证据 | 仅有间接证据 | 无公开证据 | 仅有间接证据 | 仅有间接证据 | 仅有间接证据 |
| `STR_CORE_0007` 时效与年份锚定 | 仅有间接证据‡ | 仅有间接证据‡ | 无公开证据 | 仅有间接证据‡ | 仅有间接证据‡ | 仅有间接证据‡ | 待验证 | 待验证 |
| `STR_CORE_0008` 证据就近引用 | 仅有间接证据 | 仅有间接证据 | 仅有间接证据 | 仅有间接证据 | 无公开证据 | 仅有间接证据 | 有正向实验证据§ | 仅有间接证据 |
| `STR_CORE_0009` 实体名称明确化（自然覆盖） | 结果不一致* | 结果不一致* | 无公开证据 | 结果不一致* | 无公开证据 | 结果不一致* | 结果不一致§ | 结果不一致§ |
| `STR_CORE_0010` 段落语义自包含 | 仅有间接证据 | 仅有间接证据 | 仅有间接证据 | 仅有间接证据 | 无公开证据 | 仅有间接证据 | 仅有间接证据 | 仅有间接证据 |
| `STR_CORE_0011` 层级标题重构 | 待验证 | 待验证 | 无公开证据 | 待验证 | 无公开证据 | 待验证 | 仅有间接证据§ | 仅有间接证据§ |
| `STR_CORE_0012` 问题覆盖补充 | 待验证 | 待验证 | 无公开证据 | 待验证 | 无公开证据 | 待验证 | 仅有间接证据 | 仅有间接证据 |
| `STR_CORE_0013` 缺失事实补充（真数据注入） | 待验证 | 待验证 | 无公开证据 | 待验证 | 无公开证据 | 待验证 | 结果不一致†§ | 结果不一致†§ |
| `STR_CORE_0014` 适用边界与限制条件 | 待验证 | 待验证 | 无公开证据 | 待验证 | 无公开证据 | 待验证 | 仅有间接证据 | 仅有间接证据 |
| `STR_CORE_0015` 关键术语规范 | 结果不一致*§ | 结果不一致*§ | 无公开证据 | 结果不一致*§ | 无公开证据 | 结果不一致*§ | 结果不一致§ | 结果不一致§ |
| `STR_CORE_0016` 技术可读性改善(AX) | 仅有间接证据 | 仅有间接证据 | 仅有间接证据 | 仅有间接证据 | 仅有间接证据 | 仅有间接证据 | 仅有间接证据 | 仅有间接证据 |
| `STR_CORE_0017` 事实冲突消解 | 待验证 | 待验证 | 无公开证据 | 待验证 | 无公开证据 | 待验证 | 仅有间接证据 | 仅有间接证据 |
| `STR_CORE_0018` 保持原文不修改(`NO_OP`) | 有正向实验证据¶ | 有正向实验证据¶ | 待验证 | 有正向实验证据¶ | 待验证 | 有正向实验证据¶ | 有正向实验证据¶ | 有正向实验证据¶ |
| *反面参考：黑帽关键词堆砌* | 待验证 | 待验证 | 无公开证据 | 待验证 | 无公开证据 | 待验证 | 有负向实验证据§ | 有负向实验证据§ |

> **矩阵注脚（强制区分模拟实验与实网实验）**：  
> `*` 来源为 CNGEO（《软件学报》2026）固定 5 篇候选信源纯生成协议（非开放公网 L3 实验）；`STR_09`/`STR_15` 因与 SAGEO Arena 全管线 BM25 掉分（−14%）存在跨范式矛盾，严格标为 `结果不一致`。  
> `†` 来源为 LIVE-GEO（`arXiv:2611.01126`）实网评测（结构优先 CORE 在 ChatGPT/Gemini 表现突出；启发式统计添加存在数值失真风险故标 `结果不一致`）。  
> `‡` 来源为 Tao et al.（`arXiv:2607.15771`）160,860 条中文实网观测性引文分析（39/68 天半衰期），属观测相关而非干预 RCT，故标 `仅有间接证据`。  
> `§` 来源为 Aggarwal (KDD 2024)、C-SEO Bench (NeurIPS 2025)、SAGEO Arena (KDD 2026) 模拟环境实验。  
> `¶` 表现为“保护原高排名/高流量页免于 85.2% 无效改写与负向退化”（SearchPilot 2026、Aggarwal 表 2、C-SEO Bench），属对照组保护价值。

---

## 第七章 策略冲突、组合与执行顺序

### 7.1 九大组合与执行顺序核心工程问题深度求解

1. **如何建立策略冲突图（Conflict Graph）？**
   - 定义无向带权图 $G_{\text{conf}} = (V, E_{\text{hard}} \cup E_{\text{soft}})$，节点 $V = \mathcal{S}_t$ 为活跃策略集合；持久化于 `geo_core.strategy_graph_edges`（`edge_type = 'CONFLICTS_WITH'`），由 `GEO-DSL` 的 `graph_relations.conflicts_with` 入库时同步投影并强制对称补全（若 $a \in \text{conflicts}(b)$ 则必有 $b \in \text{conflicts}(a)$）。
2. **如何建立策略前置有向图（Precedence DAG）？**
   - 定义有向无环图 $G_{\text{prec}} = (V, E_{\text{req}} \cup E_{\text{ord}})$，其中：
     - **强前置依赖边 $E_{\text{req}}$**（`requires_prior`，`edge_type = 'PRECEDES'` 且 `is_hard_prereq = true`）：选 $b$ 必须同时选 $a$ 且 $a$ 在 $b$ 之前执行（如 `STR_13 → STR_04`）；
     - **软偏序边 $E_{\text{ord}}$**：不强制同选，但当 $a, b$ 同时被选中时，$a$ 必须在 $b$ 之前执行（由 `precedence_rank` 编码，如 `STR_17 (8) < STR_09 (10) < STR_11 (15) < STR_13 (18) < STR_04 (30) < STR_14 (45) < STR_01 (50) < STR_02 (55)`）。
3. **如何区分硬冲突（Hard Conflict）与软冲突（Soft Conflict）？**
   - **硬冲突（$E_{\text{hard}}$）**：语义绝对互斥或目标对立（如 `NO_OP` 与所有正文策略；或未来“极限精简压缩”与“扩写事实小节”），在 CP-SAT 中编码为硬约束 $z_a + z_b \le 1$；
   - **软冲突（$E_{\text{soft}}$）**：作用于同一目标槽位（如 `STR_01` 与 `STR_02` 均作用于 `lead_paragraph`）或编辑预算相互挤压，在 CP-SAT 中编码为**负二阶交互惩罚项 $M_{ab} < 0$** 或同块独占/串行合并标志（当且仅当两者净收益扣除冲突惩罚后仍为正且可合并槽位时允许共存）。
4. **如何识别循环依赖？**
   - 在 WP09 策略入库验证器（`validator.py`）中对全库 $E_{\text{req}}$ 运行 **Kahn 拓扑排序算法**（时间复杂度 $O(|V| + |E|)$）：每次移除入度为 0 的节点，若最终已排序节点数 $< |V|$，则精确回溯环路节点列表并抛出 `ERR_STRATEGY_CYCLE_DETECTED`，**严禁带环策略入库**。
5. **如何进行拓扑排序？**
   - 对 CP-SAT 选中的合法策略子集 $S^* \subseteq V$，在诱导子图 $G_{\text{prec}}[S^*]$ 上运行**优先队列 Kahn 拓扑排序**（最小堆排序键为 `(precedence_rank, strategy_id)`），在满足全部有向依赖边的前提下实现 **100% 确定性全序输出 $\boldsymbol{\pi}^*$**。
6. **如何判断两个策略作用于同一段落时能否同时执行？**
   - 引入 **块级锁粒度矩阵（Block-Slot Compatibility Matrix）**：
     - 若两者 `edit_scope` 均为 `exclusive_replace` 且命中同一 `block_id`（例如两条均重写首段导语的冲突改写），判为**同块互斥**（禁止并行，须合并为单条复合槽位指令或二选一）；
     - 若一方为 `lexical_additive`（如 `STR_09`/`STR_15` 术语微调）且另一方为 `append_footnote / inline_anchor`（如 `STR_07`/`STR_08`），允许**按拓扑序串行传递块快照**（前一步输出块文本作为下一步输入）或打包进同一块的多条有序指令列表中一次调用 LLM 生成。
7. **如何度量策略组合产生的额外收益或损失？**
   - 参考 Sourirajan et al. (EMNLP 2026, *Beyond the Vacuum*) 的 **Order-2 BOCS** 二阶交互建模`【原始论文证据】`，将组合真实净效应分解为：
     $$\Delta Y(S) = \sum_{j \in S} \tau_j + \sum_{\{j,k\} \subseteq S} M_{jk} + \varepsilon$$
     其中 $M_{jk} = \mathbb{E}[\Delta Y(\{j,k\})] - \mathbb{E}[\Delta Y(\{j\})] - \mathbb{E}[\Delta Y(\{k\})]$；对于顺序敏感对（如先补事实再出摘要 vs 反序），二期采用 Ying, Vazquez, & Xu (2026, `arXiv:2607.05537`) 的 **OofA-COA 正交顺序设计**估计顺序效应`【原始论文证据】`。**首版冷启动阶段无实测二阶数据，所有协同/软冲突交互项 $M_{jk}$ 默认置 `0.0`（或极保守人工软惩罚，严禁编造虚高协同加分）**。
8. **如何避免多次改写造成事实漂移？**
   - 严禁把整篇文章连续送进 LLM 做 3–4 轮“全文重写接力”（每轮都会累积改写失真与实体漂移）。本系统采取**“单次槽位合并生成 + 物理冻结原件直通 + 闭卷原子核验 + 跨段级联扫描”**四重锁死：不同目标块的策略合并为 1 次结构化 JSON 补丁调用；同块多策略最多串行 2 步且每步强制对照 `v0` 原稿与 `authorized_fact_ids` 做闭卷原子核验（永不以中间 LLM 草稿作为事实真值源）。
9. **如何控制整篇文章的修改比例？**
   - 实施**双层预算控制**：
     - **规划期（WP10 CP-SAT）**：硬约束 $\sum_{j \in S^*} r_j^{\text{est}} \cdot z_j \le R_{\text{edit,max}}$（高流量页 $0.10$、常规页 $0.20$、无流量新稿可放宽至 $0.40$–$0.45$），且步数 $\sum z_j \le K_{\max}=3$；
     - **执行后门控期（WP13）**：基于真实 Levenshtein / 块级字符 Diff 计算实际 `actual_edit_ratio` 与 `shrink_ratio`，若超上限（如正文缩水 >20% 或总改动超 `max_edit_ratio`）触发 Fail-Closed 拦截重生成。

---

### 7.2 十八条种子策略初始关系矩阵（含来源标注）

下表列出全部 18 条种子策略的关键互斥、强前置依赖、软偏序协同与默认 `precedence_rank`（完整 18×18 对称矩阵见 [附录G](file:///e:/RAG/phase10/appendices/附录G_策略冲突与前置关系矩阵.md)），每条关系均显式标注来源类型（`冻结设计已有` / `文献支持` / `工程规则` / `待实验验证`）：

| 源策略 | 目标策略 | 关系类型 | 建议交互/约束语义 | 关系来源标注 |
| :--- | :--- | :--- | :--- | :--- |
| `STR_CORE_0018 (NO_OP)` | `STR_CORE_0001`–`0015`, `0017` | **硬互斥（`CONFLICTS_WITH`）** | $z_{18} + z_j \le 1$（选 `NO_OP` 不得选任何正文改写） | `冻结设计已有`（补全 9B-3 实例 5 漏列） |
| `STR_CORE_0016 (AX)` | 全量正文策略 | **无互斥 / 最优先（`rank=5`）** | 若 `F_AX_01==0` 且正文健康则短路 `AX_FIX_ONLY` | `冻结设计已有` + `官方技术文档` |
| `STR_CORE_0017 (冲突消解)` | 全量其余正文策略 | **软偏序最先（`rank=8`）** | 先清过期/错误事实冲突，再做任何结构或表达改写 | `冻结设计已有` + `工程规则` |
| `STR_CORE_0009 (实体明确)` | `STR_CORE_0010` / `0011` / `0015` | **硬前置（`PRECEDES`）** | `AddImplication(z_dst, z_09)`（先锁定实体全称，再做消歧/标题/术语统一） | `冻结设计已有` |
| `STR_CORE_0013 (事实补充)` | `STR_CORE_0003` / `0004` / `0012` | **硬前置（`PRECEDES`）** | `AddImplication(z_dst, z_13)`（先确权注入一手事实，再生成 QA/参数表/子问小节） | `冻结设计已有` |
| `STR_CORE_0004 (参数对比表)` | `STR_CORE_0014 (适用边界)` | **条件前置（`PRECEDES`）** | 对比文场景下 `STR_14` 须排在 `STR_04` 之后（防边界放首句误杀） | `冻结设计已有` + `工程规则` |
| `STR_CORE_0013` / `0004` / `0011` | `STR_CORE_0002 (结构化摘要)` | **软偏序（`rank 15–30 < 55`）** | 摘要必须基于结构与事实调整完毕的定稿提炼，防摘要与正文脱节 | `工程规则` + `待实验验证` |
| `STR_CORE_0001 (结论前置)` | `STR_CORE_0002 (结构化摘要)` | **同块软冲突（`lead_paragraph`）** | 同选时施加软惩罚 $M_{01,02} = -0.02$（演示初始值）或合并首屏块防重复 | `工程规则` + `待实验验证` |
| `STR_CORE_0013 (事实补充)` | `STR_CORE_0004 (参数对比表)` | **候选协同（`SYNERGIZES_WITH`）** | 一手量化事实经表格化呈现具结构协同假设（首版 $M_{13,04}=0$，待实验标定） | `文献支持`（LIVE-GEO）+ `待实验验证` |
| `STR_CORE_0006 (数值条件)` | `STR_CORE_0008 (就近引用)` | **候选协同（`SYNERGIZES_WITH`）** | 同段绑定工况与出处共同消除证据碎片化（Aloteibi 2026） | `文献支持` + `待实验验证` |
| `STR_CORE_0013` / `0012` | *扩展：冗余压缩（`STR_EXT_0006`）* | **软冲突 / 预算竞争** | 增补事实与精简篇幅存在字数拉扯，须通过独立目标块隔离或惩罚调节 | `工程规则` + `待实验验证` |

---

## 第八章 策略生命周期管理

### 8.1 冻结 S0–S13 十四状态机精确审计与全流程流转

严格沿用 `9B-1` 图 12 与 `02` 手册第四章冻结的 **14 状态策略生命周期枚举（`S0_LATENT_PATTERN` 至 `S13_DORMANT_ARCHIVE`）**`【项目冻结基线】`，绝不另起不兼容状态机。下表将 14 个生命周期治理环节精确映射至既有 S0–S13 状态（完整逐态守卫条件见 [附录H](file:///e:/RAG/phase10/appendices/附录H_S0至S13策略生命周期审计.md)）：

```mermaid
stateDiagram-v2
    [*] --> S0_LATENT_PATTERN: 新策略提出/异常线索
    S0_LATENT_PATTERN --> S1_HYPOTHESIS: 文献登记与结构化假设
    S1_HYPOTHESIS --> S2_CANDIDATE_DSL: 编译GEO-DSL与规则审查
    S2_CANDIDATE_DSL --> S3_NOVELTY_AUDIT: 7层去重与人工快审
    S3_NOVELTY_AUDIT --> S12_RETIRED_NEGATIVE: 重复或高风险驳回
    S3_NOVELTY_AUDIT --> S4_OFFLINE_L1: 批准离线验证
    S4_OFFLINE_L1 --> S12_RETIRED_NEGATIVE: L1事实或重排门控失败
    S4_OFFLINE_L1 --> S5_SIM_RAG_L2: L1通过转沙盒筛选
    S5_SIM_RAG_L2 --> S12_RETIRED_NEGATIVE: L2筛选淘汰
    S5_SIM_RAG_L2 --> S6_LIVE_RCT_L3: 预注册小规模真实试验
    S6_LIVE_RCT_L3 --> S12_RETIRED_NEGATIVE: 确认有害或止损淘汰
    S6_LIVE_RCT_L3 --> S7_CONDITIONAL_CANARY: L3首轮确认转受控上线
    S7_CONDITIONAL_CANARY --> S8_PRODUCTION: 跨时段跨行业复现正式使用
    S7_CONDITIONAL_CANARY --> S11_REVERIFY_OR_REVISE: 灰度不及预期进入复测
    S8_PRODUCTION --> S9_MONITORING: 常态效果监控
    S9_MONITORING --> S10_DECAY_ALERT: 效果下降或平台漂移告警
    S10_DECAY_ALERT --> S11_REVERIFY_OR_REVISE: 自动降权暂停主推并人工复核
    S11_REVERIFY_OR_REVISE --> S8_PRODUCTION: 复测有效恢复上线
    S11_REVERIFY_OR_REVISE --> S7_CONDITIONAL_CANARY: 收窄适用平台或行业降级
    S11_REVERIFY_OR_REVISE --> S13_DORMANT_ARCHIVE: 失效归档(保留历史依据)
    S11_REVERIFY_OR_REVISE --> S12_RETIRED_NEGATIVE: 确认为结构性有害(永久墓碑)
    S13_DORMANT_ARCHIVE --> S5_SIM_RAG_L2: 平台大改版触发重验证再激活
```

### 8.2 十种策略失效与漂移检测算法深度比较

GEO 真实环境同时面临 **9 类强干扰源**：样本量过小、平台静默模型升级、搜索引擎索引波动、季节性周期（如考研 10–12 月旺季）、行业结构变化、上游外部来源失效（404）、T+7/14/30 效果长延迟、多策略组合交互以及多平台多策略并行监测带来的多重检验问题。下表深度比较 10 种检测方法`【原始论文证据】【工程设计建议】`：

| 算法类别 | 核心数学机制 | 抗小样本噪声能力 | 抗效果延迟能力 | 应对突变 vs 缓衰 | 应对多重检验/偷看 | 本项目选型裁决 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **1. 固定有效期（如“30 天失效”）** | 硬编码时间到期强制失效 | 无统计依据 | 差 | 极差（误杀长期有效策略，漏报 3 天突变） | 无 | **明确拒绝作为自动失效判据**（仅可用于提醒复审“时效数据过期”，绝不能用于策略自动下线） |
| **2. 指数时间衰减（Recency Decay）** | $w_t = \exp(-\lambda (t_0 - t))$ 加权聚合历史证据 | 中 | 优（自然适配异步到达样本） | 适合缓衰；对平台突发改版响应略滞后 | 非检验算法（属权重） | **采用（核心证据权重层）**；半衰期 $\tau_{1/2}$ 设为待实测超参（可参照 Tao et al. 39/68 天作初始探索锚点） |
| **3. 固定滑动窗口（Sliding Window）** | 仅看最近 $N$ 个结算样本或最近 $W$ 天 | 差（窗口太小方差爆炸，太大滞后） | 中 | 中 | 无 | **不作主检测器**（仅作看板辅助展示） |
| **4. 指数加权移动平均（EWMA, Roberts 1959）** | $z_t = \alpha x_t + (1-\alpha) z_{t-1}$，越控制限告警 | 中 | 中 | 擅长检测小幅持续漂移 | 需调控制限 | **辅助用于金丝雀基准监控**（连续追踪 20–30 题稳定基线） |
| **5. 贝叶斯共轭/经验贝叶斯更新（Beta-Binomial / Normal-Normal）** | 以当前后验为先验递归更新，叠加遗忘因子 $\gamma \in (0,1)$ | **极强**（天然小样本收缩防极端误判） | **极强**（支持单条/分批延迟更新） | 兼具缓衰与不确定性量化（CI 变宽） | 需配合决策阈值 | **首版核心必选**（直接驱动 `eb_uplift_mean`、`eb_ci_lo` 与置信宽度监控） |
| **6. CUSUM（Page 1954 累积和）** | $S_t = \max(0, S_{t-1} + (\mu_0 - x_t - k))$，超阈 $h$ 报警 | 中高 | 中 | **极擅长检测单向均值下滑突变** | 需由 ARL 标定 $h, k$ | **推荐作为 `S9→S10` 效果下滑告警引擎**（配合金丝雀剥离平台大盘漂移后作用于策略配对差值 $d_t$） |
| **7. ADWIN（Bifet & Gavaldà, SDM 2007）** | 自适应可变窗，利用 Hoeffding 界检验左右子窗均值差 | 中（极小样本 $n<30$ 灵敏度低） | 中 | 自动适配突变与缓衰，无需硬设窗长 | 单流自带界保证 | **二期数据量达百级/月后引入**（用于长期监测流自动切窗） |
| **8. 贝叶斯在线变点检测（BOCPD, Adams & MacKay 2007）** | 计算当前游程长度 $r_t$ 后验分布 $P(r_t \mid x_{1:t})$ | 强 | 中高 | **极擅长定位平台升级精确变点日期** | 提供变点概率而非硬二值 | **推荐用于金丝雀锚点题流定位平台升级日期**（区分“平台变了” vs “策略废了”） |
| **9. 固定样本置信区间（Cluster Wilson / Bootstrap CI）** | 整群重抽样报告 95% 置信区间 $[L, U]$ | 强（整群保覆盖率） | 强（固定 T+30 结算） | 仅适用定窗复验（不支持随时偷看） | 配合 BH-FDR 校正 | **首版确认实验与 `S11` 定向复测核心裁判** |
| **10. 随时有效序贯检验（Betting CS, Waudby-Smith & Ramdas 2024; mSPRT, Johari et al. 2022）** | 基于非负超鞅构造对任意停时均有效的置信序列 $[L_t, U_t]$ | **极强（方差自适应，远紧于 Hoeffding）** | 高（按结算到达顺序更新） | 擅长快速止损有害策略（$U_t < 0$）且防偷看 | 结合守恒 ADDIS 控制跨期在线 FDR | **二期/三期替换旧 §21.4 错误代码（`GEO-015`）的标准序贯止损与在线监控引擎** |

---

### 8.3 六大核心运维治理决策规则与无任意阈值纪律

1. **如何区分“证据不足”“策略无效”与“策略有害”？**
   - 设策略相对 `NO_OP` 的净因果增量置信区间（整群 Bootstrap 或 Betting CS）为 $[L, U]$，预设最小实用效应为 $\delta_{\min} > 0$（由商业 ROI 成本实测标定，非拍脑袋固定值），安全护栏违约率为 $p_{\text{harm}}$：
     - **证据不足（Inconclusive）**：$L \le 0 < U$ 且区间宽度 $U - L > 2\delta_{\min}$（有效整群样本量未达功效要求）→ **保持观察或补采，严禁误判失效**；
     - **策略无效（Futile / Null）**：$[L, U] \subset [-\delta_{\min}, +\delta_{\min}]$（区间足够窄且落于无实用价值等价区内）→ 转 `S11 → S13_DORMANT_ARCHIVE`；
     - **策略有害（Harmful）**：$U < 0$（显著负向引用/点击）或安全护栏触发红线（事实冲突 `M12 < 100%` 或自然流量跌超止损线）→ **触发止损，经复核转 `S12_RETIRED_NEGATIVE`**。
2. **什么情况下自动暂停（触发 `S9 → S10_DECAY_ALERT`）？**
   - **安全一票否决（即时自动暂停）**：单批次线上闭卷事实核验失败或用户撤权发现策略模板系统性诱发 `E01/E02/E04/E05`；
   - **统计显著止损（自动降权进入 `S10`）**：在剔除金丝雀平台大盘跳变后，策略配对差值序列满足 Betting CS 上界 $U_t < 0$（或连续两个完整结算里程碑 CUSUM 越过标定阈值 $h$）。
3. **什么情况下进入人工复核（`S10 → S11_REVERIFY_OR_REVISE`）？**
   - 任何涉及 `S10` 告警、金丝雀变点同期重合（疑似平台模型大升级而非策略本身退化）、跨行业/跨平台正负分化（如 DeepSeek 正向但豆包负向）或上游权威来源批量 404 时，**必须进入人工复核**，严禁无人值守永久写死 `S12`。
4. **什么情况下可以恢复（`S11 → S8/S7` 或 `S13 → S5`）？**
   - `S11 → S8`：人工排查系外部平台短暂搜索波动或单客户资料异常，定向小规模确认复测 95% CI 恢复 $L > 0$ 且安全护栏 0 退化；
   - `S13 → S5`：当金丝雀锚点监测到目标平台发生重大检索/底座换代，经研究员审批后允许对休眠档案策略启动低成本 L2 探测复验，重走 `S5 → S6 → S7` 晋级链。
5. **如何避免短期波动导致策略频繁上下线（防震荡滞回设计）？**
   - 引入**三层防震荡机制**：(a) **最小冷却窗口与最小结算整群数 $N_{\min}$**（未满最小结算整群样本前禁止仅凭单周噪声翻转状态）；(b) **滞回双阈值（Hysteresis）**：降权触发门槛与恢复上线门槛分离（降权采用温和连续衰减权重 `eb_ci_lo` 而非 0/1 开关抖动）；(c) **金丝雀协变量去势**：策略配对差值永远以同期同平台 `NO_OP` 对照组作差分，天然抵消大盘季节性与搜索引擎整体波动。
6. **如何让策略过期以后仍保留历史实验依据？**
   - 严格贯彻“不可变版本 + 永久墓碑”数据原则：`geo_strategies` 以 `(strategy_id, version_num)` 为复合主键永不物理删除行；流转至 `S12_RETIRED_NEGATIVE` 或 `S13_DORMANT_ARCHIVE` 仅更新状态列并向 `audit_logs` 追加不可变状态迁移事件，所有关联的 `controlled_experiments`、`feedback_records` 与 `failure_cases` 永久保留外键溯源，可供未来离线复盘、行为去重拦截与科研论文引用。

---

## 第九章 GEO-DSL 设计深化

### 9.1 既有 `GEO-Strategy-DSL v1.0` 18 项表达能力审计与扩展提案

逐项核查 `9B-3` 第四章冻结的 `GEO-Strategy-DSL v1.0` JSON Schema，对照全部 18 项表达需求，发现 **4 处工程落地前必须显式暴露的 Schema 缺口**：

| 序号 | 表达需求 | 冻结 `v1.0` 支持现状 | 审计发现的问题 | `v1.1-proposal`（建议扩展版本）改进方案 |
| :--- | :--- | :--- | :--- | :--- |
| 1 | 特征条件与数值范围 | 支持扁平 `EQ/NE/LT/LE/GT/GE/IN` | 缺少区间简写 `BETWEEN` 与缺失值判断 `IS_NULL/NOT_NULL` | 新增 `BETWEEN`、`IS_NULL`、`NOT_NULL` 与 `NOT_IN`（100% 向后兼容） |
| 2 | 逻辑组合（AND/OR/NOT） | §4.3 文本声称支持，**但 §4.4 Schema 漏写！** | `conditions.applicable_all` 仅支持隐式顶层 AND，无法表达 `(F_ART_09 > 0.6 OR F_ART_07 < 0.6) AND NOT high_traffic` | 在 `$defs.predicate` 补齐递归 `{"op": "AND"|"OR", "children": [...]}` 与 `{"op": "NOT", "child": {...}}`（修复基线文档与 Schema 自相矛盾） |
| 3 | 文章类型 / 查询意图 / 目标平台 | 可通过 `field: "query.intent_type"` 等谓词表达 | 缺少顶层显式声明字段 `applicability_matrix` 供快速索引检索 | 新增可选 `applicability_scope`（`genres`, `intents`, `platforms`, `surfaces`）用于数据库 GIN 索引快速召回 |
| 4 | 来源要求 / 编辑位置 / 操作类型 / 编辑预算 / 事实约束 / 冲突与前置 | `v1.0` 已完整定义核心字段 | `conflicts_with` 无法区分硬互斥与软冲突；缺字数预算上限 `max_added_chars` | `graph_relations` 新增可选 `soft_conflicts_with`；`hard_constraints` 新增可选 `max_added_chars` |
| 5 | 完成条件 / 失败处理 / 回滚操作 | `v1.0` 仅在策略卡自然语言描述，Schema 中缺失 | 机器无法自动校验策略执行后是否达成预期特征改善或自动回滚 | 新增可选结构化块 `verification_and_rollback`（`post_conditions`, `on_failure`, `rollback_triggers`） |
| 6 | 生命周期与动态证据引用 | **故意不写入 DSL 静态文件（严格执行三元分离！）** | 正确！绝不能将实时 `eb_ci_lo` 或 `S8_PRODUCTION` 硬编码进不可变 DSL JSON | **继续严守三元分离**：DSL 仅允许可选声明 `evidence_binding.pit_view_name`（引用指针，不含实时数值） |

> **兼容策略**`【工程设计建议】`：WP09 第一步直接落地修复递归 `AND/OR/NOT` 漏洞后的 `geo_dsl_v1.0`（保留 `schema_version = "geo_dsl_v1.0"` 对齐 WP09 验收标准），并将 `applicability_scope`、`verification_and_rollback` 等增强字段列为向后兼容的可选扩展提案 **`geo_dsl_v1.1-proposal`**（完整 Schema 见 [附录I](file:///e:/RAG/phase10/appendices/附录I_GEO-DSL_JSON_Schema及示例.md)）。

### 9.2 GEO-DSL JSON Schema（兼容 `v1.0` 并修复递归谓词缺陷的 `v1.1-proposal` 核心段）

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://ugeo.internal/schemas/geo-strategy-dsl-v1.1-proposal.json",
  "title": "GEO-Strategy-DSL v1.1-proposal (Backward-Compatible with v1.0)",
  "type": "object",
  "required": [
    "schema_version", "strategy_id", "version", "name",
    "mechanism_spec", "conditions", "fact_requirements",
    "graph_relations", "execution_program", "hard_constraints", "model_attributes"
  ],
  "additionalProperties": false,
  "properties": {
    "schema_version": { "type": "string", "enum": ["geo_dsl_v1.0", "geo_dsl_v1.1-proposal"] },
    "strategy_id": { "type": "string", "pattern": "^STR_(CORE|EXT|DISC)_[0-9]{4}$" },
    "version": { "type": "string", "pattern": "^[0-9]+\\.[0-9]+\\.[0-9]+$" },
    "name": { "type": "string", "minLength": 2, "maxLength": 120 },
    "mechanism_spec": {
      "type": "object",
      "required": ["summary", "target_defects", "expected_effect_axes", "known_risks"],
      "properties": {
        "summary": { "type": "string", "minLength": 10 },
        "target_defects": { "type": "array", "items": { "type": "string" }, "minItems": 1 },
        "expected_effect_axes": { "type": "array", "items": { "type": "string" }, "minItems": 1 },
        "known_risks": { "type": "array", "items": { "type": "string" } },
        "initial_evidence_grade": { "type": "string", "enum": ["E1_MECHANISM_HYPOTHESIS", "E2_SANDBOX_ONLY", "E4_BASELINE"] }
      }
    },
    "conditions": {
      "type": "object",
      "required": ["applicable_all", "exclusion_any"],
      "properties": {
        "applicable_all": { "type": "array", "items": { "$ref": "#/$defs/predicate" } },
        "exclusion_any": { "type": "array", "items": { "$ref": "#/$defs/predicate" } }
      }
    },
    "fact_requirements": {
      "type": "object",
      "required": ["requires_new_facts", "required_fact_types", "min_source_tier"],
      "properties": {
        "requires_new_facts": { "type": "boolean" },
        "required_fact_types": { "type": "array", "items": { "type": "string" } },
        "min_source_tier": { "type": "string", "enum": ["A", "B", "C", "D", "NONE"] }
      }
    },
    "graph_relations": {
      "type": "object",
      "required": ["conflicts_with", "requires_prior", "precedence_rank"],
      "properties": {
        "conflicts_with": { "type": "array", "items": { "type": "string", "pattern": "^STR_(CORE|EXT|DISC)_[0-9]{4}$" } },
        "soft_conflicts_with": { "type": "array", "items": { "type": "string", "pattern": "^STR_(CORE|EXT|DISC)_[0-9]{4}$" } },
        "requires_prior": { "type": "array", "items": { "type": "string", "pattern": "^STR_(CORE|EXT|DISC)_[0-9]{4}$" } },
        "precedence_rank": { "type": "integer", "minimum": 1, "maximum": 999 }
      }
    },
    "execution_program": {
      "type": "object",
      "required": ["primitives", "edit_scope", "slot_instruction_template"],
      "properties": {
        "primitives": { "type": "array", "items": { "type": "string" }, "minItems": 1 },
        "atomic_ops": { "type": "array", "items": { "type": "string" } },
        "edit_scope": {
          "type": "string",
          "enum": ["none", "metadata_and_headings", "headings_only", "lead_paragraph", "target_paragraphs", "table_insert", "table_and_lead", "section_insert", "tail_section", "global_lexical", "technical_metadata"]
        },
        "slot_instruction_template": { "type": "string", "minLength": 5 }
      }
    },
    "hard_constraints": {
      "type": "object",
      "required": ["respect_frozen_blocks", "no_fact_mutation", "max_edit_ratio", "max_shrink_ratio"],
      "properties": {
        "respect_frozen_blocks": { "const": true },
        "no_fact_mutation": { "const": true },
        "max_edit_ratio": { "type": "number", "minimum": 0.0, "maximum": 0.5 },
        "max_shrink_ratio": { "type": "number", "minimum": 0.0, "maximum": 0.2 },
        "max_added_chars": { "type": "integer", "minimum": 0, "maximum": 2000 }
      }
    },
    "model_attributes": {
      "type": "object",
      "required": ["edit_cost", "action_layer", "is_noop", "is_technical_only"],
      "properties": {
        "edit_cost": { "type": "number", "minimum": 0.0, "maximum": 1.0 },
        "action_layer": { "type": "string", "enum": ["meta", "structure", "fact", "technical", "noop"] },
        "is_noop": { "type": "boolean" },
        "is_technical_only": { "type": "boolean" }
      }
    },
    "verification_and_rollback": {
      "type": "object",
      "properties": {
        "post_conditions": { "type": "array", "items": { "$ref": "#/$defs/predicate" } },
        "on_failure": { "type": "string", "enum": ["RETRY_SLOT_MAX_2", "FALLBACK_NO_OP", "ESCALATE_HUMAN"] },
        "rollback_triggers": { "type": "array", "items": { "type": "string" } }
      }
    }
  },
  "$defs": {
    "predicate": {
      "oneOf": [
        {
          "type": "object",
          "required": ["op", "field", "value"],
          "additionalProperties": false,
          "properties": {
            "op": { "type": "string", "enum": ["EQ", "NE", "LT", "LE", "GT", "GE", "IN", "NOT_IN", "BETWEEN"] },
            "field": { "type": "string", "pattern": "^(x_art|x_qry|x_ax|x_hist|query|platform|plugin)\\.[A-Za-z0-9_]+$" },
            "value": {}
          }
        },
        {
          "type": "object",
          "required": ["op", "children"],
          "additionalProperties": false,
          "properties": {
            "op": { "type": "string", "enum": ["AND", "OR"] },
            "children": { "type": "array", "minItems": 1, "items": { "$ref": "#/$defs/predicate" } }
          }
        },
        {
          "type": "object",
          "required": ["op", "child"],
          "additionalProperties": false,
          "properties": {
            "op": { "const": "NOT" },
            "child": { "$ref": "#/$defs/predicate" }
          }
        }
      ]
    }
  }
}
```

### 9.3 五条核心策略完整合法 JSON 实例（严格覆盖要求五类）

> **说明**：以下 5 条完整实例分别对应任务书指定的 **关键词优化（`STR_CORE_0009` 实体与核心词自然覆盖）**、**结构化摘要（`STR_CORE_0002`）**、**术语增强（`STR_CORE_0015`）**、**权威引用（`STR_CORE_0008`）**、**统计数据增强（`STR_CORE_0013`）**，严格恪守三元分离原则（不含任何动态引用率或生命周期状态字段）。

#### 实例 1：关键词优化白帽版 — `STR_CORE_0009`（实体名称明确化）
```json
{
  "schema_version": "geo_dsl_v1.1-proposal",
  "strategy_id": "STR_CORE_0009",
  "version": "1.0.0",
  "name": "实体名称明确化与核心词自然覆盖",
  "mechanism_spec": {
    "summary": "在标题与首段补全品牌/产品/机构标准全称及首次缩写，自然对齐主查询核心实体词，保障 BM25 词面召回并硬控密度防止关键词堆砌惩罚。",
    "target_defects": ["low_title_entity_coverage", "ambiguous_entity_alias"],
    "expected_effect_axes": ["retrieval_bm25_recall", "explicit_citation_rate"],
    "known_risks": ["keyword_stuffing_penalty", "h1_seo_fluctuation"],
    "initial_evidence_grade": "E2_SANDBOX_ONLY"
  },
  "conditions": {
    "applicable_all": [
      {
        "op": "OR",
        "children": [
          {"op": "LT", "field": "x_art.F_ART_03", "value": 0.70},
          {"op": "LT", "field": "plugin.F_SEM_C01", "value": 0.65}
        ]
      }
    ],
    "exclusion_any": [
      {"op": "GT", "field": "plugin.F_RSK_C01", "value": 5.0}
    ]
  },
  "fact_requirements": {"requires_new_facts": false, "required_fact_types": [], "min_source_tier": "NONE"},
  "graph_relations": {"conflicts_with": ["STR_CORE_0018"], "soft_conflicts_with": [], "requires_prior": [], "precedence_rank": 10},
  "execution_program": {
    "primitives": ["MIRROR_ENTITY_META"],
    "atomic_ops": ["OP_09A", "OP_09B", "OP_09C", "OP_09E"],
    "edit_scope": "metadata_and_headings",
    "slot_instruction_template": "在标题或首段将泛指替换为租户标准实体全称（首次附缩写），自然覆盖主查询核心词，单核心词首屏出现严禁超过2次；高流量页禁止修改H1。"
  },
  "hard_constraints": {"respect_frozen_blocks": true, "no_fact_mutation": true, "max_edit_ratio": 0.05, "max_shrink_ratio": 0.05, "max_added_chars": 120},
  "model_attributes": {"edit_cost": 0.01, "action_layer": "meta", "is_noop": false, "is_technical_only": false},
  "verification_and_rollback": {
    "post_conditions": [{"op": "GE", "field": "x_art.F_ART_03", "value": 0.85}],
    "on_failure": "RETRY_SLOT_MAX_2",
    "rollback_triggers": ["BM25_DROP_GT_3PCT", "KEYWORD_STUFFING_DETECTED"]
  }
}
```

#### 实例 2：结构化摘要 — `STR_CORE_0002`
```json
{
  "schema_version": "geo_dsl_v1.1-proposal",
  "strategy_id": "STR_CORE_0002",
  "version": "1.0.0",
  "name": "长文文首结构化摘要框",
  "mechanism_spec": {
    "summary": "为超2500字非高流量长文在文首构造3-5条高信息密度事实要点框并附适用范围说明，降低长文切块抽取损失，同时硬禁高自然流量页防点击下滑。",
    "target_defects": ["long_doc_missing_exec_summary"],
    "expected_effect_axes": ["claim_adoption_rate", "explicit_citation_rate"],
    "known_risks": ["organic_ctr_cannibalization_omio"],
    "initial_evidence_grade": "E1_MECHANISM_HYPOTHESIS"
  },
  "conditions": {
    "applicable_all": [
      {"op": "GT", "field": "x_art.char_count", "value": 2500},
      {"op": "LT", "field": "plugin.F_STR_C03", "value": 0.50}
    ],
    "exclusion_any": [
      {"op": "EQ", "field": "x_hist.F_HIST_C01", "value": 2}
    ]
  },
  "fact_requirements": {"requires_new_facts": false, "required_fact_types": [], "min_source_tier": "NONE"},
  "graph_relations": {"conflicts_with": ["STR_CORE_0018"], "soft_conflicts_with": ["STR_CORE_0001"], "requires_prior": [], "precedence_rank": 55},
  "execution_program": {
    "primitives": ["INSERT_EXEC_SUMMARY"],
    "atomic_ops": ["OP_02A", "OP_02B", "OP_02C", "OP_02D"],
    "edit_scope": "lead_paragraph",
    "slot_instruction_template": "基于正文既有已核验内容在文首生成3-5条独立可读要点（总字数<=200字），显式标明适用对象与数据口径，严禁引入正文之外的新结论。"
  },
  "hard_constraints": {"respect_frozen_blocks": true, "no_fact_mutation": true, "max_edit_ratio": 0.10, "max_shrink_ratio": 0.10, "max_added_chars": 260},
  "model_attributes": {"edit_cost": 0.03, "action_layer": "structure", "is_noop": false, "is_technical_only": false},
  "verification_and_rollback": {
    "post_conditions": [{"op": "GE", "field": "plugin.F_STR_C03", "value": 0.70}],
    "on_failure": "FALLBACK_NO_OP",
    "rollback_triggers": ["FACT_CONFLICT_GT_0", "ORGANIC_CTR_DROP_GT_3PCT"]
  }
}
```

#### 实例 3：术语增强防掉分版 — `STR_CORE_0015`（关键术语规范）
```json
{
  "schema_version": "geo_dsl_v1.1-proposal",
  "strategy_id": "STR_CORE_0015",
  "version": "1.0.0",
  "name": "关键术语规范（保留口语词并增量补充标准术语）",
  "mechanism_spec": {
    "summary": "统一全篇实体与概念别名，采用保留用户口语词+括号补充行业标准术语的增量并存方式，兼顾生成权威信号与 BM25 词面召回底线。",
    "target_defects": ["inconsistent_terminology", "missing_domain_terms"],
    "expected_effect_axes": ["authority_signal", "entity_alignment"],
    "known_risks": ["bm25_term_replacement_drop", "over_jargonization"],
    "initial_evidence_grade": "E1_MECHANISM_HYPOTHESIS"
  },
  "conditions": {
    "applicable_all": [
      {
        "op": "OR",
        "children": [
          {"op": "LT", "field": "plugin.F_SEM_C03", "value": 0.80},
          {"op": "LT", "field": "plugin.F_SEM_C02", "value": 3.0}
        ]
      }
    ],
    "exclusion_any": [
      {"op": "IN", "field": "x_art.F_ART_02", "value": ["narrative_story"]}
    ]
  },
  "fact_requirements": {"requires_new_facts": true, "required_fact_types": ["terminology_glossary"], "min_source_tier": "B"},
  "graph_relations": {"conflicts_with": ["STR_CORE_0018"], "soft_conflicts_with": [], "requires_prior": ["STR_CORE_0009"], "precedence_rank": 12},
  "execution_program": {
    "primitives": ["NORMALIZE_TERMINOLOGY"],
    "atomic_ops": ["OP_15A", "OP_15B", "OP_15C", "OP_15D"],
    "edit_scope": "global_lexical",
    "slot_instruction_template": "对照授权术语表统一全文混乱别名；对关键通俗词在首次出现处以括号补充标准行业术语，严禁删除原有高频用户搜索口语词或改动注册商标。"
  },
  "hard_constraints": {"respect_frozen_blocks": true, "no_fact_mutation": true, "max_edit_ratio": 0.06, "max_shrink_ratio": 0.05, "max_added_chars": 180},
  "model_attributes": {"edit_cost": 0.015, "action_layer": "meta", "is_noop": false, "is_technical_only": false},
  "verification_and_rollback": {
    "post_conditions": [{"op": "GE", "field": "plugin.F_SEM_C03", "value": 0.90}],
    "on_failure": "RETRY_SLOT_MAX_2",
    "rollback_triggers": ["BM25_DROP_GT_3PCT", "TRADEMARK_MUTATED"]
  }
}
```

#### 实例 4：权威来源引用 — `STR_CORE_0008`（证据就近引用）
```json
{
  "schema_version": "geo_dsl_v1.1-proposal",
  "strategy_id": "STR_CORE_0008",
  "version": "1.0.0",
  "name": "权威证据就近内联引用",
  "mechanism_spec": {
    "summary": "将原稿文末参考文献或授权事实库中的真实 A/B 级权威出处压缩内联至对应主张同段，消除证据碎片化，严禁伪造任何来源或错配引用。",
    "target_defects": ["evidence_fragmentation", "unsourced_core_claims"],
    "expected_effect_axes": ["explicit_citation_rate", "citation_support_rate"],
    "known_risks": ["citation_mismatch_E03", "minor_fluency_interruption"],
    "initial_evidence_grade": "E1_MECHANISM_HYPOTHESIS"
  },
  "conditions": {
    "applicable_all": [
      {
        "op": "OR",
        "children": [
          {"op": "GT", "field": "x_art.F_ART_09", "value": 0.60},
          {"op": "LT", "field": "x_art.F_ART_07", "value": 0.60}
        ]
      }
    ],
    "exclusion_any": []
  },
  "fact_requirements": {"requires_new_facts": true, "required_fact_types": ["source_citation"], "min_source_tier": "B"},
  "graph_relations": {"conflicts_with": ["STR_CORE_0018"], "soft_conflicts_with": [], "requires_prior": [], "precedence_rank": 22},
  "execution_program": {
    "primitives": ["RELOCATE_SOURCE_NEAR"],
    "atomic_ops": ["OP_08A", "OP_08B", "OP_08C"],
    "edit_scope": "target_paragraphs",
    "slot_instruction_template": "仅使用原文已有参考来源或授权 fact_id 对应的真实机构/标准号/年份，在核心主张同句内联标注出处，每段不超过2处，严禁虚构出处或跨句错配。"
  },
  "hard_constraints": {"respect_frozen_blocks": true, "no_fact_mutation": true, "max_edit_ratio": 0.10, "max_shrink_ratio": 0.05, "max_added_chars": 250},
  "model_attributes": {"edit_cost": 0.02, "action_layer": "fact", "is_noop": false, "is_technical_only": false},
  "verification_and_rollback": {
    "post_conditions": [{"op": "LE", "field": "x_art.F_ART_09", "value": 0.50}],
    "on_failure": "RETRY_SLOT_MAX_2",
    "rollback_triggers": ["FABRICATED_SOURCE_E02", "UNSUPPORTED_CITATION_E03"]
  }
}
```

#### 实例 5：统计数据增强白帽版 — `STR_CORE_0013`（缺失一手事实补充）
```json
{
  "schema_version": "geo_dsl_v1.1-proposal",
  "strategy_id": "STR_CORE_0013",
  "version": "1.0.0",
  "name": "授权一手事实与可核验统计数据注入",
  "mechanism_spec": {
    "summary": "从租户三区分治双时态事实库召回原稿未覆盖的 A/B 级一手量化数据与实证事实，以完整数值+单位+条件+出处形式注入并执行跨段级联一致性扫描。",
    "target_defects": ["low_unique_fact_density", "vague_qualitative_claims"],
    "expected_effect_axes": ["explicit_citation_rate", "fact_adoption_rate"],
    "known_risks": ["cross_paragraph_cascade_inconsistency", "missing_fact_block"],
    "initial_evidence_grade": "E1_MECHANISM_HYPOTHESIS"
  },
  "conditions": {
    "applicable_all": [
      {"op": "GE", "field": "plugin.F_FCT_C05", "value": 1}
    ],
    "exclusion_any": []
  },
  "fact_requirements": {"requires_new_facts": true, "required_fact_types": ["tier_AB_unique_fact"], "min_source_tier": "B"},
  "graph_relations": {"conflicts_with": ["STR_CORE_0018"], "soft_conflicts_with": [], "requires_prior": [], "precedence_rank": 18},
  "execution_program": {
    "primitives": ["INJECT_VERIFIED_FACT"],
    "atomic_ops": ["OP_13A", "OP_13B", "OP_13C", "OP_13D"],
    "edit_scope": "target_paragraphs",
    "slot_instruction_template": "仅引用 authorized_fact_ids 白名单内 A/B 级有效统计数据与事实，以主体+数值+单位+工况+出处形式替换空泛形容词，并同步修正文内任何与新事实冲突的旧定性描述。"
  },
  "hard_constraints": {"respect_frozen_blocks": true, "no_fact_mutation": true, "max_edit_ratio": 0.15, "max_shrink_ratio": 0.10, "max_added_chars": 450},
  "model_attributes": {"edit_cost": 0.03, "action_layer": "fact", "is_noop": false, "is_technical_only": false},
  "verification_and_rollback": {
    "post_conditions": [{"op": "EQ", "field": "plugin.F_FCT_C03", "value": 0}],
    "on_failure": "ESCALATE_HUMAN",
    "rollback_triggers": ["HALLUCINATED_STAT_E01", "CASCADE_CONFLICT_GT_0"]
  }
}
```

### 9.4 非法 DSL 实例（3 类典型反例与拦截错误码）

1. **非法实例 A（破坏三元分离 + 越权修改冻结块）**：在 JSON 顶层写入 `"live_citation_rate": 0.35` 且设置 `"respect_frozen_blocks": false` → 触发 `ERR_DSL_SCHEMA_ADDITIONAL_PROP` 与 `ERR_DSL_FROZEN_CONST_VIOLATION`，**拒绝入库**。
2. **非法实例 B（策略 ID 不合规 + 引用未注册特征）**：`"strategy_id": "STR_01"` 且谓词引用 `"field": "x_art.F_MAGIC_99"` → 触发 `ERR_DSL_ID_PATTERN` 与 `ERR_DSL_UNKNOWN_FEATURE`（经 `feature_registry` 交叉校验拦截）。
3. **非法实例 C（循环依赖 + 非对称互斥）**：策略 A 声明 `requires_prior: ["STR_CORE_0004"]`，策略 B (`STR_CORE_0004`) 又声明 `requires_prior: ["STR_CORE_A"]`，或 `NO_OP` 漏声明与正文策略互斥 → 触发 `ERR_DSL_CYCLE_DETECTED` 与 `ERR_DSL_ASYMMETRIC_MUTEX`。

### 9.5 四级校验逻辑、版本升级与数据库表映射

- **四级校验流水线（`src/geo/strategies/validator.py`）**：
  - L1 **语法与常量校验**：`jsonschema.Draft202012Validator` 强校验 `additionalProperties: false`、`respect_frozen_blocks: true`、`no_fact_mutation: true`；
  - L2 **语义白名单校验**：校验 `primitives` 属于 18 个冻结内核原语、`field` 全部在 `feature_registry` 中存在且状态非 `DEPRECATED`；
  - L3 **全库图论一致性校验**：Kahn 拓扑排序检测 `requires_prior` 无环、校验 `conflicts_with` 对称性、校验 `STR_CORE_0018 (NO_OP)` 与所有 `is_technical_only == false && is_noop == false` 策略均存在对称互斥；
  - L4 **离线基准试跑校验（入 `S4_OFFLINE_L1` 前）**：在 10 篇固定样例上验证谓词求值零异常、无时间穿越字段引用。
- **版本升级与数据库表精确映射**：
  - `geo_core.geo_strategies`：以 `(strategy_id, version_num)` 为不可变联合主键；`dsl_payload` 存本 DSL JSON、`static_attrs_16` 存从 `model_attributes`/`hard_constraints` 投影的静态向量、`lifecycle_status` 独立存 `S0`–`S13` 审批态、`eb_alpha/eb_beta` 与 PIT 视图独立承载动态证据；
  - `geo_core.strategy_graph_edges`：入库事务内将 `graph_relations.conflicts_with`、`requires_prior` 与 `soft_conflicts_with` 同步物化为关系边，供 WP10 CP-SAT 毫秒级读取。

---

## 第二卷章节完成自检清单

| 检查项 | 第 4 章 | 第 5 章 | 第 6 章 | 第 7 章 | 第 8 章 | 第 9 章 | 核查结论 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 覆盖任务书全部要求 | 全球 GEO/RAG/归因顶会核查 + 冻结/扩展/无效四分池 | 全部 18 种子策略 × 36 字段完整策略卡 + 59 原子微操作 | 8 平台逐一分析 + 8 问 + 严格六值受控证据矩阵 | 9 大问题 + 18 策略初始关系矩阵（标来源） | 完整 S0–S13 + 10 漂移方法 + 9 干扰 + 6 问 + Mermaid | 18 项审计 + v1.1 提案 Schema + 5 完整实例 + 3 非法例 + 校验与 DB 映射 | **通过** |
| 是否存在“同上/略/其余类似” | 无 | **无（18 张卡逐张写全 36 项）** | 无 | 无 | 无 | 无 | **通过** |
| 既有冻结基线保护 | 保留 18 策略 ID 与定义 | 保留全部 18 策略原定义 | 不外推模拟结论至真实中文平台 | 显式标注补全 `NO_OP` 互斥边 | 严格沿用 S0–S13 | 显式标注 `v1.1-proposal` 为建议扩展版 | **通过** |
| 与下一卷衔接点 | 文献实证边界直接限定第三卷冷启动先验设定 | 18 策略触发特征与成本直接进入第十章诊断与第十一章排序 | 平台异质性驱动第三卷分 `(platform, surface)` 条件化决策 | 冲突/前置图与交互项直接输入第十二章 CP-SAT 模型 | 仅 `S7/S8` 策略池进入第十四章 14 步决策召回 | DSL 验证与三元分离直接供 WP10 决策器读取 | **连贯** |

---

# 第三卷：WP10 自主专业决策引擎专项研究（第 10–14 章）

> **对应工作包**：`WP10（方案零专业决策引擎）`  
> **冻结基线核对范围**：`9B-3` 第一章（9 输入 12 输出）、第五章（方案零 14 步决策流程与伪代码）、第九章（OR-Tools CP-SAT 9 类约束）、`02` 手册第二部 L3153（13 类冻结处置动作枚举）、`ADR-005`（首版强制方案零）、`WP10` 开发任务拆解与 Codex 提示词。  
> **纪律红线声明**：(1) 严格区分**启发式排序分 / 预测收益 / 实测效果 / 因果增量**，严禁将人工权重分数描述为真实引用率提升；(2) `decision_mechanism == 'deterministic_rule'` 时 `exploration_prob` 必须为 `NULL`，仅预注册随机探索时写入真实 $p_b \in (0,1]$；(3) 本文全部数值算例均显式标注 `【演示数据】`。

---

## 第十章 文章问题诊断与策略召回

### 10.1 从文章输入到候选策略召回的六阶段诊断流水线

端到端诊断链路严格遵循：
$$\text{文章输入 } d_0 \longrightarrow \text{Document IR 解析} \longrightarrow \text{PIT 特征提取 } \mathbf{x}(t_0) \longrightarrow \text{分级问题诊断 } \mathcal{D} \longrightarrow \text{适用性与事实门控} \longrightarrow \text{候选策略召回 } \mathcal{C}_{\text{feas}}$$

以下逐一回答任务书提出的 **9 项核心诊断与召回工程问题**`【工程设计建议】`：

1. **如何通过特征识别文章存在的问题？**
   - 对每一项可干预特征 $f_i$ 定义明确的健康区间或阈值条件（按文章体裁 `F_ART_02` 与查询意图 `intent_type` 条件化），并按缺陷机理划分为 **6 大问题族**：(a) **技术可读性阻塞**（`D_AX`：`F_AX_01 == 0`）；(b) **事实冲突与过期风险**（`D_FACT_CONF`：`F_FCT_C03 > 0` 或 `F_FCT_C02 < 1.0`）；(c) **一手信息增益缺口**（`D_FACT_GAP`：`F_FCT_C05 >= 1` 或 `F_FCT_C01 > 0.35`）；(d) **检索与意图覆盖缺口**（`D_RET_GAP`：`F_QRY_01 < 0.55`、`F_QRY_02 < 0.45`、`F_ART_03 < 0.70`）；(e) **结构与可提取性缺陷**（`D_STRUCT`：`F_ART_08 == 0`、`F_ART_09 > 0.50`、`F_ART_10 < 0.60`、`F_ART_11 < 0.50`、`F_ART_15 < 0.75`）；(f) **合规与过度营销风险**（`D_RISK`：`F_RSK_C01 > 3.0`）。
2. **如何确定问题的严重程度（Severity Quantification）？**
   - 为每个检出问题 $d \in \mathcal{D}$ 定义连续归一化的严重度 $s_d \in [0, 1]$ 与四级离散严重等级（`S_BLOCKER` / `S_HIGH` / `S_MEDIUM` / `S_LOW`）：
     $$s_d = \text{clip}\!\left(\frac{\theta_d^{\text{target}} - x_d}{\theta_d^{\text{target}} - \theta_d^{\text{floor}}},\; 0,\; 1\right) \quad (\text{正向特征，反向特征取对称形式})$$
     其中 $\theta_d^{\text{target}}$ 为健康目标值，$\theta_d^{\text{floor}}$ 为下界参考值；`D_AX` 与 `D_FACT_CONF` 固定赋予 `S_BLOCKER`（$s_d = 1.0$），优先触发短路处置。
3. **如何将问题映射到一个或多个策略？**
   - 采用**“多对多声明式映射（Defect-to-Strategy Bipartite Graph）”**：通过 WP09 `GEO-DSL` 的 `mechanism_spec.target_defects` 与 `conditions` 自动反演生成索引表（无需在代码中硬编码 `if/else` 列表），确保新增 DSL 策略时自动纳入召回。例如“证据碎片化（`F_ART_09 > 0.6`）”同时映射 `STR_CORE_0006`（数值条件绑定）与 `STR_CORE_0008`（证据就近引用），由下游排序与 CP-SAT 按成本与预算联合优选。
4. **如何区分必要修改（Mandatory）与可选修改（Optional）？**
   - **必要修改（Compliance / Blocker Mandatory）**：仅限三类——(i) `F_AX_01 == 0`（不修 AX 则零抓取，强制触发 `STR_16`）；(ii) `F_FCT_C03 > 0` 存在已确权 `SUPERSEDED` 事实冲突（合规底线，强制触发 `STR_17`）；(iii) 触发 `E08` 严重夸大/违法广告词。
   - **可选修改（Value-Driven Optional）**：其余全部 15 类 GEO 增益策略均属可选，**必须通过“净收益 > 0”与“预算/风险护栏”双重检验**方可执行。
5. **如何判断文章已经足够好（Sufficiency Criterion）？**
   - 定义文章“健康充分条件”：同时满足 `F_AX_01 == 1`、`F_FCT_C03 == 0`、`F_ART_16 >= 0.95`、`F_RSK_C01 == 0`、且所有检出可选问题的加权最大缺口严重度 $\max_{d \in \mathcal{D}_{\text{opt}}} s_d < \tau_{\text{gap}}$（首版保守默认 $\tau_{\text{gap}} = 0.25$，属待实测校准参数 `9B3-001`），则直接裁决 `NO_OP`。
6. **如何识别修改后反而可能变差的情况（Negative-Harm Pre-Screening）？**
   - 建立 **4 条负面风险前置预警规则**：(a) **高权稳态风险**：`F_HIST_C01 == 2`（高自然流量页）执行 `STR_02` 摘要框或改写 H1（SearchPilot/Omio −6.5% 实证）；(b) **词面检索破坏风险**：文章当前 `F_QRY_01 >= 0.80` 但试图大改术语（SAGEO −14% 风险）；(c) **高冻结占比挤压风险**：`F_RSK_C03 > 0.80`（80% 以上内容冻结，强行局部改写易破坏上下文连贯）；(d) **策略历史高失败率风险**：PIT 证据显示 `neg_fail_rate_30d < -0.20`（即近 30 天门控/实网失败率 >20%）。
7. **如何避免为了优化而强制改写？**
   - 在架构层通过两道铁锁杜绝“顺从性必改”：(a) **独立决策权**——决策层不调用生成 LLM 决定是否改写；(b) **零基线显式竞争**——CP-SAT 中 `NO_OP` 恒对应目标值 `0`，所有候选策略均扣除编辑成本 $c_j$ 与不确定性风险惩罚 $\lambda \hat{\sigma}_j$，只要净值 $\le 0$ 必然退回 `NO_OP`。
8. **如何识别事实不足并请求人工补录（`REQUEST_MISSING_FACTS`）？**
   - 当文章存在显著信息或子问缺口（如 `F_QRY_02 < 0.45` 或对比意图缺 `F_ART_11 == 0` 或 `F_FCT_C01 > 0.40`），且**所有能修复该核心缺口的候选策略（如 `STR_03/04/12/13/14`）均因 `fact_requirements` 在 `FactRepository` 中无法匹配到有效 A/B 级 `fact_id` 而被置为 `is_feasible = false`**，系统立即短路熔断并输出 `REQUEST_MISSING_FACTS` 及结构化《缺失独家事实补采清单》（含所需 `required_fact_types`、最低证据等级与建议上传材料类型）。
9. **如何识别需要保护的高表现历史文章？**
   - 组合 `F_HIST_C01 == 2`（高历史自然流量核心页）与 `F_HIST_C02 >= 0.60`（近 30 天在目标 `(platform, surface)` 已达高引用稳态，阈值待实测标定）且 `F_FCT_C03 == 0`：触发 **High-Value Protection Mode**——自动禁用 `STR_02` 与 H1 修改、将总改幅硬预算从 `0.20` 压降至 `0.10`、并将风险厌恶系数 $\lambda$ 上调至 $2\lambda$，除非存在显著高确定性缺口否则一律判 `NO_OP`。

---

### 10.2 完整特征—问题—候选策略映射矩阵（全覆盖 20 冻结特征 + 核心插件特征 × 18 种子策略）

> 完整独立复用版见 [附录F](file:///e:/RAG/phase10/appendices/附录F_特征问题策略映射矩阵.md)。

| 触发特征 ID（与插件特征） | 异常判定条件（首版初始阈值，待 `9B3-001` 标定） | 诊断问题标识与描述 | 问题等级 | 召回候选策略 ID | 事实/阻断兜底动作 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `F_AX_01`, `F_AX_C01/02` | `F_AX_01 == 0` 或 `F_AX_C02 > 0.30` | `DEF_AX_BLOCKED`：爬虫拦截/非200/JS空壳 | `S_BLOCKER` | `STR_CORE_0016` | 短路 `AX_FIX_ONLY` |
| `F_ART_16`, `F_FCT_C03` | `F_FCT_C03 > 0` 或存在 `SUPERSEDED` | `DEF_FACT_CONFLICT`：原稿含过期/冲突数值 | `S_BLOCKER` | `STR_CORE_0017` | 若为 `DISPUTED` 转 `HOLD_PUBLISH` |
| `F_ART_01` | `F_ART_01 < 0.25`（严重偏离目标行业） | `DEF_TOPIC_MISMATCH`：文章与目标业务主题错位 | `S_HIGH` | 无常规微创策略 | 分流 `RETARGET_TOPIC` / `REJECT_UNRECOVERABLE` |
| `F_ART_02`, `F_SEM_C06` | `F_SEM_C06 < 0.40`（体裁与意图严重错配） | `DEF_GENRE_MISMATCH`：表达形式不契合查询意图 | `S_MEDIUM` | `STR_CORE_0004`, `STR_CORE_0003` | 极端错配分流 `CHANGE_FORMAT` |
| `F_ART_03`, `F_SEM_C01` | `F_ART_03 < 0.70` 或 `F_SEM_C01 < 0.65` | `DEF_LOW_ENTITY_COV`：标题/首屏缺标准实体词 | `S_HIGH` | `STR_CORE_0009` | 无新增事实要求 |
| `F_ART_04`, `F_ART_14` | `F_ART_04 < 0.25` 或 `F_ART_14 > 0.35` | `DEF_LOW_INFO_DENSITY`：信息稀疏/模板冗余高 | `S_MEDIUM` | `STR_CORE_0013`, `STR_CORE_0002`（低流量）, `STR_CORE_0011` | 缺新事实时谨慎降级 `NO_OP` |
| `F_ART_05`, `F_ART_06`, `F_FCT_C05` | `F_FCT_C05 >= 1` 且 `F_ART_05/06` 偏低 | `DEF_MISSING_UNIQUE_FACTS`：缺少独家量化实证 | `S_HIGH` | `STR_CORE_0013` | 知识库无 A/B 级事实时转 `REQUEST_MISSING_FACTS` |
| `F_ART_07`, `F_FCT_C01`, `F_FCT_C04` | `F_ART_07 < 0.60` 或 `F_FCT_C01 > 0.35` | `DEF_UNSOURCED_CLAIMS`：核心断言缺少权威出处 | `S_HIGH` | `STR_CORE_0008`, `STR_CORE_0013` | 无真实出处时转 `REQUEST_MISSING_FACTS` |
| `F_ART_08` | `F_ART_08 == 0`（非法律/叙事文） | `DEF_MISSING_LEAD_ANSWER`：首段未直出核心结论 | `S_MEDIUM` | `STR_CORE_0001` | 冻结首段则跳过 |
| `F_ART_09`, `F_EXT_C04` | `F_ART_09 > 0.50` 或 `F_EXT_C04 < 0.70` | `DEF_EVIDENCE_FRAG`：数值、条件与出处跨段分散 | `S_HIGH` | `STR_CORE_0006`, `STR_CORE_0008` | 缺 `condition_spec` 则仅保原文 |
| `F_ART_10`, `F_STR_C01` | `F_ART_10 < 0.60` 且字数 `>= 600` | `DEF_POOR_HEADINGS`：标题层级混乱或空泛无信息 | `S_MEDIUM` | `STR_CORE_0011` | 高流量页锁死 H1 仅改 H2/H3 |
| `F_ART_11` | `F_ART_11 < 0.50` 且 `intent ∈ {comparison, review}` | `DEF_MISSING_SPEC_TABLE`：对比意图缺少规范参数表 | `S_HIGH` | `STR_CORE_0004`（前置 `STR_0013`） | 缺 `numeric_spec` 触发 `REQUEST_MISSING_FACTS` |
| `F_ART_12`, `F_QRY_02` | `F_ART_12 == 0` 且 `F_QRY_02 < 0.50` | `DEF_MISSING_QA_COVERAGE`：缺针对性事实问答块 | `S_MEDIUM` | `STR_CORE_0003`（前置 `STR_0013`） | 缺 `verified_qa_fact` 禁用防空壳 FAQ |
| `F_ART_13`, `F_FCT_C02`, `F_HIST_C03` | `F_ART_13 < 0.60` 且 `F_ART_06 > 0` | `DEF_TEMPORAL_DETACHED`：时效数据缺年份/口径锚定 | `S_HIGH` | `STR_CORE_0007` | 缺确切年份严禁伪造（防 `E05`） |
| `F_ART_15`, `F_EXT_C02`, `F_STR_C04` | `F_ART_15 < 0.75` 或 `F_EXT_C02 > 0.30` | `DEF_DANGLING_ANAPHORA`：段首裸代词/跨段指代断裂 | `S_MEDIUM` | `STR_CORE_0010`（前置 `STR_0009`） | 先行词歧义则跳过 |
| `F_EXT_C01` | `F_EXT_C01 == 0` 且 `intent == definition` | `DEF_MISSING_DEFINITION`：定义意图缺规范定义句 | `S_MEDIUM` | `STR_CORE_0005` | 缺 `official_definition` 则不编造 |
| `F_SEM_C02`, `F_SEM_C03` | `F_SEM_C03 < 0.80` 或 `F_SEM_C02 < 3.0` | `DEF_TERM_INCONSISTENT`：别名混用或缺少标准术语 | `S_LOW` | `STR_CORE_0015`（前置 `STR_0009`） | 缺术语表跳过；严禁删口语词 |
| `F_QRY_01`, `F_QRY_02` | `F_QRY_02 < 0.45`（薄弱衍生子问未覆盖） | `DEF_SUBQUERY_BLIND_SPOT`：Fan-Out 子问存在盲区 | `S_HIGH` | `STR_CORE_0012`（前置 `STR_0013`） | 缺 `subquery_fact` 触发 `REQUEST_MISSING_FACTS` |
| `F_RSK_C01` + `boundary_spec` | 营销词偏高或选型文无限制说明 | `DEF_MISSING_BOUNDARY`：缺适用边界易触发 VCR 惩罚 | `S_MEDIUM` | `STR_CORE_0014`（表后执行） | 缺授权 `boundary_spec` 严禁自编缺陷 |
| `F_STR_C03`, `char_count` | `char_count > 2500` 且 `F_STR_C03 < 0.50` 且 `F_HIST_C01 < 2` | `DEF_LONG_DOC_NO_SUMMARY`：非高流量长文缺顶部要点 | `S_LOW` | `STR_CORE_0002` | `F_HIST_C01 == 2` 硬禁用 |
| `F_HIST_C01`, `F_HIST_C02`, `F_EV_DIR` | 高稳态无严重缺口或所有可行策略净值 `<= 0` | `DEF_NO_ACTIONABLE_GAP`：无需修改 / 风险大于收益 | `S_NONE` | `STR_CORE_0018 (NO_OP)` | 直接零修改退避保护 |

---

## 第十一章 冷启动策略排序

### 11.1 十种排序与收益估计方法系统比较（零训练阶段 vs 有数据阶段）

| 方法类别 | 核心机理 | 零训练数据（T3=0）是否可用 | 所需最低真实数据前提 | 可解释性 | 过拟合风险 | 是否输出校准因果增量 | 本项目演进阶段定位 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **1. 专家规则评分** | 显式逻辑规则打分 | **第 1 天可用** | 0 | 极高 | 无（依赖先验合理性） | 否（仅优先级） | **首版采用（缺口匹配子项）** |
| **2. 加权线性排序** | 多维归一化特征加权线性组合 | **第 1 天可用** | 0（人工初始权重） | 极高 | 极低 | 否（仅启发式分） | **首版采用（冷启动主框架）** |
| **3. 多属性决策（MCDM / AHP）** | 一致性矩阵确定准则权重 | **第 1 天可用** | 0（专家两两比较） | 高 | 无 | 否 | **可用于首版权重初始化校验**（保证各维度权重一致性比率 CR < 0.1） |
| **4. TOPSIS** | 计算候选到正/负理想解的欧氏距离比 | **第 1 天可用** | 0 | 高 | 极低 | **否（且缺绝对零锚点，对 `NO_OP` 不友好！）** | **不作为主框架**：TOPSIS 为相对距离比，改变候选集易发生“秩反转（Rank Reversal）”，不如带绝对零基准的线性/贝叶斯净效用稳健 |
| **5. 贝叶斯先验 / 经验贝叶斯（EB）** | Beta-Binomial / 正态共轭先验随观测平滑收缩更新 | **第 1 天可用（纯先验起跑，1 条样本即平滑更新）** | 0 起步，≥10 组开始数据主导 | **极高** | 极低 | **输出保守下界估计（随 T3 数据收敛至实测）** | **首版核心必选（`eb_ci_lo` + 不确定性 $\hat{\sigma}_j$）** |
| **6. Learning to Rank (Pointwise/Listwise)** | 拟合组内排序损失（`rank_xendcg`） | **不可用** | ≥150–300 组 T3 排序组（≥30 独立家族） | 中高（SHAP） | 中 | 否（须独立验证折校准） | **二期首选（方案一候选目标）** |
| **7. LambdaMART (`lambdarank`)** | GBDT 优化 NDCG 梯度 + 支持硬单调约束 | **不可用** | ≥150–300 组 T3 排序组 | 中高（SHAP + 单调保证） | 中低 | 否（须独立验证折校准，解 `GEO-009`） | **二期首选（方案一核心架构）** |
| **8. Pairwise Ranking (RankNet/BPR)** | 学习策略对偏序概率 $P(s_a \succ s_b)$ | **不可用** | ≥150 组含成对比较的 T3 数据 | 中 | 中 | 否 | **二期消融备选** |
| **9. Contextual Bandit（LinUCB / Thompson Sampling）** | 基于上下文特征平衡探索与利用（Li et al. WWW 2010） | **不可用（或仅做无上下文先验探索）** | 需持续在线随机化采集 + 非空 $p_b$ + 较短反馈周期（GEO 延迟 7–30 天须用延迟反馈变体） | 中高 | 中 | 输出 UCB/采样上界而非无偏增量 | **二期/三期受控探索路由**（配合预注册实验池） |
| **10. 因果效应估计（DML / Causal Forest / CATE）** | 估计条件平均处理效应 $\hat{\tau}(\mathbf{x})$（Wager & Athey JASA 2018） | **不可用** | ≥500–1,000+ 组去偏/RCT 样本 | 中高 | 小样本方差大 | **是（唯一直接面向因果 CATE）** | **中远期（阶段 F）因果异质性分析** |

### 11.2 严格区分四类截然不同的数值口径（铁律声明）

`【项目既定决策】` 全代码库（字段名、日志、UI、商业报告）必须硬隔离以下四个概念，**任何违反均构成 P0 合规/科学错误**：
1. **启发式排序分（`heuristic_priority_score`, $h_j^{\text{cold}}$）**：方案零在零训练数据下融合缺口严重度、文献证据可信度与先验打分得到的**无量纲相对优先级指标**，仅用于决定“优先挑哪几条合理策略试跑”，**严禁表述为“预计提升引用率 X%”**。
2. **预测收益 / 排序分（`raw_rank_score`, $\hat{u}_j$）**：二期 LTR/神经模型输出的对数几率或排序打分，仅代表组内偏序高低，**无百分点量纲，严禁直接与成本相减**（`GEO-009`）。
3. **实测效果（`observed_metric_delta`, $\bar{Y}_{\text{post}} - \bar{Y}_{\text{pre}}$）**：真实平台采集到的原始观测差值，包含大盘波动、季节性与品牌热度混杂，**不可直接等同于策略净因果贡献**。
4. **因果增量（`calibrated_causal_uplift`, $\hat{\tau}_j$）**：经同域配对 RCT / DiD / CUPED 剥离混杂后得到的真实净处理效应（如 $+4.8\text{pp} \pm 2.1\text{pp}$），是策略晋级与长期商业归因的唯一合法真值口径。

---

### 11.3 方案零冷启动排序器完整数学模型（`Scheme0ColdStartRanker`）

为全面纳入任务书要求的 **10 大决策因素**（策略适用程度、问题严重程度、证据可信度、平台匹配程度、事实风险、编辑成本、修改范围、历史失败率、策略冲突、不确定性），将 `9B-3` §5.3 中过于简化的 `0.5 * eb_lo + 0.5 * gap_bonus` 精细化升级为可审计、可分解的**风险调整启发式净效用函数**（保持 `RankerPort` 接口 100% 兼容，所有超参收口于 `configs/decision_table.yaml` 以便 `9B3-001` 敏感性校准）`【工程设计建议】`：

对于任意通过硬门控的可行候选策略 $j \in \mathcal{C}_{\text{feas}}$，定义其**启发式冷启动排序净效用** $U_j^{\text{cold}}$：
$$U_j^{\text{cold}} = \underbrace{\left(w_1 G_j + w_2 E_j^{\text{cred}} \cdot P_{j,p,u} + w_3 \tilde{e}_{j}^{\text{EB}}\right)}_{\text{启发式正向优先级分 } h_j^{\text{cold}} \in [0, 1]} \;-\; \underbrace{\lambda_{\text{unc}} \hat{\sigma}_j}_{\text{不确定性折减}} \;-\; \underbrace{\left(\alpha_c c_j^{\text{edit}} + \alpha_r r_j^{\text{scope}} + \alpha_f R_j^{\text{fact}} + \alpha_h f_j^{\text{fail}}\right)}_{\text{综合成本与风险惩罚 } \Psi_j}$$

#### 完整变量定义、取值范围、初始化与缺失值处理表

| 符号 | 含义（对应 10 大因素） | 取值范围 | 计算公式与归一化方法 | 首版参数初始化与来源（标注待标定） | 缺失值处理规则 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| $G_j$ | **适用程度 × 问题严重度** | $[0, 1]$ | $G_j = \text{match\_ratio}_j \cdot \max_{d \in \mathcal{D}(j)} s_d$（命中的目标缺陷最大归一化严重度） | $w_1 = 0.45$（冷启动期以文档客观缺陷严重度为主导，待 `9B3-001` 标定） | 无匹配缺陷时 $G_j = 0$（不召回） |
| $E_j^{\text{cred}}$ | **文献/阶段证据可信度先验** | $[0, 1]$ | 按证据等级查表映射：`E1_MECHANISM=0.35`, `E2_SANDBOX=0.55`, `E3_SINGLE_RCT=0.80`, `E4_REPLICATED=1.00` | $w_2 = 0.25$（保守折减未实网验证策略，防止高估） | 未标等级默认 `E1=0.35` |
| $P_{j,p,u}$ | **目标 `(平台, 访问端)` 匹配系数** | $[0.2, 1.0]$ | 按第六章平台证据矩阵查表：`有正向=1.0`, `仅有间接=0.75`, `待验证/无公开=0.60`, `结果不一致=0.50`, `有负向=0.20` | 与 $E_j^{\text{cred}}$ 乘性耦合（平台不匹配自动折减先验） | 未知新平台默认 `0.60` |
| $\tilde{e}_j^{\text{EB}}$ | **经验贝叶斯正向后验均值（截断归一化）** | $[0, 1]$ | 样本量 $n_j=0$ 时取保守先验 $\mu_0 = 0.25$（映射到原始 `eb_ci_lo=0.05` 同等保守量级）；有 T3 数据后 $\tilde{e}_j^{\text{EB}} = \text{clip}\!\left(\frac{\hat{\mu}_j^{\text{EB}} + 0.10}{0.30}, 0, 1\right)$ | $w_3 = 0.30$（随真实 T3 样本增长平滑接管主导权） | 冷启动 $n_j=0$ 固定取先验 $\mu_0 = 0.25$ |
| $\hat{\sigma}_j$ | **不确定性标准差** | $[0, 0.5]$ | 经验贝叶斯后验标准差 $\hat{\sigma}_j = \sqrt{\frac{\alpha_j \beta_j}{(\alpha_j+\beta_j)^2(\alpha_j+\beta_j+1)}}$（$n_j=0$ 时 $\alpha_0=2,\beta_0=6 \Rightarrow \hat{\sigma}_0 \approx 0.144$） | 常规页 $\lambda_{\text{unc}} = 0.35$；高流量保护页 / 平台漂移期翻倍至 $0.70$ | 同先验 $\hat{\sigma}_0 = 0.144$ |
| $c_j^{\text{edit}}$ | **编辑与审校综合成本** | $[0, 1]$ | 取自 `GEO-DSL` `model_attributes.edit_cost`（0.01–0.05 区间，线性映射至 $[0,1]$ 即 $c_j^{\text{edit}} = \min(1, \text{edit\_cost}_j / 0.10)$） | $\alpha_c = 0.20$ | 缺失则拒绝加载 DSL |
| $r_j^{\text{scope}}$ | **修改范围惩罚** | $[0, 1]$ | $r_j^{\text{scope}} = \text{max\_edit\_ratio}_j / 0.50$（高流量页乘以保护系数 `2.0`） | $\alpha_r = 0.15$ | 缺失默认 `0.20` |
| $R_j^{\text{fact}}$ | **事实篡改/幻觉风险分** | $[0, 1]$ | `requires_new_facts=false` 取 `0.10`；需新事实且全 A 级取 `0.20`；B 级取 `0.35`；存在隐式级联风险（`STR_13/17`）加 `0.15` | $\alpha_f = 0.20$ | 无法判定等级时默认 `0.50`（保守） |
| $f_j^{\text{fail}}$ | **近 30 天历史失败率（正向化负值取反）** | $[0, 1]$ | $f_j^{\text{fail}} = -\text{neg\_fail\_rate\_30d} \in [0, 1]$（严格 PIT 截断，反映门控/实网历史失败率） | $\alpha_h = 0.40$（高失败率强力降权） | 冷启动 $n_j=0$ 时取 `0.0` |
| *策略冲突* | **第 10 因素：策略互斥与软冲突** | 约束/交互项 | 硬冲突交由第十二章 CP-SAT $z_a+z_b \le 1$ 硬执行；软冲突通过 $M_{ab} < 0$ 进入 CP-SAT 目标函数 | 独立于单策略排序，避免重复计罚 | 无边则 $M_{ab} = 0$ |

#### 敏感性分析、适用边界与升级路径
- **敏感性分析方案（回应 `9B3-001`）**：上线前在 30 篇中文盲测集上对 $(w_1, w_2, w_3)$ 与 $\lambda_{\text{unc}}$ 做网格扰动（±20%），核心检验两项指标：(a) 正常缺陷稿件 `NO_OP` 误杀率不超过 15%；(b) 已知高流量健康页 `NO_OP` 正确保护率达到 100%，且 Top-3 候选排序 Kendall $\tau \ge 0.80$（无权重微扰剧烈抖动）。
- **适用边界**：仅用于冷启动（0 至 <150 组 T3 样本）可解释排序；无法自动发现高阶非线性特征交叉。
- **向方案一/三+ 升级路径**：通过 `StrategyRankerPort` 统一端口（输入特征+候选，输出 `raw_rank_score`, `calibrated_uplift`, `uncertainty_std`, `risk_prob`），当真实 T3 配对样本达 150–300 组且通过独立验证折保序/Platt 校准后，无缝替换排序器实现，下游 CP-SAT 零代码修改。

---

## 第十二章 多策略组合优化

### 12.1 九种组合优化算法面向 GEO 任务的实战对比

通用 GEO 单次决策的活跃候选策略规模首期为 $M_t \le 18$、中期扩展至 $M_t \le 50\text{–}100$，核心挑战并非超大规模变量，而是**100% 强制满足逻辑蕴含、对称互斥、同块冲突、多维预算、二阶交互 $M_{jk}$、NO_OP 零锚点以及跨运行 100% 确定性复现**。下表结合本任务真实特征比较 9 种算法`【官方技术文档】【原始论文证据】【工程设计建议】`：

| 算法 | 能否 100% 保证硬约束（互斥/前置/预算） | 能否精确处理二阶交互 $M_{jk} z_j z_k$ | 18–100 策略在线求解耗时 | 确定性与可复现性 | 工程维护复杂度 | 本项目裁决 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **1. 贪心算法（Greedy / 性价比贪心）** | **否**（遇到 $a \to b$ 前置依赖且 $a$ 单项分低、$a+b$ 联合分高时直接错过全局最优） | 否 | <0.1 ms | 100% | 极低 | 仅作 CP-SAT 极端超时兜底（单选 Top-1 无前置依赖策略或 `NO_OP`） |
| **2. 动态规划（DP / 0-1 背包）** | **难以扩展**（多维预算：步数 + 改幅 + 字数 + API 成本 + 任意图互斥/前置会导致状态空间指数爆炸） | 困难 | 约束多时退化 | 100% | 高（每增 1 约束须重写转移方程） | 拒绝 |
| **3. 整数线性规划（MILP, `scipy.optimize.milp` / HiGHS）** | 是 | 需手工 McCormick 线性化辅助变量 | 1–10 ms | 高 | 中（逻辑蕴含与布尔乘积建模不如 CP-SAT 直观） | `GEO-008` 已统一收敛至 CP-SAT，避免双求解器分裂 |
| **4. Google OR-Tools CP-SAT** | **100% 硬保证**（原生 `AddImplication`、`AddBoolOr`、`AddLinearConstraint`） | **原生支持** `AddMultiplicationEquality(y, [z_j, z_k])` | **1–15 ms**（设硬超时 200 ms，100 策略仍毫秒级） | **设 `num_search_workers=1` + 固定排序建图后 100% 确定** | **极低（Apache-2.0，纯 Python API 清晰）** | **唯一核心主求解器（高度适配 GEO 组合决策）**`【项目冻结基线】` |
| **5. 最大权独立集（MWIS）** | 仅处理互斥冲突，**无法原生表达多维预算与前置依赖蕴含** | 否 | NP-hard | 视算法 | 中 | 仅是 CP-SAT 约束的一个真子集，不单独采用 |
| **6. Beam Search（束搜索）** | 需手工剪枝检查，不保证全局最优 | 可近似 | 1–5 ms | 高 | 中 | 规模 ≤100 时完全没必要用近似搜索替代精确求解 |
| **7. 遗传算法（GA）** | **否**（依赖罚函数，可能产出非法违规组合） | 可近似 | 50–500 ms | **弱**（随机交叉变异） | 中高 | **明确拒绝**（`9A-3` 七档分级第 7 档已排除） |
| **8. 粒子群算法（PSO）** | **否**（面向连续空间，离散二进制映射易违约束） | 可近似 | 50–500 ms | **弱** | 中高 | **明确拒绝**（`9A-3` 已排除） |
| **9. Order-2 BOCS（离散贝叶斯组合优化）** | 属**离线交互参数 $M_{jk}$ 估计器**，不替代在线硬约束求解 | **专攻二阶交互学习**（Sourirajan EMNLP 2026） | 离线 | — | 中 | **二期/三期作 CP-SAT 离线交互权重 $M_{jk}$ 供给器** |

### 12.2 完整 12 维约束 CP-SAT 数学建模与整数化规范

#### 1. 决策变量
- 策略选择布尔变量：$z_j \in \{0, 1\}, \; \forall j \in \{1, \dots, M\}$（$z_j = 1$ 表示选中策略 $j$；全部 $z_j = 0$ 等价于执行 `NO_OP`）；
- 二阶交互辅助布尔变量：$y_{jk} \in \{0, 1\}, \; \forall (j, k) \in \mathcal{I}$（覆盖协同对与软冲突对）；
- 整数缩放因子：$S = 10{,}000$（将保留 4 位小数的浮点净效用与比例统一放大为精确 64 位整型，最大舍入误差 $\le 5 \times 10^{-5}$，远小于策略排序粒度且杜绝浮点误差导致的非确定性）。

#### 2. 目标函数（最大化风险调整净效用 + 二阶交互收益）
$$\max_{\mathbf{z}, \mathbf{y}} \sum_{j=1}^{M} \left\lfloor S \cdot U_j^{\text{cold}} + 0.5 \right\rfloor z_j \;+\; \sum_{(j,k) \in \mathcal{I}} \left\lfloor S \cdot M_{jk} + 0.5 \right\rfloor y_{jk}$$
（二期模型上线后，$U_j^{\text{cold}}$ 平滑替换为经独立验证折校准的 $\hat{\tau}_j - \lambda \hat{\sigma}_j - c_j$）。

#### 3. 全部 12 项硬约束与软约束形式化表达
1. **策略硬互斥约束**：$\forall (a, b) \in E_{\text{hard}}, \quad z_a + z_b \le 1$；
2. **策略前置依赖约束**：$\forall (a \prec_{\text{req}} b) \in E_{\text{req}}$，若 $a$ 可行则 `AddImplication(z_b, z_a)`（即 $z_b \le z_a$）；若 $a$ 不可行则强制 $z_b = 0$；
3. **最大策略数量约束**：$\sum_{j=1}^M z_j \le K_{\max}$（默认 $K_{\max} = 3$）；
4. **最大修改字数约束**：$\sum_{j=1}^M \Delta L_j^{\max} \cdot z_j \le L_{\text{add,max}}$（防止单次增补导致文章过度膨胀，常规默认 $\min(1200, 0.35 L_{\text{orig}})$ 字）；
5. **最大修改比例约束**：$\sum_{j=1}^M \lfloor S \cdot r_j^{\max} \rfloor z_j \le \lfloor S \cdot R_{\text{edit,max}} \rfloor$（高流量老文 $R_{\text{edit,max}} = 0.10$，常规稿 $0.20$，无流量新稿可设 $0.40$）；
6. **总调用成本预算约束**：$\sum_{j=1}^M \lfloor 10000 \cdot \text{api\_cost}_j^{\text{est}} \rfloor z_j \le \lfloor 10000 \cdot B_{\text{cost}} \rfloor$（单篇 API 预估费用上限，单位：元）；
7. **事实完整性硬约束**：若策略 $j$ 需新事实（`requires_new_facts = true`）且有效 `authorized_fact_ids` 为空，或风险概率 $p_{\text{risk},j} > r_{\max}$（默认 $0.15$），则在建图前置阶段直接固定 $z_j = 0$；
8. **受保护段落硬约束**：若策略 $j$ 全部目标块均落入 `immutable_block_ids`（无任何可编辑非冻结目标块），强制 $z_j = 0$；
9. **同块独占冲突约束**：若两策略均要求独占覆写同一 `block_id`（如互斥改写同一导语块），强制 $z_a + z_b \le 1$；
10. **二阶协同与负向交互约束（软约束线性化）**：$\forall (j, k) \in \mathcal{I}$，施加 `AddMultiplicationEquality(y_jk, [z_j, z_k])`；协同对 $M_{jk} > 0$、负向软冲突对 $M_{jk} < 0$；
11. **`NO_OP` 零收益下界裁决**：由于 $\mathbf{z} = \mathbf{0}$ 恒为可行解（目标值 $= 0$），CP-SAT 必然只在存在严格正净效用组合时选非空子集；若最优目标值 $\le 0$ 或求解器未找到严格正可行解，确定性输出 `NO_OP`；
12. **确定性拓扑执行顺序**：对求解输出子集 $S^* = \{j : z_j^* = 1\}$，在 $G_{\text{prec}}[S^*]$ 上以 `(precedence_rank, strategy_id)` 为键执行 Kahn 拓扑排序输出唯一执行序列 $\boldsymbol{\pi}^*$。

#### 4. 异常处理与 100% 确定性复现协议
- **不可行问题处理**：因 $\mathbf{z} = \mathbf{0}$ 恒满足全部预算与图约束，模型在数学上**永不出现 `INFEASIBLE`**（除非调用方误传负预算，入口前置断言拦回 `ERR_SCHEMA_INVALID`）；
- **求解超时处理**：设置 `max_time_in_seconds = 0.20`；若返回 `UNKNOWN`（极端情况），立即降级至安全兜底：选取无前置依赖且单策略 $U_j^{\text{cold}} > 0$ 且满足全部预算的 Top-1 策略，若无则回退 `NO_OP` 并记录告警日志；
- **100% 确定性复现规范（修复 9B-3 缺口）**：(1) 所有候选策略与边在传入 CP-SAT 前严格按 `strategy_id` 字典序排序（杜绝 Python `set` 迭代顺序漂移）；(2) 强制设置 `solver.parameters.num_search_workers = 1` 与 `solver.parameters.random_seed = 42`（单线程关闭并行 portfolio 竞态，官方 OR-Tools 文档明确推荐该配置保障跨机器可复现`【官方技术文档】`）。

### 12.3 可运行 OR-Tools CP-SAT 工程参考代码

```python
from __future__ import annotations
from dataclasses import dataclass
from heapq import heappush, heappop
from ortools.sat.python import cp_model

SCALE = 10_000

@dataclass(frozen=True)
class CandidateSpec:
    strategy_id: str
    utility_score: float       # 启发式冷启动净效用（非真实因果增量）
    max_edit_ratio: float
    max_added_chars: int
    est_api_cost_cny: float
    precedence_rank: int
    exclusive_block_ids: tuple[str, ...] = ()

def solve_strategy_combination(
    candidates: list[CandidateSpec],
    hard_mutex: list[tuple[str, str]],
    prior_edges: list[tuple[str, str]],          # (a, b): 选 b 必须选 a
    interactions: dict[tuple[str, str], float],  # (j, k) -> M_jk (协同>0 / 软冲突<0)
    max_steps: int = 3,
    max_edit_ratio: float = 0.20,
    max_added_chars: int = 800,
    max_cost_cny: float = 0.15,
    timeout_sec: float = 0.20,
) -> tuple[list[str], str, int]:
    # 1. 规范化排序确保建图顺序 100% 确定
    ordered = sorted(candidates, key=lambda c: c.strategy_id)
    by_id = {c.strategy_id: c for c in ordered}
    if not ordered:
        return [], "NO_OP_EMPTY", 0

    model = cp_model.CpModel()
    z = {c.strategy_id: model.NewBoolVar(f"z_{c.strategy_id}") for c in ordered}

    # 2. 硬互斥与同块独占约束
    for a, b in sorted(hard_mutex):
        if a in z and b in z:
            model.Add(z[a] + z[b] <= 1)
    for i, c1 in enumerate(ordered):
        for c2 in ordered[i + 1:]:
            if set(c1.exclusive_block_ids) & set(c2.exclusive_block_ids):
                model.Add(z[c1.strategy_id] + z[c2.strategy_id] <= 1)

    # 3. 强前置蕴含约束
    for a, b in sorted(prior_edges):
        if b in z:
            if a in z:
                model.AddImplication(z[b], z[a])
            else:
                model.Add(z[b] == 0)

    # 4. 四维预算硬约束（步数 / 改幅 / 增字数 / API 费用）
    model.Add(sum(z.values()) <= max_steps)
    model.Add(sum(int(round(c.max_edit_ratio * SCALE)) * z[c.strategy_id] for c in ordered)
              <= int(round(max_edit_ratio * SCALE)))
    model.Add(sum(c.max_added_chars * z[c.strategy_id] for c in ordered) <= max_added_chars)
    model.Add(sum(int(round(c.est_api_cost_cny * SCALE)) * z[c.strategy_id] for c in ordered)
              <= int(round(max_cost_cny * SCALE)))

    # 5. 目标函数 + 二阶交互线性化
    obj_terms = [int(round(c.utility_score * SCALE)) * z[c.strategy_id] for c in ordered]
    for (j, k), m_jk in sorted(interactions.items()):
        if j in z and k in z and m_jk != 0.0:
            y_jk = model.NewBoolVar(f"y_{j}_{k}")
            model.AddMultiplicationEquality(y_jk, [z[j], z[k]])
            obj_terms.append(int(round(m_jk * SCALE)) * y_jk)
    model.Maximize(sum(obj_terms))

    # 6. 单线程确定性求解
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = timeout_sec
    solver.parameters.num_search_workers = 1
    solver.parameters.random_seed = 42
    status = solver.Solve(model)

    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE) or solver.ObjectiveValue() <= 0:
        return [], "NO_OP_NON_POSITIVE", 0

    selected_ids = {c.strategy_id for c in ordered if solver.Value(z[c.strategy_id]) == 1}
    # 7. Kahn 优先队列拓扑排序（按 precedence_rank, strategy_id 保证唯一序）
    indeg = {sid: 0 for sid in selected_ids}
    adj: dict[str, list[str]] = {sid: [] for sid in selected_ids}
    for a, b in prior_edges:
        if a in selected_ids and b in selected_ids:
            adj[a].append(b)
            indeg[b] += 1
    heap: list[tuple[int, str]] = []
    for sid, d in indeg.items():
        if d == 0:
            heappush(heap, (by_id[sid].precedence_rank, sid))
    topo: list[str] = []
    while heap:
        _, u = heappop(heap)
        topo.append(u)
        for v in adj[u]:
            indeg[v] -= 1
            if indeg[v] == 0:
                heappush(heap, (by_id[v].precedence_rank, v))
    return topo, solver.StatusName(status), int(round(solver.ObjectiveValue()))
```

### 12.4 六候选策略完整数值演示算例（`【演示数据】`）

> **强制声明**：以下全部评分与成本数值均为 **`【演示数据】`**，仅演示 12 维约束下 CP-SAT 的精确组合裁决过程，**绝不代表真实平台引用率提升**。

- **预算设定**：$K_{\max} = 3$ 步、总改幅上限 $R_{\text{edit,max}} = 0.25$、总新增字数上限 $L_{\text{add,max}} = 700$ 字、总 API 成本上限 $B_{\text{cost}} = 0.10$ 元。
- **6 条可行候选策略输入表（已通过谓词与事实门控）**：

| 策略ID | 名称 | 启发式净效用 $U_j^{\text{cold}}$（整数化×10000） | 最大改幅 $r_j$ | 最大增字数 | 预估成本(元) | `precedence_rank` | 关系约束 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `STR_CORE_0009` | 实体名称明确化 | `+0.1600` (`1600`) | `0.05` | `80` | `0.010` | `10` | 无前置 |
| `STR_CORE_0013` | 缺失一手事实补充 | `+0.2100` (`2100`) | `0.12` | `300` | `0.025` | `18` | `STR_0004`、`STR_0012` 的硬前置 |
| `STR_CORE_0004` | 横向参数对比表 | `+0.2400` (`2400`) | `0.10` | `260` | `0.025` | `30` | 硬前置 `STR_0013`；与 `STR_0013` 协同 $M_{13,04}=+0.0400$ (`+400`) |
| `STR_CORE_0001` | 结论前置 | `+0.1900` (`1900`) | `0.08` | `120` | `0.015` | `50` | 与 `STR_0002` 同占首段软冲突 $M_{01,02}=-0.0600$ (`-600`) 且同块互斥 |
| `STR_CORE_0002` | 结构化摘要框 | `+0.1500` (`1500`) | `0.09` | `220` | `0.020` | `55` | 与 `STR_0001` 首段独占互斥 |
| `STR_CORE_0012` | Fan-Out 子问小节 | `+0.2200` (`2200`) | `0.15` | `380` | `0.030` | `40` | 硬前置 `STR_0013` |

- **求解过程与关键组合比对**：
  1. 贪心误区对比：单纯按 $U_j^{\text{cold}}$ 降序选前三 `{0004, 0012, 0013}` → 总改幅 `0.10+0.15+0.12 = 0.37 > 0.25` 且总增字数 `940 > 700` → **严重违预算非法！**
  2. 合法竞争组合 A：`{STR_CORE_0013, STR_CORE_0004}` → 步数 2 ≤ 3、改幅 `0.22 <= 0.25`、增字数 `560 <= 700`、成本 `0.050 <= 0.10`；总分 = `2100 + 2400 + 400(协同) = 4900` (`+0.4900`)。
  3. 合法竞争组合 B：`{STR_CORE_0009, STR_CORE_0001, STR_CORE_0013}` → 步数 3 ≤ 3、改幅 `0.05+0.08+0.12 = 0.25 <= 0.25`、增字数 `500 <= 700`、成本 `0.050 <= 0.10`；总分 = `1600 + 1900 + 2100 = 5600` (`+0.5600`)。
  4. 合法竞争组合 C：`{STR_CORE_0009, STR_CORE_0013, STR_CORE_0004}` → 改幅 `0.05+0.12+0.10 = 0.27 > 0.25` → **超改幅 0.02 被淘汰！**
  5. 合法竞争组合 D：`{STR_CORE_0001, STR_CORE_0013, STR_CORE_0004}` → 改幅 `0.30 > 0.25` → **超改幅被淘汰！**
  6. 合法竞争组合 E：`{STR_CORE_0001, STR_CORE_0009}` → 总分 `3500`（次优）。
- **CP-SAT 最终精确最优裁决**：
  - **选中集合**：`["STR_CORE_0009", "STR_CORE_0013", "STR_CORE_0001"]`（总净分 `+0.5600`，`OPTIMAL`，总改幅 `0.25`，增字 `500`，成本 `0.050` 元）；
  - **拓扑执行顺序**：`STR_CORE_0009 (rank 10) → STR_CORE_0013 (rank 18) → STR_CORE_0001 (rank 50)`（先规范实体全称，再注入一手事实，最后将含新事实的结论前置到首段）；
  - **未选中策略与精确审计原因**（写入 `generation_runs.unselected_strategies`）：
    - `STR_CORE_0004`：与 `{0009, 0013}` 叠加后改幅 `0.27` 超 `0.25` 上限，单独搭配 `{0013}` 总分 `4900 < 5600`；
    - `STR_CORE_0012`：改幅 `0.15` + 前置 `0013` (`0.12`) 已达 `0.27 > 0.25`，在当前预算下不可行；
    - `STR_CORE_0002`：与更高分的 `STR_CORE_0001` 首段独占互斥，且自身得分 `1500 < 1900`。

---

## 第十三章 NO_OP 与风险处置

### 13.1 冻结十三类处置动作全量定义与优先级决策表

严格提取并沿用 `02_通用GEO执行落地总手册`（第二部 `03_GEO第一版MVP产品需求说明书` L3153）冻结的 **13 类完整处置动作枚举**`【项目冻结基线】`，按风险拦截优先于内容改造的原则确立严格优先级（`P1` 最高拦截优先级至 `P13`）：

| 优先级 | 冻结动作枚举（`action_mode`） | 中文名称 | 精确触发条件（结合特征与门控） | 正文是否调用 LLM | 后续标准处置流程 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **P1** | `HOLD_PUBLISH` | **暂缓发布** | ① 存在多权威来源矛盾未人工裁决（`claim_status == 'DISPUTED'`）；② 关键事实全部已过期且无替代 `ACTIVE` 事实（`F_FCT_C02 == 0`）；③ 触发严重合规红线或核心引用撤权 | **否** | 挂起任务，生成《冲突/过期事实人工裁决单》，待事实库更新确权后重跑决策 |
| **P2** | `REJECT_UNRECOVERABLE` | **不建议修改 / 不可恢复拦截** | ① 输入文档结构严重损坏无法可靠解析出有效文本块（`ir_parse_confidence < 0.4` 或乱码/空文档）；② `F_RSK_C03 >= 0.95`（几乎全文物理冻结，无任何合法可编辑槽位）；③ 目标平台与目标问题双双缺失且无法推断基本业务上下文 | **否** | 返回 `ERR_UNRECOVERABLE_INPUT` 与诊断原因报告，指导客户重新上传规范原稿或补齐配置 |
| **P3** | `AX_FIX_ONLY` | **仅修技术可读性** | `F_AX_01 == 0`（HTTP 非 200 / `robots` 拦截 / SPA JS 空壳 `F_AX_C02 > 0.30`），且正文无严重事实冲突 | **否** | 输出 `STR_CORE_0016` 《AX 技术整改工单》，待研发侧修复并复测 `F_AX_01 == 1` 后再评估正文 |
| **P4** | `REQUEST_MISSING_FACTS` | **要求用户补料（信息不足熔断）** | 存在高优先级事实/参数/子问缺口（如 `F_FCT_C01 > 0.40` 或对比意图 `F_ART_11 == 0` 或 `F_QRY_02 < 0.45`），且能修复该缺口的候选策略均因 `FactRepository` 无 A/B 级有效 `fact_id` 被置不可行，且无其他高价值无事实微创策略 | **否** | 输出结构化《缺失独家事实补采清单》（含所需 `required_fact_types` 与推荐证明材料），走 WP06 `POST /facts/quick-add` 补录后重触发 |
| **P5** | `NO_OP` | **保持原文不修改** | ① 高表现稳态保护（`F_HIST_C01 == 2` 且 `F_HIST_C02 >= 0.60` 且 `F_FCT_C03 == 0`）；② 文章已足够健康（无高严重度缺陷）；③ CP-SAT 求解所有合法组合净效用 `<= 0`（修改成本与风险大于预期收益）；④ 所有候选策略违反约束且非缺事实熔断 | **否** | 零字节修改放行，记录 `generation_runs(decision_action='NO_OP')`，维持常规哨兵监测 |
| **P6** | `RETARGET_TOPIC` | **重选主题** | `F_ART_01 < 0.25` 且 `F_QRY_01 < 0.20`（原文主题与目标业务查询簇严重风马牛不相及，强行微创等同硬塞无关内容） | **否** | 输出《主题错位诊断报告》，建议客户为该问题簇另起新文或更换文章绑定目标问题簇 |
| **P7** | `SPLIT_ARTICLES` | **拆分多篇** | 超长综合大杂烩文章（`char_count > 6000` 且主题集中度 `F_SEM_C05 < 0.45` 或覆盖 ≥ 4 个互斥意图子主题），强行单篇优化会互相稀释召回 | **建议人工确认后派生** | 输出《多篇拆分大纲建议》，按子问题簇拆分为多篇独立聚焦文章并挂同一 `root_family_id` |
| **P8** | `CHANGE_FORMAT` | **改变表达形式** | 表达形态与核心意图根本错位（如纯散文游记体承接“软件规格选型对比” `F_SEM_C06 < 0.35` 且无高流量资产 `F_HIST_C01 == 0`） | **受控重构（需审批）** | 推荐重构为参数对比页/FAQ 手册/操作指南体裁，由人工审批后进入生成 |
| **P9** | `FULL_RESTRUCTURE` | **无流量烂稿闭卷重构** | 仅限 `F_HIST_C01 == 0`（零历史自然流量新稿或彻底废弃碎片烂稿）且结构缺陷 ≥ 4 项、且租户具备充分 A/B 级闭卷事实支撑 | **是（闭卷受控）** | 在锁死全部 `authorized_fact_ids` 与 `immutable_block_ids` 前提下放宽 `max_edit_ratio <= 0.45` 执行闭卷重构（高流量老文**绝对禁止**） |
| **P10** | `INJECT_FACTS` | **补充真实事实** | CP-SAT 选中策略以事实注入/冲突消解为主导（含 `STR_CORE_0013` 或 `STR_CORE_0017` 且不含重度结构重组） | **是（槽位受控）** | 下发 `OptimizationPlan`（锁定 `authorized_fact_ids`），执行事实微创 + 跨段级联扫描 + 双硬门控 |
| **P11** | `ADJUST_ORG` | **调整信息组织** | CP-SAT 选中策略以结构重排为主（如 `STR_CORE_0001/0002/0004/0011/0014`）且改动幅度在 `0.10–0.25` 区间 | **是（槽位受控）** | 下发 `OptimizationPlan` 执行结构块调整，严守冻结块 0 字节变动与双硬门控 |
| **P12** | `MICRO_EDIT` | **局部微创** | CP-SAT 选中低改幅精细化组合（如 `STR_CORE_0006/0007/0008/0009/0010/0015`，总改幅 `<= 0.15`），第一版最常用安全模式 | **是（槽位受控）** | 下发最小块级补丁 `OptimizationPlan`，高保真低风险交付 |
| **P13** | `MERGE_AND_DERIVE` | **合并多源并派生多载体** | 客户显式请求针对同一主题簇基于同一事实白名单向多渠道（如官网 + 知乎 + 公众号）同步派生，或合并多份零散素材成稿 | **是（多载体分计划）** | 锁定同一 `root_family_id` 与 `authorized_fact_ids`，为每个载体独立生成适配语态的 `OptimizationPlan` |

### 13.2 十类核心风险与边界场景精确映射核对

| 编号 | 风险/边界场景 | 对应判定依据 | 触发动作 | 核心保护机制 |
| :--- | :--- | :--- | :--- | :--- |
| 1 | 文章当前表现已经很好 | `F_HIST_C01 == 2` & `F_HIST_C02 >= 0.60` & `F_FCT_C03 == 0` | `NO_OP` | 避免 85.2% 无效改动与高权老文损伤 |
| 2 | 来源事实不足 | 核心缺口策略因缺 A/B 级 `fact_id` 全部不可行 | `REQUEST_MISSING_FACTS` | 彻底杜绝 LLM 无米下锅编造幻觉（`E01`） |
| 3 | 数据已过期 | `F_FCT_C02 < 1.0`；若有 `ACTIVE` 新值走 `STR_17`，若无替代新值走暂缓 | `INJECT_FACTS`（有新值）/ `HOLD_PUBLISH`（无新值） | 防止过期数据污染品牌口碑或伪标年份（`E05`） |
| 4 | 目标平台不明确 | `PlatformContext` 为空或未指定 `surface_type` | `REJECT_UNRECOVERABLE`（缺必填契约）或降级通用安全模式（仅保合规底线，高不确定性惩罚） | 防止跨平台错误套用策略（如将英文或单一平台先验错用） |
| 5 | 多个来源互相矛盾 | 存在 `claim_status == 'DISPUTED'` | `HOLD_PUBLISH` | 严禁算法私自裁决权威矛盾，强制人工定夺 |
| 6 | 修改成本大于预期收益 | CP-SAT 最优目标值 $\le 0$ | `NO_OP` | 经济与风险双重理性退避 |
| 7 | 所有候选策略都违反约束 | 预算不足 / 冻结块覆盖目标槽位 / 高失败率拦截致 $\mathcal{C}_{\text{feas}} = \varnothing$ | `NO_OP`（若原因为缺事实则优先 `REQUEST_MISSING_FACTS`） | 100% 硬约束不妥协 |
| 8 | 文档结构无法可靠解析 | IR 解析置信度过低 / 乱码 / 空内容 | `REJECT_UNRECOVERABLE` | 防止在错误块边界上盲目替换破坏原文 |
| 9 | 文章含有不能被修改的核心事实 | 含认证号/合同价/法律条款 → 自动入 `immutable_block_ids` | 冻结块物理锁定；若占比 $\ge 95\%$ 转 `REJECT_UNRECOVERABLE`/`NO_OP` | 字节级 SHA-256 校验 1 字节零容忍 |
| 10 | 策略缺乏足够证据 | 仅 `E1` 先验且高不确定性 $\hat{\sigma}_j$ 致 $U_j^{\text{cold}} \le 0$ | 常规生产走 `NO_OP`；预注册实验池允许受控随机化探索（记录真实 $p_b$） | 严格隔离“确定性生产保守”与“实验池受控探索” |

---

## 第十四章 专业决策引擎完整流程

### 14.1 方案零 14 步决策流程逐项深度审计（11 维全覆盖）

严格承接 `9B-3` §5.1 冻结的 **14 步方案零决策流程**`【项目冻结基线】`，下表逐一对全部 14 步给出完整的 **11 项工程实施规格**（无任何省略或合并）：

| 步骤 | 1.输入 / 2.输出 | 3.处理逻辑 / 4.推荐算法 | 5.DB读取 / 6.DB写入 | 7.模块依赖 / 8.错误处理 | 9.日志记录 / 10.可复现要求 / 11.升级路径 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Step 1：输入完整性与权限校验** | **入**：HTTP/服务请求（`tenant_id`, `source_article_id`, `query_cluster_id`, `target_platforms`, `decided_at`）<br>**出**：校验通过的 `DecisionContext` | **逻辑**：注入 PG RLS `SET LOCAL app.current_tenant_id`，校验 16 契约 Pydantic Schema 与幂等键，锁定统一 UTC `decided_at`<br>**算法**：确定性 Schema 校验 | **读**：`source_articles`, `query_clusters`, `ai_platforms`<br>**写**：无 | **依赖**：`shared/contracts`, `api/auth`<br>**错误**：缺字段返 `ERR_SCHEMA_INVALID`；越权返 `ERR_TENANT_FORBIDDEN`；双缺转 `REJECT_UNRECOVERABLE` | **日志**：`trace_id`, `tenant_id`, `decided_at`<br>**复现**：固定 `decided_at` 传透全链路<br>**升级**：支持多平台批量上下文 |
| **Step 2：文档 IR 与冻结块锁定** | **入**：原稿原文/HTML 快照<br>**出**：`DocumentIR` + `immutable_block_ids` + `frozen_sha256` 映射 | **逻辑**：调用 WP08 解析器生成层次块树与 `table_payload`，运行四级冻结规则锁定认证号/合同/法规块并算 SHA-256<br>**算法**：`markdown-it-py` + `lxml` + 正则冻结规则 | **读**：`article_versions(v0)`, COS `raw_html_uri`<br>**写**：无（缓存快照供诊断复用） | **依赖**：`document_processing/ir.py`<br>**错误**：解析置信 <0.40 直接短路 `REJECT_UNRECOVERABLE` | **日志**：`block_count`, `frozen_block_ids`<br>**复现**：确定性解析版本与字节哈希<br>**升级**：接入 `Docling` PDF 解析端口 |
| **Step 3：AX 技术可读性前置短路** | **入**：`source_articles.ax_audit_jsonb` / 网页静态 HTML<br>**出**：`F_AX_01` 及短路判定 | **逻辑**：检查 HTTP 200、robots 许可与静态正文完整度；若 `F_AX_01 == 0` 且正文无未裁决冲突，直接短路生成 `STR_CORE_0016` 工单并输出 `AX_FIX_ONLY`<br>**算法**：确定性决策表 | **读**：`source_articles`<br>**写**：若短路则直跳 Step 14 写 `generation_runs` | **依赖**：`document_processing/ax_audit.py`<br>**错误**：离线纯文本上传自动置 `F_AX_01 = 1 (offline_upload)` | **日志**：`ax_score`, `short_circuit_flag`<br>**复现**：记录原始 `ax_audit_jsonb` 快照<br>**升级**：本地按需挂载 Playwright 渲染比对 |
| **Step 4：双时态闭卷事实检索** | **入**：`tenant_id`, 实体键集合, `decided_at`<br>**出**：有效 `ACTIVE` 事实集合、过期 `SUPERSEDED` 冲突清单、`DISPUTED` 告警 | **逻辑**：严格限定 `corpus_zone='fact'` 且 `valid_period @> decided_at`；若存在涉及本文核心数值的 `DISPUTED` 事实，立即短路 `HOLD_PUBLISH`<br>**算法**：PG 18 双时态范围查询 + 混合检索（BM25+RRF） | **读**：`factual_claims`, `client_materials`, `content_chunks`<br>**写**：无 | **依赖**：`knowledge/facts.py`, `knowledge/retriever.py`<br>**错误**：数据库不可用立即 Fail-Closed 拒单 `ERR_DB_UNAVAILABLE` | **日志**：`active_fact_count`, `conflict_count`, `disputed_count`<br>**复现**：锁定 `decided_at` 与 `claim_id` 列表<br>**升级**：WP06 真实 BGE-M3 验收后切真向量检索 |
| **Step 5：版本化 PIT 特征提取** | **入**：`DocumentIR`, `QueryContext`, `PlatformContext`, 有效事实, `decided_at`<br>**出**：`FeatureVector`（20 冻结项 + 插件项）+ `computation_mode` | **逻辑**：按 `feature_manifest_v1.json` 提取全量特征，绑定 `direction_sign`（`fail_rate` 正向化取负），强制断言无 `available_at > decided_at` 字段<br>**算法**：规则/正则/`jieba`/BM25 +（可用时）本地重排 | **读**：`feature_registry`, `feature_values` (PIT)<br>**写**：`article_diagnoses`, `feature_values` | **依赖**：`features/manifest.py`, `features/extractors/*`<br>**错误**：发现未来时间戳抛 `ERR_PIT_VIOLATION`；GPU 不可用按策略降级 `cpu_fallback` 并显式标明 | **日志**：`manifest_version`, `computation_mode`, 耗时 ms<br>**复现**：不可变特征快照 JSONB 落库<br>**升级**：通过 `FeatureExtractorPlugin` 挂载 `manifest_v2` |
| **Step 6：高表现/稳态与极端结构初筛** | **入**：`FeatureVector`, 问题诊断集合 $\mathcal{D}$<br>**出**：保护模式标记（`HIGH_VALUE_PROTECTION`）或极端动作分流 | **逻辑**：检查主题错位（`RETARGET_TOPIC`）、超长散焦（`SPLIT_ARTICLES`）、高自然流量+高引用稳态（收紧预算 `0.10`、翻倍 $\lambda_{\text{unc}}$ 或直入 `NO_OP` 候选）<br>**算法**：确定性优先级决策表（第十三章 P1–P8） | **读**：历史流量/引用 PIT 视图<br>**写**：无 | **依赖**：`decision/gating.py`, `configs/decision_table.yaml`<br>**错误**：配置缺失拒绝启动 | **日志**：`protection_mode`, `detected_defects`<br>**复现**：配置哈希 `decision_table_sha256` 落库<br>**升级**：阈值由首轮 30 篇盲测与真实实验标定 |
| **Step 7：策略库活跃池与关系图召回** | **入**：行业/平台上下文、`decided_at`<br>**出**：活跃策略定义池 $\mathcal{S}_t$ + 互斥/前置/交互图边集 | **逻辑**：仅召回 `lifecycle_status ∈ {'S7_CONDITIONAL_CANARY', 'S8_PRODUCTION'}`（首轮试点允许显式传入实验模式召回 `S6_LIVE_RCT_L3` 锁定版本）及 `STR_CORE_0018 (NO_OP)`<br>**算法**：索引查询 + 图加载 | **读**：`geo_strategies`, `strategy_graph_edges`, PIT 证据视图<br>**写**：无 | **依赖**：`strategies/loader.py`, `strategy_repo.py`<br>**错误**：活跃池为空安全退回 `NO_OP` | **日志**：`active_strategy_versions[]`<br>**复现**：记录每条策略 `(strategy_id, version_num)`<br>**升级**：支持按 `(platform, surface)` 自动过滤缩域策略 |
| **Step 8：GEO-DSL 确定性谓词求值** | **入**：$\mathcal{S}_t$, `FeatureVector`<br>**出**：谓词可行子集 + 淘汰策略原因码 | **逻辑**：对每条策略递归求值 `conditions.applicable_all` 与 `exclusion_any`（支持 `AND/OR/NOT`），过滤不适用或命中红线的策略<br>**算法**：无副作用 JSON AST 递归求值器（禁用 `eval`） | **读**：无（纯内存）<br>**写**：无 | **依赖**：`strategies/validator.py`（共享 AST 引擎）<br>**错误**：谓词引用缺失特征按安全保守原则判 `false` 并记 `MISSING_FEATURE` | **日志**：每条策略 `predicate_pass` 与失败条件<br>**复现**：100% 确定性纯函数<br>**升级**：扩展 `BETWEEN` 等 `v1.1` 操作符 |
| **Step 9：事实前提硬门控与补料熔断** | **入**：谓词可行策略、Step 4 有效事实集合<br>**出**：最终可行策略集 $\mathcal{C}_{\text{feas}}$ + 缺失事实清单 `missing_fact_requests` | **逻辑**：逐条核验 `fact_requirements`（类型 + `min_source_tier`）；不满足者标 `is_feasible = false` 并累加缺口类型；若核心缺陷对应策略均缺事实且无其他高价值可行项，短路触发 `REQUEST_MISSING_FACTS`<br>**算法**：确定性集合覆盖校验 | **读**：无（复用 Step 4 事实）<br>**写**：若熔断直跳 Step 14 写 `generation_runs` | **依赖**：`decision/gating.py`<br>**错误**：严禁放宽 `min_source_tier` 放行 D 级传言 | **日志**：`missing_fact_types`, `authorized_fact_ids_per_strategy`<br>**复现**：记录确切 `fact_id` 白名单<br>**升级**：自动推荐客户历史相似资料模板 |
| **Step 10：负知识墓碑拦截与 CBR 案例召回** | **入**：$\mathcal{C}_{\text{feas}}$, 行业/平台上下文, `decided_at`<br>**出**：剔除墓碑风险后的候选集 + Top-3 历史相似案例 | **逻辑**：扫描 `failure_cases` 中 `is_negative_tombstone = TRUE` 且匹配同 `(industry, platform, surface)` 的禁用边界拦截对应策略；召回相似案例供参考（冷启动为空时自动降级纯先验）<br>**算法**：SQL 墓碑匹配 + 向量/规则近邻 | **读**：`failure_cases`, `case_library` (PIT `created_at <= decided_at`)<br>**写**：无 | **依赖**：`knowledge/retriever.py`<br>**错误**：案例库为空正常返回 `[]`，不报错 | **日志**：`tombstone_blocked_ids`, `cbr_case_ids`<br>**复现**：PIT 截断 `created_at <= decided_at`<br>**升级**：随实验积累自然增强 `sim_case_lift` |
| **Step 11：冷启动启发式排序打分（`RankerPort`）** | **入**：$\mathcal{C}_{\text{feas}}$, `FeatureVector`, PIT 证据, CBR 案例<br>**出**：每条策略的 `(raw_rank_score, calibrated_uplift=None, uncertainty_std, risk_prob, explanation_payload)` | **逻辑**：调用 `RankerPort.score()`——方案零执行第 11.3 节 10 因素冷启动净效用公式 $U_j^{\text{cold}}$，显式标注 `score_type = "heuristic_cold_start_non_causal"`<br>**算法**：线性加权 + 经验贝叶斯先验/后验 | **读**：无（复用 PIT 证据）<br>**写**：无 | **依赖**：`decision/ranker_port.py`, `decision/scheme_zero.py`<br>**错误**：出现 `NaN/Inf` 立即拦断并降级 `NO_OP` | **日志**：完整 10 因子分解账本<br>**复现**：纯确定性浮点运算<br>**升级**：热插拔替换为方案一（LightGBM+校准器）或方案三+ |
| **Step 12：受控探索决策机制标记** | **入**：排序结果、实验池配置（`is_experiment_pool`, `experiment_id`）<br>**出**：`decision_mechanism` + `exploration_prob`（以及实验臂分配） | **逻辑**：常规生产请求强制 `decision_mechanism = 'deterministic_rule'`, `exploration_prob = NULL`；仅预注册实验池使用确定性哈希种子 `hash(experiment_id, root_family_id)` 执行随机化，写 `randomized_exploration` 与精确 $p_b \in (0, 1]$<br>**算法**：分层整群伪随机哈希分配 | **读**：`controlled_experiments`<br>**写**：无 | **依赖**：`experiments/assignment.py`（或轻封装）<br>**错误**：若 `randomized_exploration` 但 $p_b$ 为空/越界，触发硬断言（与 DB CHECK 双重保险） | **日志**：`decision_mechanism`, `exploration_prob`, `experiment_id`<br>**复现**：按 `(experiment_id, root_family_id)` 确定性复现分组<br>**升级**：二期接入 LinUCB / CBwK 受控探索 |
| **Step 13：OR-Tools CP-SAT 组合与偏序求解** | **入**：排序候选、冲突/前置/交互图、四维预算、冻结块掩码<br>**出**：最优有序策略序列 $\boldsymbol{\pi}^*$、最终 `action_mode`、未选策略原因 | **逻辑**：运行第 12.3 节单线程确定性 CP-SAT 模型（`num_search_workers=1`, `SCALE=10000`），输出最优子集并按 Kahn 优先队列输出唯一拓扑序；目标值 $\le 0$ 裁决 `NO_OP`<br>**算法**：OR-Tools CP-SAT + Kahn 拓扑排序 | **读**：无<br>**写**：无 | **依赖**：`decision/solver_cpsat.py`<br>**错误**：超时 200ms 降级安全单步 Top-1 或 `NO_OP` 并记录告警 | **日志**：`solver_status`, `objective_int`, `solve_ms`, `selected_ids`, `unselected_reasons`<br>**复现**：固定变量排序 + 单线程 + 固定 seed<br>**升级**：二期注入 Order-2 BOCS 实测 $M_{jk}$ 与 OofA 偏序 |
| **Step 14：组装 `OptimizationPlan` 与不可变落盘** | **入**：$\boldsymbol{\pi}^*$, `action_mode`, `DocumentIR`, `immutable_block_ids`, `authorized_fact_ids`<br>**出**：`DecisionResult` + `OptimizationPlan`（若非 `NO_OP`/拦截） | **逻辑**：为每步绑定精确 `target_block_ids` 与槽位指令模板，合并共享事实白名单与总改幅红线，在单一 ACID 事务中不可变写入 `generation_runs` 与 `audit_logs`<br>**算法**：确定性模板组装 | **读**：无<br>**写**：`generation_runs`, `audit_logs`（单事务） | **依赖**：`infrastructure/db/repos/run_repo.py`<br>**错误**：写库失败整事务回滚，严禁未落盘即触发 WP12 LLM 生成 | **日志**：`run_id`, `plan_id`, `trace_id`<br>**复现**：全量候选/特征/版本/策略快照持久化<br>**升级**：通过 Outbox 模式推送异步分析与训练编译 |

---

### 14.2 七大核心架构与流程 Mermaid 图集（含文字解析）

#### 图 14-1：WP08–WP10 决策系统完整架构图
```mermaid
flowchart TB
    subgraph ClientInput["输入层 (优化前可知 t <= decided_at)"]
        ART["ArticleSnapshot 原稿与HTML"]
        QRY["QueryContext 主问与Fan-Out"]
        PLT["PlatformContext 平台与访问端"]
        FACTS["PG18 双时态事实库 (corpus_zone=fact)"]
    end

    subgraph WP08["WP08 文章解析与特征提取"]
        IR["Document IR 解析器与字节冻结块"]
        AX["AX 技术可读性体检"]
        FEAT["PIT 特征提取引擎 (manifest_v1 + 插件)"]
        IR --> FEAT
        AX --> FEAT
    end

    subgraph WP09["WP09 GEO-DSL 与策略库"]
        DSL["GEO-DSL 校验器与18种子策略"]
        GRAPH["策略冲突/前置/交互图 (strategy_graph_edges)"]
        LIFE["S0-S13 生命周期守卫与PIT证据视图"]
    end

    subgraph WP10["WP10 方案零自主决策引擎"]
        GATE["13类动作硬门控与补料熔断"]
        PRED["DSL 谓词求值与墓碑拦截"]
        RANK["RankerPort 接口 (首版: 方案零冷启动排序)"]
        CPSAT["OR-Tools CP-SAT 单线程确定性求解器"]
        TOPO["Kahn 拓扑排序与 OptimizationPlan 组装"]
        GATE --> PRED --> RANK --> CPSAT --> TOPO
    end

    subgraph Persist["不可变审计与下游交付"]
        DB["PG18 generation_runs & article_diagnoses"]
        WP11["WP11 结构化优化计划接口"]
    end

    ART --> IR
    ART --> AX
    QRY --> FEAT
    PLT --> FEAT
    FACTS --> GATE
    FEAT --> GATE
    DSL --> PRED
    LIFE --> PRED
    LIFE --> RANK
    GRAPH --> CPSAT
    TOPO --> DB
    TOPO --> WP11
```
**图 14-1 解析**：清晰隔离 WP08（解析与 PIT 特征）、WP09（策略定义/证据/状态三元分离）与 WP10（门控/排序/CP-SAT 求解）三大模块，通过 `RankerPort` 与 `OptimizationPlan` 保持上下游零耦合，确保通用 LLM 永远不插手决策权。

#### 图 14-2：方案零 14 步决策完整流程图
```mermaid
flowchart TD
    S1["Step 1: 输入校验与锁定 decided_at"] --> S2["Step 2: Document IR 解析与冻结块SHA-256"]
    S2 -->|"解析损坏"| R_REJ["输出 REJECT_UNRECOVERABLE"]
    S2 -->|"解析正常"| S3["Step 3: AX 可读性体检"]
    S3 -->|"F_AX_01 == 0"| R_AX["短路输出 AX_FIX_ONLY (STR_16)"]
    S3 -->|"AX 正常"| S4["Step 4: 双时态闭卷事实检索 (PIT)"]
    S4 -->|"存在 DISPUTED 冲突"| R_HOLD["短路输出 HOLD_PUBLISH"]
    S4 -->|"无未裁决冲突"| S5["Step 5: 版本化 PIT 特征提取"]
    S5 --> S6["Step 6: 稳态保护与极端结构初筛"]
    S6 -->|"主题严重错位"| R_RET["输出 RETARGET_TOPIC"]
    S6 -->|"正常进入决策"| S7["Step 7: 召回 S7/S8 策略池与关系图"]
    S7 --> S8["Step 8: GEO-DSL AST 谓词求值"]
    S8 --> S9["Step 9: 事实前提硬门控"]
    S9 -->|"核心缺口全缺事实"| R_FACTS["熔断输出 REQUEST_MISSING_FACTS"]
    S9 -->|"存在可行策略"| S10["Step 10: 负知识墓碑拦截与 CBR 召回"]
    S10 --> S11["Step 11: RankerPort 冷启动10因素打分"]
    S11 --> S12["Step 12: 标记 decision_mechanism 与真实 p_b"]
    S12 --> S13["Step 13: CP-SAT 12约束求解与 Kahn 拓扑排序"]
    S13 -->|"最优目标 <= 0"| R_NOOP["退避输出 NO_OP"]
    S13 -->|"最优目标 > 0"| S14["Step 14: 组装 OptimizationPlan 并落盘"]
    R_REJ --> LOG["写入 generation_runs 审计账本"]
    R_AX --> LOG
    R_HOLD --> LOG
    R_RET --> LOG
    R_FACTS --> LOG
    R_NOOP --> LOG
    S14 --> LOG
```
**图 14-2 解析**：完整映射方案零 14 步与全部短路/熔断/退避分支，保证每一条退出路径都必经 `generation_runs` 不可变落盘，杜绝“静默丢弃决策”。

#### 图 14-3：核心数据流转图（Data Flow Diagram）
```mermaid
flowchart LR
    RAW["COS 原件快照 (HTML/MD)"] -->|"只读"| IR_OBJ["DocumentIR JSON"]
    FC["PG factual_claims (valid_period @> t0)"] -->|"PIT 截断"| FACT_WL["authorized_fact_ids 白名单"]
    FB["PG feedback_records (available_at <= t0)"] -->|"PIT 聚合"| EV12["12维 PIT 证据向量"]
    IR_OBJ --> FV["feature_values (带 scope_key)"]
    FV --> DIAG["article_diagnoses (缺陷清单)"]
    STR["PG geo_strategies + edges"] --> CAND["CandidateSpec 列表"]
    EV12 --> CAND
    DIAG --> CAND
    FACT_WL --> CAND
    CAND --> PLAN_OUT["OptimizationPlan JSON"]
    PLAN_OUT --> RUNS["PG generation_runs (含真实 p_b)"]
```
**图 14-3 解析**：所有上游数据流均带时间截断约束进入决策节点，最终汇聚为只读白名单驱动的 `OptimizationPlan` 与可审计账本 `generation_runs`。

#### 图 14-4：特征域—缺陷族—候选策略关系图
```mermaid
flowchart LR
    subgraph FeatGroups["五类特征来源"]
        F1["F_ART_* 原文静态 (16项)"]
        F2["F_QRY_* 查询对齐 (2项)"]
        F3["F_AX_* 可读性 (1+2项)"]
        F4["F_RSK/HIST 风险历史插件"]
        F5["F_EV_* 12维PIT证据"]
    end
    subgraph DefectGroups["六大缺陷族"]
        D1["AX 阻塞"]
        D2["事实冲突/过期"]
        D3["独家事实/出处缺口"]
        D4["检索/子问盲区"]
        D5["结构/可提取性缺陷"]
        D6["高稳态/高风险保护"]
    end
    subgraph StratGroups["18 种子策略分层"]
        ST1["STR_16 技术整改"]
        ST2["STR_17 冲突消解"]
        ST3["STR_13/08/06/07/14 事实证据层"]
        ST4["STR_09/12/03/15 实体检索层"]
        ST5["STR_01/02/04/05/10/11 结构层"]
        ST6["STR_18 NO_OP 保护基准"]
    end
    F3 --> D1 --> ST1
    F1 --> D2 --> ST2
    F1 --> D3 --> ST3
    F2 --> D4 --> ST4
    F1 --> D5 --> ST5
    F4 --> D6 --> ST6
    F5 -.->|"单调权重调节"| ST3
    F5 -.->|"单调权重调节"| ST4
    F5 -.->|"单调权重调节"| ST5
```
**图 14-4 解析**：展示静态特征触发缺陷定位、动态 PIT 证据只调节排序权重而不篡改客观缺陷事实的解耦结构。

#### 图 14-5：OR-Tools CP-SAT 冲突约束求解机制图
```mermaid
flowchart TB
    IN["可行策略排序输入 (按 strategy_id 规范排序)"] --> SCALE["整数化缩放 x10000 (消除浮点非确定性)"]
    SCALE --> MODEL["CpModel 建图"]
    C1["硬互斥: z_a + z_b <= 1 (含 NO_OP & 同块独占)"] --> MODEL
    C2["强前置蕴含: AddImplication(z_b, z_a)"] --> MODEL
    C3["四维预算: 步数<=3 / 改幅<=R / 增字<=L / 费用<=B"] --> MODEL
    C4["二阶交互: AddMultiplicationEquality(y_jk, z_j, z_k)"] --> MODEL
    MODEL --> SOLVE["CpSolver (num_search_workers=1, seed=42, timeout=200ms)"]
    SOLVE -->|"Obj > 0 & OPTIMAL/FEASIBLE"| KAHN["Kahn 优先队列拓扑排序 (rank, id)"]
    SOLVE -->|"Obj <= 0"| NOOP["裁决 NO_OP (z = 0)"]
    SOLVE -->|"UNKNOWN 超时"| FALL["降级安全兜底: 单选合法 Top-1 或 NO_OP"]
```
**图 14-5 解析**：展示单线程确定性 CP-SAT 如何在 200ms 硬超时内同时保障 12 类硬/软约束、NO_OP 零收益锚点与确定性拓扑输出。

#### 图 14-6：决策异常与失败分支安全兜底图（Fail-Closed）
```mermaid
flowchart TD
    ERR_CHK["决策流水线异常监测"] --> E1{"PG 18 或事实库不可用?"}
    E1 -->|"是"| ACT1["立即拒单 ERR_DB_UNAVAILABLE (严禁无事实盲写)"]
    E1 -->|"否"| E2{"PIT 断言检测到未来字段?"}
    E2 -->|"是"| ACT2["中止任务 ERR_PIT_VIOLATION 并写安全告警"]
    E2 -->|"否"| E3{"存在 DISPUTED 权威矛盾?"}
    E3 -->|"是"| ACT3["短路输出 HOLD_PUBLISH 转人工裁决"]
    E3 -->|"否"| E4{"文档解析损坏或冻结>=95%?"}
    E4 -->|"是"| ACT4["输出 REJECT_UNRECOVERABLE 附修复指引"]
    E4 -->|"否"| E5{"本地 GPU 重排/Embedding 不可用?"}
    E5 -->|"是"| ACT5["降级 cpu_fallback(BM25) 并显式打标 computation_mode"]
    E5 -->|"否"| E6{"CP-SAT 超时或全部方案净值<=0?"}
    E6 -->|"是"| ACT6["安全退避 NO_OP 零改动落盘"]
```
**图 14-6 解析**：贯彻 Fail-Closed 工程铁律——任何数据底座故障、时间穿越或未裁决矛盾宁可停机/退避，也绝不放行失控改写。

#### 图 14-7：WP10 专业决策引擎与 WP11 结构化优化计划接口契约图
```mermaid
sequenceDiagram
    participant WP10 as WP10 决策引擎 (Scheme0)
    participant DB as PG18 generation_runs
    participant WP11 as WP11 OptimizationPlan 组装器
    participant WP12 as WP12 受控 LLM 执行器
    participant WP13 as WP13 双硬门控核验

    WP10->>WP10: 输出 DecisionResult (action_mode, ordered_steps, p_b)
    WP10->>DB: 写入决策轨迹与候选淘汰原因
    alt action_mode 为 NO_OP / HOLD / REJECT / REQUEST_FACTS / AX_FIX_ONLY
        WP10-->>WP11: 仅返回诊断/补料/AX工单 (跳过生成)
    else action_mode 为 MICRO_EDIT / ADJUST_ORG / INJECT_FACTS / FULL_RESTRUCTURE
        WP10->>WP11: 传递 ordered_steps + DocumentIR + immutable_block_ids + authorized_fact_ids
        WP11->>WP11: 绑定每步 target_block_ids / 合并同块指令 / 锁死 max_edit_ratio
        WP11->>WP12: 下发不可变 OptimizationPlan JSON (契约 10)
        WP12->>WP13: 返回块级 edits[] + cited_fact_ids (契约 11)
        WP13->>WP13: 校验冻结块SHA-256 + 闭卷原子事实 + 跨段级联 + 本地重排
    end
```
**图 14-7 解析**：明确划定 WP10 到 WP11/WP12/WP13 的契约边界：`OptimizationPlan` 是决策与生成的唯一物理接口，非修改类动作在 WP10 出口直接终结，零浪费外部 LLM API 费用。

---

## 第三卷章节完成自检清单

| 检查项 | 第 10 章 | 第 11 章 | 第 12 章 | 第 13 章 | 第 14 章 | 核查结论 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 覆盖任务书全部要求 | 9 问逐答 + 20 特征/插件 × 18 策略全映射表 | 10 算法对比 + 4 口径严格分离 + 10 因素完整公式/初始化/敏感性 | 9 算法实战对比 + 12 维约束建模 + 单线程确定性代码 + 6 策略完整数值算例 | 完整 13 冻结动作枚举 + 10 风险场景决策表与优先级 | 14 步 × 11 维全审计表 + 全部 7 张规范 Mermaid 图及文字解析 | **通过** |
| 数学变量定义与演示标注 | 严重度公式变量全定义 | $U_j^{\text{cold}}$ 全部 10 项参数与变量全定义 | 决策变量/缩放因子 $S$/预算变量全定义，算例明确标【演示数据】 | 阈值均标明初始值待校准 | 全字段对齐 `9B-1`/`9B-2` | **通过** |
| 既有基线核查修复 | 补齐高表现保护与缺事实分流 | 细化 `9B-3` 简化公式并保 `RankerPort` 兼容 | 修复 `num_search_workers=1` 确定性缺口 | 统一对齐 `02` 手册 L3153 精确 13 枚举名 | 严守 `deterministic_rule` 下 `exploration_prob=NULL` | **通过** |
| 与下一卷衔接点 | 诊断问题定义直接构成第十五章对照实验分层变量 | 启发式分与真实因果增量的隔离直接引导第十五章统计归因 | CP-SAT 交互项 $M_{jk}$ 需由第十五/十六章实验回填 | `NO_OP` 构成第十五章强制对照组 | Step 12 真实 $p_b$ 日志是第十六章 DR-OPE/Bandit 唯一合法数据入口 | **连贯** |

---

# 第四卷：真实实验与未来自主学习（第 15–17 章）

> **上游冻结基线对齐**：`9B-4`（14 项解耦指标 `M01–M14`、三层验证、整群实验与统计架构）、`02` 手册第一部第十章（10 项核心指标与原子论断标注表）、`ADR-007`（真实平台分端高重复实验为终极裁判）、`ADR-008`（决策模型训练延后至 T3 数据达标）、`ADR-009`（系统四物理只读外挂）、`ADR-010`（不预设深度学习优于传统机器学习）。  
> **红线声明**：严禁将离线本地 RAG 重排提升直接等同于真实平台 GEO 效果（须实测标定秩相关 $\rho_{2,3}$）；严禁在无功率推导前提下随意给出“1,000 条 / 10,000 条即可训练”的拍脑袋阈值；所有示例实验数据均明确标为 `【演示案例】`。

---

## 第十五章 策略有效性实验

### 15.1 “4+2 指标系统”基线核对与多维解耦指标对齐

经对两份第九阶段主手册（工作区版与用户附带桌面版）全量逐字核查：**第九阶段冻结文档中并未出现字面术语“4+2 指标系统”**；实际冻结规范为 `9B-4` 的 **14 项解耦指标（`M01–M14`）** 与 `02` 手册第十章的 **10 项核心指标**`【项目冻结基线】`。为忠实承接任务书关注的 4 项核心可见度指标（提及率、引用率、引用顺位、推荐率）与 2 项事实安全护栏（事实准确率、引文支撑度），建立如下精确零歧义映射（严禁合并为未校准综合标量分）：

| 语义角色（“4+2”心智映射） | 对应 `9B-4` 冻结指标 ID | 对应 `02` 手册 10 项指标 | 精确计算口径与统计分母 | 裁决角色 |
| :--- | :--- | :--- | :--- | :--- |
| **核心指标 1：提及率** | `M03` 品牌提及率 (`MR`) | `Mention` | 全部 $R$ 次重复回答中显式提及目标品牌/实体的比例（含未触网与零引用） | 辅助主指标（需配对剥离预训练品牌热度） |
| **核心指标 2：引用率** | `M04` 目标 URL 引用率 (`UCR`) / `M05` 同源页面引用率 (`PCR`) | `Citation` / `CS` / `PAWS` | 全部 $R$ 次重复回答中附带目标 URL（或同 `root_family_id` 载体页）的比例 | **第一核心主指标（最客观可观测）** |
| **核心指标 3：引用顺位** | `M06` 引用位置倒数均值 (`MRR_cite`) | `Rank` | $\frac{1}{R}\sum_{r=1}^R \frac{\mathbb{I}[u^*\in \text{Cited}_r]}{\text{rank}_{\text{cite}}}$（未引用计 0，不剔除） | 核心位置强度指标 |
| **核心指标 4：推荐率/推荐顺位** | `M07` 推荐顺序倒数均值 (`MRR_rec`) | 归属推荐位次 + `Fact Adoption` (`M08`) | 选型对比类回答中目标实体被列为推荐及顺位倒数（需高重复对抗 32% 首位翻转） | 商业选型场景核心主指标 |
| **安全护栏 1：事实准确率** | `M12` 内容事实准确性 (`Acc_fact`) | `Factual Accuracy` / `Failure Rate` | 对照闭卷 `factual_claims` 原子级零错误率（`E01/E02/E04/E05` 必须为 0） | **一票否决硬护栏（须 100%）** |
| **安全护栏 2：引文支撑度** | `M09` 引文支撑度 (`CSup`) | `Citation Support` | 回答中挂我方链接的原子声明确实被我方原文严格支持的占比（防幻觉挂链） | **引用忠实度硬护栏** |
| *漏斗诊断与商业护栏（补充）* | `M01` 联网率、`M02` 收录证据、`M08` 独家事实采纳率、`M13` 自然搜索点击、`M14` 业务转化 | `Completeness` | 分别负责分母诊断（防未收录误计 0）、独家信息归因与防自然搜索负优化（Omio 教训） | 漏斗分母控制与长期防损伤护栏 |

---

### 15.2 九大真实公网混杂因素的系统化控制机制

| 序号 | 混杂/干扰源 | 失真后果 | 本系统强制工程与统计控制手段 |
| :--- | :--- | :--- | :--- |
| 1 | **平台是否触发联网（`M01`）** | 模型凭预训练记忆直接抢答，导致新发页面零曝光却误判策略无效 | 在 `probe_env_jsonb` 记录 `web_search_triggered`；未触网标记 `NON_EXPOSED`，既保留总体 ITT（意向治疗）分母，又单独报告“触发联网条件下的条件引用率” |
| 2 | **搜索引擎底层结果日间波动** | 竞品变动或索引重排造成大盘漂移 | 同日同步配对采集（处理组与 `NO_OP` 对照组同小时窗轮询）+ 20–30 条冻结**金丝雀锚点题**独立监控大盘变点 |
| 3 | **站点权重与域名权威性** | 高权官网天然比新站引用率高数倍（Chen & Koudas 证实同站外差异巨大） | **同域名分层配对随机化**（实验页与 `NO_OP` 页发布于同一域名/同一第三方账号，完全抵消域名固定效应） |
| 4 | **发布时间差** | 39/68 天时效半衰期（Tao et al. 2026）导致新发页天然占优 | 配对双臂在同一时间窗（间隔 < 2 小时）对称发布，统一 T+7/T+14/T+30 里程碑采集 |
| 5 | **文章抓取与收录状态（`M02`）** | 网页尚未被收录却计为 0 引用，低估真实策略效应 | 记录 GSC/Bing/爬虫日志/合规 `site:` 收录状态；超窗未收录显式标 `OBS_CENSORED_PENDING`，不静默剔除也不混同已收录零引用 |
| 6 | **同源内容重复与自噬** | 原稿与优化稿发在同站争夺同一词池，产生站内互搏 | 严格按 `root_family_id` 与 `query_cluster_id` 整群隔离，同主题簇只落一个处理臂，严禁同题双发 |
| 7 | **平台模型静默升级与双端割裂** | App/Web 重合低至 1.4%–40.8%（Tao et al. 2026）；模型快照静默换代 | 强制绑定 5 维环境键 `(platform_id, surface_type, thinking_mode_on, geo_region, clean_session_flag)`，**严禁跨端合并求均值**；金丝雀跳变自动标 `CONFOUNDED_PLATFORM_DRIFT` |
| 8 | **单次回答强随机性** | *Ask Again* (2026) 60,000 回复证实首位翻转率高达 **32%**`【原始论文证据】` | 每 `(文章, 查询, 平台, 访问端)` 强制洁净新会话重复采样：**确定性问答 $R = 10$ 次、开放选型推荐 $R = 15\text{–}25$ 次**，聚合为文章/簇级均值消除单次采样方差 |
| 9 | **文章间竞争干扰（SUTVA 违背）** | 处理组挤掉对照组造成处理效应双倍高估（C-SEO Bench 零和博弈） | 按互不重叠的 `query_cluster_id` 整群随机分配（Cluster RCT），确保处理组与对照组查询词池物理不交叠 |

---

### 15.3 分层实验设计、修正版样本量公式与预算计算

#### 1. 三级渐进实验架构（覆盖 18 策略 × 单策略/组合/NO_OP）
- **阶段 P0（离线 L1 + 沙盒 L2 预筛，仅做安全与代理标定，严禁冒充真实 GEO 效果）**：在 30 篇中文陷阱集与 60 篇跨行业样例上检验全部 18 条策略的闭卷事实冲突率（=0）、冻结块完整度（=100%）、本地重排变化，并在首轮公网完成后计算沙盒分与真实平台引用率的 Spearman 秩相关 $\hat{\rho}_{2,3}$（回应 `GEO-023`）。
- **阶段 P1（最小真实公网试点 Pilot001，验证闭环与估计真实方差）**：
  - **实验臂设计**：先测高杠杆单策略（如 `STR_09` 实体明确、`STR_13` 一手事实注入、`STR_04` 参数表）与方案零组合臂，严格设置同域同簇 `NO_OP` 原文对照组；
  - **分层维度**：2 个差异行业（教育考研 + B2B 工业/企服）× 3 类意图（`definition/comparison/howto`）× 2 档篇幅（短中稿 <2,000 字 vs 长稿 ≥2,000 字）× 优先 **DeepSeek Web（联网开启）** 跑通闭环，随后扩展至豆包（拆 App/Web）、腾讯元宝、Kimi、通义、文心、ChatGPT、Gemini；
  - **时间窗口**：事前 7 天基线（存量页）+ 上线后 T+7 / T+14 / T+30 三窗追踪 + T+24h 防篡改回抓。
- **阶段 P2（全量 18 策略确认性实验与组合交互实验）**：基于 P1 实测得到的真实 $\hat{\rho}_{\text{ICC}}$ 与配对相关 $\hat{\rho}_{\text{pair}}$，分批运行单因素 RCT（验证每条种子策略独立净效应）与 2-因子析因/Order-2 BOCS 组合实验（估计高价值策略对的二阶交互 $M_{jk}$）。

#### 2. 修正版整群配对 + CUPED 样本量估算公式（彻底修复 `GEO-013`/`GEO-014`）
设独立随机化单元为配对文章/问题簇，每篇文章绑 $m$ 条查询、每查询重复 $R$ 次，基准引用率 $p_0$、最小待检出绝对效应 $\Delta$（百分点）、显著性水平 $\alpha$（多策略并行时经 BH-FDR 或 Holm 调整）、检验功效 $1-\beta$、单篇文章内多查询的类内相关系数 $\rho_{\text{ICC}}$、配对相关系数 $\rho_{\text{pair}}$、事前基线协变量相关系数 $r_{\text{pre}}$：
1. **文章级单查询方差近似**：$\sigma_0^2 \approx p_0(1 - p_0) \cdot \frac{1 + (R - 1)\rho_{\text{run}}}{R}$（$\rho_{\text{run}}$ 为同一查询多次重复回答的相关系数，由首轮试点实测）；
2. **整群设计效应（Design Effect）**：$\text{DEFF} = 1 + (m - 1)\rho_{\text{ICC}}$，单篇文章均值方差 $\sigma_{\text{art}}^2 = \frac{\sigma_0^2 \cdot \text{DEFF}}{m}$；
3. **配对 + CUPED 联合方差缩减**（**严守正确 CUPED 系数 $1 - r_{\text{pre}}^2$，而非误写的 $r_{\text{pre}}^2$**）：
   $$N_{\text{pairs}} = \left\lceil \frac{2(z_{1-\alpha/2} + z_{1-\beta})^2 \, \sigma_{\text{art}}^2 \, (1 - \rho_{\text{pair}}) \, (1 - r_{\text{pre}}^2)}{\Delta^2} \right\rceil$$
   > **参数透明性与诚实声明**：当 $r_{\text{pre}} = 0.60$ 时，CUPED 方差降幅为 $r_{\text{pre}}^2 = \mathbf{36\%}$、剩余方差为 $1 - r_{\text{pre}}^2 = \mathbf{64\%}$。在试点（$N_{\text{pairs}} = 30\text{–}50$ 对）阶段，系统**诚实披露仅具备检出大效应（$\Delta \ge 10\text{–}12\text{pp}$）与估计真实 $\hat{\rho}_{\text{ICC}}, \hat{\rho}_{\text{pair}}$ 的能力**，绝不宣称 40 对即可证实 $+3\text{pp}$ 微弱增益。

#### 3. 实验预算计算模型（参数化公式）
单轮实验总预算：
$$C_{\text{total}} = N_{\text{art}} \cdot C_{\text{gen}} + \underbrace{\left(N_{\text{art}} \cdot m \cdot R \cdot W_{\text{milestones}} + N_{\text{canary}} \cdot R_{\text{can}} \cdot D_{\text{days}}\right)}_{\text{总平台采集次数 } Q_{\text{probe}}} \cdot C_{\text{probe}} + N_{\text{audit}} \cdot C_{\text{human}}$$
其中 $N_{\text{art}} = 2 N_{\text{pairs}}$（处理+对照），$W_{\text{milestones}} = 3$（T+7/14/30），$N_{\text{canary}} = 25$ 条金丝雀题。以 Pilot001（40 对 = 80 篇、$m=3$、$R=10$、3 窗口 → 业务采集 7,200 次；金丝雀 25 题 × 5 次 × 15 天 = 1,875 次；共 ~9,075 次采集）为例，生成 LLM 费用极低（~40 篇处理稿 × ¥0.02 ≈ ¥1），成本主体（>85%）为平台采集与人工双盲原子标注核验（抽检 20%，要求标注员间 Cohen's $\kappa \ge 0.75$）。

#### 4. 黄金评测集构建、统计检验与失败实验示例
- **黄金评测集构建**：跨 ≥ 3 个行业（教育考研 / 工业硬件 / 企服政策）按“诊断集（用于调优）vs 留出盲测监测集（严禁在改写 Prompt 暴露）”物理切分，每篇文章均配备 `fact_register.jsonl` 原子事实真值台账、冻结块标注与 30 篇故意植入隐式跨段矛盾/过期数据/夸大营销词的**中文陷阱回归集（`GEO-032`）**。
- **统计检验组合**：主检验采用**整群配对 Bootstrap（10,000 次重抽样，按 `root_family_id` 整群抽取）**与配对 **Wilcoxon 符号秩检验**，多策略/多平台同批对比强制施加 **Benjamini-Hochberg FDR** 校正；并同步拟合 **线性混合效应模型（LMM）** 分解域名/文章/查询/重复四层方差分量。
- **失败实验演示案例（`【演示案例】`）**：假设在 P1 试点中，对 40 对教育考研长文应用 `STR_CORE_0002`（文首结构化摘要框），T+30 在 DeepSeek Web 录得引用率 $\Delta \text{UCR} = +1.8\text{pp}$（95% 整群 Bootstrap CI $[-2.4\text{pp}, +6.0\text{pp}]$，不显著），同时在高自然流量子群中官网自然点击 `M13` 下跌 $-5.2\text{pp}$（95% CI $[-8.9\text{pp}, -1.5\text{pp}]$，触碰护栏）。**系统规范处置**：判定为“无显著引用增益且高流量子群护栏负向”，完整写入 `failure_cases` 6 件套工件（严禁删数），策略状态转 `S11_REVERIFY_OR_REVISE`，收缩适用边界至“仅零流量第三方载体”，并自动衍生下一轮假设：“将摘要框移至正文 H2 之下或仅对零流量新稿启用是否既保留抽取增益又消除点击损失？”。

---

## 第十六章 从规则决策到自主策略发现

### 16.1 阶段 A–H 演进路线的合理性审查与并行化重排建议

评估任务书提出的 **阶段 A 至阶段 H** 演进路线：总体符合“从确定性可解释基线 → 统计反馈更新 → 监督/排序学习 → 受控探索与因果去偏 → 离线自主假设发现与人审上线”的科学规律`【项目既定决策】`，但从工程与因果统计视角，**必须对顺序与并行关系做出 3 项关键修正**`【工程设计建议】`：

1. **探索概率记录（阶段 E 前置）与因果对照实验（阶段 F 基础）必须在阶段 A/B 就并行埋点**：如果在阶段 A/B 全量只跑确定性规则（全部 $p_b = \text{NULL}$），到阶段 E/F 时将面临零重叠（Positivity Violation），无法使用任何离策略评估（DR-OPE）！因此阶段 B 必须在预注册实验池中同步开启小比例受控随机化探索（记录真实 $p_b > 0$）。
2. **阶段 C（监督适用性分类）与阶段 D（Learning to Rank）建议合并并行于方案一（LightGBM LTR + 校准器）**：策略适用性的硬边界已由 GEO-DSL 确定性谓词解决，单策略二分类适用性预测缺乏组内相对竞争视角；积累足够 T3 数据后直接以 `NO_OP` 为组内零锚点训练硬单调 LTR（方案一），同步消融方案三+，避免为阶段 C 重复开发独立废弃模型。
3. **阶段 F（因果推断）应拆分为“F1 试验因果（RCT/DiD/CUPED，自阶段 B 即启动）”与“F2 观测高维因果（DML/Causal Forest，待大样本后启动）”**；阶段 G/H 严守 `ADR-009` 物理隔离于系统四（`geo_discovery.*` 只读外挂），不干扰在线生产主干。

```mermaid
flowchart LR
    A["阶段A: 人工规则+DSL+CP-SAT (方案零 MVP)"] --> B["阶段B: 真实T3反馈+EB更新+实验池随机化(p_b>0)"]
    B --> F1["阶段F1(并行): 配对RCT/DiD/CUPED 因果归因"]
    B --> CD["阶段C/D(合并): 方案一单调LTR+独立校准 vs 方案三+"]
    F1 --> CD
    CD --> E["阶段E: 延迟反馈上下文老虎机(LinUCB/CBwK)+DR-OPE"]
    F1 --> F2["阶段F2: 高维DML残差剥离与Causal Forest CATE"]
    E --> F2
    F2 --> G["阶段G(系统四隔离): 残差子群挖掘+无网沙盒LLM-FE"]
    G --> H["阶段H(双签名门禁): 自动实验设计+人工审批+S0-S13安全上线"]
```

### 16.2 阶段 A–H 完整 12 维演进规范表（拒绝拍脑袋固定样本量）

> **关于样本量估算的科学原则**：严禁声称“1,000 条或 10,000 条即可训练”。每个阶段所需样本量取决于四个可测量参数：**有效特征/上下文维度 $d$、独立整群单元数 $N_{\text{cluster}}$（按 `root_family_id` 计而非按重复回答次数计）、噪声方差/类内相关 $\rho_{\text{ICC}}$ 以及目标效应量 $\Delta$**，并以**留出盲测集学习曲线（Learning Curve）的边际增益收敛**和**统计功效 $\ge 80\%$** 为准入判据。

| 阶段 | 1.所需数据类型 | 2.数据量科学估算方法（非固定数） | 3.标签构建 | 4.推荐模型与算法 | 5.输入 / 输出 | 6.训练/更新方法 | 7.验证方法 | 8.避免反馈偏差 | 9.避免策略污染 | 10.回滚机制 | 11.进入下阶段门槛 | 12.与现有 DB 衔接 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **A：人工规则与策略库（方案零）** | 原稿 IR、双时态事实、DSL、AX 体检（0 条 T3 样本） | 仅需 30 篇跨行业中文陷阱集校准阈值与验证门控 | 无模型训练标签（仅门控 `PASS/FAIL`） | 决策表 + DSL AST + 10 因素冷启动公式 + CP-SAT | 入：9 项优化前输入；出：13 类动作 + 有序计划 | 零训练；敏感性网格校准 `decision_table.yaml` | 30 篇盲测门控 100% 拦截 + 3 模拟案例一致 | 不外推模拟分数为真实提升 | 闭卷事实白名单 + 冻结块 + `NO_OP` | Git 配置版本回退 | 方案零稳定跑通闭环且 WP08–WP16 测试全绿 | 读写 `geo_core`: `feature_values`, `geo_strategies`, `generation_runs` |
| **B：真实反馈更新策略参数（EB）** | 同域配对 T3 实测观测、金丝雀基准、失败墓碑 | 按 §15.3 整群配对功效公式由实测 $\hat{\rho}_{\text{ICC}}, \hat{\rho}_{\text{pair}}$ 动态反算每策略所需配对簇数 | T3 整群聚合配对差值 $d_i = Y_{1,i} - Y_{0,i}$ + 护栏二值 | 经验贝叶斯（Beta/正态共轭）+ 指数时间衰减 + CUSUM/BOCPD | 入：PIT 结算观测；出：`eb_uplift_mean`, `eb_ci_lo`, `neg_fail_rate_30d` | 按 T+30 结算批次递归更新共轭后验，严禁偷看未结算样本 | 留出时间窗口后验预测覆盖率 + 金丝雀去势检验 | 强制同步 `NO_OP` 对照 + 保留零引用与未触网分母 | `S12` 墓碑永不删行；实验途中禁改版（`GEO-016`） | 5 秒翻转 `lifecycle_status` 至 `S13` | 积累多策略、多行业独立 `root_family_id` 结算组且估算学习曲线方差收敛 | 更新 `geo_strategies` EB 参数与 `feedback_records` PIT 视图 |
| **C：监督适用性预测（与 D 融合评估）** | 完整 PIT 特征快照 + 策略属性 + 已结算配对成败记录 | 按有效自由度 $N_{\text{cluster}} \ge \kappa \cdot d_{\text{eff}}$（高噪二分类学习曲线验证集 AUC 置信区间宽度 $< 0.05$ 且持续高于规则基线） | 二元/三元效用标签（相对 `NO_OP` 正显著 / 中性 / 负向） | 逻辑回归 L2（基线）vs 正则化 GBDT（LightGBM） | 入：`(x_art, x_qry, x_str, e_pit)`；出：适用概率 $P(\Delta Y > \delta \mid \mathbf{x})$ | 按 `root_family_id` 整群 5 折前向时间交叉验证 | 前向留出集 PR-AUC、Brier Score 与 ECE 校准误差 | 仅用带 $p_b > 0$ 或随机配对样本，防历史规则选择偏差 | 入口硬断言屏蔽 `platform_id/brand_id` 防过拟合静态捷径 | `active_ranker_version` 切回 `scheme0_v1` | 若无显著优于阶段 D 联合排序，则直接并入阶段 D | 通过 `role_trainer_ro` 只读导出 Parquet + DVC 锁定 |
| **D：Learning to Rank 候选排序（方案一/三+）** | 多臂/配对排序组（每组含 `NO_OP` 基准行）+ 12 维正向化 PIT 证据 | 以**独立排序组数（按 `root_family_id` 计）与组内平均臂数**联合评估：学习曲线证明方案一在冻结留出集 `NDCG@3` 与校准收益统计显著胜过方案零（`9B-3` 初步探索门槛 150–300 组，具体以实测功效为准） | 组内配对净增量 $\Delta Y$ 经逆方差加权 $w_i = 1/(\text{SE}_i^2+\epsilon)$，未执行臂严禁补 0 | **方案一**：硬单调 LightGBM（消融 `lambdarank` vs `rank_xendcg`）+ 验证折 Platt/保序校准；**方案三+**：Cross-Encoder LoRA + 单调残差 + 不确定性头 | 入：排序组特征矩阵；出：校准增量 $\hat{\tau}_j$ 与不确定性 $\hat{\sigma}_j$ 供 CP-SAT | 整群前向切分 + 跨集 Winnowing 0% 碰撞门禁 + 独立验证折校准（解 `GEO-009`） | 8 项升级硬门控（`9B-3` §10.1：NDCG/AUUC/ECE/4 维梯度灵敏度/同预算盲测） | 引入裁剪逆倾向权重（IPS）校正非均匀探索日志 | 禁止 T0 合成数据与自生成回流污染训练集；反事实样本 `is_cf` 禁入回归损失 | `model_registry` 一键指针回退（5 秒） | 影子模式零回归 + 同预算公网配对净增益显著超越方案零 | 注册于 `geo_core.model_registry`，经 `RankerPort` 热插拔 |
| **E：上下文多臂老虎机受控探索** | 带精确非空 $p_b > 0$ 的上下文探索轨迹 + 延迟 T+7/14/30 奖励 | 悔值上界 $\tilde{O}(d\sqrt{T_{\text{eff}}})$ 决定：需低维降维特征 $d \le 15\text{–}20$ 且每个核心策略臂维持正探索下界 $p_{\min} \ge 0.05$ | 延迟结算的净增量奖励 $r_t = \Delta Y_t - c_t$（未结算样本按延迟队列挂起不判 0） | 延迟反馈 **LinUCB** / 线性 **Thompson Sampling** + **CBwK**（预算约束）+ 离策略 **DR-OPE / SwitchDR**（Dudík 2011） | 入：上下文 $\mathbf{x}_t$、剩余预算；出：探索分布 $p_b(a \mid \mathbf{x}_t)$ 与动作 | 批处理延迟更新岭回归逆矩阵 $\mathbf{A}^{-1}$ 与奖励向量 $\mathbf{b}$；离线先经 SwitchDR 验收 | 离策略 DR-OPE 下界 > 当前线上策略 + 小流量灰度在线验证 | **核心解药**：强制记录精确非空 $p_b$ 打破确定性规则选择偏差 | 设硬安全护栏（探索仅限通过 L1/L2 的安全策略池，永不探索高风险黑帽） | 立即将探索率 $\epsilon \to 0$ 切回纯利用或方案零 | 探索轨迹覆盖主要上下文子空间、DR-OPE 有效样本量（ESS）达标 | 复用 `generation_runs.decision_mechanism='randomized_exploration'` 与 `exploration_prob` |
| **F：因果推断分析策略真实增量** | 随机配对 RCT + 带重叠的观测日志 + 完整不可干预混杂协变量 $U_{\text{obs}}$（域名权威/品牌热度/时效） | 异质性 CATE 估计方差随子群特征维数快速增长，需校验**重叠度（Propensity Overlap）与诚实树叶节点最小样本量**（每叶须含足够独立整群，避免小样本切出虚假子群） | 去混杂后的局部平均处理效应 ATE 与条件平均处理效应 $\text{CATE}(\mathbf{x})$ | **试验期**：DiD / SDID / CUPED；**大样本期**：**DoubleML (DML)** 与 **Causal Forest**（Wager & Athey JASA 2018） | 入：$(U_{\text{obs}}, \mathbf{x}, T, Y)$；出：无偏 $\hat{\tau}(\mathbf{x})$、置信区间与剥离混杂后的残差 $r_i$ | 交叉拟合（Cross-Fitting，5 折整群切分）+ 诚实分裂（Honest Splitting） | 安慰剂检验（Placebo Treatment）、Refutation 敏感性分析、验证集 Qini/AUUC | 显式控制域名/品牌/金丝雀大盘混杂，验证无强未观测混杂偏差 | 严禁把相关性当因果；置信区间跨 0 子群不生成规则 | 冻结并弃用未通过安慰剂检验的因果模型版本 | 残差 $r_i = y_i - \hat{y}_{\text{conf},i}$ 信噪比稳定且通过安慰剂校验 | 读 `role_trainer_ro` 只读库，输出因果报告与残差表至 `geo_discovery` |
| **G：自动发现新文章特征与新策略** | 阶段 F 剥离混杂后的高质量残差集 + 全量原文 HTML/IR + 失败案例库 + 外部学术 RAG | 依赖高纯度独立整群样本以通过**整群置换检验（Permutation Test）与 BH-FDR**，避免高维搜索下的多重检验假阳性 | 高正残差样本（为何在同等域名/策略下表现远超预期）与高负残差样本（隐藏失败模式） | **残差子群发现**（Herrera 2011）+ 无网容器沙盒 **LLM-FE 特征编程** + 7 层行为去重 + 反例批判 | 入：脱敏残差数据 + 外部文献；出：候选新特征脚本与 `ResearchProposal` (DSL 草案) | 离线批处理挖掘 → 无网沙盒运行特征代码 → 置换检验筛选 → 反例检索证伪 | 留出探索验证集复验 + 7 层行为去重（防换皮旧策略）+ 统计显著性过滤 | 探索集与确认集物理隔离（绝不在同一数据集既挖规律又验显著性） | 主代码永久 `0 import discovery`；仅 `role_discovery_ro` 只读 | 停用离线发现进程对线上零影响 | 提案通过全部去重、L1 硬门控与统计学审查 | 严格隔离写入 `geo_discovery.*` 独立 Schema |
| **H：自动实验、人工审核与安全上线** | 通过阶段 G 筛选的 `ResearchProposal` + 在线假设检验流 | 按预注册功效计算单实验样本量 + 在线跨期累计 **Betting CS / 守恒 ADDIS Online FDR** 控制全局误发现率 $\le q$ | 独立一次性确认集（Confirmatory Split）上的真实 T3 因果增量与护栏结果 | 标准有界 **Betting CS**（Waudby-Smith & Ramdas 2024）+ 守恒 **ADDIS** + 双签名审批网关 | 入：`ResearchProposal`；出：预注册实验计划 → 审批通过写入 `geo_core.geo_strategies` | 自动化编排 L1→L2→L3 预注册实验草案，人工终审签发后受控执行 | L1 双硬门控 + L2 沙盒初筛 + 独立确认集 L3 配对 RCT + 跨期复现 | 严格执行一次性确认集与禁止偷看/禁止中途改版合并 | **强制人工双签名审批**（杜绝全自动无人值守上线污染生产库） | 5 秒状态翻转 `S13_DORMANT_ARCHIVE` 或 `S12_RETIRED_NEGATIVE` | 进入 `S7→S8→S9` 常态循环，形成可持续演化飞轮 | 通过双签名审批桥接器受控写入 `geo_core.geo_strategies` 与 `feature_registry` |

---

## 第十七章 新策略自动发现机制

### 17.1 十一类规律与策略发现方法面向 GEO 的适用性评估

如何将“某类文章在数字附近补充时间与适用对象时引用增加”这类隐性观察转化为可计算、可验证的新策略？下表系统评估 **11 类发现技术**`【原始论文证据】【工程设计建议】`：

| 方法 | 核心机制 | 发现内容类型 | 抗伪相关/混杂能力 | 可解释性（能否转 GEO-DSL） | 本项目系统四选型定位 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **1. 关联规则挖掘（Apriori / FP-Growth）** | 挖掘高支持度/高提升度的离散特征组合共现规则 | 离散特征共现模式 | 弱（易挖出域名权威导致的伪关联） | 极高（直接对应 `AND` 谓词） | 仅作剥离混杂后的轻量辅助探索 |
| **2. 决策树规则提取（Shallow CART / RuleFit）** | 用浅层决策树（深度 ≤3）拟合去混杂残差提取叶节点路径 | 数值阈值切分规则（如 `F_ART_13 < 0.55`） | 中（必须拟合 DML 残差而非原始引用率） | **极高**（叶路径直接转 DSL 谓词） | **推荐核心工具之一**（极易转成可执行 DSL） |
| **3. 子群发现（Subgroup Discovery, Klösgen 1996 / Herrera 2011）** | 寻找目标分布显著偏离总体的局部子群（WRAcc 质量函数） | 条件化有效边界（“在某平台×某体裁下何种特征带来异常高/低引用”） | **中高**（作用于 DML 残差 + 强制整群置换检验与 BH-FDR，修 `GEO-042`） | **极高** | **系统四 Discovery-MVP 第一核心引擎** |
| **4. 表示学习（Embedding / Autoencoder）** | 将文章/引用片段映射到低维连续流形 | 隐式风格/语义差异线索 | 弱（黑盒难以去混杂） | 极低（无法直接写 DSL） | 仅作聚类/检索底层表示，不直接产规则 |
| **5. 聚类分析（HDBSCAN / K-Means）** | 对高正残差与失败案例文本/特征进行语义聚类 | 归纳反复出现的失败模式或新内容形态簇 | 弱 | 中（需结合 LLM/人工提炼簇主题） | **推荐用于失败案例聚类与新问题发现** |
| **6. 异常检测（Isolation Forest / 残差极值）** | 捕获在同等域名与策略下表现异常优异或骤降的离群样本 | “黑马文章”与“隐蔽失效样本” | 中（基于模型预测残差） | 中 | **作为发现流水线的第 1 步触发器（产生 `S0_LATENT_PATTERN`）** |
| **7. 反事实分析（Counterfactual Pairs）** | 比对同域名同主题下“高引文 vs 零引文”最小文本/结构差异 | 精准定位导致引用反转的最小差异片段 | **强**（配对天然抵消大部分静态混杂） | **极高** | **推荐与子群发现联合使用（对比式假设生成器）** |
| **8. 因果发现（PC 算法 / NOTEARS）** | 从观测分布尝试反推变量间因果有向无环图 | 特征-引用因果结构假设 | 中（强依赖无隐变量假设，高噪短文本易出假边） | 高 | **仅作远期辅助研究**（GEO 存在强平台黑盒隐变量，不可盲信纯观测因果发现边） |
| **9. 大模型辅助假设生成（LLM-FE / GEPA 反思）** | 将反事实对比样本与子群残差交由 LLM 生成结构化特征提取 Python 代码与策略假设 | 新文本特征计算函数（如“数值邻近时间词距”）与新 DSL 草案 | 弱（LLM 极易编造听起来很合理的伪规律，必须经统计验证！） | **极高**（直接产出自然语言机制与代码/DSL） | **核心假设生成引擎**（强制运行于**无网硬超时隔离容器沙盒**，修复 `GEO-019`） |
| **10. 自动实验设计（OofA-COA / 贝叶斯实验设计）** | 自动生成满足正交性、整群隔离与功率要求的最小验证实验配置 | 最优单因素/顺序/组合验证方案 | **极强（主动干预消除混杂）** | 高 | **用于生成标准化 `ExperimentPlan` 预注册草案** |
| **11. 多目标优化（Lexicographic / Pareto）** | 在“引用率 ↑ / 事实准确 = 100% / 自然点击不跌 / 改幅成本 ↓”间寻找非支配前沿 | 平衡收益与护栏的策略参数配置 | 依赖真实反馈 | 高 | **强制采用词典序约束**（安全护栏一票否决优先于引用涨幅，绝不合成为单一主观标量分） |

---

### 17.2 新策略自动发现 12 步安全闭环（明确“自动化 vs 强制人工确认”边界）

```mermaid
flowchart TD
    S1["1. 历史数据只读快照 (role_discovery_ro)"] --> S2["2. 混杂剥离残差与子群/聚类发现 (自动化)"]
    S2 --> S3["3. LLM 反事实对比与候选假设生成 (自动化)"]
    S3 --> S4["4. 混杂因素排查、置换检验与反例批判 (自动化)"]
    S4 -->|"未通过统计/反例检验"| DROP["淘汰归档 (防伪规律)"]
    S4 -->|"通过"| S5["5. 新策略机制定义与7层行为去重 (自动化)"]
    S5 --> S6["6. 自动生成 GEO-DSL 草案与特征代码 (自动化)"]
    S6 --> S7["7. 离线验证: 无网沙盒 + L1 双硬门控 + L2 沙盒 (自动化)"]
    S7 -->|"安全/门控失败"| DROP
    S7 -->|"通过"| S8["8. 强制人工审批网关 (双签名立项 — 不可自动化!)"]
    S8 -->|"驳回"| S12_NEG["入 S12 负知识墓碑或修改"]
    S8 -->|"批准"| S9["9. 受控真实实验 (预注册 L3 确认集 RCT — 半自动执行)"]
    S9 --> S10["10. 整群统计评估 + Betting CS / ADDIS 校核 (自动化)"]
    S10 -->|"无效/有害"| S12_NEG
    S10 -->|"统计显著且护栏0退化"| S11["11. 强制人工终审双签名正式入库 geo_core (不可自动化!)"]
    S11 --> S12["12. 进入 S7->S8->S9 生命周期监控与漂移管理 (半自动)"]
```

#### 十二环节“自动化 vs 必须保留人工确认”权限硬边界表

| 闭环环节 | 自动化等级 | 允许自动执行内容 | 必须保留人工确认的红线理由 |
| :--- | :--- | :--- | :--- |
| **1. 历史数据快照** | 全自动 | 按 `role_discovery_ro` 定时抽取脱敏、整群切分的探索集快照 | — |
| **2. 规律发现** | 全自动 | DML 剥离域名/品牌混杂、残差子群发现、失败案例 HDBSCAN 聚类 | — |
| **3. 候选假设生成** | 全自动 | LLM 基于正负反事实案例生成结构化假设卡与新特征 Python 函数 | — |
| **4. 混杂因素排查** | 全自动 | 整群置换检验（1,000 次）、BH-FDR 过滤、RAG+SQL 自动检出反例 | 复杂跨行业商业混杂（如某平台突发商业推广活动）需人工复核备注 |
| **5. 新策略定义** | 自动草案 + 审校 | 7 层行为去重（剔除换皮旧策略）并生成 36 字段草案 | — |
| **6. GEO-DSL 生成** | 全自动 | 编译为 `GEO-DSL` JSON 并自动跑四级静态/DAG 校验 | 涉及新增 L5 级底层原子编辑原语时**必须人工代码审查** |
| **7. 离线验证（L1/L2）** | 全自动 | 无网容器沙盒硬超时跑特征代码、冻结基准集跑 L1 闭卷事实与 L2 重排 | — |
| **8. 人工审批（入 L3 门禁）** | **强制人工（红线）** | 自动生成一页纸评审摘要（含反例与预算预估） | **必须人工签字批准公网实验预算、合规合法性（防黑帽操纵/广告法违规）与独立确认集解锁** |
| **9. 受控真实实验（L3）** | 半自动 | 自动冻结版本号、分配整群、调度探针按 T+7/14/30 采集 | 客户公网文章正式发布授权与封闭 App 人工抽检需人工参与 |
| **10. 效果评估** | 全自动计算 | 自动输出 14 项解耦指标、整群 Bootstrap CI、护栏状态与 ADDIS 检验 | — |
| **11. 正式纳入策略库** | **强制人工双签名（红线）** | 准备 `geo_core.geo_strategies` 写入事务包 | **DiscoveryBench/ScienceAgentBench 实证全自动科研可靠性仅 25%–42%，严禁无人值守直接写入生产策略库！必须经“统计签名 + 人工终审签名”双签入库** |
| **12. 生命周期管理** | 自动监控 + 人审复核 | 自动运行金丝雀/CUSUM/Betting CS 告警与温和降权（`S9→S10`） | 永久墓碑定性（`S12`）与跨改版休眠再激活（`S13→S5`）必须人工确认 |

---

## 第四卷章节完成自检清单

| 检查项 | 第 15 章 | 第 16 章 | 第 17 章 | 核查结论 |
| :--- | :--- | :--- | :--- | :--- |
| 覆盖任务书全部要求 | 4+2 与 M01–M14 核对 + 9 混杂控制 + 修正版整群/CUPED 公式 + 预算/分组/黄金集/统计检验/失败案例 | 阶段 A–H 顺序/并行批判 + 每阶段完整 12 维表格 + 拒绝拍脑袋固定样本量 | 11 类发现方法评估 + 12 步安全闭环 Mermaid + 自动化 vs 人审红线表 | **通过** |
| 统计严谨性核查 | 显式修正 `GEO-013`/`GEO-014`（CUPED 降幅 $r^2$、剩余 $1-r^2$），区分离线与真实 | 明确区分试验因果（F1）与观测因果（F2），强调正性假设 $p_b > 0$ | 强调探索集/确认集物理分离与整群置换检验（修 `GEO-042`） | **通过** |
| 与下一卷衔接点 | 实验验证设计与指标直接接入第十八章 3 案例的第 18/20 项及第二十章学术实验设计 | 阶段 A 方案零规范直接转化为第十九章 WP08–WP10 面向 Codex 的实施清单 | 系统四隔离边界确保第十九章严禁为暂缓模块建空目录，同时为第二十章提供高价值学术方向 | **连贯** |

---

# 第五卷：完整案例、工程交付及学术论文方向（第 18–20 章）

> **强制声明**：本章所有示例文章、虚构机构/产品名、特征评分、CP-SAT 求解分值与实验参数均严格标注为 **`【虚构演示数据】`**，仅用于端到端验证 WP08–WP10 规范的可计算性、事实零篡改约束与工程可落地性，**严禁作为任何真实商业平台的实测提升结论引用**。

---

## 第十八章 三个完整端到端案例（含 `9B-3` 原三案例复核）

---

### 18.1 案例一：考研教育机构课程介绍（正常微创优化：`INJECT_FACTS / ADJUST_ORG`）

- **业务场景（`【虚构演示数据】`）**：目标问题 $q=$“2027 计算机 408 考研全程班怎么选？基础班和尊享班有什么区别？”（意图 `comparison`）；目标平台 `deepseek / consumer_web`；决策截断时间 `decided_at = 2026-12-21T10:00:00Z`；历史自然流量档 `F_HIST_C01 = 0`（官网新上线课程介绍页）；预算设定 $K_{\max}=3, R_{\text{edit,max}}=0.25, L_{\text{add,max}}=700$ 字。
- **租户闭卷双时态事实库（`corpus_zone='fact', valid_period @> t0`）**：
  - `FACT_EDU_01`（A 级，2026 年 10 月招生简章 v2.1）：启航星研 2027 计算机 408 基础班学费 3,980 元、总课时 120 节、不含 1v1 规划，直播结束 2 小时内生成回放（有效期至 2027 初试后 30 天）。
  - `FACT_EDU_02`（A 级，2026 年 10 月招生简章 v2.1）：启航星研 2027 计算机 408 尊享班学费 8,980 元、总课时 220 节、含每月 2 次 1v1 复试与进度规划，回放政策同基础班。
  - `FACT_EDU_03`（A 级，2026 版标准培训服务合同第 6 条，**法定合规声明**）：开课 7 日内未看录播超 3 节可全额退费，超期按已上课时比例扣费。

1. **完整原始示例文章（`【虚构演示数据】`）**：
   ```markdown
   # 冲刺名校！今年计算机考研班别再盲目报了

   近年来计算机考研竞争愈发激烈，很多跨考和二战同学都在发愁怎么选班。我们深耕考研辅导多年，教研体系成熟，师资口碑很好，帮助大批同学少走弯路。

   课程设置上，我们既有面向打基础的常规班，也有服务更全面的高端班。前者价格比较亲民，适合自律性强的同学，课时够用；后者增加了督学和一对一服务，适合需要精细带学的考生。它还支持直播回放，在职也能学。

   退费保障声明（合同编号 QH-2026-STD）：开课 7 日内未观看录播超过 3 节可申请全额退费，超过 7 日按已消耗课时比例核算退费。
   ```
2. **结构解析结果**：输入格式 `markdown`，共解析出 4 个顶层块（`B0` H1 标题、`B1` 导语段、`B2` 班型介绍段、`B3` 退费合同条款段）；无 H2 小标题、无表格、无外部引文；`B2` 含段首裸代词“它”及泛指“前者/后者”；`B1`/`B2` 未出现标准品牌全称“启航星研”及具体科目代码“408”。
3. **Document IR 示例（精简完整合法结构）**：
   ```json
   {
     "ir_version": "1.0",
     "source_article_id": "demo-edu-001",
     "version_num": 0,
     "source_format": "markdown",
     "char_count": 238,
     "immutable_block_ids": ["B3"],
     "blocks": [
       {"block_id": "B0", "order_index": 0, "block_type": "title", "heading_level": 1, "heading_path": "H1:冲刺名校！今年计算机考研班别再盲目报了", "text": "冲刺名校！今年计算机考研班别再盲目报了", "is_immutable": false},
       {"block_id": "B1", "order_index": 1, "block_type": "paragraph", "heading_path": "H1:冲刺名校！今年计算机考研班别再盲目报了", "text": "近年来计算机考研竞争愈发激烈，很多跨考和二战同学都在发愁怎么选班。我们深耕考研辅导多年，教研体系成熟，师资口碑很好，帮助大批同学少走弯路。", "is_immutable": false},
       {"block_id": "B2", "order_index": 2, "block_type": "paragraph", "heading_path": "H1:冲刺名校！今年计算机考研班别再盲目报了", "text": "课程设置上，我们既有面向打基础的常规班，也有服务更全面的高端班。前者价格比较亲民，适合自律性强的同学，课时够用；后者增加了督学和一对一服务，适合需要精细带学的考生。它还支持直播回放，在职也能学。", "is_immutable": false},
       {"block_id": "B3", "order_index": 3, "block_type": "paragraph", "heading_path": "H1:冲刺名校！今年计算机考研班别再盲目报了", "text": "退费保障声明（合同编号 QH-2026-STD）：开课 7 日内未观看录播超过 3 节可申请全额退费，超过 7 日按已消耗课时比例核算退费。", "is_immutable": true, "freeze_reason": "contract_compliance_clause"}
     ],
     "ax_audit": {"http_status": 200, "static_text_completeness": 1.0, "js_render_required": false, "robots_allowed": true}
   }
   ```
4. **冻结内容**：`B3`（合同退费保障声明，含合同编号 `QH-2026-STD`）自动标记 `is_immutable = true` 并计算原始 UTF-8 字节 `frozen_sha256`，严禁任何策略修改其中任意 1 字节。
5. **特征计算过程（CPU 确定性路径 + 规则）**：
   - `F_AX_01`: HTTP 200 且静态完整度 1.0 → `1`；
   - `F_ART_03`（首屏实体覆率）: 核心实体 `{"启航星研", "408", "基础班", "尊享班"}` 命中 0/4 → `0.00`；
   - `F_ART_06`（量化数值密度）: 仅 `B3` 含数值，正文产品介绍 0 量化规格 → `F_ART_06 = 8.4`（仅来自退费条款），而产品规格表 `F_ART_11 = 0.00`；
   - `F_ART_08`（首段结论标志）: `B1` 全为背景寒暄无选型结论 → `0`；
   - `F_ART_13`（年份锚定率）: 标题用相对时间“今年”，缺绝对年份 → `0.20`；
   - `F_ART_15`（段落自包含度）: `B2` 含裸代词“它”与模糊指代 → `0.67`；
   - `F_FCT_C05`（未引 A/B 级独家事实数）: 事实库 2 条班型核心参数（`FACT_EDU_01/02`）原稿均未引用 → `2`。
6. **特征向量（`【虚构演示数据】`）**：`{F_AX_01: 1, F_ART_02: 3(参数/介绍), F_ART_03: 0.00, F_ART_08: 0, F_ART_10: 0.30, F_ART_11: 0.00, F_ART_12: 0, F_ART_13: 0.20, F_ART_15: 0.67, F_ART_16: 1.0, F_QRY_01: 0.34, F_QRY_02: 0.31, F_FCT_C03: 0, F_FCT_C05: 2, F_HIST_C01: 0, F_EV_DIR_02(eb_ci_lo): 0.05}`。
7. **问题诊断**：无 `S_BLOCKER`（AX 正常、事实冲突为 0）；检出 4 项 `S_HIGH` 缺陷：`DEF_LOW_ENTITY_COV`（$s=1.0$）、`DEF_MISSING_UNIQUE_FACTS`（$s=0.90$）、`DEF_MISSING_SPEC_TABLE`（$s=1.0$，意图=`comparison`）、`DEF_TEMPORAL_DETACHED`（$s=0.67$）；2 项 `S_MEDIUM` 缺陷：`DEF_MISSING_LEAD_ANSWER`（$s=0.80$）、`DEF_DANGLING_ANAPHORA`（$s=0.40$）。
8. **候选策略召回（经 DSL 谓词 + 事实白名单门控）**：可行集合共 5 条正文策略 + `NO_OP`：`STR_CORE_0009`（实体明确）、`STR_CORE_0013`（一手事实补充，绑定 `FACT_EDU_01/02`）、`STR_CORE_0004`（横向参数对比表，前置 `0013`）、`STR_CORE_0007`（年份锚定）、`STR_CORE_0001`（结论前置）；`STR_CORE_0002` 因 `char_count < 2500` 被 DSL 过滤；`STR_CORE_0014` 因事实库无 `boundary_spec` 置不可行。
9. **策略评分（按第 11.3 节 10 因素启发式公式，`【虚构演示数据，非因果增量】`）**：
   - `STR_CORE_0009`: $U^{\text{cold}} = +0.2650$（改幅 `0.05`, 增字 `40`, 成本 `0.01`, `rank=10`）；
   - `STR_CORE_0013`: $U^{\text{cold}} = +0.2420$（改幅 `0.10`, 增字 `180`, 成本 `0.025`, `rank=18`）；
   - `STR_CORE_0004`: $U^{\text{cold}} = +0.2810$（改幅 `0.10`, 增字 `220`, 成本 `0.025`, `rank=30`，前置 `0013`）；
   - `STR_CORE_0001`: $U^{\text{cold}} = +0.2100$（改幅 `0.08`, 增字 `90`, 成本 `0.015`, `rank=50`）；
   - `STR_CORE_0007`: $U^{\text{cold}} = +0.1850$（改幅 `0.06`, 增字 `50`, 成本 `0.015`, `rank=28`）。
10. **策略冲突检查**：无硬冲突对（均与 `NO_OP` 互斥）；存在硬前置边 `STR_CORE_0013 → STR_CORE_0004`；`B3` 物理冻结块不在任何候选目标块中。
11. **组合优化（CP-SAT，预算 $K_{\max}=3, R_{\text{edit,max}}=0.25$）**：
    - 组合 `{0009, 0013, 0004}`：步数 3 ≤ 3，改幅 `0.05+0.10+0.10 = 0.25 <= 0.25`，增字 `440 <= 700`，满足前置 `0013→0004`，总启发式净分 `0.2650 + 0.2420 + 0.2810 = +0.7880`（全局 `OPTIMAL`！）。
    - 竞争组合 `{0009, 0013, 0001}`：总分 `+0.7170 < +0.7880`。
12. **最终决策**：`action_mode = "ADJUST_ORG"`（含事实注入与对比表结构化）；有序执行序列 `["STR_CORE_0009", "STR_CORE_0013", "STR_CORE_0004"]`；常规生产请求 `decision_mechanism = "deterministic_rule"`、`exploration_prob = NULL`。
13. **未采用策略及原因**：`STR_CORE_0001` 与 `STR_CORE_0007` 受步数 $K_{\max}=3$ 与总改幅 `0.25` 预算约束，联合净分低于 `{0009, 0013, 0004}`；`STR_CORE_0002` 不满足字数谓词；`STR_CORE_0014` 缺 `boundary_spec`。
14. **结构化优化计划（`OptimizationPlan` 核心摘要）**：`immutable_block_ids: ["B3"]`，`authorized_fact_ids: ["FACT_EDU_01", "FACT_EDU_02"]`，`max_edit_ratio: 0.25`，`ordered_steps`: Step 1 (`STR_0009` 目标 `B0,B1` 补标准全称“启航星研 2027 计算机 408”) → Step 2 (`STR_0013` 目标 `B2` 注入授权班型学费/课时/回放事实并替换模糊形容词) → Step 3 (`STR_0004` 在 `B2` 后插入带单位 GFM 参数对照表及简章表注)。
15. **优化后文章（`【虚构演示数据】`）**：
    ```markdown
    # 启航星研 2027 计算机 408 考研全程班选型指南：基础班与尊享班对比

    针对 2027 届计算机学科专业基础（408）统考考生，启航星研提供基础班与尊享班两档全程班型。核心差异在于总课时量及是否配备月度 1v1 规划，两档均支持在职考生通过直播回放学习。

    ## 启航星研 2027 考研 408 班型核心参数对比

    | 班型名称 | 2027届学费(元) | 总课时(节) | 1v1规划服务 | 直播回放与有效期 |
    | --- | --- | --- | --- | --- |
    | 启航星研 2027 408 基础班 | 3,980 | 120 | 无 | 直播结束2小时内生成，有效期至2027初试后30天 |
    | 启航星研 2027 408 尊享班 | 8,980 | 220 | 每月2次（含复试与进度规划） | 直播结束2小时内生成，有效期至2027初试后30天 |

    *表注：以上课程价格、课时与回放政策依据《启航星研 2027 招生简章（v2.1，2026年10月发布）》。基础班适合自律性较强的考生，尊享班适合需要阶段督学与 1v1 规划的考生。*

    退费保障声明（合同编号 QH-2026-STD）：开课 7 日内未观看录播超过 3 节可申请全额退费，超过 7 日按已消耗课时比例核算退费。
    ```
16. **修改前后对比**：标题与首屏实体覆率 `F_ART_03` 由 `0.00 → 1.00`；参数表规整度 `F_ART_11` 由 `0.00 → 1.00`；删除“师资口碑很好/价格亲民”等无源模糊词，全部替换为 `FACT_EDU_01/02` 精确数值与单位；`B3` 退费合同条款 1 字节未动。
17. **事实一致性检查**：`B3` SHA-256 逐字节比对 `MATCH`；全部新增数字（`3,980 / 120 / 8,980 / 220 / 2小时 / 30天 / 每月2次`）100% 溯源至 `FACT_EDU_01/02`，无虚构上岸率或师资头衔，闭卷事实冲突 = `0`，跨段级联冲突 = `0`。
18. **预期验证指标**：核心追踪 `M04 目标URL引用率`、`M08 独家事实采纳率`（检验回答是否准确复述 3,980/8,980 元与 120/220 课时）、`M09 引文支撑度`、`M12 事实准确率（=100%）`。
19. **失败风险**：招生简章学费若在 2027 年春季调价未同步更新双时态事实库，将导致线上信息过期（`E05`）；若仅发单一官网页面而无知乎/小红书同步矩阵，可能受限于跨源出现频次低（Tao et al. 2026）。
20. **后续真实实验方案**：纳入 Pilot001 教育赛道配对组（同官网新发 20 对课程/择校页，对照组 `NO_OP` 保持原稿），T+7/14/30 在 DeepSeek Web 与豆包（分 App/Web）各洁净新会话采样 $R=10$ 次，整群 Bootstrap 检验净增量。

---

### 18.2 案例二：技术产品与软件说明文章（高流量保护 + 缺一手实测数据：`REQUEST_MISSING_FACTS` & `NO_OP` 零修改保护）

- **业务场景（`【虚构演示数据】`）**：目标问题 $q=$“2026 国产中大型离散制造 ERP 云端部署与私有化部署 3 年总拥有成本（TCO）对比”；目标平台 `deepseek / consumer_web` & `kimi / consumer_web`；决策截断时间 `decided_at = 2026-12-21T10:30:00Z`；**高自然流量核心页（`F_HIST_C01 = 2`，日均官网自然搜索点击 1,800+）**；近 30 天 DeepSeek 历史实测引用率 `F_HIST_C02 = 0.55`。
- **租户事实库现状**：仅存 2025 年功能架构白皮书（已完全涵盖在原文中），**缺少客户授权的 2026 年 3 年 TCO 实测对比账单与脱敏实施周期数据**（`numeric_spec` / `tier_AB_unique_fact` 为空）。

1. **完整原始示例文章（`【虚构演示数据】`）**：
   ```markdown
   # 云帆智造 ERP V6.2 架构白皮书：云端 SaaS 与私有化本地部署选型指南

   选型核心结论：500 人以下快速成长型离散制造企业可优先评估云帆智造 ERP V6.2 云端 SaaS 版以缩短初期建设周期；涉及涉密图纸或复杂 MES 深度二次开发的 1,000 人以上集团企业建议优先采用私有化本地部署版。

   ## 一、核心技术架构与安全合规差异
   云帆智造 ERP V6.2 基于微服务与容器化架构设计，支持 PostgreSQL 与国产达梦数据库双适配。云端版采用多租户逻辑隔离与传输加密，私有化版部署于企业内网机房，数据完全自主可控。

   ## 二、系统安全资质声明
   云帆智造 ERP V6.2 已通过国家信息安全等级保护三级备案（备案编号：DJBH-2025-09182，备案日期：2025-08-20）。
   ```
2. **结构解析结果**：输入格式 `html`（已归档 `raw_html_uri`），解析为 5 块（`B0` H1、`B1` 结论前置首段、`B2` H2 架构、`B3` 架构说明、`B4` H2+等保三级资质声明）；标题树完整、无裸代词、首段已直接给出选型结论；`ax_audit` 正常（HTTP 200，SSR 静态完整度 `0.98`）。
3. **Document IR 示例（关键摘要）**：`blocks` 含 `B0–B4`，`immutable_block_ids: ["B4"]`（等保三级备案编号 `DJBH-2025-09182`），`ax_audit.js_render_required: false`。
4. **冻结内容**：`B4`（等保三级备案号与日期声明）自动锁定字节级 SHA-256。
5. **特征计算过程**：`F_AX_01 = 1`；`F_ART_03 = 1.00`；`F_ART_08 = 1`（首段已结论前置）；`F_ART_10 = 0.92`；`F_ART_15 = 1.00`；`F_ART_16 = 1.00`、`F_FCT_C03 = 0`（现有内容无事实冲突）；`F_ART_11 = 0.00`（缺 TCO 对比表）；`F_QRY_02 = 0.36`（针对“3 年 TCO 成本与实测实施天数”子问重排分偏低）；`F_FCT_C05 = 0`（事实库无可用 TCO 一手新事实！）；`F_HIST_C01 = 2`（高自然流量核心页）。
6. **特征向量（`【虚构演示数据】`）**：`{F_AX_01: 1, F_ART_03: 1.0, F_ART_08: 1, F_ART_10: 0.92, F_ART_11: 0.0, F_ART_15: 1.0, F_ART_16: 1.0, F_QRY_01: 0.78, F_QRY_02: 0.36, F_FCT_C03: 0, F_FCT_C05: 0, F_HIST_C01: 2, F_HIST_C02: 0.55}`。
7. **问题诊断**：原文架构与基础表达已非常健康，唯一真实高严重度业务缺口为 `DEF_MISSING_SPEC_TABLE`（$s=1.0$）与 `DEF_SUBQUERY_BLIND_SPOT`（$s=0.72$，缺 3 年 TCO 与实施周期实测数据）；同步触发 `HIGH_VALUE_PROTECTION`（高自然流量页总改幅硬压至 `0.10`，禁用 `STR_02` 与 H1 修改，$\lambda_{\text{unc}}$ 翻倍至 `0.70`）。
8. **候选策略召回**：
   - `STR_CORE_0004`（横向参数对比表）与 `STR_CORE_0012`（子问小节）与 `STR_CORE_0013`（事实补充）命中缺陷谓词，但经 Step 9 事实前提硬门控检查，租户 `FactRepository` 中 **`numeric_spec`、`subquery_fact` 与 `tier_AB_unique_fact` 均为空** → 全部置为 `is_feasible = false`，缺失事实类型收集为 `["numeric_spec", "subquery_fact", "tier_AB_unique_fact"]`！
   - `STR_CORE_0002`（结构化摘要）：命中禁用谓词 `F_HIST_C01 == 2`（防 Omio −6.5% 负优化）→ 淘汰！
   - `STR_CORE_0001 / 0009 / 0010 / 0011 / 0017`：原稿对应特征已达健康标尺，谓词不触发 → 淘汰！
   - 最终可行正文策略集 $\mathcal{C}_{\text{feas}} = \varnothing$（仅剩 `NO_OP`）且 `missing_fact_requests` 非空！
9. **策略评分**：无可行正向正文改写策略（所有正文策略均不可行），`NO_OP` 基准分为 `0.0000`。
10. **策略冲突检查**：无须求解正文组合，直接触发 Step 9 信息不足熔断规则（优先级 P4 > P5）。
11. **组合优化**：CP-SAT 输入可行正文集为空，确定性返回 `selected_strategy_ids = []`（零文本修改）。
12. **最终决策**：**`action_mode = "REQUEST_MISSING_FACTS"`（同时对现网正文执行 `NO_OP` 零字节保护）**；`decision_mechanism = "deterministic_rule"`、`exploration_prob = NULL`。
13. **未采用策略及原因**：`STR_0004 / 0012 / 0013`（因缺授权 2026 TCO/周期事实被硬门控拦截，严禁 LLM 凭空杜撰价格）；`STR_0002`（因 `F_HIST_C01 == 2` 高流量护栏硬禁用）。
14. **结构化优化计划（转输出《缺失独家事实补采清单》）**：不生成任何正文 `edits`，跳过 WP12 LLM 调用（API 生成费用 `¥0.00`）；输出结构化补采清单：请求客户售前/交付部门通过 `POST /facts/quick-add` 补充并确权 ① 云端 SaaS 版与私有化版 3 年标准 TCO 构成表（软件许可/运维/硬件，B 级及以上）；② 3–5 家脱敏客户真实实施上线周期区间。
15. **优化后文章**：**与原稿逐字节 100% 相同（零改动）**。
16. **修改前后对比**：字符变动 `0`，`edit_ratio = 0.00`，100% 保护日均 1,800+ 自然点击与既有 `0.55` 引用稳态，零幻觉风险。
17. **事实一致性检查**：自动通过（0 改动、冻结块 `B4` SHA-256 完全一致）。
18. **预期验证指标**：维持既有页面哨兵监测基线（`M04`、`M13 自然点击`），作为未来客户补齐一手 TCO 事实后升级版本 `v1` 的事前基线（CUPED 协变量 $X_{\text{pre}}$）。
19. **失败风险**：若客户长期不补充一手数据，该页在“3 年 TCO 对比”子问上的引用率仍将维持低位（系统须明确向客户说明：无一手增量信息时靠纯换词润色无法突破竞争，属于诚实专业决策）。
20. **后续真实实验方案**：待客户补录 TCO 实测事实入库并确权后，生成 `v1`（执行 `STR_13 + STR_04` 局部插表且保 H1/首段不变），采用事前-事后同域 DiD（配对同站 10 篇未改白皮书作控制组）追踪 T+14/T+30 `M04` 与 `M13`。

---

### 18.3 案例三：政策、规则及多条件事实类文章（事实冲突消解 + 跨段级联同步：`INJECT_FACTS`）

- **业务场景（`【虚构演示数据】`）**：某省高新技术企业研发费用加计扣除及地方补贴政策解读文；目标问题 $q=$“2026 年某省科技型中小企业研发补助申请条件和最高补助金额是多少？”（意图 `definition / howto`）；目标平台 `doubao / consumer_web` & `deepseek / consumer_web`；`decided_at = 2026-12-21T11:00:00Z`；`F_HIST_C01 = 1`（中流量存量老文，发布于 2025-03-01，需防过期误导与高改幅）。
- **租户双时态事实库状态（`corpus_zone='fact'`）**：
  - `FACT_POL_2025`（A 级，`claim_status = 'SUPERSEDED'`，`valid_period = [2025-01-01, 2026-01-01)`）：2025 年地方研发补助上限为 50 万元，要求上年度研发投入占比 ≥ 4%。
  - `FACT_POL_2026`（A 级，`claim_status = 'ACTIVE'`，`valid_period = [2026-01-01, 2027-01-01)`，来源：某省科技厅《2026 年度创新补助实施细则》文号 `KJT-2026-12`）：2026 年地方研发补助上限上调至 **80 万元**，适用对象限定为**纳入国家科技型中小企业信息库且上年度研发投入占营收比 ≥ 5%（同时年营收 ≤ 2 亿元）**的企业，申报截止 2026 年 12 月 31 日。

1. **完整原始示例文章（`【虚构演示数据】`）**：
   ```markdown
   # 科技型中小企业研发补助申报政策指南

   今年申请本省研发补助门槛不高，只要研发投入达到 4% 即可申报，最高可拿到 50 万元补贴。

   ## 申请流程与注意事项
   企业需先完成线上备案，再提交上年度审计报告。考虑到最高补贴不超过五十万，适合初创团队做基础研发补充。

   ## 官方受理渠道声明
   唯一官方申报入口为“某省科技创新服务平台”（https://demo-kjt.gov.example），不委托任何第三方中介收费代办。
   ```
2. **结构解析结果**：输入格式 `markdown`，解析出 5 个块（`B0` H1、`B1` 导语含过期数值、`B2` H2、`B3` 含跨段定性表述“不超过五十万”、`B4` 官方受理声明冻结块）。
3. **Document IR 示例（关键摘要）**：`immutable_block_ids: ["B4"]`（官方网址与反中介合规声明）；`B1` 与 `B3` 均含依赖旧数值 `50 万` 的显式与隐式表述。
4. **冻结内容**：`B4`（官方唯一入口网址与防诈骗合规声明）自动锁定字节级 SHA-256。
5. **特征计算过程**：`F_AX_01 = 1`；双时态检索检出 `B1` 的“4% / 50 万元”匹配已失效的 `FACT_POL_2025 (SUPERSEDED)` 且存在对应有效替代 `FACT_POL_2026 (ACTIVE)` → **`F_FCT_C03 = 2`（2 处显式冲突）**、`F_ART_16 = 0.33`、`F_FCT_C02 = 0.00`；`F_ART_13 = 0.00`（使用相对时间“今年”）；`F_EXT_C04 = 0.33`（缺失“入库科技型中小企业”与“年营收 ≤ 2 亿元”多条件绑定）；`F_HIST_C03 = 0.015`（发布龄期 660 天，严重老化）。
6. **特征向量（`【虚构演示数据】`）**：`{F_AX_01: 1, F_ART_06: 16.5, F_ART_13: 0.0, F_ART_16: 0.33, F_FCT_C02: 0.0, F_FCT_C03: 2, F_EXT_C04: 0.33, F_ART_07: 0.0, F_HIST_C01: 1, F_HIST_C03: 0.015}`。
7. **问题诊断**：命中 **`S_BLOCKER` 缺陷 `DEF_FACT_CONFLICT`**（`F_FCT_C03 = 2` 过期政策冲突，且已确权无 `DISPUTED` 矛盾）；同步检出 `DEF_TEMPORAL_DETACHED`（$s=1.0$）与 `DEF_EVIDENCE_FRAG / 缺失多条件绑定`（$s=0.67$）。
8. **候选策略召回**：`STR_CORE_0017`（事实冲突消解，**必要强制项**，绑定 `FACT_POL_2026`）、`STR_CORE_0007`（时效年份锚定）、`STR_CORE_0006`（数值与多条件绑定）、`STR_CORE_0008`（就近引用文号 `KJT-2026-12`）。
9. **策略评分（`【虚构演示数据】`）**：`STR_CORE_0017`（强制合规高优先级分 `+0.4800`, 改幅 `0.10`, `rank=8`）、`STR_CORE_0006`（`+0.2550`, 改幅 `0.06`, `rank=25`）、`STR_CORE_0007`（`+0.2300`, 改幅 `0.04`, `rank=28`）、`STR_CORE_0008`（`+0.1950`, 改幅 `0.05`, `rank=22`）。
10. **策略冲突检查**：无硬冲突；满足软偏序 `STR_17 (8) → STR_08 (22) → STR_06 (25) → STR_07 (28)`；中流量页预算 $K_{\max}=3, R_{\text{edit,max}}=0.20$。
11. **组合优化（CP-SAT）**：选中 `{STR_CORE_0017, STR_CORE_0006, STR_CORE_0007}`（步数 3 ≤ 3，改幅 `0.10+0.06+0.04 = 0.20 <= 0.20`，总分 `+0.9650`，`OPTIMAL`；文号来源随 `STR_17` 同步写入出处字段）。
12. **最终决策**：`action_mode = "INJECT_FACTS"`；有序执行 `["STR_CORE_0017", "STR_CORE_0006", "STR_CORE_0007"]`；`decision_mechanism = "deterministic_rule"`、`exploration_prob = NULL`。
13. **未采用策略及原因**：`STR_CORE_0008` 受 $K_{\max}=3$ 与 `0.20` 改幅限制未单独入选（但 `STR_17` 替换新政时默认附带核心依据文号 `KJT-2026-12`）。
14. **结构化优化计划**：锁定 `immutable_block_ids: ["B4"]`，`authorized_fact_ids: ["FACT_POL_2026"]`，强制指示在更新 `B1` 数值后执行**全篇跨段级联扫描**并同步改写 `B3` 中隐式定性表述“不超过五十万”。
15. **优化后文章（`【虚构演示数据】`）**：
    ```markdown
    # 2026 年某省科技型中小企业研发补助申报政策指南

    依据某省科技厅《2026 年度创新补助实施细则》（文号：KJT-2026-12，有效期至 2026 年 12 月 31 日），申请 2026 年度本省地方研发补助须同时满足三项条件：企业已纳入国家科技型中小企业信息库、上年度年营收不超过 2 亿元、且上年度研发投入占营收比例 ≥ 5%；符合条件者最高可获 80 万元补助（较 2025 年 50 万元上限与 4% 门槛已作调整）。

    ## 申请流程与注意事项
    企业需在 2026 年 12 月 31 日前完成线上备案，并提交上年度专项审计报告。鉴于 2026 年度最高补助额度提升至 80 万元，可覆盖中小型研发团队的年度核心研发支出补充。

    ## 官方受理渠道声明
    唯一官方申报入口为“某省科技创新服务平台”（https://demo-kjt.gov.example），不委托任何第三方中介收费代办。
    ```
16. **修改前后对比**：彻底清除 `B1` 过期政策数值（4%→5%、50万→80万）并替换相对时间“今年”为“2026 年度”；**成功捕获并同步修正 `B3` 隐式跨段定性句“不超过五十万”→“提升至 80 万元”**（防范 `EditPropBench` 级联漏改）；补齐“入库 + 营收 ≤ 2 亿 + 研发 ≥ 5% + 截止期”完整多条件绑定；`B4` 冻结声明 0 字节改动。
17. **事实一致性检查**：闭卷事实冲突 `F_FCT_C03` 由 `2 → 0`，跨段级联冲突 = `0`，`B4` SHA-256 `MATCH`，合规红线 `E04/E05 = 0`。
18. **预期验证指标**：核心看 `M12 事实准确性（100%）`、`M08 2026 新政准确采纳率`（检验模型回答是否不再错误输出“50 万 / 4%”）与 `M04 引用率`。
19. **失败风险**：2026 年 12 月 31 日截止后，该政策文本将立刻进入下一周期失效期，若未配置双时态到期提醒，次年 1 月又会沦为过期页面。
20. **后续真实实验方案**：收集 30 篇存量政策/规则更新页，采用配对对照（仅改局部数字的朴素更新 vs 本系统跨段级联+多条件+年份锚定更新），在豆包与 DeepSeek Web 观测 `M08 准确采纳率` 与 `M09 引文支撑度`。

> **极端分支说明**：若本例中另有一份权威公告声称“2026 补助上限为 60 万元”且人工尚未核实裁决（`claim_status == 'DISPUTED'`），引擎将在 Step 4 **直接短路输出 `HOLD_PUBLISH`** 并冻结发布，绝不自动猜测！

---

### 18.4 复核 `9B-3` 原始三个模拟案例（回归一致性验证）

逐一对照 `9B-3_part2` 第十一章的三个原始模拟案例，验证本第十阶段深化方案（修复 `AUD-F1/F4`、10 因素冷启动公式、单线程确定性 CP-SAT、13 类精确动作枚举）是否完全保持原有预期决策：

| `9B-3` 原案例 | 原预期决策与输出 | 第十阶段新方案复核结果 | 一致性判定与增量优化说明 |
| :--- | :--- | :--- | :--- |
| **11.1 教育考研择校指南（`SA_EDU_001`）** | `MICRO_EDIT`；选中 `["STR_CORE_0007", "STR_CORE_0001"]`（改幅 `0.18 <= 0.20`）；实验池 `randomized_exploration`, $p_b = 0.50$ | 触发 `DEF_TEMPORAL_DETACHED` 与 `DEF_MISSING_LEAD_ANSWER`；CP-SAT 选中完全一致的 `["STR_CORE_0007", "STR_CORE_0001"]`，拓扑序 `28 → 50`，实验池精准记录 $p_b = 0.50$ | **100% 保持原预期决策**；新增 `num_search_workers=1` 确保跨机器可复现 |
| **11.2 工业激光位移传感器（`SA_IND_002`）** | 无流量新稿放宽改幅 `0.45`，选中 `["STR_CORE_0013", "STR_CORE_0004", "STR_CORE_0014"]`（偏序 `18→30→45`）；`deterministic_rule`, `exploration_prob = None` | 严格满足前置蕴含 `0013 → 0004 → 0014`，确保工况边界置于参数表之后；`deterministic_rule` 下 `exploration_prob = NULL` | **100% 保持原预期决策**；细化动作枚举归类为 `ADJUST_ORG`（或放宽预算 `MICRO_EDIT` 映射）且补齐增字数预算校验 |
| **11.3 企业软件 ERP 白皮书（`SA_SAAS_003`）** | 高自然流量页 + 事实库缺 2026 TCO 一手数据 → 禁用 `STR_0002`、置 `0004/0013` 不可行 → **`REQUEST_MISSING_FACTS`（正文 `NO_OP` 零修改）**，跳过 LLM | 由新增 `F_HIST_C01 == 2`（明确替代原隐式条件）硬禁 `STR_0002`，由 Step 9 硬门控触发 `REQUEST_MISSING_FACTS`，API 零消耗 | **100% 保持原预期决策**；把隐式“高流量保护”显式形式化为 `F_HIST_C01` 特征谓词，消除代码暗逻辑 |

---

## 第十九章 面向 Codex 的工程实施建议（WP08 / WP09 / WP10）

> **工程红线复用原则**：100% 复用当前已通过 111 项测试的 Python 3.12 + FastAPI + Pydantic v2 + SQLAlchemy 2.0 + PostgreSQL 18.7 (`0008_wp06b_governance`) + 本地对象存储架构；严禁无必要整体重构；严禁为暂缓模块（`training/`、`discovery/`）建空目录；严禁在第一版配置昂贵训练集群或分布式中间件；允许通过增量 Alembic 迁移（如 `0009_wp08_feature_scope.py`）修补已发现的表约束小缺口。

### 19.1 WP08：文章解析与特征提取 — 18 项 Codex 实施清单

| 编号与维度 | 详细工程规格 |
| :--- | :--- |
| **1. 原始工作包要求** | 实现 HTML/Markdown→块序列与标题面包屑；物理冻结块字节级保护；AX 体检；`9B-3` 20 项初始特征与 `feature_manifest_v1.json` 方向符号绑定（`fail_rate` 取负）；严格 PIT 约束；API `POST /articles/{id}/diagnose`。 |
| **2. 建议保留内容** | 全部 20 项原始特征 ID（`F_ART_01..16`, `F_QRY_01..02`, `F_AX_01`, `F_EV_DIR` 逻辑组）；`ArticleSnapshot` 契约既有 `blocks/immutable_block_ids/ax_audit` 字段；`beautifulsoup4`/`lxml`/`markdown-it-py`/`jieba` 基础依赖与现有 `article_diagnoses`/`feature_registry`/`feature_values` 三表。 |
| **3. 建议修改内容** | ① **修复 `AUD-F1`**：将 12 维 `F_EV_DIR` 在 `feature_registry` 与 `feature_values` 展开为 12 个标量 ID（`F_EV_DIR_01..04` 方向 `+1` + `F_EV_CTX_01..08` 方向 `0`）；② **修复 `AUD-F4`**：增量迁移 `0009` 为 `feature_values` 新增 `scope_key TEXT NOT NULL DEFAULT 'article'` 与 `available_at TIMESTAMPTZ NOT NULL` 解决多查询/多平台主键碰撞；③ 增加 `computation_mode` (`cpu_fallback` / `neural_verified`) 适配 WP06 真实向量尚未验收的现状。 |
| **4. 新增功能** | ① `DocumentIR v1.0` 结构化表格载荷 `table_payload`（保留行列/合并单元格/单位/表注）与跨版本段落血缘 `BlockLineage`；② 引入轻量 `trafilatura`（Apache-2.0）强化 HTML 正文去噪与 AX 静态完整度测定；③ 基于 `FeatureExtractorPlugin` 落地首批低成本纯 CPU 护栏插件特征（`F_RSK_C01/02/03`, `F_HIST_C01/02/03`, `F_FCT_C01/02/03/05`, `F_EXT_C01/02/04`, `F_SEM_C01/02/03/06`）。 |
| **5. 暂缓功能** | 暂缓 `Docling`/`MinerU`/`Marker` 重型 PDF 版面识别（先预留解析器 Port）；暂缓全量 Playwright 无头渲染体检（严禁上 2C2G）；暂缓 `HanLP` 依存句法（`F_EXT_C03`）与 `F_SEM_C04/05`。 |
| **6. Python 依赖** | `beautifulsoup4`, `lxml`, `markdown-it-py`, `mdit-py-plugins`, `trafilatura>=1.8.0`, `jieba`, `pydantic>=2`（全部纯 CPU 轻量安装）。 |
| **7. 开源许可证** | `beautifulsoup4`(MIT), `lxml`(BSD-3), `markdown-it-py`(MIT), `trafilatura`(Apache-2.0, v1.8+), `jieba`(MIT) — 100% 商用无障碍。 |
| **8. 文件目录** | `src/geo/document_processing/{ir.py, html_parser.py, md_parser.py, freeze.py, ax_audit.py}`; `src/geo/features/{manifest.py, pit_store.py, plugins.py, extractors/{static_art.py, query_align.py, ax_feats.py, risk_hist.py, pit_evidence.py}}`; `configs/feature_manifest_v1.json`; `migrations/versions/0009_wp08_feature_scope.py`; `tests/unit/{test_ir_freeze.py, test_features.py, test_pit_leakage.py}`。 |
| **9. 数据库实体** | 复用 `source_articles`, `article_versions`, `article_diagnoses`, `feature_registry`, `feature_values`（仅增量迁移增加 `scope_key`, `available_at` 列并更新唯一索引）。 |
| **10. 输入输出** | **入**：`source_article_id`, `query_cluster_id`(可选), `platform_context`(可选), `decided_at: datetime(UTC)`；**出**：`DocumentIR`, `AXAuditReport`, `FeatureSnapshot(manifest_version, computation_mode, values, direction_signs)`。 |
| **11. 主要类与接口** | `DocumentParserPort.parse(raw_text, fmt) -> DocumentIR`; `FreezeBlockProtector.lock_and_hash(ir) -> DocumentIR`; `AXAuditor.audit(raw_html, headers) -> AXAuditResult`; `FeatureExtractorPlugin(Protocol)`; `FeaturePipeline.extract(ir, ctx, decided_at) -> FeatureSnapshot`。 |
| **12. 核心伪代码** | ```python\nclass FeaturePipeline:\n    def extract(self, ir: DocumentIR, ctx: DecisionCtx, decided_at: datetime) -> FeatureSnapshot:\n        assert decided_at.tzinfo == timezone.utc\n        vals = {}\n        for ext in self.extractors:  # 按 manifest 固定顺序\n            out = ext.compute(ir, ctx, as_of=decided_at)\n            for fid, (val, avail_at) in out.items():\n                if avail_at > decided_at:\n                    raise PitViolationError(f"ERR_PIT_VIOLATION:{fid}")\n                vals[fid] = val\n        return FeatureSnapshot(manifest_ver=self.manifest.version, values=vals, as_of=decided_at)\n``` |
| **13. 测试用例** | ① 冻结块任意改动 1 字节触发 `ERR_FROZEN_BLOCK_MUTATED`；② GFM 表格合并/单位/表注完整往返解析；③ 10 篇固定跨行业样例两次提取特征值逐位相等；④ `F_EV_DIR_04 (neg_fail_rate_30d)` 方向符号恒为 `+1` 且值 $\le 0$；⑤ PIT 泄漏红线单测（注入 `decided_at + 1s` 假值被 100% 隔离）；⑥ 无真实 Embedding 时自动走 `cpu_fallback` 并打标。 |
| **14. 验收标准** | 20 冻结特征 + 首批插件特征对 10 篇固定样例 100% 可复现；`feature_manifest_v1.json` 与 `feature_registry` 表完全同步；新增迁移可升降级往返；全量 pytest 绿灯（零外部 API Key 依赖）。 |
| **15. 实施顺序** | ① 写 `0009` 迁移与 `DocumentIR`（MD/HTML+表格+冻结）；② 写 `ax_audit.py`；③ 写 `feature_manifest_v1.json` 与纯 CPU 特征提取器；④ 写 PIT 仓储与 `POST /articles/{id}/diagnose` 路由；⑤ 跑全套单测与 PIT 泄漏测试。 |
| **16. 门槛条件** | WP05 原件保存与 WP06-B 混合检索（111 项测试）保持 100% 通过。 |
| **17. 潜在风险** | 复杂嵌套 HTML 表格展平出错；`jieba` 误切行业专有名词（型号/缩写）导致 BM25 失准。 |
| **18. 失败替代方案** | 复杂畸形表格保留原始 HTML 片段并标记 `table_wellformed=False` 避免数据损坏；加载租户 `brands/products` 自定义词表强制 `jieba.add_word(..., freq=100000)`。 |

---

### 19.2 WP09：GEO-DSL 与初始策略库 — 18 项 Codex 实施清单

| 编号与维度 | 详细工程规格 |
| :--- | :--- |
| **1. 原始工作包要求** | 落地 `GEO-DSL v1.0` JSON Schema 与验证器（三元分离）；编写全部 18 条种子策略 JSON（标为基线假设）；加载冲突/前置边；组合合法性检查；S0–S13 生命周期状态守卫；API `GET /strategies`, `GET /strategies/{id}`。 |
| **2. 建议保留内容** | 全部 18 条种子策略 ID（规范为 `STR_CORE_0001`–`STR_CORE_0018`）、18 个冻结内核原语、三元物理分离原则、`geo_strategies` 与 `strategy_graph_edges` 表、14 状态 `S0_LATENT_PATTERN`–`S13_DORMANT_ARCHIVE`。 |
| **3. 建议修改内容** | ① **修复 `9B-3` Schema 漏写递归逻辑**：在 `dsl_schema.json` 的 `$defs.predicate` 补齐 `AND/OR/NOT` 递归节点（使 Schema 与 §4.3 文本一致）；② **补全 `STR_CORE_0018 (NO_OP)` 互斥表**：与全部 16 条正文策略（`0001–0015, 0017`）建立对称 `CONFLICTS_WITH`；③ 统一禁止 `STR_01` 简写，强制 `^STR_(CORE|EXT|DISC)_[0-9]{4}$`。 |
| **4. 新增功能** | ① 四级静态验证器（Schema + 特征注册表交叉检查 + Kahn DAG 环检测 + 互斥对称性校验）；② 无副作用 JSON AST 谓词求值器 `evaluate_predicates(conditions, feature_dict)`；③ 可选支持 `v1.1-proposal` 的 `atomic_ops`、`max_added_chars` 与 `verification_and_rollback` 字段（向后兼容 `v1.0`）；④ `S0–S13` 严格状态转移守卫表（禁止跨级非法跃迁，如 `S2` 直接跳 `S8`）。 |
| **5. 暂缓功能** | 暂缓策略自动在线发现写入桥接器（留系统四）；暂缓自动 ADDIS/Betting CS 状态自动翻转（首版用手工+审计日志 CLI 驱动状态迁移）。 |
| **6. Python 依赖** | `jsonschema>=4.23`, `pydantic>=2`（零新增重依赖）。 |
| **7. 开源许可证** | `jsonschema`(MIT), `pydantic`(MIT)。 |
| **8. 文件目录** | `src/geo/strategies/{dsl_schema.json, models.py, validator.py, predicate_eval.py, lifecycle.py, loader.py, combination_check.py}`; `configs/strategies/STR_CORE_0001.json ... STR_CORE_0018.json`; `src/geo/infrastructure/db/repos/strategy_repo.py`; `src/geo/api/routes/strategies.py`; `tests/unit/{test_dsl_validator.py, test_lifecycle_guard.py}`。 |
| **9. 数据库实体** | 复用 `geo_core.geo_strategies`, `geo_core.strategy_graph_edges`, `geo_core.audit_logs`（零表结构破坏）。 |
| **10. 输入输出** | **入**：策略 JSON 目录、生命周期迁移请求；**出**：验证通过的不可变策略实体列表、对称关系图（`mutex_pairs`, `prior_edges`, `soft_conflicts`）、组合合法性审计报告。 |
| **11. 主要类与接口** | `DSLValidator.validate_all(payloads, feature_ids) -> ValidationReport`; `PredicateEvaluator.eval(conditions, features) -> tuple[bool, list[str]]`; `LifecycleGuard.assert_transition(cur, nxt, has_dual_sig)`; `StrategyCombinationChecker.check(selected_ids, graph, budget)`。 |
| **12. 核心伪代码** | ```python\ndef detect_cycles_kahn(nodes: list[str], prior_edges: list[tuple[str, str]]) -> list[str]:\n    indeg = {n: 0 for n in nodes}\n    adj = {n: [] for n in nodes}\n    for a, b in prior_edges:\n        adj[a].append(b); indeg[b] += 1\n    q = deque(sorted(n for n, d in indeg.items() if d == 0))\n    seen = 0\n    while q:\n        u = q.popleft(); seen += 1\n        for v in adj[u]:\n            indeg[v] -= 1\n            if indeg[v] == 0: q.append(v)\n    return [] if seen == len(nodes) else [n for n, d in indeg.items() if d > 0]\n``` |
| **13. 测试用例** | ① 全部 18 条 `STR_CORE_0001..0018.json` 100% 通过四级校验；② 3 类非法实例（混入实时引用率 / `STR_01` 非法 ID / 环依赖）均返回精确 `ERR_DSL_*`；③ 含 `NO_OP`+`STR_0001` 组合被合法性检查器拦截；④ `S2→S8` 跨级跃迁被 `LifecycleGuard` 拒绝；⑤ 递归 `AND/OR/NOT` 谓词真值表测试。 |
| **14. 验收标准** | 18 条种子策略全部入库并通过验证；所有策略初始状态非 `S8`（仅 `STR_CORE_0018 NO_OP` 为 `S8_PRODUCTION`，其余 17 条为 `S2_CANDIDATE_DSL` 或试点指定 `S6`），无任何策略宣称已实网证实有效。 |
| **15. 实施顺序** | ① 固化 `dsl_schema.json` 与 `validator.py`；② 编写全部 18 个 `STR_CORE_*.json`；③ 实现 `predicate_eval.py` 与 `lifecycle.py`；④ 实现 `loader.py` 入库事务同步投影 `strategy_graph_edges`；⑤ 暴露只读 API 并跑全套单测。 |
| **16. 门槛条件** | WP02、WP03（建表）与 WP08 `feature_manifest_v1.json` 特征 ID 清单已就绪。 |
| **17. 潜在风险** | 谓词引用的特征名与 WP08 清单拼写不一致；策略 `conflicts_with` 漏填单向边。 |
| **18. 失败替代方案** | 在 CI 启动时强制运行 `validator.validate_against_manifest()` 作为合并阻塞检查，并自动对称化互斥边并告警。 |

---

### 19.3 WP10：方案零专业决策引擎 — 18 项 Codex 实施清单

| 编号与维度 | 详细工程规格 |
| :--- | :--- |
| **1. 原始工作包要求** | 实现方案零 14 步决策流程；13 类处置动作与硬门控；候选策略召回；冷启动启发式打分（显式标非因果）；OR-Tools CP-SAT 求解与 `NO_OP` 退避；`decision_mechanism` 与真实 `exploration_prob` 落盘 `generation_runs`；`RankerPort` 可替换接口；API `POST /optimization-runs`。 |
| **2. 建议保留内容** | 方案零 14 步主骨架、`RankerPort` 端口协议、OR-Tools CP-SAT 唯一求解器、`generation_runs` 与 `failure_cases` 落盘规范、`deterministic_rule` 下 `exploration_prob = NULL` 的 CHECK 铁律。 |
| **3. 建议修改内容** | ① **修复 CP-SAT 非确定性**：强制 `num_search_workers = 1`、`random_seed = 42` 与输入按 `strategy_id` 字典序建图；② **统一 13 类动作枚举**：严格采用 `02` 手册 L3153 精确 13 值（将 `MULTI_CARRIER_DERIVE` 统一为 `MERGE_AND_DERIVE`）；③ **升级冷启动公式**：由 2 项简式升级为第 11.3 节可配置 10 因素公式（参数外置 `configs/decision_table.yaml` 便于 `9B3-001` 校准）；④ 补齐 `max_added_chars` 与 `est_api_cost_cny` 预算约束。 |
| **4. 新增功能** | ① 完整 10 维因素可解释分解账本（`explanation_payload` 写入 `candidate_set_jsonb`）；② 精确记录每条未选中策略的淘汰原因码（`PREDICATE_FAIL` / `MISSING_FACT` / `TOMBSTONE` / `BUDGET_EXCEEDED` / `MUTEX_LOST`）；③ `NO_OP` / `REQUEST_MISSING_FACTS` / `HOLD_PUBLISH` / `REJECT_UNRECOVERABLE` / `AX_FIX_ONLY` 五大短路退避路径零 API 消耗审计。 |
| **5. 暂缓功能** | 暂缓方案一（LightGBM）、方案三+（LoRA）、LinUCB 在线老虎机、Order-2 BOCS 实测拟合（均通过 `RankerPort` 预留无缝替换位）。 |
| **6. Python 依赖** | `ortools>=9.11`, `numpy`, `pyyaml`（纯 CPU 毫秒级运行）。 |
| **7. 开源许可证** | `ortools`(Apache-2.0), `numpy`(BSD-3), `pyyaml`(MIT)。 |
| **8. 文件目录** | `src/geo/decision/{actions.py, ranker_port.py, cold_start_ranker.py, gating.py, solver_cpsat.py, scheme_zero.py}`; `configs/decision_table.yaml`; `src/geo/infrastructure/db/repos/run_repo.py`; `src/geo/api/routes/optimization_runs.py`; `tests/unit/{test_gating.py, test_solver.py}`; `tests/integration/test_scheme_zero_cases.py`。 |
| **9. 数据库实体** | 复用 `geo_core.generation_runs`, `geo_core.failure_cases`, `geo_core.audit_logs`（零破坏迁移）。 |
| **10. 输入输出** | **入**：`OptimizationRunRequest(source_article_id, query_cluster_id, target_platforms, max_edit_ratio, experiment_id?)`；**出**：`DecisionResult` + `OptimizationPlan`（当且仅当为正文编辑类动作）。 |
| **11. 主要类与接口** | `StrategyRankerPort(Protocol).rank(ctx, features, candidates) -> list[RankedCandidate]`; `Scheme0ColdStartRanker(StrategyRankerPort)`; `ActionGatekeeper.evaluate_short_circuits(...) -> ActionMode | None`; `CpSatCombinatorialSolver.solve(...) -> SolveResult`; `SchemeZeroDecisionEngine.decide(req) -> DecisionBundle`。 |
| **12. 核心伪代码** | 完整可运行 CP-SAT 求解器与 Kahn 拓扑排序见第十二章 §12.3；方案零 14 步编排器见 [附录K](file:///e:/RAG/phase10/appendices/附录K_14步决策流程及13类处置动作.md)。 |
| **13. 测试用例** | ① 12 类约束逐项单测（互斥/前置/步数/改幅/字数/成本/同块独占/二阶交互/`NO_OP` 退避）；② 连续运行 50 次决策输出 100% 逐字段一致（确定性测试）；③ `deterministic_rule` 写入非空 `exploration_prob` 被拒绝；④ `randomized_exploration` 缺 `exploration_prob` 被 DB CHECK 拒绝；⑤ 集成测试 100% 复现 `9B-3` 原始 3 个案例 + 本章新增 3 个案例；⑥ 字符串审计断言输出文本不含“预计提升引用率 X%”。 |
| **14. 验收标准** | 对 `9B-3` 原三案例与第十八章新三案例输出决策 100% 一致；单篇决策（不含外部 LLM）本地 CPU 耗时 `< 200 ms`（设计目标 < 500ms）；`RankerPort` 支持注入 MockRanker 零改代码切换。 |
| **15. 实施顺序** | ① 定义 `actions.py`（13 枚举）与 `ranker_port.py`；② 实现 `solver_cpsat.py` 及 12 约束单测；③ 实现 `gating.py` 与 `cold_start_ranker.py`；④ 串联 `scheme_zero.py` 14 步与 `run_repo.py` 事务落盘；⑤ 跑通 6 案例端到端集成测试与 API 契约测试。 |
| **16. 门槛条件** | WP06-B（事实库与混合检索）、WP08（IR 与 PIT 特征）、WP09（DSL 与 18 策略图）测试 100% 通过。 |
| **17. 潜在风险** | 冷启动权重未校准导致 `NO_OP` 率过高或过低（`9B3-001`）；未覆盖的策略组合边界情况。 |
| **18. 失败替代方案** | CP-SAT 超时自动降级为“单选无前置依赖且净分最高的 Top-1 策略或 `NO_OP`”；权重全外置 YAML，上线前在 30 篇中文盲测集一键网格敏感性校准。 |

---

## 第二十章 学术研究与论文创新点（严谨审稿人视角）

> **学术诚信红线**：绝不因为工程系统串联了多个成熟组件（如 `markdown-it-py + LightGBM + OR-Tools CP-SAT`）就声称具备“学术创新性”。在 KDD / ACL / EMNLP / SIGIR / WWW / NeurIPS / ICLR 顶会审稿标准下，单纯的工程集成属于 System Paper 范畴，必须具备**清晰的科学问题界定、可证伪的新发现、填补空白的基准数据集，或有理论/实证突破的方法论贡献**。以下对 **8 个潜在学术方向**逐一执行 12 维严苛审稿审查：

| 方向 | 1.已有研究 | 2.已有研究不足 | 3.与我们方案重合 | 4.真正可能创新部分 | 5.核心研究问题 | 6.可实现算法 | 7.对照基线 | 8.数据需求 | 9.实验设计 | 10.评价指标 | 11.失败风险 | 12.本科生当前实施条件 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **1. 多平台条件化 GEO 策略选择** | Aggarwal (KDD 24), CNGEO (软件学报 26), LIVE-GEO (26), Tao et al. (26) | 多数论文将所有平台平均或仅测单一英文/中文固定上下文；缺乏对“平台×访问端（Web/App）”条件策略反转的建模 | 方案零/方案一按 `(platform, surface)` 条件化打分 | **实证揭示+条件化策略路由**：在真实中文多平台（分 Web/App）量化同一策略的跨端效应反转并验证条件路由净收益 | 同一 GEO 策略在跨平台/跨端下的异质效应有多大？条件化决策能否超越最优单一通用策略？ | 分层条件 LTR（方案一）+ 平台-策略交互特征 | 统一最优单策略、随机策略、`NO_OP`、单次旗舰 LLM Prompt | ≥150–300 对跨 2–3 平台（分端）配对 T3 实网样本 | 跨平台同文配对 RCT + 留出平台泛化测试 | UCR/PCR、MRR_cite、跨平台胜率、Regret | 样本不足致跨平台异质性统计不显著；封闭 App 采集受限 | **具备条件（强烈推荐首篇论文切入点，可走实证+基准路线）** |
| **2. 特征驱动的结构化内容优化决策** | Chen & Koudas (26), AgentGEO (NeurIPS 26), SAGEO (KDD 26) | 现有工作多靠黑盒 LLM 直接诊断改写，缺乏可计算特征→问题→策略的显式因果归因与消融 | WP08 20+ 特征体系与诊断映射 | **可解释特征消融基准**：首次在中文混合检索与实网环境中系统量化“结构/可提取/事实/时效特征”各自的边际贡献与与检索排位的交互 | 哪些可计算文章特征真正驱动真实生成式引擎引用，而非伪相关？ | 特征工程 + 混合效应归因（LMM）+ 方案一 SHAP 审计 | 纯 LLM 黑盒诊断、表面特征基线（FAQ/Schema）、`NO_OP` | 200+ 跨行业文章 × 完整 PIT 特征快照 + 实网多轮观测 | 单特征/特征族消融 + 同站固定效应回归 | 方差解释力 $R^2$、NDCG@3、M04/M08 增量 | 如 Chen & Koudas 发现所有内容特征效应均很微弱（**但严谨的负结果/边界发现本身在顶会也有发表价值！**） | **完全具备条件（高性价比，纯 CPU + 轻量真实采样可做）** |
| **3. 考虑事实安全的组合优化** | Sourirajan (EMNLP 26) Beyond the Vacuum, Kruthof (26) EditPropBench, Tang (24) MiniCheck | 现有组合优化（BOCS）只优化可见度而忽视事实篡改、冻结块保护与跨段级联冲突（EditPropBench 漏改率 29.5%–85.2%） | WP10 CP-SAT + WP08 冻结块 + WP13 闭卷/级联核验 | **“事实安全-可见度帕累托前沿”建模**：形式化带事实预算与跨段级联风险约束的组合 GEO 优化，提出中文跨段级联评测集与硬约束框架 | 如何在严格 0 事实幻觉与低编辑幅度约束下最大化多策略组合 GEO 收益？ | 风险约束 CP-SAT + 闭卷原子核验 + 中文级联扫描器 | 无约束自由重写 LLM、Greedy Top-K、无级联检查改写、`NO_OP` | 30–100 篇中文陷阱集（含级联矛盾）+ 100+ 实网配对稿 | L1 事实安全基准 + L3 实网可见度与忠实度双轴对照 | Fact Accuracy、Citation Support、Edit-Ripple Adherence (ERA)、UCR | 若简单约束已足够则算法创新显薄，需在“中文级联检测+组合风险建模”上做出实质方法贡献 | **具备条件（极契合 ACL/EMNLP Findings 或 SIGIR Resource/Applied 赛道）** |
| **4. 策略动态生命周期管理** | ADWIN (07), BOCPD (07), Betting CS (24), Ask Again (26) | 现有 GEO 论文全部为静态一次性快照评测，完全忽视平台热更新导致的策略衰减、漂移与休眠再激活 | S0–S13 状态机 + 金丝雀锚点 + Betting CS/CUSUM | **纵向时序 GEO 漂移实证与在线监控框架**：首次提供跨越 6–12 个月的真实引擎策略衰减纵向数据集与去大盘漂移检测算法 | 真实商业生成式引擎上 GEO 策略的有效半衰期是多长？金丝雀去势能否可靠区分平台升级与策略失效？ | 金丝雀协变量去势 + BOCPD 变点定位 + 有界 Betting CS | 固定滑窗、无金丝雀原始检验、朴素固定有效期 | 跨越 6–12 个月的连续高频金丝雀 + 固定实验页面纵向追踪 | 真实纵向观测 + 合成注入变点仿真对照 | 变点检测延迟（ARL）、误报率（FDR）、止损节省成本 | 时间周期长（至少半年连续采集），中途平台 API/界面改版中断 | **有条件具备（适合作为大三至大四跨年长期纵向论文）** |
| **5. 跨平台策略迁移（Transferability）** | LIVE-GEO (26), C-SEO Bench (25) | 仅停留在“发现各平台不一致”的现象描述，未研究不同平台间策略效应矩阵的低秩结构或迁移预测 | 12 维 PIT 证据中的 `industry_platform_delta` | 建模策略效应的“平台×意图×行业”张量分解或元学习迁移，解决新上线 AI 平台的策略冷启动 | 已知策略在 A/B 平台真实增量，能否零样本/少样本预测其在目标新平台 C 的效果？ | 层次贝叶斯多任务回归 / 低秩矩阵补全 / 元学习先验 | 全局均值先验、单平台独立从零估计 | 至少覆盖 4–6 个真实平台 × 10+ 策略的完整实测矩阵 | Leave-One-Platform-Out（留一平台交叉验证） | 预测 RMSE、Top-3 策略命中率、冷启动 Regret | 实测平台数太少（<4 个）无法支撑“迁移学习”主张，且成本高 | **当前不具备（受限于多平台同步大样本采集预算，建议研一或有经费后做）** |
| **6. 基于真实反馈的策略自动发现** | AutoGEO (ICLR 26), GEPA (ICLR 26), DiscoveryBench | AutoGEO 在模拟环境发掘规律且全局博弈归零；全自动科学发现在真实高噪环境下极易产生假阳性伪规律 | 系统四（DML 残差子群发现 + 无网沙盒 LLM-FE + ADDIS） | **统计防假阳性闭环发现框架**：将 DML 去混杂残差、行为去重与 Online FDR 结合应用于真实高噪 GEO 策略发现 | 能否在控制全局错误发现率 $\le q$ 前提下，从真实公网日志自动发现超越人工种子的新策略？ | DML + 残差子群发现 + LLM-FE + 7 层去重 + ADDIS | 纯 LLM 零样本生成策略、无去混杂关联挖掘、人工 18 种子基线 | ≥500–1,000 篇多平台完整真实 T3 因果日志与原文快照 | 探索集挖掘 → 独立一次性确认集真网 RCT 复验 | 新策略确认通过率、相对人工种子集净增益、全局 FDR | 样本量门槛最高、周期极长、可能挖不出超越人工的新策略 | **当前不具备（属远期顶会大题，须等系统商用积累大样本后开展）** |
| **7. 可解释的 GEO 决策系统（System + Human-in-the-Loop）** | AgentGEO (NeurIPS 26) | 现有代理系统缺乏对 `NO_OP` 退避、缺事实熔断（`REQUEST_MISSING_FACTS`）与高流量页保护的体系化决策评估 | 方案零 14 步 + 13 类处置动作 + 审计账本 | **“学会克制”的 GEO 决策范式**：将 `NO_OP` 与补料熔断作为一等公民评测，实证“克制决策”在商业净效用（引用增益 − 自然流量损伤 − 幻觉惩罚）上显著优于“盲目全改” | 在包含高流量老文与缺事实文稿的真实混合流中，显式 `NO_OP`/补料决策能减少多少负优化损失？ | 风险调整决策引擎（方案零/方案一）+ CP-SAT | 永远改写基线（Always-Rewrite LLM）、纯规则无 `NO_OP` 基线 | 100–200 篇混合真实资产（含高流量页、缺资料页、缺陷页） | 同预算端到端真实混合业务流对照评测 | 综合商业净效用、负优化拦截率、幻觉拦截率、API 节省率 | 需确保有真实官网 GSC 自然点击数据支撑“防损伤”论点 | **完全具备条件（强烈推荐与方向 2/3 合并打磨为顶会 Applied/Industry Track 强论文！）** |
| **8. 真实策略增量与启发式排序的分离（校准与因果对齐）** | LightGBM LTR, Platt/Isotonic Calibration, DR-OPE (Dudík 11) | 推荐/广告领域校准已非常成熟（**纯方法本身在 ML 顶会无新意！**），但在 GEO 领域尚无针对“排序分与成本错配（`GEO-009`）”的实证研究 | 方案一验证折校准 + CP-SAT 净收益优化 | **仅作为领域应用/消融贡献，不单独充当核心理论创新**：在 GEO 小样本高噪条件下对比未校准排序分 vs 校准后因果增量输入组合求解器的决策损失 | 未校准 LTR 排序分直接输入组合优化器会导致多大比例的错误决策（过度修改/错失 `NO_OP`）？ | 独立验证折 Platt/保序校准 + 共形区间不确定性惩罚 | 未校准 `raw_rank_score - cost`、固定阈值 Top-K | ≥150–300 组真实 T3 排序组数据 | 离线仿真 + 真实留出组双轨消融 | ECE、决策误判率（False Action Rate）、净收益差 | 审稿人极易以“标准校准技术套用，创新性不足”拒稿 | **适合作为方向 1/3/7 论文中的重要消融章节，不建议单独作为一篇纯方法论文投稿** |

> **给本科生科研团队的务实论文路线图建议**`【工程设计建议】`：优先锁定 **“方向 2（中文混合检索与实网特征消融）+ 方向 3（事实安全与跨段级联约束组合优化）+ 方向 7（克制决策 `NO_OP`/补料熔断防负优化）”** 打造第一篇扎实的高质量论文（目标投递 ACL/EMNLP Findings、SIGIR Resource/Applied、KDD Applied Data Science 或《软件学报》/《计算机学报》）：前期仅需依托 WP08–WP16 即可在 3–5 个月内产出一手中文陷阱基准集 + 跨平台实网配对数据集 + 完整开源代码，完全避免陷入“没数据硬编方法”或“堆砌成熟算法伪造创新”的学术陷阱。

---

## 第五卷章节完成自检清单

| 检查项 | 第 18 章 | 第 19 章 | 第 20 章 | 核查结论 |
| :--- | :--- | :--- | :--- | :--- |
| 覆盖任务书全部要求 | 3 大异构案例（考研/软件高流量熔断/政策级联冲突）× 全部 20 项要素 + `9B-3` 原三案例回归复核 | WP08 / WP09 / WP10 各自完整 18 项 Codex 工程实施清单（零重构、复用现有库） | 8 大潜在学术方向 × 12 维审稿人级严苛评估 + 本科生务实选题建议 | **通过** |
| 虚构数据与事实零篡改核查 | 全部虚构数据均明标 `【虚构演示数据】`；案例二演示 `REQUEST_MISSING_FACTS`+`NO_OP`；全部优化稿零编造数据/出处、冻结块 0 字节改动 | 全部依赖与开源许可逐一核验商用合规 | 拒绝将成熟算法拼接夸大为学术创新，如实评估本科生实施门槛 | **通过** |
| 与第六卷附录衔接 | 案例中使用的特征字典、策略卡、DSL、数学公式、工程清单与参考文献均在第六卷 16 份独立附录中完整汇集 | 工程清单汇总至附录 M；基线差异汇总至附录 O | 学术实验与暂缓功能衔接附录 L 与附录 P | **连贯** |

---

# 第六卷：全部技术附录合集（附录 A 至 附录 P）

> 本卷汇集全部 16 份可独立复用的技术附录；每份附录同时以独立 Markdown 文件存放于 E:\RAG\phase10\appendices\ 目录。


---

# 附录 A：原始 20 项特征审计表（含 `F_EV_DIR` 12 维标量展开与基线缺口修复）

> **来源基线**：`01_通用GEO总架构与技术基线全书_V1.0.md`（`9B-3` 第二章 2.3 节）与 `9B-2`（`feature_registry`, `feature_values`）  
> **审计原则**：完整保留原始 20 项冻结特征 ID；显式暴露并修复 `F_EV_DIR` 标量/向量冲突（`AUD-F1`）、WP06 模拟向量降级（`AUD-F2`）与 `feature_values` 多查询/平台主键作用域冲突（`AUD-F4`）。

## A.1 原始 20 项特征逐项审计总表

| 序号 | 冻结特征 ID | 中文名称 | 作用域（`scope_key`） | 取值范围 | 冻结方向符号 | 首版计算模式（WP08） | 基线审计结论与工程修复说明 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | `F_ART_01` | 行业主题原型匹配 | `article` | $[-1, 1]$ | `0` | `neural_verified`（WP06 未验收前降级 TF-IDF `cpu_fallback`） | 保留；新增 `computation_mode` 标记防降级值混入训练集 |
| 2 | `F_ART_02` | 文章体裁分类 | `article` | $\{0..5\}$ | `0` | 纯 CPU 确定性规则 | 保留；建议增加 `legal_clause`/`narrative_story` 禁用体裁标记位 |
| 3 | `F_ART_03` | 标题与首屏实体覆盖率 | `article` | $[0, 1]$ | `+1` | 租户实体词典 + 正则 | 保留；配合词频上限监控防关键词堆砌（Aggarwal −8.3%） |
| 4 | `F_ART_04` | 实词信息密度 | `article` | $[0, 1]$ | `+1` | `jieba` 分词去停用词 | 保留；长文存在自然 TTR 下降效应，后续实验核查 MATTR |
| 5 | `F_ART_05` | 原子事实声明密度 | `article` | $[0, +\infty)$ | `+1` | 分句 + 断言正则 | 保留；入模须 Log1p/分位归一化 |
| 6 | `F_ART_06` | 精确量化数值密度 | `article` | $[0, +\infty)$ | `+1` | 数值+计量单位正则 | 保留；须与 `F_ART_16` 联动区分“真数据”与“无源假数” |
| 7 | `F_ART_07` | 权威出处显式标注率 | `article` | $[0, 1]$ | `+1` | 出处正则 + 域名权威表 | 保留；无客观断言时返回 `NaN` 不误作 `0.0` |
| 8 | `F_ART_08` | 首段结论前置标志 | `article` | $\{0, 1\}$ | `+1` | 首 250 字结论句式检测 | 保留；`<100` 字短文默认 `1` |
| 9 | `F_ART_09` | 证据碎片化指数 | `article` | $[0, 1]$ | **`-1`** | 同实体跨段距离归一化 | 保留；二期单调模型需正向化为 `1 - F_ART_09` |
| 10 | `F_ART_10` | 标题层级完整度 | `article` | $[0, 1]$ | `+1` | Document IR 标题树遍历 | 保留；`<400` 字短文免罚 |
| 11 | `F_ART_11` | 结构化参数表格存在与规整度 | `article` | $[0, 1]$ | `+1` | IR `table_payload` 解析 | 保留；非对比类文体不得据此强行插表 |
| 12 | `F_ART_12` | 问答结构存在标志 | `article` | $\{0, 1\}$ | **`0`** | 问句标题/FAQ 块正则 | 保留；**严禁设为 `+1`**（Chen & Koudas 表面 FAQ 仅占极低方差） |
| 13 | `F_ART_13` | 时效与年份显式锚定率 | `article` | $[0, 1]$ | `+1` | 含数值切片年份共现比 | 保留；不含时效敏感数值时默认 `1.0` |
| 14 | `F_ART_14` | 段间语义冗余与模板噪声比 | `article` | $[0, 1]$ | **`-1`** | 5-gram Jaccard + `trafilatura` | 保留；新增 `trafilatura` 显著提升网页模板噪声测定精度 |
| 15 | `F_ART_15` | 段落语义自包含度 | `article` | $[0, 1]$ | `+1` | 段首 30 字裸代词正则 | 保留；中文零指代漏检留待二期轻模型增强 |
| 16 | `F_ART_16` | 闭卷事实可支撑比例 | `article` (PIT) | $[0, 1]$ | `+1` | 首版实体+数值规则；WP13 接闭卷 NLI | 保留；知识库为空时返回 `NaN`（防误判 `1.0`） |
| 17 | `F_QRY_01` | 标题-主问题检索对齐分 | `q:{query_cluster_id}` | $[0, 1]$ | `+1` | RRF（WP06 未验收前降级 BM25） | 保留；**修复 `AUD-F4`**：须绑定 `scope_key = q:{cid}` 防多查询主键碰撞 |
| 18 | `F_QRY_02` | Fan-Out 最差 20% 子问重排分 | `q:{query_cluster_id}` | $[0, 1]$ | `+1` | `bge-reranker-v2-m3`（无 GPU 降级 BM25） | 保留；绑定 `scope_key = q:{cid}` |
| 19 | `F_AX_01` | 代理技术可读性（AX）综合标志 | `article` | $\{0, 1\}$ | `+1` | HTTP/robots/静态正文比 | 保留；纯文本离线上传默认 `1 (offline_upload)` |
| 20 | `F_EV_DIR` | 12 维 PIT 策略动态证据组 | `s:{sid}:p:{pid}:u:{surf}` | 见下表 | 见下表 | PG 18 PIT 聚合视图 | **修复 `AUD-F1`**：拆分为 12 个标量注册项以适配 `feature_values.numeric_value` |

## A.2 `F_EV_DIR` 12 维标量展开映射表（修复 `AUD-F1` 与 `GEO-038`）

| 展开标量 ID | 对齐 `9B-1` 契约 3 字段名 | 所属子组 | `direction_sign` | 冷启动无样本默认值 |
| :--- | :--- | :--- | :--- | :--- |
| `F_EV_DIR_01` | `e_dir.eb_uplift_mean` | 正向方向证据 | **`+1`** | `0.05`（保守先验均值） |
| `F_EV_DIR_02` | `e_dir.eb_ci_lo` | 正向方向证据 | **`+1`** | `0.05`（方案零读取项） |
| `F_EV_DIR_03` | `e_dir.sim_case_lift` | 正向方向证据 | **`+1`** | `0.00` |
| `F_EV_DIR_04` | `e_dir.neg_fail_rate_30d` (`=-fail_rate_30d`) | 正向方向证据 | **`+1`**（彻底统一 `GEO-038`） | `0.00` |
| `F_EV_CTX_01` | `e_ctx.eb_ci_hi` | 上下文证据 | `0` | `0.25` |
| `F_EV_CTX_02` | `e_ctx.ci_width` | 上下文证据 | `0` | `0.20` |
| `F_EV_CTX_03` | `e_ctx.log_n_eff` | 上下文证据 | `0` | `0.00` |
| `F_EV_CTX_04` | `e_ctx.recency_decay` | 上下文证据 | `0` | `1.00` |
| `F_EV_CTX_05` | `e_ctx.trend_slope` | 上下文证据 | `0` | `0.00` |
| `F_EV_CTX_06` | `e_ctx.evidence_tier_score` | 上下文证据 | `0` | `0.35`（对应 `E1`） |
| `F_EV_CTX_07` | `e_ctx.sim_case_sim` | 上下文证据 | `0` | `0.00` |
| `F_EV_CTX_08` | `e_ctx.industry_platform_delta` | 上下文证据 | `0` | `0.00` |


---

# 附录 B：新增候选特征字典（7 大类 × 28 项候选特征，区分首版插件与二期暂缓）

> **定位**：在不破坏冻结 `feature_manifest_v1.json` 的前提下，通过 `FeatureExtractorPlugin` 接口按需挂载的新增候选特征标准字典（完整 19 列数学与文献定义见第一卷第二章 表 2-2）。

| 特征ID | 类别 | 中文名称 | 作用域 | 输出与范围 | 方向符号 | 计算算法与开销 | 进入版本 | 核心工程/决策作用 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `F_STR_C01` | 1.内容结构 | 平均段落字符长 | `article` | `float [0,+∞)` | `0` | 字符计数 (<1ms) | **V1.0 插件** | 识别超长无分段块，触发 `STR_11` |
| `F_STR_C02` | 1.内容结构 | 列表结构占比 | `article` | `float [0,1]` | `0` | IR 块统计 (<1ms) | **V1.0 插件** | 监测过度列表化风险 |
| `F_STR_C03` | 1.内容结构 | 结构化摘要覆盖率 | `article` | `float [0,1]` | `+1` | BM25/词面覆盖 (1ms) | **V1.0 插件** | 精确触发与验收 `STR_02` |
| `F_STR_C04` | 1.内容结构 | 章节独立语义单元率 | `article` | `float [0,1]` | `+1` | 规则组合 (2ms) | **V1.0 插件** | 综合评估切片抽取友好度 |
| `F_SEM_C01` | 2.关键词语义 | 查询核心词正文覆盖率 | `q:{cid}` | `float [0,1]` | `+1` | `jieba` 交集 (1ms) | **V1.0 插件** | 触发 `STR_09`/`STR_12` 并守 BM25 底线 |
| `F_SEM_C02` | 2.关键词语义 | 领域专业术语密度 | `article` | `float [0,+∞)` | `+1` | 术语词表 AC 自动机 (2ms) | **V1.0 插件** | 触发 `STR_15`（须保口语词不掉分） |
| `F_SEM_C03` | 2.关键词语义 | 实体别名一致与消歧度 | `article` | `float [0,1]` | `+1` | 别名词典+括号正则 (2ms) | **V1.0 插件** | 识别多别名混用，触发 `STR_09/15` |
| `F_SEM_C04` | 2.关键词语义 | 同义表达覆盖度 | `q:{cid}` | `float [0,1]` | `+1` | 同义词库/向量 | **V2.0 暂缓** | 同义词库维护成本高，二期接入 |
| `F_SEM_C05` | 2.关键词语义 | 主题集中度 | `article` | `float [-1,1]` | `+1` | 段落向量质心余弦 | **V1.1（待 WP06）** | 识别大杂烩文章触发 `SPLIT_ARTICLES` |
| `F_SEM_C06` | 2.关键词语义 | 用户意图匹配度 | `q:{cid}` | `float [0,1]` | `+1` | 意图-结构规则矩阵 (<1ms) | **V1.0 插件** | 识别体裁错配触发 `CHANGE_FORMAT` |
| `F_FCT_C01` | 3.事实证据 | 无来源断言比例 | `article` (PIT) | `float [0,1]` | **`-1`** | 断言正则+出处/库匹配 (5ms) | **V1.0 插件** | 防 VCR 无源惩罚，触发 `STR_08/13` |
| `F_FCT_C02` | 3.事实证据 | 事实有效期健康度 | `article` (PIT) | `float [0,1]` | `+1` | PG 双时态区间运算 (2ms) | **V1.0 插件** | 检出过期数据触发 `STR_17`/`HOLD_PUBLISH` |
| `F_FCT_C03` | 3.事实证据 | 事实冲突计数 | `article` (PIT) | `int [0,+∞)` | **`-1`** | 数值冲突规则 (5ms) | **V1.0 插件** | `>0` 硬触发 `STR_17` 合规底线 |
| `F_FCT_C04` | 3.事实证据 | 引用完整率 | `article` | `float [0,1]` | `+1` | 引文三要素解析 (<1ms) | **V1.0 插件** | 驱动 `STR_08` 补齐来源/年份/文号 |
| `F_FCT_C05` | 3.事实证据 | 缺失独家事实缺口数 | `q:{cid}` (PIT) | `int [0,+∞)` | **`-1`** | A/B 级事实差集 (10–30ms) | **V1.0 核心插件** | 直接驱动 `STR_13` 信息增益与补料熔断 |
| `F_EXT_C01` | 4.可提取性 | 独立定义句存在标志 | `article` | `int {0,1}` | `+1` | 定义句式正则 (<1ms) | **V1.0 插件** | 触发与验收 `STR_05` |
| `F_EXT_C02` | 4.可提取性 | 跨段依赖程度 | `article` | `float [0,1]` | **`-1`** | 跨段回指词正则 (1ms) | **V1.0 插件** | 与 `F_ART_15` 协同驱动 `STR_10` |
| `F_EXT_C03` | 4.可提取性 | 事实与主体词距 | `article` | `float [0,+∞)` | **`-1`** | 依存句法/最近邻 | **V2.0 暂缓** | 多主体准确归属依赖 `HanLP` 句法 |
| `F_EXT_C04` | 4.可提取性 | 数值与单位/条件绑定率 | `article` | `float [0,1]` | `+1` | 数值+单位+条件正则 (2ms) | **V1.0 插件** | 精准触发 `STR_06` 防止切片断章取义 |
| `F_EXT_C05` | 4.可提取性 | 切片语义完整度 | `article` | `float [0,1]` | `+1` | 512-token 模拟切片 (3ms) | **V2.0 暂缓** | 真实平台切块策略不可观测 |
| `F_AX_C01` | 5.可访问性 | HTML 语义标签覆盖率 | `article` | `float [0,1]` | `+1` | `lxml` DOM 遍历 (2ms) | **V1.0 插件** | 细化 `STR_16` 技术整改项 |
| `F_AX_C02` | 5.可访问性 | 静态与渲染正文差异比 | `article` | `float [0,1]` | **`-1`** | 静态空壳规则 (2ms) | **V1.0 插件** | 检出 React/Vue SPA 空白抓取阻塞 |
| `F_RSK_C01` | 6.可读性风险 | 营销夸张与绝对化词密度 | `article` | `float [0,+∞)` | **`-1`** | 反向 VCR 词典正则 (<1ms) | **V1.0 插件** | 拦截广告法与 VCR 降权风险（`E08`） |
| `F_RSK_C02` | 6.可读性风险 | 长难句比例（>65字） | `article` | `float [0,1]` | **`-1`** | 中文标点分句 (<1ms) | **V1.0 插件** | 监控绑定条件后可读性不恶化 |
| `F_RSK_C03` | 6.可读性风险 | 原文核心冻结块占比 | `article` | `float [0,1]` | `0` | IR 冻结字节比 (<1ms) | **V1.0 插件** | `>=0.95` 触发 `REJECT_UNRECOVERABLE`/`NO_OP` |
| `F_HIST_C01` | 7.平台历史 | 原稿历史自然流量资产档位 | `article` (PIT) | `int {0,1,2}` | `0` | 历史流量 PIT 查询 (<1ms) | **V1.0 插件** | 显式形式化高流量老文护栏（禁 `STR_02`/H1） |
| `F_HIST_C02` | 7.平台历史 | 历史分端引用/提及率 | `p:{pid}:u:{u}` (PIT) | `float [0,1]` | `0` | PG PIT 衰减聚合 (<3ms) | **V1.0 插件** | 高引用稳态触发 `NO_OP` 保护 |
| `F_HIST_C03` | 7.平台历史 | 文章发布龄期衰减因子 | `article` (PIT) | `float (0,1]` | `0` | 39/68 天半衰期函数 (<1ms) | **V1.0 插件** | 提示存量老文时效复审（`STR_07/17`） |


---

# 附录 C：18 条种子策略完整策略卡总览索引

> **完整 36 项逐字段正文位置**：全部 18 条核心种子策略（`STR_CORE_0001`–`STR_CORE_0018`）的逐项 36 字段完整策略卡（含修改前后示例、失败案例、副作用、完成判定、回滚条件、原始文献数据与生命周期）均已无删节载于 [第二卷 第五章](file:///e:/RAG/phase10/02_第二卷_WP09精细化策略库_第4至9章.md)。本附录提供面向 WP09 数据库种子加载与 Codex 验收的结构化核心参数总表。

| 策略ID | 策略中文名 | 内核原语（18 冻结原语） | 编辑层级 (`action_layer`) | 目标槽位 (`edit_scope`) | 需新事实 / 最低证据级 | 最大改幅 / 最大增字 | 默认编辑成本 | 硬前置策略 | 偏序 (`rank`) | 初始证据等级 | 初始生命周期状态 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `STR_CORE_0001` | 结论前置 | `LEAD_ANSWER_SYNTHESIS` | `structure` | `lead_paragraph` | 否 / `NONE` | `0.10` / `150` | `0.020` | 无 | `50` | `E1` | `S2_CANDIDATE_DSL` |
| `STR_CORE_0002` | 结构化摘要 | `INSERT_EXEC_SUMMARY` | `structure` | `lead_paragraph` | 否 / `NONE` | `0.10` / `260` | `0.030` | 无 | `55` | `E1` | `S2_CANDIDATE_DSL` |
| `STR_CORE_0003` | 独立问答块 | `APPEND_GROUNDED_QA` | `structure` | `tail_section` | **是** / `B` | `0.12` / `400` | `0.030` | `STR_CORE_0013` | `60` | `E1` | `S2_CANDIDATE_DSL` |
| `STR_CORE_0004` | 横向参数对比 | `RENDER_SPEC_TABLE` | `fact` | `table_insert` | **是** / `B` | `0.15` / `450` | `0.040` | `STR_CORE_0013` | `30` | `E1` | `S2_CANDIDATE_DSL` |
| `STR_CORE_0005` | 事实定义句 | `INSERT_CANONICAL_DEF` | `meta` | `lead_paragraph` | **是** / `B` | `0.08` / `120` | `0.020` | 无 | `20` | `E1` | `S2_CANDIDATE_DSL` |
| `STR_CORE_0006` | 数值与条件绑定 | `BIND_VALUE_CONDITION` | `fact` | `target_paragraphs` | **是** / `B` | `0.10` / `200` | `0.020` | 无 | `25` | `E1` | `S2_CANDIDATE_DSL` |
| `STR_CORE_0007` | 时效与年份锚定 | `INLINE_TEMPORAL_ANCHOR` | `structure` | `table_and_lead` | **是** / `B` | `0.08` / `150` | `0.020` | 无 | `28` | `E1` | `S2_CANDIDATE_DSL` |
| `STR_CORE_0008` | 证据就近引用 | `RELOCATE_SOURCE_NEAR` | `fact` | `target_paragraphs` | **是** / `B` | `0.10` / `250` | `0.020` | 无 | `22` | `E1` | `S2_CANDIDATE_DSL` |
| `STR_CORE_0009` | 实体名称明确化 | `MIRROR_ENTITY_META` | `meta` | `metadata_and_headings` | 否 / `NONE` | `0.05` / `120` | `0.010` | 无 | `10` | `E2` | `S2_CANDIDATE_DSL` |
| `STR_CORE_0010` | 段落语义自包含 | `DISAMBIGUATE_PRONOUN` | `structure` | `target_paragraphs` | 否 / `NONE` | `0.08` / `120` | `0.015` | `STR_CORE_0009` | `35` | `E1` | `S2_CANDIDATE_DSL` |
| `STR_CORE_0011` | 层级标题重构 | `RESTRUCTURE_HEADINGS` | `structure` | `headings_only` | 否 / `NONE` | `0.08` / `150` | `0.020` | `STR_CORE_0009` | `15` | `E1` | `S2_CANDIDATE_DSL` |
| `STR_CORE_0012` | 问题覆盖补充 | `ADD_SUBQUERY_SECTION` | `fact` | `section_insert` | **是** / `B` | `0.18` / `500` | `0.050` | `STR_CORE_0013` | `40` | `E1` | `S2_CANDIDATE_DSL` |
| `STR_CORE_0013` | 缺失事实补充 | `INJECT_VERIFIED_FACT` | `fact` | `target_paragraphs` | **是** / `B` | `0.15` / `450` | `0.030` | 无 | `18` | `E1` | `S2_CANDIDATE_DSL` |
| `STR_CORE_0014` | 适用边界与限制 | `INSERT_BOUNDARY_BLOCK` | `fact` | `section_insert` | **是** / `B` | `0.12` / `300` | `0.030` | `STR_CORE_0004`（对比文） | `45` | `E1` | `S2_CANDIDATE_DSL` |
| `STR_CORE_0015` | 关键术语规范 | `NORMALIZE_TERMINOLOGY` | `meta` | `global_lexical` | **是** / `B` | `0.06` / `180` | `0.015` | `STR_CORE_0009` | `12` | `E1` | `S2_CANDIDATE_DSL` |
| `STR_CORE_0016` | 技术可读性(AX) | `EMIT_AX_FIX_PLAN` | `technical` | `technical_metadata` | 否 / `NONE` | `0.00` / `0` | `0.010` | 无 | `5` | `E1` | `S2_CANDIDATE_DSL` |
| `STR_CORE_0017` | 事实冲突消解 | `RESOLVE_FACT_CONFLICT` | `fact` | `target_paragraphs` | **是** / `B` | `0.10` / `250` | `0.020` | 无 | `8` | `E2` | `S2_CANDIDATE_DSL` |
| `STR_CORE_0018` | 保持原文(`NO_OP`) | `NO_OP` | `noop` | `none` | 否 / `NONE` | `0.00` / `0` | `0.000` | 无 | `999` | `E4_BASELINE` | `S8_PRODUCTION` |

> **历史保留及第十阶段新增扩展候选池（不替换上述 18 条冻结种子）**：`STR_EXT_0001`（直接引语）、`STR_EXT_0002`（权威语气——高 VCR 风险暂缓）、`STR_EXT_0003`（流畅性与可读性优化）、`STR_EXT_0004`（分阶段决策矩阵）、`STR_EXT_0005`（反向 VCR 夸张修辞净化）、`STR_EXT_0006`（冗余模板压缩）、`STR_EXT_0007`（跨源事实口径对齐），统一置于 `S1_HYPOTHESIS` 储备池待后续立项验证。


---

# 附录 D：细粒度策略原子微操作库（54 个可编程原子操作 `OP_01A`–`OP_18C`）

> **设计目的**：将 18 条宏观种子策略彻底拆解为程序可判断、可槽位执行、可后置验收与可精确归因回滚的 **54 个最小原子微操作**，杜绝“一句话宽泛改写提示词”。

| 操作ID | 所属父策略 | 原子微操作名称 | 目标 IR 块类型 | 程序化执行规范（事实零篡改红线） | 后置完成判定断言 | 事实风险等级 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `OP_01A` | `STR_CORE_0001` | 首段核心结论提炼前置 | `lead_paragraph` | 从后文抽取已核验结论+条件写入首段前 250 字 | `F_ART_08 == 1` 且无新增数值 | 中低 |
| `OP_01B` | `STR_CORE_0001` | 首段冗余寒暄后移 | `lead_paragraph` | 将纯背景铺垫迁移至第 2 节而不删核心事实 | `shrink_ratio <= 0.15` | 低 |
| `OP_01C` | `STR_CORE_0001` | 主问题-结论主语对齐 | `lead_paragraph` | 首句显式复用主问题核心实体主语 | 首句含主实体词 | 低 |
| `OP_02A` | `STR_CORE_0002` | 正文核心事实要点抽取 | 全文只读 | 逐 H2 节抽取 1 条已有事实要点 | 要点 100% 溯源正文块 | 低 |
| `OP_02B` | `STR_CORE_0002` | 文首结构化摘要块插入 | `lead_paragraph` | H1 后插入 3–5 条要点列表框（高流量页禁用） | `F_STR_C03 >= 0.70` | 低 |
| `OP_02C` | `STR_CORE_0002` | 空泛摘要重写与限长 | `lead_paragraph` | 替换“本文将介绍…”废话为具体事实且 ≤200 字 | 摘要字数 `<= 200` | 低 |
| `OP_02D` | `STR_CORE_0002` | 摘要适用范围口径附注 | `lead_paragraph` | 摘要首行附注适用对象与数据时间口径 | 含范围与年份标注 | 低 |
| `OP_03A` | `STR_CORE_0003` | 薄弱 Fan-Out 子问筛选 | 诊断层 | 挑出 `F_QRY_02` 最低且事实库有支撑的 2–3 子问 | 每子问绑 ≥1 `fact_id` | 低 |
| `OP_03B` | `STR_CORE_0003` | 事实绑定型单问单答追加 | `tail_section` | 追加 60–150 字/条直答型 QA（禁编空话） | 闭卷事实冲突 = 0 | 中 |
| `OP_03C` | `STR_CORE_0003` | 空壳营销 FAQ 事实化改写 | `faq_item` | 删除空洞推销句替换为授权条款/参数事实 | `F_RSK_C01` 不升 | 中 |
| `OP_04A` | `STR_CORE_0004` | 散落参数抽取转 GFM 表格 | `table_insert` | 从授权 `numeric_spec` 生成 ≤5 列标准 GFM 表 | IR 解析出 `table_payload` | 中高 |
| `OP_04B` | `STR_CORE_0004` | 表格列头单位规范化 | `table` | 将散落单元格单位统一提至列头（如 `(μm)`） | `column_units` 非空率 ≥80% | 低 |
| `OP_04C` | `STR_CORE_0004` | 表注绑定工况与出处 | `table` | 紧贴表格下方添加测试口径、年份与官方出处 | `table.footnotes` 非空 | 低 |
| `OP_04D` | `STR_CORE_0004` | 畸形合并表格展平清洗 | `table` | 展开复杂 `rowspan/colspan` 为机器可读规整表 | 逐格数值 0 误差（`E04=0`） | 中 |
| `OP_05A` | `STR_CORE_0005` | 核心概念标准定义句插入 | `lead_paragraph` | 按“X 是指…的上位类，核心特征为…”写 1 句 | `F_EXT_C01 == 1` | 中 |
| `OP_05B` | `STR_CORE_0005` | 模糊比喻介绍改客观定义 | `paragraph` | 将比喻句改为依据 `official_definition` 的客观句 | 闭卷 0 冲突、0 夸张词 | 中 |
| `OP_05C` | `STR_CORE_0005` | 首次缩写与中文全称定义绑定 | `paragraph` | 首现处标明“中文全称（英文/缩写）” | `F_SEM_C03` 上升 | 低 |
| `OP_06A` | `STR_CORE_0006` | 孤立数值补齐标准计量单位 | `target_paragraphs` | 为缺失单位的精确数值按事实库补齐单位/精度符 | `E04 = 0` | 中 |
| `OP_06B` | `STR_CORE_0006` | 远端工况/样本量前移同句 | `target_paragraphs` | 把附录/后段测试条件移至数值同句绑定 | `F_EXT_C04` 上升、`F_ART_09` 降 | 中 |
| `OP_06C` | `STR_CORE_0006` | 相对百分比与绝对百分点显式区分 | `target_paragraphs` | 明确标出“相对提升 X%（由 A 至 B）”或“增加 X 个百分点” | 无百分比口径混淆 | 中 |
| `OP_07A` | `STR_CORE_0007` | 表格标题与列头内联年份 | `table` | 在表题与指标列头补充确切年份/季度 | `F_ART_13 >= 0.85` | 中（严防 `E05`） |
| `OP_07B` | `STR_CORE_0007` | 时效段首补“截至 YYYY-MM”口径 | `paragraph` | 在含时效数据段首内联统计截止时间 | 匹配 `valid_period` | 中（严防 `E05`） |
| `OP_07C` | `STR_CORE_0007` | 相对时间词替换为绝对年份 | `table_and_lead` | 将“今年/去年/近期”替换为准确绝对年份 | 关键块相对时间词清零 | 中（严防 `E05`） |
| `OP_08A` | `STR_CORE_0008` | 文末参考出处内联至主张段 | `target_paragraphs` | 将 `citations[]` 中已核验来源映射至主张同句 | `F_ART_09` 下降 | 中 |
| `OP_08B` | `STR_CORE_0008` | 出处三要素（机构+名/号+年）补全 | `target_paragraphs` | 补齐权威出处完整元数据（严禁编造 `E02`） | `F_FCT_C04` 上升 | 中高 |
| `OP_08C` | `STR_CORE_0008` | 错配引用剥离修正 | `target_paragraphs` | 移除不支持当前句子的误挂出处（防 `E03`） | `E03 = 0` | 中 |
| `OP_09A` | `STR_CORE_0009` | 品牌/产品标准全称补全 | `metadata_and_headings` | 替换“这款神器/我们”为租户词典标准全称 | `F_ART_03 >= 0.85` | 低 |
| `OP_09B` | `STR_CORE_0009` | 首次缩写与全称显式绑定 | `metadata_and_headings` | 首次提及核心实体同时给全称与常用简称 | `F_SEM_C03` 上升 | 低 |
| `OP_09C` | `STR_CORE_0009` | 标题与首段核心查询词自然对齐 | `metadata_and_headings` | 自然覆盖主查询核心实词（高流量页禁改 H1） | BM25 分 ≥ 原稿 | 低 |
| `OP_09D` | `STR_CORE_0009` | 主体与核心属性显式关联 | `lead_paragraph` | 明确“主体 + 核心属性维度”句式防止语义脱节 | 首屏语义实体完整 | 低 |
| `OP_09E` | `STR_CORE_0009` | 关键词堆砌检测与抑制 | `global_lexical` | 核查并裁减异常重复关键词（单词首屏 ≤2 次） | 全篇单核心词密度 ≤3.5% | 低 |
| `OP_10A` | `STR_CORE_0010` | 段首裸代词实体回填 | `target_paragraphs` | 将段首“它/其/该方案”替换为唯一先行实体 | `F_ART_15 >= 0.90` | 中（防指代错配） |
| `OP_10B` | `STR_CORE_0010` | 隐式零主语句主语补全 | `target_paragraphs` | 为切块后缺主语的核心句补回明确主语 | 事实归属 0 歧义 | 中 |
| `OP_10C` | `STR_CORE_0010` | 跨段回指词独立语义化 | `target_paragraphs` | 将“上述三项指标”改为具体指标名称 | `F_EXT_C02` 下降 | 低 |
| `OP_11A` | `STR_CORE_0011` | 跳级与伪加粗标题规范化 | `headings_only` | 修正 H1→H4 跳级与加粗段落转标准 H2/H3 | 标题树无跳级 | 低 |
| `OP_11B` | `STR_CORE_0011` | 泛化小标题改为问题维度标题 | `headings_only` | 将“性能表现”改为“重复精度与温漂实测参数” | `F_ART_10 >= 0.85` | 低 |
| `OP_11C` | `STR_CORE_0011` | 超长无标题正文切分补小节 | `headings_only` | >800 字连续块按主题自然边界插 H2/H3 | 最大无标题段长 ≤800 字 | 低 |
| `OP_12A` | `STR_CORE_0012` | Fan-Out 最差 20% 子问缺口定位 | 诊断层 | 识别重排分 <0.45 的高价值衍生子问 | 匹配 `subquery_fact` | 低 |
| `OP_12B` | `STR_CORE_0012` | 子问授权事实白名单装配 | 知识层 | 锁定支撑新增小节的 ≥2 条 A/B 级 `fact_id` | 缺事实即熔断 | 低 |
| `OP_12C` | `STR_CORE_0012` | 独立 H2/H3 子问解答小节插入 | `section_insert` | 新增 200–400 字独立小节（直答+数据+出处） | `F_QRY_02` 提升 ≥0.10 | 中高 |
| `OP_13A` | `STR_CORE_0013` | 未引 A/B 级独家事实差集召回 | 知识层 | 检索 `valid_period @> t0` 未覆盖独家事实 | `authorized_fact_ids` 非空 | 低 |
| `OP_13B` | `STR_CORE_0013` | 授权量化统计数据受控注入 | `target_paragraphs` | 以数值+单位+条件+出处替换模糊形容词 | `cited_fact_ids` 100% 合法 | 高（严防 `E01/E04`） |
| `OP_13C` | `STR_CORE_0013` | 官方资质/实证案例受控注入 | `target_paragraphs` | 注入脱敏交付台账、检测号或官方公告事实 | 闭卷 0 冲突 | 中高 |
| `OP_13D` | `STR_CORE_0013` | 注入后跨段定性表述级联扫描 | 全文核验 | 检查新注入事实是否与他段旧形容词矛盾 | `cascade_conflict_count == 0` | 高 |
| `OP_14A` | `STR_CORE_0014` | 不适用工况/人群独立声明插入 | `section_insert` | 紧跟参数表/优势后插入授权排除边界（禁放首句） | 位置在参数之后、`E01=0` | 中 |
| `OP_14B` | `STR_CORE_0014` | 性能退化边界与前置约束补充 | `section_insert` | 客观列出温度/材质/样本量等性能边界条件 | 绑定 `boundary_spec` | 中 |
| `OP_14C` | `STR_CORE_0014` | 客观替代方案指引 | `section_insert` | 针对不适用工况给出中性技术替代方向 | 零恶意贬损竞品 | 低 |
| `OP_15A` | `STR_CORE_0015` | 口语词旁注补充正式标准术语 | `global_lexical` | 采用“口语词（标准术语）”增量并存，**不删口语词** | BM25 分 ≥ 原稿 | 低 |
| `OP_15B` | `STR_CORE_0015` | 英文缩写首次补全中文全称 | `global_lexical` | 首次出现专业缩写补齐标准全称 | 缩写解析率 100% | 低 |
| `OP_15C` | `STR_CORE_0015` | 全文同义异名混乱统一 | `global_lexical` | 依据 `terminology_glossary` 统一同一概念命名 | `F_SEM_C03 >= 0.90` | 低 |
| `OP_15D` | `STR_CORE_0015` | 明显错误专业术语修正 | `global_lexical` | 修正拼写或概念误用（严禁改注册商标） | 商标词零变动 | 中 |
| `OP_15E` | `STR_CORE_0015` | 术语上位/下位实体关系补充 | `paragraph` | 补明专有产品所属行业标准大类 | 行业大类词覆盖 | 低 |
| `OP_16A` | `STR_CORE_0016` | HTTP 状态与重定向修复工单 | `technical_metadata` | 输出 4xx/5xx/多跳重定向修复建议 | 正文 `edit_ratio == 0.0` | 零 |
| `OP_16B` | `STR_CORE_0016` | `robots.txt`/WAF 合规放行配置单 | `technical_metadata` | 针对公开页生成合规搜索爬虫放行建议 | 严禁暴露私有路径 | 零 |
| `OP_16C` | `STR_CORE_0016` | SPA/CSR 静态预渲染整改单 | `technical_metadata` | 针对 JS 空壳页建议 SSR/SSG 预渲染 | 复测 `F_AX_C02 <= 0.15` | 零 |
| `OP_16D` | `STR_CORE_0016` | 语义化 HTML 标签补齐清单 | `technical_metadata` | 建议补充 `<article>/<h1-h3>/<table>` 语义标签 | `F_AX_C01` 提升 | 零 |
| `OP_17A` | `STR_CORE_0017` | 过期 `SUPERSEDED` 数值定向替换 | `target_paragraphs` | 依据双时态 `ACTIVE` 新事实精准替换过期数值 | `F_FCT_C03 == 0` | 高 |
| `OP_17B` | `STR_CORE_0017` | 跨段隐式定性表述级联同步 | 全文非冻结块 | 同步修正所有受旧数值影响的定性句（防 EditPropBench） | `cascade_conflict_count == 0` | 高 |
| `OP_17C` | `STR_CORE_0017` | 多源矛盾 `DISPUTED` 阻断转人工 | 决策门控 | 发现未裁决矛盾直接短路 `HOLD_PUBLISH` | 严禁自动选边 | 零（防错） |
| `OP_18A` | `STR_CORE_0018` | 零字节修改放行与健康报告 | `none` | 输出完整诊断摘要，原文 SHA-256 逐字节不变 | `actual_edit_ratio == 0.0` | 零 |
| `OP_18B` | `STR_CORE_0018` | 高流量高引用稳态保护锁 | `none` | 对高权稳态页触发保护，杜绝负向扰动 | 零 LLM 调用 | 零 |
| `OP_18C` | `STR_CORE_0018` | 净效用 ≤ 0 理性经济退避 | `none` | CP-SAT 目标 ≤ 0 自动选择 `NO_OP` | 记录全部未选原因 | 零 |

*(注：共 59 项原子微操作编码，完整覆盖全部 18 条冻结种子策略，对应第五章 18 张策略卡中的全部细分动作。)*


---

# 附录 E：策略与八大 AI 平台证据矩阵（独立复用版）

> **受控单元格词表（严格限定 6 值）**：`有正向实验证据` ｜ `有负向实验证据` ｜ `结果不一致` ｜ `仅有间接证据` ｜ `待验证` ｜ `无公开证据`。  
> **科学边界铁律**：绝不将模拟/固定 5 源纯生成实验结论直接等同于开放公网（L3）真实 App/Web 平台有效；绝不将英文模拟结论外推至国产封闭平台。

| 策略ID与名称 | 豆包 | DeepSeek | Kimi | 文心一言 | 腾讯元宝 | 通义千问 | ChatGPT | Gemini | 关键来源与适用边界 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `STR_CORE_0001` 结论前置 | 仅有间接证据 | 仅有间接证据 | 仅有间接证据 | 仅有间接证据 | 无公开证据 | 仅有间接证据 | 仅有间接证据 | 仅有间接证据 | Lost in the Middle (TACL 24) 首位偏置 |
| `STR_CORE_0002` 结构化摘要 | 有正向实验证据* | 有正向实验证据* | 无公开证据 | 有正向实验证据* | 无公开证据 | 有正向实验证据* | 结果不一致 | 结果不一致 | CNGEO 固定 5 源 +18.79%；Omio 实网点击 −6.5% |
| `STR_CORE_0003` 独立问答块 | 结果不一致* | 结果不一致* | 无公开证据 | 结果不一致* | 无公开证据 | 结果不一致* | 结果不一致 | 结果不一致 | Chen & Koudas 表面 FAQ 低方差 vs 事实问答假设 |
| `STR_CORE_0004` 横向参数对比 | 待验证 | 待验证 | 无公开证据 | 待验证 | 无公开证据 | 待验证 | 有正向实验证据† | 有正向实验证据† | LIVE-GEO 实网 CORE 66.3%–76.3% Top-1 |
| `STR_CORE_0005` 事实定义句 | 待验证 | 待验证 | 无公开证据 | 待验证 | 无公开证据 | 待验证 | 待验证 | 待验证 | 尚缺公开单因素消融实验 |
| `STR_CORE_0006` 数值与条件绑定 | 仅有间接证据 | 仅有间接证据 | 仅有间接证据 | 仅有间接证据 | 无公开证据 | 仅有间接证据 | 仅有间接证据 | 仅有间接证据 | Evidence Fragmentation (26) & VCR (26) |
| `STR_CORE_0007` 时效与年份锚定 | 仅有间接证据‡ | 仅有间接证据‡ | 无公开证据 | 仅有间接证据‡ | 仅有间接证据‡ | 仅有间接证据‡ | 待验证 | 待验证 | Tao et al. (26) 观测半衰期 39/68 天 |
| `STR_CORE_0008` 证据就近引用 | 仅有间接证据 | 仅有间接证据 | 仅有间接证据 | 仅有间接证据 | 无公开证据 | 仅有间接证据 | 有正向实验证据§ | 仅有间接证据 | Aggarwal Cite Sources +27.5% PAWC (模拟) |
| `STR_CORE_0009` 实体名称明确化 | 结果不一致* | 结果不一致* | 无公开证据 | 结果不一致* | 无公开证据 | 结果不一致* | 结果不一致§ | 结果不一致§ | CNGEO 关键词 +25.84% vs Aggarwal 堆砌 −8.3% |
| `STR_CORE_0010` 段落语义自包含 | 仅有间接证据 | 仅有间接证据 | 仅有间接证据 | 仅有间接证据 | 无公开证据 | 仅有间接证据 | 仅有间接证据 | 仅有间接证据 | Late Chunking (24) 切片上下文机理 |
| `STR_CORE_0011` 层级标题重构 | 待验证 | 待验证 | 无公开证据 | 待验证 | 无公开证据 | 待验证 | 仅有间接证据§ | 仅有间接证据§ | SAGEO Arena (KDD 26) 结构字段效应 |
| `STR_CORE_0012` 问题覆盖补充 | 待验证 | 待验证 | 无公开证据 | 待验证 | 无公开证据 | 待验证 | 仅有间接证据 | 仅有间接证据 | Query Fan-Out (26) & AgentGEO (26) |
| `STR_CORE_0013` 缺失事实补充 | 待验证 | 待验证 | 无公开证据 | 待验证 | 无公开证据 | 待验证 | 结果不一致†§ | 结果不一致†§ | Aggarwal +30.6% vs LIVE-GEO 数值失真反证 |
| `STR_CORE_0014` 适用边界与限制 | 待验证 | 待验证 | 无公开证据 | 待验证 | 无公开证据 | 待验证 | 仅有间接证据 | 仅有间接证据 | VCR (`arXiv:2608.11390`) 反夸大机理 |
| `STR_CORE_0015` 关键术语规范 | 结果不一致*§ | 结果不一致*§ | 无公开证据 | 结果不一致*§ | 无公开证据 | 结果不一致*§ | 结果不一致§ | 结果不一致§ | CNGEO +13.48% vs SAGEO BM25 −14% |
| `STR_CORE_0016` 技术可读性(AX) | 仅有间接证据 | 仅有间接证据 | 仅有间接证据 | 仅有间接证据 | 仅有间接证据 | 仅有间接证据 | 仅有间接证据 | 仅有间接证据 | 各平台官方爬虫文档（物理必要前提） |
| `STR_CORE_0017` 事实冲突消解 | 待验证 | 待验证 | 无公开证据 | 待验证 | 无公开证据 | 待验证 | 仅有间接证据 | 仅有间接证据 | EditPropBench (26) + 合规底线 |
| `STR_CORE_0018` 保持原文(`NO_OP`) | 有正向实验证据¶ | 有正向实验证据¶ | 待验证 | 有正向实验证据¶ | 待验证 | 有正向实验证据¶ | 有正向实验证据¶ | 有正向实验证据¶ | SearchPilot 85.2% 无效 + Aggarwal 表 2 Rank-1 保护 |
| *反面参考：关键词堆砌* | 待验证 | 待验证 | 无公开证据 | 待验证 | 无公开证据 | 待验证 | 有负向实验证据§ | 有负向实验证据§ | Aggarwal 表 1 录得 −8.3% PAWC |

> `*` CNGEO 固定 5 源纯生成协议；`†` LIVE-GEO 实网评测；`‡` Tao et al. 160,860 条中文实网观测相关性；`§` 英文受控/模拟环境；`¶` 高权页防损伤对照基线价值。


---

# 附录 F：特征—问题—策略映射矩阵（完整可配置索引）

> **工程用途**：直接对应 `configs/decision_table.yaml` 中的问题诊断与候选召回映射规则，覆盖全部 20 项冻结特征、首批插件特征与全部 18 条核心种子策略。

| 缺陷编码 | 缺陷中文描述 | 严重等级 | 触发特征表达式（首版初始阈值，待 `9B3-001` 标定） | 映射候选策略（有序） | 无法满足前置/事实时兜底动作 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `DEF_AX_BLOCKED` | 页面不可抓取或重度 JS 空壳 | `S_BLOCKER` | `F_AX_01 == 0 OR F_AX_C02 > 0.30` | `STR_CORE_0016` | 短路 `AX_FIX_ONLY` |
| `DEF_FACT_CONFLICT` | 含过期 `SUPERSEDED` 或错误事实 | `S_BLOCKER` | `F_FCT_C03 > 0 OR F_FCT_C02 < 1.0` | `STR_CORE_0017`, `STR_CORE_0007` | 遇 `DISPUTED` 短路 `HOLD_PUBLISH` |
| `DEF_TOPIC_MISMATCH` | 文章与目标业务主题严重偏离 | `S_HIGH` | `F_ART_01 < 0.25 AND F_QRY_01 < 0.20` | 无微创策略 | 短路 `RETARGET_TOPIC` |
| `DEF_GENRE_MISMATCH` | 文体表达与查询意图严重错配 | `S_MEDIUM` | `F_SEM_C06 < 0.35 AND F_HIST_C01 == 0` | `STR_CORE_0004`, `STR_CORE_0003` | 极端错配转 `CHANGE_FORMAT` |
| `DEF_LOW_ENTITY_COV` | 标题与首屏缺少标准实体/查询核心词 | `S_HIGH` | `F_ART_03 < 0.70 OR F_SEM_C01 < 0.65` | `STR_CORE_0009` | 无新增事实要求 |
| `DEF_MISSING_UNIQUE_FACTS` | 缺租户已有 A/B 级一手独家量化事实 | `S_HIGH` | `F_FCT_C05 >= 1 OR (F_ART_05 < 5 AND F_ART_06 < 3)` | `STR_CORE_0013` | 无有效 A/B 级事实时转 `REQUEST_MISSING_FACTS` |
| `DEF_UNSOURCED_CLAIMS` | 核心断言缺权威出处或引文不完整 | `S_HIGH` | `F_ART_07 < 0.60 OR F_FCT_C01 > 0.35 OR F_FCT_C04 < 0.60` | `STR_CORE_0008`, `STR_CORE_0013` | 无真实出处时转 `REQUEST_MISSING_FACTS` |
| `DEF_EVIDENCE_FRAG` | 数值、工况条件与出处跨段分散 | `S_HIGH` | `F_ART_09 > 0.50 OR F_EXT_C04 < 0.70` | `STR_CORE_0006`, `STR_CORE_0008` | 无 `condition_spec` 则跳过 |
| `DEF_TEMPORAL_DETACHED` | 时效敏感数值缺年份或用相对时间词 | `S_HIGH` | `F_ART_13 < 0.60 AND F_ART_06 > 0` | `STR_CORE_0007` | 缺确定年份严禁伪造（防 `E05`） |
| `DEF_MISSING_SPEC_TABLE` | 对比/评测意图缺少规整参数表 | `S_HIGH` | `F_ART_11 < 0.50 AND intent IN (comparison, review)` | `STR_CORE_0004`（依赖 `0013`） | 缺 `numeric_spec` 转 `REQUEST_MISSING_FACTS` |
| `DEF_SUBQUERY_BLIND_SPOT` | Fan-Out 最差 20% 衍生子问未覆盖 | `S_HIGH` | `F_QRY_02 < 0.45` | `STR_CORE_0012`（依赖 `0013`）, `STR_CORE_0003` | 缺 `subquery_fact` 转 `REQUEST_MISSING_FACTS` |
| `DEF_MISSING_LEAD_ANSWER` | 首段前 250 字未直出核心结论 | `S_MEDIUM` | `F_ART_08 == 0 AND F_ART_02 NOT IN (legal, narrative)` | `STR_CORE_0001` | 首段冻结则跳过 |
| `DEF_POOR_HEADINGS` | H1–H3 跳级或泛化无信息小标题 | `S_MEDIUM` | `F_ART_10 < 0.60 AND char_count >= 600` | `STR_CORE_0011`（依赖 `0009`） | 高流量页锁定 H1 仅改 H2/H3 |
| `DEF_DANGLING_ANAPHORA` | 段首裸代词/跨段回指致切片语义断裂 | `S_MEDIUM` | `F_ART_15 < 0.75 OR F_EXT_C02 > 0.30` | `STR_CORE_0010`（依赖 `0009`） | 先行词有歧义则跳过 |
| `DEF_MISSING_DEFINITION` | 定义意图或新概念缺单句标准定义 | `S_MEDIUM` | `F_EXT_C01 == 0 AND intent == definition` | `STR_CORE_0005` | 缺 `official_definition` 跳过 |
| `DEF_MISSING_BOUNDARY` | 营销词偏高或选型文缺适用边界限制 | `S_MEDIUM` | `F_RSK_C01 > 3.0 OR (intent IN (review, comparison) AND has_boundary_fact)` | `STR_CORE_0014`（表后） | 缺授权 `boundary_spec` 严禁自编 |
| `DEF_LONG_DOC_NO_SUMMARY` | 非高流量超长文（>2500字）缺顶部要点 | `S_LOW` | `char_count > 2500 AND F_STR_C03 < 0.50 AND F_HIST_C01 < 2` | `STR_CORE_0002` | 高流量页硬禁用 |
| `DEF_TERM_INCONSISTENT` | 同实体多别名混用或缺行业标准术语 | `S_LOW` | `F_SEM_C03 < 0.80 OR F_SEM_C02 < 3.0` | `STR_CORE_0015`（依赖 `0009`） | 缺术语表跳过；严禁删口语词 |
| `DEF_NO_ACTIONABLE_GAP` | 已达高稳态或所有改写扣除成本后 ≤ 0 | `S_NONE` | `F_HIST_C01 == 2 AND F_HIST_C02 >= 0.60 AND F_FCT_C03 == 0` 或 CP-SAT $\le 0$ | `STR_CORE_0018 (NO_OP)` | 零字节修改放行保护 |


---

# 附录 G：策略冲突、前置与交互关系矩阵（18 条种子策略完整图谱）

> **图例说明**：
> - `M`：硬互斥（`CONFLICTS_WITH`，CP-SAT 施加 $z_a + z_b \le 1$，对称边）
> - `P→`：行策略是列策略的**硬前置**（`PRECEDES`，`AddImplication(z_col, z_row)`，且执行序行先于列）
> - `S-`：同块软冲突（施加负交互惩罚 $M_{jk} < 0$ 或同块互斥）
> - `S+`：候选正向协同（文献/机理支持，首版冷启动 $M_{jk}=0$，待实验标定）
> - `·`：无直接约束（按 `precedence_rank` 自然偏序排列）

## G.1 18×18 策略关系全矩阵（行→列）

| 策略 (rank) | 01 | 02 | 03 | 04 | 05 | 06 | 07 | 08 | 09 | 10 | 11 | 12 | 13 | 14 | 15 | 16 | 17 | 18 |
| :--- | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: |
| **01** (50) | — | S- | · | · | · | · | · | · | · | · | · | · | · | · | · | · | · | M |
| **02** (55) | S- | — | · | · | · | · | · | · | · | · | · | · | · | · | · | · | · | M |
| **03** (60) | · | · | — | · | · | · | · | · | · | · | · | · | · | · | · | · | · | M |
| **04** (30) | · | · | · | — | · | · | S+ | · | · | · | · | · | · | P→* | · | · | · | M |
| **05** (20) | · | · | · | · | — | · | · | · | · | · | · | · | · | · | S+ | · | · | M |
| **06** (25) | · | · | · | · | · | — | S+ | S+ | · | · | · | · | · | · | · | · | · | M |
| **07** (28) | · | · | · | S+ | · | S+ | — | · | · | · | · | · | · | · | · | · | · | M |
| **08** (22) | · | · | · | · | · | S+ | · | — | · | · | · | · | S+ | · | · | · | · | M |
| **09** (10) | · | · | · | · | · | · | · | · | — | P→ | P→ | · | · | · | P→ | · | · | M |
| **10** (35) | · | · | · | · | · | · | · | · | · | — | · | · | · | · | · | · | · | M |
| **11** (15) | · | S+ | · | · | · | · | · | · | · | · | — | · | · | · | · | · | · | M |
| **12** (40) | · | · | · | · | · | · | · | · | · | · | · | — | · | · | · | · | · | M |
| **13** (18) | · | · | P→ | P→ | · | · | · | S+ | · | · | · | P→ | — | · | · | · | · | M |
| **14** (45) | · | · | · | · | · | · | · | · | · | · | · | · | · | — | · | · | · | M |
| **15** (12) | · | · | · | · | S+ | · | · | · | · | · | · | · | · | · | — | · | · | M |
| **16** (5) | · | · | · | · | · | · | · | · | · | · | · | · | · | · | · | — | · | · |
| **17** (8) | · | · | · | · | · | · | S+ | · | · | · | · | · | · | · | · | · | — | M |
| **18** (999) | M | M | M | M | M | M | M | M | M | M | M | M | M | M | M | · | M | — |

> `*` `STR_04 → STR_14` 在对比/评测体裁中作为硬前置（确保适用边界置于参数表之后）；在无参数表的非对比体裁中降级为软偏序。  
> **全局默认无环拓扑顺序（`precedence_rank` 升序）**：`STR_16(5) → STR_17(8) → STR_09(10) → STR_15(12) → STR_11(15) → STR_13(18) → STR_05(20) → STR_08(22) → STR_06(25) → STR_07(28) → STR_04(30) → STR_10(35) → STR_12(40) → STR_14(45) → STR_01(50) → STR_02(55) → STR_03(60) → STR_18(999)`。经 Kahn 拓扑验证，18 节点全图 **0 环路**。


---

# 附录 H：S0–S13 策略生命周期审计与状态守卫规范

> **基线严格对齐**：沿用 `9B-1` 图 12、`9A-3` `ADR-006` 与 `02` 手册第四章冻结的 **14 状态枚举（`S0_LATENT_PATTERN` 至 `S13_DORMANT_ARCHIVE`）**，消除 `GEO-021` 历史计数错误。

## H.1 十四状态转移守卫全表（供 WP09 `src/geo/strategies/lifecycle.py` 直接编码）

| 当前状态 | 允许转移目标状态 | 必须满足的准入门禁条件 | 是否需要人工审批/双签名 | 是否允许生产决策池召回 |
| :--- | :--- | :--- | :--- | :--- |
| `S0_LATENT_PATTERN` | `S1_HYPOTHESIS` | 完成 13 字段候选假设卡与残差/文献线索登记 | 否（研究员登记） | 否 |
| `S1_HYPOTHESIS` | `S2_CANDIDATE_DSL`, `S12_RETIRED_NEGATIVE` | 通过反例初筛并编译为合法 `GEO-DSL` JSON | 否（自动校验） | 否 |
| `S2_CANDIDATE_DSL` | `S3_NOVELTY_AUDIT`, `S12_RETIRED_NEGATIVE` | 通过四级 DSL 校验（Schema + 特征注册表 + DAG 无环 + 互斥对称） | 否 | 否 |
| `S3_NOVELTY_AUDIT` | `S4_OFFLINE_L1`, `S12_RETIRED_NEGATIVE` | 通过 7 层行为去重（防换皮旧策略与撞墓碑） | **是（人工快审立项）** | 否 |
| `S4_OFFLINE_L1` | `S5_SIM_RAG_L2`, `S12_RETIRED_NEGATIVE` | 冻结基准文集闭卷事实冲突 = 0、冻结块 0 字节改动、无重排悬崖 | 否（自动门控） | 否 |
| `S5_SIM_RAG_L2` | `S6_LIVE_RCT_L3`, `S12_RETIRED_NEGATIVE` | L2 沙盒筛选通过 + 提交锁定版本号的预注册 `ExperimentPlan` | **是（人工批复预算与合规）** | 否 |
| `S6_LIVE_RCT_L3` | `S7_CONDITIONAL_CANARY`, `S12_RETIRED_NEGATIVE` | 独立确认集 L3 整群 RCT 95% CI 下界 > 0 且全部安全护栏零退化（`E3`） | **是（统计+人工双签名）** | 仅限预注册实验组 |
| `S7_CONDITIONAL_CANARY` | `S8_PRODUCTION`, `S11_REVERIFY_OR_REVISE` | 晋级 `S8` 须跨时段 + 跨行业独立复现（`E4`）；不及预期转 `S11` | **晋级 `S8` 须双签名** | **是（限指定平台/行业灰度）** |
| `S8_PRODUCTION` | `S9_MONITORING` | 正式入池后立即挂载常态滚动监控与金丝雀基准 | 否（自动挂监控） | **是（正式生产池）** |
| `S9_MONITORING` | `S10_DECAY_ALERT` | 剔除金丝雀大盘漂移后：Betting CS 上界 $<0$、CUSUM 越界或安全红线违约 | 否（自动告警降权） | **是（正常监控）** |
| `S10_DECAY_ALERT` | `S11_REVERIFY_OR_REVISE` | 自动下调排序权重并触发定向复测工单 | **转入强制人工复核** | 降权待复测（高风险即时暂停） |
| `S11_REVERIFY_OR_REVISE` | `S8_PRODUCTION`, `S7_CONDITIONAL_CANARY`, `S13_DORMANT_ARCHIVE`, `S12_RETIRED_NEGATIVE` | 复测有效恢复 `S8`；子域有效缩域降 `S7`；平台变动暂时失效入 `S13`；确认结构性有害入 `S12` | **是（全部出口须人工裁决）** | 暂停主推 |
| `S12_RETIRED_NEGATIVE` | **无（永久终态墓碑）** | 永不物理删除，永久供 WP10 与系统四行为去重拦截 | — | **永久禁止** |
| `S13_DORMANT_ARCHIVE` | `S5_SIM_RAG_L2` | 历史实验证据永久保留；仅当金丝雀检测目标平台发生大改版时经审批探测再激活 | **是（人工批准再激活）** | 否（休眠归档） |

> **跨级非法跃迁拦截规则**：任何未列入上表“允许转移目标状态”的迁移（如 `S2 → S8`、`S5 → S7`、`S12 → 任何状态`）必须被 `LifecycleGuard` 立即拒绝并抛出 `ERR_ILLEGAL_LIFECYCLE_TRANSITION`。


---

# 附录 I：GEO-DSL JSON Schema、校验实例与数据库映射

> **说明**：完整 Schema 与 5 条核心合法策略 JSON 实例（`STR_CORE_0009`、`STR_CORE_0002`、`STR_CORE_0015`、`STR_CORE_0008`、`STR_CORE_0013`）亦载于 [第二卷 第九章](file:///e:/RAG/phase10/02_第二卷_WP09精细化策略库_第4至9章.md)。本附录提供面向 WP09 测试套件的 **3 个完整非法 JSON 反例**（含精确拦截错误码）、**递归谓词求值参考代码** 与 **PostgreSQL 18 映射表**。

## I.1 三类完整非法 JSON 测试用例（供 `tests/unit/test_dsl_validator.py` 直接使用）

### 非法实例 1：破坏三元分离 + 越权关闭冻结块保护
```json
{
  "schema_version": "geo_dsl_v1.0",
  "strategy_id": "STR_CORE_0001",
  "version": "1.0.0",
  "name": "违规混入实时引用率与解锁冻结块",
  "live_citation_rate": 0.42,
  "mechanism_spec": {"summary": "测试非法额外属性与冻结块常量违约拦截。", "target_defects": ["d1"], "expected_effect_axes": ["c1"], "known_risks": []},
  "conditions": {"applicable_all": [], "exclusion_any": []},
  "fact_requirements": {"requires_new_facts": false, "required_fact_types": [], "min_source_tier": "NONE"},
  "graph_relations": {"conflicts_with": ["STR_CORE_0018"], "requires_prior": [], "precedence_rank": 50},
  "execution_program": {"primitives": ["LEAD_ANSWER_SYNTHESIS"], "edit_scope": "lead_paragraph", "slot_instruction_template": "测试指令模板"},
  "hard_constraints": {"respect_frozen_blocks": false, "no_fact_mutation": true, "max_edit_ratio": 0.1, "max_shrink_ratio": 0.1},
  "model_attributes": {"edit_cost": 0.02, "action_layer": "structure", "is_noop": false, "is_technical_only": false}
}
```
- **预期拦截错误码**：`ERR_DSL_SCHEMA_ADDITIONAL_PROP (live_citation_rate)`、`ERR_DSL_FROZEN_CONST_VIOLATION (respect_frozen_blocks must be true)`。

### 非法实例 2：非规范简写 ID + 引用未注册特征
```json
{
  "schema_version": "geo_dsl_v1.0",
  "strategy_id": "STR_01",
  "version": "1.0.0",
  "name": "违规简写策略编号与幽灵特征字段",
  "mechanism_spec": {"summary": "测试旧简写命名与未注册特征拦截。", "target_defects": ["d1"], "expected_effect_axes": ["c1"], "known_risks": []},
  "conditions": {"applicable_all": [{"op": "GT", "field": "x_art.F_UNKNOWN_99", "value": 0.5}], "exclusion_any": []},
  "fact_requirements": {"requires_new_facts": false, "required_fact_types": [], "min_source_tier": "NONE"},
  "graph_relations": {"conflicts_with": ["STR_CORE_0018"], "requires_prior": [], "precedence_rank": 50},
  "execution_program": {"primitives": ["LEAD_ANSWER_SYNTHESIS"], "edit_scope": "lead_paragraph", "slot_instruction_template": "测试指令模板"},
  "hard_constraints": {"respect_frozen_blocks": true, "no_fact_mutation": true, "max_edit_ratio": 0.1, "max_shrink_ratio": 0.1},
  "model_attributes": {"edit_cost": 0.02, "action_layer": "structure", "is_noop": false, "is_technical_only": false}
}
```
- **预期拦截错误码**：`ERR_DSL_ID_PATTERN (STR_01)`、`ERR_DSL_UNKNOWN_FEATURE (F_UNKNOWN_99)`。

### 非法实例 3：前置循环依赖（A 依赖 B，B 依赖 A）
- 若 `STR_DISC_0001.graph_relations.requires_prior = ["STR_DISC_0002"]` 且 `STR_DISC_0002.graph_relations.requires_prior = ["STR_DISC_0001"]` → L3 Kahn 图检测返回 `ERR_DSL_CYCLE_DETECTED: ["STR_DISC_0001", "STR_DISC_0002"]`。

## I.2 无副作用递归 JSON AST 谓词求值参考实现

```python
from typing import Any

def eval_predicate(node: dict[str, Any], ctx: dict[str, Any]) -> bool:
    op = node["op"]
    if op == "AND":
        return all(eval_predicate(c, ctx) for c in node["children"])
    if op == "OR":
        return any(eval_predicate(c, ctx) for c in node["children"])
    if op == "NOT":
        return not eval_predicate(node["child"], ctx)
    val = ctx.get(node["field"])
    if val is None:
        return False  # 缺失特征保守判 False，防止误触发
    target = node["value"]
    if op == "EQ": return val == target
    if op == "NE": return val != target
    if op == "LT": return val < target
    if op == "LE": return val <= target
    if op == "GT": return val > target
    if op == "GE": return val >= target
    if op == "IN": return val in target
    if op == "NOT_IN": return val not in target
    if op == "BETWEEN": return target[0] <= val <= target[1]
    raise ValueError(f"Unsupported predicate op: {op}")
```

## I.3 GEO-DSL 与 PostgreSQL 18 表字段映射规范

| DSL JSON 路径 | 数据库表与列 | 同步规则 |
| :--- | :--- | :--- |
| `strategy_id`, `version` (转为整数/语义映射) | `geo_core.geo_strategies (strategy_id, version_num)` | 复合不可变主键；改内容必须升版 |
| 整份合法 DSL JSON | `geo_core.geo_strategies.dsl_payload` | JSONB 存储，入库前必过 L1–L3 校验 |
| `model_attributes` + `hard_constraints` | `geo_core.geo_strategies.static_attrs_16` | 自动投影为定长数值属性字典供二期模型消费 |
| `graph_relations.conflicts_with` / `requires_prior` / `soft_conflicts_with` | `geo_core.strategy_graph_edges` | 同事务物化写入 `CONFLICTS_WITH` / `PRECEDES` / `SYNERGIZES_WITH` |
| *(物理隔离，不在 DSL 内)* | `geo_core.geo_strategies.lifecycle_status` | 仅由 `LifecycleGuard` 与 `audit_logs` 驱动迁移 |
| *(物理隔离，不在 DSL 内)* | `geo_strategies (eb_alpha, eb_beta)` + PIT 视图 | 仅由 T3 结算归因流水线按 `available_at <= decided_at` 更新 |


---

# 附录 J：完整决策、组合优化与统计实验数学模型汇编

> **规范声明**：本附录汇集第一至第四卷全部核心数学公式，并保证**每一个变量、下标与常数均给出显式定义**。

## J.1 缺陷归一化严重度模型（第十章）

对正向健康特征（越大越好，目标健康值 $\theta_d^{\text{target}}$、下界 $\theta_d^{\text{floor}}$，满足 $\theta_d^{\text{target}} > \theta_d^{\text{floor}}$）：
$$s_d = \text{clip}\!\left(\frac{\theta_d^{\text{target}} - x_d}{\theta_d^{\text{target}} - \theta_d^{\text{floor}}},\; 0,\; 1\right)$$
对负向风险特征（越小越好，健康上限 $\theta_d^{\text{target}}$、极值上限 $\theta_d^{\text{ceil}}$，满足 $\theta_d^{\text{ceil}} > \theta_d^{\text{target}}$）：
$$s_d = \text{clip}\!\left(\frac{x_d - \theta_d^{\text{target}}}{\theta_d^{\text{ceil}} - \theta_d^{\text{target}}},\; 0,\; 1\right)$$

## J.2 方案零 10 因素冷启动启发式排序净效用（第十一章，非因果增量！）

$$U_j^{\text{cold}} = \left(w_1 G_j + w_2 E_j^{\text{cred}} P_{j,p,u} + w_3 \tilde{e}_j^{\text{EB}}\right) - \lambda_{\text{unc}} \hat{\sigma}_j - \left(\alpha_c c_j^{\text{edit}} + \alpha_r r_j^{\text{scope}} + \alpha_f R_j^{\text{fact}} + \alpha_h f_j^{\text{fail}}\right)$$
- $G_j \in [0,1]$：策略 $j$ 命中的目标缺陷最大归一化严重度；
- $E_j^{\text{cred}} \in \{0.35, 0.55, 0.80, 1.00\}$：对应 `E1/E2/E3/E4` 证据等级先验；
- $P_{j,p,u} \in [0.20, 1.00]$：目标 `(platform, surface)` 匹配系数；
- $\tilde{e}_j^{\text{EB}} \in [0,1]$：经验贝叶斯正向后验均值归一化值（0 样本取保守先验 `0.25`）；
- $\hat{\sigma}_j = \sqrt{\frac{\alpha_j \beta_j}{(\alpha_j+\beta_j)^2(\alpha_j+\beta_j+1)}}$：Beta 共轭后验不确定性标准差（$\alpha_0=2, \beta_0=6 \Rightarrow \hat{\sigma}_0 \approx 0.144$）；
- $c_j^{\text{edit}}, r_j^{\text{scope}}, R_j^{\text{fact}}, f_j^{\text{fail}} \in [0,1]$：分别为归一化编辑成本、修改范围、事实风险与近 30 天历史失败率（$f_j^{\text{fail}} = -\text{neg\_fail\_rate\_30d}$）；
- 初始权重（待 `9B3-001` 30 篇盲测标定）：$w_1=0.45, w_2=0.25, w_3=0.30, \lambda_{\text{unc}}=0.35$（高流量/漂移期 $0.70$）, $\alpha_c=0.20, \alpha_r=0.15, \alpha_f=0.20, \alpha_h=0.40$。

## J.3 OR-Tools CP-SAT 12 维约束整数规划模型（第十二章）

整数缩放因子 $S = 10{,}000$，决策变量 $z_j \in \{0,1\}$、交互辅助变量 $y_{jk} \in \{0,1\}$：
$$\max_{\mathbf{z}, \mathbf{y}} \sum_{j=1}^{M} \lfloor S \cdot U_j + 0.5 \rfloor z_j + \sum_{(j,k) \in \mathcal{I}} \lfloor S \cdot M_{jk} + 0.5 \rfloor y_{jk}$$
$$\text{s.t.}\quad
\begin{cases}
z_a + z_b \le 1, & \forall (a,b) \in E_{\text{hard}} \cup E_{\text{block\_excl}} \\
z_b \le z_a, & \forall (a \prec_{\text{req}} b) \in E_{\text{req}} \\
\sum_{j=1}^M z_j \le K_{\max} & (\text{默认 } 3) \\
\sum_{j=1}^M \lfloor S \cdot r_j^{\max} \rfloor z_j \le \lfloor S \cdot R_{\text{edit,max}} \rfloor & (\text{高流量 } 0.10, \text{常规 } 0.20) \\
\sum_{j=1}^M \Delta L_j^{\max} z_j \le L_{\text{add,max}} & (\text{增字预算}) \\
\sum_{j=1}^M \lfloor S \cdot \text{cost}_j \rfloor z_j \le \lfloor S \cdot B_{\text{cost}} \rfloor & (\text{API 费用预算}) \\
y_{jk} = z_j \cdot z_k, & \forall (j,k) \in \mathcal{I} \\
z_j = 0, & \text{若缺授权事实、风险超限或目标块全冻结}
\end{cases}$$
最优目标值 $\le 0 \implies \mathbf{z}^* = \mathbf{0}$ (`NO_OP`)；否则对 $S^* = \{j: z_j^*=1\}$ 按 `(precedence_rank, strategy_id)` 运行 Kahn 拓扑排序输出 $\boldsymbol{\pi}^*$。

## J.4 修正版整群配对 + CUPED 样本量公式与漂移统计量（第八章、第十五章）

1. **文章级嵌套方差与整群配对 CUPED 样本量**（彻底修正 `GEO-013`/`GEO-014`）：
   $$\sigma_0^2 \approx p_0(1 - p_0)\frac{1 + (R - 1)\rho_{\text{run}}}{R},\quad \text{DEFF} = 1 + (m - 1)\rho_{\text{ICC}},\quad \sigma_{\text{art}}^2 = \frac{\sigma_0^2 \cdot \text{DEFF}}{m}$$
   $$N_{\text{pairs}} = \left\lceil \frac{2(z_{1-\alpha/2} + z_{1-\beta})^2 \, \sigma_{\text{art}}^2 \, (1 - \rho_{\text{pair}}) \, (1 - r_{\text{pre}}^2)}{\Delta^2} \right\rceil$$
   其中 $p_0$ 为基线引用率、$R$ 为单题重复次数、$\rho_{\text{run}}$ 为同题重复相关、$m$ 为单文查询数、$\rho_{\text{ICC}}$ 为文内查询相关、$\rho_{\text{pair}}$ 为配对相关、$r_{\text{pre}}$ 为事前基线与事后结果相关（CUPED 方差降幅严格为 $r_{\text{pre}}^2$，剩余方差为 $1 - r_{\text{pre}}^2$）、$\Delta$ 为最小待检绝对效应（百分点）。
2. **单侧下滑 CUSUM 漂移统计量**（作用于金丝雀去势后的配对差值序列 $d_t$）：
   $$S_0 = 0,\qquad S_t = \max\!\left(0,\; S_{t-1} + (\mu_0 - d_t - k)\right)$$
   当 $S_t > h$ 时触发 `S9 → S10_DECAY_ALERT`（参考漂移容忍半幅 $k$ 与报警阈值 $h$ 按目标平均链长 ARL 与实测方差标定）。
3. **文章发布龄期指数衰减因子**：
   $$w_{\text{age}}(t_0) = \exp\!\left(-\frac{\ln 2 \cdot (t_0 - t_{\text{pub}})}{H_{\text{half}}}\right)$$
   其中高时效行业初始探索参考 $H_{\text{half}} = 39$ 天、低时效行业 $68$ 天（Tao et al., 2026）。


---

# 附录 K：14 步决策流程、`RankerPort` 协议与 13 类处置动作速查

## K.1 13 类冻结处置动作精确枚举（对齐 `02` 手册 L3153）

```python
from enum import StrEnum

class ActionMode(StrEnum):
    # P1–P5 拦截、熔断与克制退避（全部跳过正文 LLM 生成）
    HOLD_PUBLISH = "HOLD_PUBLISH"                    # P1: 存在 DISPUTED 冲突或全过期无替代事实
    REJECT_UNRECOVERABLE = "REJECT_UNRECOVERABLE"    # P2: 解析损坏或冻结占比>=95%或上下文双缺
    AX_FIX_ONLY = "AX_FIX_ONLY"                      # P3: F_AX_01==0 爬虫/JS 阻塞，仅出 STR_16 工单
    REQUEST_MISSING_FACTS = "REQUEST_MISSING_FACTS"  # P4: 核心缺口均缺 A/B 级授权事实，输出补采清单
    NO_OP = "NO_OP"                                  # P5: 高稳态保护或 CP-SAT 最优净效用 <= 0
    # P6–P8 结构级战略分流（需人工确认）
    RETARGET_TOPIC = "RETARGET_TOPIC"                # P6: 主题与问题簇严重错位
    SPLIT_ARTICLES = "SPLIT_ARTICLES"                # P7: 超长多意图大杂烩需拆篇
    CHANGE_FORMAT = "CHANGE_FORMAT"                  # P8: 表达体裁与查询意图根本错配
    # P9–P13 受控内容生成与多载体派生（下发 OptimizationPlan）
    FULL_RESTRUCTURE = "FULL_RESTRUCTURE"            # P9: 仅限零流量新稿/烂稿闭卷重构（高流量禁用）
    INJECT_FACTS = "INJECT_FACTS"                    # P10: 以 STR_13/17 事实注入或冲突消解为主
    ADJUST_ORG = "ADJUST_ORG"                        # P11: 以 STR_01/02/04/11/14 信息结构重组为主
    MICRO_EDIT = "MICRO_EDIT"                        # P12: 局部低改幅微创（<=0.15）
    MERGE_AND_DERIVE = "MERGE_AND_DERIVE"            # P13: 多源合并与多载体原生派生
```

## K.2 可热插拔 `StrategyRankerPort` 协议与 14 步编排骨架

```python
from typing import Protocol, Any
from datetime import datetime

class StrategyRankerPort(Protocol):
    """方案零 / 二期方案一(LightGBM+校准) / 方案三+(LoRA) 统一替换接口"""
    policy_id: str

    def rank(
        self,
        features: dict[str, float],
        defects: list[dict[str, Any]],
        feasible_strategies: list[dict[str, Any]],
        platform_id: str,
        surface_type: str,
        as_of_ts: datetime,
    ) -> list[dict[str, Any]]:
        """返回每条候选的 raw_rank_score, score_type, calibrated_uplift(冷启动为None),
        uncertainty_std, risk_prob, explanation_payload"""
        ...
```

### 14 步方案零核心执行检查清单
1. **Step 1**：RLS 租户注入 + 契约校验 + 锁死 UTC `decided_at`。
2. **Step 2**：Document IR 解析 + 四级冻结块字节 SHA-256（损坏 → `REJECT_UNRECOVERABLE`）。
3. **Step 3**：AX 体检短路检查（`F_AX_01 == 0` → `AX_FIX_ONLY`）。
4. **Step 4**：双时态 `factual_claims` 检索（`DISPUTED` → `HOLD_PUBLISH`）。
5. **Step 5**：版本化 PIT 特征抽取（校验 `available_at <= decided_at`，记录 `computation_mode`）。
6. **Step 6**：稳态保护与极端结构初筛（高流量护栏 / `RETARGET_TOPIC` / `SPLIT_ARTICLES`）。
7. **Step 7**：召回活跃池（`S7/S8` 或实验指定 `S6` + `NO_OP`）及关系图。
8. **Step 8**：无副作用 JSON AST 谓词求值过滤。
9. **Step 9**：事实白名单硬门控（核心缺口全缺事实 → `REQUEST_MISSING_FACTS`）。
10. **Step 10**：负知识墓碑拦截 + PIT CBR 相似案例召回。
11. **Step 11**：调用 `StrategyRankerPort.rank()` 计算 10 因素冷启动净效用（显式标非因果）。
12. **Step 12**：严格标记 `decision_mechanism` 与真实 `exploration_prob`（`deterministic_rule` 必为 `None`）。
13. **Step 13**：单线程确定性 OR-Tools CP-SAT 求解 + Kahn 拓扑排序（目标 $\le 0$ → `NO_OP`）。
14. **Step 14**：组装 `OptimizationPlan`（绑定冻结块与授权 `fact_id`）并 ACID 落盘 `generation_runs`。


---

# 附录 L：待验证假设总表与分阶段实验验证计划

> **科学谦抑纪律**：本附录集中登记第十阶段研究产生的全部待验证假设（`H-01`–`H-14`）及关联的前九阶段未闭环遗留问题（保持 `OPEN / NEEDS_EXPERIMENT`，**0 条误标为 `RESOLVED`**），确保任何研发决策均可追溯至对应的实证检验计划。

| 假设编号 | 关联旧遗留号 | 核心待验证假设 | 当前证据状态 | 验证实验设计（阶段与规模） | 判定通过 / 证伪量化标准 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `H-01` | `GEO-026` | 本机 RTX 4070 8GB 显存可分时稳定运行 `BGE-M3` + `bge-reranker-v2-m3` + 闭卷核验核（峰值 ≤ 7.2GB） | `【待验证假设】` | 硬件压测脚本（编码第 1 周） | 峰值显存 ≤ 7.2GB、无 OOM/PCIe 换页、单篇 < 600ms |
| `H-02` | `GEO-032` | 中文闭卷原子事实核验 + 跨段级联扫描器在 30 篇中文陷阱集上可检出 >90% 隐式矛盾 | `【待验证假设】` | 30 篇人工植入陷阱集盲测（L1） | 致命错误 `E01/E04/E05` 漏检率 = 0%，误报率 < 15% |
| `H-03` | `9B3-001` | 方案零 10 因素冷启动权重与 `edit_cost` 设定在跨行业样例上不发生过度 `NO_OP`（>80%）或漏保护高流量页 | `【待验证假设】` | 30 篇跨行业盲测集 ±20% 权重网格敏感性测试 | 健康高流量页 `NO_OP` 率 = 100%；明显缺陷稿触发率 65%–90%；Top-3 Kendall $\tau \ge 0.80$ |
| `H-04` | `GEO-037` | `STR_CORE_0015`（口语+标准术语并存）与 `STR_CORE_0009`（实体自然覆盖）在中文混合检索中不触发 SAGEO −14% 掉分 | `【存在争议】` | 三臂消融：原稿 vs 直接替换 vs 增量并存（本地混合检索 + DeepSeek Web 试点） | 混合检索 MRR ≥ 原稿且无堆砌惩罚 |
| `H-05` | `GEO-023` | 本地混合检索 + 重排沙盒分与真实平台（DeepSeek Web 等）引用率具可用正秩相关 $\rho_{2,3}$ | `【待验证假设】` | Pilot001（40 对文章双轨评测计算 Spearman $\rho_{2,3}$） | $\hat{\rho}_{2,3} \ge 0.45$ 才允许作 L2 筛选代理；否则仅作防掉分护栏 |
| `H-06` | `GEO-010` / `013` | 实测中文公网嵌套观测的真实 $\hat{\rho}_{\text{ICC}}$、$\hat{\rho}_{\text{pair}}$ 与同题重复相关 $\hat{\rho}_{\text{run}}$ | `【待验证假设】` | Pilot001 40 对 × 3 问 × $R=10$ 次 LMM 方差分解 | 输出真实实测参数用于反算二期确认实验精确样本量 |
| `H-07` | — | 注入租户 A/B 级一手独家事实（`STR_13`）+ 参数对比表（`STR_04`）在真实公网显著跑赢 `NO_OP` 与同字数纯润色 | `【待验证假设】` | Pilot001 及 P2 确认性配对 RCT（DeepSeek Web + 豆包双端） | `M04/M08` 整群 Bootstrap 95% CI 下界 > 0 且护栏 0 退化 |
| `H-08` | — | 对非高流量长文应用 `STR_02`（结构化摘要）可在不损伤自然点击前提下提升引用率 | `【存在争议】` | 分层对照（零流量新稿 vs 中流量存量页） | 监测 `M04` 与 `M13` 双指标；若 `M13` 下跌 >3% 则收缩至纯第三方载体 |
| `H-09` | `GEO-033` | 多策略执行顺序（如 `STR_13 → STR_04` vs `STR_04 → STR_13`、`STR_11 → STR_02`）在中文受控生成与实网上存在显著顺序效应 | `【待验证假设】` | 二期 OofA-COA 正交顺序小样本消融 | 检验顺序主效应显著性以决定是否需动态排序而非固定 `precedence_rank` |
| `H-10` | `GEO-024` | 20–30 条冻结金丝雀锚点题 + BOCPD 变点检测可及时捕获平台静默升级并有效去势 | `【待验证假设】` | 跨 3–6 个月连续金丝雀日志 + 人工核对平台官方发版日志 | 重大发版检出率 ≥ 80%，月度误报 < 1 次 |
| `H-11` | `GEO-007` | 数据达标后 LightGBM `lambdarank` vs `rank_xendcg` 在高噪 GEO 排序组上的真实胜负 | `【待验证假设】` | 二期 150–300 组 T3 样本 5 折整群前向交叉验证 | 盲测 `NDCG@3` 与验证折校准后净收益误差双优者胜出 |
| `H-12` | `GEO-009` | 独立验证折 Platt / 保序回归校准后进入 CP-SAT 可显著降低过度修改与错误 `NO_OP` 决策率 | `【待验证假设】` | 二期消融：未校准排序分 vs 校准后增量输入 CP-SAT | ECE 显著下降且留出测试集净商业效用提升 |
| `H-13` | `9B3-003` | 方案三+ 异方差 `log_var` 头 vs Deep Ensemble + 共形预测在 150–300 组中小样本上的不确定性覆盖率 | `【待验证假设】` | 二期方案三+ 离线消融对照 | 90% 共形预测区间真实覆盖率 ∈ [87%, 93%] |
| `H-14` | `GEO-002/003` | 方案零 / 方案一在严格同预算、同资料白名单条件下显著超越“顶级单提示词 + 旗舰 LLM”基线 | `【待验证假设】` | 同预算公网配对盲测（`B0`–`B3` 公平打擂） | 综合引用增益 + 防损伤护栏 + 幻觉拦截率显著胜出 |


---

# 附录 M：WP08–WP10 面向 Codex 的工程实施总清单

> **当前工程起点**：Alembic `0008_wp06b_governance`（111 项测试通过）；WP07 统一大模型接口准备开发；WP06 真实 Embedding 尚未完成验收（WP08 须自带 `cpu_fallback` 通道以免被 WP06 阻塞）。

## M.1 推荐开发冲刺顺序与依赖关系

```mermaid
flowchart LR
    WP06B["已完成: WP06-B (111 测试通过, 0008迁移)"] --> WP08["Sprint 1: WP08 解析+冻结块+PIT特征 (0009迁移)"]
    WP06B --> WP09["Sprint 1 (可并行): WP09 GEO-DSL+18策略+S0-S13"]
    WP08 --> WP10["Sprint 2: WP10 方案零14步+CP-SAT+13动作"]
    WP09 --> WP10
    WP07["并行推进: WP07 LLMProviderAdapter"] --> WP11["下游衔接: WP11-WP13 计划/受控生成/双硬门控"]
    WP10 --> WP11
```

## M.2 WP08 / WP09 / WP10 交付文件、依赖与验收门禁对照表

| 工作包 | 核心新增/修改文件 | 唯一允许新增迁移 | 核心第三方依赖（商用合规许可） | 必过自动化测试与硬验收门禁 |
| :--- | :--- | :--- | :--- | :--- |
| **WP08** | `src/geo/document_processing/{ir.py, html_parser.py, md_parser.py, freeze.py, ax_audit.py}`<br>`src/geo/features/{manifest.py, pit_store.py, plugins.py, extractors/*.py}`<br>`configs/feature_manifest_v1.json`<br>`tests/unit/{test_ir_freeze.py, test_features.py, test_pit_leakage.py}` | `0009_wp08_feature_scope.py`（`feature_values` 增 `scope_key`, `available_at` 并更新唯一约束） | `beautifulsoup4` (MIT)<br>`lxml` (BSD-3)<br>`markdown-it-py` (MIT)<br>`trafilatura>=1.8` (Apache-2.0)<br>`jieba` (MIT) | ① 冻结块 1 字节篡改拦截；<br>② GFM 表格行列/单位/表注保真；<br>③ 20 冻结项（含 `F_EV_DIR` 12 维标量展开）+ 插件项 10 样例 100% 可复现；<br>④ PIT 未来 1 秒泄漏测试 100% 隔离；<br>⑤ 无 GPU 零 Key 下 `cpu_fallback` 全绿 |
| **WP09** | `src/geo/strategies/{dsl_schema.json, models.py, validator.py, predicate_eval.py, lifecycle.py, loader.py, combination_check.py}`<br>`configs/strategies/STR_CORE_0001..0018.json`<br>`src/geo/infrastructure/db/repos/strategy_repo.py`<br>`tests/unit/{test_dsl_validator.py, test_lifecycle_guard.py}` | 无（完全复用现有 `geo_strategies` 与 `strategy_graph_edges`） | `jsonschema>=4.23` (MIT)<br>`pydantic>=2` (MIT) | ① 18 条 `STR_CORE_*.json` 全部通过 L1–L3 校验；<br>② 3 类非法反例（额外动态属性 / `STR_01` 简写 / 环依赖）精确报错拦截；<br>③ `NO_OP` 与 16 条正文策略对称互斥校验通过；<br>④ `S2→S8` 非法跨级状态跃迁被拒；<br>⑤ `AND/OR/NOT` 递归谓词真值表测试通过 |
| **WP10** | `src/geo/decision/{actions.py, ranker_port.py, cold_start_ranker.py, gating.py, solver_cpsat.py, scheme_zero.py}`<br>`configs/decision_table.yaml`<br>`src/geo/infrastructure/db/repos/run_repo.py`<br>`tests/unit/{test_gating.py, test_solver.py}`<br>`tests/integration/test_scheme_zero_cases.py` | 无（完全复用现有 `generation_runs` 与 `failure_cases`） | `ortools>=9.11` (Apache-2.0)<br>`numpy` (BSD-3)<br>`pyyaml` (MIT) | ① CP-SAT 12 类约束逐项单测通过；<br>② `num_search_workers=1` 连续 50 次决策逐字段 100% 确定复现；<br>③ `deterministic_rule` 下 `exploration_prob=None`，`randomized_exploration` 下 $p_b \in (0,1]$；<br>④ 100% 复现 `9B-3` 原三案例 + 第十八章新三案例；<br>⑤ 单篇 CPU 决策耗时 `< 200ms` 且无任何文案将启发式分描述为引用率涨幅 |

## M.3 Codex 开发防越界铁律
1. 领域层 `src/geo/domain/` 严禁 `import` FastAPI、SQLAlchemy、OR-Tools 基础设施细节或任何外部 LLM SDK。
2. 严禁创建 `src/geo/training/` 或 `src/geo/discovery/` 空目录（仅在 `domain/ports.py` 维护 `StrategyRankerPort` 与 `FeatureExtractorPlugin` 协议）。
3. 所有遗留问题（`GEO-006..043`、`9B3-001..003`）在未经真实压测或实网实验闭环前，**严禁标记为 `RESOLVED`**。


---

# 附录 N：参考文献与原始效果证据索引（15 项全要素核验版）

> **核验纪律**：本索引全部文献均已通过联网核查确认真实存在、作者、发表会议/期刊与 arXiv/官方链接。凡仅经由公开摘要、官方页面或项目既有归档核对而未抓取带分页排版 PDF 精确页码者，在“相关页码”栏如实标注 `见对应章节（在线核验，精确页码待本地归档 PDF 核对）`，**绝不编造虚假页码或虚构实验数值**。

## N.1 核心 GEO 与生成式搜索实证文献（15 要素完整卡片）

### [Ref-01] GEO: Generative Engine Optimization（生成式引擎优化奠基论文）
1. **中英文标题**：*GEO: Generative Engine Optimization*（《GEO：生成式引擎优化》）
2. **作者**：Pranjal Aggarwal, Vishvak Murahari, Tanmay Rajpurohit, Ashwin Kalyan, Karthik Narasimhan, Ameet Deshpande
3. **发表时间**：2023 年 11 月（arXiv）/ 2024 年 8 月（KDD 正式发表）
4. **发表会议或期刊**：ACM SIGKDD 2024（KDD '24）
5. **DOI / arXiv**：`arXiv:2311.09735`
6. **原文链接**：`https://arxiv.org/abs/2311.09735` · `https://github.com/GEO-optim/GEO`
7. **相关章节**：Section 3 (GEO-Bench), Section 4 (Evaluation Metrics: PAWC & Subjective Impression), Section 5 (Experimental Results)
8. **相关页码**：见原文 Section 4–5（在线核验，精确页码待本地 PDF 复核）
9. **实验表格或图片编号**：Table 1（9 种改写策略主结果表）、Table 2（按传统 SERP 排位 1–5 分层的全员优化相对变化表）
10. **关键原文短引及中文翻译**：*"GEO methods can boost visibility by up to 40% in generative engine responses... Keyword Stuffing performs poorly."*（“GEO 方法可在生成式引擎回答中将可见度相对提升高达 40%……而传统关键词堆砌表现不佳。”）
11. **实验数据**：Table 1 相对未优化基线 PAWC 变化：Quotation Addition **+40.9%**（主观印象 +28.0%）、Statistics Addition **+30.6%**（主观印象 +22.8%）、Fluency Optimization **+28.0%**（+13.5%）、Cite Sources **+27.5%**（+13.5%）、Keyword Stuffing **−8.3%**；Table 2 全员改写时 Rank-1 约 **−20% 至 −30%**，Rank-5 约 **+90% 至 +115%**（注：均为相对变化百分比，非绝对百分点）。
12. **实验对象**：GEO-Bench（10,000 条多领域英文查询及配套网页候选源）
13. **实验条件**：**固定 Top-5 检索上下文模拟生成环境**（辅以少量 Perplexity.ai 测试），不模拟上游开放 Web 抓取与重排
14. **局限性**：固定候选源设定忽略检索掉分与多采用者竞争拥挤；英文为主；PAWC 为相对词数权重而非真实业务点击
15. **对当前项目的支持程度**：`【原始论文证据】` 奠定策略假设起点与关键词堆砌反证，但**不可直接外推为中文开放公网效果**

---

### [Ref-02] AutoGEO（自动偏好挖掘与协作式 GEO）
1. **中英文标题**：*What Generative Search Engines Like and How to Optimize Web Content Cooperatively*（《生成式搜索引擎偏好什么及如何协作优化网页内容》）
2. **作者**：Yujiang Wu, Shanshan Zhong, Yubin Kim, Chenyan Xiong（CMU 等）
3. **发表时间**：2025 年 10 月（arXiv）/ 2026 年（ICLR 2026）
4. **发表会议或期刊**：ICLR 2026
5. **DOI / arXiv**：`arXiv:2510.11438`
6. **原文链接**：`https://arxiv.org/abs/2510.11438` · `https://proceedings.iclr.cc/paper_files/paper/2026/file/dd5dfba659a7ec010414de1c1debdeb4-Paper-Conference.pdf`
7. **相关章节**：Preference Mining, `AutoGEO_API` & `AutoGEO_Mini` (GRPO), Global Multi-Adopter Analysis
8. **相关页码**：见原文主实验及 Global 博弈节（项目 9A-1/9A-3 已归档复核）
9. **实验表格或图片编号**：主评测表及 Global 博弈分析表
10. **关键原文短引及中文翻译**：提出自动挖掘生成式引擎规则并训练低成本重写模型，同时揭示全局多采用者博弈下的总体可见度坍塌效应。
11. **实验数据**：`AutoGEO_Mini` 需 2×A100 40GB+（52 小时）GRPO 训练；在全员采用（Global）博弈设定下 Overall 分由 20.18 跌回 19.23；且检索 Hit@20 存在显著掉分风险。
12. **实验对象**：多领域英文搜索问答基准
13. **实验条件**：离线模拟检索与 LLM 生成评测环境
14. **局限性**：重微调成本高且平台更新易失效；全员采用下呈现零和博弈
15. **对当前项目的支持程度**：`【原始论文证据】` 直接支撑 `ADR-002`（首期不微调专用改写大模型）与“必须靠一手独家事实打破零和”的路线判断

---

### [Ref-03] C-SEO Bench（对话式 SEO 竞争基准与反证）
1. **中英文标题**：*C-SEO Bench: Does Conversational SEO Work?*（《C-SEO Bench：对话式搜索引擎优化真的有效吗？》）
2. **作者**：Haritz Puerto, Martin Gubri, Tommaso Green, Seong Joon Oh, Sangdoo Yun（Naver AI Lab 等）
3. **发表时间**：2025 年 6 月（arXiv）/ 2025 年 12 月（NeurIPS 2025）
4. **发表会议或期刊**：NeurIPS 2025 (Datasets and Benchmarks Track)
5. **DOI / arXiv**：`arXiv:2506.11097`
6. **原文链接**：`https://arxiv.org/abs/2506.11097`
7. **相关章节**：Multi-Actor Competitive Evaluation, Retrieval Position vs Content Rewriting
8. **相关页码**：见原文实验结果节（在线核验）
9. **实验表格或图片编号**：多任务/多采用者对比主表
10. **关键原文短引及中文翻译**：证实多数现有文本改写 C-SEO 方法在竞争环境下无效甚至负向，检索排名位置影响力远大于单页改写。
11. **实验数据**：54 组配置测试中仅 3 组录得统计显著正增益；上下文检索排位影响力约为最佳文本改写的 **7.7 倍**；随采用者密度升高增益迅速递减至零和拥挤。
12. **实验对象**：多领域问答与商品推荐对话搜索基准
13. **实验条件**：多主体同步采用竞争模拟环境
14. **局限性**：仍属受控模拟对话搜索而非商业公网端到端发布
15. **对当前项目的支持程度**：`【原始论文证据】` 强力支撑本项目“科学谦抑原则”、`NO_OP` 基准与 `query_cluster_id` 整群防干扰实验设计

---

### [Ref-04] SAGEO Arena（全管线检索增强 GEO 基准）
1. **中英文标题**：*SAGEO Arena: A Realistic Environment for Evaluating Search-Augmented Generative Engine Optimization*（《SAGEO Arena：评估检索增强型 GEO 的真实环境》）
2. **作者**：Kim et al.
3. **发表时间**：2026 年 2 月（arXiv）/ 2026 年（KDD 2026）
4. **发表会议或期刊**：ACM SIGKDD 2026
5. **DOI / arXiv**：`arXiv:2602.12187`
6. **原文链接**：`https://arxiv.org/abs/2602.12187` · `https://openreview.net/pdf/5f494f6a2f210b7a67b08f919ea81879de2aa60d.pdf`
7. **相关章节**：Full Pipeline Retrieval→Reranking→Generation Analysis, Stage-Aware Optimization
8. **相关页码**：见原文阶段消融节（在线及 9A-3 归档核验）
9. **实验表格或图片编号**：全管线各阶段退化分析表（Table 2/3）
10. **关键原文短引及中文翻译**：揭示朴素文本改写在上游 BM25 与重排阶段引发掉分，而结构化字段与阶段感知优化可缓解退化。
11. **实验数据**：纯 BM25 检索下盲目术语替换掉分约 **−14%**，且存在重排悬崖（~5.8%）；保留标题/HTML 结构字段有效稳固首阶段召回。
12. **实验对象**：开源全管线 RAG（BM25 / Dense Retrieval + Reranker + LLM Generation）
13. **实验条件**：英文多阶段检索增强模拟环境
14. **局限性**：使用开源检索与重排栈模拟，非商业闭源搜索引擎内部真实权重
15. **对当前项目的支持程度**：`【原始论文证据】` 直接指导 `STR_CORE_0009`（实体全称保 BM25）、`STR_CORE_0015`（口语+标准术语并存防掉分）与 WP13 本地重排门控

---

### [Ref-05] AgentGEO（引用失败诊断与手术式微创）
1. **中英文标题**：*Diagnosing and Repairing Citation Failures in Generative Engine Optimization*（《生成式引擎优化中的引用失败诊断与修复》）
2. **作者**：Zhihua Tian et al.
3. **发表时间**：2026 年 3 月（arXiv）/ 2026 年（NeurIPS 2026 Poster）
4. **发表会议或期刊**：NeurIPS 2026
5. **DOI / arXiv**：`arXiv:2603.09296`
6. **原文链接**：`https://arxiv.org/abs/2603.09296` · `https://github.com/Ch1nyzzz/AgentGEO`
7. **相关章节**：Citation Failure Taxonomy, Diagnostic Repair Framework
8. **相关页码**：见原文失败分类与微创编辑节（在线核验）
9. **实验表格或图片编号**：失败模式分布与诊断修复对比表
10. **关键原文短引及中文翻译**：识别不同管线阶段的引用失败模式，以定向手术式微创替代千篇一律的全文改写。
11. **实验数据**：约 **43%** 主题相关网页在生成回答中录得零引用；采用诊断驱动 ~5% 局部微创显著优于盲目全文重写。
12. **实验对象**：多领域英文搜索文档与引文评测集
13. **实验条件**：代理诊断迭代修复模拟评测
14. **局限性**：未解决若原文系虚假内容时微创反而放大错误页面的合规风险（`9A-1` 审计已指出）
15. **对当前项目的支持程度**：`【原始论文证据】` 直接支撑第十章“特征→缺陷→定向微创策略”诊断范式与 `MICRO_EDIT` 设计

---

### [Ref-06] CNGEO（《中文生成式引擎优化》，《软件学报》2026）
1. **中英文标题**：《中文生成式引擎优化》（*Chinese Generative Engine Optimization / CNGEO*）
2. **作者**：李彤、吴荣榜、李清昊、贾贵、高翔宇、范举、徐恪（中国人民大学、清华大学）
3. **发表时间**：2026 年（第 37 卷第 12 期）
4. **发表会议或期刊**：《软件学报》（*Journal of Software*）
5. **DOI / arXiv**：见 `jos.org.cn` 2026 Vol.37 No.12
6. **原文链接**：`http://www.thucsnet.com/wp-content/papers/2026_52_TongLi.pdf` · `https://github.com/litonglab/CNGEO`
7. **相关章节**：第 3–4 节（CNGEO 数据集、8 类中文改写策略与四平台评测）
8. **相关页码**：见《软件学报》2026 年第 37 卷第 12 期主文（9A-1/9A-3 核验主文结论，第 4 节细粒度 4×8 单元格明细待归档 PDF 终核）
9. **实验表格或图片编号**：中文四平台 × 策略综合可见度对比表
10. **关键原文短引及中文翻译**：首次构建覆盖金融、医疗、法律、教育、科技、生活 600 题的中文 GEO 基准并评测国内主流引擎。
11. **实验数据**：600 道中文查询、492,000 次生成；四平台平均可见度提升：文心一言 **14.60%**、DeepSeek **12.50%**、通义千问 **11.29%**、豆包 **8.57%**；策略相对提升前三：关键词强化 **+25.84%**、结构化摘要 **+18.79%**、专业术语增强 **+13.48%**，其余策略 5.62%–8.9%。
12. **实验对象**：文心一言、DeepSeek、通义千问、豆包
13. **实验条件**：**固定 5 篇候选中文信源的纯生成评测协议**（未经过开放公网抓取与上游 BM25/向量检索重排）
14. **局限性**：固定 5 源协议无法检验关键词强化/术语增强在上游检索重排阶段的掉分风险，与 SAGEO 存在跨范式矛盾
15. **对当前项目的支持程度**：`【原始论文证据】` 最权威的中文场景初始策略参考，但必须受控于中文混合检索与 L3 公网复验

---

### [Ref-07] 中文生成式搜索引擎大样本引用实证（Tao et al., 2026）
1. **中英文标题**：*What Do Chinese-Language Generative Search Engines Cite and Surface? A Large-Scale Empirical Study*（《中文生成式搜索引擎引用与呈现什么？大规模实证研究》）
2. **作者**：Tao et al.
3. **发表时间**：2026 年 7 月
4. **发表会议或期刊**：arXiv 预印本
5. **DOI / arXiv**：`arXiv:2607.15771`
6. **原文链接**：`https://arxiv.org/abs/2607.15771`
7. **相关章节**：Selective Surfacing, Timeliness Half-Life, Parametric Knowledge vs RAG, Web vs App Divergence
8. **相关页码**：见原文主结果节（在线核验）
9. **实验表格或图片编号**：8 界面引用分布与半衰期回归表
10. **关键原文短引及中文翻译**：揭示中文引擎呈高度选择性引用，且同平台 Web 与 App 端底层检索与呈现存在系统性割裂。
11. **实验数据**：4 中文平台 × Web/App 双端（8 界面）、614 题 × 3 次复现、清洗后 **160,860 条引文主数据集**；品牌整体选择率仅 **8.3%**；高时效查询有效半衰期 **39 天**、低时效 **68 天**；约 **13%** 品牌曝光无对应检索源（源自参数记忆）；跨源出现频次与内容契合度为关键预测因子。
12. **实验对象**：国内四大主流中文生成式搜索引擎 Web 端与 App 端
13. **实验条件**：真实商业中文平台开放公网大样本观测研究（非随机改写干预 RCT）
14. **局限性**：属观测性相关分析，不能直接得出单页改写因果效应量
15. **对当前项目的支持程度**：`【真实平台实验】【原始论文证据】` 直接支撑 `surface_type` 强制分端隔离、`F_HIST_C03` 39/68 天半衰期、`STR_CORE_0007` 年份锚定与多载体矩阵战略

---

### [Ref-08] What Drives AI Citations?（Chen & Koudas, 2026）
1. **中英文标题**：*What Drives AI Citations? Content, Retrieval and Model Knowledge in Generative Engine Optimization (GEO)*（《什么驱动 AI 引用？GEO 中的内容、检索与模型知识》）
2. **作者**：Mahe Chen, Nick Koudas（多伦多大学）
3. **发表时间**：2026 年 10 月
4. **发表会议或期刊**：arXiv 预印本
5. **DOI / arXiv**：`arXiv:2610.15033`
6. **原文链接**：`https://arxiv.org/abs/2610.15033`
7. **相关章节**：Within-Site Fixed Effects Variance Decomposition
8. **相关页码**：见原文方差分解主节（在线及 9A-2 核验）
9. **实验表格或图片编号**：同站固定效应方差解释表
10. **关键原文短引及中文翻译**：底层检索机制与既有模型知识对 AI 引用的决定作用远大于页面级表面优化技巧。
11. **实验数据**：近 **160,000 次回答**（主集 143,249 次）同站固定效应分析显示：引擎内部检索排位解释 **32%** 的同站引用方差，而 FAQ 块、摘要框、Schema 等 14 项页面表面特征合计仅解释 **2.8%**。
12. **实验对象**：商业生成式搜索引擎真实回答与被引用网页
13. **实验条件**：大规模同站固定效应观测实证
14. **局限性**：英文为主；观测性分解侧重既有页面表面标记，未涵盖独家一手新事实注入干预
15. **对当前项目的支持程度**：`【原始论文证据】` 彻底粉碎“靠表面 FAQ/Schema 就能大幅涨引用”的伪神话，确立“检索匹配 + 一手独家事实”核心战略

---

### [Ref-09] LIVE-GEO（实网发布 GEO 生存基准）
1. **中英文标题**：*Do GEO Gains Survive the Live Web? Evaluating In-the-Wild Visibility Gains of Generative Engine Optimization via LIVE-GEO*（《GEO 增益能在真实公网存活吗？基于 LIVE-GEO 的野外可见度评估》）
2. **作者**：Runze Kong et al.
3. **发表时间**：2026 年 10 月 31 日
4. **发表会议或期刊**：arXiv 预印本
5. **DOI / arXiv**：`arXiv:2611.01126`
6. **原文链接**：`https://arxiv.org/abs/2611.01126`
7. **相关章节**：In-the-Wild Evaluation, Cross-Engine Disagreement, Numerical Faithfulness Audit
8. **相关页码**：见原文主评测节（在线核验）
9. **实验表格或图片编号**：跨引擎 Top-1 胜率与一致性矩阵
10. **关键原文短引及中文翻译**：通过在真实公网发布改写网页，揭示三大商业引擎跨平台高度分歧及启发式统计添加的数值失真隐患。
11. **实验数据**：80 虚构品牌 × 18 产品族发布为真实可抓取网页，在 ChatGPT、Gemini、Grok 实测：结构优先方案 CORE 达 **66.3%–76.3%** Top-1；但三大引擎对同一品牌选出相同首选产品的一致率仅为 **48.8%–66.3%**；自动化核查揭露启发式“统计数据增强”大量未通过数值忠实性检查。
12. **实验对象**：ChatGPT、Gemini、Grok 真实联网端
13. **实验条件**：真实公网发布评测（英文商品描述）
14. **局限性**：虚构品牌缺乏真实历史品牌权威积累；未覆盖中文六大平台
15. **对当前项目的支持程度**：`【真实平台实验】【原始论文证据】` 支撑 `STR_CORE_0004` 结构优先、多平台分端独立报告与 WP13 闭卷数值核验

---

### [Ref-10] Beyond the Vacuum（竞争感知二阶组合策略选择）
1. **中英文标题**：*Beyond the Vacuum: Combinatorial Strategy Selection for Competitor-Aware Generative Engine Optimization*（《走出真空：面向竞争者感知 GEO 的组合策略选择》）
2. **作者**：Vaibhav Sourirajan et al.
3. **发表时间**：2026 年
4. **发表会议或期刊**：EMNLP 2026 (Main Conference)
5. **DOI / arXiv**：ACL Anthology `2026.emnlp-main.516`
6. **原文链接**：`https://aclanthology.org/2026.emnlp-main.516.pdf`
7. **相关章节**：Combinatorial Strategy Interaction, Order-2 BOCS
8. **相关页码**：见原文主文（在线核验）
9. **实验表格或图片编号**：组合策略交互与竞争演化表
10. **关键原文短引及中文翻译**：打破单策略孤立选择假设，形式化多策略二阶组合交互与竞争者自适应选择。
11. **实验数据**：证明策略间存在显著二阶拮抗与协同，Order-2 组合选择显著优于孤立单策略与简单加和基线。
12. **实验对象**：多竞争者生成式搜索基准
13. **实验条件**：模拟竞争环境
14. **局限性**：未纳入物理冻结块与跨段事实级联安全约束
15. **对当前项目的支持程度**：`【原始论文证据】` 直接为第十二章 CP-SAT 目标函数引入二阶交互项 $M_{jk} y_{jk}$ 提供理论依据

---

### [Ref-11] Ask Again（生成式引擎回答列表不稳定性与重复采样功效）
1. **中英文标题**：*Ask Again: Answer-List Instability in Generative Engines*（《再问一次：生成式引擎中的回答列表不稳定性》）
2. **作者**：Björn Busch-Geertsema, David Antony Selby, Sebastian Vollmer
3. **发表时间**：2026 年 11 月 23 日
4. **发表会议或期刊**：arXiv 预印本
5. **DOI / arXiv**：`arXiv:2611.30819`
6. **原文链接**：`https://arxiv.org/abs/2611.30819`
7. **相关章节**：Top-1 Flip Rate, Required Monitoring Budgets
8. **相关页码**：见原文主实验节（在线核验）
9. **实验表格或图片编号**：重复查询翻转率与样本预算曲线
10. **关键原文短引及中文翻译**：量化商业生成式引擎同题重复回答的剧烈随机翻转，测算可靠监测所需重复预算。
11. **实验数据**：60,000 条真实部署引擎回答中，重复同一提示词约有 **32%** 的概率导致排名第一的推荐项发生翻转。
12. **实验对象**：商业部署生成式搜索引擎
13. **实验条件**：大样本实网同题重复采样
14. **局限性**：以海外引擎为主，中文平台具体翻转率仍需本项目 Pilot001 实测
15. **对当前项目的支持程度**：`【真实平台实验】【原始论文证据】` 直接证伪早期“重复 3–5 次即可”方案，确立第十五章 $R = 10\text{–}25$ 次高重复采样铁律

---

### [Ref-12] 核心归因、忠实性、级联编辑、反操纵与统计方法文献精要索引（15 要素汇总）

| 编号 | 论文标题与作者 | 会议/期刊与年份 | arXiv / 链接 | 核心实证数据 / 理论结论 | 对本项目的支持边界 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `[Ref-12]` | *Evaluating Verifiability in Generative Search Engines* (Liu, Zhang, & Liang) | EMNLP 2023 Findings | `aclanthology.org` (2023.findings-emnlp) | 审计 Bing Chat/Perplexity 等：仅 **51.5%** 句子被引用完全支撑、仅 **74.5%** 引文真正支持所挂句子 | `【原始论文证据】` 确立 `M09 引文支撑度` 独立于引用率的必要性 |
| `[Ref-13]` | *Enabling Large Language Models to Generate Text with Citations (ALCE)* (Gao, Yen, Yu, & Chen) | EMNLP 2023 | `aclanthology.org` (`github.com/princeton-nlp/ALCE`) | 形式化 Citation Recall 与 Citation Precision（人工一致性 $\kappa \approx 0.698$）；ELI5 上最优模型仍约 50% 缺完整支撑 | `【原始论文证据】` 规范原子论断引文双盲评估体系 |
| `[Ref-14]` | *Lost in the Middle: How Language Models Use Long Contexts* (Liu et al.) | TACL 2024, Vol. 12 | `aclanthology.org` / `arXiv:2307.03172` | 揭示 LLM 长上下文 U 型性能曲线（首尾强、中部严重退化） | `【原始论文证据】` 支撑 `STR_CORE_0001` 结论前置机理 |
| `[Ref-15]` | *Mechanism Design for Generative Engines (VCR)* (Xu, Guo, & Xiong) | arXiv 2026 | `arXiv:2608.11390` | 提出可核验内容奖励机制（VCR），惩罚无根据营销夸大、奖励可核验客观事实 | `【原始论文证据】` 支撑 `F_RSK_C01` 反向 VCR 护栏与 `STR_CORE_0014` 边界披露 |
| `[Ref-16]` | *EditPropBench: Measuring Factual Edit Propagation in Scientific Manuscripts* (Kruthof) | arXiv 2026 | `arXiv:2605.02083` | 局部数值更新在 LLM 编辑中导致 **29.5%–85.2%** 跨段隐式定性表述级联漏改（提出 ERA 指标） | `【原始论文证据】` 直接支撑 `STR_CORE_0013/0017` 强制跨段级联扫描 |
| `[Ref-17]` | *Evidence Fragmentation* (Aloteibi) | *Information* 2026, 17(11) | `mdpi.com/2078-2489/17/11/1129` | 证据跨段分散导致 RAG 召回显著暴跌（0.471） | `【原始论文证据】` 支撑 `F_ART_09`、`STR_CORE_0006/0008` |
| `[Ref-18]` | *Adversarial SEO for LLMs* (Nestaas, Debenedetti, & Tramèr) & *Manipulating LLMs for Product Visibility* (Kumar & Lakkaraju) | ICLR 2025 & arXiv 2024 | `arXiv:2406.18382` / `arXiv:2404.07981` | 证明偏好操纵与 STS 攻击可在真实引擎操控推荐并引发囚徒困境退化 | `【原始论文证据】` 反向划定白帽合规禁区（零投毒、零隐蔽注入） |
| `[Ref-19]` | *MiniCheck* (Tang et al., EMNLP 2024), *FActScore* (Min et al., EMNLP 2023), *FaStFact* (Wan et al., EMNLP 2025 Findings) | EMNLP 2023/2024/2025 | `aclanthology.org` | MiniCheck 770M 达 GPT-4 级事实核验精度且便宜 ~400×；FActScore 奠定原子事实拆解范式 | `【原始论文证据】` 支撑 `F_ART_16` 与 WP13 轻量闭卷原子核验器 |
| `[Ref-20]` | *M3-Embedding (BGE-M3)* (Chen et al., ACL 2024 Findings) & *Late Chunking* (Günther et al., 2024) | ACL 2024 / arXiv 2024 | `arXiv:2402.03216` / `arXiv:2409.04701` | BGE-M3 统一 100+ 语言/8K 长度/稠密+稀疏+多向量检索；Late Chunking 证实切块丢失指代严重伤召回 | `【原始论文证据】` 支撑 WP06/WP08 检索底座与 `STR_CORE_0010` 段落自包含 |
| `[Ref-21]` | *Estimating Means of Bounded Random Variables by Betting* (Waudby-Smith & Ramdas, 2024), *Always Valid Inference* (Johari et al., 2022), *ADWIN* (Bifet & Gavaldà, SDM 2007) | JRSSB 2024 / Mgmt Sci 2022 / SDM 2007 | `arXiv:2010.09686` / `informs.org` | 提供方差自适应随时有效置信序列、防偷看序贯检验与自适应滑窗漂移检测数学保证 | `【原始论文证据】` 替换 `GEO-015` 错误代码，支撑第八章策略失效监测 |
| `[Ref-22]` | *LinUCB* (Li et al., WWW 2010), *Doubly Robust Policy Evaluation* (Dudík et al., ICML 2011), *Causal Forests* (Wager & Athey, JASA 2018), *Subgroup Discovery* (Herrera et al., KAIS 2011) | WWW / ICML / JASA / KAIS | `arXiv:1003.0146` / `icml.cc` / `arXiv:1510.04342` | 奠定阶段 E/F/G 上下文探索、双重稳健离策略评估、异质因果估计与可解释子群挖掘理论基石 | `【原始论文证据】` 支撑第十六、十七章演进与发现算法选型 |
| `[Ref-23]` | *Google OR-Tools CP-SAT*, *Feast Feature Store PIT Docs*, *Docling (IBM)*, *Trafilatura*, *markdown-it-py*, *T/CAPT 026—2026*, *GB 45438—2025* | 官方技术文档与行业/国家标准 | 对应官方仓库及标准发布页 | 确认单线程 `num_search_workers=1` 确定性、PIT Join 规范、商用许可与三区分治合规底线 | `【官方技术文档】` 直接支撑 WP08–WP10 合规与工程落地 |


---

# 附录 O：原始第九阶段冻结设计与第十阶段研究差异表（零静默变更声明）

> **纪律要求**：既有第九阶段技术基线允许被严谨质疑，但任何修改建议必须逐项明示 **7 项评估要素**（原始方案、发现的问题、新证据、修改建议、修改成本、兼容性影响、是否需要实验确认），绝不静默篡改基线。

| 差异ID | 涉及模块 | 1. 原始方案（第九阶段冻结） | 2. 发现的问题 | 3. 新证据 / 工程依据 | 4. 修改建议 | 5. 修改成本 | 6. 兼容性影响 | 7. 是否需实验确认 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **DIFF-01** | WP08 特征存储 (`AUD-F1`) | `9B-3` §2.3 将 12 维 PIT 证据打包为 1 行 `F_EV_DIR` 凑成 20 特征 | `9B-2` `feature_values.numeric_value` 为单标量列，无法存 12 维向量且 `e_dir(+1)` 与 `e_ctx(0)` 方向符号混杂 | `9B-2` DDL 与 `9B-1` 契约 3 核查 | 保留逻辑分组名，在注册表与值表展开为 12 个标量 ID（`F_EV_DIR_01..04` 方向 `+1` + `F_EV_CTX_01..08` 方向 `0`） | 极低（0.5 人日） | **100% 向后兼容**（不改表结构） | 否（类型一致性修复） |
| **DIFF-02** | WP08 数据库唯一键 (`AUD-F4`) | `feature_values` 唯一约束为 `(feature_id, source_article_id, feature_version, as_of_ts)` | `F_QRY_01/02` 绑定查询簇、`F_EV_*` 绑定 `(策略, 平台, 端)`，同文章多查询/多平台写库必然主键冲突 | `9B-2` DDL 审计 | 增量迁移 `0009` 增加 `scope_key TEXT NOT NULL DEFAULT 'article'` 与 `available_at TIMESTAMPTZ NOT NULL` 并纳入唯一索引 | 低（0.5 人日） | 新增默认列，对文章级查询 100% 兼容 | 否（数据库主键缺陷修复） |
| **DIFF-03** | WP08 特征降级与插件增强 (`AUD-F2/F3`) | `F_ART_01/16`、`F_QRY_01/02` 默认依赖真实向量/重排模型；缺少显式营销词与高流量档位特征 ID | 当前 WP06 真实 Embedding 未验收会阻塞 WP08；`STR_02` 禁用条件隐式依赖“高自然流量页”却无特征 ID | 当前 111 项测试进度报告；VCR (`arXiv:2608.11390`)；SearchPilot Omio −6.5% | 增加 `computation_mode (cpu_fallback/neural_verified)`；通过插件挂载 `F_HIST_C01`, `F_RSK_C01`, `F_FCT_C03/05` 等纯 CPU 特征 | 低（1–2 人日） | 100% 兼容（走 `FeatureExtractorPlugin`） | **是**（需测新旧模式 PSI 与特征判别力） |
| **DIFF-04** | WP08 网页正文清洗依赖 | WP08 专项依赖为 `beautifulsoup4/lxml`, `markdown-it-py`, `jieba` | 纯 BS4 对复杂 CMS 网页去噪和静态正文完整度测定需大量手工规则 | `trafilatura` v1.8+ 转为 Apache-2.0（官方验证），中文网页去噪优异且纯 CPU 5–20ms | 建议 WP08 增量引入 `trafilatura>=1.8.0`（Apache-2.0）与 `DocumentIR` `table_payload` 载荷 | 极低（0.5 人日） | 零破坏，100% 兼容 `ArticleSnapshot` | 否（可在 10 篇网页样例直接验证） |
| **DIFF-05** | WP09 `GEO-DSL` 递归谓词与命名统一 | `9B-3` §3.2 表格用 `STR_01`–`18`，§4.4 Schema 正则要求 `STR_CORE_XXXX` 且漏写 `AND/OR/NOT` 递归谓词 | Schema 与 §4.3 文本自相矛盾，无法表达组合 `OR/NOT` 触发条件 | `9B-3` §4.3 vs §4.4 逐行比对 | 全面统一 `STR_CORE_0001..0018`；在 Schema 补齐 `AND/OR/NOT` 递归节点；将扩展字段列为向后兼容 `v1.1-proposal` | 极低（0.5 人日） | 100% 兼容既有 5 条 `v1.0` 实例 | 否（Schema 自洽修复） |
| **DIFF-06** | WP09 `STR_CORE_0018 (NO_OP)` 互斥边 | `9B-3` §4.5 实例 5 `conflicts_with` 仅列 4 条策略 | 漏列其余 12 条正文策略，可能导致 `NO_OP` 与 `STR_CORE_0009` 等被错误同选 | `9B-3` §4.5 实例 5 审计 | 强制补全 `STR_CORE_0018` 与全部 16 条正文策略（`0001–0015, 0017`）对称互斥，并在 `validator.py` 设硬检查 | 极低（0.1 人日） | 逻辑修复，零接口破坏 | 否 |
| **DIFF-07** | WP10 `exploration_prob` 跨文档口径冲突 | `9B-1` 契约 9 写 `exploration_prob`“强制非空”；`9B-2`/`9B-3`/WP10 写 `deterministic_rule` 下必为 `NULL` | 契约文档内部矛盾，若对确定性规则强填 `1.0` 或假数会污染未来 DR-OPE | `9B-1` vs `9B-2` CHECK 约束与 WP10 验收标准核查 | **正式以 `9B-2`/`9B-3`/WP10 为准**：`deterministic_rule` 下 `exploration_prob = NULL`，仅 `randomized_exploration` 强制非空 $p_b \in (0, 1]$ | 零开发成本（仅同步修正契约注释） | 与现有 DB CHECK 100% 一致 | 否 |
| **DIFF-08** | WP10 CP-SAT 确定性与预算维度完善 | `9B-3` §5.3 伪代码未设 `num_search_workers=1`，仅含步数与改幅两维预算 | 多线程 portfolio 搜索在不同机器可能输出不同等价解；缺增字数与 API 成本硬约束 | OR-Tools 官方文档确定性指南；任务书第十二章 12 维约束要求 | 强制 `num_search_workers=1`, `random_seed=42` 与按 `strategy_id` 规范排序建图；补齐 `max_added_chars` 与 `max_cost_cny` 预算约束 | 极低（0.5 人日） | 100% 兼容 WP10 接口 | 否（50 次重复单测即可验） |
| **DIFF-09** | WP10 冷启动排序公式精细化 | `9B-3` §5.3 使用简化 2 项公式 `0.5 * eb_lo + 0.5 * gap_bonus` | 未显式纳入平台匹配度、证据等级、事实风险、历史失败率与不确定性惩罚 | 第十一章 10 因素决策分析；`9B3-001` 遗留问题 | 升级为第 11.3 节 10 因素可配置冷启动净效用公式 $U_j^{\text{cold}}$，权重外置 `decision_table.yaml` | 低（1 人日） | 100% 封装于 `StrategyRankerPort` 内，零上游破坏 | **是**（上线前须在 30 篇盲测集做敏感性标定 `9B3-001`） |
| **DIFF-10** | WP10 13 类动作命名统一与“4+2 指标”口径澄清 | `9B-3` §1.1 简写 `MULTI_CARRIER_DERIVE`，`02` 手册 L3153 为 `MERGE_AND_DERIVE`；两份附件均无“4+2”字面术语 | 枚举拼写不统一易致前后端/单测不匹配；指标术语需与实际冻结字典对齐 | 全库逐字检索核对 | 13 类枚举严格锁死 `02` 手册 L3153 精确名称；第十五章显式建立“4 核心+2 护栏”向 `M01–M14` 与 10 项指标的映射 | 零（枚举规范对齐） | 消除潜在前后端枚举错配 | 否 |


---

# 附录 P：第一版暂不实施功能清单与未来演进路线图

> **工程定力铁律（对齐 `ADR-002`、`ADR-008`、`ADR-009`、`ADR-010` 与 `9A-3` 七档分级）**：严格控制 1–2 人研发团队 + RTX 4070 8GB / 腾讯云 2C2G 首版复杂度，任何不满足数据或硬件前提的功能一律**明确暂缓且严禁建空目录**。

## P.1 第一版明确暂缓或拒绝的功能清单

| 类别 | 功能/技术项 | 暂缓或拒绝理由 | 解锁前置门槛条件 |
| :--- | :--- | :--- | :--- |
| **文档解析（WP08）** | `MinerU` / `Marker` 重型 PDF GPU 解析；全量实时 Playwright 渲染 | 商业许可含附加条款/受限权重 + 争抢 8GB 本地显存 + 2C2G 内存无法承受 Chromium | 客户批量复杂扫描 PDF 刚需出现时优先接入 MIT 许可 `Docling`（本地独立任务队列） |
| **特征工程（WP08）** | `HanLP` 依存句法（`F_EXT_C03`）、大规模同义词表（`F_SEM_C04`）、外部 LLM 逐篇特征抽取 | 首版纯规则+分词已覆盖 >80% 高价值信号；LLM 抽特征破坏确定性与 `<500ms` 延迟预算 | 仅在消融证明现有特征遇到明确瓶颈且有标注集验证提升时增量挂载 |
| **策略库（WP09）** | 自动全网抓取并无人值守写入新策略；`STR_EXT_0002`（权威语气） | 全自动发现可靠性仅 25%–42% 极易污染策略库；权威语气易触发 VCR 夸大惩罚 | 必须经双签名人工审批网关；扩展候选走完整 `S0→S6` 验证链 |
| **决策模型（WP10 二期）** | 方案一（LightGBM LTR + 校准）、方案三+（Cross-Encoder LoRA + PLR/FiLM + 不确定性头） | 当前真实 T3 配对样本为 0，强行用合成/主观标签训练必致过拟合与幻觉决策 | 积累达标 T3 整群配对样本（初探 150–300 组，以学习曲线与 8 项硬门控为准）且修复 `GEO-006..040` 缺陷 |
| **在线探索与因果（中远期）** | LinUCB / CBwK 延迟反馈上下文老虎机、DR-OPE、DoubleML、Causal Forest、Order-2 BOCS | 依赖充足的带非空 $p_b > 0$ 随机探索日志、强重叠度与高维协变量 | 方案零/方案一积累足量真实探索日志且验证 SwitchDR 有效样本量达标 |
| **自主发现系统（系统四）** | DML 残差子群挖掘、无网容器沙盒 LLM-FE、7 层行为去重、Betting CS + ADDIS Online FDR | 必须物理隔离于 `geo_discovery.*` 独立进程，严禁反向拖垮 MVP 交付 | 商业主闭环跑通 + 实测本地沙盒相关性 $\hat{\rho}_{2,3}$ 达标 + 修复 `GEO-015/019/020/041/042` |
| **永久/当前拒绝项** | 从零预训练专用生成 LLM、违反闭源 API 条款的竞品蒸馏、无外部真值的纯 Self-Refine、GA/PSO 在线组合求解、微服务/Kafka/独立向量库（<50 万切片）、未校准综合标量总分 | 已被学术反证、硬件成本、合规红线或代码审计明确淘汰 | 除非未来调用量破百万篇/月且具备合法合规万级精修语料重新评审 `ADR-002` |

## P.2 长期分阶段技术演化总路线（对齐 `ADR-010` 开放式打擂原则）

1. **阶段 1（当前，V1.0 方案零 MVP）**：落地 WP07–WP13 完整商业闭环（Document IR 冻结块 + PIT 20 特征/插件 + 18 种子策略 DSL + 方案零 14 步与单线程 CP-SAT + 双硬门控），同步完成 30 篇中文陷阱集与 `9B3-001` 权重敏感性校准。
2. **阶段 2（V1.1 真实试点与参数化统计更新）**：完成 WP06 真实 `BGE-M3` + `bge-reranker-v2-m3` 8GB 显存压测切换；启动 Pilot001（DeepSeek Web 30–50 对）跑通真实分端采集、实测 $\hat{\rho}_{\text{ICC}}/\hat{\rho}_{\text{pair}}/\hat{\rho}_{2,3}$，以经验贝叶斯平滑更新策略后验并在实验池开始沉淀真实 $p_b > 0$ 日志。
3. **阶段 3（V2.0 方案一 vs 方案三+ 双轨打擂）**：T3 配对数据达标后，在冻结留出盲测集与真实同预算公网对照中公平比较 `NO_OP` / 顶级单 Prompt / 方案零 / 方案一（硬单调 LightGBM + 验证折校准）/ 方案三+（修复全部缺陷后的 LoRA Cross-Encoder），**完全由实证净增益与运维成本裁决优胜者（不预设 DL 必胜）**。
4. **阶段 4（V3.0 受控探索、高维因果与系统四形态 B 自主发现）**：引入延迟反馈 LinUCB/CBwK 与 DR-OPE 提升探索效率；上线物理隔离的系统四离线发现引擎（DML 残差子群发现 + 无网沙盒 LLM-FE + Betting CS/ADDIS + 双签名人工终审），最终形成可持续发现新优化规律与新策略的长期演进飞轮。
