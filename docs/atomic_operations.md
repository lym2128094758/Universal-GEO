# WP09 原子操作目录

操作定义取自第五章与附录 D。两个来源各 62 个唯一 ID，配置集合与数据库集合在实库测试中对照。A、B、C 各 18 项，D 为 6 项，E 为 2 项。操作版本均为 1.0.0。

全部条目有输入、前置、风险、预期输出、验证、保护约束和出处。当前 62 项登记并通过定义校验，仅 OP_18A 有字节恒等实现。其余执行请求返回 ERR_OPERATION_UNAVAILABLE。研究参数及验证描述仅用于后续实现和实验。

| 操作 ID | 父策略 | 名称 | 类型 | 目标范围 | 实现 | 自带验证目标 |
| --- | --- | --- | --- | --- | --- | --- |
| OP_01A | STR_CORE_0001 | 首段核心结论提炼前置 | STRUCTURE_CHANGE | lead_paragraph | DEFINITION_ONLY | `F_ART_08 == 1` 且无新增数值 |
| OP_01B | STR_CORE_0001 | 首段冗余寒暄后移 | STRUCTURE_CHANGE | lead_paragraph | DEFINITION_ONLY | `shrink_ratio <= 0.15` |
| OP_01C | STR_CORE_0001 | 主问题-结论主语对齐 | BODY_EDIT | lead_paragraph | DEFINITION_ONLY | 首句含主实体词 |
| OP_02A | STR_CORE_0002 | 正文核心事实要点抽取 | STRUCTURE_CHANGE | 全文只读 | DEFINITION_ONLY | 要点 100% 溯源正文块 |
| OP_02B | STR_CORE_0002 | 文首结构化摘要块插入 | STRUCTURE_CHANGE | lead_paragraph | DEFINITION_ONLY | `F_STR_C03 >= 0.70` |
| OP_02C | STR_CORE_0002 | 空泛摘要重写与限长 | STRUCTURE_CHANGE | lead_paragraph | DEFINITION_ONLY | 摘要字数 `<= 200` |
| OP_02D | STR_CORE_0002 | 摘要适用范围口径附注 | FACT_SUPPLEMENT | lead_paragraph | DEFINITION_ONLY | 含范围与年份标注 |
| OP_03A | STR_CORE_0003 | 薄弱 Fan-Out 子问筛选 | QUALITY_CHECK | 诊断层 | DEFINITION_ONLY | 每子问绑 ≥1 `fact_id` |
| OP_03B | STR_CORE_0003 | 事实绑定型单问单答追加 | STRUCTURE_CHANGE | tail_section | DEFINITION_ONLY | 闭卷事实冲突 = 0 |
| OP_03C | STR_CORE_0003 | 空壳营销 FAQ 事实化改写 | FACT_SUPPLEMENT | faq_item | DEFINITION_ONLY | `F_RSK_C01` 不升 |
| OP_04A | STR_CORE_0004 | 散落参数抽取转 GFM 表格 | STRUCTURE_CHANGE | table_insert | DEFINITION_ONLY | IR 解析出 `table_payload` |
| OP_04B | STR_CORE_0004 | 表格列头单位规范化 | STRUCTURE_CHANGE | table | DEFINITION_ONLY | `column_units` 非空率 ≥80% |
| OP_04C | STR_CORE_0004 | 表注绑定工况与出处 | FACT_SUPPLEMENT | table | DEFINITION_ONLY | `table.footnotes` 非空 |
| OP_04D | STR_CORE_0004 | 畸形合并表格展平清洗 | STRUCTURE_CHANGE | table | DEFINITION_ONLY | 逐格数值 0 误差（`E04=0`） |
| OP_05A | STR_CORE_0005 | 核心概念标准定义句插入 | STRUCTURE_CHANGE | lead_paragraph | DEFINITION_ONLY | `F_EXT_C01 == 1` |
| OP_05B | STR_CORE_0005 | 模糊比喻介绍改客观定义 | BODY_EDIT | paragraph | DEFINITION_ONLY | 闭卷 0 冲突、0 夸张词 |
| OP_05C | STR_CORE_0005 | 首次缩写与中文全称定义绑定 | FACT_SUPPLEMENT | paragraph | DEFINITION_ONLY | `F_SEM_C03` 上升 |
| OP_06A | STR_CORE_0006 | 孤立数值补齐标准计量单位 | FACT_SUPPLEMENT | target_paragraphs | DEFINITION_ONLY | `E04 = 0` |
| OP_06B | STR_CORE_0006 | 远端工况/样本量前移同句 | FACT_SUPPLEMENT | target_paragraphs | DEFINITION_ONLY | `F_EXT_C04` 上升、`F_ART_09` 降 |
| OP_06C | STR_CORE_0006 | 相对百分比与绝对百分点显式区分 | FACT_SUPPLEMENT | target_paragraphs | DEFINITION_ONLY | 无百分比口径混淆 |
| OP_07A | STR_CORE_0007 | 表格标题与列头内联年份 | FACT_SUPPLEMENT | table | DEFINITION_ONLY | `F_ART_13 >= 0.85` |
| OP_07B | STR_CORE_0007 | 时效段首补“截至 YYYY-MM”口径 | FACT_SUPPLEMENT | paragraph | DEFINITION_ONLY | 匹配 `valid_period` |
| OP_07C | STR_CORE_0007 | 相对时间词替换为绝对年份 | FACT_SUPPLEMENT | table_and_lead | DEFINITION_ONLY | 关键块相对时间词清零 |
| OP_08A | STR_CORE_0008 | 文末参考出处内联至主张段 | FACT_VERIFICATION | target_paragraphs | DEFINITION_ONLY | `F_ART_09` 下降 |
| OP_08B | STR_CORE_0008 | 出处三要素（机构+名/号+年）补全 | FACT_SUPPLEMENT | target_paragraphs | DEFINITION_ONLY | `F_FCT_C04` 上升 |
| OP_08C | STR_CORE_0008 | 错配引用剥离修正 | FACT_SUPPLEMENT | target_paragraphs | DEFINITION_ONLY | `E03 = 0` |
| OP_09A | STR_CORE_0009 | 品牌/产品标准全称补全 | BODY_EDIT | metadata_and_headings | DEFINITION_ONLY | `F_ART_03 >= 0.85` |
| OP_09B | STR_CORE_0009 | 首次缩写与全称显式绑定 | BODY_EDIT | metadata_and_headings | DEFINITION_ONLY | `F_SEM_C03` 上升 |
| OP_09C | STR_CORE_0009 | 标题与首段核心查询词自然对齐 | BODY_EDIT | metadata_and_headings | DEFINITION_ONLY | BM25 分 ≥ 原稿 |
| OP_09D | STR_CORE_0009 | 主体与核心属性显式关联 | QUALITY_CHECK | lead_paragraph | DEFINITION_ONLY | 首屏语义实体完整 |
| OP_09E | STR_CORE_0009 | 关键词堆砌检测与抑制 | BODY_EDIT | global_lexical | DEFINITION_ONLY | 全篇单核心词密度 ≤3.5% |
| OP_10A | STR_CORE_0010 | 段首裸代词实体回填 | BODY_EDIT | target_paragraphs | DEFINITION_ONLY | `F_ART_15 >= 0.90` |
| OP_10B | STR_CORE_0010 | 隐式零主语句主语补全 | BODY_EDIT | target_paragraphs | DEFINITION_ONLY | 事实归属 0 歧义 |
| OP_10C | STR_CORE_0010 | 跨段回指词独立语义化 | STRUCTURE_CHANGE | target_paragraphs | DEFINITION_ONLY | `F_EXT_C02` 下降 |
| OP_11A | STR_CORE_0011 | 跳级与伪加粗标题规范化 | STRUCTURE_CHANGE | headings_only | DEFINITION_ONLY | 标题树无跳级 |
| OP_11B | STR_CORE_0011 | 泛化小标题改为问题维度标题 | STRUCTURE_CHANGE | headings_only | DEFINITION_ONLY | `F_ART_10 >= 0.85` |
| OP_11C | STR_CORE_0011 | 超长无标题正文切分补小节 | STRUCTURE_CHANGE | headings_only | DEFINITION_ONLY | 最大无标题段长 ≤800 字 |
| OP_12A | STR_CORE_0012 | Fan-Out 最差 20% 子问缺口定位 | QUALITY_CHECK | 诊断层 | DEFINITION_ONLY | 匹配 `subquery_fact` |
| OP_12B | STR_CORE_0012 | 子问授权事实白名单装配 | STRUCTURE_CHANGE | 知识层 | DEFINITION_ONLY | 缺事实即熔断 |
| OP_12C | STR_CORE_0012 | 独立 H2/H3 子问解答小节插入 | FACT_SUPPLEMENT | section_insert | DEFINITION_ONLY | `F_QRY_02` 提升 ≥0.10 |
| OP_13A | STR_CORE_0013 | 未引 A/B 级独家事实差集召回 | FACT_VERIFICATION | 知识层 | DEFINITION_ONLY | `authorized_fact_ids` 非空 |
| OP_13B | STR_CORE_0013 | 授权量化统计数据受控注入 | FACT_SUPPLEMENT | target_paragraphs | DEFINITION_ONLY | `cited_fact_ids` 100% 合法 |
| OP_13C | STR_CORE_0013 | 官方资质/实证案例受控注入 | FACT_SUPPLEMENT | target_paragraphs | DEFINITION_ONLY | 闭卷 0 冲突 |
| OP_13D | STR_CORE_0013 | 注入后跨段定性表述级联扫描 | FACT_VERIFICATION | 全文核验 | DEFINITION_ONLY | `cascade_conflict_count == 0` |
| OP_14A | STR_CORE_0014 | 不适用工况/人群独立声明插入 | STRUCTURE_CHANGE | section_insert | DEFINITION_ONLY | 位置在参数之后、`E01=0` |
| OP_14B | STR_CORE_0014 | 性能退化边界与前置约束补充 | FACT_SUPPLEMENT | section_insert | DEFINITION_ONLY | 绑定 `boundary_spec` |
| OP_14C | STR_CORE_0014 | 客观替代方案指引 | FACT_SUPPLEMENT | section_insert | DEFINITION_ONLY | 零恶意贬损竞品 |
| OP_15A | STR_CORE_0015 | 口语词旁注补充正式标准术语 | BODY_EDIT | global_lexical | DEFINITION_ONLY | BM25 分 ≥ 原稿 |
| OP_15B | STR_CORE_0015 | 英文缩写首次补全中文全称 | BODY_EDIT | global_lexical | DEFINITION_ONLY | 缩写解析率 100% |
| OP_15C | STR_CORE_0015 | 全文同义异名混乱统一 | BODY_EDIT | global_lexical | DEFINITION_ONLY | `F_SEM_C03 >= 0.90` |
| OP_15D | STR_CORE_0015 | 明显错误专业术语修正 | BODY_EDIT | global_lexical | DEFINITION_ONLY | 商标词零变动 |
| OP_15E | STR_CORE_0015 | 术语上位/下位实体关系补充 | BODY_EDIT | paragraph | DEFINITION_ONLY | 行业大类词覆盖 |
| OP_16A | STR_CORE_0016 | HTTP 状态与重定向修复工单 | TECHNICAL_RECOMMENDATION | technical_metadata | DEFINITION_ONLY | 正文 `edit_ratio == 0.0` |
| OP_16B | STR_CORE_0016 | `robots.txt`/WAF 合规放行配置单 | TECHNICAL_RECOMMENDATION | technical_metadata | DEFINITION_ONLY | 严禁暴露私有路径 |
| OP_16C | STR_CORE_0016 | SPA/CSR 静态预渲染整改单 | TECHNICAL_RECOMMENDATION | technical_metadata | DEFINITION_ONLY | 复测 `F_AX_C02 <= 0.15` |
| OP_16D | STR_CORE_0016 | 语义化 HTML 标签补齐清单 | TECHNICAL_RECOMMENDATION | technical_metadata | DEFINITION_ONLY | `F_AX_C01` 提升 |
| OP_17A | STR_CORE_0017 | 过期 `SUPERSEDED` 数值定向替换 | FACT_SUPPLEMENT | target_paragraphs | DEFINITION_ONLY | `F_FCT_C03 == 0` |
| OP_17B | STR_CORE_0017 | 跨段隐式定性表述级联同步 | FACT_SUPPLEMENT | 全文非冻结块 | DEFINITION_ONLY | `cascade_conflict_count == 0` |
| OP_17C | STR_CORE_0017 | 多源矛盾 `DISPUTED` 阻断转人工 | RISK_PROTECTION | 决策门控 | DEFINITION_ONLY | 严禁自动选边 |
| OP_18A | STR_CORE_0018 | 零字节修改放行与健康报告 | NO_CHANGE | none | BYTE_IDENTITY | `actual_edit_ratio == 0.0` |
| OP_18B | STR_CORE_0018 | 高流量高引用稳态保护锁 | RISK_PROTECTION | none | DEFINITION_ONLY | 零 LLM 调用 |
| OP_18C | STR_CORE_0018 | 净效用 ≤ 0 理性经济退避 | RISK_PROTECTION | none | DEFINITION_ONLY | 记录全部未选原因 |

[完整机器可读配置](../configs/operations/operations_v1.json)
