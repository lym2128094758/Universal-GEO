# 08 · 双步组合的受控研究

**TESTED / RESEARCH_ONLY**　[8 个虚构控制](../../../scripts/geo006_combination.py)共 [219 条路径记录](../../results/core-research006/combination_paths.csv)，含 8 个原稿、43 个单步和 168 个有序双步尝试。12 个双步路径通过逐步核验和整稿检查，按案例及正文去重为 6 个结果。没有使用历史回答、隐藏题、模型调用或数据库。控制来自开发时专门构造的分块边界，不能估计自然稿效果。

## 结果

[五种求解方式](../../results/core-research006/combination_methods.csv)在八个控制上的最终代理增量一致。三例保留原稿，五例各得 +1。没有一种双步组合超过最佳单步。

|控制|单步、贪心、宽度 2 束搜索、深度 2 精确枚举|现有 CP-SAT 的静态建议|复验|
|---|---|---|---|
|NEUTRAL、NAMED_BUDGET、CLOSED_TAIL|保留原稿|保留原稿|无可辨增益|
|SEAM、NAMED_SEAM|A3，22 字|A1，30 字|分段缺足够作用域证明|
|BUDGET|A2，24 字|A1，30 字|分段缺邻句证明|
|CLOSED_SEAM|独立分段 A5，2 字|原句前移 A2 加分段 A5，26 字|静态相加 2，实际仅 1|
|CLOSED_BUDGET|独立分段 A6，4 字|原句前移 A1，30 字|均得 1，CP-SAT 的固定平手规则使用不同成本|

CLOSED_SEAM 中两个动作都能改善同一组可见问题的总覆盖，但再次编辑未再增加覆盖。按单步分数相加会多估 1。CLOSED_BUDGET 的 A2→A6 累计计费 8 段，超过 6 段。反向执行时，第二项在改变后的布局上触发单步预算阻断。两条路径均保留已核验前缀记录，未产生合格的双步结果。

## 守卫修订与反例

[首次路径](../../results/core-research006/combination_v1_paths.csv)和[首次选择](../../results/core-research006/combination_v1_methods.csv)记录原三个控制。加强邻句核验后保留这三例，另加两例 NAMED，仅使邻句带明确类别主体，得到[中间路径](../../results/core-research006/combination_v2_paths.csv)与[中间选择](../../results/core-research006/combination_v2_methods.csv)。这两份旧快照代表当时开发过程，不作现行资格证据。最终[整篇闭集核验](../../../src/geo/experiments/geo006_guard.py)下，原三例及两例 NAMED 的分段全部阻断。再增三个 CLOSED 案例，使整篇每句有独立、可定位且不重复的命名主体，在完整约束下复验。三个阶段的案例数不同，不能比较总体通过率。最终 12 条可复核双步均来自 CLOSED_SEAM 与 CLOSED_TAIL。

[六个原始假设](../../results/core-research006/combination_hypotheses.csv)逐项检查图关系。原句前移和抽取式摘要即使来自不重叠范围，均写入首段，触发同一目标块的软冲突，保守阻断。定义加问答缺 0013，标题加自包含缺 0009，时间加适用条件缺关系上下文。实体加标题、数值加来源尚缺授权输入，NOT_RUN。此次可执行控制取前移或抽取式摘要配合独立保真分段。分段没有执行注册标题重构。

## 复现与判定

[搜索与核验](../../../src/geo/experiments/geo006_combination.py)先固定初始可召回的唯一原文范围，至多进行两次不同操作。每步在当前版本重新召回、编译、核实[首轮资格](../../../src/geo/experiments/geo006_eligibility.py)和[审查后守卫](../../../src/geo/experiments/geo006_guard.py)，拒绝范围重叠、作用域漂移、重复策略和同一首段冲突。累计字符与段数严格沿用原上限。逐步记录原稿字符范围、各版本补丁字节范围与改幅，完整前向重放后逆序恢复。每次成功扩展还从原稿到当前稿调用整稿检查，并独立比对完整句子多重集。额外整稿复核次数由 whole_checks 记录。被阻断行的 applied_prefix、body_ordinal 和回放标志属于已执行前缀，charged 和 paragraphs 在累计超限时包含拟加入步骤，空 joint 表示没有合格结果。原文、改稿只在内存中重建。

沿用[可见证据打分](../../../src/geo/experiments/geo006_scoring.py)的单文控制模式，固定两问与 GE-02 的 256 token。最大化整稿增量，平手依次少步骤、少改幅、路径名。贪心只扩展严格增益，束宽固定为 2，可保留零收益中间态。精确最优仅限上述固定初始菜单和深度。visited 记录在已物化的核验树上查看的节点数，不代表端到端耗时。[现有 CP-SAT](../../../src/geo/decision/solver_cpsat.py)使用单步分数、动作排斥及累计可加预算，原求解器字段 added 在适配层承载段数。输出再经同一有序路径表核验，无效建议回退原稿。静态 OPTIMAL 只适用于其可加目标。没有使用联合分数拟合交互项。

执行 `python -m scripts.geo006_combination` 重建三份现行 CSV，用 `python -m pytest -q tests/unit/test_geo006_combination.py` 复验。[6 项测试](../../../tests/unit/test_geo006_combination.py)覆盖完整枚举、顺序漂移、重叠范围、冻结、总预算、可逆性与整稿篡改。额外数字或替换专业的负例由测试主动注入，不计入自然失败。
