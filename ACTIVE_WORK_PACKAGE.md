# BUILD-051 · IN_PROGRESS

BUILD-050 · 在读取与解码前检查导入文件大小 · TESTED。在 Chromium 选取 12000001 字节合成文件，修复前读取与请求各 1 次，修复后均为 0。正常 12000000 字节 DOCX 在独立 PostgreSQL 成功导入，原件按字节回读一致。类型不符或超限的请求进入解析前拒绝，12 项专项与 Chromium 42 项通过。

按 AUTONOMOUS_ROADMAP 和持续指令继续。在项目目录运行 .\Start-GEO.ps1 -NoBrowser，测试使用独立数据库。
