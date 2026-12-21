# WP09 验收

**CONDITIONALLY_PASSED**。冻结工作包的 18 条候选定义、GEO-DSL、只读接口、持久化关系图和既有生命周期守卫已具备本地验收证据。补充范围仍有实验证据、审批部署、候选字段及执行器交付缺口。

开发前完成 WP08 独立本地提交 `efb4066590044d86fedb143c00a845389198c7be`，161 项测试全部通过。该提交仍标 WP08 为 PARTIALLY_IMPLEMENTED。历史 0010 文件保留原末尾空行，检查点的暂存差异检查仅为该既有空行使用 Git 白名单参数。WP09 工作区通过普通差异检查。

## 开发前审计与实施

| 功能 | 冻结设计 | 原有实现 | 复用内容 | 缺失能力 | 实施 |
| --- | --- | --- | --- | --- | --- |
| 策略定义与版本 | 18 项，GEO-DSL V1.0 | 策略表及定义不可变触发器 | 版本、定义和静态属性列 | 规则解释与种子目录 | V1.0 留存，显式新增递归 V1.1 |
| 冲突与偏序 | 策略图 | 旧边类型列，无种子 | 策略关系表 | 条件、关系语义、两端版本 | 0012 增字段与种子，兼容旧边 |
| 生命周期 | S0–S13，项目证据批准 | WP02/03 守卫及审计 | `0003_transition_evidence`、审批服务和实验表 | 策略有效期与失效解释 | 新增租户政策、保持原状态图 |
| 特征 | 20 逻辑特征与 PIT | WP08 作用域、可用性与动态证据组 | 清单及数据库读取 | 类型注册和候选映射 | L2 检查及解释 |
| 原子操作 | 原语和精细化策略 | 18 冻结原语，实库无 62 个候选 | 正文保护和作用域规范 | 定义登记和执行资格 | 登记 62 项，只有字节恒等实现 |

迁移前在本地实库核对，短 ID 策略和引用历史短 ID 的图边均为 0。目录读兼容历史短 ID，加载器遇到历史策略行时停止并明确报告。迁移 0012 新增 `strategy_operations`、`strategy_research_evidence`、`strategy_use_policies` 与两张审批/历史只读投影视图。复用 `geo_strategies`、`strategy_graph_edges` 和审批表。无 0001–0011 历史迁移改动。

## 实测

| 项目 | 设计 | 登记 | 定义校验 | 具备本轮执行实现 | 正式生产 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 种子策略 | 18 | 18 | 18 | 1 项安全不修改动作 | 0 |
| 原子操作 | 62 | 62 | 62 | 1 项字节恒等 | 0 |

PostgreSQL 18.7 的实际状态全部为 S2_CANDIDATE_DSL。隔离库升级、降至 0011、复升至 0012 成功。发现政策、审批或审计历史的库会拒绝此降级。当前唯一 head `0012_wp09_registry`。目录身份、并发幂等、不可静默覆盖、关系、审批、PIT、过期政策和租户权限均有专项断言。

| 命令或检查 | 通过 | 失败 | 跳过 |
| --- | ---: | ---: | ---: |
| `pytest tests/unit -q` | 62 | 0 | 0 |
| `pytest tests/integration -q` | 51 | 0 | 0 |
| `pytest tests -q` | 190 | 0 | 0 |
| `pytest tests/architecture -q` | 2 | 0 | 0 |
| `alembic heads`、`alembic current`、`alembic upgrade head` | 通过 | 0 | 0 |
| `ruff check .`、`uv lock --check`、`git diff --check`、项目密钥扫描 | 通过 | 0 | 0 |

Git 对工作区 LF 与 CRLF 转换给出提示。首次依赖安装从跨盘硬链接回退到复制，锁和测试均完成。验收使用本机临时 PostgreSQL 和虚构夹具。Docker、2 GiB 和生产身份保留为未验证。

## 运行演示

实际运行结果保存在 `D:\gpt\outputs\通用GEO_WP09\WP09四案例_Mock.json`。案例使用实库 WP08 诊断及 WP09 候选读接口。输出包含输入值、命中、排除、缺失理由、版本及作用域、操作、生命周期、证据状态与执行资格。

| 案例 | 输入 | 候选与输出 |
| --- | --- | --- |
| 缺结构化摘要 | 3230 字，可信演示上下文标注缺摘要、低风险 | STR_CORE_0002，必要 TRUE、排除 FALSE，允许离线候选 |
| 价格缺来源 | WP08 F_ART_07 为 0 | STR_CORE_0008 命中，缺 source_citation，返回 REQUEST_MISSING_FACTS |
| 关键特征缺失 | 请求一个不存在于截点的抽取版本 | STR_CORE_0008 的 NOT 分支保持 UNKNOWN，未召回 |
| 策略过期和暂停 | 同一长文，租户对应平台的授权过期并暂停 | STR_CORE_0002 条件仍命中，报告过期、待复核和紧急暂停，离线与生产均拒绝 |

## 移交边界

冻结手册要求的 WP09 工程能力可供 WP10 使用。确认无环的 32 条关系提供候选组合门控。尚需审定第十阶段卡片中的附加叙述性关系、条件化图和研究阈值。策略内容和技术整改执行器、真实平台证据、图的生产联调未完成。18 条均未获生产授权。WP10 可以从隔离环境开始 CP-SAT 和候选契约联调，本轮未实施。

[策略矩阵](strategy_catalog.md) · [原子操作](atomic_operations.md) · [校验契约](geo_dsl_contract.md) · [关系图](strategy_graph.md) · [生命周期](strategy_lifecycle.md) · [有效期](strategy_expiration.md) · [证据](strategy_evidence.md) · [特征接口](feature_strategy_mapping.md)

## 文件变更

所有下列路径均相对于工作区 `D:/gpt/projects/universal-geo`。

### 新增

- `configs/geo_dsl_v1.schema.json`
- `configs/geo_dsl_v1_1.schema.json`
- `configs/operations/operations_v1.json`
- `configs/strategies/STR_CORE_0001.json`
- `configs/strategies/STR_CORE_0002.json`
- `configs/strategies/STR_CORE_0003.json`
- `configs/strategies/STR_CORE_0004.json`
- `configs/strategies/STR_CORE_0005.json`
- `configs/strategies/STR_CORE_0006.json`
- `configs/strategies/STR_CORE_0007.json`
- `configs/strategies/STR_CORE_0008.json`
- `configs/strategies/STR_CORE_0009.json`
- `configs/strategies/STR_CORE_0010.json`
- `configs/strategies/STR_CORE_0011.json`
- `configs/strategies/STR_CORE_0012.json`
- `configs/strategies/STR_CORE_0013.json`
- `configs/strategies/STR_CORE_0014.json`
- `configs/strategies/STR_CORE_0015.json`
- `configs/strategies/STR_CORE_0016.json`
- `configs/strategies/STR_CORE_0017.json`
- `configs/strategies/STR_CORE_0018.json`
- `configs/strategies/feature_problem_map_v1.json`
- `configs/strategies/legacy_v1_examples.json`
- `configs/strategies/relations_v1.json`
- `configs/strategies/source_inventory_v1.json`
- `docs/atomic_operations.md`
- `docs/feature_strategy_mapping.md`
- `docs/geo_dsl_contract.md`
- `docs/strategy_catalog.md`
- `docs/strategy_evidence.md`
- `docs/strategy_expiration.md`
- `docs/strategy_graph.md`
- `docs/strategy_lifecycle.md`
- `docs/wp09_acceptance.md`
- `migrations/versions/0012_wp09_registry.py`
- `migrations/versions/0012_wp09_registry.sql`
- `src/geo/api/routes/strategies.py`
- `src/geo/application/strategy_candidates.py`
- `src/geo/infrastructure/db/repos/strategy_repo.py`
- `src/geo/strategies/dsl_validator.py`
- `src/geo/strategies/evidence.py`
- `src/geo/strategies/lifecycle.py`
- `src/geo/strategies/loader.py`
- `src/geo/strategies/operations.py`
- `src/geo/strategies/predicates.py`
- `src/geo/strategies/relations.py`
- `tests/integration/test_wp09_strategy_registry.py`
- `tests/unit/test_wp09_strategy_contracts.py`

### 修改

- `README.md`
- `docs/dev_issues_log.md`
- `docs/phase10_engineering_alignment.md`
- `docs/phase10_pending_decisions.md`
- `pyproject.toml`
- `src/geo/api/main.py`
- `tests/db/test_postgres.py`
- `tests/integration/test_article_diagnosis.py`
- `uv.lock`

原 WP03 转移测试对已有样例策略加精确 ID 查询以适应种子写入。WP08 诊断测试文件新增事实撤权回归，已审核事实被撤权后，即使回放撤权前的决策时点也会重新请求补料。动态证据分量跨策略版本的组合请求另有拒绝用例。
