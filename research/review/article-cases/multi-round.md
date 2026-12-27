# K 类 · 真实执行过的历史多轮改动

下列输入均为项目自写虚构夹具，来自 [PLAN-002-R1 / EXEC-002](../history/GEO-PLAN-002-R1_EXEC-002.md) 的独立隔离运行。六篇属于当时 24 篇业务组中的全部二轮实改样本。最后两篇是专项流程控制，不参与业务成功率。与 MVP 的 129 篇次分开统计。

|案例|原编号|分组|发生变化的轮数|最终版本|
|---|---|---|---|---|
|[K01](K01.md)|education-B|虚构业务验收|2|保留 1|
|[K02](K02.md)|electronics-B|虚构业务验收|2|保留 1|
|[K03](K03.md)|industry-B|虚构业务验收|2|保留 1|
|[K04](K04.md)|service-B|虚构业务验收|2|保留 1|
|[K05](K05.md)|software-B|虚构业务验收|2|保留 1|
|[K06](K06.md)|tourism-B|虚构业务验收|2|保留 1|
|[K07](K07.md)|retained-chain|专项控制|2|未记录|
|[K08](K08.md)|three-round-chain|专项控制|3|未记录|

先看 K01 的第一轮证据覆盖和第二轮纯排版，再看 K08 的第三轮工况限定。原文及各轮全文见每篇 JSON。字节位置和核验状态取自历史回执，逐行差异按各轮文本重新计算。未上传私有授权证据。独立程序核验也没有代替人签审。

[六行业构造](../../../scripts/geo_continuation_briefs.py) · [控制文稿](../../../scripts/plan002_articles.py) · [评价实现](../../../src/geo/experiments/continuation_eval.py) · [核验证明测试](../../../tests/unit/test_geo_continuation_proofs.py)。离线验证用 python -m pytest -q tests/unit/test_geo_continuation_proofs.py。
