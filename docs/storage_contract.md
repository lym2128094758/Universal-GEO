# WP05 对象存储契约

## 接口与配置

ObjectStore 提供 put_bytes、get_bytes、head、exists 和 delete。put_bytes 与 head 返回 URI、字节数、SHA-256、内容类型、UTC 创建时间及对象版本标识。同键、同正文和同内容类型可重复提交。正文或内容类型不一致时拒绝覆盖。delete 是底层维护能力，文章 API 未开放删除。

- 本地默认使用 GEO_OBJECT_STORE=local。GEO_OBJECT_ROOT 指定根目录，默认 data/objects。对象路径按租户 UUID、文章族 UUID 和对象名分层。每个存储实例仅接收自身租户键。对象名拒绝路径分隔符与上级路径。应用运行账号应独占根目录写权限。
- 云端使用 `uv sync --locked --extra cos` 安装 SDK。GEO_OBJECT_STORE=s3 或 cos，GEO_S3_BUCKET 指定桶，GEO_S3_ENDPOINT 指定端点。COS 要求显式端点。凭证、区域和会话令牌由 SDK 配置链提供，存储实例和数据库均不接收请求提供的凭证。
- S3 写入使用 If-None-Match 条件。腾讯 COS 写入使用 x-cos-forbid-overwrite 并检查桶版本控制状态，要求从未启用版本控制的桶及读取该配置的权限。两种模式在冲突后重新读取并核验现有对象。本地 mock 覆盖条件写入及冲突响应。真实云端端点、签名、认证、权限与条件语义仍待环境验收。[AWS S3 条件写入](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html) · [腾讯 COS PUT Object](https://www-sg.tencentcloud.com/document/product/436/7749)

本地内容先写临时目录，刷新文件并重新计算哈希，再原子发布内容与元数据。数据库只在对象写入、回读和 P0 校验成功后提交版本和清单。存储失败会回滚数据库写入。若对象成功发布后数据库提交失败，可能残留未引用对象。后续须基于数据库清单保守对账，勿直接清理有引用对象。

## P0 与版本

P0 清单保留 tenant_id、source_article_id、article_version_id、root_family_id、version_num、input_format、content_type、content_sha256、raw_object_uri、raw_content_length、created_at、object_kind、object_name 和 object_version。读取时对照实际字节的 SHA-256、长度及对象元数据，出现不符时返回 ERR_GATE_BLOCKED。

文章原文保存为纯文本、Markdown 或 HTML 的原始 UTF-8 字节。数据库版本不可更新或删除。原文的 WP05 P0 版本号从 1 开始，与 WP04 的数据库和公开版本号相差 1。既有版本标识和父子关系保持可用。没有 P0 对象清单的旧版本仍可读取已保存的内联数据，完整性接口会明确拒绝将其判为 WP05 已验证。

追加版本自动创建 VERSION_PARENT 边。关系库校验父版本属于同租户、同文章，文章共同持有一个 root_family_id。每个子版本仅一条父边。完整性接口返回根到目标的版本 ID 顺序，并验证目标版本的实际对象。查询文章或版本时返回直接血缘。

## 快照接口

`POST /article-versions/{version_id}/snapshots` 接收 raw_html、captured_at、source_uri 及可选 dom_snapshot、ax_snapshot。请求使用租户凭据及 Idempotency-Key。四类字段和捕获时间随快照内容保存，响应提供 snapshot_sha256 与留存元数据。当前输入来自本地文件或字符串，浏览器采集、DOM/AX 自动生成及正式 COS 调用留待环境接入。
