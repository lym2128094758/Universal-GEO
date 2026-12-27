# 公开审查发布规范

[本轮清单](research/designer-review/review_manifest.json)按仓库 LF 字节计算 SHA-256，PNG 按原始字节。清单不包含自身。只用公开历史为父提交。原始仓库、研究归档分支和公开镜像互相独立。

1. 阶段结束只整理经检查、获准公开的项目材料。先补证据、实验总账和能力变更，更新 [阶段字段](research/designer-review/stage.json)。旧 MVP 数据为冻结记录，新实验用独立目录和编号。新来源需先做权限和正文审核。
2. 在工程根运行 `python scripts/geo_review.py refresh`。由阶段内容重建首页、报告、进度、能力、实验、失败、案例、未决项和机器索引，核对清单、相对链接、测试路径与数字。运行 `python scripts/geo_review.py stats`、关联测试和 `python scripts/geo_sync_audit.py <逐项已审路径>`。检查 diff 后只提交明确路径。
3. 在库外准备版本 geo-public-research-v1 的 JSON 白名单。remote_base 为已核对公开 main，local_revision 为本机 main，files 为逐项批准的仓库路径及对应 Git blob 的 SHA-256。禁止使用全目录通配批准。运行 `python scripts/geo_github_sync.py --manifest APPROVED.json publish-public tests/unit/test_geo_review.py tests/unit/test_geo_public_sync.py tests/unit/test_geo_github_sync.py`，追加该阶段测试。
4. 发布器自动阻断过时索引，扫描源与公开历史，运行测试、Ruff 和精确路径检查，预检镜像后只快进推送。用临时独立浅克隆核对提交和清单，复查公开页面与逐题统计。失败记录在本机 Git 目录 geo-github-public-sync.json，按 PENDING 查明远端实际状态再重试。不能自动认定新正文可再分发。

仅放行两个已经逐图看过且内容固定的虚构案例截图。JavaScript 此次仅补 deep3.js，仍需精确摘要。04、27、36、客户材料、题面、未脱敏响应、凭据、个人映射、第三方全文、权重和运行环境均不进入公开投影。
