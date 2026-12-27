# GEO-GITHUB-001 私有同步规范

指定仓库为 [Universal-GEO](https://github.com/lym2128094758/Universal-GEO)。允许发送目标为 `main`。发布前与远程回读时核对仓库 ID、归属、Private、默认分支和推送权限。

## 每个独立任务的交付入口

1. 在正式本机工程完成相关测试、提交成果，更新总报告、研发进度、实验状态和策略矩阵。保留精确测试版本及缺测。
2. 在干净的 `main` 运行同步命令，替换示例中的测试路径。

   ```powershell
   python scripts/geo_github_sync.py publish tests/unit/test_geo_github_sync.py
   python scripts/geo_github_sync.py status
   ```

   发布入口会再次运行所选测试与 Ruff，检查所有待同步历史，核对已知本机私有原稿的正文片段，再生成独立目录中的脱敏历史。测试过程中的修改会阻止推送。
3. 读取本地 `.git/geo-github-sync.json`。状态 `VERIFIED` 附本地 SHA、脱敏远程 SHA、文件数、测试与检查结果。中断或失败状态 `PENDING` 保留本地继续开发的依据。后续重试须从正式仓库执行同一命令。
4. 已验证回执生成后继续核心队列。源 Git 的直接推送钩子保护原始身份元数据。只允许在针对性的任务检查完成后执行发布。

研发审查以 GitHub 私有仓库的 `MASTER_REPORT.md`、提交和复现材料为入口。需要离线交接或复现包时按用户要求生成。

## 版本和安全范围

本机正式仓库保留原提交。独立目录 `universal-geo-github-sync.git` 使用固定的中性 Git 身份重建完整历史，逐提交比对父链、文件树、消息、日期与历史数量。同步版本与本地原始提交的 SHA 通过回执关联。普通 Fast-forward 推送将拒绝覆盖并行变更。

GitHub CLI 可使用已认证会话，或从 Git Credential Manager 获取凭据。临时凭据仅传给当前核对进程。浏览器资料、配置、权重、私有客户文章、未脱敏模型原始回执、数据库及缓存留在本机。独立再分发许可未确认的第三方全文以引用及来源登记。

附加私有输入使用 `--private-source` 指定本机文件，位于子命令之前。该选项仅参与本机扫描。遇到未处置匹配时保留原始成果，审查镜像后再同步。
## BUILD-155 公开研究模式

仓库为 Public 时，使用带版本的本机清单。私有完整历史流程继续独立检查 Private。公开模式只从当前已公开 main 派生一次经过审查的文本快照，使用中性 Git 身份和固定提交消息。无需同步原本机提交消息、作者身份和修改中间版本。抓取与推送只针对 main，另在前后回读历史研究分支。

清单放在授权本机成果目录。有四个键，版本为 `geo-public-research-v1`，`remote_base` 为本次审查的公开 main，`local_revision` 为本次正式源码提交，`files` 为逐路径精确 SHA-256 映射。逐个检查源码、自己的汇总和测试。授权不明的文件从清单排除，客户语料、模型原始响应及研究全文留本机。每次发现内容改变后需要按新版本重新检查清单。

```powershell
python scripts/geo_github_sync.py status-public
python scripts/geo_github_sync.py --manifest <local-manifest> stage-public
python scripts/geo_github_sync.py --manifest <local-manifest> publish-public tests/unit/test_geo_public_sync.py
```

`stage-public` 生成可独立查看的本机公开快照。发布同时校验仓库身份、可见性、引用、相关测试和所有本机可达历史。回执保存在本机 Git 元数据目录的 `geo-github-public-sync.json`。历史白名单以外的差异留待下一份审查清单。
