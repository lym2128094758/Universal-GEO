# Universal GEO 持续研发恢复说明

## GEO-V4-FIX-001

14 个修复专项的证据入口为 [联合验收](research/review/engine-v4-fix001/14.md)。恢复先核对本机与公开基线，再读本机报告目录 D:/gpt/outputs/GEO-V4-FIX-001 下的 FIX_RESUME.md。冻结主组 200 及机会组 100 的结果，保持留出不入训。优先研究合格实质候选、前提真值、连续问答增量检查，延用公开白名单机制。

## 第四代联合验收

优先阅读 [V4 联合验收](research/review/engine-v4/FINAL.md)。R1、S1、S2 证据分开，禁止按测试结果调阈值。后续按既有精确白名单、全历史审计、镜像提交与远程回读机制继续。未授权的原文、原始回执和权重不得进入镜像。

以 [总设计师入口](DESIGNER_START_HERE.md) 和 [审查发布规范](PUBLICATION_MANIFEST.md) 为准。阶段结束更新 stage.json 及相应证据，运行 python scripts/geo_review.py refresh，提交后经精确白名单 publish-public，核对独立 readback。

1. 在正式本机工程目录读取 [总设计师报告](MASTER_REPORT.md)，再核对 [核心队列](CORE_DEVELOPMENT_QUEUE.md)、`CORE_DEVELOPMENT_QUEUE.json`、[在途任务](ACTIVE_WORK_PACKAGE.md) 与 Git 状态。优先继续已有真实证据的在途任务。
2. 使用现有本机工作台与隔离 PostgreSQL。启动脚本和复现实验从 [README](README.md) 与 [研究索引](research/README.md) 进入。测试管理员地址通过环境变量传入，记录测试对应的精确版本。
3. 每个独立任务在正式本机仓库保存提交前，更新总报告、进度、实验和能力矩阵。保留失败复现、已验证的差异、下一步和缺测。
4. 提交后执行 [GitHub 同步规范](docs/github-sync.md) 的发布入口，传入真实相关测试路径。核对仓库可见性后选择对应发布流程。Public 走带精确白名单的研究快照，Private 走独立脱敏历史。成功以回读远程 main SHA 及研究引用复核为准。
5. 审查优先使用 GitHub 仓库中的总报告、已发布源码和实验索引。离线交接包按用户要求生成。
6. 远程失败时保留本地提交和同步回执，修复后重试，继续执行不依赖远程的任务。

仅工作范围内使用凭据且保持在本机凭据管理器。真实客户材料、未脱敏请求响应、数据库、本机浏览器资料、权重和缓存保持在授权本机范围内。生产发布、计费和正式晋级须有对应的独立授权与证据。

第十五阶段接续时，使用 [综合验收](research/real-v2-acceptance.md)、[语料与用途表](research/corpus/dataset-benchmark-registry.json) 和 [核心队列](CORE_DEVELOPMENT_QUEUE.md)。独立双审返回后使用冻结批次和独立回执核对；若现有资源缺少完整可编辑原文，先在已授权来源寻找匹配的文体与事实证据，再开展注册策略因子试验。遵循原有事实锁和 WP13。

GEO-COMPETITION-001 接续时先读取 [GEO-COMPETITION-001 综合验收](research/competition-acceptance-build145.md) 和 [复现索引](research/competition-replay.md)。按来源族审查意图、局部换段和正式版本，保留独立对照、资源阻塞、事实授权与回退记录。

GEO-CORE-OPTIMIZATION-001 接续时读取 [BUILD-154 验收](research/core-optimization-acceptance-build154.md) 和 [复现](research/core-optimization-replay.md)。沿用正式策略前置和权限，补齐独立语义与可比较的多候选。


GEO-AUTONOMOUS-RD-001 接续时读取 [专项证据和复现入口](research/autonomous-rd-checkpoint.md) 和本机成果目录的 `AUTONOMOUS_RD_QUEUE.json`。继续独立自然改稿审核和真实多策略安全编辑，保留固定来源、预算与原文对照。外部平台、真实业务、人工盲评缺测保持未测。旧留出一旦用于修复即转为开发回归记录。
