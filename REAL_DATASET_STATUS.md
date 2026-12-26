# 真实来源数据状态

BUILD-117 将文档、问题、相关性和答案区间分别导入本机。实际计数、原始下载地址、对象修订和 SHA-256 见[导入清单](research/corpus/real-source-build117.json)。论文全文、数据原文、样本正文和向量索引保留本机。

|候选|来源及许可|本轮用途|
|---|---|---|
|CMRC 2018|作者仓库明确 CC BY-SA 4.0，简体中文维基百科，阅读理解问题和人工答案区间。[作者数据](https://ymcui.com/cmrc2018/)|接入 train/dev/trial。上下文段落保留完整数据记录。以作者答案起点逐字回读，无法对齐的答案区间留空。|
|MIRACL 中文|Apache-2.0 发行标记，文章文本仍适用维基百科许可。人工撰写检索题和人工相关性判断。[作者仓库](https://github.com/project-miracl/miracl)|接入 train/dev 查询和判断，语料先用中文第 0 分片。只计算实际存在的文档关联。|
|BEIR SciFact|BEIR 托管版本标记 CC BY-SA 4.0。英文论文摘要、科学主张及相关性 qrels。[BEIR 发行](https://huggingface.co/datasets/BeIR/scifact) · [作者项目](https://github.com/allenai/scifact)|接入摘要、主张与相关性。事实蕴涵及科学结论单独留空。|
|CNGEO|题目、提示词和源码按 MIT 发行。公布六领域 600 问，题源性质待核。[作者仓库](https://github.com/litonglab/CNGEO)|接入题库。作者的采集脚本需要外部接口，对应正文与标注待取得。|
|原始 GEO-bench|论文作者提供数据与代码，包含跨域查询和网页来源。第三方网页的单篇权利还需核对。[作者主页](https://generative-engines.com/GEO/)|登记基准与原始发行路径，未导入网页全文。|
|AutoGEO|作者发行 Researchy-GEO，模型和配套发行许可单独记录。第三方网页内容的再分发仍按原来源。[作者数据卡](https://huggingface.co/datasets/cx-cmu/Researchy-GEO)|登记研究与规则基线，未执行在线模型。|
|C-SEO Bench|Apache-2.0 发行标记，字段含英文查询、目标和竞争文档及排序结果。[作者数据卡](https://huggingface.co/datasets/parameterlab/c-seo-bench)|用于固定来源协议设计对照。第三方文档在本轮 GitHub 同步范围之外。|
|SAGEO Arena|作者提供 MIT 元数据，包括查询及搜索结果。网页语料需另行抓取并核对权利。[作者数据卡](https://huggingface.co/datasets/yonsei-dli/SAGEO-Arena) · [归档版本](https://zenodo.org/records/20423532)|登记全链路协议。未抓取第三方网页。|
|C-MTEB|多个中文检索子集具有独立来源与许可。T2Ranking 数据用作者入口核对。[C-MTEB](https://github.com/FlagOpen/FlagEmbedding/tree/master/FlagEmbedding/research/C_MTEB) · [T2Ranking](https://github.com/THUIR/T2Ranking)|保留候选。逐库许可通过后纳入下一版。|
|DuReader|Baidu 仓库列出真实搜索数据及各子版入口，源码许可与数据发布条款分开核查。[作者入口](https://github.com/baidu/DuReader)|当前未完成下载授权核对。|
|WebCPM|包含联网检索轨迹、模型辅助生成并经人工过滤的样本，另有知乎来源补充。[作者仓库](https://github.com/thunlp/webcpm)|样本来源分层，未计入真实用户查询或独立人审。|
|Natural Questions|作者确认问题来自匿名 Google 搜索，数据 CC BY-SA 3.0。本机测试的官方对象返回 HTTP 403。[作者下载页](https://ai.google.com/research/NaturalQuestions/download)|完整包保留候选。BUILD-122 使用独立的 NQ Open 公开发布，导入 3,610 个经过匿名化和聚合的实际英文搜索问题，附答案字符串。来源正文、相关性和查询时间在该发布中缺测。[作者发行](https://github.com/google-research-datasets/natural-questions/blob/master/nq_open/README.md) · [验证回执](research/results/nq-open-build122.json)|

数据快照时间与单篇发表时间分开。中文两库同属维基百科域名，本轮按文章族、精确和近重复组切分，同源全文的正式跨域与跨时间验证仍需带来源和时间字段的独立样本。真实来源文档分为维基上下文、检索段落与科学摘要。人工撰写的研究问题、公开题库与实际用户查询日志分别计数。

复现时从[冻结下载清单](research/corpus/real-source-build117.json)获取原始文件，按文件摘要核对，运行以下命令。

```powershell
python -m scripts.fetch_real117 <本机原始数据目录>
python -m scripts.import_real117 <本机原始数据目录> <新建本机输出目录>
```

独立复现 NQ Open 验证分割可运行 python -m scripts.import_nq_open122 <本机输出目录>。该分割用于英文闭卷答案对照，独立于 BUILD-117 检索库。BUILD-133 又接入真实中文搜索查询开发分割。

BUILD-133 接入 MTEB 托管 DuRetrieval dev。2,000 条百度真实搜索问题、100,001 条候选段落、9,839 条独立相关性判断保留本机。英文 NQ Open 用闭卷回答，中文 DuRetrieval 用段落检索。重新分发原始网页保留在研究范围之外。[来源与试验](research/duretrieval-build133.md)

当前统一的数据与任务登记见 [Dataset Registry 与 Benchmark Registry](research/corpus/dataset-benchmark-registry.json)。历史 BUILD-125 清单保持原版本。 [跨库核对](research/registry-leakage-build137.md)

BUILD-138 将 EPA 报告的 1,978 条公开车型记录纳入本机参数核验。筛查 122 组、15 个制造商代码，实验原稿按真实数据行派生。公开版本的完整文本和 CSV 不随私有 GitHub 发布。[来源与口径](research/epa-comparison-build138.md)
