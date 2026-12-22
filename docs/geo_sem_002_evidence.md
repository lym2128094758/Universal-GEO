# GEO-SEM-002 单篇文章证据复核

`geo.application.evidence_review.review_evidence` 接受由可信调用者建立的租户数据库事务、已审核隔离租户/项目集合与已决策 run。只读取允许的 LocalStore 对象。复用 WP11 scope、WP12 checked_source、WP06 当前冲突与过期检查、WP05 原始哈希和 WP08 解析版本。没有新增持久化表、对外接口和事实库写入。

`Evidence` 对每个观察保存文章版本、块、句、证据 ID 和 UTF-8 范围。数字、否定、主体等词只有显式句内绑定时才作答案证据。同段或相邻文本指代只给候选主体；表格单元格保留相同列的表头和近邻正文块候选。两者不推断事实。分类独立记录源声明、真实性、事实授权、主题相关性和答复支持。原文组关系只证明这篇文章列出了相关项目。引用外部事实仍须走现有审核、授权及版本链。

`Sufficiency` 汇总必要子问的候选、支持、矛盾、缺失、限定和不确定原因。R2 落选时，仅对原文中唯一一组可定位的显式受众或服务列表做结构回查。分类器具备有限词表与句内规则，尚未解析泛化复合条件及跨段语义，不可从 NO_OP 推断没有答复证据。

`source_preview_sem002` 只在准确源字节、明确结构、预算和冻结允许时插入换行。编辑不改变已有子句边界，支持校验补丁、原文恢复和 WP13 fact_gate 组件对照。WP13 正式端点仍需正式候选与审批。正式 S2 资格、32 关系、统计口径保持冻结。

复跑合成库和 150 组排序，用已缓存的模型路径执行 `scripts/run_geo_sem_002.py --model ... --tokenizer ... --version ... --output ... --prior ...`。设置 GEO_SEM002_FAIR 指向结果后运行 `pytest tests/integration/test_sem002_fair.py -q`。实库由既有 GEO_TEST_ADMIN_DATABASE_URL 提供隔离权限。
