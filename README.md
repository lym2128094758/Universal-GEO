# Universal GEO

面向生成式搜索内容优化的本地研究工作台。文章版本、授权证据、候选改文、独立核验、检索对照和人工反馈通过同一运行标识关联。

**从 [总设计师报告](MASTER_REPORT.md) 开始。** 报告汇总当前工程、实测证据、未决问题和在途工作。[研发现状](DEVELOPMENT_PROGRESS.md) · [架构](ARCHITECTURE.md) · [复现实验](EXPERIMENT_STATUS.md) · [策略与操作](STRATEGY_STATUS.md) · [恢复说明](RESUME_PROMPT.md)

## 本机运行

使用 Python 3.12、uv 和 PostgreSQL 18。Windows 环境从项目目录运行 `.\Start-GEO.ps1`，打开 [本机工作台](http://127.0.0.1:8763/)。已有工作台数据库使用 `0026_studio` 迁移。首次使用、系统依赖及 WP 接口见 [WP 工程手册](docs/wp-engineering-guide.md)。

1. 在项目中导入或录入文章，保存查询、正文版本和冻结范围。
2. 检查证据来源、有效期与授权，再生成规划。
3. 在审批后回读候选、核验和差异。接受候选后，工作台创建新版本。
4. 在同一运行中查看固定检索对照、反馈及影子资格。

## 研发与交付

在隔离 PostgreSQL 上运行相关测试。按 [同步规范](docs/github-sync.md) 更新指定 GitHub 私有仓库，研发审查从该仓库的总报告进入。研究材料的版本、来源与复现方法见 [历史研究索引](research/README.md)。

工作台支持离线研究和人工验收。真实平台收益、独立人工金标与生产结算仍需对应证据。

## 第十五阶段研究入口

[总设计师报告](MASTER_REPORT.md) · [科研验收](research/real-v2-acceptance.md) · [真实实验](RESEARCH_EXPERIMENTS.md) · [数据与任务登记](research/corpus/dataset-benchmark-registry.json) · [本机预览](docs/real-preview-build136.md)
