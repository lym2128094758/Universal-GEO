# OptimizationPlan V1.0

依据 9B-1 契约 10 和 9B-3 第六章。路由响应的 `plan` 是 V1.0 结构，伴随归档使用 `wp11-frozen-slots-1`。归档哈希使用 UTF-8、排序键、紧凑 JSON 和 SHA-256。时间均为带时区的 PostgreSQL 时间。

| 字段 | 类型 | 绑定及校验 |
| --- | --- | --- |
| schema_version | 常量字符串 | 1.0 |
| plan_id | UUID | 每修订独立 ID |
| trace_id | UUID，必填 | 原决策审计键 |
| snapshot_id | UUID | WP08 诊断快照绑定原稿版本、解析版本和原始哈希 |
| action_mode | 13 值 ActionType | 从已落库的原决策继承 |
| max_edit_ratio | 有限数 [0,1] | 以整数基点结算，受 WP10 上限约束 |
| immutable_block_ids | 唯一块 ID 列表，必填 | 版本绑定冻结块，允许空列表 |
| authorized_fact_ids | 唯一 UUID 列表，必填 | 步骤白名单并集，允许空列表 |
| ordered_steps | 严格步骤列表 | 1 起的连续序号、冻结策略 ID、有效目标块与模板指令 |
| tenant_id | V1.0 兼容可选 UUID | 服务以伴随记录及 PostgreSQL RLS 确认归属，生成标准计划时省略 |

[闭合 JSON Schema](../configs/optimization_plan_v1.schema.json)。独立校验层依次检查 Schema、引用、顺序、授权和预算。新增伴随记录保存版本、哈希、平台、步骤操作及预算、策略和对象绑定、审批资格。正文及事实原文由既有版本库与 WP06 保留。档案记录相应引用和哈希。

## 位置与保护

WP08 使用源码顺序、文章 UUID、位置和块类型产生唯一 ID。归档保存父块、类型、半开 UTF-8 字节区间及 Unicode 码点区间、块 SHA-256 和原稿版本。CRLF 在码点和字节各占两位，中文与 Emoji 的 UTF-8 字节数可能超过一个。NFC 文本仅用于读取。重复内容不会被定位到同一块。

表、代码、引用、WP08 冻结块和命中资质、价格或免责声明的块受保护。冻结标题延伸至子树，包含冻结内容的上层对象按只读处理。未知坐标和 HTML 块无编辑槽。当前实现支持段落和已准确定位的标题，表格、单元格与复杂 DOM 保存定位信息供后续使用。不同块的编辑范围不得重叠。同一块串行，用前一步输出的块快照作为下步输入。插入使用独立边界标记，禁止触及冻结边界，具体补丁的结构和语义保真属于后续 WP。
