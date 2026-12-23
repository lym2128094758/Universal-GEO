# GEO-MODEL-001-B 首次调用复现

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
