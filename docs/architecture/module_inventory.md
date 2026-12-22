# 六大模块功能矩阵

状态来自当前工程链路和已有隔离验收。研发每次更新本目录及对应 CSV。

## 资料与需求输入

| WP | 名称 | 依赖 | 路径 | 状态 | 证据 | 待办或验收 |
| --- | --- | --- | --- | --- | --- | --- |
| WP01 | 研发环境与项目初始化 |  | pyproject.toml | 基础完成 | tests/test_smoke.py | 锁环境 |
| WP02 | 基础工程架构 | WP01 | src/geo/shared/contracts | 基础完成 | tests/test_v1_contracts.py | 契约兼容 |
| WP04 | 项目及文章管理 | WP02 WP03 | src/geo/api/routes/articles.py | 有条件 | tests/integration/test_article_api.py | 租户内重复提交恢复 |
| WP08 | 文章解析与特征提取 | WP05 | src/geo/application/article_diagnosis.py | 部分 | tests/integration/test_article_diagnosis.py | 七个全缺特征分解 |

## 知识与事实底座

| WP | 名称 | 依赖 | 路径 | 状态 | 证据 | 待办或验收 |
| --- | --- | --- | --- | --- | --- | --- |
| WP03 | 数据库与迁移 | WP01 WP02 | migrations | 有条件 | tests/db | 新库迁移与回退 |
| WP05 | 原始数据与版本保存 | WP03 WP04 | src/geo/document_processing/retention.py | 有条件 | tests/integration/test_version_retention.py | 原文摘要和孤儿对账 |
| WP06 | 知识库与资料导入 | WP03 WP05 | src/geo/application/material_facts.py | 部分 | tests/integration/test_fact_review.py | 过期撤权和冲突重放 |

## 专业决策与策略系统

| WP | 名称 | 依赖 | 路径 | 状态 | 证据 | 待办或验收 |
| --- | --- | --- | --- | --- | --- | --- |
| WP09 | GEO-DSL与初始策略库 | WP02 WP03 | src/geo/strategies | 有条件 | tests/integration/test_wp09_strategy_registry.py | 32边方向条件回放 |
| WP10 | 方案零专业决策引擎 | WP08 WP09 WP06 | src/geo/decision/scheme_zero.py | 有条件 | tests/unit/test_wp10_solver.py | 先验标签和不可行解释 |
| WP11 | 结构化优化计划 | WP10 | src/geo/decision/plan_builder.py | 有条件 | tests/integration/test_wp11_plan_boundaries.py | 共享槽预检预览 |

## 受控生成与事实核验

| WP | 名称 | 依赖 | 路径 | 状态 | 证据 | 待办或验收 |
| --- | --- | --- | --- | --- | --- | --- |
| WP07 | 统一大模型接口 | WP02 | src/geo/infrastructure/llm | 部分 | tests/unit/test_llm_adapter.py | 预算拒绝和模型降级 |
| WP12 | 大模型受控内容生成 | WP07 WP11 | src/geo/application/generate_article.py | 有条件 | tests/integration/test_wp12_generation.py | 双版本执行能力卡 |
| WP13 | 事实核验与版本差异 | WP06 WP07 WP12 | src/geo/application/verify_candidate.py | 部分 | tests/integration/test_wp13a_api.py | 中文反例与盲测 |
| WP14 | 用户操作界面 | WP04 WP11 WP12 WP13 | 设计 WP14 | 未验 | 待完整验收 | 审核Diff及过期失效 |

## 实验评估与平台反馈

| WP | 名称 | 依赖 | 路径 | 状态 | 证据 | 待办或验收 |
| --- | --- | --- | --- | --- | --- | --- |
| WP15 | 发布记录与效果反馈 | WP05 WP13 | 基线 DDL | 未验 | 待完整验收 | 发布台账同源归并与采集失败 |
| WP16 | 实验登记及基础评测 | WP15 | 基线 DDL | 未验 | 待完整验收 | 整群分配和预注册 |
| WP20 | 首轮真实试点 | WP19 | 设计 WP20 | 未验 | 待完整验收 | 审批后按协议单次结算 |

## 反馈沉淀与策略进化

| WP | 名称 | 依赖 | 路径 | 状态 | 证据 | 待办或验收 |
| --- | --- | --- | --- | --- | --- | --- |
| WP17 | 数据导出及科研记录 | WP16 | 设计 WP17 | 未验 | 待完整验收 | 时间隔离快照和撤权传播 |
| WP18 | 集成测试 | WP14 WP15 WP16 WP17 | tests/integration | 未验 | 待完整验收 | 跨包端到端故障演练 |
| WP19 | 本地与云端部署 | WP18 | docker-compose.yml | 未验 | 待完整验收 | 独立环境恢复和资源计量 |

## 注册表索引

- 18 条 S2 策略：STR_CORE_0001, STR_CORE_0002, STR_CORE_0003, STR_CORE_0004, STR_CORE_0005, STR_CORE_0006, STR_CORE_0007, STR_CORE_0008, STR_CORE_0009, STR_CORE_0010, STR_CORE_0011, STR_CORE_0012, STR_CORE_0013, STR_CORE_0014, STR_CORE_0015, STR_CORE_0016, STR_CORE_0017, STR_CORE_0018。关系以 relations_v1.json 的 32 条为准。
- 20 项特征：F_ART_01, F_ART_02, F_ART_03, F_ART_04, F_ART_05, F_ART_06, F_ART_07, F_ART_08, F_ART_09, F_ART_10, F_ART_11, F_ART_12, F_ART_13, F_ART_14, F_ART_15, F_ART_16, F_QRY_01, F_QRY_02, F_AX_01, F_EV_DIR。供应矩阵见 feature_dictionary_v1.md。

| 62 项原子操作 | 父策略 | 定义 |
| --- | --- | --- |
| OP_01A | STR_CORE_0001 | 首段核心结论提炼前置 |
| OP_01B | STR_CORE_0001 | 首段冗余寒暄后移 |
| OP_01C | STR_CORE_0001 | 主问题-结论主语对齐 |
| OP_02A | STR_CORE_0002 | 正文核心事实要点抽取 |
| OP_02B | STR_CORE_0002 | 文首结构化摘要块插入 |
| OP_02C | STR_CORE_0002 | 空泛摘要重写与限长 |
| OP_02D | STR_CORE_0002 | 摘要适用范围口径附注 |
| OP_03A | STR_CORE_0003 | 薄弱 Fan-Out 子问筛选 |
| OP_03B | STR_CORE_0003 | 事实绑定型单问单答追加 |
| OP_03C | STR_CORE_0003 | 空壳营销 FAQ 事实化改写 |
| OP_04A | STR_CORE_0004 | 散落参数抽取转 GFM 表格 |
| OP_04B | STR_CORE_0004 | 表格列头单位规范化 |
| OP_04C | STR_CORE_0004 | 表注绑定工况与出处 |
| OP_04D | STR_CORE_0004 | 畸形合并表格展平清洗 |
| OP_05A | STR_CORE_0005 | 核心概念标准定义句插入 |
| OP_05B | STR_CORE_0005 | 模糊比喻介绍改客观定义 |
| OP_05C | STR_CORE_0005 | 首次缩写与中文全称定义绑定 |
| OP_06A | STR_CORE_0006 | 孤立数值补齐标准计量单位 |
| OP_06B | STR_CORE_0006 | 远端工况/样本量前移同句 |
| OP_06C | STR_CORE_0006 | 相对百分比与绝对百分点显式区分 |
| OP_07A | STR_CORE_0007 | 表格标题与列头内联年份 |
| OP_07B | STR_CORE_0007 | 时效段首补“截至 YYYY-MM”口径 |
| OP_07C | STR_CORE_0007 | 相对时间词替换为绝对年份 |
| OP_08A | STR_CORE_0008 | 文末参考出处内联至主张段 |
| OP_08B | STR_CORE_0008 | 出处三要素（机构+名/号+年）补全 |
| OP_08C | STR_CORE_0008 | 错配引用剥离修正 |
| OP_09A | STR_CORE_0009 | 品牌/产品标准全称补全 |
| OP_09B | STR_CORE_0009 | 首次缩写与全称显式绑定 |
| OP_09C | STR_CORE_0009 | 标题与首段核心查询词自然对齐 |
| OP_09D | STR_CORE_0009 | 主体与核心属性显式关联 |
| OP_09E | STR_CORE_0009 | 关键词堆砌检测与抑制 |
| OP_10A | STR_CORE_0010 | 段首裸代词实体回填 |
| OP_10B | STR_CORE_0010 | 隐式零主语句主语补全 |
| OP_10C | STR_CORE_0010 | 跨段回指词独立语义化 |
| OP_11A | STR_CORE_0011 | 跳级与伪加粗标题规范化 |
| OP_11B | STR_CORE_0011 | 泛化小标题改为问题维度标题 |
| OP_11C | STR_CORE_0011 | 超长无标题正文切分补小节 |
| OP_12A | STR_CORE_0012 | Fan-Out 最差 20% 子问缺口定位 |
| OP_12B | STR_CORE_0012 | 子问授权事实白名单装配 |
| OP_12C | STR_CORE_0012 | 独立 H2/H3 子问解答小节插入 |
| OP_13A | STR_CORE_0013 | 未引 A/B 级独家事实差集召回 |
| OP_13B | STR_CORE_0013 | 授权量化统计数据受控注入 |
| OP_13C | STR_CORE_0013 | 官方资质/实证案例受控注入 |
| OP_13D | STR_CORE_0013 | 注入后跨段定性表述级联扫描 |
| OP_14A | STR_CORE_0014 | 不适用工况/人群独立声明插入 |
| OP_14B | STR_CORE_0014 | 性能退化边界与前置约束补充 |
| OP_14C | STR_CORE_0014 | 客观替代方案指引 |
| OP_15A | STR_CORE_0015 | 口语词旁注补充正式标准术语 |
| OP_15B | STR_CORE_0015 | 英文缩写首次补全中文全称 |
| OP_15C | STR_CORE_0015 | 全文同义异名混乱统一 |
| OP_15D | STR_CORE_0015 | 明显错误专业术语修正 |
| OP_15E | STR_CORE_0015 | 术语上位/下位实体关系补充 |
| OP_16A | STR_CORE_0016 | HTTP 状态与重定向修复工单 |
| OP_16B | STR_CORE_0016 | `robots.txt`/WAF 合规放行配置单 |
| OP_16C | STR_CORE_0016 | SPA/CSR 静态预渲染整改单 |
| OP_16D | STR_CORE_0016 | 语义化 HTML 标签补齐清单 |
| OP_17A | STR_CORE_0017 | 过期 `SUPERSEDED` 数值定向替换 |
| OP_17B | STR_CORE_0017 | 跨段隐式定性表述级联同步 |
| OP_17C | STR_CORE_0017 | 多源矛盾 `DISPUTED` 阻断转人工 |
| OP_18A | STR_CORE_0018 | 零字节修改放行与健康报告 |
| OP_18B | STR_CORE_0018 | 高流量高引用稳态保护锁 |
| OP_18C | STR_CORE_0018 | 净效用 ≤ 0 理性经济退避 |

## 第一轮工程收敛

- 资料与需求输入：历史 30 篇与 6 领域 60 篇虚构集通过实际导入、诊断、PIT 查询绑定和计划。候选缺证据审计与任务处置分别记录。
- 专业决策与策略系统：F_ART_11 引用增加数据格和数字格证据，保持冻结公式。未改变策略图和权重。
- 受控生成与事实核验：新增隔离 edit-preflight、OP_11A 单末节影子补丁与独立中文规则影子评估。生成执行器目录和正式核验门沿用现有定义。
- 知识与事实底座：继续使用 WP06 当下授权和对象校验。争议、撤权、过期与受保护范围保留。
- 实验评估与平台反馈：本轮新增的是虚构回归、评分矩阵及门控证据。平台效果、正式预注册和监测依旧待验。
- 反馈沉淀与策略进化：0019 添加租户/平台/策略版本的复核工单，具备去重、租约、退避和结案记录。生产周期调度、跨资产紧急传播和审批联动待实现。

## GEO-INFRA-001 基础设施补充

| 模块 | 新增工程证据 | 状态 |
| --- | --- | --- |
| 资料与需求输入 | 10 行业 100 篇合成文章，500 配对，分族留出 | 基准可运行，非黄金标签 |
| 知识与事实底座 | 冻结原有授权，导出时复核授权 | 隔离验证 |
| 专业决策与策略系统 | PIT JSONL、闭集合分数及组合回放 | 隔离验证 |
| 受控生成与事实核验 | 候选持久化前复核策略及计划权威状态 | 隔离验证 |
| 实验评估与平台反馈 | 独立模拟账本、分组、统计和观测契约 | 模拟，WP15/16 未正式验收 |
| 反馈沉淀与策略进化 | 安全导出、复核调度与撤权重试，无因果训练数据 | WP17 部分，真实反馈未接通 |
