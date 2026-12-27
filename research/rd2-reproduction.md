# 第二轮离线复现

工作目录取完整本机交接包。公开仓库仅含已审查路径，前端脚本、文章、模型及逐次回执不在公开复现材料内。以 Python 3.12 和 uv.lock 安装 dev 及 local-models 依赖。环境装入当前解包目录和 src，确认 geo.__file__ 指向解包目录。用可丢弃 PostgreSQL 实例设置 GEO_TEST_ADMIN_DATABASE_URL 和 GEO_DATABASE_URL，禁止使用业务库。

## 输入

将第二轮根目录记为 ROOT。保留同级历史工作包 GEO-COMPETITION-001 的 BUILD-145 完整适用性清单，以及 GEO-AUTONOMOUS-RD-001 的 BUILD-187 自然来源、189 原文问题与参考区间、222 任务、223 片段分派及模型回执。复制冻结的 protocol.json 到新 ROOT，使用全新目录。70 个 MDN 原文与 123 个 Wikimedia 修订投影依各自来源许可在本机保管。问题来自章节模板，已接触的样本均为开发集。

## 顺序

1. 查看 python scripts/rd2_audit225.py --help，执行扫描和隔离实库两条路径。仅对临时库运行。先验证 193 个作业状态，再运行后续脚本。
2. python scripts/rd2_model251.py ROOT NLI 和 python scripts/rd2_granularity263.py --help。NLI 为含分词器、显式三类配置和 ONNX 权重的本机目录。生成器由 models8 校验本机权重。251 保留初次双样本设置，293 对两模型逐对核验。
3. python scripts/rd2_evaluate271.py ROOT 生成主终点。再依次执行 rd2_replay279.py 和 rd2_shadow287.py，参数均为 ROOT。279 的联合观测属于事后机制检查，不能替代主终点。仅匹配唯一参考范围，缺测时停止学习回放。
4. python scripts/rd2_models293.py ROOT NLI GGUF 使用第二套固定 Qwen2.5 权重。rd2_envelope293.py ROOT NLI 只回读响应。两者结果分开，禁止将第二次解析计为额外调用。
5. python -m pytest -q --junitxml=results.xml。单独运行 tests/integration/studio_candidates_rd2_browser.py 需要本机 Chromium 与 Playwright。首轮 ZIP 无 Git 元数据，复现实验现在以运行源码摘要锁定，不从上层目录借用提交。本机审查包对应提交另记在验收文件中。

仅有代码时可复核单测、构造输入和脱敏汇总。作业级回放需要上述合法本机输入。所有代理指标均与真实平台和人工有效性分开。

## BUILD-300 复查

先执行 python scripts/rd2_contrast300.py ROOT NLI 核对自编句对，开发、验证和留出三组在本次分析后全部降为开发回归。关系提示为事后观察，不能宣称样本外有效。运行 python scripts/rd2_answers300.py ROOT 可在 271 原始账本上重建 15 族的 30 次抽取实验。仅纳入单块主指标下降族。模型只看分配后的材料和问题，评分程序独立读取参考首句，目标要求逐字引自指定材料且包含完整参考首句。未实施正确性人工判定。原始实验先在本机验收目录运行，归档代码使用 BUILD-300 子目录。
