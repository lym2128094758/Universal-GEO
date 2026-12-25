# Universal GEO 持续研发路线

任务号为工作包号加模块序号。下表为实际台账，具体变更按提交追加至 SYSTEM_BUILD_PROGRESS 与 CHANGELOG。各项验收限本机研究，正式验收由负责人执行。需求来自 BUILD-002 原任务和持续自主研发指令对应章。运行证据根目录为 D:/gpt/outputs/GEO-SYSTEM-BUILD-编号。

|任务 ID|模块与任务|优先级|依赖|来源|验收条件|代码 / 测试|状态|证据和遗留|提交|
|---|---|---|---|---|---|---|---|---|---|
|002-01|真实性与执行器|P0|001|原一三|逐项回放和逆向恢复|scripts/ops2_acceptance.py · test_ops2_acceptance|TESTED|01、03，需与工作台核对|28bb11a|
|002-02|规划选型|P1|001|原六|匹配限制和独立留出|build_planning/adaptive.py · test_plan2|TESTED|04，静态问题单列|286a664|
|002-03|多轮文章、编辑、模拟、治理|P0|002-01、02|原二四六七十|保存、授权、重算和回退|studio/flow.py、research2.py · test_flow2_pg|PARTIAL|06、07、12，14 项接入|b3a37d0|
|002-04|审核、收益、观测|P0|001|原八九十三|历史任务与观测隔离|studio/review2.py、obs2.py · test_review2_pg|PARTIAL|05、08、11，缺真实人工裁决|f0d8679、1e9671f|
|002-05|实验、学习、恢复|P0|002-03|原十一十二十四|实库、合成影子、灾备|studio/lab2.py、dr2.py · test_lab2_pg|TESTED|09、10、14，独立库一致|05e3e4f、1e9671f|
|002-06|交付与回归|P0|002-01 至 05|原十五至十七|十二演示、矩阵、源码和归档|scripts/studio2_browser.cjs · tests|TESTED|12 至 18，915 项与末次专项|b3a37d0|
|003-01|文档图、查询、诊断|P1|002|追加四|CASE-001 本地复验并隔离候选特征|studio/docgraph3.py · tests/unit|TESTED|参见 003 交付/阶段验收.md|d017d29|
|004-01|策略编译、参数和冲突|P1|003|追加五|多操作冲突及反例测试|build_strategy · tests/unit|TESTED|参见 004 交付/阶段验收.md|f6473e7|
|005-01|配置实验与样本质量|P1|004|追加六|验证切分、重复、泄漏和来源|build_lab · tests/unit|TESTED|参见 005 交付/阶段验收.md|618a1dc|
|006-01|规划与独立真值|P1|005|追加七|独立穷举、预算、间隙与边界|build_planning · tests/unit|TESTED|参见 006 交付/阶段验收.md|711f3fb|
|007-01|生命周期与影子学习|P1|006|追加八|撤权回放和准入核验|build_lifecycle · tests/integration|TESTED|参见 007 交付/阶段验收.md|8abe42e|
|008-01|模型服务与资源|P1|007|追加九|实测已有模型，缺失项 NOT_RUN|infrastructure · tests/unit|TESTED|参见 008 交付/阶段验收.md|42c0b06|
|009-01|工作台交互|P2|008|追加十|端到端浏览器实测与录制|studio/web · scripts|PARTIAL|参见 009 交付/阶段验收.md|0dc70de|
|010-01|性能与可靠性|P0|009|追加十一|六档长文及故障恢复|studio · tests/integration|TESTED|见 010 交付/阶段验收.md|65bc7ae|
|011-01|独立压力验收|P0|010|追加十二|复核缺陷及独立回归|tests · scripts|PARTIAL|见 011 交付/阶段验收.md|afa3d67|
|012-01|论文实验复算|P1|011|追加十三|绑定版本与原始结果，独立复算|build_lab · tests|TESTED|见 012 交付/阶段验收.md|196eaeb|
|013-01|差异备份和独立恢复|P0|010、011|追加十一、十四|校验父本、篡改拒绝、实库恢复一致|studio/increment13.py · test_increment13|TESTED|见 013 交付/阶段验收.md|3285336|
|014-01|本机推理取消和工件检查|P0|008|追加九、十四|八个独立反例全部符合预期|studio/models8.py · models14_eval|TESTED|见 014 交付/阶段验收.md|287974a|
|015-01|异步工作台项目隔离|P0|009、011|追加十、十四|切换失败或响应乱序不跨项目写入|studio/web/app.js · navigation15.cjs|TESTED|见 015 交付/阶段验收.md|ace5511|
|016-01|跨入口证据授权一致性|P0|011、015|追加三、十四|撤销后所有入口拒绝旧授权，截断数值不入库|studio/article.py、research2.py · test_evidence16_pg|TESTED|见 016 交付/阶段验收.md|git log --grep=BUILD-016|
|017-01|正文动作和真实前导依赖|P1|002、004、016|原三、七与追加五|实库改稿、冻结、撤权、前导缺失与重复执行验证|studio/flow.py · test_recall17_pg|IN_PROGRESS|原 62 项中 48 项未进入自动召回|—|

### 缺口与验收依据

- 013 在 010 的全量恢复能力上增加差异归档。已有两个独立本机快照，保持原件，检查还原出的每张表和每个对象是否与目标摘要相符，记录实际复制字节和可复用文件数。
- 014 来自 014/01_修复前反例.json，首次八项中六项失败。已有模型能完成推理，此项检查超时、空工件、非预期输出和取消后缓存污染。以故障注入实测和进程释放为准。
- 015 来自 015/before.json。在正常顺序浏览器验收之外，刻意延迟先发请求，要求前一项目的内容、草稿基线、错误提示和页面切换均不污染当前会话。
- 016 的两项实库反例见 016/首次反例.txt。旧版只在正文流程校验来源，用旧记录建立新研究作用域仍成功。截取数字尾部也可能被当作全值。验收要求跨入口阻断并保留历史。
- 017 依据 002/03_执行器证据/summary.json。在原计划中扩展有实际前置和授权依据的操作，逐项计数，不能用单元样例替代实库回退和核验。
