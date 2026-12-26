# BUILD-063 · IN_PROGRESS

BUILD-062 · 在本机推理页接入扫描 PDF 单页识别 · TESTED。使用工作台选择两页合成 PDF 的英文及中文页，逐页识别并核对 SHA-256。第三页不存在时返回 422。隔离 PostgreSQL 回读未生成文章、草稿或对象。原件采取临时读取，结果保持待人工复核。25 项专项与 1 项 Chromium 实库通过。

继续查阅 AUTONOMOUS_ROADMAP.md。工作台使用 .\Start-GEO.ps1 -NoBrowser 启动，集成测试使用独立库。
