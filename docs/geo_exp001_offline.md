# GEO-EXP-001 隔离实验引擎

## 运行入口

默认测试运行仅使用本机隔离 PostgreSQL。全量 Pilot 用本机缓存的 BGE-M3 INT8 和 pgvector，生产 API 未接线。

    $env:GEO_EXP001_OUTPUT = '<输出目录>'
    $env:GEO_EXP001_BGE = '<已有 ONNX 和 tokenizer 的快照目录>'
    $env:GEO_TEST_ADMIN_DATABASE_URL = '<本机可创建隔离数据库的连接>'
    pytest tests/integration/test_geo_exp001_pilot.py -q

纯离线可运行 python scripts/run_geo_exp001_preflight.py --output <输出目录>。

独立的四行业业务问句样本使用以下命令。输出包含完整 BM25、BGE-M3 pgvector、RRF 的双层级排名以及实库重放收据。默认观测窗使用当前 UTC 日。两个语料的结果独立归档。

    python scripts/run_geo_exp_001.py --model <本地ONNX> --tokenizer <本地tokenizer.json> --version <缓存快照修订> --output <输出目录>

原始 Phase13 包的八个 Python 入口可用以下命令重放。原型副本依赖 SciPy，生产运行器不引入此依赖。

    python scripts/reproduce_phase13_assets.py <Phase13解压目录> <输出目录>

## 设计

Phase13 E0–E6 使用环境命名。第九阶段 L1/L2/L3 表示项目实验等级，历史 E0–E4 文献质量等级继续单列。E0 工程正确性，E1 保真，E2 固定候选，E3 本地检索。本实施不允许 E4–E6 采集、发布或转化流程。后者有只读契约，无连接器权限。

paired 为分层配对后的双臂互斥随机化，奇数余项显式冻结待配。blocked 为分层受限、多臂平衡的随机分配，factorial_2x2 为有序四组的文章族间分配，multi_arm 为总体受限多臂随机化，within_family 是同族版本对照，每族包含全部指定版本。within_family 的分析单位为文章族，exploration_prob 为 NULL。E2 另用位置方案，查询与来源有哈希和正逆轮转，不能当作同族随机臂。E3 每查询每版本只计一次，真实检索排序不可被重复当作独立样本。

隔离账本 0022 新增运行、事件、分配、观测、尝试和结果六表。使用租户、项目、运行复合范围及 RLS。分析观测身份为 assignment + query + repeat，版本与分配强关联；平台、时窗、模型、查询版本来自不可变 run manifest；请求 UUID 管幂等，尝试号独立审计。失败尝试不填充正式观测。原配对获批、较新修订和未结案范围需按已登记规则处理。新账本保持旧 0020/0021 模拟证据隔离，生产角色只有插入和查询权限。数据非空时拒绝降级。

Pilot 四臂是合成原文及预先编定的版式研究代理。它们保留正文和限定，未执行 STR_CORE_0002/0006 正式策略。P0 文章版本在真实 PostgreSQL 验证，每组竞争池固定。E1 事实保真组件判断和真实世界 M12 明确分开。E3 只观测检索排名和召回，不运行真实重排及生成。
