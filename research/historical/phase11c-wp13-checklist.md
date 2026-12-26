# WP13 工程实施清单（闭卷事实核验、跨段级联门禁与生成质量评价）

> **核心原则**：Fail-Closed（任一硬门禁未通过立即阻断发布并回滚）；严禁使用单一综合总分掩盖事实错误；严禁同一模型自生自验作为硬门禁。

## P0（不可绕过的六道确定性 + 闭卷硬门禁）
- [ ] **P0-01 冻结块与未授权区零字节变动校验（`GQM_10`）**：复用并加固 WP08 `verify_edits()`，核验全量冻结块 SHA-256 与未修改区字节完全恒等（0-byte tolerance）。
- [ ] **P0-02 编辑预算与缩幅守恒校验（`GQM_17`）**：核验 `edit_ratio <= plan.max_edit_ratio`（常规 `<=0.20`、高流量 `<=0.10`）、`shrink_ratio <= 0.20`、`added_chars <= plan.budget.added_chars`。
- [ ] **P0-03 确定性数值、价格、日期、单位与限定词守恒校验（`GQM_07`、`GQM_11`）**：逐项比对改后文档全部 `(数值, 单位)`、货币金额、日期年份与受保护限定词集合，确保 `100%` 源自 `(原文非过期部分 ∪ authorized_fact_whitelist)`，拦截 LIVE-GEO 80/80 型统计失真。
- [ ] **P0-04 实体锁定与出处白名单确定性校验（`GQM_08`、`GQM_09`）**：核验租户锁定实体（品牌/产品/机构/人物/文号）无篡改；所有新增出处与 URL 必须精确命中活跃 `active_materials`（拦截 `E02`）。
- [ ] **P0-05 资料授权与撤权实时二次复核（`ERR_GEN_CONSENT_REVOKED_MID_RUN`）**：在 WP13 落盘新版本前再次查询 WP06 `active_materials` 与 `restricted_material_versions`，若执行期间发生撤权或事实转 `DISPUTED`，强制废弃草稿并输出 `HOLD_PUBLISH`。
- [ ] **P0-06 持久化 `VerificationResult` 与 `failure_cases`**：严格对齐 V1 契约 `VerificationResult`（`overall_pass`, `violation_codes`, `frozen_blocks_intact`, `edit_ratio`, `shrink_ratio`, `fact_conflict_count`, `cascade_conflict_count`, `rerank_delta`, `failure_type`）。

## P1（闭卷语义核验、出处支持度与跨段级联扫描）
- [ ] **P1-01 闭卷原子声明核验器（`GQM_05`、`GQM_06`）**：抽取改写新增与变动原子声明，采用**非同源模型**（优先本地 `Bespoke-MiniCheck-7B Q4_K_M` 分时显存加载，或跨供应商 `qwen4-max` / `deepseek-v4-pro`）对 `(原文 ∪ authorized_fact_whitelist)` 做严格闭卷蕴含判定；**永久禁用参数记忆短路**。
- [ ] **P1-02 出处—主张真实支持度核验（`OP_08C`、`GQM_09`）**：对每条内联引用执行出处段落闭卷 NLI（阈值 `$P_08C_MIN_ENTAILMENT = 0.75`，待标定），不支撑时剥离并记 `E03`。
- [ ] **P1-03 跨段隐式定性表述级联扫描器（`OP_13D`、`GQM_22`）**：凡执行 `OP_13B/13C/17A` 更新数值后，自动扫描全篇依赖同实体的其余段落，识别“不超过/低于/持平/最新”等隐式矛盾句并触发 `OP_17B` 级联同步或 `HOLD_PUBLISH`（防 EditPropBench 29.5%–85.2% 漏改）。
- [ ] **P1-04 生成后风格一致性与可读性软评分（`GQM_04`、`GQM_12`、`GQM_13`、`GQM_14`、`GQM_16`）**：计算 BGE-M3 CPU 块级语义保真度（承接 R1 从触发期移出的 `F_RSK_C03`）、16 维风格一致性 `SPS`、模板词增量与跨段 5-gram 重复率；软指标超阈触发告警或转 WP14 审稿提示，不静默放行硬错误。

## P2（本地检索悬崖门禁与中文 30 篇陷阱盲测）
- [ ] **P2-01 接入本地 `bge-reranker-v2-m3` 检索悬崖门禁**：在代理 Fan-Out 子问上对比改写前后重排分，防止 Rank-10→11 截断悬崖（`rerank_delta` 入账 `VerificationResult`）。
- [ ] **P2-02 执行 `GEO-032` 30 篇中文 5 类事实陷阱盲测**：覆盖价格篡改、单位偷换、工况剥离、跨段级联矛盾、错配引用 5 类陷阱，实测 `Bespoke-MiniCheck-7B` 与跨模型 Verifier 的精确率/召回率与 RTX 4070 8GB 显存峰值（`GEO-026`）。

## P3（验收与合规）
- [ ] **P3-01 `GB 45438—2025` AI 标识元数据绑定**与不可变差异可视化载荷交付 WP14。
- [ ] **P3-02 2 GiB 轻量部署隔离**：所有 7B NLI / Reranker 仅在本地工作站或独立 GPU 节点运行，严禁部署至腾讯云 2C/2 GiB CVM。
