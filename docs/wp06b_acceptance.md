# WP06-B 补充实施验收

**WP06-B · PARTIALLY_IMPLEMENTED**。本地闭环通过，完整事实治理还有功能缺口。

当前本地范围见 [架构审计](wp06_gap_analysis.md)、[资料三区与撤权](material_zone_contract.md)、[双时态事实](fact_bitemporal_contract.md) 和 [混合检索](hybrid_retrieval_contract.md)。

运行环境为 Windows 本地 PostgreSQL 18.7。实库新增修订 0008_wp06b_governance。历史迁移保持不变，回退重放只在独立测试库执行。

用虚构考研机构执行了 HTTP 资料登记与审签、事实候选和确认、精确证据、两个并发纠错、历史查询、三模式召回、撤权及同键导入重放。实库演示确认撤权前各召回模式各 1 条，撤权后各 0 条。纠错前的 2025 年价格为 3000 元，纠错后为 3200 元，2026 年仍为 3500 元。补录待审状态不可被事实查询选中。向量分支使用 mock 评估。

| 验证命令 | 实际结果 |
|---|---|
| alembic heads / current / upgrade head | 在一次性数据库升级至 0008_wp06b_governance，隔离回退复升测试通过，原冻结 WITHOUT OVERLAPS 始终存在 |
| pytest tests/db -q | 17 passed |
| pytest tests/unit -q | 4 passed |
| pytest tests/integration -q | 31 passed |
| pytest tests -q | 111 passed，1 条既有 Starlette TestClient 弃用警告 |
| ruff check . / git diff --check | 通过 |
| pre-commit | Ruff 和 Detect secrets 通过 |

并发纠错实际返回 200 和 409。数据库约束拦截重叠事实。无权限、D 级事实资料、生成稿派生和证据跨度错配被拒绝。向量空间检查使用同维不同模型、同模型不同 mock 标记的模拟 provider。所有运行数据为测试夹具，与真实 GEO 试验无关。

## 残留限制

WP06 完整冻结验收仍为 PARTIALLY_IMPLEMENTED。实际身份、Docker、2 GiB 限额、COS、真实模型和规模质量待验收。事实精确区间更正通过，部分区间拆分、多证据来源与授权撤销后受限审计访问仍待实现。BM25/融合权重、字典与重建参数待调研实测。源码尚未有 Git 首次提交，本轮未创建提交或推送。
