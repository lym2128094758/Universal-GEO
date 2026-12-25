# BUILD-033 · IN_PROGRESS

BUILD-032 · 隔离坏文件导入并为解析失败提供具体提示 · TESTED。损坏 DOCX 容器及 XML 曾触发 500。现在覆盖 12 组异常，包括缺失工具、PDF 解析超时和无正文、编码异常、空字符与不支持的格式。失败不生成原件，随后正常导入成功。11 项联合回归通过，工具异常使用注入模拟。

按 AUTONOMOUS_ROADMAP 和持续指令继续。保留既有验收和本地原件，启动 .\Start-GEO.ps1 -NoBrowser，测试用独立库。
