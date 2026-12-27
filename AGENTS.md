# GEO 工程约束

- 正式源码保持在 `D:\gpt\projects\universal-geo`，原始验收证据保持在 `D:\gpt\outputs`，原始研究材料保持在 `E:\RAG`。
- 研发审查从 GitHub 公开审查仓库的 DESIGNER_START_HERE.md 进入。用户提出本地交接或复现包时，再运行 `scripts/geo_delivery_archive.py`，先预览再应用。按历史交接、验收、研究、独立复现、实验、里程碑、进度和索引八类归档至 `E:\GEO_Archive`。
- 桌面自动识别 Windows Known Folder 路径，最多保留最新工程审查包、总报告、研究成果、当前复现包和项目进度五个标准 GEO 文件。缺成果时省略；通过 `--protect` 保留正在使用的复现输入。
- 先复制并核对 SHA256，ZIP 须通过 CRC 验证。随后才可以更新标准文件或删除对应桌面旧副本。同名不同内容不得覆盖归档，按哈希去重，记录源名称、时间、内容哈希及目标。待确认文件保持原位。
- 进度总览区分实际实现、模拟实现、研究方案、待验证、生产可用，记录 Git 和迁移状态。归档流程不修改正式源码、Git 历史、数据库、原始研究和原始验收证据。



## GEO-GITHUB-002 持续同步

公开 main 只能经独立镜像、提交级逐文件白名单与历史检查更新。每个阶段完成后按 [审查发布规范](PUBLICATION_MANIFEST.md) 更新已审证据与阶段数据，运行 refresh、关联测试、提交、publish-public 和独立回读。禁止推送原始历史、受限稿件、未脱敏回执和权重。失败保留 PENDING。
