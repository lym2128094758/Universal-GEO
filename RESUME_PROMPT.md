# Universal GEO 持续研发恢复说明

在 D:/gpt/projects/universal-geo 读取 ACTIVE_WORK_PACKAGE.md、AUTONOMOUS_ROADMAP.md、KNOWN_ISSUES.md，检查 `git status --short` 和 `git log -6 --oneline`。先复用 D:/gpt/outputs/GEO-SYSTEM-BUILD-编号 的已有证据，按在途任务继续，保留初次失败和修复复验。

从项目目录运行 `.\Start-GEO.ps1 -NoBrowser`，访问 http://127.0.0.1:8763/ 。迁移 0026_studio。只对隔离库执行集成测试，先运行 `. ./scripts/Geo-Database.ps1` 配置本机环境，设置仅供本机隔离测试的 `$env:GEO_TEST_ADMIN_DATABASE_URL='postgresql+psycopg://geo_studio@127.0.0.1:55631/postgres'`，再执行 `.venv/Scripts/python -m pytest tests -q`。新建的 geo_test_ 临时库由测试夹具管理，不覆盖工作台库。复现实验见 019/独立复现.zip 的 README.md，统计脚本可在无第三方依赖环境运行。交付归档先预览，仅在核对保护项和摘要后应用。

不读取或输出明文凭据，不外发、不计费、不发布、不升级生产策略、不下载大型模型、不推送远程。缺数据保留缺测，真实授权和科研裁决另列。

自 BUILD-065 起先读取 CORE_DEVELOPMENT_QUEUE.md 及 CORE_DEVELOPMENT_QUEUE.json。当前 Git 与 ACTIVE_WORK_PACKAGE.md 优先于旧摘要。查看任务 evidence 保存的隔离回归、裁决和业务实测，再领取未完成的核心模块。
