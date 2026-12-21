# Document IR 契约

`wp08-ir-1` 统一纯文本、Markdown 和 HTML。解析入口接收 UTF-8 原始字节、文章版本、租户和原始对象 URI。诊断 API 之前执行 WP05 对象哈希及版本血缘核验。

```mermaid
flowchart TD
    V["文章版本、租户、URI、格式、解析版本、原文 SHA-256"]
    V --> IR["Document IR · 有序块与解析警告"]
    IR --> B["Block · ID、父块、类型、序号、标题级别与路径"]
    B --> T["原文与规范化文本"]
    B --> P["字符区间、UTF-8 字节区间、边界可信状态与块 SHA-256"]
    B --> A["表格行列、表头、链接属性与冻结状态"]
```

```mermaid
flowchart LR
    A["P0 原始对象"] --> B["校验版本链和 SHA-256"]
    B --> C["严格 UTF-8 解码并建立字符到字节的映射"]
    C --> P["按已登记的原始格式解析"]
    P --> IR["生成有序 IR 并单独规范化文本"]
    IR --> M["冻结掩码与 AX 观测"]
    M --> F["特征抽取与诊断快照"]
```

标题、段落、列表和列表项、表格和行列、引用、代码、图片说明、FAQ 及参考信息使用统一块类型。明确标题保存层级和面包屑。表格保存单元格与行的父子关联、列序号或原始 HTML 表头属性。Markdown 保留代码围栏，HTML 保存链接属性。复杂跨行跨列表格暂不计算规整度。Markdown 自定义语法、内联链接和隐式 HTML 闭合不保证完整结构映射。

精确块区间按半开边界保存。`source_start/end` 是 Unicode 码点索引，`source_byte_start/end` 是 UTF-8 索引。`original_text` 和块 SHA-256 对应原始字节。NFC 和空白清理由 `normalized_text` 单独承载。规范化文本未建立可逆偏移。无法确定原文范围的单元格和 HTML 节点标为 `UNKNOWN`，其区间和块哈希为空。纯文本支持逐段诊断。PDF、OCR 和完整浏览器 DOM 解析待实现，存量 DOM/AX 快照可供观测可用性。
