# 冻结架构和工程分工

## GEO-CORE-RESEARCH-007 · 授权面板与观测隔离

[选稿器](scripts/geo007_select.py)重放旧稿，只把原文和两道可见问题传给[研究适配器](src/geo/experiments/geo007_short.py)。锁定门禁、排序和名单后，[评测入口](scripts/geo007_paired.py)独立复查版本、正文、来源映射和预算。空名单在读取第三问前返回。历史联合表、盲评与来源干预草案分开，不接入生产决策。[审查入口](research/review/core-research007/README.md)。

## GEO-CORE-RESEARCH-006 · 隔离研究链

[可见问题与候选](scripts/geo006_decide.py)先固定选择，再由[独立终点层](scripts/geo006_outcomes.py)关联回答。研究资格由[复核守卫](src/geo/experiments/geo006_guard.py)单向收紧。组合、折外预测与[反馈外键](src/geo/experiments/geo006_feedback.py)都在离线侧运行，不连接生产选择器。[接口与复验](research/review/core-research006/README.md)。

## GEO-CORE-BREAKTHROUGH-003 · V4-BT003.5

工作台通过 bt2_api 调用 bt3_engine，先建立带原始区间的关系与目标题证据，再由组件登记表约束文本变换。语境否决覆盖继承稿和新稿。逐项回放、整稿、去重、研究排序、草稿及签核分开。scope_release 仅提示证据风险，不授予操作权。[实现](research/review/core-breakthrough003/07.md)。

## V4-BT002.2

事实图连接查询绑定、组件生成、组装验证、同池选择与审阅。历史 FIX-001 入口保持兼容。 [验收证据](research/review/core-breakthrough002/16.md)

## V4-FIX001.1

工作台由 [API](src/geo/studio/engine_v4_api.py) 调用 [多候选池](src/geo/studio/fix001_pool.py)。[操作复验](src/geo/studio/fix001_proof.py) 从源码区间重放改动，执行 WP13 与独立整稿检查。在[等级契约](src/geo/studio/fix001_eligibility.py)通过后，[选择器](src/geo/studio/fix001_select.py)比较可见问题。L0/L1 正文隔离，L2 要求项目审核身份，L3 可查看或申请草稿，正式交付走原审批。业务稿回滚沿用历史版本记录。下段记录历史 S2 结构。

## 第四代联合验收

[第四代引擎](research/review/engine-v4/FINAL.md) 由 engine_v4_api 调用 engine_v4_scope.preview，经 S1 分段、冻结 R1 预览、独立 WP13 与 OAVA 回放、S2 问句适用性检查后选稿。草稿沿用原授权路径，旧版本仅供历史审查。模型回执不获得保存权限。

[第九阶段两本手册](research/HISTORICAL_RESEARCH_INDEX.md)使用四个逻辑系统，生产决策、自有数据与知识、模型训练评估、独立研究发现。下图沿用 BUILD-001、002 验收矩阵的六个工程模块。生产系统的二十项原始职责另列于下，跨模块共用存储、版本和审批。箭头为数据依赖，虚线表示需经人工与授权的反馈。

```mermaid
flowchart LR
 A[文章理解与知识库] --> B[策略执行与治理] --> C[优化决策与收益]
 C --> D[生成与独立核验] --> E[实验与平台观测] --> F[学习与策略发现]
 D -->|阻断或回退| A
 F -.->|重新验证和人工审批| B
 A -->|来源与事实锁| D
```

[六模块现状](MODULE_STATUS.md) · [迁移](migrations/versions) · [操作定义](research/designer-review/operation_inventory.json)

## 第九阶段生产系统原始子模块

| 序号 | 模块名称 | 核心输入 | 核心输出 | 直接依赖模块/组件 | 异常处理机制 | 首期（MVP）实现形态 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **1** | **项目与客户管理** | 租户信息、品牌别名、行业 $h$、合规授权位（`allow_model_training` / `allow_cross_tenant_meta`） | 租户/项目配置档案、RLS 上下文会话键 | PG 18 `tenants`/`brands`、RLS 权限层 | 缺授权位默认关闭训练与跨租户复用（Fail-Safe）；撤权触发级联清除钩子 | CLI + PG 18 骨干表 |
| **2** | **文档上传与解析** | 原始文件（MD/Docx/PDF/HTML）及资料三区分治标签 | 规范化正文、文档 IR（标题树+段落块+冻结掩码）、对象存储原件 URI 与 SHA-256 | COS、文档 IR 解析器、模块 1 | 损坏/超长/加密文件阻断入库并返回解析错误码；重复 SHA-256 幂等去重 | Python 解析器 + COS 归档 |
| **3** | **网页内容导入** | 目标 URL、合规 `robots.txt` 规则、AX 探针配置 | 原始 HTML 快照、渲染后正文、HTTP 状态、AX 可读性体检项 | 合规抓取器、模块 2、COS | 遇 `robots.txt` 禁止/403/WAF/付费墙立即中止并标记 `BLOCKED_COMPLIANCE`，绝不绕过 | 轻量合规 HTTP/无头抓取脚本 |
| **4** | **原始文章版本管理** | 解析后的初始文稿或优化/人工修订稿 | Append-Only 不可变 `ArticleSnapshot` / `article_versions` 与全局 `root_family_id` | PG 18、模块 2/3 | 严禁原地覆盖；版本号冲突触发乐观锁重试并拒绝脏写 | PG 18 不可变版本链 |
| **5** | **事实与证据提取** | 客户三区分治资料、外部权威来源、双时态有效期 | 带 `fact_id`、A/B/C/D 等级与 `valid_period` 的 `FactRecord` / `EvidenceRecord` | PG 18 `factual_claims`、`LLMProviderAdapter`（辅助初提） | 有效期重叠由 PG 18 `WITHOUT OVERLAPS` 硬拒绝；同级权威冲突标 `DISPUTED` 转人工 | 规则+LLM 初提+人工确认入库 |
| **6** | **文章诊断** | `ArticleSnapshot`、关联事实库、竞品摘要、AX 体检数据 | 结构化 `diagnosis_report`（结构缺口、证据碎片化分、AX 障碍、可恢复性初判） | 本地冻结重排器、模块 4/5 | 本地重排器不可用时降级为纯确定性结构与 AX 诊断并标注降级标志 | 确定性规则 + 本地 `bge-reranker-v2-m3` |
| **7** | **问题与用户意图理解** | 业务核心词、目标提问、行业上下文 | 标准化 `QueryContext`（主问题、意图类型、代理 Fan-Out 衍生子问簇 $\mathcal{Q}_c$） | `LLMProviderAdapter`、历史问题库 | LLM 扩写失败时退回原提问单点模式；过滤低相关重复子问 | 规则分类 + LLM 辅助扩写 |
| **8** | **目标平台配置** | 目标平台 $p$、访问端 $u$（`surface_type`）、发布载体与历史漂移状态 | 标准化 `PlatformContext`（载体规范、引用偏好画像、金丝雀状态） | PG 18 `ai_platforms`、配置管理 | 未指定平台自动切换 `GENERIC_CROSS_PLATFORM`；平台处于漂移期自动调高保守系数 | YAML/PG 18 配置表 |
| **9** | **初始特征提取** | `ArticleSnapshot`、`QueryContext`、`PlatformContext`、PIT 历史证据 | 版本化 `FeatureVector`（严格遵循 `feature_manifest_v1.json` 与全正向化符号） | 冻结编码器、PIT 证据视图、`FeatureExtractorPlugin` | 缺失特征显式填 `NaN`/缺失标记并记录告警；硬断言拦截未来时间戳（`event_ts >= as_of`） | 确定性特征管线 + 冻结编码器 |
| **10** | **候选策略召回** | `diagnosis_report`、`PlatformContext`、`FeatureVector`、有效事实类型清单 | 初步通过 `GEO-DSL` 适用/禁用硬谓词的 `StrategyCandidate` 列表 | PG 18 `geo_strategies`（仅读 `PRODUCTION`/`CONDITIONAL_CANARY`） | 策略库为空或全部被禁用时返回空候选集并直达 `NO_OP` 或 `REQUEST_MISSING_FACTS` | `GEO-DSL` 谓词确定性求值 |
| **11** | **策略选择（打分与探索）** | 候选策略列表、`FeatureVector`、PIT 经验贝叶斯统计、探索配置 | 每条策略的预期净增量估计、不确定性与强制非空探索概率 $p_b > 0$（`DecisionResult`） | 方案零规则引擎（二期热插拔方案一/三+ 与独立校准器） | 若未校准模型分异常或越界，自动回退方案零规则打分；$p_b \le 0$ 触发硬断言阻断 | 方案零（规则 × 经验贝叶斯下界 + 受控 $\epsilon$-探索） |
| **12** | **约束冲突处理** | `StrategyCandidate`、二阶互斥表 $M_{jk}$、事实白名单、风险上限、编辑幅度上限 | 可行域硬约束集（布尔互斥、前置蕴含 `AddImplication`、事实可用掩码） | `geo_strategies`、模块 5/11 | 若约束集存在逻辑矛盾导致无解，立即告警并回退至合法单策略或 `NO_OP` | OR-Tools CP-SAT 约束构建器 |
| **13** | **策略组合与执行顺序** | 校准后净增量、编辑成本、二阶交互矩阵 $M_{jk}$、CP-SAT 约束集、OofA 偏序表 | 最优无冲突 0-1 子集 $\mathbf{z}^*$ 与确定性拓扑执行序列 $\boldsymbol{\pi}$（含全 0 即 `NO_OP`） | OR-Tools CP-SAT 求解器（统一裁决 `GEO-008`） | 求解超 200ms 超时取当前最优可行解；目标值 $\le 0$ 强制输出 `NO_OP` | OR-Tools CP-SAT + 静态 `precedence_rank` |
| **14** | **优化计划生成** | `DecisionResult`、有序策略序列 $\boldsymbol{\pi}$、文档 IR 段落定位、冻结块掩码、授权 `fact_id` | 多层结构化 `OptimizationPlan` JSON（含动作模式、目标块、不可变块、白名单、改幅上限） | 模块 4/5/13 | 任一必填约束字段缺失则拒绝下发执行器，防止无约束改写 | 确定性模板组装器 + JSON Schema 校验 |
| **15** | **通用 LLM 执行** | `OptimizationPlan`、原文块、授权原子事实文本、载体语态模板 | `GenerationResult`（候选优化文本、引用的 `fact_id` 列表、Token 耗费、精确模型快照 ID） | `LLMProviderAdapter`（多商热切换） | 超时/限流/JSON 格式畸形自动按退避重试（≤2 次）或切换备用模型商；仍失败则任务挂起 | 统一适配器（支持 DeepSeek/Gemini/Claude 等） |
| **16** | **修改差异分析** | 原稿 $d_0$、候选稿 $d_v$、冻结块掩码 `immutable_block_ids` | 段落级结构化 Diff、实际字符修改比 `edit_ratio`、正文缩水率、冻结块字节一致性结果 | 文档 IR、模块 4/15 | 若任一冻结块被改动1字节、或缩水超 20%、或超 `max_edit_ratio`，立即硬拦截判 `FAIL` | 确定性 Diff 与字节哈希校验器 |
| **17** | **事实核验** | 候选稿 $d_v$、三区分治闭卷事实白名单 `authorized_facts`、原稿 $d_0$ | `VerificationResult`（原子声明五级核验单、跨段隐式级联冲突清单、本地重排悬崖测试分） | 本地 MiniCheck/NLI、本地 `bge-reranker-v2-m3`、确定性数值/链接校验 | **Fail-Closed**：任一无源新增数字、事实冲突或重排跌破悬崖阈值即一票否决，严禁放行 | 确定性数值校验 + 闭卷原子核验 + 重排门控 |
| **18** | **内容审核** | 候选稿 $d_v$、Diff 报告、`VerificationResult`、反向 VCR 反夸张规则、`GB 45438—2025` 规则 | 最终审核单（自动初审结论 + 人工审校修订 Diff + 合规标识元数据） | 模块 16/17、审核状态机 | 触及广告法/反操纵夸张词自动标红退回；人工修改结果强制派生新版本并记录为高价值 T2 信号 | 规则初审 + CLI/Markdown 人工审校单 |
| **19** | **交付及授权发布** | 审核通过的 `article_version`、目标渠道配置、人工发布授权签字 | 交付包（含溯源报告与 AI 标识）、线上 `live_url`、24 小时回抓快照与 `post_publish_sha256` | 发布渠道接口/人工导出、模块 4、COS | 无人工授权签字禁止自动发布；24h 回抓发现 CMS 人工篡改则标记 `cms_modified_flag = TRUE` | 人工导出发布 + 自动 24h 回抓校验 |
| **20** | **效果监测与反馈** | `published_pages`、问题簇 $\mathcal{Q}_c$、5 维环境键、金丝雀锚点集、实验分组 | `PlatformObservation`（COS 原始回答 JSON）、`FeedbackRecord`、四阶段漏斗状态与因果归因结果 | 2C2G 轻量采集探针、站长 API、统计归因器、PG 18 | 接口限流自动退避；未收录/未触网标 `CENSORED_PENDING` 绝不记 0；强制保留全量阴性结果 | 2C2G Python 定时探针 + DuckDB 离线归因 |

## 工程模块流程

### 文章理解与知识库

```mermaid
flowchart LR
 N0["租户、文档、来源与授权"] --> N1["授权校验"] --> N2["版本留存"] --> N3["分块与特征"] --> N4["证据绑定"] --> N5["可追溯声明、查询和证据图"]
```

### 策略执行与治理

```mermaid
flowchart LR
 N0["诊断、上下文、策略版本与证据"] --> N1["适用条件"] --> N2["排除"] --> N3["冲突及前置"] --> N4["可执行路由"] --> N5["受限操作集合与审批状态"]
```

### 优化决策与收益

```mermaid
flowchart LR
 N0["可选动作、问题、预算与保护约束"] --> N1["估分"] --> N2["冲突约束搜索"] --> N3["正文探查"] --> N4["回退"] --> N5["计划、成本与预期收益"]
```

### 生成与独立核验

```mermaid
flowchart LR
 N0["原始版本、计划、证据及锁"] --> N1["局部生成"] --> N2["补丁拼装"] --> N3["WP13"] --> N4["NLI"] --> N5["复核"] --> N6["候选、阻断依据与原文回退"]
```

### 实验与平台观测

```mermaid
flowchart LR
 N0["分组、查询、候选、来源及平台快照"] --> N1["随机化或配对"] --> N2["检索生成"] --> N3["归因"] --> N4["漂移监测"] --> N5["逐题端点、区间与回访清单"]
```

### 学习与策略发现

```mermaid
flowchart LR
 N0["实验反馈、证据等级、授权范围"] --> N1["分族"] --> N2["影子更新"] --> N3["失效检测"] --> N4["人工晋级"] --> N5["研究建议与待复验策略"]
```
