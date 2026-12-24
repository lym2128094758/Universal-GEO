# Universal GEO 恢复提示词

继续 D:/gpt/projects/universal-geo 的 GEO-SYSTEM-BUILD-001。先读 AGENTS.md、PROJECT_OVERVIEW.md、SYSTEM_BUILD_PROGRESS.md、KNOWN_ISSUES.md、NEXT_TASKS.md，检查 git status 和 git log。验收根为 D:/gpt/outputs/GEO-SYSTEM-BUILD-001。只读历史 HOTFIX 与同级 R1，不重写账本和原件。禁止外部付费请求、外发文章、真实发布、远程推送、未经审批变更正式权重及生命周期。

运行 .\Start-GEO.ps1 -Demo。工作台只用 127.0.0.1:8763。测试前在项目根点加载 . ./scripts/Geo-Database.ps1，显式令 PYTHONPATH 包含项目根和 scripts。运行 .venv/Scripts/python -m pytest tests -q，核对 0026_studio 和实库结果。使用 scripts/studio_independent.py 加验收根路径独立复核。复跑实验、新版审计和训练用新输出目录。优先处理 NEXT_TASKS 里可离线推进的条目，保留负结果和证据等级。不要把合成验证、历史回放、真实供应商和人工终审混用。
