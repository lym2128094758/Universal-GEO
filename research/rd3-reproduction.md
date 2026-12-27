# 第三轮研究复现与证据边界

本机分支的第三轮始于 d0014a9。正式稿、知识库授权和权重均未修改。公开镜像仅包含白名单文件，前端脚本和受限审查材料需要完整本机包。BUILD-398 在独立解包目录通过 1,473 项回归，另行运行的 Chromium 用例为 9 项。BUILD-399 增加了两项测试，最后一次交接验收以本机 26 和 28 号文件为准。

## 在既有项目环境验证

使用 Python 3.12 和已锁定依赖。将项目根及 src 放入 PYTHONPATH。指定专用 PostgreSQL 测试库管理员连接，测试自行创建并释放临时数据库。不要指向生产库。

```text
uv lock --check --offline
python -m ruff check .
python -m pytest -q --tb=short
python -m pytest -q tests/integration/studio_evidence_rd3_browser.py
```

浏览器用例另需本机 Chromium、Node、Playwright、GEO_BROWSER_NODE、GEO_CHROMIUM、GEO_BROWSER_EVIDENCE 和 NODE_PATH。使用本机提供的测试环境。不得提交原始输入、模型回执、数据库或认证信息。

## 实验依赖

ROOT 表示本机数据工作区，以下路径位于 scripts 下。历史输入仅作回归，193 篇退出为 69 无动作、20 阻断、100 同分、4 缺测。冻结数据按页 ID 和近重复筛查后得到 180 个新族，345 个依正文模板构造的问题。首次问题有短语提示，站点与行业混杂。没有独立盲测。

1. rd3_audit301.py 回读旧批次。rd3_sources317.py 从获准页面构建本地语料。没有对应本机快照不可逐样本重建。
2. 核对 protocols/RD3-P1 至 P5 的输入、指标、模型及分组指纹，保留旧目录只读。rd3_diagnose327.py ROOT、rd3_model337.py ROOT NLI_DIR SECOND_GGUF 分别执行规则选择和本机生成。模型调用必须串行。本机服务禁用云端。
3. rd3_safety351.py ROOT NLI_DIR 执行 520 对模板。rd3_measure361.py ROOT、rd3_ablation361.py ROOT 评估可见性。rd3_answers371.py ROOT NLI_DIR SECOND_GGUF 执行生成问答。autonomous_retrieval191.py 读取独立准备的成对输入，使用临时 pgvector。
4. rd3_planner383.py ROOT、rd3_shadow390.py ROOT、rd3_review395.py ROOT、rd3_selector399.py ROOT、rd3_cues399.py ROOT 依次运行回放。输出路径按 BUILD 分离。缓存签名包含脚本，历史提交与当前版本不同须用对应提交或单独工作区。禁止覆盖旧记录。

## 关键结论

- 单文首问 BM25 自然段预算 256，A6 目标句 140→165，原段 118→38。改成保留整段为 158 和 132。第二问原稿 122/165，短答 117，整段 90。原段不是所有条件的金标。
- 12 族 × 两生成器，重检索时 8B 的正确来源逐字引句从 3 到 8，答文也使用整句从 2 到 2。1.5B 分别从 0 到 1、0 到 0。没有校准同义改写。无法据此声称回答正确率提高。
- 首轮 258 份隔离稿，133 份通过 WP13 且答句可回指。10 份提取了同提示的其他句子。安全核验、相关性与收益必须分别测量。没有独立授权的自动留用稿。
- 520 对合成关系中 NLI 对 247 份危险稿给出双向蕴含。顺序风险检查把 26 份危险通过及 26 份安全通过转复核。依赖关系仍需外部标注。
- 同一单步候选集合中，贪心和记忆化规划各 158，固定短答 165，事后上界 167。两种编辑同时适用也不能在同一跨度叠加。跨问题保护在开发集仅选择 1 个整段版本，无法证明泛化。

相关材料见 [开源研究核查](rd3-literature309.md) 和 [前一轮边界](rd2-reproduction.md)。下一项优先开展独立问题、跨段条件与双盲裁决。禁止以调低门禁、补写金标或替换分母提升计数。
