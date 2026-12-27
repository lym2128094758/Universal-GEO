# 影子评估与晋级边界

[学习回放](../../results/rd4_learning.csv)以 146 族开发样本重抽，36 族同源留出、70 族 MDN 转移。五个种子仍共享文章。看[计算](../../../scripts/rd4_learning483.py)和[评估实现](../../../src/geo/build_learning/research.py)。正式入训、平台自动调权、自动晋级均为零。

[漂移](../../../src/geo/build_lifecycle/drift.py)和[平台观测](../../../src/geo/studio/mvp_platform.py)支持研究警报与过期，模拟突变命中 40/40、稳定误报 1/40。跨平台实测配对 0。[历史状态机审查](../history/11a-r1-08.md)和[状态机](../../../src/geo/domain/state_machines.py)区分研究建议、撤回和审批，不能由离线分数自动恢复失效策略。
