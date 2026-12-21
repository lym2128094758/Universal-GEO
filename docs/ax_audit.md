# AX 体检

冻结 `F_AX_01` 在可信 HTTP 状态为 200、明确无需重度 JavaScript、明确允许 robots 访问时为 1。三项均已知且任一条件不满足时为 0。任一字段缺失时为 `UNKNOWN` 且值为空。纯文本和 Markdown 的网页访问指标为 `NOT_APPLICABLE`。

HTML IR 提供静态段落、标题层级和表格数量。内部 `AXObservation` 可接收可信 HTTP、robots、渲染文本、DOM 和 Accessibility Tree 载荷。渲染差别按文本比较报告，长度覆盖率按静态段落长度与渲染文本长度比计算并限制在 1 以内。Accessibility Tree 的存在单独报告。

诊断 API 从 WP05 读取哈希、记录时间和采集时间均经过检查的 DOM/AX 快照。WP05 快照契约目前没有可信 HTTP、robots、重度 JS 与渲染文本字段，所以本地 HTML 请求通常返回未知。已用固定观测验证公式和缺失分支。生产可信采集、实页验证与新快照元数据契约仍待完成。
