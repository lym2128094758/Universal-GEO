# GEO-MODEL-002 隔离业务试验

冻结语料、预注册、测试入口和检索复现程序随源码保存。通过 PowerShell 7 运行脚本，使用已安装的 PostgreSQL 18、pgvector 和项目虚拟环境。

~~~powershell
.\scripts\Start-GEO-Model-002.ps1 -PrepareOnly
.\scripts\Start-GEO-Model-002.ps1
~~~

准备模式做真实数据库迁移、原文导入、冻结块绑定、诊断、CP-SAT 求解和 WP11 计划生成。真实模式从会话环境获取端砚密钥，或在终端隐藏输入。运行使用独立回环 PostgreSQL 实例及 SSPI 验证。只允许端砚官方端点和固定模型 ID。结果写入指定的本地输出目录，原始响应仅留存对外可见正文和计费用量。

WP07 校验原样请求指纹、租户、项目、材料有效期及撤权状态。真实写作路径使用已审批的 WP11 计划和 WP12 精确补丁，候选必须经过 WP13。当前受控操作从可验证的来源保真形式中选句，封存区域只发送 ID。有限重试单独记账；不明响应留待供应商对账。无额外额度配置只由专用运行器持有，限固定租户与项目、回环测试库、固定模型和隔离虚构项目双标识。

实验组 A 保留原文。B 和 C 使用相同文章、查询、模型和原文事实，各接通用编辑和固定 GEO 提示。D 生成受控候选，E 复用 D 的首轮并调用已有内部续轮接口。E 的代理收益只看原文结论位置与编辑成本。留出数据完成本地准备检查，真实模型结果仍需按运行批次审计。主指标采用结构切分和 RRF 下 256 检索 token 的完整原文证据支持率。严格逐字证据支持率会把可核验释义和真实事实丢失归为不同的待审情形，最终需人工盲标。

~~~powershell
$env:GEO_TEST_ADMIN_DATABASE_URL = 'postgresql+psycopg://geo_model002_local@127.0.0.1:55602/postgres'
$out = 'D:\gpt\outputs\GEO-MODEL-002'
$traces = Join-Path $out '09_策略选择与决策轨迹'
$results = Join-Path $out '13_E1_E3检索实验'
$model = 'C:\path\to\local\bge-m3-onnx-snapshot'
.\.venv\Scripts\python.exe -m scripts.geo_model002_retrieval $results $traces $model
.\.venv\Scripts\python.exe -m scripts.geo_model002_report $out
~~~

真实批次完成后，可将检索的 traces 指向 08 真实请求结果目录并输出到同一个检索目录。已保存的取证内容包括失败状态、用量、输入和响应版本、计划及候选。真实批次启动标记避免用同一目录重放付费请求。结果中的墨点为按历史确认费率计算的估算，最终以供应商账单为准。
