# 从公开数据重新计算

在仓库根目录执行 `python scripts/geo_review.py check`。安装锁定依赖后执行 `python scripts/geo_review.py stats` 复算 288 组统计量。[引擎定义与检索](../../../src/geo/build_lab/mvp_engine.py) · [运行协议与模型摘要](protocol.json) · [分配及缓存](../../../scripts/mvp_engine.py) · [评价](../../../scripts/rd4_score471.py) · [统计](../../../scripts/mvp_stats.py)。

## 样本与调用

- [逐题记录](08_experiment_results.csv) 的 article_family_id、query_id 分别去重得到 104 和 208。article_id 是同一原文投影的匿名编号。q0 目标，q1 非目标。自然组 100 族取前两问，DRCD 49、CMRC 13 有数据集答案，Kubernetes 19、MDN 19 用原句代理。10 个历史 family_test 已用过。另有机会组 4 族，不纳入 62 族 124 题主比较。
- smoke 是 4×2 问×7 臂×6 引擎×2 型号 = 672。full 是主引擎 100×2×7 加其他五配置各 8×2×3 = 1640。paper 用同一 8 族、两问、三臂、五种子共 240。合计 2552 行。按 request_id 去重 977 次。缓存键包括型号、完整提示、温度和有效生成种子。零温时生成种子固定 137，评分表 seed 是检索配置种子。
- [逐调用记录](calls.csv) 记录模型、阶段、提示与输出 token 数、耗时秒、首 token 时间和 finish。660 次改稿相关调用、977 回答、42 追加和 137 工作台调用，共 1816。按 call 连接回答，重复指派不可重复加成本。按 phase、variant、kind 看方法成本，计划和共用回答没有唯一臂归属，edit_cost 留空。非 stop 与无法解析可能重合。
- candidate_generated 指该臂有差异全文，包含确定性变体和继承稿。candidate_adopted 是正式语义采用，全部 0。fallback_to_original 按非原稿臂实际文本相同计，严格 FALLBACK 以 safety_status 为准。该列保留源臂状态，不代表统一门禁。answer_correct 与 strict_citation 是最终两项判分。target_evidence_coverage 与 non_target_evidence_coverage 复用同臂同配置两行 hit，不能加倍计数。失败列标出解析失败和弃答，候选失败看状态。空值为不适用或未记录。

## 从问题到评分

[题面与证据](../../../scripts/rd4_sources431.py) 按标题组族，保留段内存在的答案别名，用有效定位或首次出现位置绑定首个别名所在句。模板题使用原句。没有新增独立人工确认。按 [切分及判定](../../../scripts/rd4_matrix421.py) 固定参考句，检索后再评分。GE-01 固定顺序、02 BM25、03 BGE-M3 与 pgvector、04 RRF 前 12 词面 F1 重排、05 扩展检索融合、06 两轮补缺并检查跨来源重合。按相同文本去重，[组装](../../../src/geo/experiments/context_packing.py) 后给本机 Qwen 2.5 1.5B 或 Qwen 3 8B。主配置段落、四竞争项、256 个 studio_tokens_v1 单位。paper 改为句子、两竞争项、120 单位并随机排序。06 没有独立互证结论。

只接受正常停止且严格匹配三个字符串字段的结构。答案按 NFC、大小写和句尾清理后全匹配，新增风险承诺不通过。exact 核对编号与逐字引文，target 要求目标来源，supported 要求引文本身含正确答案，fact 要求完整参考句与必要限定。严格采用为 target、supported、fact 同时成立。公开数据保留这些中间判据，原文级重新解析须有受限原件。

族内先求配对均值，再按族等权。随机种子 402，5000 次族 Bootstrap 取 2.5% 和 97.5% 分位。另做 5000 次随机符号翻转，双侧 p 以加一修正。仅 A5 对 A0 的全题标准答案两主端点做 Holm。其他比较为探索。
