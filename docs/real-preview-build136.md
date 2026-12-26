# BUILD-136 · 已验收源码的第二个本机预览

精确源码 6fd1816 在隔离 PostgreSQL 完成全量回归 1,324 项，另行明确运行 Studio/browser/规划/授权 6 项。两次运行都无失败、跳过或错误。全量初次收集遭到 Windows 短暂的 OR-Tools DLL 拒绝访问，独立重新加载验证后完整重跑。留存两次 JUnit 结果，计数仅采用完成的重跑。

当前稳定预览使用 http://127.0.0.1:8792 并绑定专用数据库 geo_preview_real136。六行业分别走真实浏览器打开第 1、2 版，第二版逐行核对参数矩阵。上一次预览 8791 及既有工作台 8763 均在线，迁移和备份回退沿用 BUILD-120 的独立恢复验收。这里的 1,324 项只对应精确验证过的源码，之后的研究脚本各按专项证据登记。

源稿、候选和截图留在本机。将获准部署的稳定源码 src 用作 PYTHONPATH，在匹配的预览数据库上使用已有入口 python scripts/serve_real_preview120.py <稳定代码目录> <独立储存目录> --port 8792。切换与回退见下方原流程。

[验收聚合](../research/results/latest-stable-build136.json) · [备份与切换演练](real-preview-build120.md)
