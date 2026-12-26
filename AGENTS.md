# GEO 工程约束

- 正式源码保持在 `D:\gpt\projects\universal-geo`，原始验收证据保持在 `D:\gpt\outputs`，原始研究材料保持在 `E:\RAG`。
- 研发审查从 GitHub 私有仓库的 MASTER_REPORT.md 进入。用户提出本地交接或复现包时，再运行 `scripts/geo_delivery_archive.py`，先预览再应用。按历史交接、验收、研究、独立复现、实验、里程碑、进度和索引八类归档至 `E:\GEO_Archive`。
- 桌面自动识别 Windows Known Folder 路径，最多保留最新工程审查包、总报告、研究成果、当前复现包和项目进度五个标准 GEO 文件。缺成果时省略；通过 `--protect` 保留正在使用的复现输入。
- 先复制并核对 SHA256，ZIP 须通过 CRC 验证。随后才可以更新标准文件或删除对应桌面旧副本。同名不同内容不得覆盖归档，按哈希去重，记录源名称、时间、内容哈希及目标。待确认文件保持原位。
- 进度总览区分实际实现、模拟实现、研究方案、待验证、生产可用，记录 Git 和迁移状态。归档流程不修改正式源码、Git 历史、数据库、原始研究和原始验收证据。


## GEO-GITHUB-001 持续同步

- 用户已授权把本工程经检查的成果同步至 https://github.com/lym2128094758/Universal-GEO.git 的私有 main。按 [私有同步规范](docs/github-sync.md) 核对归属和状态，使用普通快速前进推送。
- 每个独立任务运行关联测试，更新 MASTER_REPORT、DEVELOPMENT_PROGRESS、EXPERIMENT_STATUS 与 STRATEGY_STATUS，提交后从原仓库执行 python scripts/geo_github_sync.py publish tests/...。该命令审查全部可达历史、生成独立脱敏版本、推送和核对远程 SHA。
- 原始 Git 历史、真实客户文章、第三方全文、运行凭据、缓存、DB 备份、浏览器资料、模型权重和未脱敏原始回执保留本机。同步失败保留本地提交与回执，在不依赖同步的任务上继续。
