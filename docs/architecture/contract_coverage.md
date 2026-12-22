# 冻结契约覆盖

定义位于 src/geo/shared/contracts/v1.py，共享往返测试位于 tests/test_v1_contracts.py。字段定义与业务链路分别验收。

- 01 ArticleSnapshot · 文章与留存
- 02 FactRecord · 事实及审签
- 03 EvidenceRecord · 方向与上下文证据
- 04 QueryContext · 诊断及决策使用
- 05 PlatformContext · 公开观测前置
- 06 FeatureVector · PIT诊断
- 07 StrategyDefinition · 策略注册
- 08 StrategyCandidate · 候选解释
- 09 DecisionResult · 决策审计
- 10 OptimizationPlan · 版本计划
- 11 GenerationResult · 隔离生成
- 12 VerificationResult · 确定性投影
- 13 ExperimentPlan · 字段及审批基础
- 14 PlatformObservation · 字段基础
- 15 FeedbackRecord · 字段基础
- 16 ResearchProposal · 字段基础

## 13 类处置

NO_OP, REJECT_UNRECOVERABLE, REQUEST_MISSING_FACTS, HOLD_PUBLISH, AX_FIX_ONLY, MICRO_EDIT, ADJUST_ORG, INJECT_FACTS, FULL_RESTRUCTURE, RETARGET_TOPIC, CHANGE_FORMAT, SPLIT_ARTICLES, MERGE_AND_DERIVE。运行接线见 src/geo/decision/gating.py。

## 14 项解耦指标

- M01 是否触发联网 · 正式 WP16 聚合待验
- M02 可观察收录证据 · 正式 WP16 聚合待验
- M03 品牌提及率 · 正式 WP16 聚合待验
- M04 目标 URL 引用率 · 正式 WP16 聚合待验
- M05 目标页面引用率 · 正式 WP16 聚合待验
- M06 引用位置（倒数位次） · 正式 WP16 聚合待验
- M07 推荐顺序（首位/MRR） · 正式 WP16 聚合待验
- M08 事实正确采纳率 · 正式 WP16 聚合待验
- M09 引文支撑度（忠实度） · 正式 WP16 聚合待验
- M10 无显式引用内容相似 · 正式 WP16 聚合待验
- M11 推荐倾向（情感极性） · 正式 WP16 聚合待验
- M12 内容事实准确性 · 正式 WP16 聚合待验
- M13 自然搜索流量变化 · 正式 WP16 聚合待验
- M14 业务转化率 · 正式 WP16 聚合待验
