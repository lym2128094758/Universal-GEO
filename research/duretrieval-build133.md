# BUILD-133 · 真实中文搜索日志与检索判断

从 MTEB 公布的 DuRetrieval 托管版读取官方 dev 的查询分片、相关性分片和十万段竞争库。MTEB 任务页标记 Apache-2.0。原论文确认查询来自百度搜索真实日志。发布快照、原始段落和查询文本用于本机离线研究，仓库只保存来源、指纹、聚合及复现脚本。网页原始版权、用户标识及时间均单独留存许可边界。[论文](https://aclanthology.org/2022.emnlp-main.357/) · [作者数据说明](https://github.com/baidu/DuReader/tree/master/DuReader-Retrieval) · [MTEB 任务及许可标记](https://leaderboard.mteb.org/tasks/DuRetrieval) · [托管版本](https://huggingface.co/datasets/mteb/DuRetrieval)

2,000 条中文搜索问题均有正相关判断，共 9,839 条判断、100,001 段文本。文件层正文逐字唯一，归一化后检索金标涉及 9,792 段、9,746 个独立近重复组。保留 20 个归一重复及 26 对近重复。样本只有相关性标注，官方答句、可编辑的完整原网页、域和发布时间均未获得。全量去重目前是逐字的，近重复核对集中在金标段落。官方原训练和测试另有入口，本轮只接入 MTEB 公开的 dev 段，不作为独立测试提交。

另按冻结 ID 散列取 48 问，固定原正样本和每问 48 份词面匹配的未判定结果。BM25 在这个有意包含正样本的范围中，平均 Recall@10 为 0.8114，MRR 为 0.8253。该结果描述本机探针，未判定竞争段落保留未知，不能用于对正式全库指标或编辑收益作结论。

运行 python -m scripts.import_du_retrieval133 <本机原始目录> <新的本机目录> --fetch --probe。[冻结对象与登记](corpus/duretrieval-build133.json) · [聚合报告](results/duretrieval-build133.json)
