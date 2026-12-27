# 第三轮论文与开源实现核对

2026-12-27 复核。论文记录、仓库与本项目的安全适配分开。下表论文按期刊或作者元数据、摘要和可获得的方法段落核对，没有声称逐页通读七篇论文。七个仓库均按远程 HEAD 固定并读取关键源码，未运行其安装程序。仅对 CNGEO 运行已审查的度量函数，其余均为代码审计。没有复现原论文全量数字。

|记录和出版依据|仓库固定提交与许可|实际审查内容、数据与限制|
|---|---|---|
|Aggarwal、Murahari、Rajpurohit、Kalyan、Narasimhan、Deshpande，[GEO](https://arxiv.org/abs/2311.09735)，KDD 2024|[GEO](https://github.com/GEO-optim/GEO/tree/c9e985f2bc4b539a01e8e9d226ff2a3d8d29a888)，Apache 2.0|GEO-Bench，src/geo_functions.py 有 GPT-3.5 系列调用、流畅性、词汇、引文和权威性方法，另有主观评估提示。需要原模型和检索快照。|
|李彤、吴荣榜、李清昊、贾贵、高翔宇、范举、徐恪，[中文生成式引擎优化](https://rjxb.alljournals.cn/jos/article/abstract/7771)，软件学报，DOI 10.13328/j.cnki.jos.007771|[CNGEO](https://github.com/litonglab/CNGEO/tree/afa5604f2c3a9a5ed1fbcdb4726f1f43a06a6ec3)，MIT 代码|六域 600 问。核对 03、07 及结构化摘要提示。其结构化摘要保留整篇内容，与本项目的短摘要不同。原平台生成未复现。|
|Puerto、Gubri、Green、Oh、Yun，[C-SEO Bench](https://arxiv.org/abs/2506.11097)，NeurIPS 2025 D&B|[c-seo-bench](https://github.com/parameterlab/c-seo-bench/tree/352eba1133e2bb54c6d6d1a9f0e0aa3a15b99abd)，MIT|src/methods/geo_methods.py 的多种提示共用生成接口。评估会话搜索引用，结果包与生成需分离。未调用原系统。|
|Yujiang Wu、Shanshan Zhong、Yubin Kim、Chenyan Xiong，[AutoGEO](https://openreview.net/pdf?id=K8EinVWtUB)，ICLR 2026，arXiv 2510.11438|[AutoGEO](https://github.com/cxcscmu/AutoGEO/tree/e5f7a46c8d21ea31714703e7e90844ce5707f93f)，自定义 MITNC-1.0|核对 autogeo/rewriters/core.py 和 extract_rules.py。依数据集与引擎选偏好规则，API 与 Mini 路线不同。只读审查，未移植代码或权重。|
|Sunghwan Kim、Wooseok Jeong、Serin Kim、Sangam Lee、Dongha Lee，[SAGEO Arena](https://arxiv.org/abs/2602.12187)，作者标注 KDD 2026 接收|[SAGEO](https://github.com/happysnail06/SAGEO_Arena/tree/e88e2be0b60050ba6c4a72cf68f457f4d4ab33bb)，未见根许可证|九组查询与搜索快照。metrics.py 以最高排名块计文档位置，提取去重引用编号。缺独立许可和同一引擎快照。|
|Zhihua Tian、Yuhan Chen、Yao Tang、Jian Liu、Ruoxi Jia，[Diagnosing and Repairing Citation Failures](https://arxiv.org/abs/2603.09296)，作者标注 NeurIPS 2026 接收|[AgentGEO](https://github.com/zhihuat/AgentGEO_Code/tree/227dbba465cd8c3b11c45980684db7da468189ad)，未见根许可证|GeoAgent/GEO_Agent_with_queries。检查迭代句生成与归因辅助逻辑，引用出现和证据采用需分开。未运行其代理链。|
|Beining Wu、Fuyou Mao、Jiong Lin、Cheng Yang、Jiaxuan Lu、Yifu Guo、Siyu Zhang、Yifan Wu、Ying Huang、Fu Li，[From Experience to Skill](https://arxiv.org/abs/2604.19516)，ACL 2026 Findings|[MAGEO](https://github.com/Wu-beining/MAGEO/tree/71c0a547e7f137ef2a28a83fc49fa426574ffb3e)，未见根许可证|pipeline/geo_optimizer.py、prompt/prompt.py 解析计划、编辑与版本。未重新训练技能库，完整服务端模型与数据版本未独立复核。|

## 执行证据

在隔离 Python 进程中对 CNGEO 07_compute_visibility_metrics.py 重新核对摘要，限于 scripts/reproduce_cngeo_metric125.py 审查过的七个函数。三个构造检查中，目标引用份额 0.666667、内容份额 0.75，配对簇区间两个端点都是 0.25，零基线的相对区间缺测。未将这些数值作为论文原始结果。第三方材料只在本机保留。

本项目的 rd3_baselines.py 使用自有中文任务描述和统一结构协议。A1 普通润色、A2 综合提示、A3 结构化全文方法的局部适配、A5 受限语义重写，另支持引用、统计、权威、术语、词面对齐、流畅性和结构。引用与统计缺料则拒绝。未运行的组合不计执行。与原模型、问题集、输入长度和来源条件不同，无法比较论文排名。
