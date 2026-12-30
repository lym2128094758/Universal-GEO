# GEO-CORE-RESEARCH-006 · 总设计师审查

**16 · 建议验收离线实现，继续冻结生产决策。** [第二轮核心验收](../geo001/02.md)已完成。资格复核撤出 15 份证据不足的分段稿，严格引用相对原稿没有净增。能够检测有效的结构变化，尚不能稳定预测真实收益。下轮优先判断证据是否完整、是否支撑主张，并补同族不同策略的合规观察。

|审查项|入口|关键判定|
|---|---|---|
|01、09、14、16|本页与[核心结果](../geo001/02.md)|历史复现，四臂与验收证据|
|02、03、11|[适用性、损失和误拒](eligibility.md)|映射错误与资格不足分开，未改生产门禁|
|04、05|[结构与检索](scoring.md)|有益分段反例可测，历史合格稿无完整可见净增|
|06、07、12|[收益预测与反馈](learning.md)|严格提升仅 10 个事件族，学习不足以调权|
|08|[组合搜索](combination.md)|219 条受控路径，没有双步超过最佳单步|
|10、15|[配对复测](paired.md) · [方法与可证伪条件](methods.md)|输入等价可核，真实来源贡献未知|
|13|[独立对抗审查](adversary.md)|五组问题有反例、修复、复验和剩余风险|

## 01 · 工程基线与独立审计

起点为干净的正式工程 b4a31e8，公开 [main 基线](https://github.com/lym2128094758/Universal-GEO/tree/80ebeaef0caf5e04d8cbc2f6df1e8ac4ceddedf9)是独立投影，指定审查材料一致。[设计师分支](https://github.com/lym2128094758/Universal-GEO/blob/003a395d58c745979fb4e36602af9b30463d90aa/docs/roadmap/GEO-001-Round2.md)只读。按[发布规范](../../../PUBLICATION_MANIFEST.md)单列文件。首轮原始证据保持冻结，授权仅覆盖开发面板和已有本地缓存。

[基线脚本](../../../scripts/geo006_audit.py)对齐 915 个候选，逐一验证版本、编译字段、正反重放与公开槽位。比对[旧选稿 960 格](../../results/geo001-round2/legacy_check.csv)均相符。旧工作台源文件一处摘要不同，已列入[异常](../../results/geo001-round2/baseline.json)，不能声称旧代码逐字复现。[旧账本](../evidence-edit001/ledger.csv)按 160 族、六路线、三个视图共 2,880 格。[引用复算](../../../scripts/geo001_recount.py)重算原稿、历史推荐、普通 GEO 预览的匹配为 38、39、39，严格为 31、27、32，实改为 0、67、6，可测分别为 157、158、157。未补写缺测。

[父策略与操作](eligibility.md)核对 18、62 项，42 项有受控执行和反向恢复证据。历史提案只有五类兼容路由，最终可评只剩结论前置 11 项及摘要 1 项。首轮[三父同池控制](../../results/geo001-round1/controls.csv)不能代替自然输入的竞争率。[对抗复验](adversary.md)同时检查共享夹具、标签泄漏和控制预算。

## 09 · 决策与观测分离

先锁[规则和输入](../../results/geo001-round2/protocol.json)，[影子选择器](../../../scripts/geo006_decide.py)只能看前两问。原稿以 0 分参选，分数相等保留原稿，正分改稿按低成本和稳定序号打破平手。分段单列研究机制。固定 GE-02、两篇竞争文、256 token 上下文、回答最多 320 token。四臂同候选，生成新增 token 为零。旧普通 GEO 的生成来自缓存，不作等成本生成器比较。先提交冻结检查点 5b467ef，再打开第三问。[逐问证据](../../results/geo001-round2/visible.json)共 550 个槽。联接以族、序号和族内正文身份为准。

- [提案](../../results/geo001-round2/loss_proposals.csv)覆盖 129/160 族，平均每族 1.719 份，正文去重后仍 275 份。最终阻断 263/275，预算涉 118/275，允许交集。仅 9/160 族有合格提案，1/160 族跨父。每族平均 0.075 份合格稿。四臂完整分解见[核心页](../geo001/02.md)。
- [独立复核](../../../scripts/geo006_recheck.py)只能从严，复核前后 [640 个选择](../../results/geo001-round2/rechecked.json)胜者未变。A、C 各选 R125 的 2 号，原稿率 99.375%。B、D 原稿率 100%。[终点联接](../../../scripts/geo006_outcomes.py)仅复用同正文或完整请求有证据的观察，不用未执行的提案填空。
- [逐族第三问](../../results/geo001-round2/outcomes.csv)为冻结四臂结果，复核后沿用相同胜者的结果，资格列请读[复核表](../../results/geo001-round2/rechecked.csv)。每臂 38 匹配、89 引文定位、31 严格命中，157 可测、3 缺测，严格总数界 31 至 34。与原稿 157 平，同稿缺测联动后净差界 0 至 0。与旧推荐 5 胜 1 负 151 平，双侧符号检验 p=0.21875。[配对统计](../../results/geo001-round2/outcomes.json)反映大量原稿回退，不能给策略记功。
- [完整问答对照](paired.md)按族严格命中和答案匹配均为 1 胜、1 负、7 平。新增 9 次本机推理，无重试，共 4,022 token，累计 37.14 秒，包含首次加载。21 个评估槽已全部覆盖，停止追加。没有付费。可审预览与实际交付分离，技术留用及交付 NOT_RUN。

## 14 · 测试和复算

[验收脚本](../../../scripts/geo006_acceptance.py)用类名与用例名比对两轮本地 JUnit 集合。上轮 2,375 加 64 减重叠 8，历史共 2,431 项。本轮主回归单列索引一致性用例，分批 2,430 加 1，双向差集空。新增 144 项。最终共 2,575 项通过，失败、错误、跳过与缺测均为 0。[匿名逐项](../../results/core-research006/test_cases.csv)只含批次、序号、层次、结论和毫秒。开发中 6 个重复字符计费夹具与 1 个短稿预算正例假设错误，已修正并保留边界负例，参见[资格审计](eligibility.md)。未删除旧测试。

复用 Python 3.12.14、NumPy 2.5.5、SciPy 1.16.3、scikit-learn 1.7.2、tokenizers 0.23.3、已缓存 BGE 与千问。单实例隔离 PostgreSQL 18 和 pgvector，迁移头 0026_studio。未对生产运行迁移。复用[首轮清理凭据](../../results/geo001-round1/redaction_acceptance.json)，先前测试两盘相对起点最大下降约 0.63、86.27 MiB。[本轮采样](../../results/core-research006/tests.json)覆盖 1,873 秒至专项复验后，共 371 点。工程盘和工作盘最低可用 18.10、23.93 GiB，相对起点最大下降 15.90、86.58 MiB。整机显存从 1,024 MiB 起，采样峰值 2,411 MiB。读数含其他进程，最长间隔 5.096 秒，可能遗漏瞬态峰值。未新建环境、复制工程或另打交接包。

在工程根用已有环境执行。以下均无需新增回答。前六条核查公开投影，后三条重建派生表，组合与部分测试需要已固定的本地 BGE 分词器。缺依赖时不替换模型或下载。最后一条在重建字节一致时通过。

```sh
python -m scripts.geo006_audit
python -m scripts.geo006_inventory
python -m scripts.geo006_decide
python -m scripts.geo006_recheck
python -m scripts.geo006_paired check
python -m scripts.geo006_retrieval
python -m scripts.geo006_outcomes
python -m scripts.geo006_predict
python -m scripts.geo006_feedback
python -m scripts.geo006_combination
python -m scripts.geo006_acceptance
python -m pytest -q tests/unit -k geo006
python scripts/geo_review.py stats
```

授权环境的源材料复验还需原始面板、旧缓存、首轮私有补丁和选择锁。基线与[学习特征](../../../scripts/geo006_features.py)按面板、缓存、补丁顺序传参。[分段复验](../../../scripts/geo006_recheck.py)传面板和补丁。[向量复验](../../../scripts/geo006_retrieval.py)另加冻结软件清单目录。配对只用[只读 replay 方式](paired.md)。公开读者能重算匿名决策、预测和差异，无法从公开表恢复私有正文、模型响应或独立核对真人真值。

## 16 · 待裁决

- IMPLEMENTED / TESTED 覆盖资格见证、评分、四臂回放、组合受控验证、预测与反馈投影。PARTIALLY_VERIFIED 仅指历史开发证据。安全判断和预测保持 RESEARCH_ONLY。
- 建议保留现有生产权重和事实门禁。请裁定能否组织两名独立评阅者与一名仲裁者，及是否允许后续采集有授权来源、明确主体和作用域的同族多稿对照。现有 30 份匿名材料未外发。
- 未经独立授权，来源缺失继续 BLOCKED，语义与因果结论 UNKNOWN，干预、独立留出、在线学习及生产策略变更 NOT_RUN。BT12 继续密封。
