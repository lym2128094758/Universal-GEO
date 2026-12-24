# GEO-MODEL-001-B 首次调用复现

R1 统一入口为 `scripts/Start-GEO-Model-Test.ps1`。下列说明属于上一版本，旧启动脚本的真实请求入口已关闭。

## R1 操作

在任意 PowerShell 从项目脚本绝对路径启动，脚本随后自动定位仓库、虚拟环境和本地 PostgreSQL 18。它在用户本机开设专用回环实例，通过 Windows SSPI 登录，自动迁移及准备测试租户、项目、虚构材料、模型、墨点费率、预算和探针审批申请。传入 `-PrepareOnly` 可离线验证以上步骤。

脚本使用本终端已有的新密钥或隐藏输入，退出后恢复进程环境。唯一允许发送的文本为「请仅回复：GEO模型连接成功。」。显示实际发送内容和 2.304 墨点预占后，需要账户操作者明确确认供应商对 1214 的 `max_tokens=64` 确实限制全部计费输出，包括推理 Token。公开价目表目前只可核实 1017，因此公开资料不足以自动开闸。

探针继承 `%LOCALAPPDATA%\UniversalGEO\GEO-MODEL-001-B` 下原有单次账本。遇到旧预占或异常回执都必须停止。数据库保留待对账记录，成功响应按返回用量报告估算上界，控制台扣费单独核实。回执文件不保存模型生成正文，正文仅显示在交互终端，过滤控制字符并遮蔽本次密钥。

业务阶段仍由 WP07–WP13 依据真实授权、规划审批和独立核验处理。探针的确认不会签发业务授权，虚构对照文章只停留在研究材料区。首笔未核对前，业务请求保持关闭。R1 没有为业务阶段启动新的次数或墨点额度。

## 历史说明

仅限本轮批准的虚构探针。脚本通过 WP07 检查真实隔离测试授权，在本地写入单次预占和对账记录，且仅发送固定短提示。正文外发仍须走 WP07–WP13 正式授权和审核链路。

1. 在端砚控制台核对精确模型 `deepseek-v4.1-flash-1214`、输入与输出费率，以及 `max_tokens` 是否约束该模型所有计费输出（含推理 Token，如适用）。若输出上限无法确认，停在此步。
2. 在回环地址的专用 PostgreSQL 测试库（数据库名以 `geo_test_` 开头）开设独立租户与名为 `GEO-MODEL-001-B isolated probe` 的项目，将探针提示对应的纯虚构材料登记为有效材料。在终端设置 `GEO_MODEL_001B_TEST_DATABASE_URL`、`GEO_MODEL_001B_TEST_TENANT`、`GEO_MODEL_001B_TEST_PROJECT`、`GEO_MODEL_001B_TEST_MATERIAL`。使用 `.venv\Scripts\python -m scripts.geo_model_001b_probe --describe-request` 离线生成申请指纹，将其与材料范围交给授权人登记，脚本不会创建审批。
3. 在已配置新密钥的 PowerShell 会话执行下面的启动命令。尚未配置时使用第一条命令，在隐式输入提示中填写新密钥。环境变量仅随当前进程传递。

```powershell
.\scripts\Set-GeoInternEnvironment.ps1 -Model deepseek-v4.1-flash-1214
.\scripts\Start-GeoModel001BProbe.ps1 -ConfirmOutputLimit
```

4. 运行后查看 `%LOCALAPPDATA%\UniversalGEO\GEO-MODEL-001-B\receipt.json`，按调用时间、模型及 Token 用量比对端砚控制台实际扣费。响应原文、供应商请求头、密钥均无须交接。
5. 脚本仅支持这一笔探针，不进行自动重试或后续文章请求。若只有预占记录、返回模型不符、用量不全或费用不明，保留原记录并停止，等待对账。

费率根据本轮账户控制台确认值，按百万 Token 计费。预占为 2.304 墨点，按 2,048 输入 Token 加 64 输出 Token 的上界计算。回执中的墨点是依据返回用量按普通输入价计算的上界，实际扣费以控制台为准。

公开文档与账户模型目录可能不同，公开页当前列出的是 `deepseek-v4.1-flash-1017`。该 ID 不会被脚本使用。[端砚模型与计费说明](https://discovery.intern-ai.org.cn/token-plan/home?dockey=04-model-limits-and-pricing.md&tabIndex=3)
