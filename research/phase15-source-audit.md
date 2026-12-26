# 第十五阶段 · 来源与作者实现复核

在本机项目、历史归档、研究输出及桌面常用目录中按阶段名称查找。已找到第九至十三阶段和历史工程证据，未找到能够用于逐页核对的第十五阶段 Gemini 原文与统计原型。本次对照任务说明和官方来源，已复核现有统计实现，复算见 BUILD-124。

|项目|代码与版本|作者发行范围及许可|运行边界|
|---|---|---|---|
|GEO|Aggarwal 等，作者项目链接的 GEO-optim/GEO，c9e985f，源码 Apache-2.0|官方 8,000/1,000/1,000 问。数据卡元数据写 CC BY-SA 4.0，正文写 CC BY-NC-SA 4.0，网页另有原权利。留存索引及来源分歧。|上游生成与评估需模型；未运行整批。[论文](https://arxiv.org/abs/2311.09735) · [源码](https://github.com/GEO-optim/GEO) · [数据](https://huggingface.co/datasets/GEO-Optim/geo-bench)|
|CNGEO|Tong Li 等自述论文录用，litonglab/CNGEO，afa5604；正式论文地址待核|MIT 发布 600 问、六域各 100。官方未给 train/test 划分。已引入题目，原站内容取得另列。|七个作者函数在隔离合成夹具执行。论文配置的本轮四平台生成未调用。[作者源码与引用](https://github.com/litonglab/CNGEO)|
|C-SEO Bench|Puerto 等，parameterlab/c-seo-bench，352eba1，源码 MIT|公开发行 16,360 行，六个任务域拆分，不等于独立 16,360 问。Apache-2.0 数据卡标记，内部论文、网页、商品文本需核原权利。|以固定来源设计作对照；作者生成评估依赖对应模型，未复现论文数值。[论文](https://papers.neurips.cc/paper_files/paper/2025/file/27aa3aeff0f8460a7b43d30fa6c5c032-Paper-Datasets_and_Benchmarks_Track.pdf) · [源码](https://github.com/parameterlab/c-seo-bench) · [数据](https://huggingface.co/datasets/parameterlab/c-seo-bench)|
|AutoGEO|Yujiang Wu 等，cxcscmu/AutoGEO，e5f7a46|主体源码 MIT + NO CLAUDE，附属代码另有许可。Researchy-GEO 主配置 train 9,998、test 1,000；多个任务配置加总 46,968 行，可能复用内容。数据卡 MIT，网页再分发按来源。|当前无对应的完整冻结权重、平台评估和训练条件。现有本机 A/B 生成留本项目复算。[论文](https://arxiv.org/abs/2510.11438) · [源码](https://github.com/cxcscmu/AutoGEO) · [数据](https://huggingface.co/datasets/cx-cmu/Researchy-GEO)|
|E-GEO|Puneet S. Bagga 等作者链接 psbagga17/E-GEO，3dd285c|当前数据卡记述 13,746 条主查询，论文当前版本写 13,747。官方数据服务的包装为 15,233 行，train/validation/test 为 1,900/10,669/2,664。保留两个版本口径。代码与作者标注 CC BY 4.0，衍生问题和商品字段分别受 Reddit、Amazon 上游条款约束。|只用于证据对照设计。数据来源含改写问题，本轮未把它当作匿名搜索日志，也未运行五模型评审。[论文](https://arxiv.org/abs/2511.20867) · [源码](https://github.com/psbagga17/E-GEO) · [数据](https://huggingface.co/datasets/psbagga17/E-GEO)|
|SAGEO Arena|Sunghwan Kim 等，作者数据卡直连 happysnail06/SAGEO_Arena，e88e2be|九个来源域 2,700 问、261,874 条搜索结果。作者发布 MIT 元数据及 URL，网页全文未分享。代码根目录未取得明确许可。|未取得同一网页快照、对应重排器及授权生成，保留可比较的阶段定义。[论文](https://arxiv.org/abs/2602.12187) · [源码](https://github.com/happysnail06/SAGEO_Arena) · [数据](https://huggingface.co/datasets/yonsei-dli/SAGEO-Arena)|
|MAGEO|Beining Wu 等，Wu-beining/MAGEO，71c0a54|官方论文和研究代码已对齐。论文记载 MSME-GEO-Bench，独立数据发布与再分发许可尚待确认。|参考双分支设计。未运行上游模型、外部搜索与策略学习。[论文](https://aclanthology.org/2026.findings-acl.2149/) · [源码](https://github.com/Wu-beining/MAGEO)|
|AgentGEO|Ch1nyzzz/AgentGEO，df1d816|项目仓库标 MIT。作者归属按项目页记录，未取得可确认的同名论文及官方数据划分。另有不同论文 AgenticGEO。|连线依赖搜索与外部模型，未运行。[项目](https://github.com/Ch1nyzzz/AgentGEO) · [独立的 AgenticGEO 论文](https://arxiv.org/abs/2603.20213)|
|DuReader|He 等，baidu/DuReader，c625076|2.0 论文为约 20 万问、42 万答、100 万文档。代码 Apache-2.0；百度搜索与知道页面的再分发单列。|保留实际中文问题来源候选；待确认当前下载及数据许可。本轮已接入的真实检索使用 MIRACL 等。[论文](https://aclanthology.org/W18-2605/) · [源码与数据入口](https://github.com/baidu/DuReader)|
|WebCPM|Qin 等，thunlp/WebCPM，d80f1f4|官方论文 5,500 问答、14,315 证据、121,330 搜索动作。公布 train/dev/test 切分脚本，另有约 900 知乎增补及 11 万模型生成、人工筛选的辅助记录。源码 Apache-2.0，网页来源权利未统一核实。|可作长回答证据参考，旧联网模型链和许可未满足，未导入网页。[论文](https://aclanthology.org/2023.acl-long.499/) · [源码与数据入口](https://github.com/thunlp/WebCPM)|
|CHEF|Hu 等，THU-BPM/CHEF，8909b30|约 10,000 实际事实主张，提供 train/dev/test 和外部下载镜像。未见足以确认代码或数据再分发的明确许可。|作为事实核验候选登记；不把主张标签当作 GEO 收益。[论文](https://aclanthology.org/2022.naacl-main.246/) · [源码与数据入口](https://github.com/THU-BPM/CHEF)|

匿名 GitHub REST 返回 403 限速，改用公开 Git 的 HEAD 只读协议，11 个仓库均成功。完整提交、数据卡修订和发布拆分回执保存在本机。第三方基线适用性已登记，公开展示以官方来源、计数及自身聚合结果为限。

CNGEO 仅从固定提交下载单个度量文件，确认摘要后，在 Python 3.12.14 的 `-I -S` 进程执行受限 AST 中七个已查函数。合成夹具的目标引用份额 2/3、内容份额 0.75。两平台同一问作为同一簇，例中合成相对收益区间 [0.25, 0.25]。基数为零时区间空缺。该度量子程序是可复现运行，官方策略收益数值仍待同模型与完整来源重建。

本项目注册五套已接入数据及五种用途。实际校验 15,255 文档、17,777 问题或主张、21,468 判断和另存的 3,610 条匿名搜索问题。11,102 文章族无跨开发与测试切分。10,072 中文来源文档同属一个域，5,183 摘要没有经核实的网页域，单篇发表日期均未核实，因此跨域与跨时间验证单独待验。[登记表](corpus/dataset-registry125.json) · [语料验收](results/registry-build125.json) · [上游子程序实测](results/cngeo-reproduction-build125.json)
