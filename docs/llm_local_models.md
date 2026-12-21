# WP07 本地模型

`uv sync --locked --extra local-models` 安装 CPU ONNX Runtime 和 tokenizer。LocalOnnxEmbedding 接收现有模型、tokenizer 文件路径与可追溯版本，延迟打开，批处理后 L2 归一化，close 释放引用。加载器只访问本地文件。

本机找到第三方 gpahal BGE-M3 INT8 导出修订 2b34e84df040034d4b9eabb62383a87c18955822，模型文件 569958496 字节，tokenizer 17082799 字节。RTX 4070 Laptop 报告 8188 MiB 显存，本次用 CPU。两个虚构输入均输出 1024 维、L2 范数 1.0，加载和推理一次实际约 2.25 秒。磁盘大小不代表进程峰值，峰值内存、吞吐、2 GiB 容器及真实语料质量待测。[导出模型来源](https://huggingface.co/gpahal/bge-m3-onnx-int8)

通过 EmbeddingRegistry 的 space_id 获取 WP06 兼容 provider。模型名、维度、版本、mock 与归一化共同构成空间标识。WP06 实际向量数据库以模型、版本、维度和 mock 匹配；归一化变更时应同步更换 provider_version。没有改变 halfvec(1024)、覆盖历史向量或将其他维度强制适配进现有列。

本地重排支持惰性评分函数和释放引用，调用方输入已授权候选，adapter 只能提供同长度分数。若模型要求 instruction，以后端实现为准。当前没有 BGE/Qwen 真实重排测试，OCR 只有 mock。真实兼容生成需有受信 HTTPS 端点、环境注入 API Key、人工批准和有效实际账单配置。
