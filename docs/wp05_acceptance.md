# WP05 原始数据与版本保存验收

**CONDITIONALLY_PASSED**。验收使用 Windows 本地临时 PostgreSQL 18.7、真实本地文件和 S3/COS mock。Docker 与真实云端对象存储为 NEEDS_ENVIRONMENT_TEST。

## 迁移与验证范围

0006_wp05_retention 增加 RLS 隔离的对象清单并扩展既有 lineage_edges。WP03、WP04 冻结迁移保持原样。新生产角色写入的版本须在同一事务具备原始对象清单。对象清单以第 1 版为根，旧接口 version_num 保持从 0 起算。历史 WP04 内联正文保留，仍待独立的批量回填。

实库验证新增版本的父链、原始字节与 DB 清单、不可变约束，以及存储失败时的数据库回滚。测试尝试篡改文件，完整性接口返回 ERR_GATE_BLOCKED。重复导入与快照重放未创建重复血缘。跨租户版本、对象键、快照和父版本访问被拒绝。文件上传与文本输入的 HTML 保留，DOM/AX 支持调用方提交快照内容与空可选值。没有真实浏览器采集结果。

## 命令与结果

| 命令 | 结果 |
|---|---|
| alembic upgrade head | 实库升级至 0006_wp05_retention |
| pytest tests/storage -q | 11 passed，本地文件与 mock 契约 |
| pytest tests/integration -q | 18 passed，PostgreSQL 18.7 |
| pytest tests -q | 92 passed，1 条既有 Starlette TestClient 弃用警告 |
| ruff check . | 通过 |
| git diff --check | 通过 |

## 后续验收

Docker、2 GiB 限额、真实 COS/S3、对象保留政策与正式部署待验收。WP04 旧正文对象的批量回填、提交失败后的孤立对象对账和浏览器 DOM/AX 采集尚未实施。WP06 可使用已通过 P0 的新版本在隔离开发环境开始。
