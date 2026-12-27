# BUILD-146 正式自动优化真实性审计

BUILD-145 的 70 篇完整自然 MDN 文档使用 `mode=自动推荐`、空策略筛选、GREEDY、单步、160 字符编辑上限、零授权补充事实。其 A3 使用人工指定 STR_CORE_0011，A5 未进行同样的策略筛选。A5 仍使用 Studio 工程内的局部候选器。该批只有一个真实标题跳级，唯一候选 OP_11A 经 WP13 及隔离工作台接受后保存。截至本批，另外 69 篇只在标题跳级这个狭义问题上可判无需修改。文章总体质量要用新诊断和明确证据判断。

|正式层|入口和实际行为|
|---|---|
|请求与快照|[flow.install 与 start](../src/geo/studio/flow.py) 验证当前正文版本、目标查询、冻结及证据授权快照。|
|文章理解|[article.parse_snapshot 与 analyze](../src/geo/studio/article.py) 经 WP08 IR 和 20 项冻结特征，工作台旧诊断仅输出粗意图和数值出处建议。|
|正式工作台召回|[flow.choices](../src/geo/studio/flow.py) 扫描行、标题、表格和特定全文标记。通过前置、独立事实绑定及操作执行结果决定是否产生候选。|
|冻结 DSL|[strategy_candidates.evaluate_catalog](../src/geo/application/strategy_candidates.py) 使用正式特征库存、三值谓词和治理记录。A5 的 Studio 候选扫描不调用此入口。|
|操作与评分|[build_strategy.engine.execute](../src/geo/build_strategy/engine.py) 本地确定性与授权字面执行。Studio 分数为查询命中优先级及固定小加分，收益代理另存。28 项正文路由，23 项理论上可进入自动模式，队列实际候选 1 项。|
|计划与执行|[flow.decide、document_plan 和 simulate](../src/geo/studio/flow.py) 构建冲突、预算、依赖、计划和轮次回退。审批后重算，记录权限变化。|
|真实生成|Studio A5 中模型调用为零。通用执行器的 CONSTRAINED 入口多是精确回传既有选项。隔离 R1 自由模型路径是另一个实验契约。|
|安全核验与候选保存|[flow.audit_candidate](../src/geo/studio/flow.py) 调用独立 [WP13](../src/geo/build_verify/__init__.py)，[flow.feedback](../src/geo/studio/flow.py) 在数据库锁内复核当前稿和授权，只有 PASS 可接受保存。|
|效果与回馈|保存使用 [local_evaluation](../src/geo/build_planning/local_evaluation.py) 的本地证据视图，区分预测及结果。A/B 字面引用收益持平，实际业务和外部平台无依据。|

本机逐篇逐策略矩阵有 1,260 行。560 项没有自动正文路由，357 项有局部槽检查却没有产生候选，273 项工作台没有找到匹配槽且能力未知，69 项仅在狭窄标题跳级规则下合理无触发，1 项成为候选。单独用同版可见特征回放冻结 DSL，919 组必要条件为 UNKNOWN，例如是否明确结论、旧稿高流量和经核验的查询意图。该数字描述并行 DSL 供给缺口，原 A5 的实际控制流没有使用该判定。

部分依赖授权事实的操作只阻断所涉编辑，例如参数表、证据引用和源事实新增。代码含多行模板的 Markdown 被旧实现做了保守全篇 `safe_prose` 分流，同时普通标题扫描仍可能读取围栏内的伪标题。本轮复用原 IR 将代码范围从候选扫描排除，标题执行器也依据 IR 查找此前正式标题，保留原有冻结、批准和授权边界。全文重新排序或证据抽取仍受旧执行器自己的严格条件约束。

第九阶段冻结手册的 WP11 → WP12 → WP13 与保持原稿约束仍适用。第十阶段关注冻结特征、关系和风险的 [工程对齐](../docs/phase10_engineering_alignment.md)，第十一阶段 [A-R1](../docs/wp11_phase11a_r1_alignment.md) 和 [C](../docs/phase11c_engineering_alignment.md) 的研究路由与运行权限继续分层。WP13 原复杂语义核验仍保留人工待审状态。后续在独立配置验证状态型前置，保留冻结图。

[脱敏汇总](results/core-audit-build146.json) · [62 项执行审计](results/core-operation-audit-build146.csv) · [矩阵复现](../scripts/audit_core_optimization146.py)。本机 `D:/gpt/outputs/GEO-CORE-OPTIMIZATION-001/BUILD-146` 保留带原文证据和 DSL 逐谓词记录的 CSV 与 JSON。
