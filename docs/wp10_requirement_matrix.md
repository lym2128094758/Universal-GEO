# WP10 冻结需求与验收矩阵

状态为 **CONDITIONALLY_PASSED**。证据以 PostgreSQL 18.7 隔离库、真实 OR-Tools 和虚构资料为准。第九阶段两份 V1.0 主文档、9B-3 §5.1/§9/§11、9B-5 §5 及 ADR-005 为冻结输入。第十阶段第三卷第 10–14 章及附录 I/J/K/M/O 用于明确实施。第十一阶段 A 第 18 章仅用于日志评估。

## 工作包规格

| 原始章节 | 原始要求 | 实现位置 | 验证位置 | 状态 | 剩余问题 |
| --- | --- | --- | --- | --- | --- |
| 02 手册 WP10 项 2–4 | WP06/08/09 输入，方案零，特征清单，ADR-005 | decision/scheme_zero.py，decision_repo.py | tests/integration/test_wp10_decisions.py | 本地通过 | 真实特征生产输入、实验和事实审批部署 |
| 02 WP10 项 5–6/10 | 决策表、RankerPort、十三动作、候选与求解 | gating.py，ranker_port.py，solver_cpsat.py，decision_table.yaml | test_wp10_solver.py，test_wp10_decisions.py | 本地通过 | 30 篇盲测与权重批准 |
| 02 WP10 项 7、10/9B-2 | generation_runs、failure_cases、不可变日志 | 0013，decision_repo.py | 迁移往返、落库与越权 | 本地通过 | 正式身份、生产备份及负载 |
| 02 WP10 项 8/9B-5 §5 | POST /optimization-runs，异步 202 和幂等 | API routes/decisions.py，application/decision_worker.py | 决策创建、相同键、解释、重放 | 本地通过 | 进程内调度，重启后相同键重试，常驻恢复器另验 |
| 02 WP10 项 9 | OR-Tools CP-SAT | solver_cpsat.py | 第十阶段六策略、随机小集独立穷举 | 本地通过 | 目标部署资源验收 |
| 02 WP10 项 11–12 | 九类约束、复现、确定性概率 NULL、三个冻结案例 | solver、gating、ledger | test_wp10_solver.py、实库 15 案例 | 部分 | 三个冻结案例的 WP10 决策部分按夹具核验，原报告模拟随机分组与生成环节无法作为正式证据 |
| 02 WP10 项 13–15 | 风险及纯表兜底，保留 CP-SAT 接口 | gating.preflight / finish | solver 状态及预算回归 | 本地通过 | 异常走 HOLD_PUBLISH，受约束的贪心兜底待批准 |
| 11A §18.1 | 22 项留存 | generation_runs.wp10_snapshot、audit_logs、failure_cases | 读写及重放测试 | 决策字段通过 | 执行、发布、反馈保留为空，交接见日志说明 |

## 9B-3 §5.1 十四步

| 步骤 | 冻结名称 | 代码与测试 | 状态及剩余 |
| --- | --- | --- | --- |
| 1 | 输入完整性与权限校验 | API、DecisionRequest、tenant_transaction、plan / 跨租户及跨项目 | 本地通过，正式身份待验 |
| 2 | 文档 IR 与冻结块锁定 | _verified_document，WP05 SHA-256、WP08 原始边界 / 冻结保护 | 本地通过，复杂格式沿用 WP08 保留边界 |
| 3 | AX 技术可读性前置短路 | plan 记录 AX，preflight / AX 夹具 | 本地通过，网页观测待接线，离线保留未知或不适用 |
| 4 | 双时态闭卷事实检索 | _fact_context，facts_at / 撤权、历史纠错、过期及冲突 | 本地通过，开放域及独立冲突裁决待完成 |
| 5 | 版本化特征提取 | load_snapshot、_extract_signals / 未来物化、注册与 scope | 复用 WP08 已物化快照，冻结模型及实时生产特征待验 |
| 6 | 高流量/稳态保护初筛 | profile、preflight / 高价值保护及十三动作 | 已做离线保护，真实流量与平台稳态待接线 |
| 7 | 策略库活跃池召回 | catalog、read_graph、模式和生命周期门控 / 18 种子及受控实验 | 本地通过，生产不放行 S2 |
| 8 | GEO-DSL 确定性谓词求值 | evaluate、conjunction、disjunction / WP09 与未知测试 | 本地通过，UNKNOWN 不放行 |
| 9 | 事实前提硬门控与补料熔断 | _candidate / 请求补料、来源、过期及撤权 | 本地通过，需审核结构化事实类型 |
| 10 | 负知识墓碑拦截与 CBR 相似案例召回 | history_at、_candidate | 墓碑按同租户行业平台端 PIT 匹配，案例仅同作用域近邻元数据，语义 Top-3 待 WP06 真实检索与样本 |
| 11 | 启发式冷启动排序分计算 | RankerPort / 公式单测 | 仅离线预设，动态证据缺失显式用带来源先验 |
| 12 | 受控探索决策机制标记 | experiment_grant、ledger CHECK / 实库授权实验 | 已区分审批、实验版本及预注册，未分配真实随机实验臂，外部已授权臂单独记录 |
| 13 | OR-Tools CP-SAT 组合与偏序求解 | optimize、stable_order / 数学夹具和实库前置 | 本地通过，最终生产配额待验 |
| 14 | 组装 OptimizationPlan 与强制落盘 | decision receipt、worker、persist / 审计与重放 | WP10 输出有序策略、目标与冻结块、事实白名单和预算。正式 OptimizationPlan 交给 WP11 |

## 13 类处置

沿用 02 手册冻结枚举及第十阶段 §13.1 优先级。表中的人工确认是处置语义，发布资格单独记录。

| 优先级与值 | 冻结含义 | WP10 验证 | 仍缺 |
| --- | --- | --- | --- |
| P1 HOLD_PUBLISH | 暂缓发布 | 实库冲突、过期、生产阻断，单测求解失败 | 上线审批 |
| P2 REJECT_UNRECOVERABLE | 不建议修改 | 保护占比、来源校验路径单测与回归 | 复杂解析信心模型 |
| P3 AX_FIX_ONLY | 仅修技术可读性 | 实库虚构 AX，保持原文 | 真网页输入与整改执行器 |
| P4 REQUEST_MISSING_FACTS | 要求补料 | 实库价格、参数、撤权 | 人工补料单与后续编排 |
| P5 NO_OP | 保持原文 | 实库高价值、预算、空集，零字节改动 | 线上稳态观测 |
| P6 RETARGET_TOPIC | 重选主题 | 路由单测，可用的 F_ART_01 和 F_QRY_01 同时建门 | 真实冻结模型 |
| P7 SPLIT_ARTICLES | 拆分多篇 | 离线已确认意图错位路由单测 | 多意图检测与派生 |
| P8 CHANGE_FORMAT | 改变表达形式 | 离线已确认体裁错位路由单测 | 意图模型和正式审批 |
| P9 FULL_RESTRUCTURE | 无流量旧稿闭卷重构 | 分类单测，实用路径要求明确资产与事实门 | 正式重构及人工许可 |
| P10 INJECT_FACTS | 补充真实事实 | 类型化事实门及选择路由测试 | 注入执行与级联核验 |
| P11 ADJUST_ORG | 调整信息组织 | 实库长文摘要选择 | WP11 计划与执行 |
| P12 MICRO_EDIT | 局部微创 | 选择及改幅路由单测，超限待审 | 编辑器 |
| P13 MERGE_AND_DERIVE | 合并多源并派生多载体 | 离线显式同主题确认路由单测 | 多资料/多载体契约和执行 |

## 数学和日志映射

| 设计 | 代码 | 语义 |
| --- | --- | --- |
| J.1 正负健康严重度 | severity | 目标与边界之间归一化并截断。类别和离散明确缺陷按匹配给工程严重度 |
| J.2 适用性、G、E、平台 P、EB 均值 | ColdStartRanker.score | 逐分量保留原观测和实际采用值。证据使用通用冷启动先验，E1/E2 外部等级不转效益 |
| J.2 资产、Beta 不确定性及置信度 | ScoreInputs、ColdStartRanker | 高价值时提高不确定性惩罚。置信度为展示用工程量 |
| J.2 成本、范围、事实风险和 30 日失败 | ColdStartRanker | 事实需求是可解释风险代理。缺失败观测用有出处的 Beta 工程先验，真实零保留 |
| J.3 一阶、有门禁的二阶与四种预算 | optimize | 缩放 10000，已登记协同默认零；事实、冻结、状态、执行资格通过选择上界拦截 |
| J.3 并列与稳定执行 | optimize、stable_order | 先比较主目标，再偏好策略数少，再按偏序和 ID，最后输出拓扑执行顺序 |
| 11A 输入和决策字段 1–10 | wp10_snapshot | 可用特征、版本、掩码、决策时间、候选、拒因、机械决策以及已有批准实验/臂。平台 epoch 暂缺 |
| 11A 执行字段 11–18 | wp10_snapshot | 已有目标块及策略/操作版本。实际执行、正文差异、生成成本和事实变更保留空 |
| 11A 发布与反馈字段 19–22 | wp10_snapshot、failure_cases | WP10 工程失败原因真实落库。发布、反馈、结算时点留空。特征自身的可用时点在输入快照里保存 |

## 第十一阶段 A 差异处理

| 提案或冲突 | 冻结或现状 | 本轮处理与风险 |
| --- | --- | --- |
| 48 条图边、7 条候选 | 18 策略、32 边 | 沿用 WP09；扩边会改变合法组合，必须另审 |
| 87 项参数与外部证据查询表 | 原工程无正式权重 | 研究配置未导入。仅手工版本化离线 J.2，真实效果需要实验 |
| NO_OP、AX、FACT_GUARD 生命周期例外 | 18 条种子 S2，14 状态 | 保持。保护和技术单独路由，暂无生产晋升 |
| 实验机制 preregistered_rct 新命名 | 原数据库机制枚举 | 无新增枚举。只记录真实已有批复臂。deterministic_rule 的倾向分 NULL |
| PIT 时间窗与计算模式 | WP08 有时点和来源 | 完整使用现有可见性，保留真实 CPU 神经来源，拒绝混用 Mock |
| 细粒度执行、发布、反馈表 | WP10 停在决策 | 留出关联字段，真实值由后续工件提供 |
| 自动失效多时钟与新策略发现 | WP09 政策已有有效期 | 沿用过期门禁；监控算法、学习部分待后续 |
| 第十阶段 AX 离线默认为 1 | WP08 冻结契约离线不适用 | 不将未知当可读成功 |
| 第十阶段求解超时后 NO_OP | 独立复核及用户要求 | 超时 UNKNOWN 与真实 NO_OP 独立记录，异常暂缓发布 |
| 原工业模拟用 0.45 改幅 | 常规 0.20，受保护 0.10 | 算术夹具可以复算特批预算，公开 WP10 默认保持常规上限 |

[开发与实测验收](wp10_acceptance.md)
