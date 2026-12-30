# 双专项首轮 · 复算与证据

[设计师验收页](../../review/geo001/01.md) · [策略任务书](../../../docs/roadmap/GEO-STRATEGY-001.md) · [引用任务书](../../../docs/roadmap/GEO-CITATION-001.md)

## 公开复算

在仓库根目录使用已有 Python 环境及项目测试依赖。公开路径离线运行，不需要数据库、原文、模型或密钥。

```sh
python -m scripts.geo001_recount
python -m scripts.run_geo001_round1
python -m pytest -q tests/unit/test_geo001_unified_competition.py tests/unit/test_geo001_citation_attribution.py tests/unit/test_public_redaction.py
python scripts/geo_review.py stats
```

首条命令验证全部 2,880 个绑定，返回 960 个旧预览格。第二条从匿名逐格证据和候选回执再算选择、配对、缺测及分箱，调用现有执行器夹具，重建覆盖表、控制例和契约。公开数据可以复核排序、门禁状态与汇总。要从头生成历史文本候选或重新定位引文，需要授权原文与缓存。旧 MVP 的 2,552 条分数另行验算。

- [候选协议](unified_candidate_v1.schema.json)、[选择器](../../../src/geo/application/unified_competition.py)、[工作台](../../../scripts/review001_desk.py)。运行 `python -m scripts.review001_desk`，点击「只读影子对照」。独立纯文本窗口按句提出待核声明，显示候选原文、字节位置及改动。未确认的语义关系留给评阅者。正式工作台的权限和默认路由不变。
- [父策略](strategy_coverage.csv)、[原子操作](operation_coverage.csv)、[竞争控制](controls.csv)。用注册表和 BUILD-145 历史矩阵核对路由。每项从 `tests.unit.test_build_strategy.example` 构造受控输入，调用 `geo.build_strategy.engine.execute → _plan` 和 `rollback`。历史存储回执、专项触达、MVP 计划、执行器实改与本轮影子计数各自独立。受限响应由夹具给出。版本漂移对全部操作拒绝，42 条改稿路径另验冻结段。注册定义与实际接线分栏。
- [候选全集](pool.csv)、[选择](families.csv)、[逐族差异](differences.csv)、[校准数据](calibration.csv)。四个对照保留独立槽位，原稿与 NO_OP 是恒等操作，E06 和缓存 GEO 仅比较。策略字段中 0018 兼作对照槽的保留值，由 method 区分。普通对照的历史生成成本单列。操作编号表示工作台兼容映射，不代表历史正文经过注册执行器改写。FOCUS 映射 OP_11C，缺少 0009 前置时硬阻断。6 个未接入纯文本生成的父策略保留 NOT_RUN，涉及计量、年份、实体、授权补充、技术工单和冲突人工裁决。没有把受控输入注入历史面板。
- 评分只用可见问题。比较去空白前 96 字与每问的相邻双字集合交集大小，任何一问下降则得分为负改幅，否则按总增量乘 100 减去增删字符数。默认上限为 120 字、6 段、零新增模型 token，同时套用父策略改幅上限。全文候选彼此互斥，至多选一，先比得分，再比改幅和稳定编号。无正分则保留原稿。回执中 ordinal 为族内候选标识的字典序，rank 从 1 开始，ranges 为段号和 UTF-8 半开字节区间。分数或缓存费用留空表示不可评分或未取得成本。仅保存本机可逆补丁。公开表移除正文和原始标识。
- [历史账本](../../review/evidence-edit001/ledger.csv)、[绑定位](quote_bits.csv)、[逐题六路线](citation_endpoint_recompute.csv)、[各路线汇总](citation_endpoint_recompute.json)、[配对检验](competition_shadow.json)、[12 例失配](pick_failures.csv)。逐题表每族只取冻结第三问。空绑定位表示未观测，逐题缺测记 UNKNOWN，汇总未知值为 null。marker 为来源栏非空，resolved 为资料编号有效，located 另需非空回答及逐字引文。reference_in_quote 表示引文含与答案规范化匹配的参考异形。历史严格命中需要答案匹配、逐字定位、目标来源及参考异形同时成立。旧 correct 记入 answer_match，旧 strict 记入 strict_citation_success，完整事实联合终点单列 semantic_strict。字面支持、旧 unsupported 和来源诊断只作代理。没有原子金标时，语义答案正确、完整、蕴含和无支持声明率均未知。
- [证据链](citation_evidence_chain_v1.schema.json)、[盲票](blind_vote_v1.schema.json)、[离线复核](../../../scripts/geo001_ballot.py)、[控制错误类型](endpoint_controls.csv)。结构化夹具采用主体、谓词、对象或数量、单位、条件和时间六字段。锁定问题、正文、模型与规则版本，校验原文字节范围、摘要、输出引用范围和三方关系。按题与按声明分栏，遗漏另计。错误答案引用正确参考片段时，不能把该片段视为支持错误声明。跨句、开放语义和平台呈现需人工复核。
- 使用 `python -m scripts.geo001_ballot CHAIN QUESTION SOURCES ANON` 输出匿名表，三个文件依次为证据链、独立冻结的问题记录、来源编号到正文的 JSON 对象。A、B 各自逐声明独立填写，不见路线、模型和对方结果。汇合为 JSON 数组后加 `--votes VOTES` 校验，只有分歧可交 C 裁决。错版、重复席位、人员重用、缺项、越权来源拒收。工具验证记录一致性，真人身份和独立性仍须外部治理。
- [安全审计](safety_audit.csv)对旧硬阻断按原标签分流。verifier_false_block 表示疑似误拒，human_dispute 表示待裁决，unsafe_candidate 表示原危险标签。均未获得真人裁定。全量旧记录见[冻结安全表](../../review/evidence-edit001/safety.csv)。
- [存储核验](redaction_acceptance.json)、[测试汇总](test_log.json)、[逐项日志](test_cases.csv)。每轮按 JUnit 顺序列出层级、状态及耗时毫秒，不外发参数、主机名、日志正文。首轮、过渡运行和最终复验逐项比对上一轮类名和用例名。磁盘为整卷采样，最大下降相对本次复验起点，包含并发系统读写，采样间瞬时峰值未知。

## 授权本机复验

只读指定的上一轮普通面板和模型缓存。PRIVATE_INDEX 和 PRIVATE_RECEIPTS 必须指向库外受限位置。决策只取得公开输入版本的正文、两问及普通对照正文、状态和已用 token。选择完成后才比对历史路线。独立复算另读冻结第三问、参考答案、两篇竞争资料，重建 GE-02 上下文及请求指纹，核对 527 份唯一回答、模型版本、停止原因和解析结果。受限索引按族、路线、视图保存正文、问题、回答、引文和片段绑定，位置为所指资料内的字节范围。原始评测入口见 [bt5_hidden](../../../scripts/bt5_hidden.py)、[旧试验](../../../scripts/review001_trial.py)和[历史验证器](../../../scripts/review001_verify.py)。

```sh
python -m scripts.geo001_shadow PANEL CACHE PRIVATE_RECEIPTS
python -m scripts.geo001_recount PANEL CACHE PRIVATE_INDEX
python -m scripts.run_geo001_round1
python -m pytest -q tests/integration/test_geo001_readonly.py
```

最后一项仅在隔离测试数据库配置好后运行。存储检查用 `python scripts/geo001_storage.py GOVERNANCE ARCHIVE` 读取旧清理账和保留包。脱敏导出用 `python -m scripts.geo001_acceptance LOG_DIR PRIOR_XML`，要求本机完整的首轮、过渡运行、最终复验和专项 XML、采样与存储核验记录。
