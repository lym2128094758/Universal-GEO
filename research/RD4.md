# 第四轮研究读本

## 阅读次序

[主要端点和独立复核](results/rd4_summary.json)汇总了历史配对、四源检验、反例核验、模型回答、语义分块与等长对照。全部数值来自离线研究，生产文章、授权状态和权重均未变更。

1. [机制消融](results/rd4_ablation.csv)每行是一个来源和一个干预的配对均值。以文章族为单位，保留无法改写的回退项。target 为首问变化，other 为同族其他原题平均变化，net 是该族全部原题平均变化，harm 为其他问题中由命中改为未命中的比例。
2. [检索](results/rd4_retrieval.csv)、[分块](results/rd4_segments.csv)和[竞争扰动](results/rd4_random.csv)均用固定的 12 族前两问。题号从 0 开始。BGE-M3 经 pgvector 排序，词面重排只作用于 RRF 前 12 条。语义分块追加使用相邻句向量余弦相似度及篇内中位数阈值。无标题投影上的章节切分可能退化为定宽。
3. [回答](results/rd4_answer.csv)按模型、检索器、干预、协议和答案端点分开。official 要求公开答案别名全匹配，sentence_proxy 要求模板题回答等于目标原句，refusal 要求三个字段均空。exact 仅表示来源编号和原样引文都成立，adopted 还要求目标来源、完整参考句和被引句支持的完整答案。模拟撤销及转载不可视作实测权威。
4. [规划](results/rd4_planning.csv)中，E09 后接 E18 使用终态与前态分差。可撤销问答标注通过当前整稿核验，只作为研究搜索空间，仍可能答非所问。HINDSIGHT 在该空间读取实际结果，GENERATOR 是四臂生成上界。两者均不得供真实决策。DP 逐族等于穷举，真实可见率低于贪心和固定短问答。
5. [影子学习](results/rd4_learning.csv)在 146 族开发样本上按种子重抽样，回放 36 族同来源留出和 70 族跨来源 MDN。五次抽样不是五批独立文章。未证明跨来源稳定收益。

## 复现约束

本机工程脚本按 rd4_sources431、rd4_matrix421、rd4_models441、rd4_safety453、rd4_compete463、rd4_answers468、rd4_score471、rd4_planning474、rd4_learning483、rd4_challenge501 顺序依赖冻结资源。只运行不依赖模型的测试时，可用 python -m pytest tests/unit/test_rd4_challenge.py tests/unit/test_rd4_matrix.py tests/unit/test_rd4_safety.py。公开仓库仅含白名单投影，并非完整部署源。本机独立统计目录附带脱敏观测、输入摘要与无第三方依赖的复算程序。工作台前端、许可受限的全文、逐次模型回执、权重、本机配置均未进入本次公开同步。

## 结论边界

历史第二问只有 165 和 21 个有效配对，损失分别为 6 和 3，校正后不显著。新数据 E06 非目标改善只在 DRCD 通过四源 Holm。Kubernetes 首问增益与字面线索相关，等长替换会改变检索排序，保持字符集合乱序后首问差为零。对同一批数据的追加挑战属于探索。原句指标系统性惩罚语义改写，不能以此推断回答变差。两款同族模型只有 12 个公开答案探针，无法支撑平台引用率提升或自主学习可上线的结论。
