# 真实模型接入准备

DeepSeek OpenAI 兼容端点为 `https://api.deepseek.com`。官方当前文档将 `deepseek-flash` 标为托管别名，展示的是服务版本，不能当成本工程锁定快照。JSON Object 仍必须经过 Pydantic 校验。峰时与非峰时价格按官方页面核对并由负责人登记生效时间、币种和汇率，工程没有登记默认商用价格。 [DeepSeek JSON Output](https://api-docs.deepseek.com/guides/json_mode/) · [DeepSeek Models & Pricing](https://api-docs.deepseek.com/quick_start/pricing/)

1. 由管理员准备受信任的 RoutingConfig，仅配置一个 generation Binding。model.external 设 true、provider 设 deepseek、json_mode 设 object，catalogue_id 指定已审批的 llm_models 记录。只在 key_env 中写环境变量名称。
2. 为专用测试租户配置允许外发、项目材料批准、有效的已脱敏请求指纹授权，以及有效价格。配置日、月、每任务上限，且足以覆盖一次模型保守预占。例如管理员可审批每任务 1 CNY、每日 5 CNY、每月 20 CNY。以上是预算示例，不是价格或默认授权。
3. 用项目真实 ID、授权材料和已按 WP11 切分的请求 JSON 运行只读预检。端点传输探测只建立 TLS，不读取密钥或提交正文。
4. 确认后可使用独立的一次性 smoke 命令。它调用 WP07 的结构化入口和预算账本，产物只作响应契约连通性验证，不创建文章版本。正式正文生成路由当前只接受隔离 Mock 或确定性程序。

```powershell
python scripts/check_wp12_model.py --tls-only
python scripts/check_wp12_model.py --config $env:GEO_WP12_ROUTING_CONFIG --tenant $env:GEO_WP12_TEST_TENANT --envelope $env:GEO_WP12_PREFLIGHT_ENVELOPE
# 仅在取得单次付费批准和请求级授权后执行
python scripts/check_wp12_model.py --config $env:GEO_WP12_ROUTING_CONFIG --tenant $env:GEO_WP12_TEST_TENANT --envelope $env:GEO_WP12_PREFLIGHT_ENVELOPE --dispatch-paid-once
```

失败排查顺序为受信配置与 TLS、密钥是否存在、请求指纹授权、材料有效期、价格版本及币种、预算预占、响应 Schema。命令不打印密钥、请求正文或模型正文。
