# BUILD-027 · IN_PROGRESS

BUILD-026 · 统一校验冻结选区与原文证据的整数位置 · TESTED。最初文章和知识库均把布尔值当作合法坐标，核验入口也接受错误选区。修复后 20 项定向回归通过，检查存储、核验与规划，保留 CRLF、中文与表情的原文位置。已存错误版本不自动改写。

按 AUTONOMOUS_ROADMAP 和持续指令继续。保留既有验收和本地原件，启动 .\Start-GEO.ps1 -NoBrowser，测试用独立库。
