# WP07 供应商能力

| 实现 | 能力 | 实际验收 |
|---|---|---|
| OpenAI 兼容 Chat Completions | 文本、结构化 JSON、SSE、错误和用量标准化 | MockTransport |
| DeepSeek 兼容配置 | 标准聊天、JSON object、SSE、cache hit 用量适配 | MockTransport |
| MockLLMProviderAdapter | 文本和 JSON 脚本、用量、故障注入与异步中断 | 本地单元和集成 |
| BGE-M3 ONNX 本地 | 1024 维稠密向量 | 已有权重 CPU 冒烟 |
| 本地 Reranker | 注入评分实现，保留出处、候选和回退 | 模拟评分器 |
| OCR | 页面出处、时间和哈希，待核查结果 | mock |

Gemini 原生、通义千问、火山方舟及本地生成或自研模型由未来适配器扩展，均无真实联调记录。远程 embedding、gte-multilingual-base 和 Qwen3 量化重排尚未提供完整后端。嵌入、重排和 OCR 目前通过各自的本地入口，七类槽位可配置但统一网关仅直接派发生成与流式调用。

Capabilities 声明 JSON 能力、streaming、embedding、reranker、多模态、system 消息、上下文、输出、RPM/TPM、并发及快照精度。正式配置需要以实际平台为准。OpenAI 与 DeepSeek 使用相同 HTTP 边界、不同能力声明。 [OpenAI 结构化输出](https://developers.openai.com/api/docs/guides/structured-outputs) · [DeepSeek JSON 输出](https://api-docs.deepseek.com/guides/json_mode/) · [DeepSeek 聊天接口](https://api-docs.deepseek.com/api/create-chat-completion/)

```mermaid
flowchart LR
    A["当前配置"] --> C["解析新配置并校验全部引用"]
    C -->|通过| D["原子替换"]
    C -->|失败| A
    A --> E["运行中请求固定旧绑定"]
    D --> F["新请求固定新绑定"]
```

服务端可用 reload_routes(router, path) 更新配置。外部 model 需 external=true、catalogue_id、HTTPS endpoint 与 key_env。示例键名 GEO_PROVIDER_API_KEY，值由部署密钥服务提供占位符对应的凭证。每次重试与备用路由均重新执行授权和预算，初始为本地的请求禁止切换外发。

离线配置示例可直接使用。

```json
{
  "models": {
    "fixture": {
      "model": {
        "provider": "mock",
        "name": "fixture",
        "config_version": "dev-1",
        "is_mock": true,
        "capabilities": { "streaming": true }
      }
    }
  },
  "routes": { "generation": ["fixture"], "extraction": ["fixture"] }
}
```

外部配置另设 endpoint 为部署批准的 HTTPS 地址，key_env 为 GEO_PROVIDER_API_KEY。密钥由部署环境注入，例如 `GEO_PROVIDER_API_KEY=<provider-credential>`，无需写入配置文件。
