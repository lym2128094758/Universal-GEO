# 中文相关性影子实验

`scripts/run_geo_sem_001.py` 只接受现有本地 ONNX 和 tokenizer。以显式版本、1024 维和 L2 归一化定义向量空间，代码拒绝 Mock embedding。A 层评主题检索，B 层评有答案的段落，外部资料需求在 A 层可以是主题相关，在 B 层可以没有正确段落。R0 为正式二元词面函数，R1 使用 WP06 BM25，R2 使用真实 BGE-M3，R3 使用双路 RRF，R4 使用词面以外的语义侧面和显式查询线索。R5 只有找到合适本地交叉编码器后才有效。阈值从预先锁定的开发集产生。影子回放保留现有模板、冻结、预算和求解器，由集成测试临时注入另一套目标排序。

## C–F 后续证据契约

| 层 | 目前可复用 | 所需证据 | 未实现 |
| --- | --- | --- | --- |
| C 查询与事实 | WP06 已审批事实及知识主题，WP08 原文证据跨度 | 原文声明 ID，字节范围，授权绑定，答复支持等级 | 逐声明检索评测及独立支持判定 |
| D 查询与问题 | WP08 诊断快照、20 特征及 UNKNOWN | 诊断 ID、特征版本、问题 ID、原文跨度、问题与查询独立判定 | 人审问题金标及绑定判断 |
| E 查询与策略 | WP09 策略 ID/版本、DSL，WP10 回放 | 查询 ID、快照 ID、策略版本、召回阶段、拒绝原因、候选证据 | 无偏策略相关性金标或因果归因 |
| F 查询与编辑位置 | WP11 计划、WP12 编辑槽、WP13 核验 | 计划/槽 ID、原文字节范围和哈希、操作、预检结果 | 编辑位置人工正确性及执行效果评测 |

后续层必须有 `case_id`、`query_id`、`layer`、`candidate_id`、`candidate_version`、`source_sha256`、`support_status`、`annotation_source`、`evidence_refs`、`uncertainty`。支持状态保留 SUPPORTED、PARTIAL_SUPPORT、EXTERNAL_FACT_REQUIRED、IRRELEVANT、KEYWORD_DISTRACTOR、UNKNOWN。主题及实体相关标记单列。允许多个授权证据跨度或明确缺失；相关性无权给事实或编辑授权。C–F 本轮没有标定测试。

## 本地复现

从仓库根目录、锁定的 Python 环境运行下列命令，MODEL 和 TOKENIZER 只指向已有本地文件。可选的历史基线只读，业务文章需另取本地已授权原件。

```powershell
.\.venv\Scripts\python.exe scripts/run_geo_sem_001.py --model $MODEL --tokenizer $TOKENIZER --version $MODEL_REVISION --output $OUTPUT --history $HISTORY_JSONL
```

回放时在既有隔离 PostgreSQL 上设置 GEO_TEST_ADMIN_DATABASE_URL，设置 GEO_SEM_SHADOW_OUTPUT 指向实验输出，再运行 `pytest tests/integration/test_geo_sem_shadow.py -q`。真实文章可选设置 GEO_SEM_CASE_SOURCE，报告仅保存块号、哈希、分数和门禁。示例 E3 的真实 BM25、BGE-M3、RRF 与 MOCK 回答独立保存。
