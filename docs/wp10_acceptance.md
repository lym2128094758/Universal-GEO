# WP10 方案零验收

**CONDITIONALLY_PASSED**。隔离 PostgreSQL 18.7 与真实 OR-Tools 验证了离线规划、事实门控、组合约束、审计和回放。上线资格、真实随机分配、语义案例召回和下游执行仍有缺口。开发止于 WP10。

WP09 基线提交为 `3b21094dd1381f7b8b9afc5ee9186cb32297ea24`。提交前单独运行 190 项全量测试，密钥检查、锁检查及差异检查通过。新增迁移 `0013_wp10_decisions`，复用 `generation_runs`、`failure_cases`、`audit_logs`、WP06 双时态和 WP08 版本化特征。新表为 `optimization_decision_requests` 和 `decision_experiment_grants`。租户 RLS、复合外键、审计留存和降级守卫经过隔离库验证。18 条种子仍在 S2，图仍是 32 条关系。

## 接口

| 方法及路径 | 用途 |
| --- | --- |
| POST /optimization-runs | 幂等 202 受理，要求项目、文章版本、特征快照。可附经租户校验的 query_id、平台端、模式、预算。模拟上下文仅允许离线。 |
| GET /optimization-runs/{id} | 查看排队、拒绝或已完成的不可变决策。再次检查当前来源授权。 |
| GET /optimization-runs/{id}/explanation | 返回条件、候选、打分、约束及拒绝理由。 |
| POST /optimization-runs/{id}/replay | 以原决策的冻结求解及评分输入复算，无持久化副作用。 |

受理事务提交后由进程内后台任务处理，以租户 RLS 和行锁保证单次落库。若进程退出，原键重试同一持久票据可继续排队。长期独立 worker、监控和自动恢复需要部署验收。请求明确绑定版本和诊断快照，当前只对接冻结首发 DeepSeek。9B-5 的多平台批量请求形状与现有单平台实现尚需接线。9B-1 的旧 CandidateEvaluation 把标定增量和风险概率声明为必填数值，WP10 收据独立表达 null 和启发式分解，保留旧契约源码。

## 模式与安全

| 模式 | 规划 | 执行与发布 |
| --- | --- | --- |
| OFFLINE_SIMULATION | 可用 S2 候选，接受显式标记的模拟上下文，WP08 快照与 WP06 事实仍按实库门禁 | 禁止执行和发布，正文保留 |
| CONTROLLED_EXPERIMENT | 必须已有同租户项目、版本、平台端、真实注册、维护审批和有效期，且候选达到原 S6 条件 | 当前无获准执行的策略。已有分组可记录，WP10 未分配随机臂 |
| PRODUCTION | 按正式特征、生命周期、授权和执行器资格评估 | 当前缺批准权重及执行器，明示 HOLD_PUBLISH |

NO_OP 表示保持原文并记录独立原因。最优值非正、候选空集、真实求解失败、过期、禁止发布和补料在解释中各有分类。请求未运行正文生成、发布或付费 API。

## 数学复算

第十阶段六策略虚构夹具的 64 个组合中 12 个可行。独立穷举的前三名为 **5600、4900、4000**。CP-SAT 为 OPTIMAL，目标与最优界均为 5600，稳定顺序为 0009 → 0013 → 0001。仅在夹具中使用 +400 协同，工程交互默认 0。显式单线程、固定 seed 42、按 rank 和 ID 稳定建模。主目标并列时先选策略数少者，再按 rank 和 ID。求解记录保存版本、构建参数、整数缩放 10000、状态、界和耗时。

九阶段教育及工业的数学部分按冻结数值复算，企服缺事实的熔断通过实库同语义夹具覆盖。原案例的随机免验组、模型推理、改稿及发布没有实际发生。预算中的 CNY 成本为离线规划代理，当前将 WP09 编辑成本按策略作为预测预算量级，实际 API 用量为零。批准的价格模型及范围标定仍待接入。

决策事件留存全量已评估候选、拒因、分解值、交互、预算、规范原文引用、实验分组与时点。后续执行、发布、反馈未执行，对应字段为空。可回放验证包括授权检查和原策略评分与求解结果复算。

## 演示

15 个虚构案例实际产生的 JSON 和 Markdown 位于 `D:/gpt/outputs/通用GEO_WP10/`。摘要、价格、参数、冲突、高价值保护、AX、特征缺失、硬互斥、强前置、成本、空池、复算、过期、越权和生产锁定均可查。假设和候选都只在演示夹具中发生。

## 后续边界

WP11 可以在隔离环境消费有序策略、目标块、冻结块、事实白名单与预算。生产 WP11 必须先明确真实数据输入、解冻的作用域、正式审批、可用执行器和模型预算。WP10 未改变项目实验等级。

[冻结需求、14 步、13 动作及 11A 差异](wp10_requirement_matrix.md)

## 实际命令与结果

| 命令 | 实测结果 |
| --- | --- |
| `alembic heads`、`alembic current` | 唯一 `0013_wp10_decisions` |
| 隔离库 `alembic upgrade head` → `alembic downgrade 0012_wp09_registry` → `alembic upgrade head` | PostgreSQL 18.7 成功，18 条 S2、32 条关系 |
| `pytest tests/unit -q --tb=short` | 80 通过 |
| `pytest tests/integration -q --tb=short` | 56 通过 |
| `pytest tests/architecture -q` | 2 通过 |
| `pytest tests -q --tb=short` | 213 通过，0 失败，0 跳过 |
| `ruff check .`、`uv lock --check`、`git diff --check`、Detect secrets | 通过 |

OR-Tools 9.15.6755。首次只跑两份新增测试时解释器导入第三方模块出现布尔位取反的弃用提示，未禁用警告，也未调整依赖锁。全量最终输出无失败和跳过。

## 文件清单

新增 `configs/decision_table.yaml`、`docs/wp10_acceptance.md`、`docs/wp10_requirement_matrix.md`、`migrations/versions/0013_wp10_decisions.py`、`migrations/versions/0013_wp10_decisions.sql`、`src/geo/api/routes/decisions.py`、`src/geo/application/decision_worker.py`、`src/geo/infrastructure/db/repos/decision_repo.py`、`src/geo/decision/gating.py`、`src/geo/decision/models.py`、`src/geo/decision/ranker_port.py`、`src/geo/decision/scheme_zero.py`、`src/geo/decision/solver_cpsat.py`、`tests/integration/test_wp10_decisions.py`、`tests/unit/test_wp10_solver.py`。

修改 `README.md`、`docs/dev_issues_log.md`、`src/geo/api/main.py`、`src/geo/strategies/predicates.py`。原谓词返回结构增加可选阈值用于评分解释，历史测试保持。项目依赖锁、旧迁移与 WP09 种子未改动。
