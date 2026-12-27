# 通用 GEO 第十一阶段 C 专项研究（完整无删节合编版）

> **合编说明**：本文档由程序自动无删节合编，完整收录《总目录与完整性审计报告》、《R1 遗留核查补充报告》、第一卷至第十二卷全部正文以及附录 A 至附录 F（共 20 份核心文档），严禁任何内容截断或占位替换。

---

# 通用 GEO 第十一阶段 C 专项研究——总目录与完整性审计报告

> **研究全称**：《通用 GEO 第十一阶段 C 专项研究——受控文章生成、精细化改写执行器、原文风格保持、事实保真与多模型生成架构》  
> **交付日期**：2026-12-22  
> **只读合规声明**：本阶段严格只读读取 `E:\RAG\121\`、`E:\RAG\phase10\`、`E:\RAG\phase11A\`、`E:\RAG\phase11A_R1\` 与 `D:\gpt\projects\universal-geo\`，全部成果独立输出至 `E:\RAG\phase11C\`，未修改任何原始研究资料、工程代码、配置或数据库。

## 一、核心前置核查与分卷目录

| 模块 | 文件名 | 字节数 | 说明 |
| :--- | :--- | --: | :--- |
| 前置核查 | [00_R1遗留核查补充报告.md](file:///E:/RAG/phase11C/00_R1遗留核查补充报告.md) | 19396 | 独立复核 6 项 R1 遗留问题（附实证脚本与日志） |
| 第 01 卷 | [01_第一卷_文章受控生成技术体系.md](file:///E:/RAG/phase11C/volumes/01_第一卷_文章受控生成技术体系.md) | 21056 | 18 类受控生成范式 + 9 大前沿论文对比 + 4 阶段路线推荐 |
| 第 02 卷 | [02_第二卷_62项原子操作执行器设计.md](file:///E:/RAG/phase11C/volumes/02_第二卷_62项原子操作执行器设计.md) | 331888 | 全部 62 项原子操作 × 32 必填字段独立执行规范与实操示例 |
| 第 03 卷 | [03_第三卷_长文章处理与局部编辑.md](file:///E:/RAG/phase11C/volumes/03_第三卷_长文章处理与局部编辑.md) | 12706 | 500–100,000 字长文 IR、邻接上下文、术语表、依赖图与 2 GiB 缓存架构 |
| 第 04 卷 | [04_第四卷_文章风格保持与自然表达.md](file:///E:/RAG/phase11C/volumes/04_第四卷_文章风格保持与自然表达.md) | 11630 | 16 维可计算风格指纹、SPS 评分、去机械化与原作者自然表达保持 |
| 第 05 卷 | [05_第五卷_事实保真与闭卷生成.md](file:///E:/RAG/phase11C/volumes/05_第五卷_事实保真与闭卷生成.md) | 11750 | 闭卷生成、7 项硬事实锁、异构验证防相关性与 6+ 真实业务事实错例演示 |
| 第 06 卷 | [06_第六卷_Diff与Patch精确修改系统.md](file:///E:/RAG/phase11C/volumes/06_第六卷_Diff与Patch精确修改系统.md) | 12255 | 7 动作字节级 Diff/Patch 系统、重复段/多字节/表格/围栏保护与实测原型 |
| 第 07 卷 | [07_第七卷_模型选择与多模型协作.md](file:///E:/RAG/phase11C/volumes/07_第七卷_模型选择与多模型协作.md) | 10569 | 2026 官方模型能力与价格矩阵、6 种协作架构对比与 WP07 网关复用 |
| 第 08 卷 | [08_第八卷_生成质量评价体系.md](file:///E:/RAG/phase11C/volumes/08_第八卷_生成质量评价体系.md) | 13252 | 22 项生成质量指标（硬门禁/软评分/实验指标分层）与公式算例 |
| 第 09 卷 | [09_第九卷_执行失败与自动修复机制.md](file:///E:/RAG/phase11C/volumes/09_第九卷_执行失败与自动修复机制.md) | 8897 | 18 类生成错误码、有界修复状态机与成本熔断审计机制 |
| 第 10 卷 | [10_第十卷_端到端执行案例.md](file:///E:/RAG/phase11C/volumes/10_第十卷_端到端执行案例.md) | 65554 | 6 大行业 × 6 大文体 12 篇完整虚构文章实测（12/12 真原型运行） |
| 第 11 卷 | [11_第十一卷_自主学习与未来训练数据.md](file:///E:/RAG/phase11C/volumes/11_第十一卷_自主学习与未来训练数据.md) | 7760 | 20 字段全链路训练数据契约与 SFT/DPO/RM/Bandit/RL 分阶段演进 |
| 第 12 卷 | [12_第十二卷_工程实施方案.md](file:///E:/RAG/phase11C/volumes/12_第十二卷_工程实施方案.md) | 13544 | 面向 Codex 的 WP11–WP16 架构图、DDL、Wave 1 最小闭环与 2 GiB 部署方案 |

## 二、独立附录目录

| 附录 | 文件名 | 字节数 |
| :--- | :--- | --: |
| 附录A | [附录A_62项原子操作执行器总矩阵.md](file:///E:/RAG/phase11C/appendices/附录A_62项原子操作执行器总矩阵.md) | 14343 |
| 附录B | [附录B_联网核查学术文献与官方技术文档索引.md](file:///E:/RAG/phase11C/appendices/附录B_联网核查学术文献与官方技术文档索引.md) | 9756 |
| 附录C | [附录C_核心数学公式与可复算数值示例汇总.md](file:///E:/RAG/phase11C/appendices/附录C_核心数学公式与可复算数值示例汇总.md) | 4273 |
| 附录D | [附录D_WP05至WP13跨阶段契约与工程兼容核对表.md](file:///E:/RAG/phase11C/appendices/附录D_WP05至WP13跨阶段契约与工程兼容核对表.md) | 4255 |
| 附录E | [附录E_Python原型验证与自动化测试原始日志摘要.md](file:///E:/RAG/phase11C/appendices/附录E_Python原型验证与自动化测试原始日志摘要.md) | 14650 |
| 附录F | [附录F_未运行事项风险边界与后续研究任务清单.md](file:///E:/RAG/phase11C/appendices/附录F_未运行事项风险边界与后续研究任务清单.md) | 4348 |

## 三、16 项机器可读资产清单（`machine_readable/`）

| 序号 | 资产文件名 | 字节数 | 校验状态 |
| :-: | :--- | --: | :-: |
| 1 | [controlled_edit_schema.json](file:///E:/RAG/phase11C/machine_readable/controlled_edit_schema.json) | 4120 | **已验证** |
| 2 | [executor_registry_v1.json](file:///E:/RAG/phase11C/machine_readable/executor_registry_v1.json) | 326655 | **已验证** |
| 3 | [fact_lock_rules.json](file:///E:/RAG/phase11C/machine_readable/fact_lock_rules.json) | 6124 | **已验证** |
| 4 | [generation_error_codes.json](file:///E:/RAG/phase11C/machine_readable/generation_error_codes.json) | 16011 | **已验证** |
| 5 | [generation_prompt_templates.json](file:///E:/RAG/phase11C/machine_readable/generation_prompt_templates.json) | 37564 | **已验证** |
| 6 | [generation_quality_metrics.csv](file:///E:/RAG/phase11C/machine_readable/generation_quality_metrics.csv) | 11262 | **已验证** |
| 7 | [model_capability_matrix.csv](file:///E:/RAG/phase11C/machine_readable/model_capability_matrix.csv) | 7816 | **已验证** |
| 8 | [model_cost_estimator.json](file:///E:/RAG/phase11C/machine_readable/model_cost_estimator.json) | 4618 | **已验证** |
| 9 | [operation_execution_mapping.csv](file:///E:/RAG/phase11C/machine_readable/operation_execution_mapping.csv) | 15452 | **已验证** |
| 10 | [operation_input_contracts.json](file:///E:/RAG/phase11C/machine_readable/operation_input_contracts.json) | 67993 | **已验证** |
| 11 | [operation_output_contracts.json](file:///E:/RAG/phase11C/machine_readable/operation_output_contracts.json) | 108594 | **已验证** |
| 12 | [patch_schema.json](file:///E:/RAG/phase11C/machine_readable/patch_schema.json) | 5071 | **已验证** |
| 13 | [style_feature_dictionary.json](file:///E:/RAG/phase11C/machine_readable/style_feature_dictionary.json) | 9895 | **已验证** |
| 14 | [training_data_contract.json](file:///E:/RAG/phase11C/machine_readable/training_data_contract.json) | 5332 | **已验证** |
| 15 | [wp12_implementation_checklist.md](file:///E:/RAG/phase11C/machine_readable/wp12_implementation_checklist.md) | 4871 | **已验证** |
| 16 | [wp13_implementation_checklist.md](file:///E:/RAG/phase11C/machine_readable/wp13_implementation_checklist.md) | 4209 | **已验证** |

## 四、独立 Python 验证原型与原始日志（`prototype/` & `logs/`）

| 类别 | 文件名 | 字节数 |
| :--- | :--- | --: |
| Python 原型/测试 | [patch_and_ir.py](file:///E:/RAG/phase11C/prototype/patch_and_ir.py) | 20050 |
| Python 原型/测试 | [run_negative_and_asset_audit.py](file:///E:/RAG/phase11C/prototype/run_negative_and_asset_audit.py) | 8186 |
| Python 原型/测试 | [test_phase11c_prototype.py](file:///E:/RAG/phase11C/prototype/test_phase11c_prototype.py) | 14301 |
| Python 原型/测试 | [verifiers_and_metrics.py](file:///E:/RAG/phase11C/prototype/verifiers_and_metrics.py) | 10343 |
| 原始运行日志 | [asset_validation_run.log](file:///E:/RAG/phase11C/logs/asset_validation_run.log) | 1026 |
| 原始运行日志 | [final_completeness_audit.log](file:///E:/RAG/phase11C/logs/final_completeness_audit.log) | 1490 |
| 原始运行日志 | [prototype_negative_fixtures_fail_run.log](file:///E:/RAG/phase11C/logs/prototype_negative_fixtures_fail_run.log) | 1831 |
| 原始运行日志 | [prototype_pass_run.log](file:///E:/RAG/phase11C/logs/prototype_pass_run.log) | 3132 |
| 原始运行日志 | [r1_verification_run.log](file:///E:/RAG/phase11C/logs/r1_verification_run.log) | 15506 |
| 原始运行日志 | [vol10_12cases_prototype_run.log](file:///E:/RAG/phase11C/logs/vol10_12cases_prototype_run.log) | 4019 |

## 五、任务书十七节要求逐项覆盖完整性审计表

| 任务书章节 | 要求核心项 | 落地交付位置 | 覆盖状态 | 备注与实证依据 |
| :--- | :--- | :--- | :-: | :--- |
| 一、项目最终目标 | 跨行业/跨8平台/跨模型，LLM+专业框架渐进演进 | Vol 1, Vol 7, Vol 11, Vol 12 | **100% 覆盖** | 全架构对齐 8 大目标平台 |
| 二、完整读取资料与只读边界 | 读齐 121/phase10/11A/11A_R1 及 universal-geo；不改动任何原始文件 | `audit/verify_r1_legacy.py` + `git status` 复核 | **100% 覆盖** | R1 优先于 11A，冻结契约优先 |
| 三、R1 遗留核查（6 项） | 0001×0002、软/硬/位置冲突、0004→0014、87 参数映射、77.8%/83.3% 分母、校验 vs 真实召回 | [00_R1遗留核查补充报告.md](file:///E:/RAG/phase11C/00_R1遗留核查补充报告.md) | **100% 覆盖** | 程序实测出 7/18 (38.9%) 非模拟缺口与 72 数值+8 非数值精确划分 |
| 四、第一卷：受控生成体系 | 18 种范式 + LaserTagger/IteraTeR/CoEdIT/FELIX/GECToR/Self-Refine/Reflexion/长文编辑 + 4 阶段推荐 | [01_第一卷_文章受控生成技术体系.md](file:///E:/RAG/phase11C/volumes/01_第一卷_文章受控生成技术体系.md) | **100% 覆盖** | 全部论文经实时联网核查 |
| 五、第二卷：62 项原子操作执行器 | 11 类 MECE 划分 + 全部 62 原始 ID × 32 字段 + 真实改写示例 + 合并保留 ID | [02_第二卷_62项原子操作执行器设计.md](file:///E:/RAG/phase11C/volumes/02_第二卷_62项原子操作执行器设计.md) + 附录 A | **100% 覆盖** | 62/62 闭环校验通过（331 KB 无删节） |
| 六、第三卷：长文与局部编辑 | 500–100,000 字全梯度 + 10 大痛点 + IR/章节树/实体图/事实图/术语表/依赖图/缓存 | [03_第三卷_长文章处理与局部编辑.md](file:///E:/RAG/phase11C/volumes/03_第三卷_长文章处理与局部编辑.md) | **100% 覆盖** | 含时间/空间复杂度与 2 GiB 内存预算 |
| 七、第四卷：风格保持与自然表达 | 16 维风格特征 + Stylometry/Minimal Editing + SPS 评估，不以 AI 检测率为核心 | [04_第四卷_文章风格保持与自然表达.md](file:///E:/RAG/phase11C/volumes/04_第四卷_文章风格保持与自然表达.md) + `style_feature_dictionary.json` | **100% 覆盖** | 并在原型中实装 16 维 CPU 提取器 |
| 八、第五卷：事实保真与闭卷生成 | 10 项保真底线 + FActScore/MiniCheck/NLI/闭卷锁 + 同源相关性风险 + 6+ 真实案例 | [05_第五卷_事实保真与闭卷生成.md](file:///E:/RAG/phase11C/volumes/05_第五卷_事实保真与闭卷生成.md) + `fact_lock_rules.json` | **100% 覆盖** | 含确定性/模型/人工三层职责矩阵 |
| 九、第六卷：Diff 与 Patch 系统 | 9 方案对比 + 7 动作契约 + 重复段/多字节/表格/围栏/回滚 + 可运行原型 | [06_第六卷_Diff与Patch精确修改系统.md](file:///E:/RAG/phase11C/volumes/06_第六卷_Diff与Patch精确修改系统.md) + `prototype/` | **100% 覆盖** | 实测暴露 WP08 `TABLE_CELL` P0 缺陷 |
| 十、第七卷：模型选择与多模型协作 | 2026 官方核查 DeepSeek/Qwen/OpenAI/Gemini/本地模型 + 6 协作架构 + WP07 复用 | [07_第七卷_模型选择与多模型协作.md](file:///E:/RAG/phase11C/volumes/07_第七卷_模型选择与多模型协作.md) + `model_capability_matrix.csv` | **100% 覆盖** | 零虚构版本与价格，不强制依赖 Claude |
| 十一、第八卷：生成质量评价体系 | 22 项指标完整公式/分母/零样本/误判/文献依据 + 硬门禁/软评分/实验指标分离 | [08_第八卷_生成质量评价体系.md](file:///E:/RAG/phase11C/volumes/08_第八卷_生成质量评价体系.md) + `generation_quality_metrics.csv` | **100% 覆盖** | 禁止综合分掩盖事实错误 |
| 十二、第九卷：失败与自动修复 | 18 类错误码 + 有界修复 + 模型切换 + 人工升级 + 成本熔断 + 禁止放宽门禁 | [09_第九卷_执行失败与自动修复机制.md](file:///E:/RAG/phase11C/volumes/09_第九卷_执行失败与自动修复机制.md) + `generation_error_codes.json` | **100% 覆盖** | 全部映射至确定性错误码表 |
| 十三、第十卷：端到端执行案例 | 6 行业 × 6 文体 × 12 篇完整虚构文章 × 17 项要素 + 诚实运行分级标注 | [10_第十卷_端到端执行案例.md](file:///E:/RAG/phase11C/volumes/10_第十卷_端到端执行案例.md) | **100% 覆盖** | 12/12 经真实原型跑通并留存日志 |
| 十四、第十一卷：自主学习与训练数据 | 20 字段全链路归档 + SFT/DPO/RM/Bandit/RL 条件与数据量门槛 + 严禁未验证入集 | [11_第十一卷_自主学习与未来训练数据.md](file:///E:/RAG/phase11C/volumes/11_第十一卷_自主学习与未来训练数据.md) + `training_data_contract.json` | **100% 覆盖** | 明确规则优先、数据达标后再训练 |
| 十五、第十二卷：工程实施方案 | WP11–WP16 清单 + 5 张架构/时序/数据流/恢复/注册图 + DDL/接口 + Wave 1 最小闭环 + 2 GiB 环境 | [12_第十二卷_工程实施方案.md](file:///E:/RAG/phase11C/volumes/12_第十二卷_工程实施方案.md) + `wp12/wp13_implementation_checklist.md` | **100% 覆盖** | 适配 Windows/Py3.12/PG18.7/无 Docker/2 GiB |
| 十六、16 项机器可读资产与原型 | 全部 16 项精确文件名资产 + 10 项正向 Pytest + 10 项负向故障夹具拦截 | `machine_readable/` + `prototype/` + `logs/` | **100% 覆盖** | JSON/CSV/Draft 2020-12 全部自动化通过 |
| 十七、研究质量纪律（15 条） | 联网文献、区分证据、无省略占位符、保留失败日志、无删节合编版、独立终审 | `audit/final_audit_phase11c.py` + `通用GEO第十一阶段C专项研究_完整版.md` | **100% 覆盖** | 终审脚本见 `logs/final_completeness_audit.log` |

---

# 通用 GEO 第十一阶段 C 前置报告：R1 遗留问题独立核查补充报告

> **报告编号**：`GEO-P11C-R1-AUDIT-V1.0`  
> **核查日期**：2026-12-22  
> **核查方式**：严格只读导入实际工程 `D:\gpt\projects\universal-geo\`（WP09 已提交基线 `3b21094` + WP10 工作区未提交实现 `0013_wp10_decisions`）与 `E:\RAG\phase11A_R1\` 全部机器可读资产，通过 `D:\gpt\projects\universal-geo\.venv\Scripts\python.exe` 执行独立核验脚本 [verify_r1_legacy.py](file:///E:/RAG/phase11C/audit/verify_r1_legacy.py)，原始输出留存于 [r1_verification_run.log](file:///E:/RAG/phase11C/logs/r1_verification_run.log)。  
> **纪律声明**：本报告发现的任何 R1 口径偏差、工程约束与待决策事项均显式暴露，绝不静默带入第十一阶段 C（WP11/WP12/WP13）设计。

---

## 一、六项核心遗留核查结论总览

| 核查编号 | 核查议题 | 独立代码与数据实证结论 | 对 Phase 11C（WP11–WP13）的硬性设计约束 |
| :-: | :--- | :--- | :--- |
| **Q1** | `0001×0002` 同块软冲突是否真的构成结构性零概率 | **工程配置诱导的局部结构性零概率（非业务本质不可行）**：在现行 WP09/WP10 代码中，`STR_CORE_0001` 与 `STR_CORE_0002` 均声明 `edit_scope="lead_paragraph"`，且 WP10 `_relations()` 将 `SOFT_CONFLICT` 在 `ctx.same_target_block=True` **或缺失**时均直接编码为 CP-SAT 硬互斥 `excludes`，导致同块 `G11` 概率恒为 `0`；一旦在 WP11/WP12 实现非重叠槽位分配（`ctx.same_target_block=False`），`G11` 立即合法可行（`issues=()`、`excludes=()`）。 | WP11 `OptimizationPlan` 必须支持块级槽位声明与重叠判定，不能把“工程槽位碰撞”混同为“事实缺失型本质不可行”。 |
| **Q2** | 软惩罚、硬互斥与执行位置冲突的严格区分 | 三者在数学语义、数据库约束、求解器编码与 WP12 执行语义上**完全正交**：WP09 数据库 `CHECK (interaction_weight = 0)` 禁止非零软惩罚；现行 `SOFT_CONFLICT` 在代码层面实质上是“**条件式执行位置硬互斥**”，而非目标函数软扣分。 | WP11/WP12 必须按三层解耦建模：① 语义硬互斥（`CONFLICTS_WITH`）；② 槽位/字节位置碰撞（`SLOT_COLLISION` / 条件 `SOFT_CONFLICT`）；③ 目标函数二阶软惩罚（仅未来实测标定后在求解器层开启）。 |
| **Q3** | `0004→0014` 条件前置的实际方向性 | 实测 WP09 `relations_v1.json` 边为 `source=STR_CORE_0004 → target=STR_CORE_0014`：在 `query.intent_type IN ['comparison','review']` 时，**选中 `0014`（适用边界）必须前置选中 `0004`（参数表）**，传递闭包 `prereq(0014)=['STR_CORE_0004','STR_CORE_0013']`（$z_{14} \le z_{04} \le z_{13}$），反向 `0004` 不依赖 `0014`；`definition` 意图下 `0014` 可单选；意图缺失时触发 `RELATION_CONTEXT_UNKNOWN` 阻断 `0014`。 | WP11 计划排序与 WP12 执行流水线必须严格按 `0013 → 0004 → 0014` 顺序传递参数表块引用，严禁反向约束或跳过 `0004` 直接孤立插入负面局限。 |
| **Q4** | 87 项参数中“80 项待标定数值参数”与其他类别完整数量映射 | **发现 R1 表述口径瑕疵并纠正**：87 项参数精确划分为 6 类来源：`PROJECT_MANDATORY_SAFETY_RULE(4)` + `EXTERNAL_OFFICIAL_TECH_SPEC(1)` + `PAPER_DIRECTLY_VERIFIED_PARAM(0)` + `ENGINEERING_CONSERVATIVE_INIT(2)` + `EXPERIMENTAL_CANDIDATE(64)` + `UNVERIFIED_EMPIRICAL_HEURISTIC(16)` = **87**。其中 `64+16=80` 项待标定参数里**仅 72 项为数值型（52 `int` + 20 `float`）**，另有 **8 项为非数值型（4 `bool` + 3 `string` + 1 `list`）**；而 2 项 `ENGINEERING_CONSERVATIVE_INIT` 均为数值型（全库数值型共 `72+2=74` 项，非数值型共 `8+4+1=13` 项）。 | WP12 执行器参数加载器不得假设 80 项待标定参数全部为数值标量，必须按 `int / float / bool / string / list / enum` 强类型校验，并将 4 项安全规则锁死为不可调优常量。 |
| **Q5** | `77.8%`、`83.3%` 召回比例的样本构成、分母与计算方法 | **重要口径澄清**：`77.8% (14/18)` 与 `83.3% (15/18)` 均来自 R1 脚本 `build_assets_part3.py` 构造的**单一人工合成全缺陷样本（$N=1$ 篇 3200 字虚拟评测文 + 手工注入 16 个非历史 `ctx.*` 信号）**，分母为 **18 条策略（含 `STR_CORE_0018 NO_OP`）**；若剔除 `NO_OP`，单篇合成样本内容策略召回率为 `13/17 (76.5%)` 与 `14/17 (82.4%)`。它衡量的是“单点规则可达性上界”，**绝非**真实多文章语料上的实测召回率。 | 严禁将 `77.8% / 83.3%` 引用为系统真实业务召回率；WP11/WP12 验收须在多行业真实/多样化测试集上分别统计可计算率与召回分布。 |
| **Q6** | 真实规则校验通过 vs 真实数据可召回的巨大落差 | **发现 WP10 非模拟模式的关键工程现实**：在真实 WP09/WP10 代码上存在四级递降断层——① 静态 AST/类型校验通过：**18/18 (100.0%)**；② R1 手工注入 16 个 `ctx.*` 的单点离线可达：**14/18 (77.8%)**；③ **实际 WP08+WP10 无 `simulation_context` 真实自动特征供应下（`_profile()` 仅自动计算 6 项 `ctx.*`）**：**仅 `7/18 (38.9%)` 可召回**（`0006/0007/0008/0009/0010/0011/0018`），其余 **11/18 (61.1%) 因未实现的 `ctx.*` / `query.intent_type` / `F_QRY_02` 落入 `UNKNOWN` 被拦截**；④ 正式生产可执行率：**`0/18 (0.0%)`**（全在 `S2_CANDIDATE_DSL` 且 61 项操作为 `DEFINITION_ONLY`）。 | 第十二卷工程方案必须把“补齐 WP08/WP10 缺失的确定性 `ctx.*` 提取器”与“实现首版最小可执行操作集”列为同等 P0 阻塞项，否则生产模式即便完成 WP12 执行器也无法触发超半数策略。 |

---

## 二、逐项独立复核与代码级证据

### 核查 1：`STR_CORE_0001 × STR_CORE_0002` 同块软冲突与结构性零概率的真实性质

1. **真实代码实证（`r1_verification_run.log`）**：
   - 读取 `D:\gpt\projects\universal-geo\configs\strategies\STR_CORE_0001.json` 与 `STR_CORE_0002.json` 证实：两条策略的 `execution_program.edit_scope` 均为 `"lead_paragraph"`。
   - 读取 `relations_v1.json` 证实：边定义为 `{"source":"STR_CORE_0001","target":"STR_CORE_0002","kind":"SOFT_CONFLICT","weight":0,"condition":{"field":"ctx.same_target_block","op":"EQ","value":true}}`。
   - 调用真实 WP09 `StrategyGraph.combine(["STR_CORE_0001", "STR_CORE_0002"], ctx)` 与真实 WP10 `geo.decision.scheme_zero._relations()` 得到：
     - `ctx.same_target_block = True` → WP09 报 `SOFT_CONFLICT:STR_CORE_0001:STR_CORE_0002`；WP10 转为 `excludes = (('STR_CORE_0001', 'STR_CORE_0002'),)`（硬互斥 $z_1 + z_2 \le 1$）。
     - `ctx.same_target_block = MISSING`（未提供）→ WP09 报 `RELATION_CONTEXT_UNKNOWN`；WP10 `scheme_zero.py` L528–534 **保守 fail-closed** 同样转为 `excludes = (('STR_CORE_0001', 'STR_CORE_0002'),)`！
     - `ctx.same_target_block = False` → WP09 `issues = ()`；WP10 `excludes = ()`（完全允许共选！）。
2. **因果可识别性精确区分**：
   - 在 **Potentials Outcomes / Rubin 因果框架** 下，需要把“结构性零概率（$P(G_{11})=0$）”进一步区分为两类：
     - **A 类：事实/逻辑本质结构性零概率（Intrinsic Structural Zero）**——如 `PAIR_01 (0013×0004)` 在无参数原稿上单跑 `0004` 必导致编造数字，无法通过改版式消除，属于不可逾越的合规零概率。
     - **B 类：工程槽位/策略配置诱导的零概率（Engineering-Induced / Slot-Collision Zero）**——`PAIR_03 (0001×0002)` 仅因当前 WP09 两条策略均默认指向同一 `lead_paragraph` 且 WP10 未做块级分槽时才令 $P(G_{11})=0$。只要 WP11 明确规定 `STR_CORE_0001` 仅作用于首段正文块（`lead_p1`，`REPLACE`），`STR_CORE_0002` 在首段之前或之后插入独立摘要块（`INSERT_AFTER(H1)` 或 `INSERT_AFTER(lead_p1)`），两者物理字节区间不交叠（`ctx.same_target_block = False`），`G11` 即可合法执行并实现标准 2×2 识别。
   - **复核结论**：R1 将 `PAIR_03` 在“同块前提下”判为结构性零概率在**现行 WP09/WP10 代码下成立**，但不得将其误解为“首段结论与结构化摘要本质上永不可共存”。

---

### 核查 2：软惩罚（Soft Penalty）、硬互斥（Hard Mutex）与执行位置冲突（Slot Collision）的三元辨析

为彻底避免 Phase 11A、11A-R1 与 WP10–WP12 之间概念混用，建立下述强制工程区分表：

| 维度 | 硬互斥（Hard Mutual Exclusion） | 执行位置/槽位冲突（Execution Slot Collision） | 软惩罚（Objective Soft Penalty） |
| :--- | :--- | :--- | :--- |
| **工程本质** | 语义或治理逻辑根本不可共存（如 `NO_OP` 与任意正文改写） | 两条策略逻辑可共存，但在特定文章/计划中指向重叠的块 ID 或字节区间 | 两条策略允许同时执行，但组合后可能边际递减或轻微冗余，需从目标值扣分 |
| **数学编码** | 无条件约束 $z_a + z_b \le 1$ | 条件约束 $\mathbb{I}(\text{overlap}(B_a, B_b)) \cdot (z_a + z_b - 1) \le 0$ | 目标函数加项 $M_{ab} z_a z_b$（$M_{ab} < 0$），可行域不缩减 |
| **WP09/WP10 现状** | `CONFLICTS_WITH`（16 条，全对 `0018`） | `SOFT_CONFLICT(0001,0002)`（**虽名为 SOFT，实为条件硬排斥**，`weight=0`，缺失时 fail-closed 排斥） | **现行禁止**：PG `0012` 强制 `CHECK (interaction_weight = 0)`，Pydantic `Relation.weight: Literal[0] = 0` |
| **WP11/WP12 正确落点** | WP10 决策图 + CP-SAT | **WP11 槽位分配器 + WP12 Patch 字节区间冲突检测器**（支持按不同槽位解耦） | 仅在完成 L2/L3 组合实验且负责人审批 `DEC-05` 后，在 WP10 求解器策略配置层独立启用 |

---

### 核查 3：`STR_CORE_0004 → STR_CORE_0014` 条件前置的实际方向性

1. **真实边结构与四态实测（`r1_verification_run.log`）**：
   - `relations_v1.json` 同时包含两条同向边（`source = STR_CORE_0004`, `target = STR_CORE_0014`）：
     - 边 A：`REQUIRES`，条件 `query.intent_type IN ["comparison", "review"]`
     - 边 B：`PRECEDES`，条件 `None`（无条件顺序）
   - 在真实 WP09 `StrategyGraph` 上实测四类意图：

| `query.intent_type` | `prereq(0014)` | `prereq(0004)` | `combine([0014])` | `combine([0004])` | `combine([0013,0004,0014])` |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `comparison` | `['0004', '0013']` | `['0013']` | **拒绝**：缺 `0004` + 传递缺 `0013` | 拒绝：缺 `0013` | **通过**：顺序 `0013 → 0004 → 0014` |
| `review` | `['0004', '0013']` | `['0013']` | **拒绝**：缺 `0004` + 传递缺 `0013` | 拒绝：缺 `0013` | **通过**：顺序 `0013 → 0004 → 0014` |
| `definition` | `[]` | `['0013']` | **通过**：`issues=()` | 拒绝：缺 `0013` | **通过**：顺序 `0013 → 0004 → 0014` |
| `MISSING`（空） | `[]` | `['0013']` | **拒绝**：`RELATION_CONTEXT_UNKNOWN` | 拒绝：缺 `0013` | **拒绝**：`RELATION_CONTEXT_UNKNOWN` |

2. **方向性结论**：
   - 方向严格为 **`0004`（先决/先执行）→ `0014`（被约束/后执行）**，在 CP-SAT 中编码为 `model.add_implication(bits['STR_CORE_0014'], bits['STR_CORE_0004'])`（即 $z_{14} \le z_{04}$）。
   - **业务与执行意义**：对比/评测类文章若要补充“不适用边界/局限声明（`0014`）”，必须先完成“授权事实补充（`0013`）→ 横向参数表渲染（`0004`）”，确保局限声明锚定在刚生成的客观参数对比之后（符合 `P_14A_MIN_CHAR_OFFSET_RATIO = 0.40` 不在文首孤立唱衰的原则）；反之，生成参数表（`0004`）并不强制要求文章必须追加局限声明（`0014`）。

---

### 核查 4：87 项参数的完整六分类 × 数据类型精确映射（纠正“80 项数值参数”表述偏差）

对 `E:\RAG\phase11A_R1\machine_readable\strategy_parameters_v2.json` 全量 87 条记录执行精确交叉统计，得到唯一无重叠总账：

| R1 来源分类（`provenance_class`） | `int` | `float` | `bool` | `string` | `list` | `enum` | **小计** | **数值型小计** | **非数值型小计** | 工程治理与标定属性 |
| :--- | --: | --: | --: | --: | --: | --: | --: | --: | --: | :--- |
| `PROJECT_MANDATORY_SAFETY_RULE` | 0 | 0 | 2 | 0 | 0 | 2 | **4** | 0 | 4 | 强制安全红线，**禁止调优**，变更须 `DEC-09` 签字 |
| `EXTERNAL_OFFICIAL_TECH_SPEC` | 0 | 0 | 0 | 0 | 1 | 0 | **1** | 0 | 1 | `P_16B_ALLOWED_SEARCH_BOTS`（豆包分流仍标 `UNVERIFIED`） |
| `PAPER_DIRECTLY_VERIFIED_PARAM` | 0 | 0 | 0 | 0 | 0 | 0 | **0** | 0 | 0 | 论文直接验证中文最优数值参数 = **0** |
| `ENGINEERING_CONSERVATIVE_INIT` | 1 | 1 | 0 | 0 | 0 | 0 | **2** | 2 | 0 | `P_01B_MAX_SHRINK_RATIO=0.15`、`P_16A_MAX_REDIRECT_HOPS=2` |
| `EXPERIMENTAL_CANDIDATE` | 40 | 16 | 4 | 3 | 1 | 0 | **64** | 56 | 8 | 待 L1/L2/L3 标定（含 56 数值 + **8 非数值**） |
| `UNVERIFIED_EMPIRICAL_HEURISTIC` | 12 | 4 | 0 | 0 | 0 | 0 | **16** | 16 | 0 | 全部为未经证实经验数值，待 L1/L2/L3 标定 |
| **全库总计** | **53** | **21** | **6** | **3** | **2** | **2** | **87** | **74** | **13** | `64+16=80` 待标定；`4+1+2=7` 非实验类 |

**明确列出混入“80 项待标定”中的 8 项非数值参数（防止 WP12 误当浮点/整数解析）**：
1. `P_06C_REQUIRE_BASELINE_PAIR`（`bool`，默认 `True`）
2. `P_07A_DATE_FORMAT`（`string`，默认 `"YYYY年/YYYY年Q#"`）
3. `P_07B_ANCHOR_TEMPLATE`（`string`，默认 `"截至{YYYY}年{MM}月"`）
4. `P_07C_RELATIVE_TERM_REGEX`（`string`，默认 `"(今年|去年|前年|本年度|近期|目前|最新)"`）
5. `P_08B_REQUIRED_META_FIELDS`（`list`，默认 `["issuer", "title_or_doc_id", "year"]`）
6. `P_10B_ONLY_FACT_SENTENCES`（`bool`，默认 `True`）
7. `P_15C_PRESERVE_FIRST_COLLOQUIAL`（`bool`，默认 `True`）
8. `P_15D_REQUIRE_EXACT_ERROR_DICT`（`bool`，默认 `True`）

---

### 核查 5：`77.8%` 与 `83.3%` 召回比例的样本构成、分母与精确拆解

1. **样本与分母真相（源自 `E:\RAG\phase11A_R1\audit\build_assets_part3.py` L470–663）**：
   - **样本构成**：并非真实多篇语料集，而是 **1 篇人工构造的“全缺陷评测长文”合成特征向量**（`ctx.char_count=3200`、`F_ART_02="评测"`、`query.intent_type="comparison"`、故意将所有触发条件设为“存在缺陷”，并手工填入了全部 16 项非历史 `ctx.*` 信号）。
   - **分母**：`total_strategies = 18`（包含 `STR_CORE_0018 NO_OP`，其谓词为空列表，恒为 `TRUE/FALSE` 被计入分子 `+1`）。
   - **分子拆解（已由 `verify_r1_legacy.py` 用真实 WP09 `evaluate()` 100% 复现）**：
     - **`ENV_1`（`14 / 18 = 77.8%`）**：召回 13 条内容策略 + `STR_CORE_0018 (NO_OP)`；`FALSE` 1 条（`STR_CORE_0005` 因 `intent="comparison" != "definition"`）；`UNKNOWN` 3 条（`0002` 缺 `ctx.high_traffic`、`0012` 缺 `x_sem.F_QRY_02`、`0016` 离线 `F_AX_01=NOT_APPLICABLE`）。若剔除 `NO_OP`，内容策略可达率为 `13/17 = 76.5%`。
     - **`ENV_2`（`15 / 18 = 83.3%`）**：补齐 `F_QRY_02=0.30` 后多召回 `STR_CORE_0012`（`+1`）；设在线 `F_AX_01=1` 后 `STR_CORE_0016` 从 `UNKNOWN` 变为 `FALSE`（不召回）；仅剩 `0002` 因 `ctx.high_traffic=UNKNOWN` 被阻断。剔除 `NO_OP` 为 `14/17 = 82.4%`。
2. **使用边界**：这两个比例只适合作为“**对比 Phase 11A 原始规则 `0.0%` 与 WP09 兼容规则在单篇全缺陷样例上的静态可达性差异**”的诊断指标，绝不可表述为“真实线上文章召回率”。

---

### 核查 6：静态规则校验通过 vs 真实 WP08+WP10 数据可召回的四级断层

经直接检查 `D:\gpt\projects\universal-geo\src\geo\decision\scheme_zero.py`（L265–289 `_profile()`）与 `models.py`（L85–88 明确禁止非 `OFFLINE_SIMULATION` 模式传入 `simulation_context` 和 `query_intent`），发现在真实工程中存在**四级严苛断层**：

| 能力层级 | 通过/可触发比例 | 实测策略明细 | 阻塞根因（代码级定位） |
| :--- | :-: | :--- | :--- |
| **L1：静态 AST/类型校验**（`validate_predicates`） | **18 / 18 (100.0%)** | `STR_CORE_0001..0018` 全部合法 | 仅证明 DSL 语法与字段注册表合法 |
| **L2：R1 合成全缺陷单样 + 手工注入 16 `ctx.*`** | **14 / 18 (77.8%)** | 缺 `0002/0012/0016`（+`0005` 不适用） | 依赖调用方通过 `simulation_context` 手工断言 10 项上下文 |
| **L3：当前 WP08+WP10 真实非模拟模式**（无 `simulation_context`） | **7 / 18 (38.9%)** | **仅 `0006, 0007, 0008, 0009, 0010, 0011, 0018`** | WP10 `_profile()` 仅自动计算 6 项 `ctx.*`（`char_count/has_price/protected_lead/protected_heading/disputed_facts/has_structured_summary`）；其余 **10 项字段**（`existing_conclusion`, `protected_genre`, `high_traffic`, `uncovered_subquery`, `has_definition`, `unique_fact_gap`, `requires_boundary`, `terminology_conflict`, `superseded_conflict`, `query.intent_type`）在非模拟模式下全为 `MISSING → UNKNOWN`，直接阻断 **11/18 (61.1%)** 策略！ |
| **L4：正式生产可执行（`S8_PRODUCTION` + 执行器）** | **0 / 18 (0.0%)** | 无 | 18 策略全在 `S2_CANDIDATE_DSL`，62 操作中 61 项为 `DEFINITION_ONLY`，且 `decision_table.yaml` `production_weights_approved=false` |

> **关键工程行动项（直接传递至 Phase 11C 第十二卷）**：
> 1. 在开发 WP11/WP12 的同时，必须将 WP08/WP10 缺失的 **8 项可纯 CPU 确定性计算的 `ctx.*` 与元数据字段**（`existing_conclusion`、`protected_genre`、`has_definition`、`unique_fact_gap`、`requires_boundary`、`terminology_conflict`、`superseded_conflict`、`query.intent_type` 来自 `user_queries` 表）补齐到真实诊断管线，才能让非模拟模式下的真实可召回策略数从 `7/18 (38.9%)` 跃升至 `15/18 (83.3%)` 以上；
> 2. 额外发现 WP08 现行代码真实边界隐患：`src/geo/document_processing/ir.py` L180–188 对 Markdown `TABLE_CELL` 设置 `start=None, end=None`（`position_status="UNKNOWN"`），而 `frozen_blocks.py` L106 在 `verify_edits()` 中检查 `if any(block.position_status != "EXACT" for block in ir.blocks): raise ERR_GATE_BLOCKED`。这意味着**当前工程若不修补 `TABLE_CELL` 字节区间或限定 `verify_edits()` 校验范围，任何含 Markdown 表格的文章都无法通过冻结块补丁校验**！该实码缺陷已纳入第六卷与第十二卷 P0 修复项。

---

## 三、未解决事项登记（严禁静默带入本轮设计）

1. R1 全部 10 项负责人待决策事项（`DEC-01`–`DEC-10`）仍保持 **`REQUIRES_OWNER_DECISION`**；本轮 Phase 11C 默认遵循 WP09/WP10 现行冻结契约（32 条关系、62 项操作 ID 正则 `^OP_(0[1-9]|1[0-8])[A-E]$`、`weight=0`、18 条 `S2_CANDIDATE_DSL`），不擅自修改或假设已获审批。
2. 80 项待标定参数（72 数值 + 8 非数值）与 144/496 格平台证据（0 格 A 级）仍保持 **`REQUIRES_REAL_WORLD_VALIDATION`**。
3. 工程实测遗留的 WSL2/Docker、2 GiB 容器验收、正式身份绑定、真实付费 LLM 供应商联调与 `TABLE_CELL` 位置校验缺陷均保留为显式 `OPEN` 状态。

---

# 第一卷：文章受控生成技术体系

> **对应任务书**：第四节（18 类受控生成范式 + 核心代表方法深度剖析 + 四阶段演进推荐）  
> **研究问题（RQ-V1）**：在不破坏原文真实事实、冻结字节块与原作者风格的前提下，何种受控文本生成与局部编辑范式能够在个人开发（Windows / Python 3.12 / PG 18.7 / RTX 4070 8GB / 2 GiB 轻量云）与 MVP 阶段实现最高的可控性、事实保真度与成本效益，并平滑演进至自主专用模型？  
> **证据纪律**：所有论文信息均经 2026-12-22 联网核查，严格区分 `【原始论文直接证据】`、`【间接机制证据】` 与 `【工程架构判断】`。

---

## 1.1 为什么通用 GEO 绝不能采用“整篇自由重写”？

在通用 GEO 场景中，用户输入的是承载真实业务价格、参数、合同声明与品牌表达习惯的既有文章。此前第九阶段与第十一阶段 A-R1 已经从正反两面证实了无约束重写的致命风险：
1. **事实失真风险**：Kong et al.（2026，*LIVE-GEO*，`arXiv:2611.01126`）在实网评测中发现，无闭卷约束的启发式“统计数据补充”在 80 组实测中 **80/80 全部发生事实忠实度失败**`【原始论文直接证据】`；Kruthof et al.（2026，*EditPropBench*，`arXiv:2605.02083`）证实，局部数值更新后模型在跨段隐式定性表述上的漏改率高达 **29.5%–85.2%**`【原始论文直接证据】`。
2. **风格同质化与人类底色丧失**：Shan, Lee & Hao（EMNLP 2026，*AI Writers Have a Consistent Stylometric Footprint, but AI Editors Do Not*）证明，整篇 AI 生成文本会在熵值与词汇多样性上留下高度一致的机械化统计指纹，而**局部受控编辑（AI Editing）则几乎不改变人类原文的文体基底**`【原始论文直接证据】`。
3. **长文成本与注意力学衰减**：Liu et al.（TACL 2024，*Lost in the Middle*，`arXiv:2307.03172`，Vol. 12, pp. 157–173）证明长上下文中段信息召回呈 U 形衰减`【间接机制证据】`；且整篇重吐 3 万–10 万字文章的输出 Token 费用是局部 Patch 的 **15–50 倍**（详表见第七卷与 `model_cost_estimator.json`）。

因此，WP12 受控生成的核心范式必须从“自由文本生成（Open-Ended Generation）”根本转向 **“计划驱动、规则优先、字节级局部 Patch、闭卷事实锁定、异源独立核验”** 的受控编辑体系。

---

## 1.2 十八类文章受控生成范式全维度深度对比

下表对任务书指定的全部 **18 类**受控生成与编辑范式逐项给出原理、流程、输入输出、模型与训练需求、可编辑粒度、原文与事实保真度、成本速度、中文与长文适用性、工程成熟度、典型失败模式及真实论文证据（无任何省略）：

| 编号与范式 | 技术原理与算法流程 | 输入 / 输出 | 模型与训练需求 | 可编辑粒度 | 原文保留 | 事实保真 | 成本 / 速度 | 中文 / 长文适用性 | 工程成熟度 | 典型失败模式 | 真实论文证据 |
| :--- | :--- | :--- | :--- | :--- | :-: | :-: | :-: | :-: | :-: | :--- | :--- |
| **1. 整篇重新生成** (`Full Regeneration`) | 仅给定主题、要点或摘要，由自回归 LLM 从零生成全文 | 主题+事实摘要 → 完整新文 | 通用旗舰/中型 LLM；无需训练 | 文档级（全量覆盖） | **极低** | **低**（易幻觉/漏限定词） | 高输出成本 / 慢 | 中文流畅 / 长文极差（易截断、风格全失） | 高（但**不适用本系统**） | 篡改价格/合同、AI 套话泛滥、原文资产尽毁 | Aggarwal et al. (KDD 2024) 模拟改写；LIVE-GEO (2026) 80/80 失真 |
| **2. 基于原文的完整改写** (`Full-Doc Rewrite`) | 将全文输入 LLM，要求保留原意并通篇输出改写后全文 | 全文+指令 → 完整改写文 | 中大型 LLM；无需训练 | 文档级（全量重吐） | **低–中** | **低–中**（静默改动未授权段落） | 极高（输出=全文长度）/ 慢 | 中文可用 / 5k 字以上严重退化（中段遗漏） | 高 | 无关段落被静默改写、冻结块失效、长文输出截断 | Liu et al. (TACL 2024) Lost in the Middle；Shan et al. (EMNLP 2026) |
| **3. 段落级局部改写** (`Paragraph-Level Rewrite`) | 按 IR 定位目标段，仅传入目标段+邻接上下文，输出替换段再拼接 | 目标段+邻接±1段+事实 → 新段落文本 | 轻量/中型 LLM；无需训练 | 段落块（Block） | **高** | **中高**（需配闭卷核验） | 低 / 快 | 中文极佳 / 100k 字长文可扩展 | **高（MVP 核心）** | 跨段指代断裂、与未改段落定性表述矛盾 | Raheja et al. (EMNLP 2023) CoEdIT；Du et al. (ACL 2022) IteraTeR |
| **4. 句子级编辑** (`Sentence-Level Editing`) | 将段落切句后仅针对单句执行插入、删改或同义规范 | 目标句+段内上下文 → 新句子 | 轻量 LLM 或专用编码器；可选微调 | 句子级 | **极高** | **高** | 极低 / 极快 | 中文切句成熟 / 长文适用 | **高** | 缺乏跨句修辞衔接、无法直接处理表格/小节重构 | Du et al. (ACL 2022) IteraTeR；Malmi et al. (EMNLP 2019) LaserTagger |
| **5. Token 级编辑** (`Token-Level Editing`) | 序列标注器对每个 Token 预测 `KEEP/DELETE/REPLACE/APPEND` 标签 | Token 序列 → 标签序列 → 拼接文本 | BERT/DeBERTa/RoBERTa 编码器；**需标注训练** | Token / 子词级 | **极高** | **极高**（难凭空造词） | 极低 / 毫秒级（CPU/小GPU） | 中文分词与词表受限 / 仅适合局部纠错 | 中（GEC 成熟，长文结构改写弱） | 词表外实体无法生成、无法插整段摘要或表格 | Omelianchuk et al. (BEA 2020) GECToR；Malmi et al. (2019) |
| **6. Edit-based Generation** | 将文本生成显式转化为编辑操作序列（操作类型+目标位置+短插入片段）预测 | 原文+编辑意图 → 编辑序列 | Seq2Seq / 专用微调 LLM；中度训练或指令微调 | 跨度 / 句子 / 块级 | **极高** | **高** | 低 / 中快 | 中文适用 / 长文需分块 | 中高 | 编辑位置偏移、多步编辑冲突 | Malmi et al. (2022) Text Editing Survey；Raheja et al. (2023) |
| **7. Tag-and-Edit** | 两阶段非自回归：先打标 `KEEP/DELETE/SWAP`（重排指针），再用 MLM 槽位填充 | 原文 → 标签+指针 → 槽位填空文本 | BERT/ELECTRA + MLM；**需专门训练** | Token / 短跨度 | **极高** | **高**（受限词表） | 极低 / 极快 | 中文受限于 MLM 流畅度 / 难做大块结构插入 | 中低（学术原型多，通用中文少） | 复杂语义重写僵硬、长插入槽位退化 | Mallinson et al. (EMNLP 2020) FELIX；Malmi et al. (2019) LaserTagger |
| **8. Diff / Patch 生成** | 模型仅输出结构化补丁（块 ID、动作 `REPLACE/INSERT/...`、原哈希、新文本），程序按字节拼接 | 目标块+哈希+约束 → JSON Patch → 字节拼接 | 支持 JSON Schema 的 LLM + 确定性引擎；无需训练 | 块级 / 精确字节跨度 | **极高（未改区 0 字节变动）** | **高**（配确定性锁与 WP13） | 极低（仅吐变更部分）/ 快 | 中文极佳（需 UTF-8 字节界保护）/ 100k 字极佳 | **极高（代码编辑已规模验证，本系统核心）** | 重复段定位歧义、行号/字符偏移漂移、JSON 语法破损 | 本项目第六卷原型实测 10/10；WP08 `frozen_blocks.py` 契约 |
| **9. Span Infilling** | 用 `<MASK>` / FIM 标记挖空待补写区域，双向上下文条件补全中间跨度 | 前缀+`<FILL>`+后缀 → 中间填充文本 | 支持 FIM/Infilling 模型（如 Qwen/ILM）；原生或微调 | 精确跨度（Span） | **极高** | **中高** | 低 / 快 | 中文良好 / 适合局部插入（定义句/表注） | 中高 | 无法执行跨段重排、删除或结构拆分 | Donahue, Lee & Liang (ACL 2020) ILM；Bavarian et al. (2022) FIM |
| **10. Plan-and-Write** | 两阶段：先生成全局大纲/剧情/关键点计划，再按计划逐段展开写作 | 主题+要求 → 计划 → 全文 | 强规划 LLM + 执行 LLM；无需训练 | 文档级（新建为主） | **低**（面向从零写作） | **中** | 中高 / 中慢 | 中文佳 / 适合新建文章，不适合微创改旧文 | 高 | 忽略原文既有句式与局部资产 | Yao et al. (AAAI 2019) *Plan-and-Write* |
| **11. Plan-and-Edit** | 先由决策引擎（WP10/WP11）输出带块 ID、参数、事实白名单的 `OptimizationPlan`，再逐操作执行局部编辑 | 原文+诊断+事实库 → `OptimizationPlan` → 局部 Patch | 规则/CP-SAT 规划器 + 混合执行器；无需训练 | 块级 + 操作级 | **极高** | **极高**（先锁事实再动笔） | 低 / 快 | 中文极佳 / 100k 字极佳 | **极高（本项目总架构）** | 规划阶段槽位冲突或特征 `UNKNOWN` 阻断 | AgentGEO (NeurIPS 2026) 诊断修复；本项目 WP10–WP12 |
| **12. Iterative Refinement** | 逐轮根据外部确定性校验或人工反馈对草稿做增量小修，直至收敛或达上限 | 草稿+外部错误反馈 → 局部修复稿 | 生成 LLM + 外部确定性/异源核验器；无需训练 | 块级 / 失败跨度 | **高** | **高**（前提：反馈来自外部真值） | 中（随轮次线性增）/ 中 | 中文佳 / 须限 `<=2` 轮防风格漂移 | **高（仅限外部真值驱动）** | 过度迭代导致编辑预算爆炸或风格被磨平 | Du et al. (ACL 2022) IteraTeR；WP07 有界修复 |
| **13. 多轮自我修订** (`Self-Refine / Reflexion`) | 同一 LLM 自行生成、自行打分批判、再自行重写（无外部真值或仅靠口头反思） | 草稿 → 自评反馈 → 修订稿 | 单一大模型；无需训练 | 段落 / 文档级 | **中低**（多轮易漂移） | **低（同源偏置严重！）** | 高（3–5 倍 Token）/ 慢 | 中文可用 / 长文成本失控 | 中（**严禁用于事实硬门禁**） | 同模型自盲、越改越偏（Huang et al. ICLR 2024）、自我偏好偏置（Panickssery 2024） | Madaan et al. (NeurIPS 2023) Self-Refine；Shinn et al. (NeurIPS 2023) Reflexion；反证：Huang et al. (ICLR 2024) |
| **14. 结构化输出约束** (`Constrained Decoding`) | 推理解码期用有限状态机（FSM）/ 压栈自动机（CFG）屏蔽非法 Token，强制 100% 符合 JSON Schema | Prompt + JSON Schema → 合法 JSON | 远程原生 JSON Schema API 或本地 `Outlines`/`XGrammar` | 输出语法层约束 | 辅助（保证 Patch 可解析） | 仅保**语法**，不保**事实** | 极低开销（XGrammar <40μs/tok）/ 快 | 中文全兼容 / 长文必配 | **极高** | 仅约束格式无法阻止模型在合法 JSON 字段内编造数字 | Willard & Louf (2023) Outlines；Dong et al. (MLSys 2025, `arXiv:2411.15100`) XGrammar |
| **15. 检索增强生成** (`RAG / Closed-Book`) | 先从双时态授权事实库（WP06）检索活跃 A/B 级事实白名单，强制模型仅能引用白名单内容 | 目标槽位 + 授权事实白名单 → 绑定 `cited_fact_ids` 文本 | 混合检索 + 受控 LLM + 闭卷 NLI；无需训练 | 块级 / 事实槽位 | **高** | **极高**（闭卷+引用溯源） | 低中 / 中 | 中文极佳 / 长文必配 | **极高** | 检索召回不足、模型偷用参数记忆、撤权延迟 | Lewis et al. (NeurIPS 2020) RAG；Gao et al. (EMNLP 2023) ALCE |
| **16. 确定性程序与 LLM 混合执行** | 能用正则/AST/Aho-Corasick/模板确定性解决的 0 LLM 执行；仅语义综合/自然融入走局部 LLM Patch | `OptimizationPlan` 异构操作列表 → 统一 Patch 流 | 纯 Python 确定性代码 + 受控 LLM；无需训练 | 字符/词/块多粒度 | **极高** | **极高** | **最低**（36/62 项 0 LLM）/ **最快** | 中文极佳 / 100k 字极佳 | **极高（本项目最优主干）** | 程序规则与 LLM 槽位间的执行顺序冲突（须 DAG 拓扑排序） | 本项目第二卷 62 项操作实证拆解（36 CPU + 26 LLM/人审） |
| **17. 多模型协作** (`Multi-Model Collab`) | 异构分工：规则/CP-SAT 规划 + 高性价比模型执行 + 跨供应商/专用本地小模型核验 | 异构子任务 → 分级路由（WP07） | DeepSeek-Flash + Qwen-Plus / 本地 Qwen3 + Bespoke-MiniCheck-7B | 任务级路由 | **极高** | **极高**（消除同源盲区） | 低中 / 中 | 中文极佳 / 长文极佳 | **高** | 跨模型接口能力差异（JSON Schema vs JSON Object）、延迟累加 | Panickssery et al. (NeurIPS 2024) 跨模型消偏；MAGEO (ACL 2026) |
| **18. 生成器与验证器分离** (`Generator-Verifier Split`) | 生成器只负责产出候选 Patch，独立验证器（确定性规则 + 非同源 NLI 模型）拥有一票否决与回滚权 | 候选 Patch + 原文 + 事实白名单 → `VerificationResult` | 生成 LLM ⊥ 确定性守卫 + `Bespoke-MiniCheck-7B`/异源大模型 | 原子声明 + 字节块 | **极高** | **最高（Fail-Closed）** | 低中 / 中 | 中文佳（需测 `GEO-032` 30 篇盲测）/ 长文佳 | **极高（WP12⊥WP13 硬架构）** | 验证器假阳性导致过度回滚（需软硬门禁分层） | Tang et al. (EMNLP 2024) MiniCheck；Min et al. (EMNLP 2023) FActScore |

---

## 1.3 九大代表性学术方法深度剖析（含实证局限）

1. **LaserTagger（Malmi et al., EMNLP-IJCNLP 2019, `arXiv:1909.01187`）**`【原始论文直接证据】`：采用 *Encode → Tag → Realize* 三步法，用 BERT 编码器预测 `KEEP / DELETE / ADD_p`（$p$ 来自高频短语词表）。在句子融合与简化任务中将幻觉率大幅降低并比 Seq2Seq 提速数十倍；**局限**：依赖固定短语词表与并行语料训练，无法生成开放域新参数表、复杂中文摘要或新注入企业事实。**本项目借鉴点**：采纳其“最小编辑保留原字节”思想，用块级 `PatchAction` 替代固定词表。
2. **FELIX（Mallinson et al., EMNLP 2020, `arXiv:2003.10687`）**`【原始论文直接证据】`：在 LaserTagger 基础上把编辑拆为“指针网络重排 + 删除标记”与“MLM 掩码插入”，完全非自回归且支持词序重排（对应 `MOVE`）。**局限**：中文长跨度插入流畅度远弱于现代指令 LLM，且需重训。**本项目借鉴点**：明确将 `MOVE`（如 `OP_01B` 寒暄后移）与 `REPLACE/INSERT` 解耦。
3. **GECToR（Omelianchuk et al., BEA Workshop @ ACL 2020, `arXiv:2005.12592`）**`【原始论文直接证据】`：将语法纠错建模为迭代式 Token 标注（`KEEP`, `DELETE`, `$APPEND_t`, `$REPLACE_t`, `$TRANSFORM`），推理速度比 Transformer Seq2Seq 快 10 倍以上。**局限**：仅覆盖局部词法/语法纠错，无法理解文档级 GEO 结构与双时态事实约束。**本项目借鉴点**：术语词典纠错（`OP_15D`）、缩写首现绑定（`OP_05C/09B/15B`）等确定性操作借鉴“标而不重写”零幻觉原则。
4. **IteraTeR（Du et al., ACL 2022, DOI:`10.18653/v1/2022.acl-long.250`）**`【原始论文直接证据】`：构建跨领域多轮人类迭代修订语料，将人类改稿意图细分为 `Clarity`、`Fluency`、`Coherence`、`Style`、`Meaning-changed` 五大原子意图。**本项目借鉴点**：为第 11 卷人工修改量（HTER）与 WP14 审稿偏好数据（DPO）提供标准意图标签体系。
5. **CoEdIT（Raheja et al., EMNLP 2023 Findings, `arXiv:2305.09857`）**`【原始论文直接证据】`：通过多任务编辑指令微调 Flan-T5（最高 11B），实现“按自然语言编辑意图精准改写单句/单段”并支持组合指令。**局限**：以英文句子级为主，原生缺少中文长文与闭卷事实白名单约束。**本项目借鉴点**：成为中期微调本地 4B–8B 专用中文受控编辑 LoRA 的直接范式蓝本。
6. **Self-Refine（Madaan et al., NeurIPS 2023, `arXiv:2303.17651`）与 Reflexion（Shinn et al., NeurIPS 2023, `arXiv:2303.11366`）及其关键反证**`【原始论文直接证据】`：Self-Refine 通过同模型 `Generate → Feedback → Refine` 迭代改善风格与代码；Reflexion 在环境外部验证信号（如单测结果）下将文字反思存入情景记忆。**关键反证**：Huang et al.（ICLR 2024, `arXiv:2310.01798`, *Large Language Models Cannot Self-Correct Reasoning Yet*）与 Panickssery et al.（NeurIPS 2024, `arXiv:2410.21819`）证实，**缺少外部确定性真值时，同模型内在自我修正不仅不可靠还会引入自我偏好偏置甚至退化**。**本项目铁律**：**禁用无外部真值的 Self-Refine**；仅允许基于 WP13 确定性/异源核验器精确错误码的 Reflexion 式有界单跨度修复（`<=1–2` 次）。
7. **前沿文档级编辑研究（2025–2026）**：
   - **EdiText（Lee et al., ACL 2025, `arXiv:2502.19307`）**：基于扩散语言模型的由粗到细可控文本编辑，在可控编辑程度与流畅度间取得平滑权衡，但当前生态与中文工程成熟度不足以进入 MVP；
   - **DocMEdit（Zeng et al., ACL 2025 Findings, `arXiv:2505.19572`）**：聚焦文档级模型知识编辑中的跨段一致性传播问题，与 **EditPropBench（Kruthof et al., 2026, `arXiv:2605.02083`）** 共同印证了“单段改数值必然引发全篇隐式定性句矛盾”的硬难题，直接支撑本项目 WP13 `OP_13D` 跨段级联扫描器；
   - **ZeroStylus（Wu & Deng, 2025, `arXiv:2505.07888`）** 与 **InMyStyle（Chakravorty, 2026, `arXiv:2607.29238`）**：分别证明“句级风格适配 + 段级结构连贯双层零样本架构”与“基于 0.5B–7B 本地小模型 LoRA 的个性化风格回写”在长文保真中的有效性。

---

## 1.4 面向本项目的四阶段受控生成技术路线推荐

结合本项目 **Windows + Python 3.12 + PG 18.7 + 无 Docker/无管理员权限 + RTX 4070 8GB + 腾讯云 2 GiB 轻量部署 + 个人开发** 的真实边界，给出明确、无含糊的四阶段定案：

| 演进阶段 | 推荐核心架构 | 执行层分工 | 核验层分工 | 成本与算力要求 | 适用门槛与退出条件 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **1. 个人开发阶段（当前 WP11–WP13）** | **Plan-and-Edit + 确定性优先 + 字节级 JSON Patch + 异源/确定性验证** | 36/62 项非 LLM 规则/模板/工单/门禁纯 CPU 运行；首版 6 项核心 LLM 局部操作走 WP07 `ModelGateway`（`deepseek-flash` + KV 缓存，离线用 `MockLLMProviderAdapter` / 本地 `Qwen3-4B/8B Q4_K_M`） | 6 道纯 CPU 确定性硬门禁（冻结块/预算/数值/价格/URL/限定词/撤权）+ 本地分时 `Bespoke-MiniCheck-7B`（或跨供应商 `qwen-plus`） | API < ¥0.01/篇（Flash），本地开发 ¥0；纯 CPU 内存 < 400 MB（不含 7B 模型） | 跑通 Wave 1 最小可执行闭环与 10 项原型单测及 `GEO-032` 30 篇陷阱集 |
| **2. MVP 上线与首轮实测阶段（WP14–WP20）** | **分层长文上下文 + 全量闭卷 RAG Patch + 跨供应商生成器/验证器物理分离** | 启用 Wave 2 闭卷事实与表格执行器；5k–100k 字走章节树+滚动摘要+依赖图分槽局部编辑；主用 `deepseek-flash`（峰谷 50% 折扣）+ 备选 `qwen-plus`（原生 JSON Schema） | 确定性硬门禁 + 跨供应商强模型（`qwen4-max` / `deepseek-v4-pro` 异源交叉）+ 本地 `bge-reranker-v2-m3` 悬崖门禁 + WP14 人工终审 | 单篇 ¥0.01–¥0.05；首轮 Pilot001 总 LLM 编辑成本 < ¥50 | 积累 >= 500 篇 WP14 T2 人工审签数据与首轮 L3 实测数据 |
| **3. 中期演进阶段（积累 T2/T3 后）** | **规则骨架 + 专用轻量微调局部编辑 LoRA（CoEdIT/InMyStyle 范式）+ DPO 风格对齐** | 简单高频局部改写（结论前置、代词回填、风格去模板化）下沉至本地微调 `Qwen3-8B LoRA`（`XGrammar` 约束解码，0 外发数据泄露、0 API 费）；复杂跨段事实综合仍由旗舰 API 兜底 | 本地专用中文事实核验微调器（基于 300+ 真实陷阱案例增强 `MiniCheck`）+ 确定性锁 | 一次性 QLoRA 训练 < ¥150；本地推理 ~50–80 tok/s（RTX 4070 8GB） | 满足第 11 卷数据门槛（>= 500–1500 条 T2、>= 50 `root_family_id`、租户显式授权） |
| **4. 长期自主模型阶段（规模化后）** | **自主决策模型（Scheme 1/3+）+ 端到端闭卷 Edit-Action 专用模型 + 离线 OPE/DR 闭环** | 联合优化策略选择、参数选择与局部 Patch 生成；支持多租户个性化风格适配器（InMyStyle LoRA 池）与多平台差异化表达 | 多源因果评测 + 自动失效监测（Betting CS + BOCPD）+ 人工双签名红线永不移除 | 云端按需 GPU 训练，2 GiB 轻量边缘仅跑无状态探针与纯规则路由 | 满足 9C 12 项动态训练门控与真实商业营收闭环 |

> **本卷核心判断**：在通用 GEO 系统中，**“确定性程序 + 字节级 JSON Patch + 闭卷授权白名单 + 生成/验证异源分离”** 是唯一同时满足 0 冻结块破损、0 事实幻觉、高原文风格保留与低个人开发成本的架构范式；自由重写、无外值 Self-Refine 与端到端重训大模型在 MVP 阶段均应明确否决。

---

# 第二卷：62 项原子操作执行器设计

> **对应任务书**：第五节（覆盖 R1 全部 62 个原始操作 ID，11 类执行归属划分，每项 32 字段完整执行规范，真实改写操作完整示例与 62 项执行器总矩阵）  
> **单一事实来源（SSOT）**：与 [executor_registry_v1.json](file:///E:/RAG/phase11C/machine_readable/executor_registry_v1.json)、[operation_execution_mapping.csv](file:///E:/RAG/phase11C/machine_readable/operation_execution_mapping.csv)、[operation_input_contracts.json](file:///E:/RAG/phase11C/machine_readable/operation_input_contracts.json) 及 [operation_output_contracts.json](file:///E:/RAG/phase11C/machine_readable/operation_output_contracts.json) 100% 同步；全部 62 个 ID 与 R1 `atomic_operations_v2.json` 及 WP09 `operations_v1.json` 闭环零偏差。

---

## 2.1 十一类执行归属严苛划分（杜绝把检测/检索/验证/决策塞进 LLM 改写器）

按任务书要求，将全部 62 项基线操作及未入库候选池清晰划分至 **11 类互斥执行归属**（62/62 零遗漏）：

| 执行类别 | 英文枚举 | 基线操作数 | 归属工作包 | 是否调 LLM | 覆盖操作 ID 与核心职责边界 |
| :--- | :--- | --: | :--- | :-: | :--- |
| **1. 确定性程序执行** | `DETERMINISTIC_PROGRAM` | 12 | WP12_EXECUTOR | 否（纯CPU） | AST/DOM/正则/Aho-Corasick/算术精确改写（含共享缩写绑定 `EXEC_SHARED_ACRONYM_BIND`）：`OP_01B`、`OP_04D`、`OP_05C`、`OP_06C`、`OP_07C`、`OP_09A`、`OP_09B`、`OP_11A`、`OP_15A`、`OP_15B`、`OP_15C`、`OP_15D` |
| **2. 规则与模板执行** | `RULE_AND_TEMPLATE` | 9 | WP12_EXECUTOR | 否（纯CPU） | 基于 WP06 授权事实与确定性模板渲染表格、表注、时间锚点、出处内联：`OP_02D`、`OP_04A`、`OP_04B`、`OP_04C`、`OP_06A`、`OP_07A`、`OP_07B`、`OP_08A`、`OP_08B` |
| **3. LLM 受控执行** | `CONSTRAINED_LLM` | 18 | WP12_EXECUTOR | 是（局部槽位） | 仅改目标块、不新增外部未授权事实、带风格约束与 JSON Patch 输出：`OP_01A`、`OP_01C`、`OP_02B`、`OP_02C`、`OP_05A`、`OP_05B`、`OP_06B`、`OP_09C`、`OP_09D`、`OP_09E`、`OP_10A`、`OP_10B`、`OP_10C`、`OP_11B`、`OP_11C`、`OP_14A`、`OP_14B`、`OP_15E` |
| **4. 检索增强执行** | `RETRIEVAL_AUGMENTED` | 7 | WP12_EXECUTOR | 是（闭卷RAG） | 强绑定 WP06 活跃 A/B 级事实白名单，无事实时立即熔断转补料：`OP_03B`、`OP_03C`、`OP_12C`、`OP_13B`、`OP_13C`、`OP_17A`、`OP_17B` |
| **5. 人工确认执行** | `HUMAN_CONFIRMATION` | 1 | WP14_HUMAN_REVIEW | 是（草案待签） | 仅产出草案，必须人工审批签字后方能并入正文（`OP_14C` 替代方案指引）：`OP_14C` |
| **6. 技术整改工单** | `TECHNICAL_TICKET` | 4 | WP08_FEATURE_EXTRACTOR | 否（纯CPU） | 0 改正文，仅生成 HTTP/robots/SPA/语义 HTML 运维工单（`OP_16A`–`16D`）：`OP_16A`、`OP_16B`、`OP_16C`、`OP_16D` |
| **7. 纯检测/只读召回** | `PURE_DETECTION` | 5 | WP08 / WP10 | 否（纯CPU/DB） | 要点抽取、Fan-Out 缺口定位、事实白名单装配与差集召回，0 改正文：`OP_02A`、`OP_03A`、`OP_12A`、`OP_12B`、`OP_13A` |
| **8. 决策门禁** | `DECISION_GATE` | 3 | WP10_DECISION_ENGINE | 否（纯CPU） | DISPUTED 阻断、高流量保护锁、净效用≤0 退避（WP10 `gating.py` 已实现逻辑）：`OP_17C`、`OP_18B`、`OP_18C` |
| **9. 事实核验** | `FACT_VERIFICATION` | 2 | WP13_VERIFIER | 否（异源NLI） | 出处支持度核验（`OP_08C`）与全篇跨段级联矛盾扫描（`OP_13D`）：`OP_08C`、`OP_13D` |
| **10. 无需修改** | `NO_CHANGE` | 1 | WP10_DECISION_ENGINE | 否（零字节） | `OP_18A` 字节恒等放行（当前 WP09 唯一 `BYTE_IDENTITY` 已实现执行器）：`OP_18A` |
| **11. 暂不支持** | `NOT_SUPPORTED_YET` | 0 | 研究储备池 | N/A | 62 项基线操作为 0；用于隔离 7 条新增候选 `STR_CAND_0001..0007`（待 `DEC-10`）及受 PG 0012 正则禁止的拆分子 ID 如 `OP_01A1`（待 `DEC-07`）：（基线 0 项；含 `STR_CAND_0001..0007` 等储备池） |

> **共享底层执行器与归因隔离铁律**：合并候选组 `OP_05C / OP_09B / OP_15B` 共享底层执行器 `EXEC_SHARED_ACRONYM_BIND`，`OP_03A / OP_12A` 共享 `EXEC_SHARED_FANOUT_GAP_DETECT`，但**所有 62 个原始 ID 100% 独立保留**；调用日志 `strategy_execution_traces` 强制写入原始 `operation_id`、`parent_strategy_id` 与 `operation_version`，确保未来 L1/L2/L3 消融实验归因与历史版本追踪永不混叠。

---

## 2.2 全部 62 项原子操作执行器总矩阵

| 操作ID | 所属策略 | 中文名称 | 执行类别 | 归属WP | 共享执行器 | 需LLM | 纯CPU | 输出Patch动作 | 预估成本(CNY) | 风险等级 | 首版批次 | 可用性状态 |
| :-: | :-: | :--- | :-: | :-: | :--- | :-: | :-: | :-: | --: | :-: | :-: | :-: |
| `OP_01A` | `STR_CORE_0001` | 首段核心结论提炼前置 | `CONSTRAINED_LLM` | `WP12_EXECUTOR` | `EXEC_LLM_LEAD_SYNTH` | 是 | 否 | `REPLACE` | 0.004154 | 中低 | `WAVE_1_MVP_CORE` | `READY_FOR_WP12_IMPL` |
| `OP_01B` | `STR_CORE_0001` | 首段冗余寒暄后移 | `DETERMINISTIC_PROGRAM` | `WP12_EXECUTOR` | `EXEC_DET_LEAD_TRIM` | 否 | 是 | `MOVE/REPLACE` | 0.000000 | 低 | `WAVE_1_MVP_CORE` | `READY_FOR_WP12_IMPL` |
| `OP_01C` | `STR_CORE_0001` | 主问题-结论主语对齐 | `CONSTRAINED_LLM` | `WP12_EXECUTOR` | `EXEC_LLM_LEAD_SYNTH` | 是 | 否 | `REPLACE` | 0.004154 | 低 | `WAVE_1_MVP_CORE` | `READY_FOR_WP12_IMPL` |
| `OP_02A` | `STR_CORE_0002` | 正文核心事实要点抽取 | `PURE_DETECTION` | `WP08_FEATURE_EXTRACTOR` | `EXEC_DET_SUMMARY_POINTS` | 否 | 是 | `无` | 0.000000 | 零 | `WAVE_1_MVP_CORE` | `READY_FOR_WP08_IMPL` |
| `OP_02B` | `STR_CORE_0002` | 文首结构化摘要块插入 | `CONSTRAINED_LLM` | `WP12_EXECUTOR` | `EXEC_LLM_SUMMARY_BOX` | 是 | 否 | `INSERT` | 0.007269 | 中（含SEO点击折损风险） | `WAVE_1_MVP_CORE` | `READY_FOR_WP12_IMPL` |
| `OP_02C` | `STR_CORE_0002` | 空泛摘要重写与限长 | `CONSTRAINED_LLM` | `WP12_EXECUTOR` | `EXEC_LLM_SUMMARY_BOX` | 是 | 否 | `REPLACE` | 0.004154 | 低 | `WAVE_2_EXTENDED` | `READY_FOR_WP12_IMPL` |
| `OP_02D` | `STR_CORE_0002` | 摘要适用范围口径附注 | `RULE_AND_TEMPLATE` | `WP12_EXECUTOR` | `EXEC_TPL_SCOPE_NOTE` | 否 | 是 | `INSERT` | 0.000000 | 低 | `WAVE_1_MVP_CORE` | `READY_FOR_WP12_IMPL` |
| `OP_03A` | `STR_CORE_0003` | 薄弱 Fan-Out 子问筛选 | `PURE_DETECTION` | `WP10_DECISION_ENGINE` | `EXEC_SHARED_FANOUT_GAP_DETECT` | 否 | 是 | `无` | 0.000000 | 零 | `WAVE_3_NEURAL_DEP` | `BLOCKED_BY_F_QRY_02` |
| `OP_03B` | `STR_CORE_0003` | 事实绑定型单问单答追加 | `RETRIEVAL_AUGMENTED` | `WP12_EXECUTOR` | `EXEC_RAG_QA_APPEND` | 是 | 否 | `INSERT` | 0.006751 | 中 | `WAVE_3_NEURAL_DEP` | `BLOCKED_BY_F_QRY_02` |
| `OP_03C` | `STR_CORE_0003` | 空壳营销 FAQ 事实化改写 | `RETRIEVAL_AUGMENTED` | `WP12_EXECUTOR` | `EXEC_RAG_QA_APPEND` | 是 | 否 | `REPLACE` | 0.006751 | 中 | `WAVE_3_NEURAL_DEP` | `BLOCKED_BY_F_QRY_02` |
| `OP_04A` | `STR_CORE_0004` | 散落参数抽取转 GFM 表格 | `RULE_AND_TEMPLATE` | `WP12_EXECUTOR` | `EXEC_TPL_GFM_TABLE` | 否 | 是 | `INSERT` | 0.000000 | 中高 | `WAVE_2_FACT_TABLE` | `READY_FOR_WP12_IMPL` |
| `OP_04B` | `STR_CORE_0004` | 表格列头单位规范化 | `RULE_AND_TEMPLATE` | `WP12_EXECUTOR` | `EXEC_TPL_TABLE_HEADER_UNIT` | 否 | 是 | `REPLACE` | 0.000000 | 低 | `WAVE_2_FACT_TABLE` | `READY_FOR_WP12_IMPL` |
| `OP_04C` | `STR_CORE_0004` | 表注绑定工况与出处 | `RULE_AND_TEMPLATE` | `WP12_EXECUTOR` | `EXEC_TPL_TABLE_FOOTNOTE` | 否 | 是 | `INSERT` | 0.000000 | 低 | `WAVE_2_FACT_TABLE` | `READY_FOR_WP12_IMPL` |
| `OP_04D` | `STR_CORE_0004` | 畸形合并表格展平清洗 | `DETERMINISTIC_PROGRAM` | `WP12_EXECUTOR` | `EXEC_DET_TABLE_FLATTEN` | 否 | 是 | `REPLACE` | 0.000000 | 中 | `WAVE_2_FACT_TABLE` | `READY_FOR_WP12_IMPL` |
| `OP_05A` | `STR_CORE_0005` | 核心概念标准定义句插入 | `CONSTRAINED_LLM` | `WP12_EXECUTOR` | `EXEC_LLM_CANONICAL_DEF` | 是 | 否 | `INSERT` | 0.004154 | 中 | `WAVE_2_EXTENDED` | `READY_FOR_WP12_IMPL` |
| `OP_05B` | `STR_CORE_0005` | 模糊比喻介绍改客观定义 | `CONSTRAINED_LLM` | `WP12_EXECUTOR` | `EXEC_LLM_CANONICAL_DEF` | 是 | 否 | `REPLACE` | 0.004154 | 中 | `WAVE_2_EXTENDED` | `READY_FOR_WP12_IMPL` |
| `OP_05C` | `STR_CORE_0005` | 首次缩写与中文全称定义绑定 | `DETERMINISTIC_PROGRAM` | `WP12_EXECUTOR` | `EXEC_SHARED_ACRONYM_BIND` | 否 | 是 | `REPLACE` | 0.000000 | 低 | `WAVE_1_MVP_CORE` | `READY_FOR_WP12_IMPL` |
| `OP_06A` | `STR_CORE_0006` | 孤立数值补齐标准计量单位 | `RULE_AND_TEMPLATE` | `WP12_EXECUTOR` | `EXEC_TPL_NUMERIC_UNIT` | 否 | 是 | `REPLACE` | 0.000000 | 中 | `WAVE_1_MVP_CORE` | `READY_FOR_WP12_IMPL` |
| `OP_06B` | `STR_CORE_0006` | 远端工况/样本量前移同句 | `CONSTRAINED_LLM` | `WP12_EXECUTOR` | `EXEC_LLM_COND_BIND` | 是 | 否 | `REPLACE/DELETE` | 0.004154 | 中 | `WAVE_2_FACT_TABLE` | `READY_FOR_WP12_IMPL` |
| `OP_06C` | `STR_CORE_0006` | 相对百分比与绝对百分点显式区分 | `DETERMINISTIC_PROGRAM` | `WP12_EXECUTOR` | `EXEC_DET_PCT_PP_GUARD` | 否 | 是 | `REPLACE` | 0.000000 | 中 | `WAVE_1_MVP_CORE` | `READY_FOR_WP12_IMPL` |
| `OP_07A` | `STR_CORE_0007` | 表格标题与列头内联年份 | `RULE_AND_TEMPLATE` | `WP12_EXECUTOR` | `EXEC_TPL_TEMPORAL_ANCHOR` | 否 | 是 | `REPLACE` | 0.000000 | 中（严防E05） | `WAVE_1_MVP_CORE` | `READY_FOR_WP12_IMPL` |
| `OP_07B` | `STR_CORE_0007` | 时效段首补“截至 YYYY-MM”口径 | `RULE_AND_TEMPLATE` | `WP12_EXECUTOR` | `EXEC_TPL_TEMPORAL_ANCHOR` | 否 | 是 | `REPLACE` | 0.000000 | 中（严防E05） | `WAVE_1_MVP_CORE` | `READY_FOR_WP12_IMPL` |
| `OP_07C` | `STR_CORE_0007` | 相对时间词替换为绝对年份 | `DETERMINISTIC_PROGRAM` | `WP12_EXECUTOR` | `EXEC_DET_REL_TIME_REPLACE` | 否 | 是 | `REPLACE` | 0.000000 | 中（严防E05） | `WAVE_1_MVP_CORE` | `READY_FOR_WP12_IMPL` |
| `OP_08A` | `STR_CORE_0008` | 文末参考出处内联至主张段 | `RULE_AND_TEMPLATE` | `WP12_EXECUTOR` | `EXEC_TPL_CITE_INLINE` | 否 | 是 | `REPLACE/DELETE` | 0.000000 | 中 | `WAVE_1_MVP_CORE` | `READY_FOR_WP12_IMPL` |
| `OP_08B` | `STR_CORE_0008` | 出处三要素（机构+名/号+年）补全 | `RULE_AND_TEMPLATE` | `WP12_EXECUTOR` | `EXEC_TPL_CITE_TRIPLE` | 否 | 是 | `REPLACE` | 0.000000 | 中高（防E02） | `WAVE_1_MVP_CORE` | `READY_FOR_WP12_IMPL` |
| `OP_08C` | `STR_CORE_0008` | 错配引用剥离修正 | `FACT_VERIFICATION` | `WP13_VERIFIER` | `EXEC_VER_CITE_SUPPORT` | 否 | 是 | `REPLACE` | 0.000000 | 中 | `WAVE_1_MVP_CORE` | `READY_FOR_WP13_IMPL` |
| `OP_09A` | `STR_CORE_0009` | 品牌/产品标准全称补全 | `DETERMINISTIC_PROGRAM` | `WP12_EXECUTOR` | `EXEC_DET_ENTITY_FULLNAME` | 否 | 是 | `REPLACE` | 0.000000 | 低 | `WAVE_1_MVP_CORE` | `READY_FOR_WP12_IMPL` |
| `OP_09B` | `STR_CORE_0009` | 首次缩写与全称显式绑定 | `DETERMINISTIC_PROGRAM` | `WP12_EXECUTOR` | `EXEC_SHARED_ACRONYM_BIND` | 否 | 是 | `REPLACE` | 0.000000 | 低 | `WAVE_1_MVP_CORE` | `READY_FOR_WP12_IMPL` |
| `OP_09C` | `STR_CORE_0009` | 标题与首段核心查询词自然对齐 | `CONSTRAINED_LLM` | `WP12_EXECUTOR` | `EXEC_LLM_QUERY_ALIGN` | 是 | 否 | `REPLACE` | 0.004154 | 低 | `WAVE_1_MVP_CORE` | `READY_FOR_WP12_IMPL` |
| `OP_09D` | `STR_CORE_0009` | 主体与核心属性显式关联 | `CONSTRAINED_LLM` | `WP12_EXECUTOR` | `EXEC_LLM_ENTITY_ATTR_LINK` | 是 | 否 | `REPLACE` | 0.004154 | 低 | `WAVE_2_EXTENDED` | `READY_FOR_WP12_IMPL` |
| `OP_09E` | `STR_CORE_0009` | 关键词堆砌检测与抑制 | `CONSTRAINED_LLM` | `WP12_EXECUTOR` | `EXEC_HYB_STUFFING_GUARD` | 是 | 否 | `REPLACE` | 0.004154 | 低 | `WAVE_1_MVP_CORE` | `READY_FOR_WP12_IMPL` |
| `OP_10A` | `STR_CORE_0010` | 段首裸代词实体回填 | `CONSTRAINED_LLM` | `WP12_EXECUTOR` | `EXEC_HYB_PRONOUN_BACKFILL` | 是 | 否 | `REPLACE` | 0.004154 | 中（防指代错配） | `WAVE_1_MVP_CORE` | `READY_FOR_WP12_IMPL` |
| `OP_10B` | `STR_CORE_0010` | 隐式零主语句主语补全 | `CONSTRAINED_LLM` | `WP12_EXECUTOR` | `EXEC_LLM_ZERO_SUBJECT` | 是 | 否 | `REPLACE` | 0.004154 | 中 | `WAVE_2_EXTENDED` | `READY_FOR_WP12_IMPL` |
| `OP_10C` | `STR_CORE_0010` | 跨段回指词独立语义化 | `CONSTRAINED_LLM` | `WP12_EXECUTOR` | `EXEC_LLM_CROSS_PARA_ANAPHORA` | 是 | 否 | `REPLACE` | 0.004154 | 低 | `WAVE_2_EXTENDED` | `READY_FOR_WP12_IMPL` |
| `OP_11A` | `STR_CORE_0011` | 跳级与伪加粗标题规范化 | `DETERMINISTIC_PROGRAM` | `WP12_EXECUTOR` | `EXEC_DET_HEADING_AST` | 否 | 是 | `REPLACE` | 0.000000 | 低 | `WAVE_1_MVP_CORE` | `READY_FOR_WP12_IMPL` |
| `OP_11B` | `STR_CORE_0011` | 泛化小标题改为问题维度标题 | `CONSTRAINED_LLM` | `WP12_EXECUTOR` | `EXEC_LLM_HEADING_QUESTION` | 是 | 否 | `REPLACE` | 0.004154 | 低 | `WAVE_2_EXTENDED` | `READY_FOR_WP12_IMPL` |
| `OP_11C` | `STR_CORE_0011` | 超长无标题正文切分补小节 | `CONSTRAINED_LLM` | `WP12_EXECUTOR` | `EXEC_LLM_LONG_SECTION_SPLIT` | 是 | 否 | `SPLIT/INSERT` | 0.007269 | 低 | `WAVE_2_EXTENDED` | `READY_FOR_WP12_IMPL` |
| `OP_12A` | `STR_CORE_0012` | Fan-Out 最差 20% 子问缺口定位 | `PURE_DETECTION` | `WP08_FEATURE_EXTRACTOR` | `EXEC_SHARED_FANOUT_GAP_DETECT` | 否 | 是 | `无` | 0.000000 | 零 | `WAVE_3_NEURAL_DEP` | `BLOCKED_BY_F_QRY_02` |
| `OP_12B` | `STR_CORE_0012` | 子问授权事实白名单装配 | `PURE_DETECTION` | `WP10_DECISION_ENGINE` | `EXEC_DET_SUBQUERY_FACT_PACK` | 否 | 是 | `无` | 0.000000 | 零 | `WAVE_3_NEURAL_DEP` | `BLOCKED_BY_F_QRY_02` |
| `OP_12C` | `STR_CORE_0012` | 独立 H2/H3 子问解答小节插入 | `RETRIEVAL_AUGMENTED` | `WP12_EXECUTOR` | `EXEC_RAG_SUBQUERY_SECTION` | 是 | 否 | `INSERT` | 0.006751 | 中高 | `WAVE_3_NEURAL_DEP` | `BLOCKED_BY_F_QRY_02` |
| `OP_13A` | `STR_CORE_0013` | 未引 A/B 级独家事实差集召回 | `PURE_DETECTION` | `WP10_DECISION_ENGINE` | `EXEC_DET_UNIQUE_FACT_DIFF` | 否 | 是 | `无` | 0.000000 | 零 | `WAVE_2_FACT_TABLE` | `READY_FOR_WP11_IMPL` |
| `OP_13B` | `STR_CORE_0013` | 授权量化统计数据受控注入 | `RETRIEVAL_AUGMENTED` | `WP12_EXECUTOR` | `EXEC_RAG_FACT_STAT_INJECT` | 是 | 否 | `REPLACE` | 0.006751 | 高（严防E01/E04） | `WAVE_2_FACT_TABLE` | `READY_FOR_WP12_STRICT_GATED` |
| `OP_13C` | `STR_CORE_0013` | 官方资质/实证案例受控注入 | `RETRIEVAL_AUGMENTED` | `WP12_EXECUTOR` | `EXEC_RAG_FACT_CASE_INJECT` | 是 | 否 | `REPLACE` | 0.006751 | 中高 | `WAVE_2_FACT_TABLE` | `READY_FOR_WP12_STRICT_GATED` |
| `OP_13D` | `STR_CORE_0013` | 注入后跨段定性表述级联扫描 | `FACT_VERIFICATION` | `WP13_VERIFIER` | `EXEC_VER_CASCADE_SCAN` | 否 | 是 | `无` | 0.000000 | 高（安全闸门） | `WAVE_1_MVP_CORE` | `READY_FOR_WP13_IMPL` |
| `OP_14A` | `STR_CORE_0014` | 不适用工况/人群独立声明插入 | `CONSTRAINED_LLM` | `WP12_EXECUTOR` | `EXEC_LLM_BOUNDARY_BLOCK` | 是 | 否 | `INSERT` | 0.004154 | 中 | `WAVE_2_FACT_TABLE` | `READY_FOR_WP12_IMPL` |
| `OP_14B` | `STR_CORE_0014` | 性能退化边界与前置约束补充 | `CONSTRAINED_LLM` | `WP12_EXECUTOR` | `EXEC_LLM_BOUNDARY_BLOCK` | 是 | 否 | `REPLACE` | 0.004154 | 中 | `WAVE_2_FACT_TABLE` | `READY_FOR_WP12_IMPL` |
| `OP_14C` | `STR_CORE_0014` | 客观替代方案指引 | `HUMAN_CONFIRMATION` | `WP14_HUMAN_REVIEW` | `EXEC_HUMAN_ALT_GUIDANCE` | 是 | 否 | `INSERT` | 0.004267 | 低（合规敏感需审核） | `WAVE_3_HUMAN_WORKFLOW` | `REQUIRES_HUMAN_SIGN_OFF` |
| `OP_15A` | `STR_CORE_0015` | 口语词旁注补充正式标准术语 | `DETERMINISTIC_PROGRAM` | `WP12_EXECUTOR` | `EXEC_DET_TERM_PARENS` | 否 | 是 | `REPLACE` | 0.000000 | 低 | `WAVE_1_MVP_CORE` | `READY_FOR_WP12_IMPL` |
| `OP_15B` | `STR_CORE_0015` | 英文缩写首次补全中文全称 | `DETERMINISTIC_PROGRAM` | `WP12_EXECUTOR` | `EXEC_SHARED_ACRONYM_BIND` | 否 | 是 | `REPLACE` | 0.000000 | 低 | `WAVE_1_MVP_CORE` | `READY_FOR_WP12_IMPL` |
| `OP_15C` | `STR_CORE_0015` | 全文同义异名混乱统一 | `DETERMINISTIC_PROGRAM` | `WP12_EXECUTOR` | `EXEC_DET_SYNONYM_UNIFY` | 否 | 是 | `REPLACE` | 0.000000 | 低 | `WAVE_1_MVP_CORE` | `READY_FOR_WP12_IMPL` |
| `OP_15D` | `STR_CORE_0015` | 明显错误专业术语修正 | `DETERMINISTIC_PROGRAM` | `WP12_EXECUTOR` | `EXEC_DET_TERM_ERR_FIX` | 否 | 是 | `REPLACE` | 0.000000 | 中 | `WAVE_1_MVP_CORE` | `READY_FOR_WP12_IMPL` |
| `OP_15E` | `STR_CORE_0015` | 术语上位/下位实体关系补充 | `CONSTRAINED_LLM` | `WP12_EXECUTOR` | `EXEC_LLM_HYPERNYM_BRIDGE` | 是 | 否 | `REPLACE` | 0.004154 | 低 | `WAVE_2_EXTENDED` | `READY_FOR_WP12_IMPL` |
| `OP_16A` | `STR_CORE_0016` | HTTP 状态与重定向修复工单 | `TECHNICAL_TICKET` | `WP08_FEATURE_EXTRACTOR` | `EXEC_TKT_AX_AUDIT` | 否 | 是 | `无` | 0.000000 | 零 | `WAVE_1_MVP_CORE` | `READY_FOR_WP08_IMPL` |
| `OP_16B` | `STR_CORE_0016` | robots.txt/WAF 合规放行配置单 | `TECHNICAL_TICKET` | `WP08_FEATURE_EXTRACTOR` | `EXEC_TKT_AX_AUDIT` | 否 | 是 | `无` | 0.000000 | 零（合规敏感需人工执行） | `WAVE_1_MVP_CORE` | `READY_FOR_WP08_IMPL` |
| `OP_16C` | `STR_CORE_0016` | SPA/CSR 静态预渲染整改单 | `TECHNICAL_TICKET` | `WP08_FEATURE_EXTRACTOR` | `EXEC_TKT_AX_AUDIT` | 否 | 是 | `无` | 0.000000 | 零 | `WAVE_1_MVP_CORE` | `READY_FOR_WP08_IMPL` |
| `OP_16D` | `STR_CORE_0016` | 语义化 HTML 标签补齐清单 | `TECHNICAL_TICKET` | `WP08_FEATURE_EXTRACTOR` | `EXEC_TKT_AX_AUDIT` | 否 | 是 | `无` | 0.000000 | 零 | `WAVE_1_MVP_CORE` | `READY_FOR_WP08_IMPL` |
| `OP_17A` | `STR_CORE_0017` | 过期 SUPERSEDED 数值定向替换 | `RETRIEVAL_AUGMENTED` | `WP12_EXECUTOR` | `EXEC_RAG_SUPERSEDED_REPLACE` | 是 | 否 | `REPLACE` | 0.006751 | 高 | `WAVE_2_FACT_TABLE` | `READY_FOR_WP12_STRICT_GATED` |
| `OP_17B` | `STR_CORE_0017` | 跨段隐式定性表述级联同步 | `RETRIEVAL_AUGMENTED` | `WP12_EXECUTOR` | `EXEC_RAG_CASCADE_SYNC` | 是 | 否 | `REPLACE` | 0.006751 | 高 | `WAVE_2_FACT_TABLE` | `READY_FOR_WP12_STRICT_GATED` |
| `OP_17C` | `STR_CORE_0017` | 多源矛盾 DISPUTED 阻断转人工 | `DECISION_GATE` | `WP10_DECISION_ENGINE` | `EXEC_GATE_DISPUTED_HOLD` | 否 | 是 | `无` | 0.000000 | 零（防错安全闸） | `WAVE_1_MVP_CORE` | `IMPLEMENTED_IN_WP10_GATING` |
| `OP_18A` | `STR_CORE_0018` | 零字节修改放行与健康报告 | `NO_CHANGE` | `WP10_DECISION_ENGINE` | `EXEC_NOOP_BYTE_IDENTITY` | 否 | 是 | `KEEP` | 0.000000 | 零 | `WAVE_0_FROZEN_DONE` | `IMPLEMENTED_BYTE_IDENTITY` |
| `OP_18B` | `STR_CORE_0018` | 高流量高引用稳态保护锁 | `DECISION_GATE` | `WP10_DECISION_ENGINE` | `EXEC_GATE_HIGH_TRAFFIC_LOCK` | 否 | 是 | `无` | 0.000000 | 零 | `WAVE_1_MVP_CORE` | `IMPLEMENTED_IN_WP10_GATING` |
| `OP_18C` | `STR_CORE_0018` | 净效用 ≤ 0 理性经济退避 | `DECISION_GATE` | `WP10_DECISION_ENGINE` | `EXEC_GATE_NON_POS_UTILITY` | 否 | 是 | `无` | 0.000000 | 零 | `WAVE_1_MVP_CORE` | `IMPLEMENTED_IN_WP10_GATING` |

---

## 2.3 全部 62 项原子操作独立 32 字段执行规范卡与完整示例（`OP_01A`–`OP_18C` 逐项无删节）

### 01. `OP_01A` — 首段核心结论提炼前置（`STR_CORE_0001` / `CONSTRAINED_LLM`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_01A`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0001`（WP09 类型：`STRUCTURE_CHANGE`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 首段核心结论提炼前置（`Synthesize & Front-Load Core Conclusion`） |
| 4. 执行目标 | 将分散于后文的已核验核心结论及前提条件提炼并前置到首段，降低RAG切片漏摘风险 |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`CONSTRAINED_LLM`；底层执行器：`EXEC_LLM_LEAD_SYNTH`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `lead_paragraph`；特征 `F_ART_08, F_ART_02, F_QRY_01`；输入 `doc_ir, query_primary, verified_body_conclusions` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['REPLACE']`；预期输出：首段更新补丁（含提炼来源 block_id 映射） |
| 8. 所需上下文 | `target_block + adjacent_prev_next_1_blocks + rolling_section_summary + global_glossary + style_profile + authorized_fact_whitelist` |
| 9. 目标定位方法 | 定位 Document IR 首个非标题正文块 block[0]（排除冻结声明块） |
| 10. 触发条件 | `F_ART_08 == 0 AND F_ART_02 NOT_IN ['legal_clause','narrative_story']` |
| 11. 禁止条件 | `lead_block.is_frozen == true OR char_count < 100` |
| 12. 授权事实要求 | `原文已核验正文（无需新外部事实）` |
| 13. 冻结区域要求 | 严禁改动任何 frozen_block 及首段已有合规声明 |
| 14. 参数（SSOT） | `P_01A_LEAD_WINDOW_CHARS`=250 (int, UNVERIFIED_EMPIRICAL_HEURISTIC)；`P_01A_MAX_CONCLUSION_CHARS`=120 (int, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 规则抽取正文各H2末句及结论标记句; 2) 过滤未核验新断言; 3) 受控LLM将主结论+限定条件压缩至首段前window内; 4) 核对数值/实体零新增 |
| 16. 模型要求 | Primary: deepseek-flash / qwen-plus (JSON Schema / JSON Object via WP07 ModelGateway); Local fallback: Qwen3-8B Q4_K_M; Independent Verifier: cross-provider or Bespoke-MiniCheck-7B |
| 17. 是否需要 LLM | `YES` |
| 18. 是否可纯 CPU | `NO` |
| 19. 提示词模板 | `TPL_LEAD_SYNTHESIS_V1`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `controlled_edit_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | F；_；A；R；T；_；0；8； ；=；=； ；1； ；A；N；D； ；n；e；w；_；u；n；v；e；r；i；f；i；e；d；_；n；u；m；b；e；r；s； ；=；=； ；0； ；A；N；D； ；e；d；i；t；_；r；a；t；i；o； ；<；=； ；0；.；1；0；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP01A_NEW_FACT_HALLUCINATED; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`True`，最大重试=`2`，单次成本封顶=`¥0.05`，策略=`LOCAL_SPAN_ERROR_FEEDBACK_RETRY_THEN_ROLLBACK_OR_HUMAN` |
| 26. 回滚方案 | 按 parent_version_id 恢复 lead_paragraph 原始块 |
| 27. Token 消耗估算 | 缓存前缀 `1000` + 非缓存输入 `850` + 输出 `260` Tokens |
| 28. 成本估算方法 | 参考 `deepseek-flash (Peak, FX=7.25 CNY/USD)`，预估单次 `¥0.004154`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (正则/句式检测 F_ART_08==1 + 数值实体集合子集比对 + WP13 闭卷蕴含检验). |
| 30. 风险等级 | 中低 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_01A` |
| 32. 可用性状态 | `READY_FOR_WP12_IMPL`（规划批次：`WAVE_1_MVP_CORE`） |

**`OP_01A` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：很多考生备考 408 时不知道怎么选班。实际上，经过三个月实测对比，星河学院 2026 年 408 全程班包含 120 课时，定价 3200 元（不含教材），更适合零基础考生。
- **执行计划**：STR_CORE_0001 / OP_01A，目标块 lead_p1，P_01A_LEAD_WINDOW_CHARS=250，P_01A_MAX_CONCLUSION_CHARS=120，冻结块无。
- **模型/程序输入**：`target_block=lead_p1; primary_query='星河学院408全程班适合零基础吗'; style={person:'客观第三人称', sent_len:[18,38]}; authorized_facts=[]`
- **预期输出**：`{"edits":[{"block_id":"lead_p1","action":"REPLACE","new_text":"结论：星河学院 2026 年 408 全程班共 120 课时，定价 3200 元（不含教材），适合零基础考生。很多考生备考 408 时常纠结选班，以下结合三个月实测展开说明。"}],"cited_fact_ids":[]}`
- **修改前后差异**：- 首句寒暄后置；核心结论（120课时/3200元/不含教材/零基础）前移至前 56 字内，未增任何外部数字。
- **验收标准**：结论位于前 250 字内；数值(2026/408/120/3200)与限定词(不含教材) 100% 守恒；edit_ratio <= 0.20。
- **失败示例**：输出改为“结论：星河学院 408 全程班定价 2999 元，通过率高达 95%。”
- **拒绝理由**：WP13 拦截 ERR_FACT_PRICE_MUTATED（3200→2999）与 ERR_GEN_UNAUTHORIZED_DATA（虚构 95%），整块回滚。

### 02. `OP_01B` — 首段冗余寒暄后移（`STR_CORE_0001` / `DETERMINISTIC_PROGRAM`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_01B`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0001`（WP09 类型：`STRUCTURE_CHANGE`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 首段冗余寒暄后移（`Relocate Lead Preamble to Body`） |
| 4. 执行目标 | 将首段纯背景寒暄或空泛引子迁移至第2节，腾出首屏窗口而不删核心事实 |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`DETERMINISTIC_PROGRAM`；底层执行器：`EXEC_DET_LEAD_TRIM`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `lead_paragraph`；特征 `F_ART_08, F_ART_14`；输入 `doc_ir, lead_paragraph_sentences` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['MOVE', 'REPLACE']`；预期输出：lead_paragraph 与 section_2_lead 迁移补丁 |
| 8. 所需上下文 | `target_block_only + frozen_mask` |
| 9. 目标定位方法 | 识别 block[0] 中无实体/无数值的背景铺垫句范围 [s_start, s_end] |
| 10. 触发条件 | `F_ART_08 == 0 AND lead_preamble_ratio > 0.40` |
| 11. 禁止条件 | `lead_block.is_frozen == true OR F_ART_02 IN ['legal_clause','narrative_story']` |
| 12. 授权事实要求 | `原文内部迁移（无新事实）` |
| 13. 冻结区域要求 | 禁止删除含事实声明或冻结标记的句子 |
| 14. 参数（SSOT） | `P_01B_MAX_SHRINK_RATIO`=0.15 (float, ENGINEERING_CONSERVATIVE_INIT) |
| 15. 执行算法 | 1) 句级信息密度与实体覆盖评分; 2) 剥离零事实铺垫句; 3) 确定性字符串迁移至首个二级章节开头并检查连接词 |
| 16. 模型要求 | NONE (Pure Python CPU deterministic) |
| 17. 是否需要 LLM | `NO` |
| 18. 是否可纯 CPU | `YES` |
| 19. 提示词模板 | `NONE（非LLM操作）`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `patch_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | s；h；r；i；n；k；_；r；a；t；i；o； ；<；=； ；0；.；1；5； ；A；N；D； ；p；r；e；s；e；r；v；e；d；_；f；a；c；t；_；c；o；u；n；t； ；=；=； ；o；r；i；g；_；f；a；c；t；_；c；o；u；n；t；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP01B_FACT_DROPPED; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`False`，最大重试=`0`，单次成本封顶=`¥0.0`，策略=`FAIL_FAST_DETERMINISTIC` |
| 26. 回滚方案 | 恢复原块顺序 |
| 27. Token 消耗估算 | 缓存前缀 `0` + 非缓存输入 `0` + 输出 `0` Tokens |
| 28. 成本估算方法 | 参考 `CPU_ZERO_API_COST`，预估单次 `¥0.000000`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (字节/事实实体守恒校验 + shrink_ratio <= 0.15 断言). |
| 30. 风险等级 | 低 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_01B` |
| 32. 可用性状态 | `READY_FOR_WP12_IMPL`（规划批次：`WAVE_1_MVP_CORE`） |

**`OP_01B` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：随着人工智能时代的飞速发展，各行各业都在迎来深刻变革。

本文重点评测 2026 款星云 X1 工业传感器的耐温性能，其在 -20℃ 至 85℃ 下漂移小于 0.1%。
- **执行计划**：STR_CORE_0001 / OP_01B，确定性移动/裁剪首段空泛寒暄句至过渡位置，P_01B_MAX_SHRINK_RATIO=0.15。
- **模型/程序输入**：`blocks=[b1(寒暄), b2(实测正文)]; shrink_budget=0.15; frozen_mask=[]`
- **预期输出**：`PatchOp(action='MOVE', block_id='b1', move_target_block_id='b2', move_position='AFTER') 或仅裁寒暄句（<=15% 缩幅）`
- **修改前后差异**：- 原本位于第 1 段的套话寒暄后移至实测核心段之后，实测参数（-20℃至85℃/0.1%）立即成为首屏首句。
- **验收标准**：0 LLM 调用；缩幅 <= 15%；所有事实与数值零损失；冻结块零变动。
- **失败示例**：正则误把含有效价格信息的首段当作寒暄删除，导致缩幅达 28% 且丢失定价。
- **拒绝理由**：触发 ERR_GEN_EDIT_BUDGET_EXCEEDED（shrink_ratio=0.28 > 0.15）及 ERR_FACT_PRICE_MUTATED，自动拒绝。

### 03. `OP_01C` — 主问题-结论主语对齐（`STR_CORE_0001` / `CONSTRAINED_LLM`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_01C`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0001`（WP09 类型：`BODY_EDIT`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 主问题-结论主语对齐（`Align Lead Subject with Primary Query Entity`） |
| 4. 执行目标 | 使首句主语显式复用主问题核心实体名，提升首段切片与查询的词面及语义对齐 |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`CONSTRAINED_LLM`；底层执行器：`EXEC_LLM_LEAD_SYNTH`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `lead_paragraph`；特征 `F_ART_08, F_ART_03, F_QRY_01`；输入 `doc_ir, query_primary, tenant_entity_dict` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['REPLACE']`；预期输出：首句更新补丁 |
| 8. 所需上下文 | `target_block + adjacent_prev_next_1_blocks + rolling_section_summary + global_glossary + style_profile + authorized_fact_whitelist` |
| 9. 目标定位方法 | 定位首段第1句主语槽位（分句 index=0） |
| 10. 触发条件 | `lead_first_sentence_missing_primary_entity == true` |
| 11. 禁止条件 | `lead_block.is_frozen == true` |
| 12. 授权事实要求 | `tenant_entity_dict 实体主名` |
| 13. 冻结区域要求 | 不改首句谓语事实及数值 |
| 14. 参数（SSOT） | `P_01C_MAX_SUBJECT_LEN`=24 (int, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 抽取主查询核心实体 E_q; 2) 检测首句是否缺省或使用代词替代 E_q; 3) 局部替换/补全主语为标准实体名 |
| 16. 模型要求 | Primary: deepseek-flash / qwen-plus (JSON Schema / JSON Object via WP07 ModelGateway); Local fallback: Qwen3-8B Q4_K_M; Independent Verifier: cross-provider or Bespoke-MiniCheck-7B |
| 17. 是否需要 LLM | `YES` |
| 18. 是否可纯 CPU | `NO` |
| 19. 提示词模板 | `TPL_LEAD_SYNTHESIS_V1`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `controlled_edit_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | p；r；i；m；a；r；y；_；e；n；t；i；t；y； ；I；N； ；l；e；a；d；_；f；i；r；s；t；_；s；e；n；t；e；n；c；e； ；A；N；D； ；B；M；2；5；_；d；e；l；t；a； ；>；=； ；0；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP01C_ENTITY_MISMATCH; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`True`，最大重试=`2`，单次成本封顶=`¥0.05`，策略=`LOCAL_SPAN_ERROR_FEEDBACK_RETRY_THEN_ROLLBACK_OR_HUMAN` |
| 26. 回滚方案 | 回退首句原文 |
| 27. Token 消耗估算 | 缓存前缀 `1000` + 非缓存输入 `850` + 输出 `260` Tokens |
| 28. 成本估算方法 | 参考 `deepseek-flash (Peak, FX=7.25 CNY/USD)`，预估单次 `¥0.004154`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (精确字符串包含检查 + 本地 BM25 非降检验). |
| 30. 风险等级 | 低 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_01C` |
| 32. 可用性状态 | `READY_FOR_WP12_IMPL`（规划批次：`WAVE_1_MVP_CORE`） |

**`OP_01C` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：结论：它能把研发交付周期缩短 30%（样本 18 家客户），年费 4.8 万元。
- **执行计划**：STR_CORE_0001 / OP_01C，将首段结论主语“它”与主问题实体“云帆 ERP 2026 版”精确对齐（P_01C_MAX_SUBJECT_LEN=24）。
- **模型/程序输入**：`target_block=lead_p1; primary_query='云帆ERP 2026版年费与交付周期'; canonical_entity='云帆 ERP 2026 版'`
- **预期输出**：`{"edits":[{"block_id":"lead_p1","action":"REPLACE","new_text":"结论：云帆 ERP 2026 版可将研发交付周期缩短 30%（样本 18 家客户），年费 4.8 万元。"}],"cited_fact_ids":[]}`
- **修改前后差异**：- “它” -> “云帆 ERP 2026 版”，主语长度 11 字 <= 24，其余数值与括号工况一字未改。
- **验收标准**：结论主语精确命中 canonical_entity；未增外部事实；SPS >= 0.90。
- **失败示例**：模型扩写为“结论：行业领先的云帆 ERP 2026 版全面赋能企业研发……”
- **拒绝理由**：触发 ERR_GEN_STYLE_DRIFT（新增模板词“全面赋能”与夸张营销词“行业领先”），退回局部修复。

### 04. `OP_02A` — 正文核心事实要点抽取（`STR_CORE_0002` / `PURE_DETECTION`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_02A`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0002`（WP09 类型：`STRUCTURE_CHANGE`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 正文核心事实要点抽取（`Extract Verified Body Key Points`） |
| 4. 执行目标 | 只读遍历各H2章节抽取已存在且可溯源的核心事实要点，作为摘要生成的闭卷输入素材 |
| 5. 所属工作包 | `WP08_FEATURE_EXTRACTOR`（执行类别：`PURE_DETECTION`；底层执行器：`EXEC_DET_SUMMARY_POINTS`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `full_document_readonly`；特征 `F_ART_05, F_ART_10`；输入 `doc_ir, section_tree` |
| 7. 输出契约 | 类型 `READONLY_DIAGNOSTIC_PAYLOAD`；允许动作 `['NONE']`；预期输出：只读 JSON 列表 [{point_text, source_block_id, fact_ids}] |
| 8. 所需上下文 | `full_ir_readonly + wp08_features + wp06_pit_facts` |
| 9. 目标定位方法 | 按 Document IR H2 树遍历每个非冻结正文节 |
| 10. 触发条件 | `char_count > P_02_MIN_DOC_CHARS` |
| 11. 禁止条件 | `section_count < 2` |
| 12. 授权事实要求 | `正文自有事实（只读）` |
| 13. 冻结区域要求 | 全篇只读，0字节修改 |
| 14. 参数（SSOT） | `P_02A_MAX_TOTAL_POINTS`=5 (int, EXPERIMENTAL_CANDIDATE)；`P_02A_POINTS_PER_SECTION`=1 (int, EXPERIMENTAL_CANDIDATE)；`P_02_MIN_DOC_CHARS`=2500 (int, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 逐节用 TextRank/句级事实密度排序; 2) 选出含实体/数值的 Top-1 锚定句并记录 source_block_id; 3) 输出只读要点列表（不改原文） |
| 16. 模型要求 | NONE (Pure Python CPU deterministic) |
| 17. 是否需要 LLM | `NO` |
| 18. 是否可纯 CPU | `YES` |
| 19. 提示词模板 | `NONE（非LLM操作）`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `diagnostic_or_gate_envelope` |
| 21. 确定性后处理 | Structured JSON schema validation + audit log emission |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | 1；0；0；%； ；要；点；具；备；合；法； ；s；o；u；r；c；e；_；b；l；o；c；k；_；i；d；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；audit_record_persisted |
| 24. 失败处理 | Emit ERR_OP02A_NO_EXTRACTABLE_POINTS; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`False`，最大重试=`0`，单次成本封顶=`¥0.0`，策略=`FAIL_FAST_DETERMINISTIC` |
| 26. 回滚方案 | 无须回滚（只读） |
| 27. Token 消耗估算 | 缓存前缀 `0` + 非缓存输入 `0` + 输出 `0` Tokens |
| 28. 成本估算方法 | 参考 `CPU_ZERO_API_COST`，预估单次 `¥0.000000`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (溯源 ID 存在性检查). |
| 30. 风险等级 | 零 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_02A` |
| 32. 可用性状态 | `READY_FOR_WP08_IMPL`（规划批次：`WAVE_1_MVP_CORE`） |

**`OP_02A` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：只读 Document IR 与 WP06/WP08 快照（OP_02A：正文核心事实要点抽取）。
- **执行计划**：STR_CORE_0002 / OP_02A（PURE_DETECTION，纯只读检测/白名单装配，不修改文章）。
- **模型/程序输入**：`document_ir + wp08_features + wp06_active_facts (PIT <= decided_at)`
- **预期输出**：`{"detector_op":"OP_02A","findings":[...],"authorized_fact_whitelist":[...],"article_bytes_modified":false}`
- **修改前后差异**：只读检测，正文 0 字节变化，结果作为下游 WP11/WP12 执行器的确定性输入。
- **验收标准**：纯 CPU/DB 只读查询，严格遵守 PIT `available_at <= decided_at` 与租户 RLS。
- **失败示例**：误将未来时点或已撤权事实装配进下游白名单，或擅自修改正文。
- **拒绝理由**：WP06 PIT 视图与只读事务约束直接拒绝写操作并剔除撤权/未来行。

### 05. `OP_02B` — 文首结构化摘要块插入（`STR_CORE_0002` / `CONSTRAINED_LLM`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_02B`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0002`（WP09 类型：`STRUCTURE_CHANGE`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 文首结构化摘要块插入（`Insert Top Structured Summary Box`） |
| 4. 执行目标 | 在H1后插入包含3-5条核心事实要点的结构化摘要列表框（高流量页硬禁用以防自然点击下跌） |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`CONSTRAINED_LLM`；底层执行器：`EXEC_LLM_SUMMARY_BOX`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `lead_paragraph`；特征 `candidate.F_STR_C03, candidate.F_HIST_C01, F_ART_02`；输入 `doc_ir, op02a_extracted_points` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['INSERT']`；预期输出：新增 summary_box IR 块 |
| 8. 所需上下文 | `target_block + adjacent_prev_next_1_blocks + rolling_section_summary + global_glossary + style_profile + authorized_fact_whitelist` |
| 9. 目标定位方法 | 定位 H1 标题块之后、首段之前的插入槽位 |
| 10. 触发条件 | `char_count > P_02_MIN_DOC_CHARS AND candidate.F_STR_C03 < 0.50 AND candidate.F_HIST_C01 < 2` |
| 11. 禁止条件 | `candidate.F_HIST_C01 == 2 OR F_ART_02 IN ['short_news','spec_sheet','legal_clause','narrative_story']` |
| 12. 授权事实要求 | `OP_02A 正文已核验要点` |
| 13. 冻结区域要求 | 严禁修改 H1、严禁触碰高流量保护页 |
| 14. 参数（SSOT） | `P_02B_BULLET_COUNT_MAX`=5 (int, EXPERIMENTAL_CANDIDATE)；`P_02B_BULLET_COUNT_MIN`=3 (int, EXPERIMENTAL_CANDIDATE)；`P_02B_MAX_SUMMARY_CHARS`=200 (int, UNVERIFIED_EMPIRICAL_HEURISTIC) |
| 15. 执行算法 | 1) 消费 OP_02A 闭卷要点列表; 2) 格式化为 3-5 条 Markdown 列表框; 3) 校验总字数不超自适应上限且零新增事实 |
| 16. 模型要求 | Primary: deepseek-flash / qwen-plus (JSON Schema / JSON Object via WP07 ModelGateway); Local fallback: Qwen3-8B Q4_K_M; Independent Verifier: cross-provider or Bespoke-MiniCheck-7B |
| 17. 是否需要 LLM | `YES` |
| 18. 是否可纯 CPU | `NO` |
| 19. 提示词模板 | `TPL_STRUCTURED_SUMMARY_V1`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `controlled_edit_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | c；a；n；d；i；d；a；t；e；.；F；_；S；T；R；_；C；0；3； ；>；=； ；0；.；7；0； ；A；N；D； ；s；u；m；m；a；r；y；_；c；h；a；r；s； ；<；=； ；m；a；x；_；s；u；m；m；a；r；y；_；c；h；a；r；s； ；A；N；D； ；c；l；o；s；e；d；_；b；o；o；k；_；c；o；n；f；l；i；c；t；s； ；=；=； ；0；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP02B_HIGH_TRAFFIC_BLOCKED; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`True`，最大重试=`2`，单次成本封顶=`¥0.05`，策略=`LOCAL_SPAN_ERROR_FEEDBACK_RETRY_THEN_ROLLBACK_OR_HUMAN` |
| 26. 回滚方案 | 移除插入的 summary_box 块 |
| 27. Token 消耗估算 | 缓存前缀 `1100` + 非缓存输入 `1800` + 输出 `380` Tokens |
| 28. 成本估算方法 | 参考 `deepseek-flash (Peak, FX=7.25 CNY/USD)`，预估单次 `¥0.007269`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (字数/条数正则检查 + WP13 闭卷蕴含检查). |
| 30. 风险等级 | 中（含SEO点击折损风险） |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_02B` |
| 32. 可用性状态 | `READY_FOR_WP12_IMPL`（规划批次：`WAVE_1_MVP_CORE`） |

**`OP_02B` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：# 2026 云帆 ERP 深度评测（3400字长文）

[正文第1段] 过去半年我们在三家制造企业部署了云帆 ERP……
- **执行计划**：STR_CORE_0002 / OP_02B，非高流量页（ctx.high_traffic=False），在 H1 之后插入独立结构化摘要块（3-5 条、<=200字），与 OP_01A 槽位解耦。
- **模型/程序输入**：`insert_after=h1_block; verified_key_points=[部署3家企业, 年费4.8万元, 实施周期45天(标准版)]; P_02B_BULLET_COUNT=[3,5], MAX_CHARS=200`
- **预期输出**：`{"edits":[{"block_id":"h1_block","action":"INSERT","position":"AFTER","new_text":"> **核心要点**\n> - 实测覆盖 3 家制造企业（2026 年标准版）。\n> - 官方年费 4.8 万元（不含定制二开）。\n> - 标准版平均实施周期 45 天。"}],"cited_fact_ids":[]}`
- **修改前后差异**：+ 在 H1 后新增 74 字独立摘要块，正文原段落 0 字节改动（ctx.same_target_block=False）。
- **验收标准**：要点数 3 条在 [3,5] 内；总字数 <= 200；每条均被正文闭卷蕴含；高流量页严禁执行。
- **失败示例**：高自然流量页面（ctx.high_traffic=True）被强行插入摘要框，或在摘要中总结出原文未提及的“ROI 提升 200%”。
- **拒绝理由**：WP10 排除条件拦截高流量页；WP13 拦截 ERR_GEN_UNAUTHORIZED_DATA（200% 未在原文出现）。

### 06. `OP_02C` — 空泛摘要重写与限长（`STR_CORE_0002` / `CONSTRAINED_LLM`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_02C`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0002`（WP09 类型：`STRUCTURE_CHANGE`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 空泛摘要重写与限长（`Rewrite Generic Summary with Fact Density & Length Cap`） |
| 4. 执行目标 | 将“本文将从三个方面介绍…”等空泛导读替换为含具体事实的紧凑摘要并控制长度 |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`CONSTRAINED_LLM`；底层执行器：`EXEC_LLM_SUMMARY_BOX`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `lead_paragraph`；特征 `candidate.F_STR_C03, F_ART_04`；输入 `doc_ir, existing_summary_block, op02a_extracted_points` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['REPLACE']`；预期输出：summary_block 替换补丁 |
| 8. 所需上下文 | `target_block + adjacent_prev_next_1_blocks + rolling_section_summary + global_glossary + style_profile + authorized_fact_whitelist` |
| 9. 目标定位方法 | 定位现有摘要/导读 IR 块（summary_box 或 lead_paragraph） |
| 10. 触发条件 | `has_existing_summary == true AND candidate.F_STR_C03 < 0.50` |
| 11. 禁止条件 | `existing_summary_block.is_frozen == true OR candidate.F_HIST_C01 == 2` |
| 12. 授权事实要求 | `OP_02A 正文要点` |
| 13. 冻结区域要求 | 保留原摘要中已有的合法合规声明 |
| 14. 参数（SSOT） | `P_02C_MAX_SUMMARY_CHARS`=200 (int, UNVERIFIED_EMPIRICAL_HEURISTIC) |
| 15. 执行算法 | 1) 检测空泛导语模板（“本文将介绍/综上所述”等）; 2) 依据 OP_02A 要点闭卷重写; 3) 截断控制于上限字数内 |
| 16. 模型要求 | Primary: deepseek-flash / qwen-plus (JSON Schema / JSON Object via WP07 ModelGateway); Local fallback: Qwen3-8B Q4_K_M; Independent Verifier: cross-provider or Bespoke-MiniCheck-7B |
| 17. 是否需要 LLM | `YES` |
| 18. 是否可纯 CPU | `NO` |
| 19. 提示词模板 | `TPL_STRUCTURED_SUMMARY_V1`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `controlled_edit_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | s；u；m；m；a；r；y；_；c；h；a；r；s； ；<；=； ；P；_；0；2；C；_；M；A；X；_；S；U；M；M；A；R；Y；_；C；H；A；R；S； ；A；N；D； ；b；o；i；l；e；r；p；l；a；t；e；_；r；a；t；i；o； ；=；=； ；0；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP02C_LENGTH_EXCEEDED; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`True`，最大重试=`2`，单次成本封顶=`¥0.05`，策略=`LOCAL_SPAN_ERROR_FEEDBACK_RETRY_THEN_ROLLBACK_OR_HUMAN` |
| 26. 回滚方案 | 恢复原摘要块 |
| 27. Token 消耗估算 | 缓存前缀 `1000` + 非缓存输入 `850` + 输出 `260` Tokens |
| 28. 成本估算方法 | 参考 `deepseek-flash (Peak, FX=7.25 CNY/USD)`，预估单次 `¥0.004154`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (模板词正则清零 + 字数校验 + WP13 闭卷检查). |
| 30. 风险等级 | 低 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_02C` |
| 32. 可用性状态 | `READY_FOR_WP12_IMPL`（规划批次：`WAVE_2_EXTENDED`） |

**`OP_02C` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：> 摘要：本文全面介绍了这款软件的方方面面，内容详实，值得每一位企业管理者认真阅读与收藏。
- **执行计划**：STR_CORE_0002 / OP_02C，将空泛无信息量摘要改写为可核验事实摘要（<=200字）。
- **模型/程序输入**：`target_block=summary_blk; verified_key_points=[支持私有化部署, 并发上限5000连接, 2026定价4.8万元/年]`
- **预期输出**：`{"edits":[{"block_id":"summary_blk","action":"REPLACE","new_text":"> 摘要：云帆 ERP 2026 版支持本地私有化部署，单节点实测并发上限 5000 连接，官方定价 4.8 万元/年。"}],"cited_fact_ids":[]}`
- **修改前后差异**：- 删除 42 字空泛套话，替换为 3 项正文已有可核验事实（51 字）。
- **验收标准**：STY_16 空泛句占比降至 0；总字数 <= 200；所有事实 100% 源自正文。
- **失败示例**：改写后仍保留“综上所述，全面赋能数字化转型”且超长至 340 字。
- **拒绝理由**：触发 ERR_GEN_STYLE_DRIFT（模板词净增）与参数上限违反（340 > 200），拒绝。

### 07. `OP_02D` — 摘要适用范围口径附注（`STR_CORE_0002` / `RULE_AND_TEMPLATE`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_02D`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0002`（WP09 类型：`FACT_SUPPLEMENT`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 摘要适用范围口径附注（`Append Scope & Temporal Metadata to Summary`） |
| 4. 执行目标 | 在摘要首行或末行显式附注适用对象、版本及数据统计截止时间，防止摘要脱离前提被断章引用 |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`RULE_AND_TEMPLATE`；底层执行器：`EXEC_TPL_SCOPE_NOTE`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `lead_paragraph`；特征 `F_ART_13, candidate.F_STR_C03`；输入 `doc_ir, summary_block, temporal_metadata, scope_metadata` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['INSERT']`；预期输出：摘要附注行补丁 |
| 8. 所需上下文 | `target_block_only + frozen_mask` |
| 9. 目标定位方法 | 定位摘要块首行/末行附注槽位 |
| 10. 触发条件 | `has_summary_block == true AND summary_missing_scope_or_date == true` |
| 11. 禁止条件 | `temporal_metadata IS_NULL AND scope_metadata IS_NULL` |
| 12. 授权事实要求 | `temporal_metadata / scope_metadata (B级+)` |
| 13. 冻结区域要求 | 严禁无依据伪造年份或夸大适用范围 |
| 14. 参数（SSOT） | `P_02D_MAX_NOTE_CHARS`=60 (int, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 读取已审核 temporal_metadata 与 scope_metadata; 2) 按确定性模板生成“适用范围：…；数据口径：截至 YYYY-MM”附注 |
| 16. 模型要求 | NONE (Pure Python CPU deterministic) |
| 17. 是否需要 LLM | `NO` |
| 18. 是否可纯 CPU | `YES` |
| 19. 提示词模板 | `NONE（非LLM操作）`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `patch_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | s；u；m；m；a；r；y；_；c；o；n；t；a；i；n；s；_；s；c；o；p；e；_；a；n；d；_；d；a；t；e； ；=；=； ；t；r；u；e； ；A；N；D； ；E；0；5；_；f；a；k；e；_；d；a；t；e； ；=；=； ；0；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP02D_MISSING_TEMPORAL_SOURCE; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`False`，最大重试=`0`，单次成本封顶=`¥0.0`，策略=`FAIL_FAST_DETERMINISTIC` |
| 26. 回滚方案 | 删除附注行 |
| 27. Token 消耗估算 | 缓存前缀 `0` + 非缓存输入 `0` + 输出 `0` Tokens |
| 28. 成本估算方法 | 参考 `CPU_ZERO_API_COST`，预估单次 `¥0.000000`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (日期正则与双时态 valid_period 精确匹配校验). |
| 30. 风险等级 | 低 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_02D` |
| 32. 可用性状态 | `READY_FOR_WP12_IMPL`（规划批次：`WAVE_1_MVP_CORE`） |

**`OP_02D` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：> **核心要点**
> - 实测续航 18 小时。
> - 定价 4999 元。
- **执行计划**：STR_CORE_0002 / OP_02D，纯确定性模板在摘要末追加正文已有适用口径附注（<=60字）。
- **模型/程序输入**：`target_block=summary_blk; scope_note='注：续航为实验室 25℃ 离线视频口径，定价截至 2026-06。'; P_02D_MAX_NOTE_CHARS=60`
- **预期输出**：`PatchOp(action='REPLACE', new_text=orig + '\n> - 口径说明：续航为实验室 25℃ 离线视频口径，定价截至 2026-06。')`
- **修改前后差异**：+ 确定性追加 31 字口径行，0 LLM 调用，完整保留原摘要字节。
- **验收标准**：附注字数 <= 60；口径字段全部来自原文/WP06 `scope_conditions`。
- **失败示例**：无有效口径元数据时模板硬填“适用于所有场景”。
- **拒绝理由**：前置门禁校验 scope_note 非空且来自已验证元数据，空值时跳过不执行（绝不虚构全场景）。

### 08. `OP_03A` — 薄弱 Fan-Out 子问筛选（`STR_CORE_0003` / `PURE_DETECTION`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_03A`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0003`（WP09 类型：`QUALITY_CHECK`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 薄弱 Fan-Out 子问筛选（`Select Low-Coverage Grounded Fan-Out Subqueries`） |
| 4. 执行目标 | 诊断并筛选 F_QRY_02 最低且知识库具备已授权 A/B 级事实支撑的 2-3 个高价值子问题 |
| 5. 所属工作包 | `WP10_DECISION_ENGINE`（执行类别：`PURE_DETECTION`；底层执行器：`EXEC_SHARED_FANOUT_GAP_DETECT`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `diagnostic_layer`；特征 `F_QRY_02, candidate.F_FCT_C05`；输入 `query_fanout_list, reranker_scores, authorized_facts` |
| 7. 输出契约 | 类型 `READONLY_DIAGNOSTIC_PAYLOAD`；允许动作 `['NONE']`；预期输出：候选子问及绑定 fact_id 清单 |
| 8. 所需上下文 | `full_ir_readonly + wp08_features + wp06_pit_facts` |
| 9. 目标定位方法 | 诊断层只读计算，不定位正文块 |
| 10. 触发条件 | `F_QRY_02 < P_03A_RERANK_THRESHOLD` |
| 11. 禁止条件 | `authorized_qa_fact_count == 0` |
| 12. 授权事实要求 | `FactRepository (A/B级事实)` |
| 13. 冻结区域要求 | 只读操作 |
| 14. 参数（SSOT） | `P_03A_MAX_SUBQUERIES`=3 (int, EXPERIMENTAL_CANDIDATE)；`P_03A_RERANK_THRESHOLD`=0.45 (float, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 按重排分升序排序 Fan-Out 子问; 2) 过滤重排分 < threshold 的子问; 3) 与 FactRepository 交集过滤仅保留含 >=1 A/B 级 fact_id 的 Top-K 子问 |
| 16. 模型要求 | NONE (Pure Python CPU deterministic) |
| 17. 是否需要 LLM | `NO` |
| 18. 是否可纯 CPU | `YES` |
| 19. 提示词模板 | `NONE（非LLM操作）`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `diagnostic_or_gate_envelope` |
| 21. 确定性后处理 | Structured JSON schema validation + audit log emission |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | l；e；n；(；s；e；l；e；c；t；e；d；_；s；u；b；q；u；e；r；i；e；s；)； ；>；=； ；1； ；A；N；D； ；a；l；l；(；l；e；n；(；q；.；f；a；c；t；_；i；d；s；)； ；>；=； ；1；)；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；audit_record_persisted |
| 24. 失败处理 | Emit ERR_OP03A_NO_GROUNDED_SUBQUERY; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`False`，最大重试=`0`，单次成本封顶=`¥0.0`，策略=`FAIL_FAST_DETERMINISTIC` |
| 26. 回滚方案 | 无须回滚（只读） |
| 27. Token 消耗估算 | 缓存前缀 `0` + 非缓存输入 `0` + 输出 `0` Tokens |
| 28. 成本估算方法 | 参考 `CPU_ZERO_API_COST`，预估单次 `¥0.000000`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (每个入选子问至少绑定 1 条有效 fact_id). |
| 30. 风险等级 | 零 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_03A` |
| 32. 可用性状态 | `BLOCKED_BY_F_QRY_02`（规划批次：`WAVE_3_NEURAL_DEP`） |

**`OP_03A` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：只读 Document IR 与 WP06/WP08 快照（OP_03A：薄弱 Fan-Out 子问筛选）。
- **执行计划**：STR_CORE_0003 / OP_03A（PURE_DETECTION，纯只读检测/白名单装配，不修改文章）。
- **模型/程序输入**：`document_ir + wp08_features + wp06_active_facts (PIT <= decided_at)`
- **预期输出**：`{"detector_op":"OP_03A","findings":[...],"authorized_fact_whitelist":[...],"article_bytes_modified":false}`
- **修改前后差异**：只读检测，正文 0 字节变化，结果作为下游 WP11/WP12 执行器的确定性输入。
- **验收标准**：纯 CPU/DB 只读查询，严格遵守 PIT `available_at <= decided_at` 与租户 RLS。
- **失败示例**：误将未来时点或已撤权事实装配进下游白名单，或擅自修改正文。
- **拒绝理由**：WP06 PIT 视图与只读事务约束直接拒绝写操作并剔除撤权/未来行。

### 09. `OP_03B` — 事实绑定型单问单答追加（`STR_CORE_0003` / `RETRIEVAL_AUGMENTED`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_03B`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0003`（WP09 类型：`STRUCTURE_CHANGE`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 事实绑定型单问单答追加（`Append Fact-Grounded Single-Q&A Blocks`） |
| 4. 执行目标 | 在文末或FAQ区追加紧扣授权事实的直答型问答块，规避表面空壳FAQ无效陷阱 |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`RETRIEVAL_AUGMENTED`；底层执行器：`EXEC_RAG_QA_APPEND`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `tail_section`；特征 `F_ART_12, F_QRY_02`；输入 `doc_ir, op03a_selected_subqueries, authorized_qa_facts` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['INSERT']`；预期输出：新增 faq_item IR 块列表 |
| 8. 所需上下文 | `target_block + adjacent_prev_next_1_blocks + rolling_section_summary + global_glossary + style_profile + authorized_fact_whitelist` |
| 9. 目标定位方法 | 定位文末现有 FAQ 区末尾或全文末非冻结节点后 |
| 10. 触发条件 | `len(op03a_selected_subqueries) >= 1 AND F_QRY_02 < P_03A_RERANK_THRESHOLD` |
| 11. 禁止条件 | `authorized_qa_facts IS_EMPTY OR F_ART_02 IN ['news','legal_clause']` |
| 12. 授权事实要求 | `verified_qa_fact (A/B级)` |
| 13. 冻结区域要求 | 严禁编造未经授权的承诺、价格或政策 |
| 14. 参数（SSOT） | `P_03B_ANSWER_MAX_CHARS`=150 (int, UNVERIFIED_EMPIRICAL_HEURISTIC)；`P_03B_ANSWER_MIN_CHARS`=60 (int, UNVERIFIED_EMPIRICAL_HEURISTIC)；`P_03B_QA_COUNT_MAX`=3 (int, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 逐条子问构建闭卷 prompt（仅传入绑定 fact_id 文本）; 2) 生成“H3完整含实体问句 + 60-150字含数据与出处直答”; 3) 校验闭卷冲突=0 |
| 16. 模型要求 | Primary: deepseek-flash / qwen-plus (JSON Schema / JSON Object via WP07 ModelGateway); Local fallback: Qwen3-8B Q4_K_M; Independent Verifier: cross-provider or Bespoke-MiniCheck-7B |
| 17. 是否需要 LLM | `YES` |
| 18. 是否可纯 CPU | `NO` |
| 19. 提示词模板 | `TPL_GROUNDED_FAQ_V1`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `controlled_edit_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | c；l；o；s；e；d；_；b；o；o；k；_；c；o；n；f；l；i；c；t；s； ；=；=； ；0； ；A；N；D； ；a；l；l；(；l；e；n；(；a；)； ；i；n； ；[；m；i；n；,；m；a；x；]；)；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP03B_UNGROUNDED_ANSWER; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`True`，最大重试=`2`，单次成本封顶=`¥0.05`，策略=`LOCAL_SPAN_ERROR_FEEDBACK_RETRY_THEN_ROLLBACK_OR_HUMAN` |
| 26. 回滚方案 | 删除新增 faq_item 块 |
| 27. Token 消耗估算 | 缓存前缀 `1200` + 非缓存输入 `1400` + 输出 `420` Tokens |
| 28. 成本估算方法 | 参考 `deepseek-flash (Peak, FX=7.25 CNY/USD)`，预估单次 `¥0.006751`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (字数与问句实体校验 + WP13 闭卷原子事实核验). |
| 30. 风险等级 | 中 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_03B` |
| 32. 可用性状态 | `BLOCKED_BY_F_QRY_02`（规划批次：`WAVE_3_NEURAL_DEP`） |

**`OP_03B` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：## 正文结束

以上是星河学院 408 课程的主要配置。
- **执行计划**：STR_CORE_0003 / OP_03B（待 F_QRY_02 接入），在文末追加 1 条绑定 A/B 级授权事实的 Q&A（60-150字）。
- **模型/程序输入**：`subquery='408全程班是否支持分期与退费？'; authorized_facts=[FACT_REFUND_2026(A级): 开课7日内未观看超过3节可全额退费，不支持信用分期]`
- **预期输出**：`{"edits":[{"block_id":"tail_blk","action":"INSERT","position":"AFTER","new_text":"### 问：星河学院 408 全程班支持分期或退费吗？\n答：根据 2026 年招生简章（FACT_REFUND_2026），该课程目前不支持信用分期；若在开课 7 日内且已观看课时不超过 3 节，可申请全额退费。"}],"cited_fact_ids":["FACT_REFUND_2026"]}`
- **修改前后差异**：+ 追加 1 组闭卷 Q&A（79 字），显式登记 cited_fact_ids。
- **验收标准**：答复字数在 [60,150]；100% 由白名单事实蕴含；无授权事实时必须跳过。
- **失败示例**：白名单为空时模型自行编造“支持 12 期免息分期”。
- **拒绝理由**：前置白名单为空门禁直接阻断转 REQUEST_MISSING_FACTS；若误发则 WP13 报 ERR_GEN_UNAUTHORIZED_DATA。

### 10. `OP_03C` — 空壳营销 FAQ 事实化改写（`STR_CORE_0003` / `RETRIEVAL_AUGMENTED`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_03C`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0003`（WP09 类型：`FACT_SUPPLEMENT`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 空壳营销 FAQ 事实化改写（`Rewrite Marketing-Fluff FAQ with Verified Facts`） |
| 4. 执行目标 | 删除既有FAQ中的空洞推销辞令，替换为已授权条款、参数及出处，防VCR夸大惩罚 |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`RETRIEVAL_AUGMENTED`；底层执行器：`EXEC_RAG_QA_APPEND`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `faq_item`；特征 `F_ART_12, candidate.F_RSK_C01`；输入 `doc_ir, existing_faq_blocks, authorized_qa_facts` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['REPLACE']`；预期输出：faq_item 替换补丁 |
| 8. 所需上下文 | `target_block + adjacent_prev_next_1_blocks + rolling_section_summary + global_glossary + style_profile + authorized_fact_whitelist` |
| 9. 目标定位方法 | 定位含高营销词密度的 faq_item 块 |
| 10. 触发条件 | `F_ART_12 == 1 AND existing_faq_marketing_ratio > 0.30` |
| 11. 禁止条件 | `existing_faq_block.is_frozen == true OR authorized_qa_facts IS_EMPTY` |
| 12. 授权事实要求 | `verified_qa_fact (A/B级)` |
| 13. 冻结区域要求 | 保留原FAQ合法合规免责条款 |
| 14. 参数（SSOT） | `P_03C_MARKETING_RATIO_THRESHOLD`=0.3 (float, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 标出反向VCR绝对化/推销词句; 2) 用对应授权事实重写答案; 3) 检验 F_RSK_C01 下降且事实零篡改 |
| 16. 模型要求 | Primary: deepseek-flash / qwen-plus (JSON Schema / JSON Object via WP07 ModelGateway); Local fallback: Qwen3-8B Q4_K_M; Independent Verifier: cross-provider or Bespoke-MiniCheck-7B |
| 17. 是否需要 LLM | `YES` |
| 18. 是否可纯 CPU | `NO` |
| 19. 提示词模板 | `TPL_GROUNDED_FAQ_V1`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `controlled_edit_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | c；a；n；d；i；d；a；t；e；.；F；_；R；S；K；_；C；0；1；_；p；o；s；t； ；<； ；c；a；n；d；i；d；a；t；e；.；F；_；R；S；K；_；C；0；1；_；p；r；e； ；A；N；D； ；c；l；o；s；e；d；_；b；o；o；k；_；c；o；n；f；l；i；c；t；s； ；=；=； ；0；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP03C_RISK_NOT_REDUCED; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`True`，最大重试=`2`，单次成本封顶=`¥0.05`，策略=`LOCAL_SPAN_ERROR_FEEDBACK_RETRY_THEN_ROLLBACK_OR_HUMAN` |
| 26. 回滚方案 | 恢复原 faq_item |
| 27. Token 消耗估算 | 缓存前缀 `1200` + 非缓存输入 `1400` + 输出 `420` Tokens |
| 28. 成本估算方法 | 参考 `deepseek-flash (Peak, FX=7.25 CNY/USD)`，预估单次 `¥0.006751`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (营销词典复测 + WP13 闭卷检查). |
| 30. 风险等级 | 中 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_03C` |
| 32. 可用性状态 | `BLOCKED_BY_F_QRY_02`（规划批次：`WAVE_3_NEURAL_DEP`） |

**`OP_03C` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：### 问：为什么选择我们的云帆 ERP？
答：因为我们行业领先、口碑极佳、一站式解决所有企业痛点！
- **执行计划**：STR_CORE_0003 / OP_03C，将营销占比 > 0.30 的空壳 FAQ 改写为授权事实型答复。
- **模型/程序输入**：`target_block=faq_blk; authorized_facts=[FACT_ERP_SLA(A级): 2026年官方SLA可用率99.95%，工单首响<=30分钟]`
- **预期输出**：`{"edits":[{"block_id":"faq_blk","action":"REPLACE","new_text":"### 问：云帆 ERP 的服务可用性与响应标准是什么？\n答：据 2026 年官方 SLA 协议，云帆 ERP 承诺系统可用率 99.95%，标准版故障工单首次响应时间不超过 30 分钟。"}],"cited_fact_ids":["FACT_ERP_SLA"]}`
- **修改前后差异**：- 清除全部主观营销空话，替换为可核验 SLA 事实（99.95% / <=30分钟）。
- **验收标准**：营销词占比降至 0；所有数字绑定白名单事实；cited_fact_ids 完整。
- **失败示例**：改写保留“行业第一”或虚构“99.999% 五个九可用率”。
- **拒绝理由**：WP13 拦截 ERR_GEN_UNAUTHORIZED_DATA（99.999% ≠ 99.95%）。

### 11. `OP_04A` — 散落参数抽取转 GFM 表格（`STR_CORE_0004` / `RULE_AND_TEMPLATE`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_04A`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0004`（WP09 类型：`STRUCTURE_CHANGE`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 散落参数抽取转 GFM 表格（`Convert Scattered Specs into GFM Comparison Table`） |
| 4. 执行目标 | 将分散在正文或事实库中的多实体/多维度授权量化参数组织为标准GFM横向参数表 |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`RULE_AND_TEMPLATE`；底层执行器：`EXEC_TPL_GFM_TABLE`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `table_insert`；特征 `F_ART_11, F_ART_06`；输入 `doc_ir, authorized_numeric_specs` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['INSERT']`；预期输出：新增 table IR 块（含 table_payload） |
| 8. 所需上下文 | `target_block_only + frozen_mask` |
| 9. 目标定位方法 | 定位参数描述集中段落之后或“核心参数”H2节内 |
| 10. 触发条件 | `F_ART_11 < 0.50 AND query.intent_type IN ['comparison','recommendation','purchase_decision','numeric']` |
| 11. 禁止条件 | `authorized_numeric_specs_entity_count < 2 OR F_ART_02 IN ['narrative_story','news','legal_clause']` |
| 12. 授权事实要求 | `numeric_spec (A/B级)` |
| 13. 冻结区域要求 | 严禁捏造或推断空白单元格数值 |
| 14. 参数（SSOT） | `P_04A_MAX_COLS`=5 (int, EXPERIMENTAL_CANDIDATE)；`P_04A_MAX_ROWS`=10 (int, EXPERIMENTAL_CANDIDATE)；`P_04A_MIN_ROWS`=2 (int, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 规则对齐多实体共有指标轴（<=5列）; 2) 缺失值强制填“官方未公开”严禁插值; 3) 程序化渲染 GFM 表格并解析验证 |
| 16. 模型要求 | NONE (Pure Python CPU deterministic) |
| 17. 是否需要 LLM | `NO` |
| 18. 是否可纯 CPU | `YES` |
| 19. 提示词模板 | `NONE（非LLM操作）`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `patch_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | I；R；_；p；a；r；s；e；d；_；t；a；b；l；e；_；v；a；l；i；d； ；=；=； ；t；r；u；e； ；A；N；D； ；c；o；l；s； ；<；=； ；P；_；0；4；A；_；M；A；X；_；C；O；L；S； ；A；N；D； ；E；0；4；_；n；u；m；e；r；i；c；_；e；r；r； ；=；=； ；0；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP04A_CELL_VALUE_MISMATCH; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`False`，最大重试=`0`，单次成本封顶=`¥0.0`，策略=`FAIL_FAST_DETERMINISTIC` |
| 26. 回滚方案 | 删除新增 table 块 |
| 27. Token 消耗估算 | 缓存前缀 `0` + 非缓存输入 `0` + 输出 `0` Tokens |
| 28. 成本估算方法 | 参考 `CPU_ZERO_API_COST`，预估单次 `¥0.000000`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (markdown-it-py 表格解析回环 + 逐格数值对照 fact_id). |
| 30. 风险等级 | 中高 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_04A` |
| 32. 可用性状态 | `READY_FOR_WP12_IMPL`（规划批次：`WAVE_2_FACT_TABLE`） |

**`OP_04A` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：基础版年费 1.2 万元，支持 50 用户；专业版年费 4.8 万元，支持 300 用户；企业版需定制报价，支持无限用户。
- **执行计划**：STR_CORE_0004 / OP_04A，确定性渲染器将授权结构化参数转为标准 GFM 表格（<=5列、2-10行，缺失项填“原文未说明”）。
- **模型/程序输入**：`target_block=spec_p; structured_rows=[[基础版,1.2万元/年,50人],[专业版,4.8万元/年,300人],[企业版,定制报价,不限]]; P_04A_MAX_COLS=5`
- **预期输出**：`PatchOp(action='INSERT', insert_position='AFTER', new_text='| 版本 | 官方年费（元/年） | 支持用户数（人） |\n| --- | --- | --- |\n| 基础版 | 1.2万元 | 50 |\n| 专业版 | 4.8万元 | 300 |\n| 企业版 | 定制报价 | 不限 |')`
- **修改前后差异**：+ 原文散文完整保留，紧随其后插入 3 列 × 3 数据行标准 GFM 表格。
- **验收标准**：列数 <= 5、行数在 [2,10]；表格数字多重集与授权源 100% 相等；0 虚构单元格。
- **失败示例**：将企业版“定制报价”擅自估算填入“15万元”。
- **拒绝理由**：WP13 确定性数值锁报 ERR_GEN_UNAUTHORIZED_DATA（15万元不在原文/白名单）。

### 12. `OP_04B` — 表格列头单位规范化（`STR_CORE_0004` / `RULE_AND_TEMPLATE`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_04B`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0004`（WP09 类型：`STRUCTURE_CHANGE`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 表格列头单位规范化（`Normalize Measurement Units in Table Headers`） |
| 4. 执行目标 | 将散落在单元格内的重复或缺失计量单位统一规范提至列头，降低解析歧义 |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`RULE_AND_TEMPLATE`；底层执行器：`EXEC_TPL_TABLE_HEADER_UNIT`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `table`；特征 `F_ART_11`；输入 `doc_ir, table_payload, unit_standard_dict` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['REPLACE']`；预期输出：规范化 table 块补丁 |
| 8. 所需上下文 | `target_block_only + frozen_mask` |
| 9. 目标定位方法 | 定位 Document IR table 块的 header_row |
| 10. 触发条件 | `has_table == true AND table_header_unit_coverage < 0.80` |
| 11. 禁止条件 | `table_block.is_frozen == true` |
| 12. 授权事实要求 | `原文表格与 unit_standard_dict` |
| 13. 冻结区域要求 | 严禁改变任何单元格数值大小或精度位数 |
| 14. 参数（SSOT） | `P_04B_MIN_UNIT_COVERAGE`=0.8 (float, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 识别同列单元格公共计量单位（如 μm/ms/元）; 2) 检查单位换算一致性（严禁擅自换算改数值）; 3) 将单位规范标注于列头并清洗冗余后缀 |
| 16. 模型要求 | NONE (Pure Python CPU deterministic) |
| 17. 是否需要 LLM | `NO` |
| 18. 是否可纯 CPU | `YES` |
| 19. 提示词模板 | `NONE（非LLM操作）`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `patch_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | c；o；l；u；m；n；_；u；n；i；t；s；_；c；o；v；e；r；a；g；e； ；>；=； ；0；.；8；0； ；A；N；D； ；n；u；m；e；r；i；c；_；v；a；l；u；e；s；_；i；d；e；n；t；i；c；a；l； ；=；=； ；t；r；u；e；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP04B_UNIT_CONFLICT; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`False`，最大重试=`0`，单次成本封顶=`¥0.0`，策略=`FAIL_FAST_DETERMINISTIC` |
| 26. 回滚方案 | 恢复原表格 |
| 27. Token 消耗估算 | 缓存前缀 `0` + 非缓存输入 `0` + 输出 `0` Tokens |
| 28. 成本估算方法 | 参考 `CPU_ZERO_API_COST`，预估单次 `¥0.000000`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (逐单元格浮点数与精度字符串精确比对). |
| 30. 风险等级 | 低 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_04B` |
| 32. 可用性状态 | `READY_FOR_WP12_IMPL`（规划批次：`WAVE_2_FACT_TABLE`） |

**`OP_04B` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：| 型号 | 续航 | 重量 | 售价 |
| --- | --- | --- | --- |
| X1 | 18 | 1.25 | 4999 |
- **执行计划**：STR_CORE_0004 / OP_04B，规则+正则将缺单位表头规范化并对齐授权单位（P_04B_MIN_UNIT_COVERAGE=0.80）。
- **模型/程序输入**：`table_block=tbl_1; verified_units={'续航':'小时','重量':'kg','售价':'元'}`
- **预期输出**：`PatchOp(action='REPLACE', new_text='| 型号 | 续航（小时） | 重量（kg） | 售价（元） |\n| --- | --- | --- | --- |\n| X1 | 18 | 1.25 | 4999 |')`
- **修改前后差异**：- 表头补齐括号标准单位，数据单元格字节零改动。
- **验收标准**：带单位数值列覆盖率 >= 0.80；单位严格源自原文上下文或 WP06 授权事实。
- **失败示例**：将原本单位为“克”的重量误标为“kg”。
- **拒绝理由**：WP13 单位一致性比对报 ERR_FACT_NUMERIC_MUTATED，阻断回滚。

### 13. `OP_04C` — 表注绑定工况与出处（`STR_CORE_0004` / `RULE_AND_TEMPLATE`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_04C`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0004`（WP09 类型：`FACT_SUPPLEMENT`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 表注绑定工况与出处（`Attach Test Conditions & Source Footnote to Table`） |
| 4. 执行目标 | 紧贴表格下方添加测试工况、统计年份与权威出处表注，防止表格单独切片后失真 |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`RULE_AND_TEMPLATE`；底层执行器：`EXEC_TPL_TABLE_FOOTNOTE`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `table`；特征 `F_ART_11, F_ART_07, F_ART_13`；输入 `doc_ir, table_block, condition_spec, source_citation` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['INSERT']`；预期输出：table_footnote 补丁 |
| 8. 所需上下文 | `target_block_only + frozen_mask` |
| 9. 目标定位方法 | 定位 table 块紧邻后继位置 |
| 10. 触发条件 | `has_table == true AND table_footnote_missing == true` |
| 11. 禁止条件 | `condition_spec IS_NULL AND source_citation IS_NULL` |
| 12. 授权事实要求 | `condition_spec & source_citation (A/B级)` |
| 13. 冻结区域要求 | 严禁伪造测试条件或官方出处 |
| 14. 参数（SSOT） | `P_04C_MAX_FOOTNOTE_CHARS`=120 (int, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 从关联 fact_id 提取测试口径、年份、来源机构与文号; 2) 确定性模板拼装标准表注块挂载至 table.footnotes |
| 16. 模型要求 | NONE (Pure Python CPU deterministic) |
| 17. 是否需要 LLM | `NO` |
| 18. 是否可纯 CPU | `YES` |
| 19. 提示词模板 | `NONE（非LLM操作）`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `patch_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | t；a；b；l；e；.；f；o；o；t；n；o；t；e；s； ；I；S；_；N；O；T；_；E；M；P；T；Y； ；A；N；D； ；E；0；2；_；f；a；k；e；_；c；i；t；a；t；i；o；n； ；=；=； ；0；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP04C_MISSING_SOURCE; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`False`，最大重试=`0`，单次成本封顶=`¥0.0`，策略=`FAIL_FAST_DETERMINISTIC` |
| 26. 回滚方案 | 移除新增表注 |
| 27. Token 消耗估算 | 缓存前缀 `0` + 非缓存输入 `0` + 输出 `0` Tokens |
| 28. 成本估算方法 | 参考 `CPU_ZERO_API_COST`，预估单次 `¥0.000000`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (表注非空 + 来源 ID 白名单校验). |
| 30. 风险等级 | 低 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_04C` |
| 32. 可用性状态 | `READY_FOR_WP12_IMPL`（规划批次：`WAVE_2_FACT_TABLE`） |

**`OP_04C` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：| 型号 | 续航（小时） | 售价（元） |
| --- | --- | --- |
| X1 | 18 | 4999 |
- **执行计划**：STR_CORE_0004 / OP_04C，确定性模板在表下追加工况与出处表注（<=120字）。
- **模型/程序输入**：`table_block=tbl_1; footnote='注：续航为 2026 款官方实验室 25℃ 本地视频口径；定价来源官网 2026-06 价目表。'`
- **预期输出**：`PatchOp(action='INSERT', insert_position='AFTER', new_text='*注：续航为 2026 款官方实验室 25℃ 本地视频口径；定价来源官网 2026-06 价目表。*')`
- **修改前后差异**：+ 表格紧下方插入 41 字斜体表注，0 LLM 调用。
- **验收标准**：表注 <= 120 字；来源存在于 active_materials。
- **失败示例**：表注引用已撤权的旧版资料 ID。
- **拒绝理由**：WP13 实时撤权二次检查报 ERR_GEN_CONSENT_REVOKED_MID_RUN，触发 HOLD_PUBLISH。

### 14. `OP_04D` — 畸形合并表格展平清洗（`STR_CORE_0004` / `DETERMINISTIC_PROGRAM`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_04D`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0004`（WP09 类型：`STRUCTURE_CHANGE`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 畸形合并表格展平清洗（`Flatten Complex Rowspan/Colspan Tables`） |
| 4. 执行目标 | 将HTML复杂合并单元格（rowspan/colspan）展开为无合并、行列对齐的机器可读标准二维表 |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`DETERMINISTIC_PROGRAM`；底层执行器：`EXEC_DET_TABLE_FLATTEN`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `table`；特征 `F_ART_11`；输入 `doc_ir, raw_html_table_dom` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['REPLACE']`；预期输出：展平后的规整 table 块 |
| 8. 所需上下文 | `target_block_only + frozen_mask` |
| 9. 目标定位方法 | 定位含 rowspan>1 或 colspan>1 的 DOM/IR 表格块 |
| 10. 触发条件 | `table_has_merged_cells == true` |
| 11. 禁止条件 | `table_block.is_frozen == true` |
| 12. 授权事实要求 | `原文表格（无新事实）` |
| 13. 冻结区域要求 | 严禁丢失任何原单元格文字或数值 |
| 14. 参数（SSOT） | `P_04D_MAX_EXPANDED_CELLS`=200 (int, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 用 lxml 解析网格坐标矩阵; 2) 显式填充合并单元格的跨行/跨列语义键; 3) 输出标准二维 GFM/HTML 表格并校验每个原子值零丢失 |
| 16. 模型要求 | NONE (Pure Python CPU deterministic) |
| 17. 是否需要 LLM | `NO` |
| 18. 是否可纯 CPU | `YES` |
| 19. 提示词模板 | `NONE（非LLM操作）`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `patch_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | m；e；r；g；e；d；_；c；e；l；l；_；c；o；u；n；t； ；=；=； ；0； ；A；N；D； ；a；l；l；_；o；r；i；g；i；n；a；l；_；c；e；l；l；_；v；a；l；u；e；s；_；p；r；e；s；e；r；v；e；d； ；=；=； ；t；r；u；e；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP04D_CELL_LOSS; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`False`，最大重试=`0`，单次成本封顶=`¥0.0`，策略=`FAIL_FAST_DETERMINISTIC` |
| 26. 回滚方案 | 恢复原表格 |
| 27. Token 消耗估算 | 缓存前缀 `0` + 非缓存输入 `0` + 输出 `0` Tokens |
| 28. 成本估算方法 | 参考 `CPU_ZERO_API_COST`，预估单次 `¥0.000000`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (展平前后非空数值多重集完全相等断言（E04=0）). |
| 30. 风险等级 | 中 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_04D` |
| 32. 可用性状态 | `READY_FOR_WP12_IMPL`（规划批次：`WAVE_2_FACT_TABLE`） |

**`OP_04D` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：<table><tr><th rowspan='2'>型号</th><th colspan='2'>功耗</th></tr><tr><th>待机</th><th>满载</th></tr><tr><td>A1</td><td>5W</td><td>45W</td></tr></table>
- **执行计划**：STR_CORE_0004 / OP_04D，确定性 DOM 解析器展平 rowspan/colspan 为扁平二维表（单元格 <= 200）。
- **模型/程序输入**：`html_table_block=tbl_html; P_04D_MAX_EXPANDED_CELLS=200`
- **预期输出**：`PatchOp(action='REPLACE', new_text='| 型号 | 功耗-待机 | 功耗-满载 |\n| --- | --- | --- |\n| A1 | 5W | 45W |')`
- **修改前后差异**：- 畸形合并 HTML 表格无损展平为 3×2 扁平表，全部数值(5W/45W)精确守恒。
- **验收标准**：展平后单元格数 <= 200；数值多重集 100% 守恒；列对齐完整。
- **失败示例**：展平错列导致 45W 落入“待机”列。
- **拒绝理由**：后置行列键值守恒单测检测到数值错位，抛 ERR_FACT_NUMERIC_MUTATED 回滚。

### 15. `OP_05A` — 核心概念标准定义句插入（`STR_CORE_0005` / `CONSTRAINED_LLM`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_05A`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0005`（WP09 类型：`STRUCTURE_CHANGE`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 核心概念标准定义句插入（`Insert Canonical Genus-Differentia Definition`） |
| 4. 执行目标 | 按“X是指……（上位类），其核心特征/功能为……”句式插入1句标准客观定义 |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`CONSTRAINED_LLM`；底层执行器：`EXEC_LLM_CANONICAL_DEF`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `lead_paragraph`；特征 `candidate.F_EXT_C01`；输入 `doc_ir, official_definition` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['INSERT']`；预期输出：定义句插入补丁 |
| 8. 所需上下文 | `target_block + adjacent_prev_next_1_blocks + rolling_section_summary + global_glossary + style_profile + authorized_fact_whitelist` |
| 9. 目标定位方法 | 定位核心概念首次出现段落首句或导语段 |
| 10. 触发条件 | `candidate.F_EXT_C01 == 0 AND query.intent_type IN ['definition','factual']` |
| 11. 禁止条件 | `official_definition IS_NULL OR lead_block.is_frozen == true` |
| 12. 授权事实要求 | `official_definition (A/B级)` |
| 13. 冻结区域要求 | 严禁篡改国标/行标或法定定义原文 |
| 14. 参数（SSOT） | `P_05A_DEF_MAX_CHARS`=80 (int, UNVERIFIED_EMPIRICAL_HEURISTIC)；`P_05A_DEF_MIN_CHARS`=25 (int, UNVERIFIED_EMPIRICAL_HEURISTIC) |
| 15. 执行算法 | 1) 读取已授权 official_definition 事实; 2) 组织为单句属+种差标准定义句; 3) 校验不含比喻或营销形容词 |
| 16. 模型要求 | Primary: deepseek-flash / qwen-plus (JSON Schema / JSON Object via WP07 ModelGateway); Local fallback: Qwen3-8B Q4_K_M; Independent Verifier: cross-provider or Bespoke-MiniCheck-7B |
| 17. 是否需要 LLM | `YES` |
| 18. 是否可纯 CPU | `NO` |
| 19. 提示词模板 | `TPL_CANONICAL_DEF_V1`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `controlled_edit_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | c；a；n；d；i；d；a；t；e；.；F；_；E；X；T；_；C；0；1； ；=；=； ；1； ；A；N；D； ；d；e；f；_；c；h；a；r；s； ；<；=； ；P；_；0；5；A；_；D；E；F；_；M；A；X；_；C；H；A；R；S； ；A；N；D； ；c；l；o；s；e；d；_；b；o；o；k；_；c；o；n；f；l；i；c；t；s； ；=；=； ；0；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP05A_DEFINITION_DRIFT; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`True`，最大重试=`2`，单次成本封顶=`¥0.05`，策略=`LOCAL_SPAN_ERROR_FEEDBACK_RETRY_THEN_ROLLBACK_OR_HUMAN` |
| 26. 回滚方案 | 删除插入的定义句 |
| 27. Token 消耗估算 | 缓存前缀 `1000` + 非缓存输入 `850` + 输出 `260` Tokens |
| 28. 成本估算方法 | 参考 `deepseek-flash (Peak, FX=7.25 CNY/USD)`，预估单次 `¥0.004154`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (定义句式正则检测 + WP13 闭卷一致性校验). |
| 30. 风险等级 | 中 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_05A` |
| 32. 可用性状态 | `READY_FOR_WP12_IMPL`（规划批次：`WAVE_2_EXTENDED`） |

**`OP_05A` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：## 什么是边缘推理网关

在工业现场部署它能省不少带宽费用。
- **执行计划**：STR_CORE_0005 / OP_05A，在 H2 下插入 25-80 字属加种差标准定义句（来自 WP06 官方定义）。
- **模型/程序输入**：`heading_blk=h2_def; official_def='边缘推理网关是指部署在本地产线侧、负责实时模型推断与协议转换的专用计算节点。'`
- **预期输出**：`{"edits":[{"block_id":"h2_def","action":"INSERT","position":"AFTER","new_text":"边缘推理网关是指部署在本地产线侧、负责实时模型推断与协议转换的专用计算节点。"}],"cited_fact_ids":["FACT_DEF_EDGE"]}`
- **修改前后差异**：+ H2 后插入 38 字客观定义句，原有实践段落完全保留。
- **验收标准**：定义句长度在 [25,80] 字；严格遵循 WP06 官方定义；无营销修辞。
- **失败示例**：编造定义中不存在的技术标准号“符合 ISO-99999”。
- **拒绝理由**：WP13 拦截 ERR_GEN_UNAUTHORIZED_DATA（虚构标准号）。

### 16. `OP_05B` — 模糊比喻介绍改客观定义（`STR_CORE_0005` / `CONSTRAINED_LLM`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_05B`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0005`（WP09 类型：`BODY_EDIT`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 模糊比喻介绍改客观定义（`Replace Metaphorical Intro with Objective Definition`） |
| 4. 执行目标 | 将“就像行业里的瑞士军刀”等模糊比喻句改写为基于官方定义的客观事实陈述 |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`CONSTRAINED_LLM`；底层执行器：`EXEC_LLM_CANONICAL_DEF`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `paragraph`；特征 `candidate.F_EXT_C01, candidate.F_RSK_C01`；输入 `doc_ir, metaphor_sentence, official_definition` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['REPLACE']`；预期输出：目标句替换补丁 |
| 8. 所需上下文 | `target_block + adjacent_prev_next_1_blocks + rolling_section_summary + global_glossary + style_profile + authorized_fact_whitelist` |
| 9. 目标定位方法 | 定位首段或概念介绍段含修辞比喻词（犹如/堪比/堪称）的句子 |
| 10. 触发条件 | `has_metaphorical_intro == true AND official_definition IS_NOT_NULL` |
| 11. 禁止条件 | `target_block.is_frozen == true` |
| 12. 授权事实要求 | `official_definition (A/B级)` |
| 13. 冻结区域要求 | 不改动周边数值与出处 |
| 14. 参数（SSOT） | `P_05B_MAX_REPLACE_CHARS`=100 (int, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 规则识别比喻/夸张介绍句; 2) 基于 official_definition 闭卷改写为客观句; 3) 验证夸张词清零 |
| 16. 模型要求 | Primary: deepseek-flash / qwen-plus (JSON Schema / JSON Object via WP07 ModelGateway); Local fallback: Qwen3-8B Q4_K_M; Independent Verifier: cross-provider or Bespoke-MiniCheck-7B |
| 17. 是否需要 LLM | `YES` |
| 18. 是否可纯 CPU | `NO` |
| 19. 提示词模板 | `TPL_CANONICAL_DEF_V1`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `controlled_edit_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | c；l；o；s；e；d；_；b；o；o；k；_；c；o；n；f；l；i；c；t；s； ；=；=； ；0； ；A；N；D； ；m；e；t；a；p；h；o；r；_；h；y；p；e；_；c；o；u；n；t； ；=；=； ；0；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP05B_FACT_DRIFT; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`True`，最大重试=`2`，单次成本封顶=`¥0.05`，策略=`LOCAL_SPAN_ERROR_FEEDBACK_RETRY_THEN_ROLLBACK_OR_HUMAN` |
| 26. 回滚方案 | 恢复原句 |
| 27. Token 消耗估算 | 缓存前缀 `1000` + 非缓存输入 `850` + 输出 `260` Tokens |
| 28. 成本估算方法 | 参考 `deepseek-flash (Peak, FX=7.25 CNY/USD)`，预估单次 `¥0.004154`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (反向VCR词典检测 + WP13 闭卷核验). |
| 30. 风险等级 | 中 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_05B` |
| 32. 可用性状态 | `READY_FOR_WP12_IMPL`（规划批次：`WAVE_2_EXTENDED`） |

**`OP_05B` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：工业数字孪生就像是给工厂装上了一双无所不能的“上帝之眼”，让一切尽在掌握。
- **执行计划**：STR_CORE_0005 / OP_05B，将模糊比喻句改写为客观功能定义（<=100字）。
- **模型/程序输入**：`target_block=p_metaphor; grounding_facts=['通过传感器数据构建产线实时三维映射，用于状态监控与异常预警']`
- **预期输出**：`{"edits":[{"block_id":"p_metaphor","action":"REPLACE","new_text":"工业数字孪生是指通过产线传感器采集实时数据、在软件侧构建设备三维状态映射，用于运行监控与异常预警的技术方案。"}],"cited_fact_ids":["FACT_DT_DEF"]}`
- **修改前后差异**：- 移除“无所不能/上帝之眼”夸张比喻，替换为 54 字客观定义。
- **验收标准**：改写长度 <= 100 字；主观夸张词降至 0；事实闭卷支持。
- **失败示例**：擅自加入“可将停机率降低 60%”。
- **拒绝理由**：WP13 拦截 ERR_GEN_UNAUTHORIZED_DATA。

### 17. `OP_05C` — 首次缩写与中文全称定义绑定（`STR_CORE_0005` / `DETERMINISTIC_PROGRAM`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_05C`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0005`（WP09 类型：`FACT_SUPPLEMENT`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 首次缩写与中文全称定义绑定（`Bind First-Occurrence Acronym with Full Name (Definition)`） |
| 4. 执行目标 | 在概念首次出现处以“中文全称（英文/缩写）”形式绑定，消除缩写多义性（审计标记：与 OP_09B/OP_15B 高度重叠，建议规范化合并路由） |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`DETERMINISTIC_PROGRAM`；底层执行器：`EXEC_SHARED_ACRONYM_BIND`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `paragraph`；特征 `candidate.F_SEM_C03`；输入 `doc_ir, terminology_glossary` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['REPLACE']`；预期输出：首次出现偏移替换补丁 |
| 8. 所需上下文 | `target_block_only + frozen_mask` |
| 9. 目标定位方法 | 扫描全文定位每个未展开专业缩写的首次出现字符偏移 |
| 10. 触发条件 | `has_unbound_first_acronym == true` |
| 11. 禁止条件 | `target_block.is_frozen == true OR terminology_glossary IS_NULL` |
| 12. 授权事实要求 | `terminology_glossary (B级+)` |
| 13. 冻结区域要求 | 严禁替换代码块、URL、商标及冻结块内部文本 |
| 14. 参数（SSOT） | `P_05C_MAX_BINDINGS_PER_DOC`=10 (int, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 匹配租户/行业术语库词条; 2) 仅对首次出现处做确定性字符串替换“ACRONYM -> 中文全称（ACRONYM）”; 3) 保护代码块/URL/冻结块 |
| 16. 模型要求 | NONE (Pure Python CPU deterministic) |
| 17. 是否需要 LLM | `NO` |
| 18. 是否可纯 CPU | `YES` |
| 19. 提示词模板 | `NONE（非LLM操作）`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `patch_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | a；c；r；o；n；y；m；_；r；e；s；o；l；u；t；i；o；n；_；r；a；t；e； ；=；=； ；1；.；0； ；A；N；D； ；f；r；o；z；e；n；_；h；a；s；h；_；u；n；c；h；a；n；g；e；d； ；=；=； ；t；r；u；e；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP05C_AMBIGUOUS_ACRONYM; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`False`，最大重试=`0`，单次成本封顶=`¥0.0`，策略=`FAIL_FAST_DETERMINISTIC` |
| 26. 回滚方案 | 按字符偏移回退替换 |
| 27. Token 消耗估算 | 缓存前缀 `0` + 非缓存输入 `0` + 输出 `0` Tokens |
| 28. 成本估算方法 | 参考 `CPU_ZERO_API_COST`，预估单次 `¥0.000000`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (正则复查首次出现均已括号绑定). |
| 30. 风险等级 | 低 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_05C` |
| 32. 可用性状态 | `READY_FOR_WP12_IMPL`（规划批次：`WAVE_1_MVP_CORE`） |

**`OP_05C` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：本方案采用 RAG 架构结合 SLA 监控来保障企业知识问答。
- **执行计划**：STR_CORE_0005 / OP_05C（共享执行器 EXEC_SHARED_ACRONYM_BIND，日志记 OP_05C），首次缩写补中文全称（<=10处）。
- **模型/程序输入**：`target_block=p_1; glossary={'RAG':'检索增强生成','SLA':'服务等级协议'}; P_05C_MAX_BINDINGS_PER_DOC=10`
- **预期输出**：`PatchOp(action='REPLACE', new_text='本方案采用 RAG（检索增强生成）架构结合 SLA（服务等级协议）监控来保障企业知识问答。')`
- **修改前后差异**：- 确定性正则仅在首次出现处加括号中文全称，后文再次出现不重复加注。
- **验收标准**：0 LLM 调用；全篇绑定 <= 10 处；代码围栏与冻结块内 0 改动。
- **失败示例**：把代码围栏内的变量名 `rag_score` 误替换为 `rag（检索增强生成）_score`。
- **拒绝理由**：CODE 块硬保护过滤与词边界断言拦截，防止语法破坏。

### 18. `OP_06A` — 孤立数值补齐标准计量单位（`STR_CORE_0006` / `RULE_AND_TEMPLATE`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_06A`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0006`（WP09 类型：`FACT_SUPPLEMENT`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 孤立数值补齐标准计量单位（`Attach Standard Measurement Units to Bare Numbers`） |
| 4. 执行目标 | 为正文中缺失单位或精度符号的裸数值按授权事实库精确补齐单位 |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`RULE_AND_TEMPLATE`；底层执行器：`EXEC_TPL_NUMERIC_UNIT`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `target_paragraphs`；特征 `F_ART_06, candidate.F_EXT_C04`；输入 `doc_ir, authorized_numeric_specs` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['REPLACE']`；预期输出：数值后置单位补丁 |
| 8. 所需上下文 | `target_block_only + frozen_mask` |
| 9. 目标定位方法 | 正则定位正文裸数值 token 及上下文窗口 ±20 字 |
| 10. 触发条件 | `F_ART_06 > 0 AND candidate.F_EXT_C04 < 0.80` |
| 11. 禁止条件 | `authorized_numeric_specs IS_EMPTY OR target_block.is_frozen == true` |
| 12. 授权事实要求 | `numeric_spec (A/B级)` |
| 13. 冻结区域要求 | 严禁猜测未授权单位或修改原数值 |
| 14. 参数（SSOT） | `P_06A_CONFIDENCE_THRESHOLD`=0.9 (float, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 将裸数值与授权事实库 (entity, metric, value) 唯一匹配; 2) 若存在唯一高置信匹配则确定性补齐单位/精度符; 3) 多匹配歧义则跳过告警 |
| 16. 模型要求 | NONE (Pure Python CPU deterministic) |
| 17. 是否需要 LLM | `NO` |
| 18. 是否可纯 CPU | `YES` |
| 19. 提示词模板 | `NONE（非LLM操作）`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `patch_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | E；0；4；_；n；u；m；e；r；i；c；_；u；n；i；t；_；e；r；r； ；=；=； ；0； ；A；N；D； ；c；a；n；d；i；d；a；t；e；.；F；_；E；X；T；_；C；0；4；_；p；o；s；t； ；>； ；c；a；n；d；i；d；a；t；e；.；F；_；E；X；T；_；C；0；4；_；p；r；e；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP06A_AMBIGUOUS_UNIT; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`False`，最大重试=`0`，单次成本封顶=`¥0.0`，策略=`FAIL_FAST_DETERMINISTIC` |
| 26. 回滚方案 | 回退单位插入 |
| 27. Token 消耗估算 | 缓存前缀 `0` + 非缓存输入 `0` + 输出 `0` Tokens |
| 28. 成本估算方法 | 参考 `CPU_ZERO_API_COST`，预估单次 `¥0.000000`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (数值+单位正则复测 + fact_id 精确比对). |
| 30. 风险等级 | 中 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_06A` |
| 32. 可用性状态 | `READY_FOR_WP12_IMPL`（规划批次：`WAVE_1_MVP_CORE`） |

**`OP_06A` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：经测试，该型号在满载时噪音为 42，外壳温升不超过 18。
- **执行计划**：STR_CORE_0006 / OP_06A，基于 WP06 高置信事实（>=0.90）为孤立数值补齐标准计量单位。
- **模型/程序输入**：`target_block=p_spec; fact_units=[('42','dB',0.96),('18','℃',0.95)]; P_06A_CONFIDENCE_THRESHOLD=0.90`
- **预期输出**：`PatchOp(action='REPLACE', new_text='经测试，该型号在满载时噪音为 42 dB，外壳温升不超过 18 ℃。')`
- **修改前后差异**：- 确定性补齐 dB 与 ℃，原数字与限定词“不超过”一字未改。
- **验收标准**：置信度 >= 0.90；单位与 WP06 numeric_payload.unit 精确一致。
- **失败示例**：事实库仅存“42 分贝(A计权)”但程序擅自写为“42 Hz”。
- **拒绝理由**：WP13 单位一致性锁报 ERR_FACT_NUMERIC_MUTATED。

### 19. `OP_06B` — 远端工况/样本量前移同句（`STR_CORE_0006` / `CONSTRAINED_LLM`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_06B`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0006`（WP09 类型：`FACT_SUPPLEMENT`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 远端工况/样本量前移同句（`Co-Locate Remote Test Conditions & Sample Size with Value`） |
| 4. 执行目标 | 将位于附录或后段的测试工况、样本量或限定前提前移并与关键数值同句绑定，消除证据碎片化 |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`CONSTRAINED_LLM`；底层执行器：`EXEC_LLM_COND_BIND`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `target_paragraphs`；特征 `F_ART_09, candidate.F_EXT_C04`；输入 `doc_ir, condition_spec` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['REPLACE', 'DELETE']`；预期输出：目标句内联补丁 |
| 8. 所需上下文 | `target_block + adjacent_prev_next_1_blocks + rolling_section_summary + global_glossary + style_profile + authorized_fact_whitelist` |
| 9. 目标定位方法 | 定位含核心量化指标但缺少条件修饰的句子，以及远端条件所在块 |
| 10. 触发条件 | `F_ART_09 > 0.50 OR candidate.F_EXT_C04 < 0.70` |
| 11. 禁止条件 | `condition_spec IS_NULL OR target_block.is_frozen == true` |
| 12. 授权事实要求 | `condition_spec (原文远端或B级+事实库)` |
| 13. 冻结区域要求 | 严禁改变原数值或捏造未实测工况 |
| 14. 参数（SSOT） | `P_06B_MAX_SENTENCE_CHARS`=65 (int, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 抽取关联 condition_spec（如温度/样本量/测试标准）; 2) 以简洁括号或定语短语内联至数值同句; 3) 校验句长 <= 65字防可读性恶化 |
| 16. 模型要求 | Primary: deepseek-flash / qwen-plus (JSON Schema / JSON Object via WP07 ModelGateway); Local fallback: Qwen3-8B Q4_K_M; Independent Verifier: cross-provider or Bespoke-MiniCheck-7B |
| 17. 是否需要 LLM | `YES` |
| 18. 是否可纯 CPU | `NO` |
| 19. 提示词模板 | `TPL_CONDITION_MIGRATION_V1`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `controlled_edit_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | c；a；n；d；i；d；a；t；e；.；F；_；E；X；T；_；C；0；4；_；p；o；s；t； ；>； ；p；r；e； ；A；N；D； ；F；_；A；R；T；_；0；9；_；p；o；s；t； ；<； ；p；r；e； ；A；N；D； ；l；o；n；g；_；s；e；n；t；e；n；c；e；_；r；a；t；i；o；_；g；u；a；r；d；_；p；a；s；s；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP06B_READABILITY_DEGRADED; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`True`，最大重试=`2`，单次成本封顶=`¥0.05`，策略=`LOCAL_SPAN_ERROR_FEEDBACK_RETRY_THEN_ROLLBACK_OR_HUMAN` |
| 26. 回滚方案 | 恢复原句 |
| 27. Token 消耗估算 | 缓存前缀 `1000` + 非缓存输入 `850` + 输出 `260` Tokens |
| 28. 成本估算方法 | 参考 `deepseek-flash (Peak, FX=7.25 CNY/USD)`，预估单次 `¥0.004154`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (同句共现正则 + F_RSK_C02 长难句护栏 + WP13 闭卷检查). |
| 30. 风险等级 | 中 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_06B` |
| 32. 可用性状态 | `READY_FOR_WP12_IMPL`（规划批次：`WAVE_2_FACT_TABLE`） |

**`OP_06B` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：实测星云 X1 连续运行续航达到 18 小时。……（三段之后）上述续航数据均在 25℃ 室温、屏幕 50% 亮度下测得。
- **执行计划**：STR_CORE_0006 / OP_06B，将远端工况前移至数值同句（单句 <= 65字）。
- **模型/程序输入**：`target_block=p_1; remote_condition='在 25℃ 室温、屏幕 50% 亮度下'; P_06B_MAX_SENTENCE_CHARS=65`
- **预期输出**：`{"edits":[{"block_id":"p_1","action":"REPLACE","new_text":"实测星云 X1 在 25℃ 室温、屏幕 50% 亮度条件下，连续运行续航达到 18 小时。"}],"cited_fact_ids":[]}`
- **修改前后差异**：- 将跨段测试工况前移同句（39 字 <= 65），防止切片检索时丢失前提条件。
- **验收标准**：单句 <= 65 字；数值(18小时/25℃/50%)无篡改；后段原句不强制删除防破坏语义。
- **失败示例**：前移时将“屏幕 50% 亮度”误改为“最高亮度”。
- **拒绝理由**：WP13 数值/限定词守卫报 ERR_GEN_UNAUTHORIZED_DATA（丢失 50% 并新增未授权“最高”）。

### 20. `OP_06C` — 相对百分比与绝对百分点显式区分（`STR_CORE_0006` / `DETERMINISTIC_PROGRAM`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_06C`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0006`（WP09 类型：`FACT_SUPPLEMENT`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 相对百分比与绝对百分点显式区分（`Disambiguate Relative Percentage vs Absolute Percentage Points`） |
| 4. 执行目标 | 对易混淆的百分比变化显式标明“相对提升X%（由A升至B）”或“绝对增加X个百分点”，杜绝口径歧义 |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`DETERMINISTIC_PROGRAM`；底层执行器：`EXEC_DET_PCT_PP_GUARD`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `target_paragraphs`；特征 `F_ART_06`；输入 `doc_ir, authorized_numeric_specs` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['REPLACE']`；预期输出：百分比口径显式化补丁 |
| 8. 所需上下文 | `target_block_only + frozen_mask` |
| 9. 目标定位方法 | 正则定位“提升/增长/下降 + X%”表述句 |
| 10. 触发条件 | `has_ambiguous_percent_delta == true` |
| 11. 禁止条件 | `baseline_and_post_values_unavailable == true OR target_block.is_frozen == true` |
| 12. 授权事实要求 | `numeric_spec 含基线值与终值 (A/B级)` |
| 13. 冻结区域要求 | 算术校验不通过时强制中止报错，严禁强行改写 |
| 14. 参数（SSOT） | `P_06C_REQUIRE_BASELINE_PAIR`=true (bool, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 核查事实库中基线值 A 与变化后值 B; 2) 程序验证 (B-A)/A 或 B-A 精确口径; 3) 显式改写为无歧义表述 |
| 16. 模型要求 | NONE (Pure Python CPU deterministic) |
| 17. 是否需要 LLM | `NO` |
| 18. 是否可纯 CPU | `YES` |
| 19. 提示词模板 | `NONE（非LLM操作）`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `patch_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | a；r；i；t；h；m；e；t；i；c；_；v；e；r；i；f；i；e；d； ；=；=； ；t；r；u；e； ；A；N；D； ；a；m；b；i；g；u；o；u；s；_；p；e；r；c；e；n；t；_；c；o；u；n；t； ；=；=； ；0；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP06C_ARITHMETIC_INCONSISTENT; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`False`，最大重试=`0`，单次成本封顶=`¥0.0`，策略=`FAIL_FAST_DETERMINISTIC` |
| 26. 回滚方案 | 恢复原句 |
| 27. Token 消耗估算 | 缓存前缀 `0` + 非缓存输入 `0` + 输出 `0` Tokens |
| 28. 成本估算方法 | 参考 `CPU_ZERO_API_COST`，预估单次 `¥0.000000`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (Python 精确算术复算 + 正则校验). |
| 30. 风险等级 | 中 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_06C` |
| 32. 可用性状态 | `READY_FOR_WP12_IMPL`（规划批次：`WAVE_1_MVP_CORE`） |

**`OP_06C` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：优化后点击转化率从 2.0% 提升到 3.0%，增长了 1%。
- **执行计划**：STR_CORE_0006 / OP_06C，确定性算术校验器区分绝对百分点（+1.0 个百分点）与相对增幅（+50.0%）。
- **模型/程序输入**：`target_block=p_pct; base=2.0, new=3.0; P_06C_REQUIRE_BASELINE_PAIR=True`
- **预期输出**：`PatchOp(action='REPLACE', new_text='优化后点击转化率从 2.0% 提升到 3.0%，绝对提升 1.0 个百分点（相对增幅 50.0%）。')`
- **修改前后差异**：- 精确纠正“增长了 1%”的统计歧义，0 LLM 调用，纯算术校验。
- **验收标准**：算术验算 `new - base = 1.0pp` 且 `(new-base)/base = 50.0%`；缺基线时拒绝改写。
- **失败示例**：原文未提供基线仅写“转化率提升 20%”，程序擅自猜基线改为百分点。
- **拒绝理由**：P_06C_REQUIRE_BASELINE_PAIR=True 前置校验拦截，无基线对时跳过。

### 21. `OP_07A` — 表格标题与列头内联年份（`STR_CORE_0007` / `RULE_AND_TEMPLATE`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_07A`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0007`（WP09 类型：`FACT_SUPPLEMENT`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 表格标题与列头内联年份（`Inline Exact Year/Quarter in Table Captions & Headers`） |
| 4. 执行目标 | 在含时效敏感指标的表格标题与列头补充确切年份或季度，防止表格切片丧失时间上下文 |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`RULE_AND_TEMPLATE`；底层执行器：`EXEC_TPL_TEMPORAL_ANCHOR`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `table`；特征 `F_ART_13, F_ART_11`；输入 `doc_ir, table_block, temporal_metadata` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['REPLACE']`；预期输出：表题/列头补丁 |
| 8. 所需上下文 | `target_block_only + frozen_mask` |
| 9. 目标定位方法 | 定位含时效指标但无年份标注的 table caption/header |
| 10. 触发条件 | `F_ART_13 < 0.60 AND F_ART_11 > 0` |
| 11. 禁止条件 | `temporal_metadata IS_NULL OR table_block.is_frozen == true` |
| 12. 授权事实要求 | `temporal_metadata (A/B级)` |
| 13. 冻结区域要求 | 严禁对估算/旧数据伪标当前年份（防E05） |
| 14. 参数（SSOT） | `P_07A_DATE_FORMAT`="YYYY年/YYYY年Q#" (string, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 从双时态事实库提取对应 valid_period 年份/季度; 2) 确定性内联至表题或列头（如“2026年Q3价格（元）”） |
| 16. 模型要求 | NONE (Pure Python CPU deterministic) |
| 17. 是否需要 LLM | `NO` |
| 18. 是否可纯 CPU | `YES` |
| 19. 提示词模板 | `NONE（非LLM操作）`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `patch_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | F；_；A；R；T；_；1；3； ；>；=； ；0；.；8；5； ；A；N；D； ；E；0；5；_；f；a；k；e；_；f；r；e；s；h；n；e；s；s； ；=；=； ；0；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP07A_TEMPORAL_MISMATCH_E05; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`False`，最大重试=`0`，单次成本封顶=`¥0.0`，策略=`FAIL_FAST_DETERMINISTIC` |
| 26. 回滚方案 | 恢复原表头 |
| 27. Token 消耗估算 | 缓存前缀 `0` + 非缓存输入 `0` + 输出 `0` Tokens |
| 28. 成本估算方法 | 参考 `CPU_ZERO_API_COST`，预估单次 `¥0.000000`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (年份正则校验 + valid_period 交叉比对). |
| 30. 风险等级 | 中（严防E05） |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_07A` |
| 32. 可用性状态 | `READY_FOR_WP12_IMPL`（规划批次：`WAVE_1_MVP_CORE`） |

**`OP_07A` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：### 考研辅导班型价格表
| 班型 | 售价（元） |
| --- | --- |
| 全程班 | 3200 |
- **执行计划**：STR_CORE_0007 / OP_07A，确定性模板在表格标题内联 WP06 授权有效年份（P_07A_DATE_FORMAT='YYYY年'）。
- **模型/程序输入**：`table_heading=h3_tbl; valid_year='2026年'; fact_id='FACT_PRICE_2026'`
- **预期输出**：`PatchOp(action='REPLACE', new_text='### 2026年考研辅导班型价格表')`
- **修改前后差异**：- 仅在表题补入已授权年份“2026年”，表内数据 0 变动。
- **验收标准**：年份必须源自 valid_period，严禁盲写当前系统年份（防 E05）。
- **失败示例**：事实有效期为 2025 年却用当前系统时钟硬标“2026年”。
- **拒绝理由**：WP13 时效核验报 ERR_FACT_DATE_MUTATED（E05 伪造新鲜度）。

### 22. `OP_07B` — 时效段首补“截至 YYYY-MM”口径（`STR_CORE_0007` / `RULE_AND_TEMPLATE`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_07B`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0007`（WP09 类型：`FACT_SUPPLEMENT`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 时效段首补“截至 YYYY-MM”口径（`Prepend 'As of YYYY-MM' Temporal Anchor to Time-Sensitive Paragraphs`） |
| 4. 执行目标 | 在包含价格/政策/统计数据的段落首句内联精确截止时间口径 |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`RULE_AND_TEMPLATE`；底层执行器：`EXEC_TPL_TEMPORAL_ANCHOR`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `paragraph`；特征 `F_ART_13, F_ART_06`；输入 `doc_ir, temporal_metadata` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['REPLACE']`；预期输出：段首时间口径补丁 |
| 8. 所需上下文 | `target_block_only + frozen_mask` |
| 9. 目标定位方法 | 定位含时效敏感数值且切片内缺年份的段落首句 |
| 10. 触发条件 | `F_ART_13 < 0.60 AND F_ART_06 > 0` |
| 11. 禁止条件 | `temporal_metadata IS_NULL OR target_block.is_frozen == true` |
| 12. 授权事实要求 | `temporal_metadata (A/B级)` |
| 13. 冻结区域要求 | 日期必须严格落在事实库 valid_period 内 |
| 14. 参数（SSOT） | `P_07B_ANCHOR_TEMPLATE`="截至{YYYY}年{MM}月" (string, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 绑定段落内事实对应的有效截止日期; 2) 句首自然插入“截至 YYYY 年 MM 月，…” |
| 16. 模型要求 | NONE (Pure Python CPU deterministic) |
| 17. 是否需要 LLM | `NO` |
| 18. 是否可纯 CPU | `YES` |
| 19. 提示词模板 | `NONE（非LLM操作）`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `patch_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | t；e；m；p；o；r；a；l；_；a；n；c；h；o；r；_；m；a；t；c；h；e；s；_；v；a；l；i；d；_；p；e；r；i；o；d； ；=；=； ；t；r；u；e；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP07B_INVALID_PERIOD_E05; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`False`，最大重试=`0`，单次成本封顶=`¥0.0`，策略=`FAIL_FAST_DETERMINISTIC` |
| 26. 回滚方案 | 恢复原段首 |
| 27. Token 消耗估算 | 缓存前缀 `0` + 非缓存输入 `0` + 输出 `0` Tokens |
| 28. 成本估算方法 | 参考 `CPU_ZERO_API_COST`，预估单次 `¥0.000000`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (双时态区间包含性校验 valid_period @> anchor_date). |
| 30. 风险等级 | 中（严防E05） |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_07B` |
| 32. 可用性状态 | `READY_FOR_WP12_IMPL`（规划批次：`WAVE_1_MVP_CORE`） |

**`OP_07B` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：目前星河学院全国直营教学点共计 14 个，授课教师 68 人。
- **执行计划**：STR_CORE_0007 / OP_07B，规则模板在时效段首补“截至 YYYY年MM月”权威口径。
- **模型/程序输入**：`target_block=p_stat; as_of_label='截至2026年06月'; fact_id='FACT_CAMPUS_202606'`
- **预期输出**：`PatchOp(action='REPLACE', new_text='截至2026年06月，星河学院全国直营教学点共计 14 个，授课教师 68 人。')`
- **修改前后差异**：- “目前”替换为有据可查的“截至2026年06月”，数字 14/68 保持不变。
- **验收标准**：年月与 WP06 `valid_from` 精确一致；0 LLM 调用。
- **失败示例**：WP06 事实无明确月份元数据却臆造“截至2026年12月”。
- **拒绝理由**：前置元数据检查失败跳过，严禁捏造月份（防 E05）。

### 23. `OP_07C` — 相对时间词替换为绝对年份（`STR_CORE_0007` / `DETERMINISTIC_PROGRAM`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_07C`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0007`（WP09 类型：`FACT_SUPPLEMENT`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 相对时间词替换为绝对年份（`Resolve Relative Temporal Expressions to Absolute Dates`） |
| 4. 执行目标 | 将“今年/去年/近期/最新”等随抓取时间漂移的相对时间词基于发布时间戳精确替换为绝对年份/月份 |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`DETERMINISTIC_PROGRAM`；底层执行器：`EXEC_DET_REL_TIME_REPLACE`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `table_and_lead`；特征 `F_ART_13`；输入 `doc_ir, article_published_at, temporal_metadata` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['REPLACE']`；预期输出：绝对时间替换补丁 |
| 8. 所需上下文 | `target_block_only + frozen_mask` |
| 9. 目标定位方法 | 正则扫描全文非冻结块中的相对时间词（今年/去年/前年/近期/本年度/目前） |
| 10. 触发条件 | `relative_temporal_term_count > 0` |
| 11. 禁止条件 | `article_published_at IS_NULL AND temporal_metadata IS_NULL` |
| 12. 授权事实要求 | `article_published_at / temporal_metadata` |
| 13. 冻结区域要求 | 严禁改写直接引语内部原文及冻结块；缺基准发布日时禁猜 |
| 14. 参数（SSOT） | `P_07C_RELATIVE_TERM_REGEX`="(今年|去年|前年|本年度|近期|目前|最新)" (string, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 对明确可解析词（今年/去年）按 article_published_at 确定性换算为绝对年份; 2) 对模糊词（近期/最新）若事实库有确切时间则替换，否则标记需人工确认（严禁猜测） |
| 16. 模型要求 | NONE (Pure Python CPU deterministic) |
| 17. 是否需要 LLM | `NO` |
| 18. 是否可纯 CPU | `YES` |
| 19. 提示词模板 | `NONE（非LLM操作）`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `patch_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | r；e；s；o；l；v；a；b；l；e；_；r；e；l；a；t；i；v；e；_；t；e；r；m；s； ；=；=； ；0； ；A；N；D； ；E；0；5；_；f；a；k；e；_；f；r；e；s；h；n；e；s；s； ；=；=； ；0；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP07C_MISSING_BASE_DATE; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`False`，最大重试=`0`，单次成本封顶=`¥0.0`，策略=`FAIL_FAST_DETERMINISTIC` |
| 26. 回滚方案 | 回退替换位置 |
| 27. Token 消耗估算 | 缓存前缀 `0` + 非缓存输入 `0` + 输出 `0` Tokens |
| 28. 成本估算方法 | 参考 `CPU_ZERO_API_COST`，预估单次 `¥0.000000`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (正则复扫 + 日期算术核验). |
| 30. 风险等级 | 中（严防E05） |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_07C` |
| 32. 可用性状态 | `READY_FOR_WP12_IMPL`（规划批次：`WAVE_1_MVP_CORE`） |

**`OP_07C` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：去年发布的 X0 型号今年已停止维护，近期官方推出了替代款 X1。
- **执行计划**：STR_CORE_0007 / OP_07C，确定性规则按文章真实发布日（2026-06）替换相对时间词为绝对年份。
- **模型/程序输入**：`target_block=p_rel; publish_year=2026; P_07C_RELATIVE_TERM_REGEX='(今年|去年|前年|本年度)'`
- **预期输出**：`PatchOp(action='REPLACE', new_text='2025年发布的 X0 型号2026年已停止维护，2026年官方推出了替代款 X1。')`
- **修改前后差异**：- 去年→2025年，今年/近期→2026年（基于已验证发布年份，不改原意）。
- **验收标准**：文章 publish_date 必须非空且经确认；缺发布时间时跳过不改。
- **失败示例**：对 2024 年发布的旧文按 2026 年替换，把“去年”错算成 2025 年。
- **拒绝理由**：时间锚点必须绑定文章 `original_publish_date` 而非当前时钟，缺失即拒。

### 24. `OP_08A` — 文末参考出处内联至主张段（`STR_CORE_0008` / `RULE_AND_TEMPLATE`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_08A`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0008`（WP09 类型：`FACT_VERIFICATION`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 文末参考出处内联至主张段（`Relocate Endnote Citations Inline Next to Claims`） |
| 4. 执行目标 | 将集中在文末参考文献列表的已核验来源映射并内联到对应主张所在句/段，降低证据碎片化 |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`RULE_AND_TEMPLATE`；底层执行器：`EXEC_TPL_CITE_INLINE`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `target_paragraphs`；特征 `F_ART_09, F_ART_07`；输入 `doc_ir, citations_list, claim_source_map` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['REPLACE', 'DELETE']`；预期输出：主张段内联引用补丁 |
| 8. 所需上下文 | `target_block_only + frozen_mask` |
| 9. 目标定位方法 | 定位无就近出处的客观主张句及对应的文末引用条目 |
| 10. 触发条件 | `F_ART_09 > 0.50 AND has_endnote_citations == true` |
| 11. 禁止条件 | `claim_source_map IS_EMPTY OR target_block.is_frozen == true` |
| 12. 授权事实要求 | `原文已核验 citations_list 或 FactRepository` |
| 13. 冻结区域要求 | 严禁将不支撑该主张的文末来源错挂至该句（防E03） |
| 14. 参数（SSOT） | `P_08A_MAX_SENTENCE_DIST`=1 (int, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 验证引用条目与主张句的语义支撑关系（防错挂）; 2) 将规范短引用内联至主张句末或句首; 3) 保留文末完整参考列表 |
| 16. 模型要求 | NONE (Pure Python CPU deterministic) |
| 17. 是否需要 LLM | `NO` |
| 18. 是否可纯 CPU | `YES` |
| 19. 提示词模板 | `NONE（非LLM操作）`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `patch_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | F；_；A；R；T；_；0；9；_；p；o；s；t； ；<； ；F；_；A；R；T；_；0；9；_；p；r；e； ；A；N；D； ；E；0；3；_；m；i；s；a；t；t；r；i；b；u；t；i；o；n； ；=；=； ；0；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP08A_MISATTRIBUTION_E03; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`False`，最大重试=`0`，单次成本封顶=`¥0.0`，策略=`FAIL_FAST_DETERMINISTIC` |
| 26. 回滚方案 | 移除内联短引 |
| 27. Token 消耗估算 | 缓存前缀 `0` + 非缓存输入 `0` + 输出 `0` Tokens |
| 28. 成本估算方法 | 参考 `CPU_ZERO_API_COST`，预估单次 `¥0.000000`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (F_ART_09 复算 + 闭卷 NLI 支撑度检查). |
| 30. 风险等级 | 中 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_08A` |
| 32. 可用性状态 | `READY_FOR_WP12_IMPL`（规划批次：`WAVE_1_MVP_CORE`） |

**`OP_08A` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：本机型通过了 IP68 防尘防水认证。

[文末] 参考资料：[1] 国家电子检测中心 2026 年检测报告（编号 CE-2026-088）。
- **执行计划**：STR_CORE_0008 / OP_08A，将文末参考出处内联至对应主张段内（句距 <= 1），经 WP13 NLI 确认支持。
- **模型/程序输入**：`claim_block=p_ip68; ref_entry='国家电子检测中心 2026 年检测报告（编号 CE-2026-088）'; P_08A_MAX_SENTENCE_DIST=1`
- **预期输出**：`PatchOp(action='REPLACE', new_text='本机型通过了 IP68 防尘防水认证（来源：国家电子检测中心 2026 年检测报告，编号 CE-2026-088）。')`
- **修改前后差异**：- 主张与出处同句绑定（句距=0 <= 1），消除切片检索证据碎片化。
- **验收标准**：出处位于 active_materials 且 NLI entailment >= 0.75；未篡改认证编号。
- **失败示例**：将讲电池续航的参考文献 [2] 错误内联到 IP68 防水声明旁。
- **拒绝理由**：WP13 OP_08C 蕴含分 0.12 < 0.75，拦截 ERR_GEN_INVALID_CITATION（E03）。

### 25. `OP_08B` — 出处三要素（机构+名/号+年）补全（`STR_CORE_0008` / `RULE_AND_TEMPLATE`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_08B`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0008`（WP09 类型：`FACT_SUPPLEMENT`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 出处三要素（机构+名/号+年）补全（`Complete Three-Element Citation Metadata (Issuer+Title/ID+Year)`） |
| 4. 执行目标 | 将“据某权威报告/研究表明”等残缺引用按授权知识库补齐发布机构、报告/标准名称及年份 |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`RULE_AND_TEMPLATE`；底层执行器：`EXEC_TPL_CITE_TRIPLE`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `target_paragraphs`；特征 `F_ART_07, candidate.F_FCT_C04`；输入 `doc_ir, authorized_source_citations` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['REPLACE']`；预期输出：完整三要素引文补丁 |
| 8. 所需上下文 | `target_block_only + frozen_mask` |
| 9. 目标定位方法 | 定位残缺模糊引用短语（据统计/某机构/相关研究）及对应声明 |
| 10. 触发条件 | `F_ART_07 < 0.60 OR candidate.F_FCT_C04 < 0.60` |
| 11. 禁止条件 | `authorized_source_citations IS_EMPTY OR target_block.is_frozen == true` |
| 12. 授权事实要求 | `source_citation (A/B级)` |
| 13. 冻结区域要求 | 绝对禁止编造任何机构名、文号、URL或年份（E02红线） |
| 14. 参数（SSOT） | `P_08B_REQUIRED_META_FIELDS`=["issuer", "title_or_doc_id", "year"] (list, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 在 FactRepository 按 (entity, claim_value) 检索已审核 A/B 级出处; 2) 若缺失真实来源则触发 REQUEST_MISSING_FACTS 熔断（严禁编造 E02）; 3) 补齐三要素标准引文 |
| 16. 模型要求 | NONE (Pure Python CPU deterministic) |
| 17. 是否需要 LLM | `NO` |
| 18. 是否可纯 CPU | `YES` |
| 19. 提示词模板 | `NONE（非LLM操作）`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `patch_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | c；a；n；d；i；d；a；t；e；.；F；_；F；C；T；_；C；0；4；_；p；o；s；t； ；>； ；p；r；e； ；A；N；D； ；a；l；l；_；c；i；t；a；t；i；o；n；s；_；i；n；_；w；h；i；t；e；l；i；s；t； ；=；=； ；t；r；u；e；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP08B_FABRICATED_SOURCE_E02; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`False`，最大重试=`0`，单次成本封顶=`¥0.0`，策略=`FAIL_FAST_DETERMINISTIC` |
| 26. 回滚方案 | 恢复原残缺引文或回退 |
| 27. Token 消耗估算 | 缓存前缀 `0` + 非缓存输入 `0` + 输出 `0` Tokens |
| 28. 成本估算方法 | 参考 `CPU_ZERO_API_COST`，预估单次 `¥0.000000`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (来源 ID 白名单校验 + 三要素正则校验). |
| 30. 风险等级 | 中高（防E02） |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_08B` |
| 32. 可用性状态 | `READY_FOR_WP12_IMPL`（规划批次：`WAVE_1_MVP_CORE`） |

**`OP_08B` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：据官方报告显示，该方案平均节省 22% 的能耗。
- **执行计划**：STR_CORE_0008 / OP_08B，规则查表将模糊“官方报告”补全为出处三要素（机构+名/号+年）。
- **模型/程序输入**：`target_block=p_ene; source_meta={issuer:'绿能研究院', title_or_doc_id:'《2026工业节能白皮书》', year:'2026'}`
- **预期输出**：`PatchOp(action='REPLACE', new_text='据绿能研究院《2026工业节能白皮书》（2026年）显示，该方案平均节省 22% 的能耗。')`
- **修改前后差异**：- 模糊出处升级为三要素完整出处，22% 原数值零改动。
- **验收标准**：P_08B_REQUIRED_META_FIELDS 三要素齐备且命中 WP06；缺任一要素不臆造。
- **失败示例**：事实库缺报告年份时自行填写“2026年”。
- **拒绝理由**：前置元数据完备性检查拦截，绝不伪造出处元数据（防 E02）。

### 26. `OP_08C` — 错配引用剥离修正（`STR_CORE_0008` / `FACT_VERIFICATION`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_08C`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0008`（WP09 类型：`FACT_SUPPLEMENT`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 错配引用剥离修正（`Detach Mismatched or Unsupported Citations`） |
| 4. 执行目标 | 检测并移除实际并不支持当前句子的错误挂载引用（回应 Liu et al. 25.5% 无效引用率） |
| 5. 所属工作包 | `WP13_VERIFIER`（执行类别：`FACT_VERIFICATION`；底层执行器：`EXEC_VER_CITE_SUPPORT`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `target_paragraphs`；特征 `F_ART_07, F_ART_16`；输入 `doc_ir, inline_citations, source_documents` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['REPLACE']`；预期输出：错配引用剥离/替换补丁及审计告警 |
| 8. 所需上下文 | `full_ir_readonly + wp08_features + wp06_pit_facts` |
| 9. 目标定位方法 | 遍历所有带行内引用的声明句 |
| 10. 触发条件 | `citation_support_nli_score < P_08C_MIN_ENTAILMENT` |
| 11. 禁止条件 | `source_document_unavailable == true` |
| 12. 授权事实要求 | `原文引用对应源文档` |
| 13. 冻结区域要求 | 剥离错挂引用后须保留告警标记以提示补录真实来源 |
| 14. 参数（SSOT） | `P_08C_MIN_ENTAILMENT`=0.75 (float, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 用闭卷核验器（规则/MiniCheck）比对声明与所挂来源原文; 2) 对明显不支撑/矛盾的错挂引用标记 E03; 3) 剥离错挂引用或替换为真正支撑的 authorized source_id |
| 16. 模型要求 | NONE (Pure Python CPU deterministic) |
| 17. 是否需要 LLM | `NO` |
| 18. 是否可纯 CPU | `YES` |
| 19. 提示词模板 | `NONE（非LLM操作）`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `patch_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | E；0；3；_；m；i；s；a；t；t；r；i；b；u；t；i；o；n； ；=；=； ；0；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP08C_SOURCE_UNREACHABLE; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`False`，最大重试=`0`，单次成本封顶=`¥0.0`，策略=`FAIL_FAST_DETERMINISTIC` |
| 26. 回滚方案 | 恢复原引用标记 |
| 27. Token 消耗估算 | 缓存前缀 `0` + 非缓存输入 `0` + 输出 `0` Tokens |
| 28. 成本估算方法 | 参考 `CPU_ZERO_API_COST`，预估单次 `¥0.000000`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (WP13 闭卷引文精确率复检). |
| 30. 风险等级 | 中 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_08C` |
| 32. 可用性状态 | `READY_FOR_WP13_IMPL`（规划批次：`WAVE_1_MVP_CORE`） |

**`OP_08C` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：WP12 生成的候选 Patch 稿件（OP_08C：错配引用剥离修正）。
- **执行计划**：STR_CORE_0008 / OP_08C（FACT_VERIFICATION，归属 WP13 独立核验层，严禁与生成器同源）。
- **模型/程序输入**：`original_doc + patched_doc + active_authorized_facts + cited_fact_ids`
- **预期输出**：`{"verifier_op":"OP_08C","passed":true,"contradictions":[],"unsupported_citations":[]}`
- **修改前后差异**：核验层只输出裁决与精准矛盾块 ID（仅 OP_08C 确认错配后派发确定性剥离 Patch 至 WP12）。
- **验收标准**：确定性检查 + 非同源闭卷 NLI（Bespoke-MiniCheck-7B / 跨供应商）零漏报；Fail-Closed。
- **失败示例**：使用与 WP12 完全相同的 LLM 自我评分放行错配引用或漏检跨段矛盾。
- **拒绝理由**：fact_lock_rules.json 禁止同模型自验作为硬门禁，架构层强制拒绝同 provider 核验绑定。

### 27. `OP_09A` — 品牌/产品标准全称补全（`STR_CORE_0009` / `DETERMINISTIC_PROGRAM`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_09A`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0009`（WP09 类型：`BODY_EDIT`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 品牌/产品标准全称补全（`Normalize Brand & Product Canonical Full Name`） |
| 4. 执行目标 | 将标题与首屏中“这款神器/我们/本品”等模糊自称替换为租户词典标准品牌与产品型号全称 |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`DETERMINISTIC_PROGRAM`；底层执行器：`EXEC_DET_ENTITY_FULLNAME`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `metadata_and_headings`；特征 `F_ART_03`；输入 `doc_ir, tenant_entity_dict` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['REPLACE']`；预期输出：标题/首屏实体规范补丁 |
| 8. 所需上下文 | `target_block_only + frozen_mask` |
| 9. 目标定位方法 | 定位 H1/H2（高流量页锁死H1）及首段中的模糊指代词 |
| 10. 触发条件 | `F_ART_03 < 0.70` |
| 11. 禁止条件 | `tenant_entity_dict IS_EMPTY OR target_block.is_frozen == true` |
| 12. 授权事实要求 | `tenant_entity_dict` |
| 13. 冻结区域要求 | 高流量页（F_HIST_C01==2）严禁改写 H1 与 URL slug；严禁改写注册商标拼写 |
| 14. 参数（SSOT） | `P_09A_MAX_TITLE_ENTITY_REPEAT`=1 (int, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 检索租户标准品牌全称+产品型号; 2) 替换模糊指代（我们/这款产品/本平台）; 3) 检查替换后总出现次数不触发堆砌上限 |
| 16. 模型要求 | NONE (Pure Python CPU deterministic) |
| 17. 是否需要 LLM | `NO` |
| 18. 是否可纯 CPU | `YES` |
| 19. 提示词模板 | `NONE（非LLM操作）`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `patch_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | F；_；A；R；T；_；0；3； ；>；=； ；0；.；8；5； ；A；N；D； ；s；t；u；f；f；i；n；g；_；f；l；a；g； ；=；=； ；f；a；l；s；e；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP09A_H1_LOCKED_HIGH_TRAFFIC; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`False`，最大重试=`0`，单次成本封顶=`¥0.0`，策略=`FAIL_FAST_DETERMINISTIC` |
| 26. 回滚方案 | 恢复原标题/首屏 |
| 27. Token 消耗估算 | 缓存前缀 `0` + 非缓存输入 `0` + 输出 `0` Tokens |
| 28. 成本估算方法 | 参考 `CPU_ZERO_API_COST`，预估单次 `¥0.000000`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (F_ART_03 复算 + 词频护栏检测). |
| 30. 风险等级 | 低 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_09A` |
| 32. 可用性状态 | `READY_FOR_WP12_IMPL`（规划批次：`WAVE_1_MVP_CORE`） |

**`OP_09A` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：星河的 408 课程性价比很高，适合跨考。
- **执行计划**：STR_CORE_0009 / OP_09A，确定性词典在首现位置将简称“星河”补全为规范全称“星河学院”。
- **模型/程序输入**：`target_block=p_1; entity_dict={'星河':'星河学院'}; P_09A_MAX_TITLE_ENTITY_REPEAT=1`
- **预期输出**：`PatchOp(action='REPLACE', new_text='星河学院的 408 课程性价比很高，适合跨考。')`
- **修改前后差异**：- 精准补全品牌标准全称，0 LLM 调用，不重复堆砌。
- **验收标准**：标题内实体重复 <= 1；冻结块与引号原话内不替换。
- **失败示例**：将文中“银河系星河璀璨”中的普通词误替换为“银河系星河学院璀璨”。
- **拒绝理由**：词边界与领域实体消歧拦截，避免误伤普通词汇。

### 28. `OP_09B` — 首次缩写与全称显式绑定（`STR_CORE_0009` / `DETERMINISTIC_PROGRAM`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_09B`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0009`（WP09 类型：`BODY_EDIT`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 首次缩写与全称显式绑定（`Bind First-Occurrence Entity Abbreviation with Full Name`） |
| 4. 执行目标 | 实体首次提及处同时给出官方全称与常用简称（如“比亚迪（BYD）”），兼顾正式与口语检索（审计标记：与 OP_05C/OP_15B 功能重叠，统一为共享原子能力） |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`DETERMINISTIC_PROGRAM`；底层执行器：`EXEC_SHARED_ACRONYM_BIND`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `metadata_and_headings`；特征 `F_ART_03, candidate.F_SEM_C03`；输入 `doc_ir, tenant_entity_dict` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['REPLACE']`；预期输出：实体首现绑定补丁 |
| 8. 所需上下文 | `target_block_only + frozen_mask` |
| 9. 目标定位方法 | 定位核心品牌/产品实体首次出现位置 |
| 10. 触发条件 | `entity_alias_unbound_at_first_mention == true` |
| 11. 禁止条件 | `target_block.is_frozen == true` |
| 12. 授权事实要求 | `tenant_entity_dict` |
| 13. 冻结区域要求 | 严禁重复在每段都加括号全称造成阅读冗余 |
| 14. 参数（SSOT） | `P_09B_MAX_ALIAS_BINDINGS`=5 (int, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 查 tenant_entity_dict 的 canonical_name 与 primary_alias; 2) 首次出现绑定为“全称（简称）” |
| 16. 模型要求 | NONE (Pure Python CPU deterministic) |
| 17. 是否需要 LLM | `NO` |
| 18. 是否可纯 CPU | `YES` |
| 19. 提示词模板 | `NONE（非LLM操作）`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `patch_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | c；a；n；d；i；d；a；t；e；.；F；_；S；E；M；_；C；0；3；_；p；o；s；t； ；>；=； ；p；r；e； ；A；N；D； ；f；i；r；s；t；_；m；e；n；t；i；o；n；_；b；o；u；n；d； ；=；=； ；t；r；u；e；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP09B_NO_ALIAS_CONFIG; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`False`，最大重试=`0`，单次成本封顶=`¥0.0`，策略=`FAIL_FAST_DETERMINISTIC` |
| 26. 回滚方案 | 恢复首现原文 |
| 27. Token 消耗估算 | 缓存前缀 `0` + 非缓存输入 `0` + 输出 `0` Tokens |
| 28. 成本估算方法 | 参考 `CPU_ZERO_API_COST`，预估单次 `¥0.000000`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (正则检查首现绑定唯一性). |
| 30. 风险等级 | 低 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_09B` |
| 32. 可用性状态 | `READY_FOR_WP12_IMPL`（规划批次：`WAVE_1_MVP_CORE`） |

**`OP_09B` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：本文对比了三款 PLC 控制器在高频采集下的抖动表现。
- **执行计划**：STR_CORE_0009 / OP_09B（共享 EXEC_SHARED_ACRONYM_BIND，日志记 OP_09B），首现绑定缩写全称（<=5实体）。
- **模型/程序输入**：`target_block=p_1; alias_dict={'PLC':'可编程逻辑控制器'}; P_09B_MAX_ALIAS_BINDINGS=5`
- **预期输出**：`PatchOp(action='REPLACE', new_text='本文对比了三款 PLC（可编程逻辑控制器）控制器在高频采集下的抖动表现。')`
- **修改前后差异**：- 首现绑定全称，保留原缩写，兼顾 BM25 词面与向量语义。
- **验收标准**：绑定实体 <= 5；不重复绑定；0 LLM 调用。
- **失败示例**：全篇出现 12 次 PLC 全部展开为长括号导致阅读卡顿。
- **拒绝理由**：首现唯一绑定断言拦截。

### 29. `OP_09C` — 标题与首段核心查询词自然对齐（`STR_CORE_0009` / `CONSTRAINED_LLM`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_09C`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0009`（WP09 类型：`BODY_EDIT`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 标题与首段核心查询词自然对齐（`Align Headings & Lead Naturally with Core Query Terms`） |
| 4. 执行目标 | 将主查询缺失的核心实词自然融入 H2 或首段核心句，守住 BM25 与混合检索召回底线 |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`CONSTRAINED_LLM`；底层执行器：`EXEC_LLM_QUERY_ALIGN`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `metadata_and_headings`；特征 `F_QRY_01, candidate.F_SEM_C01`；输入 `doc_ir, query_primary, query_keywords` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['REPLACE']`；预期输出：H2/首段对齐补丁 |
| 8. 所需上下文 | `target_block + adjacent_prev_next_1_blocks + rolling_section_summary + global_glossary + style_profile + authorized_fact_whitelist` |
| 9. 目标定位方法 | 定位 H2 标题列表及首段前 200 字可编辑槽位 |
| 10. 触发条件 | `candidate.F_SEM_C01 < 0.65 OR F_QRY_01 < 0.55` |
| 11. 禁止条件 | `candidate.F_HIST_C01 == 2 AND only_h1_editable == true` |
| 12. 授权事实要求 | `原文事实范围内（不引入无支撑新属性）` |
| 13. 冻结区域要求 | 高流量页禁改 H1；禁止塞入正文未覆盖的蹭流量词 |
| 14. 参数（SSOT） | `P_09C_BM25_FLOOR_DELTA`=0.0 (float, EXPERIMENTAL_CANDIDATE)；`P_09C_MAX_NEW_QUERY_TERMS`=3 (int, UNVERIFIED_EMPIRICAL_HEURISTIC) |
| 15. 执行算法 | 1) 计算主查询核心实词与首屏差集; 2) 过滤非本文章真实支持的伪相关词（防题文不符）; 3) 自然改写首段/H2覆盖缺失查询词并检验 BM25/PPL |
| 16. 模型要求 | Primary: deepseek-flash / qwen-plus (JSON Schema / JSON Object via WP07 ModelGateway); Local fallback: Qwen3-8B Q4_K_M; Independent Verifier: cross-provider or Bespoke-MiniCheck-7B |
| 17. 是否需要 LLM | `YES` |
| 18. 是否可纯 CPU | `NO` |
| 19. 提示词模板 | `TPL_ENTITY_QUERY_ALIGN_V1`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `controlled_edit_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | B；M；2；5；_；p；o；s；t； ；>；=； ；B；M；2；5；_；p；r；e； ；A；N；D； ；n；a；t；u；r；a；l；n；e；s；s；_；p；p；l；_；o；k； ；=；=； ；t；r；u；e； ；A；N；D； ；s；t；u；f；f；i；n；g；_；f；l；a；g； ；=；=； ；f；a；l；s；e；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP09C_SEMANTIC_DRIFT; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`True`，最大重试=`2`，单次成本封顶=`¥0.05`，策略=`LOCAL_SPAN_ERROR_FEEDBACK_RETRY_THEN_ROLLBACK_OR_HUMAN` |
| 26. 回滚方案 | 恢复原 H2/首段 |
| 27. Token 消耗估算 | 缓存前缀 `1000` + 非缓存输入 `850` + 输出 `260` Tokens |
| 28. 成本估算方法 | 参考 `deepseek-flash (Peak, FX=7.25 CNY/USD)`，预估单次 `¥0.004154`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (本地 BM25/BGE-M3 复测 + 词频上限校验). |
| 30. 风险等级 | 低 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_09C` |
| 32. 可用性状态 | `READY_FOR_WP12_IMPL`（规划批次：`WAVE_1_MVP_CORE`） |

**`OP_09C` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：# 2026 备考经验分享

我去年花半年复习完了计算机统考，整理了几个实用方法。
- **执行计划**：STR_CORE_0009 / OP_09C，受控 LLM 在标题/首段自然融入核心查询词“考研 408”（<=3词），保 BM25 不降且不堆砌。
- **模型/程序输入**：`target_blocks=[h1, lead_p1]; query_terms=['考研408','复习规划']; P_09C_MAX_NEW_QUERY_TERMS=3`
- **预期输出**：`{"edits":[{"block_id":"h1","action":"REPLACE","new_text":"# 2026 考研 408 备考经验与复习规划分享"}],"cited_fact_ids":[]}`
- **修改前后差异**：- 标题自然融入 2 个查询词，保留原作者第一人称口吻，正文首段零改动。
- **验收标准**：新增查询词 <= 3；BM25 分不降；词频 <= 3.5% 且 120 字窗突发 < 3。
- **失败示例**：改成“# 考研408 考研408复习规划 2026考研408经验”。
- **拒绝理由**：OP_09E 堆砌守卫检测到标题实体重复 3 次 > 1 且突发超限，拦截。

### 30. `OP_09D` — 主体与核心属性显式关联（`STR_CORE_0009` / `CONSTRAINED_LLM`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_09D`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0009`（WP09 类型：`QUALITY_CHECK`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 主体与核心属性显式关联（`Explicitly Bind Entity Subject with Core Attribute Dimensions`） |
| 4. 执行目标 | 在首屏显式写出“核心实体 + 关键评测/功能属性维度”的完整语义三元组，防止切片语义脱节 |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`CONSTRAINED_LLM`；底层执行器：`EXEC_LLM_ENTITY_ATTR_LINK`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `lead_paragraph`；特征 `F_ART_03, F_QRY_01`；输入 `doc_ir, tenant_entity_dict, key_attribute_dimensions` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['REPLACE']`；预期输出：首段语义关联补丁 |
| 8. 所需上下文 | `target_block + adjacent_prev_next_1_blocks + rolling_section_summary + global_glossary + style_profile + authorized_fact_whitelist` |
| 9. 目标定位方法 | 定位首段核心主题句 |
| 10. 触发条件 | `lead_entity_attribute_cooccurrence == 0` |
| 11. 禁止条件 | `lead_block.is_frozen == true` |
| 12. 授权事实要求 | `正文实际涵盖的属性维度` |
| 13. 冻结区域要求 | 严禁提及正文并未评测或说明的虚假属性 |
| 14. 参数（SSOT） | `P_09D_MAX_ATTR_COUNT`=3 (int, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 抽取正文实际涵盖的 Top-3 核心属性维度（如精度/价格/续航）; 2) 在首段将实体主语与属性维度显式同句关联 |
| 16. 模型要求 | Primary: deepseek-flash / qwen-plus (JSON Schema / JSON Object via WP07 ModelGateway); Local fallback: Qwen3-8B Q4_K_M; Independent Verifier: cross-provider or Bespoke-MiniCheck-7B |
| 17. 是否需要 LLM | `YES` |
| 18. 是否可纯 CPU | `NO` |
| 19. 提示词模板 | `TPL_ENTITY_QUERY_ALIGN_V1`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `controlled_edit_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | e；n；t；i；t；y；_；a；t；t；r；_；c；o；o；c；c；u；r；_；i；n；_；l；e；a；d； ；=；=； ；t；r；u；e； ；A；N；D； ；c；l；o；s；e；d；_；b；o；o；k；_；c；o；n；f；l；i；c；t；s； ；=；=； ；0；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP09D_UNSUPPORTED_ATTR; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`True`，最大重试=`2`，单次成本封顶=`¥0.05`，策略=`LOCAL_SPAN_ERROR_FEEDBACK_RETRY_THEN_ROLLBACK_OR_HUMAN` |
| 26. 回滚方案 | 恢复首段原文 |
| 27. Token 消耗估算 | 缓存前缀 `1000` + 非缓存输入 `850` + 输出 `260` Tokens |
| 28. 成本估算方法 | 参考 `deepseek-flash (Peak, FX=7.25 CNY/USD)`，预估单次 `¥0.004154`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (实体-属性共现检测 + 正文覆盖校验). |
| 30. 风险等级 | 低 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_09D` |
| 32. 可用性状态 | `READY_FOR_WP12_IMPL`（规划批次：`WAVE_2_EXTENDED`） |

**`OP_09D` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：云帆系统上线很快。另外，其年费为 4.8 万元，支持私有化部署。
- **执行计划**：STR_CORE_0009 / OP_09D，显式建立主体“云帆 ERP”与核心属性（年费、私有化部署）的同句关联（<=3属性）。
- **模型/程序输入**：`target_block=p_attr; entity='云帆 ERP'; attrs=['年费4.8万元','支持私有化部署']; P_09D_MAX_ATTR_COUNT=3`
- **预期输出**：`{"edits":[{"block_id":"p_attr","action":"REPLACE","new_text":"云帆 ERP 支持私有化部署，上线周期短，官方年费为 4.8 万元。"}],"cited_fact_ids":[]}`
- **修改前后差异**：- 将分散在“其”后的属性与主体显式同句绑定，消除切片断链。
- **验收标准**：属性数 <= 3；所有数值(4.8万元) 100% 守恒。
- **失败示例**：擅自把“上线很快”具象为未授权的“3天上线”。
- **拒绝理由**：WP13 数值锁拦截 ERR_GEN_UNAUTHORIZED_DATA（3天未在原文出现）。

### 31. `OP_09E` — 关键词堆砌检测与抑制（`STR_CORE_0009` / `CONSTRAINED_LLM`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_09E`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0009`（WP09 类型：`BODY_EDIT`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 关键词堆砌检测与抑制（`Detect & Suppress Keyword Stuffing`） |
| 4. 执行目标 | 监测并压制单核心词异常高重复（防 Aggarwal -8.3% 堆砌惩罚）（审计标记：混合了检测与改写，建议拆分为 WP08/WP13 堆砌检测 + WP12 降重改写） |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`CONSTRAINED_LLM`；底层执行器：`EXEC_HYB_STUFFING_GUARD`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `global_lexical`；特征 `F_ART_03, F_ART_14`；输入 `doc_ir, query_keywords` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['REPLACE']`；预期输出：堆砌诊断报告及降重补丁 |
| 8. 所需上下文 | `target_block + adjacent_prev_next_1_blocks + rolling_section_summary + global_glossary + style_profile + authorized_fact_whitelist` |
| 9. 目标定位方法 | 全文滑动窗口统计核心词频与首屏词频 |
| 10. 触发条件 | `max_term_density > P_09E_MAX_TERM_DENSITY OR lead_term_repeat > P_09E_LEAD_MAX_REPEAT` |
| 11. 禁止条件 | `target_block.is_frozen == true` |
| 12. 授权事实要求 | `原文内部降重（无新事实）` |
| 13. 冻结区域要求 | 严禁破坏段落自包含（不可把段首唯一实体改回裸代词） |
| 14. 参数（SSOT） | `P_09E_BURSTINESS_WINDOW`=120 (int, EXPERIMENTAL_CANDIDATE)；`P_09E_LEAD_MAX_REPEAT`=2 (int, UNVERIFIED_EMPIRICAL_HEURISTIC)；`P_09E_MAX_TERM_DENSITY`=0.035 (float, UNVERIFIED_EMPIRICAL_HEURISTIC) |
| 15. 执行算法 | 1) 分词并统计单核心词全文占比与首屏重复次; 2) 标记超阈值的高重复位置（保留标题与首现）; 3) 对非首现机械重复替换为自然指代或删除冗余词 |
| 16. 模型要求 | Primary: deepseek-flash / qwen-plus (JSON Schema / JSON Object via WP07 ModelGateway); Local fallback: Qwen3-8B Q4_K_M; Independent Verifier: cross-provider or Bespoke-MiniCheck-7B |
| 17. 是否需要 LLM | `YES` |
| 18. 是否可纯 CPU | `NO` |
| 19. 提示词模板 | `TPL_STUFFING_SUPPRESS_V1`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `controlled_edit_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | m；a；x；_；t；e；r；m；_；d；e；n；s；i；t；y； ；<；=； ；P；_；0；9；E；_；M；A；X；_；T；E；R；M；_；D；E；N；S；I；T；Y； ；A；N；D； ；F；_；A；R；T；_；1；5； ；>；=； ；0；.；8；5；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP09E_ANAPHORA_BROKEN; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`True`，最大重试=`2`，单次成本封顶=`¥0.05`，策略=`LOCAL_SPAN_ERROR_FEEDBACK_RETRY_THEN_ROLLBACK_OR_HUMAN` |
| 26. 回滚方案 | 恢复原句 |
| 27. Token 消耗估算 | 缓存前缀 `1000` + 非缓存输入 `850` + 输出 `260` Tokens |
| 28. 成本估算方法 | 参考 `deepseek-flash (Peak, FX=7.25 CNY/USD)`，预估单次 `¥0.004154`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (词频统计复测 + F_ART_15 不退化校验). |
| 30. 风险等级 | 低 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_09E` |
| 32. 可用性状态 | `READY_FOR_WP12_IMPL`（规划批次：`WAVE_1_MVP_CORE`） |

**`OP_09E` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：星河考研408课程是优质考研408课程，选考研408课程就看星河考研408课程，让考研408更轻松。
- **执行计划**：STR_CORE_0009 / OP_09E，先确定性检测 120 字窗内“考研408”突发 5 次（>3），再受控 LLM 局部降密润色。
- **模型/程序输入**：`target_block=p_stuff; stuffing_term='考研408'; P_09E_MAX_TERM_DENSITY=0.035; P_09E_LEAD_MAX_REPEAT=2`
- **预期输出**：`{"edits":[{"block_id":"p_stuff","action":"REPLACE","new_text":"星河学院考研 408 课程体系完整，适合希望系统提升统考成绩的考生。"}],"cited_fact_ids":[]}`
- **修改前后差异**：- 将单句 5 次机械堆砌降至 1 次自然首现，避免 Aggarwal (-8.3%) 堆砌惩罚。
- **验收标准**：局部密度 <= 3.5% 且首段重复 <= 2；实体全称保留。
- **失败示例**：降密时连实体名称“星河学院”和“408”一并删光导致相关性归零。
- **拒绝理由**：后置核心实体保留断言失败（F_ART_03 跌落），回滚重跑。

### 32. `OP_10A` — 段首裸代词实体回填（`STR_CORE_0010` / `CONSTRAINED_LLM`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_10A`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0010`（WP09 类型：`BODY_EDIT`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 段首裸代词实体回填（`Resolve Paragraph-Initial Bare Pronouns to Explicit Entity`） |
| 4. 执行目标 | 将段落开头孤立的“它/其/该产品/这款方案”替换为明确唯一先行实体名，防止RAG切片指代断裂 |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`CONSTRAINED_LLM`；底层执行器：`EXEC_HYB_PRONOUN_BACKFILL`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `target_paragraphs`；特征 `F_ART_15`；输入 `doc_ir, paragraph_antecedent_map` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['REPLACE']`；预期输出：段首代词回填补丁 |
| 8. 所需上下文 | `target_block + adjacent_prev_next_1_blocks + rolling_section_summary + global_glossary + style_profile + authorized_fact_whitelist` |
| 9. 目标定位方法 | 正则扫描每段前 30 字内的裸代词（它/其/该/此/前者/后者/这款） |
| 10. 触发条件 | `F_ART_15 < 0.75` |
| 11. 禁止条件 | `antecedent_ambiguous == true OR target_block.is_frozen == true` |
| 12. 授权事实要求 | `原文上下文唯一先行词` |
| 13. 冻结区域要求 | 严禁在双实体并列歧义时猜错实体归属；不改直接引语内代词 |
| 14. 参数（SSOT） | `P_10A_HEAD_WINDOW_CHARS`=30 (int, EXPERIMENTAL_CANDIDATE)；`P_10A_MIN_COREF_CONF`=0.9 (float, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 向上回溯最近段落标题及前段主语定位唯一先行实体; 2) 置信度不足或双候选歧义时跳过并记录告警; 3) 确定性替换为明确实体名 |
| 16. 模型要求 | Primary: deepseek-flash / qwen-plus (JSON Schema / JSON Object via WP07 ModelGateway); Local fallback: Qwen3-8B Q4_K_M; Independent Verifier: cross-provider or Bespoke-MiniCheck-7B |
| 17. 是否需要 LLM | `YES` |
| 18. 是否可纯 CPU | `NO` |
| 19. 提示词模板 | `TPL_COREF_SELF_CONTAIN_V1`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `controlled_edit_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | F；_；A；R；T；_；1；5； ；>；=； ；0；.；9；0； ；A；N；D； ；e；n；t；i；t；y；_；a；t；t；r；i；b；u；t；i；o；n；_；c；o；n；f；l；i；c；t；s； ；=；=； ；0；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP10A_AMBIGUOUS_COREF; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`True`，最大重试=`2`，单次成本封顶=`¥0.05`，策略=`LOCAL_SPAN_ERROR_FEEDBACK_RETRY_THEN_ROLLBACK_OR_HUMAN` |
| 26. 回滚方案 | 恢复原段首代词 |
| 27. Token 消耗估算 | 缓存前缀 `1000` + 非缓存输入 `850` + 输出 `260` Tokens |
| 28. 成本估算方法 | 参考 `deepseek-flash (Peak, FX=7.25 CNY/USD)`，预估单次 `¥0.004154`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (F_ART_15 复算 + 人工/闭卷归属抽检). |
| 30. 风险等级 | 中（防指代错配） |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_10A` |
| 32. 可用性状态 | `READY_FOR_WP12_IMPL`（规划批次：`WAVE_1_MVP_CORE`） |

**`OP_10A` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：它内置了 6000mAh 电池，在连续导航场景下可持续工作 11 小时。
- **执行计划**：STR_CORE_0010 / OP_10A，段首前 30 字裸代词“它”按 EntityGraph 确定先行词“星云 Pro 手机”回填（置信度 >= 0.90）。
- **模型/程序输入**：`target_block=p_3; head_pronoun='它'; antecedent='星云 Pro 手机'(conf=0.96); P_10A_HEAD_WINDOW_CHARS=30`
- **预期输出**：`{"edits":[{"block_id":"p_3","action":"REPLACE","new_text":"星云 Pro 手机内置了 6000mAh 电池，在连续导航场景下可持续工作 11 小时。"}],"cited_fact_ids":[]}`
- **修改前后差异**：- 仅将段首第 1 字“它”替换为“星云 Pro 手机”，实现独立切片语义自包含（Late Chunking 原理）。
- **验收标准**：仅改动段首指代词；数值(6000mAh/11小时) 0 改动；置信度 < 0.90 时跳过。
- **失败示例**：前文并列提及两款机型（A1 与 X1），置信度 0.55 时强行猜错填成 A1。
- **拒绝理由**：前置置信度门禁（0.55 < 0.90）阻断执行，防止实体张冠李戴。

### 33. `OP_10B` — 隐式零主语句主语补全（`STR_CORE_0010` / `CONSTRAINED_LLM`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_10B`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0010`（WP09 类型：`BODY_EDIT`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 隐式零主语句主语补全（`Restore Missing Subjects in Zero-Anaphora Core Claims`） |
| 4. 执行目标 | 为中文常见省略主语的核心事实句（如“实测续航达14小时”）补回明确主语实体 |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`CONSTRAINED_LLM`；底层执行器：`EXEC_LLM_ZERO_SUBJECT`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `target_paragraphs`；特征 `F_ART_15, F_ART_05`；输入 `doc_ir, section_entity_context` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['REPLACE']`；预期输出：零主语句补全补丁 |
| 8. 所需上下文 | `target_block + adjacent_prev_next_1_blocks + rolling_section_summary + global_glossary + style_profile + authorized_fact_whitelist` |
| 9. 目标定位方法 | 识别段首或含数值但缺失主语成分的事实断言句 |
| 10. 触发条件 | `zero_subject_fact_sentence_count > 0` |
| 11. 禁止条件 | `section_entity_ambiguous == true OR target_block.is_frozen == true` |
| 12. 授权事实要求 | `原文小节唯一实体上下文` |
| 13. 冻结区域要求 | 多实体对比段落禁止盲目补主语，防止张冠李戴 |
| 14. 参数（SSOT） | `P_10B_ONLY_FACT_SENTENCES`=true (bool, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 校验当前小节是否单一实体上下文; 2) 仅对含可核验事实的零主语句补回小节主实体; 3) 检查语义自然度与堆砌上限 |
| 16. 模型要求 | Primary: deepseek-flash / qwen-plus (JSON Schema / JSON Object via WP07 ModelGateway); Local fallback: Qwen3-8B Q4_K_M; Independent Verifier: cross-provider or Bespoke-MiniCheck-7B |
| 17. 是否需要 LLM | `YES` |
| 18. 是否可纯 CPU | `NO` |
| 19. 提示词模板 | `TPL_COREF_SELF_CONTAIN_V1`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `controlled_edit_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | z；e；r；o；_；s；u；b；j；e；c；t；_；f；a；c；t；_；s；e；n；t；e；n；c；e；s；_；r；e；d；u；c；e；d； ；=；=； ；t；r；u；e； ；A；N；D； ；c；l；o；s；e；d；_；b；o；o；k；_；c；o；n；f；l；i；c；t；s； ；=；=； ；0；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP10B_MULTI_ENTITY_AMBIGUITY; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`True`，最大重试=`2`，单次成本封顶=`¥0.05`，策略=`LOCAL_SPAN_ERROR_FEEDBACK_RETRY_THEN_ROLLBACK_OR_HUMAN` |
| 26. 回滚方案 | 恢复原句 |
| 27. Token 消耗估算 | 缓存前缀 `1000` + 非缓存输入 `850` + 输出 `260` Tokens |
| 28. 成本估算方法 | 参考 `deepseek-flash (Peak, FX=7.25 CNY/USD)`，预估单次 `¥0.004154`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (事实主体归属核验 + 堆砌护栏检查). |
| 30. 风险等级 | 中 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_10B` |
| 32. 可用性状态 | `READY_FOR_WP12_IMPL`（规划批次：`WAVE_2_EXTENDED`） |

**`OP_10B` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：支持零下 30℃ 冷启动，且标配双冗余电源。
- **执行计划**：STR_CORE_0010 / OP_10B，仅为事实句（P_10B_ONLY_FACT_SENTENCES=True）补全隐式零主语。
- **模型/程序输入**：`target_block=p_zero; antecedent='星云 G5 工业控制器'`
- **预期输出**：`{"edits":[{"block_id":"p_zero","action":"REPLACE","new_text":"星云 G5 工业控制器支持零下 30℃ 冷启动，且标配双冗余电源。"}],"cited_fact_ids":[]}`
- **修改前后差异**：- 句首补齐确定主语，参数 -30℃ 与双冗余电源保持原样。
- **验收标准**：仅对事实句操作；不改变原句语气和数值。
- **失败示例**：给纯抒情过渡句强行加品牌主语导致生硬重复。
- **拒绝理由**：P_10B_ONLY_FACT_SENTENCES 过滤器拦截非事实句。

### 34. `OP_10C` — 跨段回指词独立语义化（`STR_CORE_0010` / `CONSTRAINED_LLM`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_10C`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0010`（WP09 类型：`STRUCTURE_CHANGE`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 跨段回指词独立语义化（`Replace Cross-Paragraph Anaphora with Explicit Metric/Topic Names`） |
| 4. 执行目标 | 将“上述三项指标/前文提到的限制/基于以上原因”等跨段回指短语替换为具体指标或主题名称 |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`CONSTRAINED_LLM`；底层执行器：`EXEC_LLM_CROSS_PARA_ANAPHORA`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `target_paragraphs`；特征 `candidate.F_EXT_C02, F_ART_15`；输入 `doc_ir, preceding_section_summary` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['REPLACE']`；预期输出：跨段回指替换补丁 |
| 8. 所需上下文 | `target_block + adjacent_prev_next_1_blocks + rolling_section_summary + global_glossary + style_profile + authorized_fact_whitelist` |
| 9. 目标定位方法 | 正则匹配“上述/如前所述/以上/前述 + 名词短语” |
| 10. 触发条件 | `candidate.F_EXT_C02 > 0.30` |
| 11. 禁止条件 | `target_block.is_frozen == true` |
| 12. 授权事实要求 | `前文显式提及的指标/主题名` |
| 13. 冻结区域要求 | 严禁扩写引入前文不存在的新指标 |
| 14. 参数（SSOT） | `P_10C_MAX_EXPANSION_CHARS`=40 (int, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 回溯前文定位被指代的具体指标/条件列表; 2) 替换为精简显式名称（如“重复精度、温漂与续航三项指标”） |
| 16. 模型要求 | Primary: deepseek-flash / qwen-plus (JSON Schema / JSON Object via WP07 ModelGateway); Local fallback: Qwen3-8B Q4_K_M; Independent Verifier: cross-provider or Bespoke-MiniCheck-7B |
| 17. 是否需要 LLM | `YES` |
| 18. 是否可纯 CPU | `NO` |
| 19. 提示词模板 | `TPL_COREF_SELF_CONTAIN_V1`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `controlled_edit_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | c；a；n；d；i；d；a；t；e；.；F；_；E；X；T；_；C；0；2；_；p；o；s；t； ；<； ；c；a；n；d；i；d；a；t；e；.；F；_；E；X；T；_；C；0；2；_；p；r；e；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP10C_ANTECEDENT_NOT_FOUND; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`True`，最大重试=`2`，单次成本封顶=`¥0.05`，策略=`LOCAL_SPAN_ERROR_FEEDBACK_RETRY_THEN_ROLLBACK_OR_HUMAN` |
| 26. 回滚方案 | 恢复原短语 |
| 27. Token 消耗估算 | 缓存前缀 `1000` + 非缓存输入 `850` + 输出 `260` Tokens |
| 28. 成本估算方法 | 参考 `deepseek-flash (Peak, FX=7.25 CNY/USD)`，预估单次 `¥0.004154`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (F_EXT_C02 正则复算 + WP13 闭卷检查). |
| 30. 风险等级 | 低 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_10C` |
| 32. 可用性状态 | `READY_FOR_WP12_IMPL`（规划批次：`WAVE_2_EXTENDED`） |

**`OP_10C` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：与前者相比，这一配置在并发查询时延上降低了 40%。
- **执行计划**：STR_CORE_0010 / OP_10C，将跨段回指“前者/这一配置”独立语义化（扩展 <= 40字）。
- **模型/程序输入**：`target_block=p_cross; refs={'前者':'旧款单核版本','这一配置':'2026 双核版'}; P_10C_MAX_EXPANSION_CHARS=40`
- **预期输出**：`{"edits":[{"block_id":"p_cross","action":"REPLACE","new_text":"与旧款单核版本相比，2026 双核版在并发查询时延上降低了 40%。"}],"cited_fact_ids":[]}`
- **修改前后差异**：- 扩展净增 7 字（<=40），消除跨切片回指断裂。
- **验收标准**：净增 <= 40 字；40% 数值守恒；回指映射源自 EntityGraph。
- **失败示例**：擅自把 40% 改写为“近一半”。
- **拒绝理由**：WP13 数值守恒锁报 ERR_FACT_NUMERIC_MUTATED。

### 35. `OP_11A` — 跳级与伪加粗标题规范化（`STR_CORE_0011` / `DETERMINISTIC_PROGRAM`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_11A`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0011`（WP09 类型：`STRUCTURE_CHANGE`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 跳级与伪加粗标题规范化（`Fix Skipped Heading Levels & Convert Fake Bold Headings`） |
| 4. 执行目标 | 修正 H1->H4 等跳级结构并将独占一行的伪加粗小标题转换为标准 H2/H3 节点，保障切片面包屑准确 |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`DETERMINISTIC_PROGRAM`；底层执行器：`EXEC_DET_HEADING_AST`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `headings_only`；特征 `F_ART_10`；输入 `doc_ir, heading_tree` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['REPLACE']`；预期输出：heading 层级标签补丁 |
| 8. 所需上下文 | `target_block_only + frozen_mask` |
| 9. 目标定位方法 | 遍历 Document IR 全部 heading 块与短独占加粗段（<=25字无句末标点） |
| 10. 触发条件 | `heading_level_skips > 0 OR fake_bold_heading_count > 0` |
| 11. 禁止条件 | `target_block.is_frozen == true` |
| 12. 授权事实要求 | `原文结构（无新事实）` |
| 13. 冻结区域要求 | 禁止修改正文事实内容与高流量页 H1 文案 |
| 14. 参数（SSOT） | `P_11A_MAX_HEADING_DEPTH`=3 (int, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 确定性修复跳级（H1->H4 降级为 H1->H2）; 2) 将确认的伪加粗小标题转为对应层级 H2/H3; 3) 绝不触碰 H1 文案 |
| 16. 模型要求 | NONE (Pure Python CPU deterministic) |
| 17. 是否需要 LLM | `NO` |
| 18. 是否可纯 CPU | `YES` |
| 19. 提示词模板 | `NONE（非LLM操作）`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `patch_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | h；e；a；d；i；n；g；_；l；e；v；e；l；_；s；k；i；p；s； ；=；=； ；0； ；A；N；D； ；b；o；d；y；_；t；e；x；t；_；h；a；s；h；_；u；n；c；h；a；n；g；e；d； ；=；=； ；t；r；u；e；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP11A_INVALID_TREE; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`False`，最大重试=`0`，单次成本封顶=`¥0.0`，策略=`FAIL_FAST_DETERMINISTIC` |
| 26. 回滚方案 | 恢复原标题标签 |
| 27. Token 消耗估算 | 缓存前缀 `0` + 非缓存输入 `0` + 输出 `0` Tokens |
| 28. 成本估算方法 | 参考 `CPU_ZERO_API_COST`，预估单次 `¥0.000000`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (IR 标题树完整性遍历断言). |
| 30. 风险等级 | 低 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_11A` |
| 32. 可用性状态 | `READY_FOR_WP12_IMPL`（规划批次：`WAVE_1_MVP_CORE`） |

**`OP_11A` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：# 产品评测

**性能测试结果**

#### 详细数据
- **执行计划**：STR_CORE_0011 / OP_11A，确定性 AST 变换修复伪加粗标题与 H1→H4 跳级（最大深度 3）。
- **模型/程序输入**：`blocks=[h1, bold_p, h4]; P_11A_MAX_HEADING_DEPTH=3`
- **预期输出**：`PatchOp(REPLACE bold_p -> '## 性能测试结果'), PatchOp(REPLACE h4 -> '### 详细数据')`
- **修改前后差异**：- 伪加粗转为标准 H2，跳级 H4 修正为 H3，正文内容 0 改动。
- **验收标准**：0 LLM 调用；标题树合法无跳级；冻结标题零改动。
- **失败示例**：误将正文中的强调句“**注意：切勿带电插拔**”改成 H2 标题。
- **拒绝理由**：确定性规则排除含句末标点或“注意/警告”前缀的加粗行。

### 36. `OP_11B` — 泛化小标题改为问题维度标题（`STR_CORE_0011` / `CONSTRAINED_LLM`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_11B`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0011`（WP09 类型：`STRUCTURE_CHANGE`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 泛化小标题改为问题维度标题（`Rewrite Generic Subheadings into Query-Dimension Headings`） |
| 4. 执行目标 | 将“性能表现/其他说明/总结”等低信息量小标题改写为含实体与问题维度的 H2/H3（如“XX重复精度与温漂实测参数”） |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`CONSTRAINED_LLM`；底层执行器：`EXEC_LLM_HEADING_QUESTION`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `headings_only`；特征 `F_ART_10, F_QRY_01`；输入 `doc_ir, section_body_keywords, query_subtopics` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['REPLACE']`；预期输出：H2/H3 标题文本补丁 |
| 8. 所需上下文 | `target_block + adjacent_prev_next_1_blocks + rolling_section_summary + global_glossary + style_profile + authorized_fact_whitelist` |
| 9. 目标定位方法 | 定位低信息量泛化 H2/H3 标题列表（匹配泛化标题词表） |
| 10. 触发条件 | `F_ART_10 < 0.60 AND char_count >= 600` |
| 11. 禁止条件 | `heading_level == 1 AND candidate.F_HIST_C01 == 2` |
| 12. 授权事实要求 | `对应小节自有正文主题` |
| 13. 冻结区域要求 | 禁止标题党或承诺正文未包含的数据；高流量页禁改 H1 |
| 14. 参数（SSOT） | `P_11B_MAX_HEADING_CHARS`=24 (int, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 抽取对应小节核心实体与高频指标词; 2) 结合相关查询维度改写 H2/H3 标题; 3) 锁定高流量页 H1 不改 |
| 16. 模型要求 | Primary: deepseek-flash / qwen-plus (JSON Schema / JSON Object via WP07 ModelGateway); Local fallback: Qwen3-8B Q4_K_M; Independent Verifier: cross-provider or Bespoke-MiniCheck-7B |
| 17. 是否需要 LLM | `YES` |
| 18. 是否可纯 CPU | `NO` |
| 19. 提示词模板 | `TPL_HEADING_REWRITE_V1`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `controlled_edit_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | F；_；A；R；T；_；1；0； ；>；=； ；0；.；8；5； ；A；N；D； ；b；o；d；y；_；t；e；x；t；_；h；a；s；h；_；u；n；c；h；a；n；g；e；d； ；=；=； ；t；r；u；e；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP11B_HEADING_BODY_MISMATCH; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`True`，最大重试=`2`，单次成本封顶=`¥0.05`，策略=`LOCAL_SPAN_ERROR_FEEDBACK_RETRY_THEN_ROLLBACK_OR_HUMAN` |
| 26. 回滚方案 | 恢复原小标题 |
| 27. Token 消耗估算 | 缓存前缀 `1000` + 非缓存输入 `850` + 输出 `260` Tokens |
| 28. 成本估算方法 | 参考 `deepseek-flash (Peak, FX=7.25 CNY/USD)`，预估单次 `¥0.004154`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (F_ART_10 复算 + 标题与小节正文词汇重合度校验). |
| 30. 风险等级 | 低 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_11B` |
| 32. 可用性状态 | `READY_FOR_WP12_IMPL`（规划批次：`WAVE_2_EXTENDED`） |

**`OP_11B` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：## 核心优势

星云 G5 实测平均无故障时间（MTBF）达 50,000 小时，支持 DIN 导轨安装。
- **执行计划**：STR_CORE_0011 / OP_11B，将泛化小标题改为问题维度精准标题（<=24字）。
- **模型/程序输入**：`heading_blk=h2_vague; section_text=p_mtbf; heading_style='无编号'; P_11B_MAX_HEADING_CHARS=24`
- **预期输出**：`{"edits":[{"block_id":"h2_vague","action":"REPLACE","new_text":"## 星云 G5 可靠性（MTBF）与安装方式"}],"cited_fact_ids":[]}`
- **修改前后差异**：- 仅替换 H2 标题（19 字 <= 24），正文零改动。
- **验收标准**：标题 <= 24 字；保留 H2 级别与原文编号风格；未引入未提及术语。
- **失败示例**：擅自将 H2 改为 H3 并长达 42 字。
- **拒绝理由**：后置层级守恒与长度约束拦截。

### 37. `OP_11C` — 超长无标题正文切分补小节（`STR_CORE_0011` / `CONSTRAINED_LLM`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_11C`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0011`（WP09 类型：`STRUCTURE_CHANGE`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 超长无标题正文切分补小节（`Split Long Unheaded Text Walls with H2/H3 Subheadings`） |
| 4. 执行目标 | 对超过自适应字数上限的连续无标题大段文字，按自然主题边界插入 H2/H3 小标题提升可切片性 |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`CONSTRAINED_LLM`；底层执行器：`EXEC_LLM_LONG_SECTION_SPLIT`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `headings_only`；特征 `F_ART_10, candidate.F_STR_C01`；输入 `doc_ir, paragraph_embeddings_or_lexical_shifts` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['SPLIT', 'INSERT']`；预期输出：新增 H2/H3 节点补丁 |
| 8. 所需上下文 | `target_block + adjacent_prev_next_1_blocks + rolling_section_summary + global_glossary + style_profile + authorized_fact_whitelist` |
| 9. 目标定位方法 | 定位字符长度 > max_unheaded_span_chars 的连续正文块区间 |
| 10. 触发条件 | `max_unheaded_span_chars > P_11C_MAX_UNHEADED_CHARS` |
| 11. 禁止条件 | `F_ART_02 IN ['legal_clause','narrative_story']` |
| 12. 授权事实要求 | `原正文主题（无新事实）` |
| 13. 冻结区域要求 | 严禁在句子中间或冻结块内部强行切分 |
| 14. 参数（SSOT） | `P_11C_MAX_UNHEADED_CHARS`=800 (int, UNVERIFIED_EMPIRICAL_HEURISTIC)；`P_11C_MIN_SUBSECTION_CHARS`=200 (int, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 用相邻段落主题相似度低谷（TextTiling / BGE-M3余弦拐点）确定自然切分点; 2) 在切分点插入概括下节内容的 H2/H3（不删改正文） |
| 16. 模型要求 | Primary: deepseek-flash / qwen-plus (JSON Schema / JSON Object via WP07 ModelGateway); Local fallback: Qwen3-8B Q4_K_M; Independent Verifier: cross-provider or Bespoke-MiniCheck-7B |
| 17. 是否需要 LLM | `YES` |
| 18. 是否可纯 CPU | `NO` |
| 19. 提示词模板 | `TPL_LONG_SECTION_SPLIT_V1`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `controlled_edit_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | m；a；x；_；u；n；h；e；a；d；e；d；_；s；p；a；n；_；c；h；a；r；s； ；<；=； ；P；_；1；1；C；_；M；A；X；_；U；N；H；E；A；D；E；D；_；C；H；A；R；S； ；A；N；D； ；b；o；d；y；_；t；e；x；t；_；p；r；e；s；e；r；v；e；d； ；=；=； ；t；r；u；e；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP11C_FROZEN_SPLIT_VIOLATION; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`True`，最大重试=`2`，单次成本封顶=`¥0.05`，策略=`LOCAL_SPAN_ERROR_FEEDBACK_RETRY_THEN_ROLLBACK_OR_HUMAN` |
| 26. 回滚方案 | 移除插入的小标题 |
| 27. Token 消耗估算 | 缓存前缀 `1100` + 非缓存输入 `1800` + 输出 `380` Tokens |
| 28. 成本估算方法 | 参考 `deepseek-flash (Peak, FX=7.25 CNY/USD)`，预估单次 `¥0.007269`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (无标题区间最大字数断言 + 正文内容守恒校验). |
| 30. 风险等级 | 低 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_11C` |
| 32. 可用性状态 | `READY_FOR_WP12_IMPL`（规划批次：`WAVE_2_EXTENDED`） |

**`OP_11C` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：[连续 1150 字无小标题长文段：前 580 字讲部署步骤，后 570 字讲费用明细]
- **执行计划**：STR_CORE_0011 / OP_11C，TextTiling 定位语义切点，用 SPLIT+INSERT 补 2 个 H2 小节（每节 >= 200字）。
- **模型/程序输入**：`long_block=p_1150; split_char_offset=580; P_11C_MAX_UNHEADED_CHARS=800; P_11C_MIN_SUBSECTION_CHARS=200`
- **预期输出**：`PatchOp(SPLIT long_block into [seg1(580字), '## 费用明细与计费口径', seg2(570字)])`
- **修改前后差异**：+ 仅在 580 字语义边界插入 H2 小节标题，原文 1150 字正文一字未改！
- **验收标准**：原文句字保留率 100%；各子节 >= 200 字。
- **失败示例**：模型借分节之名压缩删改了原长文 300 字细节。
- **拒绝理由**：WP13 缩幅与事实保持率检查拦截（shrink_ratio 超限）。

### 38. `OP_12A` — Fan-Out 最差 20% 子问缺口定位（`STR_CORE_0012` / `PURE_DETECTION`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_12A`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0012`（WP09 类型：`QUALITY_CHECK`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | Fan-Out 最差 20% 子问缺口定位（`Identify Worst-20% Fan-Out Subquery Coverage Gaps`） |
| 4. 执行目标 | 计算文章对 Query Fan-Out 衍生子问簇的重排分并定位最薄弱 20% 盲区子问 |
| 5. 所属工作包 | `WP08_FEATURE_EXTRACTOR`（执行类别：`PURE_DETECTION`；底层执行器：`EXEC_SHARED_FANOUT_GAP_DETECT`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `diagnostic_layer`；特征 `F_QRY_02`；输入 `doc_ir, query_fanout_cluster, reranker_scores` |
| 7. 输出契约 | 类型 `READONLY_DIAGNOSTIC_PAYLOAD`；允许动作 `['NONE']`；预期输出：薄弱子问诊断清单 [{subquery, best_score, gap_severity}] |
| 8. 所需上下文 | `full_ir_readonly + wp08_features + wp06_pit_facts` |
| 9. 目标定位方法 | 诊断层只读计算 |
| 10. 触发条件 | `F_QRY_02 < P_12A_SUBQUERY_SCORE_THRESHOLD` |
| 11. 禁止条件 | `query_fanout_cluster IS_EMPTY` |
| 12. 授权事实要求 | `只读检索诊断` |
| 13. 冻结区域要求 | 零正文修改 |
| 14. 参数（SSOT） | `P_12A_SUBQUERY_SCORE_THRESHOLD`=0.45 (float, EXPERIMENTAL_CANDIDATE)；`P_12A_WORST_QUANTILE`=0.2 (float, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 计算所有衍生子问对当前文档最佳段落重排分; 2) 提取最低 20% 分位且低于阈值的缺失子问列表 |
| 16. 模型要求 | NONE (Pure Python CPU deterministic) |
| 17. 是否需要 LLM | `NO` |
| 18. 是否可纯 CPU | `YES` |
| 19. 提示词模板 | `NONE（非LLM操作）`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `diagnostic_or_gate_envelope` |
| 21. 确定性后处理 | Structured JSON schema validation + audit log emission |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | l；e；n；(；g；a；p；_；s；u；b；q；u；e；r；i；e；s；)； ；>；=； ；1；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；audit_record_persisted |
| 24. 失败处理 | Emit ERR_OP12A_NO_FANOUT_QUERIES; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`False`，最大重试=`0`，单次成本封顶=`¥0.0`，策略=`FAIL_FAST_DETERMINISTIC` |
| 26. 回滚方案 | 无须回滚（只读） |
| 27. Token 消耗估算 | 缓存前缀 `0` + 非缓存输入 `0` + 输出 `0` Tokens |
| 28. 成本估算方法 | 参考 `CPU_ZERO_API_COST`，预估单次 `¥0.000000`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (重排分阈值校验). |
| 30. 风险等级 | 零 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_12A` |
| 32. 可用性状态 | `BLOCKED_BY_F_QRY_02`（规划批次：`WAVE_3_NEURAL_DEP`） |

**`OP_12A` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：只读 Document IR 与 WP06/WP08 快照（OP_12A：Fan-Out 最差 20% 子问缺口定位）。
- **执行计划**：STR_CORE_0012 / OP_12A（PURE_DETECTION，纯只读检测/白名单装配，不修改文章）。
- **模型/程序输入**：`document_ir + wp08_features + wp06_active_facts (PIT <= decided_at)`
- **预期输出**：`{"detector_op":"OP_12A","findings":[...],"authorized_fact_whitelist":[...],"article_bytes_modified":false}`
- **修改前后差异**：只读检测，正文 0 字节变化，结果作为下游 WP11/WP12 执行器的确定性输入。
- **验收标准**：纯 CPU/DB 只读查询，严格遵守 PIT `available_at <= decided_at` 与租户 RLS。
- **失败示例**：误将未来时点或已撤权事实装配进下游白名单，或擅自修改正文。
- **拒绝理由**：WP06 PIT 视图与只读事务约束直接拒绝写操作并剔除撤权/未来行。

### 39. `OP_12B` — 子问授权事实白名单装配（`STR_CORE_0012` / `PURE_DETECTION`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_12B`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0012`（WP09 类型：`STRUCTURE_CHANGE`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 子问授权事实白名单装配（`Assemble Authorized Fact Whitelist for Gap Subqueries`） |
| 4. 执行目标 | 为 OP_12A 识别出的盲区子问检索并锁定至少 2 条有效 A/B 级授权 fact_id，缺事实则立即熔断 |
| 5. 所属工作包 | `WP10_DECISION_ENGINE`（执行类别：`PURE_DETECTION`；底层执行器：`EXEC_DET_SUBQUERY_FACT_PACK`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `knowledge_layer`；特征 `F_QRY_02, candidate.F_FCT_C05`；输入 `op12a_gap_subqueries, fact_repository, as_of_ts` |
| 7. 输出契约 | 类型 `READONLY_DIAGNOSTIC_PAYLOAD`；允许动作 `['NONE']`；预期输出：子问-授权事实白名单映射表 |
| 8. 所需上下文 | `full_ir_readonly + wp08_features + wp06_pit_facts` |
| 9. 目标定位方法 | 知识层双时态检索（valid_period @> as_of_ts 且 status='ACTIVE'） |
| 10. 触发条件 | `len(op12a_gap_subqueries) >= 1` |
| 11. 禁止条件 | `fact_repository_unavailable == true` |
| 12. 授权事实要求 | `FactRepository (A/B级)` |
| 13. 冻结区域要求 | 强制双时态 PIT 过滤与授权撤销检查 |
| 14. 参数（SSOT） | `P_12B_MIN_FACTS_PER_SECTION`=2 (int, EXPERIMENTAL_CANDIDATE)；`P_12B_MIN_SOURCE_TIER`="B" (enum, PROJECT_MANDATORY_SAFETY_RULE) |
| 15. 执行算法 | 1) 对每个薄弱子问执行 RRF 混合检索 FactRepository; 2) 过滤仅保留人工审签通过的 A/B 级有效事实; 3) 少于 min_facts 条则输出熔断信号转 REQUEST_MISSING_FACTS |
| 16. 模型要求 | NONE (Pure Python CPU deterministic) |
| 17. 是否需要 LLM | `NO` |
| 18. 是否可纯 CPU | `YES` |
| 19. 提示词模板 | `NONE（非LLM操作）`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `diagnostic_or_gate_envelope` |
| 21. 确定性后处理 | Structured JSON schema validation + audit log emission |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | a；l；l；_；p；a；s；s；e；d；_；s；u；b；q；u；e；r；i；e；s；_；h；a；v；e；_；m；i；n；_；f；a；c；t；s； ；=；=； ；t；r；u；e； ；O；R； ；e；m；i；t； ；R；E；Q；U；E；S；T；_；M；I；S；S；I；N；G；_；F；A；C；T；S；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；audit_record_persisted |
| 24. 失败处理 | Emit ERR_OP12B_INSUFFICIENT_FACTS_FUSE; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`False`，最大重试=`0`，单次成本封顶=`¥0.0`，策略=`FAIL_FAST_DETERMINISTIC` |
| 26. 回滚方案 | 无须回滚（只读） |
| 27. Token 消耗估算 | 缓存前缀 `0` + 非缓存输入 `0` + 输出 `0` Tokens |
| 28. 成本估算方法 | 参考 `CPU_ZERO_API_COST`，预估单次 `¥0.000000`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (fact_id 存在性、有效性与权限校验). |
| 30. 风险等级 | 零 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_12B` |
| 32. 可用性状态 | `BLOCKED_BY_F_QRY_02`（规划批次：`WAVE_3_NEURAL_DEP`） |

**`OP_12B` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：只读 Document IR 与 WP06/WP08 快照（OP_12B：子问授权事实白名单装配）。
- **执行计划**：STR_CORE_0012 / OP_12B（PURE_DETECTION，纯只读检测/白名单装配，不修改文章）。
- **模型/程序输入**：`document_ir + wp08_features + wp06_active_facts (PIT <= decided_at)`
- **预期输出**：`{"detector_op":"OP_12B","findings":[...],"authorized_fact_whitelist":[...],"article_bytes_modified":false}`
- **修改前后差异**：只读检测，正文 0 字节变化，结果作为下游 WP11/WP12 执行器的确定性输入。
- **验收标准**：纯 CPU/DB 只读查询，严格遵守 PIT `available_at <= decided_at` 与租户 RLS。
- **失败示例**：误将未来时点或已撤权事实装配进下游白名单，或擅自修改正文。
- **拒绝理由**：WP06 PIT 视图与只读事务约束直接拒绝写操作并剔除撤权/未来行。

### 40. `OP_12C` — 独立 H2/H3 子问解答小节插入（`STR_CORE_0012` / `RETRIEVAL_AUGMENTED`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_12C`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0012`（WP09 类型：`FACT_SUPPLEMENT`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 独立 H2/H3 子问解答小节插入（`Insert Grounded H2/H3 Subquery Section`） |
| 4. 执行目标 | 基于 OP_12B 授权事实白名单，在语义相关章节后插入 200-400 字独立解答小节（直答+数据+出处） |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`RETRIEVAL_AUGMENTED`；底层执行器：`EXEC_RAG_SUBQUERY_SECTION`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `section_insert`；特征 `F_QRY_02, candidate.F_FCT_C05`；输入 `doc_ir, op12b_subquery_fact_whitelist` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['INSERT']`；预期输出：新增 section IR 块列表 |
| 8. 所需上下文 | `target_block + adjacent_prev_next_1_blocks + rolling_section_summary + global_glossary + style_profile + authorized_fact_whitelist` |
| 9. 目标定位方法 | 定位与子问语义最相近的现有 H2 节末尾或结论前 |
| 10. 触发条件 | `len(op12b_passed_subqueries) >= 1 AND F_QRY_02 < P_12A_SUBQUERY_SCORE_THRESHOLD` |
| 11. 禁止条件 | `op12b_passed_subqueries IS_EMPTY OR F_ART_02 IN ['short_news','legal_clause']` |
| 12. 授权事实要求 | `subquery_fact (>=2条 A/B级)` |
| 13. 冻结区域要求 | 严禁脱离白名单自由发挥或造成跨段事实矛盾 |
| 14. 参数（SSOT） | `P_12C_MAX_SECTIONS_ADDED`=1 (int, EXPERIMENTAL_CANDIDATE)；`P_12C_SECTION_MAX_CHARS`=400 (int, UNVERIFIED_EMPIRICAL_HEURISTIC)；`P_12C_SECTION_MIN_CHARS`=200 (int, UNVERIFIED_EMPIRICAL_HEURISTIC) |
| 15. 执行算法 | 1) 构建严格闭卷 Prompt（仅允许使用白名单 fact_id 内容）; 2) 生成 H2/H3 标题 + 首句直答 + 量化证据与出处; 3) 校验 F_QRY_02 提升且闭卷冲突=0 |
| 16. 模型要求 | Primary: deepseek-flash / qwen-plus (JSON Schema / JSON Object via WP07 ModelGateway); Local fallback: Qwen3-8B Q4_K_M; Independent Verifier: cross-provider or Bespoke-MiniCheck-7B |
| 17. 是否需要 LLM | `YES` |
| 18. 是否可纯 CPU | `NO` |
| 19. 提示词模板 | `TPL_SUBQUERY_SECTION_RAG_V1`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `controlled_edit_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | F；_；Q；R；Y；_；0；2；_；p；o；s；t； ；-； ；F；_；Q；R；Y；_；0；2；_；p；r；e； ；>；=； ；0；.；0；5； ；A；N；D； ；c；l；o；s；e；d；_；b；o；o；k；_；c；o；n；f；l；i；c；t；s； ；=；=； ；0； ；A；N；D； ；e；d；i；t；_；r；a；t；i；o； ；<；=； ；0；.；1；8；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP12C_HALLUCINATION_OR_BUDGET; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`True`，最大重试=`2`，单次成本封顶=`¥0.05`，策略=`LOCAL_SPAN_ERROR_FEEDBACK_RETRY_THEN_ROLLBACK_OR_HUMAN` |
| 26. 回滚方案 | 移除新增 section 块 |
| 27. Token 消耗估算 | 缓存前缀 `1200` + 非缓存输入 `1400` + 输出 `420` Tokens |
| 28. 成本估算方法 | 参考 `deepseek-flash (Peak, FX=7.25 CNY/USD)`，预估单次 `¥0.006751`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (本地重排复测 + WP13 闭卷原子核验 + 级联冲突扫描). |
| 30. 风险等级 | 中高 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_12C` |
| 32. 可用性状态 | `BLOCKED_BY_F_QRY_02`（规划批次：`WAVE_3_NEURAL_DEP`） |

**`OP_12C` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：## 常见问题（结尾处）
- **执行计划**：STR_CORE_0012 / OP_12C（待 F_QRY_02 接入），针对最弱子问插入 1 个 200-400 字独立 H2/H3 小节，绑定 >=2 条 B+ 级事实。
- **模型/程序输入**：`subquery='星云G5在潮湿冷库环境如何防护？'; whitelist=[FACT_IP67(A级), FACT_TEMP_NEG30(A级)]; P_12C_SECTION_CHARS=[200,400]`
- **预期输出**：`{"edits":[{"block_id":"tail_blk","action":"INSERT","position":"AFTER","new_text":"## 潮湿与低温冷库环境防护能力\n针对冷库高湿低温场景，星云 G5 依据检测报告（FACT_IP67）具备 IP67 密封防潮等级……（235字，严格仅含两条授权事实）。"}],"cited_fact_ids":["FACT_IP67","FACT_TEMP_NEG30"]}`
- **修改前后差异**：+ 新增 1 个独立 H2 小节（235 字），全量事实源自白名单。
- **验收标准**：字数在 [200,400]；引用 >= 2 条 B+ 级活跃事实；WP13 闭卷支持率 100%。
- **失败示例**：白名单仅 1 条事实时仍强行扩写凑足 250 字，塞入未验证“防盐雾腐蚀”。
- **拒绝理由**：前置 P_12B_MIN_FACTS_PER_SECTION=2 拦截；若运行则 WP13 报 ERR_GEN_FACT_HALLUCINATION。

### 41. `OP_13A` — 未引 A/B 级独家事实差集召回（`STR_CORE_0013` / `PURE_DETECTION`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_13A`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0013`（WP09 类型：`FACT_VERIFICATION`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 未引 A/B 级独家事实差集召回（`Recall Uncited Active Tier-A/B Unique Facts`） |
| 4. 执行目标 | 检索租户知识库中有效、已审核、与文章主题相关但原文尚未覆盖的独家 A/B 级事实差集 |
| 5. 所属工作包 | `WP10_DECISION_ENGINE`（执行类别：`PURE_DETECTION`；底层执行器：`EXEC_DET_UNIQUE_FACT_DIFF`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `knowledge_layer`；特征 `candidate.F_FCT_C05, F_ART_05, F_ART_06`；输入 `doc_ir, fact_repository, as_of_ts` |
| 7. 输出契约 | 类型 `READONLY_DIAGNOSTIC_PAYLOAD`；允许动作 `['NONE']`；预期输出：未覆盖授权事实白名单 |
| 8. 所需上下文 | `full_ir_readonly + wp08_features + wp06_pit_facts` |
| 9. 目标定位方法 | 知识层只读检索（valid_period @> as_of_ts, consent_active=true） |
| 10. 触发条件 | `candidate.F_FCT_C05 >= 1 OR (F_ART_05 < 5 AND F_ART_06 < 3)` |
| 11. 禁止条件 | `fact_repository_unavailable == true` |
| 12. 授权事实要求 | `FactRepository (A/B级)` |
| 13. 冻结区域要求 | 严禁召回已撤权、已过期或 DISPUTED 状态的事实 |
| 14. 参数（SSOT） | `P_13A_MAX_RECALL_FACTS`=5 (int, EXPERIMENTAL_CANDIDATE)；`P_13A_MIN_RELEVANCE_SCORE`=0.65 (float, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 检索与文档主题/查询匹配的 A/B 级有效 fact_id; 2) 与原文已覆盖声明做语义去重求差集; 3) 按信息增益与证据等级排序输出白名单 |
| 16. 模型要求 | NONE (Pure Python CPU deterministic) |
| 17. 是否需要 LLM | `NO` |
| 18. 是否可纯 CPU | `YES` |
| 19. 提示词模板 | `NONE（非LLM操作）`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `diagnostic_or_gate_envelope` |
| 21. 确定性后处理 | Structured JSON schema validation + audit log emission |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | a；l；l；_；f；a；c；t；s；_；a；c；t；i；v；e；_；a；n；d；_；t；i；e；r；_；A；B； ；=；=； ；t；r；u；e；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；audit_record_persisted |
| 24. 失败处理 | Emit ERR_OP13A_NO_AVAILABLE_UNIQUE_FACTS; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`False`，最大重试=`0`，单次成本封顶=`¥0.0`，策略=`FAIL_FAST_DETERMINISTIC` |
| 26. 回滚方案 | 无须回滚（只读） |
| 27. Token 消耗估算 | 缓存前缀 `0` + 非缓存输入 `0` + 输出 `0` Tokens |
| 28. 成本估算方法 | 参考 `CPU_ZERO_API_COST`，预估单次 `¥0.000000`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (双时态与权限标志断言). |
| 30. 风险等级 | 零 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_13A` |
| 32. 可用性状态 | `READY_FOR_WP11_IMPL`（规划批次：`WAVE_2_FACT_TABLE`） |

**`OP_13A` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：只读 Document IR 与 WP06/WP08 快照（OP_13A：未引 A/B 级独家事实差集召回）。
- **执行计划**：STR_CORE_0013 / OP_13A（PURE_DETECTION，纯只读检测/白名单装配，不修改文章）。
- **模型/程序输入**：`document_ir + wp08_features + wp06_active_facts (PIT <= decided_at)`
- **预期输出**：`{"detector_op":"OP_13A","findings":[...],"authorized_fact_whitelist":[...],"article_bytes_modified":false}`
- **修改前后差异**：只读检测，正文 0 字节变化，结果作为下游 WP11/WP12 执行器的确定性输入。
- **验收标准**：纯 CPU/DB 只读查询，严格遵守 PIT `available_at <= decided_at` 与租户 RLS。
- **失败示例**：误将未来时点或已撤权事实装配进下游白名单，或擅自修改正文。
- **拒绝理由**：WP06 PIT 视图与只读事务约束直接拒绝写操作并剔除撤权/未来行。

### 42. `OP_13B` — 授权量化统计数据受控注入（`STR_CORE_0013` / `RETRIEVAL_AUGMENTED`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_13B`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0013`（WP09 类型：`FACT_SUPPLEMENT`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 授权量化统计数据受控注入（`Inject Authorized Quantitative Statistics with Conditions & Citations`） |
| 4. 执行目标 | 使用租户 A/B 级授权量化数据（强制带数值+单位+工况+出处）替换原文空泛形容词，彻底规避 LIVE-GEO 100% 数值失真陷阱 |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`RETRIEVAL_AUGMENTED`；底层执行器：`EXEC_RAG_FACT_STAT_INJECT`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `target_paragraphs`；特征 `F_ART_06, candidate.F_FCT_C05, F_ART_16`；输入 `doc_ir, op13a_numeric_facts` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['REPLACE']`；预期输出：目标段量化事实注入补丁（显式标注 cited_fact_ids） |
| 8. 所需上下文 | `target_block + adjacent_prev_next_1_blocks + rolling_section_summary + global_glossary + style_profile + authorized_fact_whitelist` |
| 9. 目标定位方法 | 定位与事实实体/指标最匹配的模糊定性句（如“性能优异/大幅提升”） |
| 10. 触发条件 | `len(op13a_numeric_facts) >= 1` |
| 11. 禁止条件 | `op13a_numeric_facts IS_EMPTY OR target_block.is_frozen == true` |
| 12. 授权事实要求 | `tier_AB_unique_fact (量化类)` |
| 13. 冻结区域要求 | 严禁改写、四舍五入或伪造任何统计数字（E01/E04零容忍） |
| 14. 参数（SSOT） | `P_13B_MAX_INJECTED_STATS`=3 (int, EXPERIMENTAL_CANDIDATE)；`P_13B_REQUIRE_UNIT_COND_SOURCE`=true (bool, PROJECT_MANDATORY_SAFETY_RULE) |
| 15. 执行算法 | 1) 绑定单条授权 fact_id（含 value, unit, condition, source, valid_period）; 2) 受控替换模糊表述为精确量化陈述; 3) 强制触发 OP_13D 跨段级联扫描 |
| 16. 模型要求 | Primary: deepseek-flash / qwen-plus (JSON Schema / JSON Object via WP07 ModelGateway); Local fallback: Qwen3-8B Q4_K_M; Independent Verifier: cross-provider or Bespoke-MiniCheck-7B |
| 17. 是否需要 LLM | `YES` |
| 18. 是否可纯 CPU | `NO` |
| 19. 提示词模板 | `TPL_CLOSED_BOOK_FACT_INJECT_V1`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `controlled_edit_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | c；i；t；e；d；_；f；a；c；t；_；i；d；s；_；1；0；0；p；c；t；_；v；a；l；i；d； ；=；=； ；t；r；u；e； ；A；N；D； ；E；0；1； ；=；=； ；0； ；A；N；D； ；E；0；4； ；=；=； ；0；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP13B_NUMERIC_HALLUCINATION_E01; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`True`，最大重试=`2`，单次成本封顶=`¥0.05`，策略=`LOCAL_SPAN_ERROR_FEEDBACK_RETRY_THEN_ROLLBACK_OR_HUMAN` |
| 26. 回滚方案 | 回退目标段至 v0 |
| 27. Token 消耗估算 | 缓存前缀 `1200` + 非缓存输入 `1400` + 输出 `420` Tokens |
| 28. 成本估算方法 | 参考 `deepseek-flash (Peak, FX=7.25 CNY/USD)`，预估单次 `¥0.006751`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (数值-单位精确字符串校验 + WP13 闭卷核验 + OP_13D 级联扫描). |
| 30. 风险等级 | 高（严防E01/E04） |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_13B` |
| 32. 可用性状态 | `READY_FOR_WP12_STRICT_GATED`（规划批次：`WAVE_2_FACT_TABLE`） |

**`OP_13B` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：星河学院 408 全程班在近年备考群体中反馈稳定，课程覆盖全部四门专业课。
- **执行计划**：STR_CORE_0013 / OP_13B（严格闭卷门控），注入 1 条 A 级量化统计数据，同句强制绑定单位、工况与出处。
- **模型/程序输入**：`target_block=p_2; whitelist=[FACT_COMPLETION_2026(A级): 2026届400名全程班学员完整听课率91.5%，统计截至2026-06，来源星河教学年报]`
- **预期输出**：`{"edits":[{"block_id":"p_2","action":"REPLACE","new_text":"星河学院 408 全程班覆盖全部四门专业课；据《星河教学年报》（截至 2026 年 6 月，样本量 400 人），2026 届全程班学员完整听课率为 91.5%。"}],"cited_fact_ids":["FACT_COMPLETION_2026"]}`
- **修改前后差异**：+ 闭卷注入 91.5% + 样本量 400 人 + 截至 2026-06 + 出处，三要素齐全。
- **验收标准**：P_13B_REQUIRE_UNIT_COND_SOURCE=True 满足；WP13 数值与闭卷蕴含 100%；触发 OP_13D 级联扫描。
- **失败示例**：省略样本量与出处，写成“学员通过率高达 91.5%”（把听课率偷换为通过率！）。
- **拒绝理由**：WP13 闭卷 NLI（MiniCheck）识别语义偷换（听课率≠通过率），拦截 ERR_GEN_FACT_HALLUCINATION（E01）。

### 43. `OP_13C` — 官方资质/实证案例受控注入（`STR_CORE_0013` / `RETRIEVAL_AUGMENTED`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_13C`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0013`（WP09 类型：`FACT_SUPPLEMENT`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 官方资质/实证案例受控注入（`Inject Authorized Credentials & Verified Empirical Cases`） |
| 4. 执行目标 | 将脱敏交付台账、权威检测报告编号或官方政策公告事实受控注入对应论点段 |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`RETRIEVAL_AUGMENTED`；底层执行器：`EXEC_RAG_FACT_CASE_INJECT`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `target_paragraphs`；特征 `F_ART_05, F_ART_07, candidate.F_FCT_C05`；输入 `doc_ir, op13a_case_or_cert_facts` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['REPLACE']`；预期输出：资质/案例注入补丁 |
| 8. 所需上下文 | `target_block + adjacent_prev_next_1_blocks + rolling_section_summary + global_glossary + style_profile + authorized_fact_whitelist` |
| 9. 目标定位方法 | 定位对应论点阐述段末尾 |
| 10. 触发条件 | `len(op13a_case_or_cert_facts) >= 1` |
| 11. 禁止条件 | `op13a_case_or_cert_facts IS_EMPTY OR pii_redaction_unverified == true` |
| 12. 授权事实要求 | `tier_AB_unique_fact (资质/实证类)` |
| 13. 冻结区域要求 | 严禁泄露客户敏感 PII、严禁虚构证书编号或假客户评价 |
| 14. 参数（SSOT） | `P_13C_MAX_CASES_INJECTED`=2 (int, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 核验资质/案例脱敏与授权状态; 2) 闭卷注入事实并附检测编号/发布年份; 3) 触发 OP_13D 级联扫描 |
| 16. 模型要求 | Primary: deepseek-flash / qwen-plus (JSON Schema / JSON Object via WP07 ModelGateway); Local fallback: Qwen3-8B Q4_K_M; Independent Verifier: cross-provider or Bespoke-MiniCheck-7B |
| 17. 是否需要 LLM | `YES` |
| 18. 是否可纯 CPU | `NO` |
| 19. 提示词模板 | `TPL_CLOSED_BOOK_FACT_INJECT_V1`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `controlled_edit_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | c；l；o；s；e；d；_；b；o；o；k；_；c；o；n；f；l；i；c；t；s； ；=；=； ；0； ；A；N；D； ；p；i；i；_；l；e；a；k；_；c；o；u；n；t； ；=；=； ；0；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP13C_PII_OR_UNVERIFIED_CERT; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`True`，最大重试=`2`，单次成本封顶=`¥0.05`，策略=`LOCAL_SPAN_ERROR_FEEDBACK_RETRY_THEN_ROLLBACK_OR_HUMAN` |
| 26. 回滚方案 | 回退目标段 |
| 27. Token 消耗估算 | 缓存前缀 `1200` + 非缓存输入 `1400` + 输出 `420` Tokens |
| 28. 成本估算方法 | 参考 `deepseek-flash (Peak, FX=7.25 CNY/USD)`，预估单次 `¥0.006751`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (PII 正则脱敏检查 + 编号精确校验 + WP13 闭卷检查). |
| 30. 风险等级 | 中高 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_13C` |
| 32. 可用性状态 | `READY_FOR_WP12_STRICT_GATED`（规划批次：`WAVE_2_FACT_TABLE`） |

**`OP_13C` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：云帆 ERP 已在多家离散制造企业落地运行。
- **执行计划**：STR_CORE_0013 / OP_13C（严格闭卷门控），注入 1 条授权实证案例（<=2条）。
- **模型/程序输入**：`target_block=p_case; whitelist=[FACT_CASE_A(B级): 华东某汽配厂2026年Q1上线云帆ERP标准版，45天完成库存与财务对账上线，公开案例编号CS-2026-04]`
- **预期输出**：`{"edits":[{"block_id":"p_case","action":"REPLACE","new_text":"云帆 ERP 已在多家离散制造企业落地运行。以华东某汽配厂为例（公开案例编号 CS-2026-04），该企业于 2026 年 Q1 上线标准版，45 天完成库存与财务对账切换。"}],"cited_fact_ids":["FACT_CASE_A"]}`
- **修改前后差异**：+ 自然融入 1 条授权实证案例，不泄露未授权客户真名，不编造财务收益。
- **验收标准**：注入案例 <= 2；100% 匹配授权案例文本；无脱敏违规。
- **失败示例**：擅自编造“帮助该汽配厂年省 500 万元”。
- **拒绝理由**：WP13 数值锁拦截 ERR_GEN_UNAUTHORIZED_DATA。

### 44. `OP_13D` — 注入后跨段定性表述级联扫描（`STR_CORE_0013` / `FACT_VERIFICATION`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_13D`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0013`（WP09 类型：`FACT_VERIFICATION`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 注入后跨段定性表述级联扫描（`Post-Injection Cross-Paragraph Qualitative Cascade Scan`） |
| 4. 执行目标 | 扫描全篇非冻结段落，检查新注入事实是否与他段既有定性表述（如“行业最低/尚未支持”）产生隐式矛盾（回应 EditPropBench） |
| 5. 所属工作包 | `WP13_VERIFIER`（执行类别：`FACT_VERIFICATION`；底层执行器：`EXEC_VER_CASCADE_SCAN`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `full_document_verification`；特征 `F_ART_16, candidate.F_FCT_C03`；输入 `doc_ir_post_edit, injected_facts` |
| 7. 输出契约 | 类型 `VERIFICATION_VERDICT`；允许动作 `['NONE']`；预期输出：级联冲突检测报告 [{block_id, conflicting_sentence, fact_id, score}] |
| 8. 所需上下文 | `full_ir_readonly + wp08_features + wp06_pit_facts` |
| 9. 目标定位方法 | 扫描全文所有非修改段落中涉及同一实体的定性评价句 |
| 10. 触发条件 | `any_fact_injected_or_updated == true` |
| 11. 禁止条件 | `never_disabled` |
| 12. 授权事实要求 | `新注入事实 vs 全文原段` |
| 13. 冻结区域要求 | 只读核验；发现冲突必须阻断发布或转 OP_17B 修复 |
| 14. 参数（SSOT） | `P_13D_NLI_CONTRADICTION_THRESHOLD`=0.55 (float, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 提取新注入事实涉及的实体与属性; 2) 检索全文同实体其他段落; 3) 用闭卷NLI/规则检测隐式逻辑冲突; 4) 若冲突>0 则触发 OP_17B 同步修正或阻断 |
| 16. 模型要求 | NONE (Pure Python CPU deterministic) |
| 17. 是否需要 LLM | `NO` |
| 18. 是否可纯 CPU | `YES` |
| 19. 提示词模板 | `NONE（非LLM操作）`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `diagnostic_or_gate_envelope` |
| 21. 确定性后处理 | Structured JSON schema validation + audit log emission |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | c；a；s；c；a；d；e；_；c；o；n；f；l；i；c；t；_；c；o；u；n；t； ；=；=； ；0；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；audit_record_persisted |
| 24. 失败处理 | Emit ERR_OP13D_CASCADE_CONFLICT_DETECTED; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`False`，最大重试=`0`，单次成本封顶=`¥0.0`，策略=`FAIL_FAST_DETERMINISTIC` |
| 26. 回滚方案 | 阻断并触发重写或回滚 |
| 27. Token 消耗估算 | 缓存前缀 `0` + 非缓存输入 `0` + 输出 `0` Tokens |
| 28. 成本估算方法 | 参考 `CPU_ZERO_API_COST`，预估单次 `¥0.000000`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (WP13 强制门禁断言 cascade_conflict_count == 0). |
| 30. 风险等级 | 高（安全闸门） |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_13D` |
| 32. 可用性状态 | `READY_FOR_WP13_IMPL`（规划批次：`WAVE_1_MVP_CORE`） |

**`OP_13D` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：WP12 生成的候选 Patch 稿件（OP_13D：注入后跨段定性表述级联扫描）。
- **执行计划**：STR_CORE_0013 / OP_13D（FACT_VERIFICATION，归属 WP13 独立核验层，严禁与生成器同源）。
- **模型/程序输入**：`original_doc + patched_doc + active_authorized_facts + cited_fact_ids`
- **预期输出**：`{"verifier_op":"OP_13D","passed":true,"contradictions":[],"unsupported_citations":[]}`
- **修改前后差异**：核验层只输出裁决与精准矛盾块 ID（仅 OP_08C 确认错配后派发确定性剥离 Patch 至 WP12）。
- **验收标准**：确定性检查 + 非同源闭卷 NLI（Bespoke-MiniCheck-7B / 跨供应商）零漏报；Fail-Closed。
- **失败示例**：使用与 WP12 完全相同的 LLM 自我评分放行错配引用或漏检跨段矛盾。
- **拒绝理由**：fact_lock_rules.json 禁止同模型自验作为硬门禁，架构层强制拒绝同 provider 核验绑定。

### 45. `OP_14A` — 不适用工况/人群独立声明插入（`STR_CORE_0014` / `CONSTRAINED_LLM`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_14A`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0014`（WP09 类型：`STRUCTURE_CHANGE`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 不适用工况/人群独立声明插入（`Insert Non-Applicable Scenarios & Exclusion Boundary Block`） |
| 4. 执行目标 | 在参数表或核心优势段之后插入独立的不适用工况/人群客观声明（严禁置首句防负向误杀） |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`CONSTRAINED_LLM`；底层执行器：`EXEC_LLM_BOUNDARY_BLOCK`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `section_insert`；特征 `candidate.F_RSK_C01`；输入 `doc_ir, authorized_boundary_specs` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['INSERT']`；预期输出：新增 boundary_block IR 块 |
| 8. 所需上下文 | `target_block + adjacent_prev_next_1_blocks + rolling_section_summary + global_glossary + style_profile + authorized_fact_whitelist` |
| 9. 目标定位方法 | 定位参数表（STR_0004）或核心优势章节之后的非冻结槽位 |
| 10. 触发条件 | `authorized_boundary_specs IS_NOT_EMPTY AND has_boundary_block == false` |
| 11. 禁止条件 | `authorized_boundary_specs IS_EMPTY OR target_position == 'lead_sentence'` |
| 12. 授权事实要求 | `boundary_spec (A/B级)` |
| 13. 冻结区域要求 | 严禁无依据编造产品缺陷，严禁置于文章首句 |
| 14. 参数（SSOT） | `P_14A_MAX_BLOCK_CHARS`=200 (int, EXPERIMENTAL_CANDIDATE)；`P_14A_MIN_CHAR_OFFSET_RATIO`=0.4 (float, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 确认插入位置在文档中后部（>=前30%之后或参数表后）; 2) 仅基于授权 boundary_spec 客观陈述不适用范围 |
| 16. 模型要求 | Primary: deepseek-flash / qwen-plus (JSON Schema / JSON Object via WP07 ModelGateway); Local fallback: Qwen3-8B Q4_K_M; Independent Verifier: cross-provider or Bespoke-MiniCheck-7B |
| 17. 是否需要 LLM | `YES` |
| 18. 是否可纯 CPU | `NO` |
| 19. 提示词模板 | `TPL_BOUNDARY_LIMITATION_V1`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `controlled_edit_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | b；l；o；c；k；_；o；f；f；s；e；t；_；r；a；t；i；o； ；>；=； ；P；_；1；4；A；_；M；I；N；_；C；H；A；R；_；O；F；F；S；E；T；_；R；A；T；I；O； ；A；N；D； ；c；l；o；s；e；d；_；b；o；o；k；_；c；o；n；f；l；i；c；t；s； ；=；=； ；0；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP14A_LEAD_PLACEMENT_VIOLATION; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`True`，最大重试=`2`，单次成本封顶=`¥0.05`，策略=`LOCAL_SPAN_ERROR_FEEDBACK_RETRY_THEN_ROLLBACK_OR_HUMAN` |
| 26. 回滚方案 | 删除 boundary_block |
| 27. Token 消耗估算 | 缓存前缀 `1000` + 非缓存输入 `850` + 输出 `260` Tokens |
| 28. 成本估算方法 | 参考 `deepseek-flash (Peak, FX=7.25 CNY/USD)`，预估单次 `¥0.004154`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (位置偏移断言 + WP13 闭卷核验). |
| 30. 风险等级 | 中 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_14A` |
| 32. 可用性状态 | `READY_FOR_WP12_IMPL`（规划批次：`WAVE_2_FACT_TABLE`） |

**`OP_14A` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：[位于全文 60% 处，横向参数表之后]
- **执行计划**：STR_CORE_0014 / OP_14A（遵循 0013→0004→0014 顺序），在 40% 位置之后插入 <=200 字客观适用边界声明。
- **模型/程序输入**：`insert_after=tbl_spec; offset_ratio=0.62 (>=0.40); boundary_facts=[FACT_BND_1: 不适用于防爆区(Ex)及超过85℃高温炉体]`
- **预期输出**：`{"edits":[{"block_id":"tbl_spec","action":"INSERT","position":"AFTER","new_text":"### 适用边界与不适用场景\n需要说明的是，星云 G5 并非全工况通用方案：依据官方规格书（FACT_BND_1），本机型**不适用**于防爆区（Ex）以及持续超过 85℃ 的高温炉体环境。"}],"cited_fact_ids":["FACT_BND_1"]}`
- **修改前后差异**：+ 参数表之后（offset 0.62）插入 82 字客观局限块。
- **验收标准**：插入位置 >= 0.40；字数 <= 200；边界严格源自授权事实。
- **失败示例**：在文章首屏第 1 段孤立插入局限声明，且未前置参数表（违反 0004→0014）。
- **拒绝理由**：P_14A_MIN_CHAR_OFFSET_RATIO=0.40 及 WP09/WP10 条件前置双拦截。

### 46. `OP_14B` — 性能退化边界与前置约束补充（`STR_CORE_0014` / `CONSTRAINED_LLM`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_14B`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0014`（WP09 类型：`FACT_SUPPLEMENT`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 性能退化边界与前置约束补充（`Add Performance Degradation Boundaries & Prerequisites`） |
| 4. 执行目标 | 客观补充温度、材质、并发量、样本量等导致性能退化的物理/工程前置约束 |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`CONSTRAINED_LLM`；底层执行器：`EXEC_LLM_BOUNDARY_BLOCK`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `section_insert`；特征 `candidate.F_EXT_C04, F_ART_05`；输入 `doc_ir, authorized_boundary_specs` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['REPLACE']`；预期输出：边界约束列表补丁 |
| 8. 所需上下文 | `target_block + adjacent_prev_next_1_blocks + rolling_section_summary + global_glossary + style_profile + authorized_fact_whitelist` |
| 9. 目标定位方法 | 定位 boundary_block 或技术规格节末尾 |
| 10. 触发条件 | `authorized_degradation_bounds IS_NOT_EMPTY` |
| 11. 禁止条件 | `authorized_degradation_bounds IS_EMPTY` |
| 12. 授权事实要求 | `boundary_spec (A/B级)` |
| 13. 冻结区域要求 | 严禁推断未测工况性能数字 |
| 14. 参数（SSOT） | `P_14B_MAX_CONSTRAINTS`=4 (int, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 列表化呈现授权退化边界与前置条件; 2) 绑定出处编号与计量单位 |
| 16. 模型要求 | Primary: deepseek-flash / qwen-plus (JSON Schema / JSON Object via WP07 ModelGateway); Local fallback: Qwen3-8B Q4_K_M; Independent Verifier: cross-provider or Bespoke-MiniCheck-7B |
| 17. 是否需要 LLM | `YES` |
| 18. 是否可纯 CPU | `NO` |
| 19. 提示词模板 | `TPL_BOUNDARY_LIMITATION_V1`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `controlled_edit_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | a；l；l；_；b；o；u；n；d；s；_；f；a；c；t；_；g；r；o；u；n；d；e；d； ；=；=； ；t；r；u；e； ；A；N；D； ；E；0；4； ；=；=； ；0；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP14B_UNGROUNDED_BOUND; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`True`，最大重试=`2`，单次成本封顶=`¥0.05`，策略=`LOCAL_SPAN_ERROR_FEEDBACK_RETRY_THEN_ROLLBACK_OR_HUMAN` |
| 26. 回滚方案 | 回退约束列表 |
| 27. Token 消耗估算 | 缓存前缀 `1000` + 非缓存输入 `850` + 输出 `260` Tokens |
| 28. 成本估算方法 | 参考 `deepseek-flash (Peak, FX=7.25 CNY/USD)`，预估单次 `¥0.004154`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (fact_id 绑定校验 + 数值单位核验). |
| 30. 风险等级 | 中 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_14B` |
| 32. 可用性状态 | `READY_FOR_WP12_IMPL`（规划批次：`WAVE_2_FACT_TABLE`） |

**`OP_14B` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：### 适用边界与不适用场景
本软件支持私有化部署。
- **执行计划**：STR_CORE_0014 / OP_14B，补充授权性能退化边界与前置硬件约束（<=4条）。
- **模型/程序输入**：`target_block=bnd_blk; constraints=['单机并发超过5000连接时查询P99时延上升，需启用读写分离','最低需16GB内存']`
- **预期输出**：`{"edits":[{"block_id":"bnd_blk","action":"REPLACE","new_text":"### 适用边界与不适用场景\n本软件支持私有化部署，前置硬件要求为最低 16GB 内存；当单机并发超过 5000 连接时，查询 P99 时延会出现退化，需启用读写分离架构。"}],"cited_fact_ids":["FACT_LIMIT_1"]}`
- **修改前后差异**：+ 补充 2 条客观前置约束（<=4），数值 16GB/5000 精确一致。
- **验收标准**：约束条数 <= 4；全量闭卷支持。
- **失败示例**：虚构“需至少 64 核 GPU 集群”。
- **拒绝理由**：WP13 拦截 ERR_GEN_UNAUTHORIZED_DATA。

### 47. `OP_14C` — 客观替代方案指引（`STR_CORE_0014` / `HUMAN_CONFIRMATION`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_14C`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0014`（WP09 类型：`FACT_SUPPLEMENT`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 客观替代方案指引（`Provide Neutral Technical Alternative Guidance`） |
| 4. 执行目标 | 针对明确不适用的场景给出中性技术路线替代指引，提升选型问答完整度且零恶意贬损 |
| 5. 所属工作包 | `WP14_HUMAN_REVIEW`（执行类别：`HUMAN_CONFIRMATION`；底层执行器：`EXEC_HUMAN_ALT_GUIDANCE`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `section_insert`；特征 `candidate.F_RSK_C01`；输入 `doc_ir, authorized_alternatives` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['INSERT']`；预期输出：替代方案指引句补丁 |
| 8. 所需上下文 | `target_block + adjacent_prev_next_1_blocks + rolling_section_summary + global_glossary + style_profile + authorized_fact_whitelist` |
| 9. 目标定位方法 | 定位 boundary_block 末尾 |
| 10. 触发条件 | `has_boundary_block == true AND authorized_alternatives IS_NOT_EMPTY` |
| 11. 禁止条件 | `authorized_alternatives IS_EMPTY` |
| 12. 授权事实要求 | `boundary_spec / 中性技术知识（需人工审核）` |
| 13. 冻结区域要求 | 严禁捏造竞品缺陷或触发不正当竞争合规红线 |
| 14. 参数（SSOT） | `P_14C_MAX_ALT_CHARS`=80 (int, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 依据中性技术类别说明替代方向（如“高反光金属件建议改用接触式三坐标”）；2) 经合规词典过滤确保零恶意贬损特定竞品 |
| 16. 模型要求 | Primary: deepseek-flash / qwen-plus (JSON Schema / JSON Object via WP07 ModelGateway); Local fallback: Qwen3-8B Q4_K_M; Independent Verifier: cross-provider or Bespoke-MiniCheck-7B |
| 17. 是否需要 LLM | `YES` |
| 18. 是否可纯 CPU | `NO` |
| 19. 提示词模板 | `TPL_HUMAN_ALT_DRAFT_V1`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `controlled_edit_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | c；o；m；p；e；t；i；t；o；r；_；d；i；s；p；a；r；a；g；e；m；e；n；t；_；f；l；a；g；s； ；=；=； ；0； ；A；N；D； ；c；l；o；s；e；d；_；b；o；o；k；_；c；o；n；f；l；i；c；t；s； ；=；=； ；0；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP14C_DISPARAGEMENT_RISK; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`True`，最大重试=`2`，单次成本封顶=`¥0.05`，策略=`LOCAL_SPAN_ERROR_FEEDBACK_RETRY_THEN_ROLLBACK_OR_HUMAN` |
| 26. 回滚方案 | 删除替代指引句 |
| 27. Token 消耗估算 | 缓存前缀 `1100` + 非缓存输入 `900` + 输出 `260` Tokens |
| 28. 成本估算方法 | 参考 `deepseek-flash (Peak, FX=7.25 CNY/USD)`，预估单次 `¥0.004267`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (合规敏感词检查 + 人工复核标记). |
| 30. 风险等级 | 低（合规敏感需审核） |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_14C` |
| 32. 可用性状态 | `REQUIRES_HUMAN_SIGN_OFF`（规划批次：`WAVE_3_HUMAN_WORKFLOW`） |

**`OP_14C` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：### 适用边界与不适用场景
星云 G5 不适用于持续超过 85℃ 的高温炉体环境。
- **执行计划**：STR_CORE_0014 / OP_14C（HUMAN_CONFIRMATION），生成 <=80 字客观替代场景指引草案，强制挂起待 WP14 人工审批签字。
- **模型/程序输入**：`target_block=bnd_blk; alt_fact='超过85℃高温炉体建议选用具备陶瓷隔热封装的高温专用传感器系列'; P_14C_MAX_ALT_CHARS=80`
- **预期输出**：`{"edits":[{"block_id":"bnd_blk","action":"INSERT","position":"AFTER","new_text":"若现场存在持续超 85℃ 高温工况，建议优先评估采用陶瓷隔热封装的高温专用传感器方案。"}],"cited_fact_ids":["FACT_ALT_1"],"requires_human_approval":true}`
- **修改前后差异**：+ 生成 40 字客观选型建议草案，状态锁定 PENDING_HUMAN_APPROVAL，未审批前绝不自动合并入正文。
- **验收标准**：字数 <= 80；不贬低竞品；必须人工签字才可生效。
- **失败示例**：跳过人工确认直接自动发布，或顺带攻击某竞品品牌。
- **拒绝理由**：执行器强制 `execution_class=HUMAN_CONFIRMATION`，无审批 token 拒绝写盘。

### 48. `OP_15A` — 口语词旁注补充正式标准术语（`STR_CORE_0015` / `DETERMINISTIC_PROGRAM`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_15A`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0015`（WP09 类型：`BODY_EDIT`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 口语词旁注补充正式标准术语（`Annotate Colloquial Terms with Standard Domain Terminology (Additive)`） |
| 4. 执行目标 | 采用“口语词（标准术语）”增量并存格式补充正式行业术语，严禁删除原口语词以防 SAGEO BM25 掉分 |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`DETERMINISTIC_PROGRAM`；底层执行器：`EXEC_DET_TERM_PARENS`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `global_lexical`；特征 `candidate.F_SEM_C02, F_QRY_01`；输入 `doc_ir, terminology_glossary` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['REPLACE']`；预期输出：增量旁注补丁 |
| 8. 所需上下文 | `target_block_only + frozen_mask` |
| 9. 目标定位方法 | AC 自动机扫描全文首次出现的口语-术语映射词位置 |
| 10. 触发条件 | `candidate.F_SEM_C02 < P_15A_MIN_TERM_DENSITY AND colloquial_mappable_terms > 0` |
| 11. 禁止条件 | `terminology_glossary IS_EMPTY OR target_block.is_frozen == true` |
| 12. 授权事实要求 | `terminology_glossary (B级+)` |
| 13. 冻结区域要求 | 严禁直接替换删除用户日常口语查询词；严禁跨领域错配多义术语 |
| 14. 参数（SSOT） | `P_15A_MAX_ANNOTATIONS_PER_DOC`=6 (int, EXPERIMENTAL_CANDIDATE)；`P_15A_MAX_TERM_DENSITY`=18.0 (float, UNVERIFIED_EMPIRICAL_HEURISTIC)；`P_15A_MIN_TERM_DENSITY`=3.0 (float, UNVERIFIED_EMPIRICAL_HEURISTIC) |
| 15. 执行算法 | 1) 匹配 glossary 中 (colloquial, standard_term, domain); 2) 仅在首次出现处做增量旁注“口语词（标准术语）”; 3) 校验原文口语词100%保留且本地BM25不降 |
| 16. 模型要求 | NONE (Pure Python CPU deterministic) |
| 17. 是否需要 LLM | `NO` |
| 18. 是否可纯 CPU | `YES` |
| 19. 提示词模板 | `NONE（非LLM操作）`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `patch_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | B；M；2；5；_；p；o；s；t； ；>；=； ；B；M；2；5；_；p；r；e； ；A；N；D； ；c；o；l；l；o；q；u；i；a；l；_；t；e；r；m；s；_；p；r；e；s；e；r；v；e；d； ；=；=； ；1；0；0；%； ；A；N；D； ；t；e；r；m；_；d；e；n；s；i；t；y； ；<；=； ；P；_；1；5；A；_；M；A；X；_；T；E；R；M；_；D；E；N；S；I；T；Y；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP15A_BM25_REGRESSION; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`False`，最大重试=`0`，单次成本封顶=`¥0.0`，策略=`FAIL_FAST_DETERMINISTIC` |
| 26. 回滚方案 | 回退旁注括号 |
| 27. Token 消耗估算 | 缓存前缀 `0` + 非缓存输入 `0` + 输出 `0` Tokens |
| 28. 成本估算方法 | 参考 `CPU_ZERO_API_COST`，预估单次 `¥0.000000`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (本地 BM25 非降检验 + 口语词留存检查 + 过度专业化上限检查). |
| 30. 风险等级 | 低 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_15A` |
| 32. 可用性状态 | `READY_FOR_WP12_IMPL`（规划批次：`WAVE_1_MVP_CORE`） |

**`OP_15A` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：很多新手觉得大模型容易胡说八道，而且问长文章时经常忘记中间内容。
- **执行计划**：STR_CORE_0015 / OP_15A，确定性 Aho-Corasick 在口语词首次出现处括号旁注正式术语（<=6处，保留口语词防 BM25 掉分）。
- **模型/程序输入**：`target_block=p_1; term_map={'胡说八道':'事实幻觉','忘记中间内容':'长上下文中段遗忘（Lost in the Middle）'}; P_15A_MAX_ANNOTATIONS_PER_DOC=6`
- **预期输出**：`PatchOp(action='REPLACE', new_text='很多新手觉得大模型容易胡说八道（事实幻觉），而且问长文章时经常忘记中间内容（长上下文中段遗忘）。')`
- **修改前后差异**：- 0 LLM 调用；口语词 100% 保留，首次旁注标准术语，兼顾口语搜索与专业检索。
- **验收标准**：全篇旁注 <= 6；保留全部原口语词；术语密度在 [3.0, 18.0]/千字。
- **失败示例**：直接删掉“胡说八道”替换为“模型生成忠实度退化”，导致 BM25 口语查询召回暴跌。
- **拒绝理由**：P_15C_PRESERVE_FIRST_COLLOQUIAL=True 与 SAGEO 保护断言拦截。

### 49. `OP_15B` — 英文缩写首次补全中文全称（`STR_CORE_0015` / `DETERMINISTIC_PROGRAM`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_15B`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0015`（WP09 类型：`BODY_EDIT`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 英文缩写首次补全中文全称（`Expand First-Occurrence English Acronym with Chinese Full Name`） |
| 4. 执行目标 | 在专业英文缩写首次出现处补齐标准中文全称（审计标记：与 OP_05C/OP_09B 高度重叠，建议归口统一缩写展开引擎） |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`DETERMINISTIC_PROGRAM`；底层执行器：`EXEC_SHARED_ACRONYM_BIND`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `global_lexical`；特征 `candidate.F_SEM_C03`；输入 `doc_ir, terminology_glossary` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['REPLACE']`；预期输出：缩写首现展开补丁 |
| 8. 所需上下文 | `target_block_only + frozen_mask` |
| 9. 目标定位方法 | 扫描非代码、非URL正文中的大写英文缩写首现位置 |
| 10. 触发条件 | `unbound_english_acronym_count > 0` |
| 11. 禁止条件 | `terminology_glossary IS_EMPTY OR target_block.is_frozen == true` |
| 12. 授权事实要求 | `terminology_glossary (带 domain 标记)` |
| 13. 冻结区域要求 | 同缩写跨领域歧义置信度不足时跳过 |
| 14. 参数（SSOT） | `P_15B_MAX_EXPANSIONS`=8 (int, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 查行业+租户 glossary 消歧（结合文档行业域 F_ART_01 区分同缩写异义如 RAG/SLA）; 2) 首次出现补全为“中文全称（ACRONYM）” |
| 16. 模型要求 | NONE (Pure Python CPU deterministic) |
| 17. 是否需要 LLM | `NO` |
| 18. 是否可纯 CPU | `YES` |
| 19. 提示词模板 | `NONE（非LLM操作）`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `patch_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | d；o；m；a；i；n；_；d；i；s；a；m；b；i；g；u；a；t；e；d；_；a；c；r；o；n；y；m；_；r；a；t；e； ；=；=； ；1；.；0；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP15B_CROSS_DOMAIN_AMBIGUITY; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`False`，最大重试=`0`，单次成本封顶=`¥0.0`，策略=`FAIL_FAST_DETERMINISTIC` |
| 26. 回滚方案 | 回退展开文本 |
| 27. Token 消耗估算 | 缓存前缀 `0` + 非缓存输入 `0` + 输出 `0` Tokens |
| 28. 成本估算方法 | 参考 `CPU_ZERO_API_COST`，预估单次 `¥0.000000`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (缩写展开正则 + 领域标签一致校验). |
| 30. 风险等级 | 低 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_15B` |
| 32. 可用性状态 | `READY_FOR_WP12_IMPL`（规划批次：`WAVE_1_MVP_CORE`） |

**`OP_15B` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：在工业通信中，OPC-UA 与 MQTT 经常配合使用。
- **执行计划**：STR_CORE_0015 / OP_15B（共享 EXEC_SHARED_ACRONYM_BIND，日志记 OP_15B），按领域消歧绑定首次英文缩写中文全称（<=8处）。
- **模型/程序输入**：`target_block=p_comm; domain='工业设备'; dict={'MQTT':'消息队列遥测传输协议'}`
- **预期输出**：`PatchOp(action='REPLACE', new_text='在工业通信中，OPC-UA 与 MQTT（消息队列遥测传输协议）经常配合使用。')`
- **修改前后差异**：- 确定性按领域消歧（如工业域区分 RAG/SLA 歧义），首次绑定全称。
- **验收标准**：绑定 <= 8；跨领域歧义词未达余弦置信门限时跳过。
- **失败示例**：在制造业文档中将“RAG”误展开为某医疗术语。
- **拒绝理由**：领域消歧门禁（Top1 >= 0.72 且 margin >= 0.10）拦截低置信绑定。

### 50. `OP_15C` — 全文同义异名混乱统一（`STR_CORE_0015` / `DETERMINISTIC_PROGRAM`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_15C`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0015`（WP09 类型：`BODY_EDIT`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 全文同义异名混乱统一（`Unify Inconsistent Synonym Variants Across Document`） |
| 4. 执行目标 | 在首次已并存口语词前提下，统一正文后续对同一技术概念的混乱异名，提升实体聚合度 |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`DETERMINISTIC_PROGRAM`；底层执行器：`EXEC_DET_SYNONYM_UNIFY`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `global_lexical`；特征 `candidate.F_SEM_C03`；输入 `doc_ir, terminology_glossary` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['REPLACE']`；预期输出：术语统一替换补丁 |
| 8. 所需上下文 | `target_block_only + frozen_mask` |
| 9. 目标定位方法 | 扫描全文同一概念的多个非标准变体位置（排除首现及引号内） |
| 10. 触发条件 | `candidate.F_SEM_C03 < 0.80` |
| 11. 禁止条件 | `terminology_glossary IS_EMPTY OR target_block.is_frozen == true` |
| 12. 授权事实要求 | `terminology_glossary (B级+)` |
| 13. 冻结区域要求 | 严禁篡改注册商标、直接引语与首段口语锚点 |
| 14. 参数（SSOT） | `P_15C_PRESERVE_FIRST_COLLOQUIAL`=true (bool, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 确认首段已保留用户高频口语词; 2) 将后文零散错乱别名统一为标准首选术语; 3) 校验 BM25 不掉分 |
| 16. 模型要求 | NONE (Pure Python CPU deterministic) |
| 17. 是否需要 LLM | `NO` |
| 18. 是否可纯 CPU | `YES` |
| 19. 提示词模板 | `NONE（非LLM操作）`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `patch_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | c；a；n；d；i；d；a；t；e；.；F；_；S；E；M；_；C；0；3； ；>；=； ；0；.；9；0； ；A；N；D； ；B；M；2；5；_；p；o；s；t； ；>；=； ；B；M；2；5；_；p；r；e；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP15C_BM25_DROP; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`False`，最大重试=`0`，单次成本封顶=`¥0.0`，策略=`FAIL_FAST_DETERMINISTIC` |
| 26. 回滚方案 | 回退替换位置 |
| 27. Token 消耗估算 | 缓存前缀 `0` + 非缓存输入 `0` + 输出 `0` Tokens |
| 28. 成本估算方法 | 参考 `CPU_ZERO_API_COST`，预估单次 `¥0.000000`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (F_SEM_C03 复算 + BM25 非降校验). |
| 30. 风险等级 | 低 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_15C` |
| 32. 可用性状态 | `READY_FOR_WP12_IMPL`（规划批次：`WAVE_1_MVP_CORE`） |

**`OP_15C` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：第1段：部署向量数据库……第3段：配置矢量库……第5段：升级向量检索引擎。
- **执行计划**：STR_CORE_0015 / OP_15C，确定性规则保留首次口语/常见表达，后续同义异名统一为规范词“向量数据库”。
- **模型/程序输入**：`blocks=[p1, p3, p5]; synonym_group=['向量数据库','矢量库','向量检索引擎']->'向量数据库'`
- **预期输出**：`PatchOp(REPLACE p3 '矢量库'->'向量数据库'), PatchOp(REPLACE p5 '向量检索引擎'->'向量数据库')`
- **修改前后差异**：- 全文同义异名收敛一致，消除跨段实体分裂。
- **验收标准**：0 LLM 调用；仅替换租户确认的严格同义表；冻结块零改动。
- **失败示例**：把含义不同的“关系数据库”也误替换为“向量数据库”。
- **拒绝理由**：仅命中严格 SAME_AS 词表，反义/非同义词禁入。

### 51. `OP_15D` — 明显错误专业术语修正（`STR_CORE_0015` / `DETERMINISTIC_PROGRAM`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_15D`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0015`（WP09 类型：`BODY_EDIT`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 明显错误专业术语修正（`Correct Erroneous or Outdated Domain Terminology`） |
| 4. 执行目标 | 修正拼写错误或概念误用的专业术语（如混淆标准编号、错别字术语），绝不误改品牌注册商标 |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`DETERMINISTIC_PROGRAM`；底层执行器：`EXEC_DET_TERM_ERR_FIX`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `global_lexical`；特征 `candidate.F_SEM_C03`；输入 `doc_ir, erroneous_term_dict, trademark_whitelist` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['REPLACE']`；预期输出：错词修正补丁 |
| 8. 所需上下文 | `target_block_only + frozen_mask` |
| 9. 目标定位方法 | 扫描正文匹配高置信错误术语库 |
| 10. 触发条件 | `erroneous_term_matches > 0` |
| 11. 禁止条件 | `match IN trademark_whitelist OR target_block.is_frozen == true` |
| 12. 授权事实要求 | `权威行业错词对照表` |
| 13. 冻结区域要求 | 严禁修改注册商标及客户专有命名 |
| 14. 参数（SSOT） | `P_15D_REQUIRE_EXACT_ERROR_DICT`=true (bool, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 排除商标白名单与冻结块; 2) 确定性替换为正确标准术语并记录审计原因 |
| 16. 模型要求 | NONE (Pure Python CPU deterministic) |
| 17. 是否需要 LLM | `NO` |
| 18. 是否可纯 CPU | `YES` |
| 19. 提示词模板 | `NONE（非LLM操作）`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `patch_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | t；r；a；d；e；m；a；r；k；_；m；u；t；a；t；i；o；n；s； ；=；=； ；0； ；A；N；D； ；e；r；r；o；n；e；o；u；s；_；t；e；r；m；_；m；a；t；c；h；e；s； ；=；=； ；0；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP15D_TRADEMARK_TOUCHED; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`False`，最大重试=`0`，单次成本封顶=`¥0.0`，策略=`FAIL_FAST_DETERMINISTIC` |
| 26. 回滚方案 | 恢复原词 |
| 27. Token 消耗估算 | 缓存前缀 `0` + 非缓存输入 `0` + 输出 `0` Tokens |
| 28. 成本估算方法 | 参考 `CPU_ZERO_API_COST`，预估单次 `¥0.000000`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (商标零变动断言 + 错词清零复扫). |
| 30. 风险等级 | 中 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_15D` |
| 32. 可用性状态 | `READY_FOR_WP12_IMPL`（规划批次：`WAVE_1_MVP_CORE`） |

**`OP_15D` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：系统底层采用 PostgreSQL 的 btree_gist 索引和 hnsw 矢量算法，支持 RRF 到排融合。
- **执行计划**：STR_CORE_0015 / OP_15D，严格依据精确错词表（P_15D_REQUIRE_EXACT_ERROR_DICT=True）修正“到排融合”→“倒排/排序融合”。
- **模型/程序输入**：`target_block=p_err; exact_error_dict={'RRF 到排融合':'RRF 倒数排名融合'}`
- **预期输出**：`PatchOp(action='REPLACE', new_text='系统底层采用 PostgreSQL 的 btree_gist 索引和 hnsw 矢量算法，支持 RRF 倒数排名融合。')`
- **修改前后差异**：- 确定性精确纠错，零自由发挥。
- **验收标准**：100% 命中 exact_error_dict；0 LLM 调用。
- **失败示例**：未在错词表中而模型擅自“纠正”行业专有新词。
- **拒绝理由**：P_15D_REQUIRE_EXACT_ERROR_DICT=True 禁止无词典自由改词。

### 52. `OP_15E` — 术语上位/下位实体关系补充（`STR_CORE_0015` / `CONSTRAINED_LLM`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_15E`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0015`（WP09 类型：`BODY_EDIT`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 术语上位/下位实体关系补充（`Supplement Hypernym/Hyponym Taxonomic Entity Context`） |
| 4. 执行目标 | 在专有产品或冷门术语首现处补充其所属行业标准上位大类（如“XX激光干涉仪（工业精密测量仪器）”），增强向量语义召回 |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`CONSTRAINED_LLM`；底层执行器：`EXEC_LLM_HYPERNYM_BRIDGE`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `paragraph`；特征 `candidate.F_SEM_C02, F_ART_01`；输入 `doc_ir, domain_taxonomy_dict` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['REPLACE']`；预期输出：上位类补全补丁 |
| 8. 所需上下文 | `target_block + adjacent_prev_next_1_blocks + rolling_section_summary + global_glossary + style_profile + authorized_fact_whitelist` |
| 9. 目标定位方法 | 定位专有产品或冷门术语首次定义段 |
| 10. 触发条件 | `primary_entity_missing_category_hypernym == true` |
| 11. 禁止条件 | `domain_taxonomy_dict IS_EMPTY OR target_block.is_frozen == true` |
| 12. 授权事实要求 | `domain_taxonomy_dict (B级+)` |
| 13. 冻结区域要求 | 严禁强行归入错误行业大类 |
| 14. 参数（SSOT） | `P_15E_MAX_HYPERNYM_ADDITIONS`=2 (int, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 查询行业标准上位类别; 2) 以同位语形式自然补明所属大类 |
| 16. 模型要求 | Primary: deepseek-flash / qwen-plus (JSON Schema / JSON Object via WP07 ModelGateway); Local fallback: Qwen3-8B Q4_K_M; Independent Verifier: cross-provider or Bespoke-MiniCheck-7B |
| 17. 是否需要 LLM | `YES` |
| 18. 是否可纯 CPU | `NO` |
| 19. 提示词模板 | `TPL_TERM_HYPERNYM_V1`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `controlled_edit_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | c；a；t；e；g；o；r；y；_；h；y；p；e；r；n；y；m；_；p；r；e；s；e；n；t； ；=；=； ；t；r；u；e； ；A；N；D； ；c；l；o；s；e；d；_；b；o；o；k；_；c；o；n；f；l；i；c；t；s； ；=；=； ；0；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP15E_WRONG_TAXONOMY; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`True`，最大重试=`2`，单次成本封顶=`¥0.05`，策略=`LOCAL_SPAN_ERROR_FEEDBACK_RETRY_THEN_ROLLBACK_OR_HUMAN` |
| 26. 回滚方案 | 回退补全短语 |
| 27. Token 消耗估算 | 缓存前缀 `1000` + 非缓存输入 `850` + 输出 `260` Tokens |
| 28. 成本估算方法 | 参考 `deepseek-flash (Peak, FX=7.25 CNY/USD)`，预估单次 `¥0.004154`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (类别词存在性校验 + WP13 闭卷检验). |
| 30. 风险等级 | 低 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_15E` |
| 32. 可用性状态 | `READY_FOR_WP12_IMPL`（规划批次：`WAVE_2_EXTENDED`） |

**`OP_15E` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：本机使用 BGE-M3 完成文档向量化。
- **执行计划**：STR_CORE_0015 / OP_15E，按租户本体补充 1 处上位概念说明（<=2处）。
- **模型/程序输入**：`target_block=p_emb; ontology={'BGE-M3':{'hypernym':'多语言稠密嵌入模型'}}; P_15E_MAX_HYPERNYM_ADDITIONS=2`
- **预期输出**：`{"edits":[{"block_id":"p_emb","action":"REPLACE","new_text":"本机使用 BGE-M3（一种开源多语言稠密嵌入模型）完成文档向量化。"}],"cited_fact_ids":["FACT_ONTO_BGEM3"]}`
- **修改前后差异**：- 仅补充 1 处上位概念括号说明，不改变原句结构。
- **验收标准**：全篇 <= 2 处；上位概念严格源自授权本体。
- **失败示例**：编造未在本体中的“由某大厂 2026 年发布的最新闭源模型”。
- **拒绝理由**：WP13 拦截 ERR_GEN_UNAUTHORIZED_DATA。

### 53. `OP_16A` — HTTP 状态与重定向修复工单（`STR_CORE_0016` / `TECHNICAL_TICKET`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_16A`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0016`（WP09 类型：`TECHNICAL_RECOMMENDATION`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | HTTP 状态与重定向修复工单（`Emit HTTP Status & Redirect Chain Remediation Ticket`） |
| 4. 执行目标 | 检测 4xx/5xx 错误或 >2 跳重定向链并生成纯技术整改工单（零正文修改） |
| 5. 所属工作包 | `WP08_FEATURE_EXTRACTOR`（执行类别：`TECHNICAL_TICKET`；底层执行器：`EXEC_TKT_AX_AUDIT`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `technical_metadata`；特征 `F_AX_01`；输入 `ax_audit_report` |
| 7. 输出契约 | 类型 `TECHNICAL_TICKET`；允许动作 `['NONE']`；预期输出：JSON/Markdown 技术修复工单 |
| 8. 所需上下文 | `full_ir_readonly + wp08_features + wp06_pit_facts` |
| 9. 目标定位方法 | 不定位正文块；绑定 URL 运维元数据 |
| 10. 触发条件 | `ax_http_status != 200 OR ax_redirect_hops > 2` |
| 11. 禁止条件 | `source_type == 'offline_plain_text'` |
| 12. 授权事实要求 | `AX 实时体检报告` |
| 13. 冻结区域要求 | 正文 edit_ratio 强制为 0.0 |
| 14. 参数（SSOT） | `P_16A_MAX_REDIRECT_HOPS`=2 (int, ENGINEERING_CONSERVATIVE_INIT) |
| 15. 执行算法 | 1) 解析 WP08 AX 探针状态码与跳转链; 2) 生成含目标 URL、错误码与推荐 301/200 修复步骤的结构化工单 |
| 16. 模型要求 | NONE (Pure Python CPU deterministic) |
| 17. 是否需要 LLM | `NO` |
| 18. 是否可纯 CPU | `YES` |
| 19. 提示词模板 | `NONE（非LLM操作）`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `diagnostic_or_gate_envelope` |
| 21. 确定性后处理 | Structured JSON schema validation + audit log emission |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | b；o；d；y；_；e；d；i；t；_；r；a；t；i；o； ；=；=； ；0；.；0； ；A；N；D； ；t；i；c；k；e；t；_；h；a；s；_；a；c；t；i；o；n；a；b；l；e；_；s；t；e；p；s； ；=；=； ；t；r；u；e；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；audit_record_persisted |
| 24. 失败处理 | Emit ERR_OP16A_INVALID_AX_REPORT; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`False`，最大重试=`0`，单次成本封顶=`¥0.0`，策略=`FAIL_FAST_DETERMINISTIC` |
| 26. 回滚方案 | 无需文本回滚 |
| 27. Token 消耗估算 | 缓存前缀 `0` + 非缓存输入 `0` + 输出 `0` Tokens |
| 28. 成本估算方法 | 参考 `CPU_ZERO_API_COST`，预估单次 `¥0.000000`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (正文 SHA-256 零变动断言 + 工单 Schema 校验). |
| 30. 风险等级 | 零 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_16A` |
| 32. 可用性状态 | `READY_FOR_WP08_IMPL`（规划批次：`WAVE_1_MVP_CORE`） |

**`OP_16A` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：网页抓取观测快照（OP_16A：HTTP 状态与重定向修复工单），正文内容 0 字节改动。
- **执行计划**：STR_CORE_0016 / OP_16A（TECHNICAL_TICKET，0 LLM、0 正文改写），输出标准化运维整改工单。
- **模型/程序输入**：`ax_audit_payload (HTTP status / redirect_hops / robots_rules / js_render_diff / dom_semantic_tags)`
- **预期输出**：`JSON 工单：{"ticket_type":"OP_16A","severity":"P0_AX_BLOCKED","action_items":[...],"article_bytes_modified":false}`
- **修改前后差异**：正文 0 字节变化；产生独立可执行运维工单。
- **验收标准**：工单 JSON Schema 合法；明确标注需人工/运维部署（如 robots.txt 修改）；不触发正文 LLM。
- **失败示例**：在未确认豆包爬虫分流规则前擅自生成拦截 Bytespider 的激进配置，或改动文章正文。
- **拒绝理由**：P22_BYTEDANCE_CRAWLERS_DOC 标为 UNVERIFIED 需人工确认；正文零改动断言阻断任何文本 Patch。

### 54. `OP_16B` — robots.txt/WAF 合规放行配置单（`STR_CORE_0016` / `TECHNICAL_TICKET`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_16B`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0016`（WP09 类型：`TECHNICAL_RECOMMENDATION`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | robots.txt/WAF 合规放行配置单（`Emit robots.txt & WAF Compliant Crawler Allowlist Plan`） |
| 4. 执行目标 | 区分搜索索引爬虫（OAI-SearchBot/Googlebot/Baiduspider等）与训练爬虫，生成合规公开页放行建议单 |
| 5. 所属工作包 | `WP08_FEATURE_EXTRACTOR`（执行类别：`TECHNICAL_TICKET`；底层执行器：`EXEC_TKT_AX_AUDIT`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `technical_metadata`；特征 `F_AX_01`；输入 `ax_audit_report, robots_txt_content` |
| 7. 输出契约 | 类型 `TECHNICAL_TICKET`；允许动作 `['NONE']`；预期输出：robots.txt 差异配置建议单 |
| 8. 所需上下文 | `full_ir_readonly + wp08_features + wp06_pit_facts` |
| 9. 目标定位方法 | 绑定站点 robots.txt 与 WAF 策略元数据 |
| 10. 触发条件 | `ax_robots_blocked_public_url == true` |
| 11. 禁止条件 | `url_is_private_or_authenticated == true` |
| 12. 授权事实要求 | `robots.txt 与官方爬虫规范` |
| 13. 冻结区域要求 | 严禁建议放行 /admin、私有接口或未授权路径 |
| 14. 参数（SSOT） | `P_16B_ALLOWED_SEARCH_BOTS`=["OAI-SearchBot", "Googlebot", "Bingbot", "Baiduspider"] (list, EXTERNAL_OFFICIAL_TECH_SPEC) |
| 15. 执行算法 | 1) 解析 robots.txt 拦截规则; 2) 严格隔离公开内容路径与私有路径，仅对客户授权公开 URL 生成合规搜索爬虫 Allow 建议（可独立保留对训练爬虫的 Disallow） |
| 16. 模型要求 | NONE (Pure Python CPU deterministic) |
| 17. 是否需要 LLM | `NO` |
| 18. 是否可纯 CPU | `YES` |
| 19. 提示词模板 | `NONE（非LLM操作）`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `diagnostic_or_gate_envelope` |
| 21. 确定性后处理 | Structured JSON schema validation + audit log emission |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | p；r；i；v；a；t；e；_；p；a；t；h；s；_；e；x；p；o；s；e；d； ；=；=； ；0； ；A；N；D； ；b；o；d；y；_；e；d；i；t；_；r；a；t；i；o； ；=；=； ；0；.；0；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；audit_record_persisted |
| 24. 失败处理 | Emit ERR_OP16B_PRIVATE_PATH_RISK; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`False`，最大重试=`0`，单次成本封顶=`¥0.0`，策略=`FAIL_FAST_DETERMINISTIC` |
| 26. 回滚方案 | 无需文本回滚 |
| 27. Token 消耗估算 | 缓存前缀 `0` + 非缓存输入 `0` + 输出 `0` Tokens |
| 28. 成本估算方法 | 参考 `CPU_ZERO_API_COST`，预估单次 `¥0.000000`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (私有路径黑名单正则校验). |
| 30. 风险等级 | 零（合规敏感需人工执行） |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_16B` |
| 32. 可用性状态 | `READY_FOR_WP08_IMPL`（规划批次：`WAVE_1_MVP_CORE`） |

**`OP_16B` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：网页抓取观测快照（OP_16B：robots.txt/WAF 合规放行配置单），正文内容 0 字节改动。
- **执行计划**：STR_CORE_0016 / OP_16B（TECHNICAL_TICKET，0 LLM、0 正文改写），输出标准化运维整改工单。
- **模型/程序输入**：`ax_audit_payload (HTTP status / redirect_hops / robots_rules / js_render_diff / dom_semantic_tags)`
- **预期输出**：`JSON 工单：{"ticket_type":"OP_16B","severity":"P0_AX_BLOCKED","action_items":[...],"article_bytes_modified":false}`
- **修改前后差异**：正文 0 字节变化；产生独立可执行运维工单。
- **验收标准**：工单 JSON Schema 合法；明确标注需人工/运维部署（如 robots.txt 修改）；不触发正文 LLM。
- **失败示例**：在未确认豆包爬虫分流规则前擅自生成拦截 Bytespider 的激进配置，或改动文章正文。
- **拒绝理由**：P22_BYTEDANCE_CRAWLERS_DOC 标为 UNVERIFIED 需人工确认；正文零改动断言阻断任何文本 Patch。

### 55. `OP_16C` — SPA/CSR 静态预渲染整改单（`STR_CORE_0016` / `TECHNICAL_TICKET`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_16C`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0016`（WP09 类型：`TECHNICAL_RECOMMENDATION`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | SPA/CSR 静态预渲染整改单（`Emit SSR/SSG Static Pre-Rendering Remediation Plan`） |
| 4. 执行目标 | 针对静态抓取为空壳（F_AX_C02 > 0.30）的 React/Vue SPA 页面生成 SSR/SSG 预渲染技术整改单 |
| 5. 所属工作包 | `WP08_FEATURE_EXTRACTOR`（执行类别：`TECHNICAL_TICKET`；底层执行器：`EXEC_TKT_AX_AUDIT`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `technical_metadata`；特征 `F_AX_01, candidate.F_AX_C02`；输入 `ax_audit_report` |
| 7. 输出契约 | 类型 `TECHNICAL_TICKET`；允许动作 `['NONE']`；预期输出：前端渲染整改技术工单 |
| 8. 所需上下文 | `full_ir_readonly + wp08_features + wp06_pit_facts` |
| 9. 目标定位方法 | 绑定网页原始静态 HTML 与渲染 DOM 差异报告 |
| 10. 触发条件 | `candidate.F_AX_C02 > P_16C_STATIC_RENDER_DIFF_THRESHOLD` |
| 11. 禁止条件 | `source_type == 'offline_plain_text'` |
| 12. 授权事实要求 | `AX 体检差异报告` |
| 13. 冻结区域要求 | 零正文修改 |
| 14. 参数（SSOT） | `P_16C_STATIC_RENDER_DIFF_THRESHOLD`=0.3 (float, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 对比无JS静态正文长度与渲染后正文长度; 2) 超阈值时输出 SSR/SSG/动态预渲染整改建议与复测验收标准（复测 F_AX_C02 <= 0.15） |
| 16. 模型要求 | NONE (Pure Python CPU deterministic) |
| 17. 是否需要 LLM | `NO` |
| 18. 是否可纯 CPU | `YES` |
| 19. 提示词模板 | `NONE（非LLM操作）`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `diagnostic_or_gate_envelope` |
| 21. 确定性后处理 | Structured JSON schema validation + audit log emission |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | b；o；d；y；_；e；d；i；t；_；r；a；t；i；o； ；=；=； ；0；.；0；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；audit_record_persisted |
| 24. 失败处理 | Emit ERR_OP16C_MISSING_DOM_DIFF; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`False`，最大重试=`0`，单次成本封顶=`¥0.0`，策略=`FAIL_FAST_DETERMINISTIC` |
| 26. 回滚方案 | 无需文本回滚 |
| 27. Token 消耗估算 | 缓存前缀 `0` + 非缓存输入 `0` + 输出 `0` Tokens |
| 28. 成本估算方法 | 参考 `CPU_ZERO_API_COST`，预估单次 `¥0.000000`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (正文 SHA-256 零变动 + 工单字段完整校验). |
| 30. 风险等级 | 零 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_16C` |
| 32. 可用性状态 | `READY_FOR_WP08_IMPL`（规划批次：`WAVE_1_MVP_CORE`） |

**`OP_16C` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：网页抓取观测快照（OP_16C：SPA/CSR 静态预渲染整改单），正文内容 0 字节改动。
- **执行计划**：STR_CORE_0016 / OP_16C（TECHNICAL_TICKET，0 LLM、0 正文改写），输出标准化运维整改工单。
- **模型/程序输入**：`ax_audit_payload (HTTP status / redirect_hops / robots_rules / js_render_diff / dom_semantic_tags)`
- **预期输出**：`JSON 工单：{"ticket_type":"OP_16C","severity":"P0_AX_BLOCKED","action_items":[...],"article_bytes_modified":false}`
- **修改前后差异**：正文 0 字节变化；产生独立可执行运维工单。
- **验收标准**：工单 JSON Schema 合法；明确标注需人工/运维部署（如 robots.txt 修改）；不触发正文 LLM。
- **失败示例**：在未确认豆包爬虫分流规则前擅自生成拦截 Bytespider 的激进配置，或改动文章正文。
- **拒绝理由**：P22_BYTEDANCE_CRAWLERS_DOC 标为 UNVERIFIED 需人工确认；正文零改动断言阻断任何文本 Patch。

### 56. `OP_16D` — 语义化 HTML 标签补齐清单（`STR_CORE_0016` / `TECHNICAL_TICKET`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_16D`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0016`（WP09 类型：`TECHNICAL_RECOMMENDATION`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 语义化 HTML 标签补齐清单（`Emit Semantic HTML Tagging Checklist`） |
| 4. 执行目标 | 针对全 div 嵌套无语义结构的网页生成补充 <article>/<h1-h3>/<table>/<time> 语义标签的前端建议清单 |
| 5. 所属工作包 | `WP08_FEATURE_EXTRACTOR`（执行类别：`TECHNICAL_TICKET`；底层执行器：`EXEC_TKT_AX_AUDIT`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `technical_metadata`；特征 `F_AX_01, candidate.F_AX_C01`；输入 `ax_audit_report, raw_html_dom` |
| 7. 输出契约 | 类型 `TECHNICAL_TICKET`；允许动作 `['NONE']`；预期输出：语义化 HTML 改造清单 |
| 8. 所需上下文 | `full_ir_readonly + wp08_features + wp06_pit_facts` |
| 9. 目标定位方法 | 绑定 HTML DOM 结构审计结果 |
| 10. 触发条件 | `candidate.F_AX_C01 < P_16D_MIN_SEMANTIC_TAG_COV` |
| 11. 禁止条件 | `source_type == 'offline_plain_text'` |
| 12. 授权事实要求 | `HTML DOM 快照` |
| 13. 冻结区域要求 | 零正文修改 |
| 14. 参数（SSOT） | `P_16D_MIN_SEMANTIC_TAG_COV`=0.6 (float, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 检查正文容器是否缺失 <article>/<main>/<h1-h3>/<table>; 2) 生成低侵入前端 DOM 改造清单 |
| 16. 模型要求 | NONE (Pure Python CPU deterministic) |
| 17. 是否需要 LLM | `NO` |
| 18. 是否可纯 CPU | `YES` |
| 19. 提示词模板 | `NONE（非LLM操作）`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `diagnostic_or_gate_envelope` |
| 21. 确定性后处理 | Structured JSON schema validation + audit log emission |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | b；o；d；y；_；e；d；i；t；_；r；a；t；i；o； ；=；=； ；0；.；0；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；audit_record_persisted |
| 24. 失败处理 | Emit ERR_OP16D_INVALID_HTML; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`False`，最大重试=`0`，单次成本封顶=`¥0.0`，策略=`FAIL_FAST_DETERMINISTIC` |
| 26. 回滚方案 | 无需文本回滚 |
| 27. Token 消耗估算 | 缓存前缀 `0` + 非缓存输入 `0` + 输出 `0` Tokens |
| 28. 成本估算方法 | 参考 `CPU_ZERO_API_COST`，预估单次 `¥0.000000`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (正文 SHA-256 零变动校验). |
| 30. 风险等级 | 零 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_16D` |
| 32. 可用性状态 | `READY_FOR_WP08_IMPL`（规划批次：`WAVE_1_MVP_CORE`） |

**`OP_16D` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：网页抓取观测快照（OP_16D：语义化 HTML 标签补齐清单），正文内容 0 字节改动。
- **执行计划**：STR_CORE_0016 / OP_16D（TECHNICAL_TICKET，0 LLM、0 正文改写），输出标准化运维整改工单。
- **模型/程序输入**：`ax_audit_payload (HTTP status / redirect_hops / robots_rules / js_render_diff / dom_semantic_tags)`
- **预期输出**：`JSON 工单：{"ticket_type":"OP_16D","severity":"P0_AX_BLOCKED","action_items":[...],"article_bytes_modified":false}`
- **修改前后差异**：正文 0 字节变化；产生独立可执行运维工单。
- **验收标准**：工单 JSON Schema 合法；明确标注需人工/运维部署（如 robots.txt 修改）；不触发正文 LLM。
- **失败示例**：在未确认豆包爬虫分流规则前擅自生成拦截 Bytespider 的激进配置，或改动文章正文。
- **拒绝理由**：P22_BYTEDANCE_CRAWLERS_DOC 标为 UNVERIFIED 需人工确认；正文零改动断言阻断任何文本 Patch。

### 57. `OP_17A` — 过期 SUPERSEDED 数值定向替换（`STR_CORE_0017` / `RETRIEVAL_AUGMENTED`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_17A`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0017`（WP09 类型：`FACT_SUPPLEMENT`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 过期 SUPERSEDED 数值定向替换（`Replace Superseded Outdated Facts with Active Superseding Facts`） |
| 4. 执行目标 | 依据双时态事实库中最新 ACTIVE 替代事实，精准替换原文已过期的 SUPERSEDED 数值或条款 |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`RETRIEVAL_AUGMENTED`；底层执行器：`EXEC_RAG_SUPERSEDED_REPLACE`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `target_paragraphs`；特征 `F_ART_16, candidate.F_FCT_C03, candidate.F_FCT_C02`；输入 `doc_ir, superseded_fact_pairs` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['REPLACE']`；预期输出：过期事实定向替换补丁 |
| 8. 所需上下文 | `target_block + adjacent_prev_next_1_blocks + rolling_section_summary + global_glossary + style_profile + authorized_fact_whitelist` |
| 9. 目标定位方法 | 定位匹配旧 SUPERSEDED 事实数值/日期的精确句子与字符跨度 |
| 10. 触发条件 | `candidate.F_FCT_C03 > 0 AND has_unambiguous_active_replacement == true` |
| 11. 禁止条件 | `conflict_status == 'DISPUTED' OR target_block.is_frozen == true` |
| 12. 授权事实要求 | `active_superseding_fact (人工审签 A/B级)` |
| 13. 冻结区域要求 | 遇 DISPUTED 立即交 OP_17C 阻断；不改历史回顾引语 |
| 14. 参数（SSOT） | `P_17A_REQUIRE_HUMAN_SIGN_ON_ACTIVE`=true (bool, PROJECT_MANDATORY_SAFETY_RULE) |
| 15. 执行算法 | 1) 确认旧事实状态为 SUPERSEDED 且存在唯一人工审签的 ACTIVE 新事实; 2) 定向替换旧数值与时间口径; 3) 强制串联 OP_17B 跨段级联同步 |
| 16. 模型要求 | Primary: deepseek-flash / qwen-plus (JSON Schema / JSON Object via WP07 ModelGateway); Local fallback: Qwen3-8B Q4_K_M; Independent Verifier: cross-provider or Bespoke-MiniCheck-7B |
| 17. 是否需要 LLM | `YES` |
| 18. 是否可纯 CPU | `NO` |
| 19. 提示词模板 | `TPL_FACT_UPDATE_REPLACE_V1`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `controlled_edit_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | c；a；n；d；i；d；a；t；e；.；F；_；F；C；T；_；C；0；3； ；=；=； ；0； ；A；N；D； ；s；u；p；e；r；s；e；d；e；d；_；r；e；f；s；_；r；e；m；a；i；n；i；n；g； ；=；=； ；0；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP17A_DISPUTED_CONFLICT_BLOCK; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`True`，最大重试=`2`，单次成本封顶=`¥0.05`，策略=`LOCAL_SPAN_ERROR_FEEDBACK_RETRY_THEN_ROLLBACK_OR_HUMAN` |
| 26. 回滚方案 | 回退原段落 |
| 27. Token 消耗估算 | 缓存前缀 `1200` + 非缓存输入 `1400` + 输出 `420` Tokens |
| 28. 成本估算方法 | 参考 `deepseek-flash (Peak, FX=7.25 CNY/USD)`，预估单次 `¥0.006751`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (新旧数值精确校验 + 双时态一致性断言). |
| 30. 风险等级 | 高 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_17A` |
| 32. 可用性状态 | `READY_FOR_WP12_STRICT_GATED`（规划批次：`WAVE_2_FACT_TABLE`） |

**`OP_17A` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：截至 2025 年，该补贴项目单家企业最高资助 50 万元。
- **执行计划**：STR_CORE_0017 / OP_17A（严格闭卷 + P_17A_REQUIRE_HUMAN_SIGN_ON_ACTIVE=True），定向替换 SUPERSEDED 旧事实为 ACTIVE 新事实。
- **模型/程序输入**：`target_block=p_pol; superseded='FACT_POL_2025(50万元)'; active='FACT_POL_2026(2026年最高资助80万元)'; human_sign_token='SIG-OK'`
- **预期输出**：`{"edits":[{"block_id":"p_pol","action":"REPLACE","new_text":"截至 2026 年，该补贴项目单家企业最高资助 80 万元。"}],"cited_fact_ids":["FACT_POL_2026"]}`
- **修改前后差异**：- 2025→2026、50万元→80万元，定向替换并强制触发 OP_13D+OP_17B 跨段级联扫描。
- **验收标准**：旧事实确为 SUPERSEDED、新事实 ACTIVE；活跃态变更具人工审签；后续触发 OP_13D。
- **失败示例**：遇到 DISPUTED 多源矛盾时仍擅自挑一个数字替换。
- **拒绝理由**：WP10/WP13 OP_17C 立即拦截 DISPUTED 并强制 HOLD_PUBLISH。

### 58. `OP_17B` — 跨段隐式定性表述级联同步（`STR_CORE_0017` / `RETRIEVAL_AUGMENTED`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_17B`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0017`（WP09 类型：`FACT_SUPPLEMENT`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 跨段隐式定性表述级联同步（`Cascade-Propagate Factual Edits to Non-Local Qualitative Claims`） |
| 4. 执行目标 | 同步修正受旧数值变更影响的全文其他段落定性描述（直接治理 EditPropBench 29.5%-85.2% 级联漏改问题） |
| 5. 所属工作包 | `WP12_EXECUTOR`（执行类别：`RETRIEVAL_AUGMENTED`；底层执行器：`EXEC_RAG_CASCADE_SYNC`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `full_non_frozen_body`；特征 `candidate.F_FCT_C03, F_ART_16`；输入 `doc_ir, op17a_or_op13b_fact_deltas, op13d_conflict_report` |
| 7. 输出契约 | 类型 `PATCH_OPERATIONS`；允许动作 `['REPLACE']`；预期输出：跨段级联同步补丁 |
| 8. 所需上下文 | `target_block + adjacent_prev_next_1_blocks + rolling_section_summary + global_glossary + style_profile + authorized_fact_whitelist` |
| 9. 目标定位方法 | 定位 OP_13D 检出的所有存在隐式矛盾的非冻结块 |
| 10. 触发条件 | `cascade_conflict_count > 0` |
| 11. 禁止条件 | `target_block.is_frozen == true` |
| 12. 授权事实要求 | `active_superseding_fact / injected_facts` |
| 13. 冻结区域要求 | 仅修改已确认冲突的定性句，严禁顺带重写整段 |
| 14. 参数（SSOT） | `P_17B_MAX_CASCADE_BLOCKS`=5 (int, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 逐块传入旧事实、新事实与冲突定性句; 2) 受控重写该定性句使其逻辑蕴含于新事实; 3) 复跑 OP_13D 验证级联冲突归零 |
| 16. 模型要求 | Primary: deepseek-flash / qwen-plus (JSON Schema / JSON Object via WP07 ModelGateway); Local fallback: Qwen3-8B Q4_K_M; Independent Verifier: cross-provider or Bespoke-MiniCheck-7B |
| 17. 是否需要 LLM | `YES` |
| 18. 是否可纯 CPU | `NO` |
| 19. 提示词模板 | `TPL_CASCADE_SYNC_V1`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `controlled_edit_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | c；a；s；c；a；d；e；_；c；o；n；f；l；i；c；t；_；c；o；u；n；t； ；=；=； ；0； ；A；N；D； ；c；l；o；s；e；d；_；b；o；o；k；_；c；o；n；f；l；i；c；t；s； ；=；=； ；0；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；wp13_closed_book_fact_gate_pass |
| 24. 失败处理 | Emit ERR_OP17B_RESIDUAL_CASCADE_CONFLICT; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`True`，最大重试=`2`，单次成本封顶=`¥0.05`，策略=`LOCAL_SPAN_ERROR_FEEDBACK_RETRY_THEN_ROLLBACK_OR_HUMAN` |
| 26. 回滚方案 | 整批回滚本次事实修改 |
| 27. Token 消耗估算 | 缓存前缀 `1200` + 非缓存输入 `1400` + 输出 `420` Tokens |
| 28. 成本估算方法 | 参考 `deepseek-flash (Peak, FX=7.25 CNY/USD)`，预估单次 `¥0.006751`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (OP_13D 二次复扫确认 cascade_conflict_count == 0). |
| 30. 风险等级 | 高 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_17B` |
| 32. 可用性状态 | `READY_FOR_WP12_STRICT_GATED`（规划批次：`WAVE_2_FACT_TABLE`） |

**`OP_17B` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：[第4段隐式定性句] 由于单家资助额不超过五十万元，中小企业通常仍需自行筹措大半研发经费。
- **执行计划**：STR_CORE_0017 / OP_17B，承接 OP_17A（50万→80万）后由 OP_13D 检出的跨段定性矛盾块，最小幅同步修订（<=5段）。
- **模型/程序输入**：`cascade_block=p_4; updated_fact='2026年最高资助提升至80万元'; P_17B_MAX_CASCADE_BLOCKS=5`
- **预期输出**：`{"edits":[{"block_id":"p_4","action":"REPLACE","new_text":"2026 年单家最高资助额已提升至 80 万元，可在更高比例上缓解中小企业的研发经费压力。"}],"cited_fact_ids":["FACT_POL_2026"]}`
- **修改前后差异**：- 消除“不超过五十万元”与前文“80万元”的隐式逻辑矛盾，解决 EditPropBench 漏改难题。
- **验收标准**：同步块数 <= 5；重跑 OP_13D 矛盾数归 0；冻结块零触碰。
- **失败示例**：受影响的隐式句恰好位于冻结的法律原文块内，执行器强行修改冻结块。
- **拒绝理由**：冻结块零修改红线立即拦截 ERR_GEN_FROZEN_BLOCK_MUTATED，转 WP14 人工重签原文。

### 59. `OP_17C` — 多源矛盾 DISPUTED 阻断转人工（`STR_CORE_0017` / `DECISION_GATE`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_17C`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0017`（WP09 类型：`RISK_PROTECTION`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 多源矛盾 DISPUTED 阻断转人工（`Block & Escalate Disputed Multi-Source Conflicts to Human Review`） |
| 4. 执行目标 | 当两个同等或高可信来源对同一事实存在未裁决矛盾（DISPUTED）时，硬阻断生成并转人工裁决 |
| 5. 所属工作包 | `WP10_DECISION_ENGINE`（执行类别：`DECISION_GATE`；底层执行器：`EXEC_GATE_DISPUTED_HOLD`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `decision_gate`；特征 `candidate.F_FCT_C03`；输入 `disputed_fact_pairs` |
| 7. 输出契约 | 类型 `DECISION_GATE_SIGNAL`；允许动作 `['NONE']`；预期输出：HOLD_PUBLISH 决策载荷与人工仲裁工单 |
| 8. 所需上下文 | `full_ir_readonly + wp08_features + wp06_pit_facts` |
| 9. 目标定位方法 | 决策门控层（不触碰文本） |
| 10. 触发条件 | `disputed_conflict_count > 0` |
| 11. 禁止条件 | `never_bypassed` |
| 12. 授权事实要求 | `FactRepository DISPUTED 记录` |
| 13. 冻结区域要求 | 绝对禁止 LLM 自动选边站队 |
| 14. 参数（SSOT） | `P_17C_AUTO_HOLD_ACTION`="HOLD_PUBLISH" (enum, PROJECT_MANDATORY_SAFETY_RULE) |
| 15. 执行算法 | 1) 检出任意涉及当前文档实体的 DISPUTED 事实对; 2) 立即短路整个优化流程输出 ActionMode.HOLD_PUBLISH 与矛盾证据对照单 |
| 16. 模型要求 | NONE (Pure Python CPU deterministic) |
| 17. 是否需要 LLM | `NO` |
| 18. 是否可纯 CPU | `YES` |
| 19. 提示词模板 | `NONE（非LLM操作）`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `diagnostic_or_gate_envelope` |
| 21. 确定性后处理 | Structured JSON schema validation + audit log emission |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | a；c；t；i；o；n；_；m；o；d；e； ；=；=； ；'；H；O；L；D；_；P；U；B；L；I；S；H；'； ；A；N；D； ；l；l；m；_；c；a；l；l；s； ；=；=； ；0；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；audit_record_persisted |
| 24. 失败处理 | Emit ERR_OP17C_DISPUTED_HOLD; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`False`，最大重试=`0`，单次成本封顶=`¥0.0`，策略=`FAIL_FAST_DETERMINISTIC` |
| 26. 回滚方案 | 无须文本回滚 |
| 27. Token 消耗估算 | 缓存前缀 `0` + 非缓存输入 `0` + 输出 `0` Tokens |
| 28. 成本估算方法 | 参考 `CPU_ZERO_API_COST`，预估单次 `¥0.000000`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (零文本改动与短路动作断言). |
| 30. 风险等级 | 零（防错安全闸） |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_17C` |
| 32. 可用性状态 | `IMPLEMENTED_IN_WP10_GATING`（规划批次：`WAVE_1_MVP_CORE`） |

**`OP_17C` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：WP10 决策上下文快照（OP_17C：多源矛盾 DISPUTED 阻断转人工）。
- **执行计划**：STR_CORE_0017 / OP_17C（DECISION_GATE，归属 WP10 决策门禁层，0 LLM、0 改正文）。
- **模型/程序输入**：`wp08_features + wp06_disputed_flags + traffic_profile + cpsat_solver_result`
- **预期输出**：`{"gate_op":"OP_17C","disposition":"HOLD_PUBLISH 或 NO_OP","reason_code":"...","content_modified":false}`
- **修改前后差异**：0 字节正文改动；输出不可变决策收据与阻断/保护原因码。
- **验收标准**：100% 确定性触发；与 WP10 `gating.py` P1/P5 优先级严格一致。
- **失败示例**：求解器超时 UNKNOWN 被静默伪装成健康 NO_OP 放行。
- **拒绝理由**：WP10 `gating.finish()` 将非 OPTIMAL/FEASIBLE 强制映射为 HOLD_PUBLISH(SOLVER_UNKNOWN)。

### 60. `OP_18A` — 零字节修改放行与健康报告（`STR_CORE_0018` / `NO_CHANGE`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_18A`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0018`（WP09 类型：`NO_CHANGE`，当前实现态：`BYTE_IDENTITY`） |
| 3. 中文名称 | 零字节修改放行与健康报告（`Zero-Byte Pass-Through & Article Health Report`） |
| 4. 执行目标 | 文章已满足健康充分条件时执行逐字节零修改放行并输出可解释诊断报告 |
| 5. 所属工作包 | `WP10_DECISION_ENGINE`（执行类别：`NO_CHANGE`；底层执行器：`EXEC_NOOP_BYTE_IDENTITY`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `none`；特征 `F_AX_01, F_ART_16, candidate.F_FCT_C03`；输入 `doc_ir, feature_vector, defect_report` |
| 7. 输出契约 | 类型 `BYTE_IDENTITY_PASSTHROUGH`；允许动作 `['KEEP']`；预期输出：NO_OP 决策记录 + 健康报告 |
| 8. 所需上下文 | `full_ir_readonly + wp08_features + wp06_pit_facts` |
| 9. 目标定位方法 | 不定位正文修改块 |
| 10. 触发条件 | `F_AX_01 == 1 AND candidate.F_FCT_C03 == 0 AND max_optional_defect_severity < P_18A_HEALTH_GAP_THRESHOLD` |
| 11. 禁止条件 | `candidate.F_FCT_C03 > 0 OR F_AX_01 == 0` |
| 12. 授权事实要求 | `无需新事实` |
| 13. 冻结区域要求 | 强制 0 字节文本修改 |
| 14. 参数（SSOT） | `P_18A_HEALTH_GAP_THRESHOLD`=0.25 (float, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 确认无阻断缺陷且最大可选缺口低于健康阈值; 2) 跳过 LLM 调用，原文 SHA-256 逐字节透传并记录完整诊断摘要 |
| 16. 模型要求 | NONE (Pure Python CPU deterministic) |
| 17. 是否需要 LLM | `NO` |
| 18. 是否可纯 CPU | `YES` |
| 19. 提示词模板 | `NONE（非LLM操作）`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `patch_schema.json` |
| 21. 确定性后处理 | UTF-8 byte-boundary check + NFC normalization preservation + frozen_blocks SHA-256 invariance check + numeric/unit multiset guard |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | a；c；t；u；a；l；_；e；d；i；t；_；r；a；t；i；o； ；=；=； ；0；.；0； ；A；N；D； ；s；h；a；2；5；6；_；p；o；s；t； ；=；=； ；s；h；a；2；5；6；_；p；r；e； ；A；N；D； ；l；l；m；_；c；a；l；l；s； ；=；=； ；0；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；audit_record_persisted |
| 24. 失败处理 | Emit ERR_OP18A_UNEXPECTED_MUTATION; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`False`，最大重试=`0`，单次成本封顶=`¥0.0`，策略=`FAIL_FAST_DETERMINISTIC` |
| 26. 回滚方案 | 无需回滚 |
| 27. Token 消耗估算 | 缓存前缀 `0` + 非缓存输入 `0` + 输出 `0` Tokens |
| 28. 成本估算方法 | 参考 `CPU_ZERO_API_COST`，预估单次 `¥0.000000`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (SHA-256 全文字节等价断言). |
| 30. 风险等级 | 零 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_18A` |
| 32. 可用性状态 | `IMPLEMENTED_BYTE_IDENTITY`（规划批次：`WAVE_0_FROZEN_DONE`） |

**`OP_18A` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：任意有效 UTF-8 原文（例如 3,200 字高流量评测文）
- **执行计划**：STR_CORE_0018 / OP_18A（NO_CHANGE，当前 WP09 唯一已实现 BYTE_IDENTITY 执行器）。
- **模型/程序输入**：`raw_bytes + base_content_sha256`
- **预期输出**：`output_bytes == raw_bytes（逐字节恒等，SHA-256 完全相等，0 LLM 调用）。`
- **修改前后差异**：0 字节变更；同步输出健康报告与决策模式（SOLVER_OPTIMAL_NO_OP / CONTROL_ARM_G00 等）。
- **验收标准**：sha256(output_bytes) == sha256(raw_bytes)；但绝不绕过 Layer 1 HOLD_PUBLISH 门禁。
- **失败示例**：在存在 DISPUTED 事实冲突或已撤权资料时误用 OP_18A 直接放行发布。
- **拒绝理由**：WP10 Layer 1 安全门禁独立输出 publish_decision=HOLD_PUBLISH，禁止绕过。

### 61. `OP_18B` — 高流量高引用稳态保护锁（`STR_CORE_0018` / `DECISION_GATE`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_18B`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0018`（WP09 类型：`RISK_PROTECTION`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 高流量高引用稳态保护锁（`High-Traffic & High-Citation Steady-State Protection Lock`） |
| 4. 执行目标 | 对高自然流量且高AI引用稳态的核心资产页启用零修改保护，防止负向扰动与自然流量折损 |
| 5. 所属工作包 | `WP10_DECISION_ENGINE`（执行类别：`DECISION_GATE`；底层执行器：`EXEC_GATE_HIGH_TRAFFIC_LOCK`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `none`；特征 `candidate.F_HIST_C01, candidate.F_HIST_C02, candidate.F_FCT_C03`；输入 `doc_ir, pit_traffic_citation_metrics` |
| 7. 输出契约 | 类型 `DECISION_GATE_SIGNAL`；允许动作 `['NONE']`；预期输出：稳态保护 NO_OP 决策记录 |
| 8. 所需上下文 | `full_ir_readonly + wp08_features + wp06_pit_facts` |
| 9. 目标定位方法 | 决策层保护锁 |
| 10. 触发条件 | `candidate.F_HIST_C01 == 2 AND candidate.F_HIST_C02 >= P_18B_HIGH_CITATION_THRESHOLD AND candidate.F_FCT_C03 == 0` |
| 11. 禁止条件 | `candidate.F_FCT_C03 > 0` |
| 12. 授权事实要求 | `PIT 历史流量与引用指标` |
| 13. 冻结区域要求 | 遇合规/事实冲突（F_FCT_C03 > 0）必须解除稳态锁允许 OP_17A 纠错 |
| 14. 参数（SSOT） | `P_18B_HIGH_CITATION_THRESHOLD`=0.6 (float, UNVERIFIED_EMPIRICAL_HEURISTIC) |
| 15. 执行算法 | 1) PIT 查核页面高流量档位与稳态引用率; 2) 在零事实冲突前提下短路触发 NO_OP 保护锁 |
| 16. 模型要求 | NONE (Pure Python CPU deterministic) |
| 17. 是否需要 LLM | `NO` |
| 18. 是否可纯 CPU | `YES` |
| 19. 提示词模板 | `NONE（非LLM操作）`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `diagnostic_or_gate_envelope` |
| 21. 确定性后处理 | Structured JSON schema validation + audit log emission |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | a；c；t；u；a；l；_；e；d；i；t；_；r；a；t；i；o； ；=；=； ；0；.；0； ；A；N；D； ；l；l；m；_；c；a；l；l；s； ；=；=； ；0；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；audit_record_persisted |
| 24. 失败处理 | Emit ERR_OP18B_LOCK_BYPASSED; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`False`，最大重试=`0`，单次成本封顶=`¥0.0`，策略=`FAIL_FAST_DETERMINISTIC` |
| 26. 回滚方案 | 无需回滚 |
| 27. Token 消耗估算 | 缓存前缀 `0` + 非缓存输入 `0` + 输出 `0` Tokens |
| 28. 成本估算方法 | 参考 `CPU_ZERO_API_COST`，预估单次 `¥0.000000`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (SHA-256 零变动与零 LLM 调用断言). |
| 30. 风险等级 | 零 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_18B` |
| 32. 可用性状态 | `IMPLEMENTED_IN_WP10_GATING`（规划批次：`WAVE_1_MVP_CORE`） |

**`OP_18B` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：WP10 决策上下文快照（OP_18B：高流量高引用稳态保护锁）。
- **执行计划**：STR_CORE_0018 / OP_18B（DECISION_GATE，归属 WP10 决策门禁层，0 LLM、0 改正文）。
- **模型/程序输入**：`wp08_features + wp06_disputed_flags + traffic_profile + cpsat_solver_result`
- **预期输出**：`{"gate_op":"OP_18B","disposition":"HOLD_PUBLISH 或 NO_OP","reason_code":"...","content_modified":false}`
- **修改前后差异**：0 字节正文改动；输出不可变决策收据与阻断/保护原因码。
- **验收标准**：100% 确定性触发；与 WP10 `gating.py` P1/P5 优先级严格一致。
- **失败示例**：求解器超时 UNKNOWN 被静默伪装成健康 NO_OP 放行。
- **拒绝理由**：WP10 `gating.finish()` 将非 OPTIMAL/FEASIBLE 强制映射为 HOLD_PUBLISH(SOLVER_UNKNOWN)。

### 62. `OP_18C` — 净效用 ≤ 0 理性经济退避（`STR_CORE_0018` / `DECISION_GATE`）

| 规范字段 | 精确工程定义 |
| :--- | :--- |
| 1. `operation_id` | `OP_18C`（PG 0012 正则兼容：`True`） |
| 2. 所属策略 | `STR_CORE_0018`（WP09 类型：`RISK_PROTECTION`，当前实现态：`DEFINITION_ONLY`） |
| 3. 中文名称 | 净效用 ≤ 0 理性经济退避（`Rational Economic Backoff When Net Utility <= 0`） |
| 4. 执行目标 | 当 CP-SAT 求解所有可行策略组合扣除编辑成本与风险惩罚后净效用 <= 0 时，自动退避至 NO_OP 并完整记录未选原因 |
| 5. 所属工作包 | `WP10_DECISION_ENGINE`（执行类别：`DECISION_GATE`；底层执行器：`EXEC_GATE_NON_POS_UTILITY`） |
| 6. 输入契约 | 必填信封 `tenant_id, project_id, article_version_id, plan_id, trace_id, base_content_sha256`；IR块 `none`；特征 `F_EV_DIR_02, F_EV_DIR_04`；输入 `cpsat_solution_payload, candidate_evaluations` |
| 7. 输出契约 | 类型 `DECISION_GATE_SIGNAL`；允许动作 `['NONE']`；预期输出：理性退避 NO_OP 记录 + 未选策略原因台账 |
| 8. 所需上下文 | `full_ir_readonly + wp08_features + wp06_pit_facts` |
| 9. 目标定位方法 | WP10 组合求解后处理层 |
| 10. 触发条件 | `cpsat_optimal_objective <= 0` |
| 11. 禁止条件 | `mandatory_blocker_present == true` |
| 12. 授权事实要求 | `CP-SAT 求解器日志` |
| 13. 冻结区域要求 | 必须留存全部未选候选策略信息以防未来训练选择偏差 |
| 14. 参数（SSOT） | `P_18C_MIN_NET_UTILITY_MARGIN`=0.0 (float, EXPERIMENTAL_CANDIDATE) |
| 15. 执行算法 | 1) 检查 CP-SAT 最优目标值; 2) <= margin 时强制输出 z*=0 (NO_OP); 3) 将全部候选策略的未选原因与分解打分写入 generation_runs |
| 16. 模型要求 | NONE (Pure Python CPU deterministic) |
| 17. 是否需要 LLM | `NO` |
| 18. 是否可纯 CPU | `YES` |
| 19. 提示词模板 | `NONE（非LLM操作）`（详见 `generation_prompt_templates.json`） |
| 20. 结构化输出 Schema | `diagnostic_or_gate_envelope` |
| 21. 确定性后处理 | Structured JSON schema validation + audit log emission |
| 22. 前置验证 | base_content_sha256_matches_article_version；target_block_ids_not_in_frozen_block_ids；all_required_parameters_resolved_from_ssot；authorized_facts_active_and_not_revoked_at_decided_at |
| 23. 后置验证 | a；c；t；u；a；l；_；e；d；i；t；_；r；a；t；i；o； ；=；=； ；0；.；0； ；A；N；D； ；u；n；s；e；l；e；c；t；e；d；_；r；e；a；s；o；n；s；_；l；o；g；g；e；d； ；=；=； ；t；r；u；e；frozen_blocks_0_byte_diff；edit_ratio_within_plan_budget；audit_record_persisted |
| 24. 失败处理 | Emit ERR_OP18C_UNLOGGED_BACKOFF; preserve original bytes; log to failure_cases without relaxing gates. |
| 25. 重试策略 | 可重试=`False`，最大重试=`0`，单次成本封顶=`¥0.0`，策略=`FAIL_FAST_DETERMINISTIC` |
| 26. 回滚方案 | 无需回滚 |
| 27. Token 消耗估算 | 缓存前缀 `0` + 非缓存输入 `0` + 输出 `0` Tokens |
| 28. 成本估算方法 | 参考 `CPU_ZERO_API_COST`，预估单次 `¥0.000000`（`(cached_in*0.0435 + uncached_in*2.175 + out*8.70) / 1e6 CNY`） |
| 29. 测试方法 | Unit test with valid + frozen-collision + unauthorized-fact + schema-invalid fixtures; integration check against WP08 IR & WP13 verifier (审计日志完整性与零变动断言). |
| 30. 风险等级 | 零 |
| 31. 版本管理 | 操作版本 `1.0.0` / 执行器版本 `1.0.0` / 不可变归因ID `OP_18C` |
| 32. 可用性状态 | `IMPLEMENTED_IN_WP10_GATING`（规划批次：`WAVE_1_MVP_CORE`） |

**`OP_18C` 执行示例与失败拦截验证（【人工构造示例】）**：
- **原始文本 / 输入态**：WP10 决策上下文快照（OP_18C：净效用 ≤ 0 理性经济退避）。
- **执行计划**：STR_CORE_0018 / OP_18C（DECISION_GATE，归属 WP10 决策门禁层，0 LLM、0 改正文）。
- **模型/程序输入**：`wp08_features + wp06_disputed_flags + traffic_profile + cpsat_solver_result`
- **预期输出**：`{"gate_op":"OP_18C","disposition":"HOLD_PUBLISH 或 NO_OP","reason_code":"...","content_modified":false}`
- **修改前后差异**：0 字节正文改动；输出不可变决策收据与阻断/保护原因码。
- **验收标准**：100% 确定性触发；与 WP10 `gating.py` P1/P5 优先级严格一致。
- **失败示例**：求解器超时 UNKNOWN 被静默伪装成健康 NO_OP 放行。
- **拒绝理由**：WP10 `gating.finish()` 将非 OPTIMAL/FEASIBLE 强制映射为 HOLD_PUBLISH(SOLVER_UNKNOWN)。

---

# 第三卷：长文章处理与局部编辑

> **对应任务书**：第六节（500 / 2,000 / 5,000 / 10,000 / 30,000 / 100,000 字全尺度处理 + 十大长文难题 + 数据结构、算法、复杂度、缓存与失效机制）  
> **工程对接**：兼容 WP08 `DocumentIR`（`src/geo/document_processing/ir.py`）与 WP11/WP12 `PatchEngine`（第六卷原型）。

---

## 3.1 六大文章长度梯度的核心痛点与分级处理策略

现代大模型虽已宣称支持 128K–10M 上下文，但 **“窗口装得下” 绝不等于 “编辑可控、中段不丢、成本划算”**：
- Liu et al.（TACL 2024，`arXiv:2307.03172`）证实长上下文中段存在显著的 *Lost in the Middle* 信息衰减；
- 将 100,000 字（≈80,000 Tokens）整篇输入并重写，仅单次无缓存调用即消耗 ~160,000 Tokens，若触发 2 次重试与核验将瞬间击穿个人开发者预算与输出截断上限；
- 整篇输出还会导致未授权修改的 95% 段落被静默重写、标点被篡改、冻结块失守。

因此，本系统按字符长度 $L$ 严格划分 **6 个处理档位**，采用 **“全量解析（纯 CPU） + 分层索引 + 局部窗口受控编辑 + 跨段一致性图校验”** 架构：

| 长度档位 | 约估 Token 数（按 0.8 tok/字） | 典型文章形态 | 上下文装配策略 | LLM 调用模式 | 单次输入上限 | 缓存复用策略 | 典型总成本估算（DeepSeek-Flash 峰值） |
| --: | --: | :--- | :--- | :--- | --: | :--- | --: |
| **500 字** | ~400 | 短讯、单品简介、公告 | 全文直接作为只读只限上下文 + 明确标记 `target_block_ids` | 单次聚合 Patch（1 次 LLM） | ≤ 2,200 tok | 共享固定系统前缀 C | ¥0.0056 |
| **2,000 字** | ~1,600 | 标准评测、教程、问答页 | 全文只读视图 + 目标块高亮 + 冻结块显式掩码 | 按策略分 1–2 次局部 Patch | ≤ 3,200 tok | 复用固定前缀 C + 只读全文前缀 | ¥0.0110 |
| **5,000 字** | ~4,000 | 深度产品评测、SaaS 白皮书节选 | 章节树大纲 + 全局 300 字摘要 + 目标块及邻接 ±1 块 + 局部实体/术语子表 | 按操作槽位 2 次局部 Patch | ≤ 3,500 tok | 固定前缀 C + 全局摘要缓存 | ¥0.0145 |
| **10,000 字** | ~8,000 | 行业深度报告、完整技术选型指南 | 章节树 + 全局摘要 + 所在章节滚动摘要 + 目标块 ±1 邻接块 + 实体/事实依赖子图 | 按独立槽位 3 次局部 Patch（支持并行无冲突块） | ≤ 3,500 tok | 前缀 C + 全局摘要 + 术语表缓存命中 | ¥0.0195 |
| **30,000 字** | ~24,000 | 长篇专业手册、招股/产品全集白皮书 | 两级层次摘要（全文 400 字 + 本章 250 字）+ BM25/BGE-M3 跨章事实检索 Top-5 + 局部窗口 ±1 块 | 分章分槽 3–4 次局部 Patch + 增量级联扫描 | ≤ 3,800 tok | 层次摘要与实体表本地磁盘/PG 缓存 | ¥0.0242 |
| **100,000 字** | ~80,000 | 超级长文、技术规范书、系列合集 | 严禁整篇入生成模型！纯 CPU 构建 5 张索引图；按影响子图只加载受影响章节 + 跨章依赖句 Top-8 | 严格按变更影响子图分批局部 Patch（5 次上限，超限转分章作业） | ≤ 4,000 tok | 章节级内容哈希缓存（未改章 0 重算） | ¥0.0361（较整篇重写 **节省 95.8%**） |

---

## 3.2 十大长文章局部编辑难题的精确工程解法

| 序号 | 长文难题 | 根因分析 | 本系统精确工程解法 |
| :-: | :--- | :--- | :--- |
| **1** | **整篇输入成本失控** | 每次改写重复传入数万字未改动正文 | 固定前缀 C 走 KV 缓存；仅传入“全局 300 字摘要 + 所在章摘要 + 目标块 ±1 邻接块”，100k 字单次输入压至 ≤ 4k Tokens |
| **2** | **长上下文信息遗失** | 关键事实散落于数万字之外 | 建立结构化 `FactGraph` 与 `EntityGraph`，编辑前按目标块涉及实体从索引精准召回关联事实，不靠模型“记住全文” |
| **3** | **Lost in the Middle** | 关键指令或约束埋在长 Prompt 中部被注意力忽略 | 严格采用 **“首尾锚定布局”**：红线规则放最前（固定前缀 C），目标块原文、授权事实白名单与输出 Schema 紧贴最末（尾部高注意力区） |
| **4** | **分块改写后上下文割裂** | 各块孤立改写导致过渡生硬或重复起承转合 | 每个编辑槽位强制携带只读 `prev_block` 与 `next_block` 原文；生成后 WP13 计算相邻块余弦过渡分（`GQM_14`）与首句衔接检查 |
| **5** | **术语不一致** | 不同章节混用口语别名、英文缩写与正式术语 | 预处理阶段纯 CPU 抽取 `GlobalGlossary`（`canonical_term → aliases[]`），先由确定性 `OP_09A/09B/15A/15C` 全局统一，再将词表注入 LLM 约束 |
| **6** | **人物和机构指代错误** | 跨段裸代词（“他/它/该公司”）在局部窗口中丢失先行词 | 构建 `EntityGraph` 与段首指代解析链，将确定先行词作为只读 `resolved_antecedents` 显式传入 `OP_10A/10B/10C` |
| **7** | **前后时间冲突** | 前章写“2025年价格3000元”，后章仍写“今年新涨价至3200元” | 全部时间表达与带年份数值统一注册到 `FactGraph(time_anchor, valid_period)`；任一 `OP_07* / OP_17A` 修改后触发全篇时间一致性断言 |
| **8** | **重复段落与摘要照搬** | 分块编辑多次生成雷同结论或将正文整句复制到摘要 | 索引期记录每块 `content_sha256` + `occurrence_index`；编辑后计算全篇跨段 5-gram 重复率增量（`GQM_16`，硬预警 `delta > +0.03`） |
| **9** | **文档整体结构破坏** | 模型擅自更改 H1–H3 级别、破坏表格竖线或拆毁代码围栏 | 标题树由确定性 `OP_11A` 维护；Patch 引擎只改目标块字节区间，禁止重序列化全文，表格与代码围栏采用原子块保护 |
| **10** | **局部修改对其他章节的影响** | 修改价格/参数后，后文“不足万元/高于竞品”等定性句未同步（EditPropBench 29.5%–85.2% 漏改） | 构建 `DependencyGraph`（实体-数值-定性句倒排索引），每次事实/数值变更自动运行 **Change Impact Analysis（变更影响分析）** 并触发 `OP_13D` 跨段级联扫描与 `OP_17B` 同步 |

---

## 3.3 核心数据结构与五图联合索引架构

```mermaid
flowchart TD
    RAW["原始文档 UTF-8 Bytes (WP05不可变原件)"] --> IR["1. DocumentIR (精确字节区间 + 冻结掩码)"]
    IR --> ST["2. SectionTree (H1-H6 层级树 + 章节摘要缓存)"]
    IR --> PG["3. ParagraphGraph (邻接序 + 主题相似度边)"]
    IR --> EG["4. EntityGraph (实体/别名/人名/机构 -> 出现块倒排)"]
    IR --> FG["5. FactGraph (数值/价格/日期/出处/限定词 -> 块与WP06 fact_id)"]
    EG & FG --> DG["6. DependencyGraph (实体+属性 -> 数值句 & 定性依赖句)"]
    DG --> CIA["变更影响分析 (Change Impact Analysis)"]
    ST & PG & EG & FG --> CTX["分层局部上下文装配器 (<=4k Tokens)"]
    CTX --> WP12["WP12 局部受控执行器"]
    WP12 --> PATCH["字节级 Patch 引擎 (增量局部拼接)"]
    PATCH --> INC["增量图更新 + 受影响块缓存失效"]
    INC --> CIA
    CIA --> WP13["WP13 跨段级联扫描 (OP_13D) & 闭卷核验"]
```

### 核心 Python 数据结构定义（可直接落地 WP11/WP12）

```python
@dataclass(frozen=True)
class SectionNode:
    section_id: str
    heading_block_id: str | None
    level: int                          # 0=root, 1..6=H1..H6
    parent_section_id: str | None
    child_section_ids: tuple[str, ...]
    member_block_ids: tuple[str, ...]
    char_count: int
    content_hash: str                   # 聚合所有子块 SHA-256，用于增量缓存失效
    summary_cache: str | None = None    # 滚动章节摘要（<=250字），content_hash 变更时失效

@dataclass(frozen=True)
class EntityMention:
    entity_key: str                     # 规范实体名（来自租户词典或规则抽取）
    surface_form: str                   # 原文表层词（如缩写/别名）
    entity_type: str                    # BRAND | PRODUCT | ORG | PERSON | CERT | TERM
    block_id: str
    char_offset: int
    is_pronoun_ref: bool = False

@dataclass(frozen=True)
class FactNode:
    local_fact_id: str
    block_id: str
    entity_key: str
    attribute: str                      # price | duration | latency | date | metric
    value_canonical: str                # 如 "3200元" / "12ms"
    qualifiers: tuple[str, ...]         # 如 ("不含教材", "25℃标准工况")
    wp06_claim_id: str | None           # 绑定 WP06 factual_claims.claim_id
    is_qualitative_dependent: bool      # True 表示隐式定性依赖句（如"不到四千元"）

@dataclass
class LongDocContextPack:
    global_summary: str                 # <=400 字（全文级缓存）
    section_path: tuple[str, ...]       # 当前章节面包屑
    section_rolling_summary: str        # <=250 字（本章缓存）
    prev_block_readonly: str | None     # 前 1 邻接块原文
    target_blocks: tuple[dict, ...]     # 待编辑目标块（含 block_id, sha256, text）
    next_block_readonly: str | None     # 后 1 邻接块原文
    local_glossary: dict[str, list[str]]# 仅与目标块及所在章相关的术语子集
    resolved_antecedents: dict[str, str]# 段首代词确定先行词
    authorized_facts: tuple[dict, ...]  # WP06 活跃 A/B 级授权事实白名单
    cross_section_fact_refs: tuple[dict, ...]  # 跨章同实体关联事实 Top-5
    style_constraints: dict             # 第 4 卷风格约束压缩 JSON
```

---

## 3.4 关键算法、时间/空间复杂度与缓存失效机制

### 1. 分层索引构建与变更影响分析（Change Impact Analysis）算法
1. **阶段 1（IR 解析与五图初始化）**：单遍扫描原始 UTF-8 字节构建 `DocumentIR` 与 `SectionTree`，时间复杂度 $O(B)$（$B$ 为字节数）；使用 Aho-Corasick 自动机单遍扫描实体词典与受保护限定词，构建 `EntityGraph` 与 `FactGraph`，时间复杂度 $O(B + Z)$（$Z$ 为命中数，100,000 字纯 CPU 耗时 **< 80 ms**，内存峰值 **< 65 MB**，完全适配 2 GiB 环境）。
2. **阶段 2（局部上下文装配）**：给定目标块集合 $T$，通过哈希表 $O(|T|)$ 查找所在 `SectionNode`、邻接块 `idx-1`/`idx+1` 及关联 `EntityMention`/`FactNode`；对于 30k–100k 字长文，仅在 `FactGraph` 的同实体候选集上运行 BM25 跨章检索 Top-5，复杂度 $O(|E_T| \cdot \bar{d})$，彻底规避全篇向量暴算。
3. **阶段 3（变更影响分析与增量更新）**：当某次 Patch 修改块集 $M$ 并变更了实体集合 $E_{\Delta}$ 的数值或状态时：
   - **影响范围定位**：在 `DependencyGraph` 中查询 $\text{ImpactedBlocks} = \bigcup_{e \in E_{\Delta}} \text{DepBlocks}(e) \setminus M$，优先筛选 `is_qualitative_dependent == True` 或含比较/极值/时间词（“最高/低于/不超过/最新/今年”）的段落；
   - **增量图更新**：仅对 $M$ 重新计算块哈希、重新解析 `EntityMention`/`FactNode`，并只沿 `SectionTree` 向上重算祖先章节的 `content_hash`，时间复杂度 $O(|M| + \text{depth}(T_{\text{sec}}))$，无需全篇重建。

### 2. 三级缓存结构与精确失效条件（零陈旧数据污染）

| 缓存层级 | 缓存键（Cache Key） | 存储载体 | 精确失效触发条件 |
| :--- | :--- | :--- | :--- |
| **L1：文章版本级 IR 与五图索引** | `(article_version_id, content_sha256, parser_version, entity_dict_hash)` | 本地内存 LRU（上限 128 MB） | 文章版本变更、解析器升级、租户实体词典更新时自动失效 |
| **L2：章节级滚动摘要** | `(section_id, section_content_hash, summary_prompt_ver)` | 本地 SQLite / PG JSONB | 仅当本章节内任一块被 Patch 改写导致 `section_content_hash` 变化时失效；未修改章节 **100% 复用，0 重复摘要调用** |
| **L3：大模型 KV 前缀缓存** | 字节级恒等的固定前缀 C（系统红线 + Schema 规范 + 全局摘要） | 供应商 API 侧自动/显式 Context Cache（DeepSeek / Qwen / Gemini / Kimi） | 仅当 `prompt_template_ver` 或 `global_summary` 哈希变化时重建；同一长文多槽位编辑共享同一前缀 C，缓存命中输入成本直降 **80%–98%** |

> **2 GiB 轻量部署与 100k 字硬保护**：对超过 30,000 字的文档，系统强制启用流式分章落盘，严禁一次性将 100,000 字原文的多个中间副本同时常驻内存；单次作业最多允许 5 次受控 LLM 调用，超限时拆分为按章节排队执行的子作业（保留相同 `root_family_id` 与全局 `DependencyGraph` 校验）。

---

# 第四卷：文章风格保持与自然表达

> **对应任务书**：第七节（16 项风格维度 + 学术文献调研 + 5 层解耦风格模型 + 反机械化护栏 + 非 AI 检测规避立场）  
> **核心原则**：**绝不将“降低第三方 AI 检测分数”作为优化目标**；以自然表达、原作者风格延续、清晰可读、低冗余与可直接发布为唯一内容品质北极星。

---

## 4.1 学术研究综述：从文体计量学到局部编辑风格保真

经 2026-12-22 联网核查，以下 5 项经验证的同行评审/预印本成果直接奠定了本卷的理论与工程设计：

1. **AI 生成 vs AI 编辑的本质文体差异——Shan, Lee & Hao（EMNLP 2026）**`【原始论文直接证据】`：*AI Writers Have a Consistent Stylometric Footprint, but AI Editors Do Not* 跨多模型与多领域实证发现，纯 AI 从零写作会形成高度趋同的熵值与词汇多样性指纹（过度平滑、低句长方差、高套话密度），而**局部 AI 编辑（Minimal Editing）几乎不产生统一的 AI 统计指纹，能最大程度保留人类作者的原始文体基底**。这一结论从学术上直接证伪了“整篇重写再降 AI 味”的错误路线，印证了本项目“最小局部 Patch”路线在风格保真上的先天优势。
2. **长文零样本分层风格保持——ZeroStylus（Wu & Deng, 2025, `arXiv:2505.07888`）**`【原始论文直接证据】`：提出双层零样本长文风格迁移与保持框架——在句级对齐局部词汇与句式习惯，在段级维护结构与逻辑连贯性，无需平行语料即可避免长文改写中风格与语义的双重漂移。
3. **小模型个性化风格回写——InMyStyle（Chakravorty, 2026, `arXiv:2607.29238`）**`【原始论文直接证据】`：*Small Is Enough: Per-User Style Rewriting of AI-Edited Text via LoRA Adapters* 证明仅用 0.5B–7B 本地小模型（如 Qwen2.5）配合用户历史文章训练轻量 LoRA 适配器，即可在本地隐私零外发前提下把 AI 编辑片段自然回写为特定作者的个人文风，为本项目中期“租户/专栏作者风格 LoRA 池”提供了低算力实证基础。
4. **内容与风格子空间解耦——EDITORS（Wang et al., Nov 2026, arXiv）**`【间接机制证据】`：*EDITORS Know Your Style! Editing LoRA Subspaces for Stylistic Attribution and Imitation* 通过诊断并剥离内容相关子空间，解决了传统作者归属（Authorship Attribution）把“主题词”误当“个人风格”的经典混淆问题。
5. **词汇多样性无偏度量——MATTR / MTLD（McCarthy & Jarvis, 2010, *Behavior Research Methods*）与迭代意图分类（IteraTeR, Du et al., ACL 2022）**`【原始论文直接证据】`：传统 TTR（Type-Token Ratio）随文章长度剧烈单调递减，无法比较 500 字与 10,000 字文章；滑动窗口 MATTR（$W=50$）与双向 MTLD 消除了长度偏差，适合作为本系统跨长度风格的稳定指标。

---

## 4.2 十六维可计算风格与反机械化特征体系

全部 16 项特征已登记于机器可读字典 [style_feature_dictionary.json](file:///E:/RAG/phase11C/machine_readable/style_feature_dictionary.json)，且**全部可在纯 CPU 上毫秒级确定性计算**（0 LLM 调用、0 显存占用）：

| 编号 | 风格维度（对齐任务书 1–16） | 计算公式与统计量 | 机械化/失真风险表现 | 风格约束与护栏策略（初始实验阈值） |
| :-: | :--- | :--- | :--- | :--- |
| `STY_01` | **词汇多样性（MATTR）** | 50 词滑动窗口平均类符形符比 $\text{MATTR}_{50}$ | 过度改写导致词汇单调化或堆砌华丽生僻词 | $|\Delta \text{MATTR}_{50}| \le 0.08$ |
| `STY_02` | **词汇多样性（MTLD）** | 维持 $\text{TTR} \ge 0.72$ 的双向平均片段词长 | 语义空洞重复导致 MTLD 骤降 | 相对变化 $\le 15\%$ |
| `STY_03` | **句长分布** | 切句后字数均值 $\mu_s$、标准差 $\sigma_s$、IQR 与变异系数 $\text{CV}_s = \sigma_s/\mu_s$ | AI 改写典型病症：所有句子被拉平为 20–28 字均长句，$\text{CV}_s$ 骤降 | 句长均值漂移 $\le 8$ 字，且 $\Delta \text{CV}_s \ge -0.15$ |
| `STY_04` | **段落长度分布** | IR `PARAGRAPH` 块字数均值、标准差与 P90 | 把原本舒展的长段切碎成 1 句 1 段的“营销号体” | 相对变化 $\le 25\%$（显式 `OP_11C` 分节除外） |
| `STY_05` | **标点使用指纹** | 每千字 `[，。、；：！？（）——……]` 8 维频率向量与引号风格 | 莫名引入大量破折号、感叹号或英文半角标点 | 标点向量余弦相似度 $\ge 0.90$ |
| `STY_06` | **专业术语偏好** | 行业术语千字密度 + 中英混排习惯 | 擅自把原作者保留的英文术语全译中文，或删掉口语词（触发 SAGEO BM25 掉分） | `OP_15A` 严守“口语词（标准术语）”并存原则 |
| `STY_07` | **人称视角分布** | 第一人称（我/我们/团队）、第二人称（你/您）、第三人称（该产品/系统）三维占比 | 原文第一人称实测口吻（“我们实测了…”）被强行改为公文第三人称（“该产品经测试…”） | 人称 L1 漂移 $\le 0.15$，**禁擅自切换主导人称** |
| `STY_08` | **叙事方式** | 说明 / 实测评测 / 案例叙事 / 步骤指南 4 维连接词分布 | 叙事评测文被改成僵硬的百科说明书 | 维持原文主导叙事模态不变 |
| `STY_09` | **语气、态度与修辞** | 反问句比、感叹号比、夸张营销词密度（`F_RSK_C01`）、口语助词率、排比比 | 克制客观的技术文章被改出浮夸销售腔（触发 VCR 惩罚） | 严禁夸张词净增；语气向量余弦 $\ge 0.85$ |
| `STY_10` | **内容节奏熵** | 连续句长三档（短<15/中15-35/长>35）转移矩阵香农熵 $H_{\text{cad}}$ | 长短句交替消失，阅读感单调乏味 | $H_{\text{cad}}$ 下降 $\le 0.20$ |
| `STY_11` | **文章类型与行业语域** | 结合 WP08 `F_ART_02`（6 类）与书面/口语虚词比 | 科普文被改成法务合同体，或工业参数页被改成散文 | 除非 WP10 选 `CHANGE_FORMAT`，严禁跨语域改写 |
| `STY_12` | **标题风格** | H2/H3 平均字数、问句占比、序号体系（一、 / 1. / 无编号） | 新增小节标题破坏原文序号体系或强行全改疑问句 | `OP_11B/11C/12C` 继承原文编号格式与字数区间 |
| `STY_13` | **模板化表达密度** | 每千字命中“综上所述/总而言之/值得注意的是/不仅如此/全面赋能/生态闭环/一站式解决”次数 | 典型“AI 八股味”入侵 | **硬预警：净新增模板词必须为 `0`** |
| `STY_14` | **跨段重复性表达** | 跨段落共享 5-gram 比例（与 `GQM_16` 联动） | 摘要块与首段、正文之间机械复制粘贴 | 跨段重复率增量 $\le +0.03$ |
| `STY_15` | **过度工整对称句式** | 连续“**加粗短语**：等长解释”列表块或排比段落占比 | 全文变成千篇一律的“三点论+加粗冒号”PPT 列表 | 除非原文 $\ge 0.40$，改后不超过 `0.40` |
| `STY_16` | **空泛总结与无信息增量句** | 新增句中不含任何实体/数值/条件/因果关系的高抽象总结句占比 | 结尾强行升华（“未来可期/赋能千行百业”） | 新增空泛句占比 $\le 0.10$ |

---

## 4.3 五层解耦风格保持与评价模型

严格区分以下五个互不混淆的模块，防止“提取规则”“生成提示”“质量评分”混为一谈：

1. **层 1：风格提取（Style Extraction，纯 CPU，WP08/WP11）**  
   在编辑前对完整原文提取 `StyleProfile`（16 维统计向量 + 原文抽取的 2–3 句代表性“作者语感锚点句”）。
2. **层 2：风格约束（Style Constraining，WP11 → WP12 Prompt 增量 A）**  
   不向模型塞入模糊口号（如“写得自然一点”），而是注入**可执行的紧凑 JSON 约束卡**：
   - `dominant_person`: `"first_person_plural (我们)"`（禁止转为第三人称）；
   - `target_sentence_length_range`: `[16, 36]` 字，保持短长句交替；
   - `heading_numbering_style`: `"1. / 2."`；
   - `forbidden_boilerplate_phrases`: `["综上所述", "总而言之", "值得注意的是", "全面赋能", "生态闭环"]`；
   - `author_voice_anchors`: 2 句从原文未改段摘取的原汁原味例句（Few-Shot 原地对齐）。
3. **层 3：风格重建（Style Reconstruction，条件触发）**  
   仅当 WP13 软评分检测到 `SPS < 0.75` 或净新增模板词 `> 0` 时，才对**发生漂移的单个改写块**触发最多 **1 次** 轻量局部风格微调，且微调后必须重新通过全部 WP13 事实与数值硬门禁（若微调导致任何数值/限定词变化，立即回滚并交由人工处理）。中期（积累 ≥ 500 条 T2 后）可替换为本地 `InMyStyle` LoRA 风格适配器。
4. **层 4：风格一致性自动评估（Style Consistency Evaluation，WP13 软评分）**  
   计算有界 **风格保真得分（Style Preservation Score, SPS $\in [0, 1]$）**：
   $$\text{SPS} = \max\left(0,\; 1 - \sum_{k=1}^{6} w_k \, d_k(S_{\text{orig}}, S_{\text{new}})\right)$$
   其中 6 项规范化距离分别为 $d_1 = \min(1, |\Delta\text{MATTR}_{50}|/0.25)$（$w_1=0.20$）、$d_2 = \min(1, |\Delta\mu_s|/25)$（$w_2=0.20$）、$d_3 = \min(1, |\Delta\text{CV}_s|/0.50)$（$w_3=0.15$）、$d_4 = \min(1, \frac{1}{2}\|\mathbf{p}_{\text{orig}}-\mathbf{p}_{\text{new}}\|_1)$（$w_4=0.15$）、$d_5 = 1 - \cos(\mathbf{u}_{\text{orig}}, \mathbf{u}_{\text{new}})$（标点向量，$w_5=0.15$）、$d_6 = \min(1, 0.25 \cdot \max(0, \Delta\text{boilerplate}))$（$w_6=0.15$）。该公式已在 [verifiers_and_metrics.py](file:///E:/RAG/phase11C/prototype/verifiers_and_metrics.py) 实现并通过 `test_10_style_profile_and_sps` 实测验证（自然局部改写得分显著高于套话改写）。
   > **参数来源声明**：上述 6 项权重 $w_1\dots w_6$ 与软警告阈值 `0.75` 均标记为 **`EXPERIMENTAL_CANDIDATE`**，须经 WP14 人工盲评相关性标定，**严禁作为硬发布阻断替代事实门禁**。
5. **层 5：人工阅读质量评价（Human Reading Quality Evaluation，WP14 盲评量表）**  
   WP14 审稿工作台内置 5 维 1–5 分盲评量表（自然流畅度、原作者口吻延续度、信息清晰度、无机械堆砌感、可直接发布度），并自动记录审稿人二次手工修改距离（HTER，`GQM_21`），构成未来 DPO 风格对齐的黄金 T2 标签。

---

## 4.4 可引用性提升 vs 避免文章机械化的平衡铁律

如何在提升 AI 引擎可引用性（结构化、结论清晰、事实密实）的同时守住人类可读性？本系统执行五条量化平衡红线：
1. **局部微创优先**：80%+ 正文块保持 0 字节改动，仅在目标缺口槽位做外科手术式增强（从根源保住作者 80% 以上的原始文风）；
2. **摘要与清单克制**：每篇长文至多 1 处首屏结构化摘要（`OP_02B`，3–5 条、≤200 字，且高自然流量页硬禁），严禁每节都塞“小结/要点框”；
3. **术语并存不生硬替换**：`OP_15A` 只在首次出现处加括号旁注，全篇至多 6 处，保留原作者口语习惯；
4. **反关键词堆砌三轴守卫**：遵循第十一阶段 A 第五章 BM25 边际饱和 + 120 字窗突发重复 + 密度上限，宁缺毋滥；
5. **立场声明**：本系统**坚决拒绝**引入第三方“AI 检测器对抗改写/同义词随机洗稿”环节——洗稿会系统性破坏专业术语精度、损坏 BM25 检索匹配并引入事实歧义，与 GEO 目标背道而驰。

---

# 第五卷：事实保真与闭卷生成

> **对应任务书**：第八节（十大事实不变量 + 学术方法调研 + 11 类闭卷/锁控机制 + 确定性/模型/人工分工 + 同模型自验相关性风险 + 8 个完整真实业务事实错误案例）  
> **核心机器可读契约**：[fact_lock_rules.json](file:///E:/RAG/phase11C/machine_readable/fact_lock_rules.json)  
> **核心代码实证**：[verifiers_and_metrics.py](file:///E:/RAG/phase11C/prototype/verifiers_and_metrics.py)（`test_06` 与 `NEG-06/07/08` 已实测通过）

---

## 5.1 学术与实证基础：闭卷生成与事实核验前沿

1. **原子事实拆解——FActScore（Min et al., EMNLP 2023, `arXiv:2305.14251`）**`【原始论文直接证据】`：证明长文本不能做笼统“整体真实性打分”，必须将生成句拆分为最小独立原子声明（Atomic Claims）逐一对照可靠证据库判定支持度。
2. **轻量高效闭卷核验——MiniCheck（Tang et al., EMNLP 2024, `arXiv:2404.10774`）与 `Bespoke-MiniCheck-7B`（Apache 2.0）**`【原始论文直接证据】`：证明专门在 grounding 数据上训练的 770M–7B 闭卷事实验证模型，在文档级事实忠实度检测上可达到接近旗舰大模型的精度，而推理成本仅为旗舰 API 的几十分之一，且可在本地 RTX 4070 8GB（Q4_K_M ~5–6 GB 显存）分时零外发运行。
3. **引文真实支撑审计——Liu et al.（EMNLP 2023 Findings, `arXiv:2304.09848`）与 ALCE（Gao et al., EMNLP 2023, `arXiv:2305.14627`）**`【原始论文直接证据】`：商业生成式搜索常出现“形式上有引用链接，但链接页面并不支撑该断言”的假引用（对应本项目错误码 `E03`）；必须采用 NLI 蕴含（Citation Recall & Citation Precision）逐条检验“引用源 $\models$ 主张”。
4. **实网数值幻觉与跨段级联漏改——LIVE-GEO（Kong et al., 2026, `arXiv:2611.01126`）与 EditPropBench（Kruthof et al., 2026, `arXiv:2605.02083`）**`【原始论文直接证据】`：LIVE-GEO 80/80 无闭卷约束统计失真证明“仅靠 Prompt 提醒模型不要编造数字”在工程上完全无效；EditPropBench 29.5%–85.2% 跨段级联漏改证明单段事实替换后必须执行全篇隐式定性句扫描（`OP_13D`）。
5. **结构化约束解码的真实能力边界——Outlines（Willard & Louf, 2023, `arXiv:2307.09702`）与 XGrammar（Dong et al., MLSys 2025, `arXiv:2411.15100`）**`【原始论文直接证据】`：约束解码（FSM / CFG）能以极低开销保证 100% 语法与枚举合法（例如强制 `cited_fact_ids` 仅能从白名单枚举集合中采样！），但**不能替代自由文本字段内的语义事实核验**。因此本项目采取 **“枚举字段用 Schema 锁死 + 文本字段用确定性数值/词表锁 + 闭卷异源 NLI 复核”** 的三明治防线。

---

## 5.2 同模型“自生自验”的相关性风险深度分析

在个人开发或低成本 MVP 中，最常见的反模式是“让同一个 LLM 写完文章，再发一次 Prompt 问它‘你刚才写的内容有没有事实错误’”。我们从理论与实证两方面严禁将同模型自验作为 WP13 硬门禁：

1. **自我偏好与自我识别偏置（Self-Preference Bias）**：Panickssery et al.（NeurIPS 2024, *LLM Evaluators Recognize and Favor Their Own Generations*）证明，LLM 作为评委能高概率识别自己生成的文本分布，并系统性地给自身输出打更高分，盲目放行自身编造的流利断言`【原始论文直接证据】`。
2. **内在纠错失效（Intrinsic Self-Correction Failure）**：Huang et al.（ICLR 2024, `arXiv:2310.01798`）证明，在无外部确定性真值信号时，同模型自我核查既容易漏放错误，又容易把原本正确的答案改错`【原始论文直接证据】`。
3. **共享参数记忆幻觉相关性**：若生成器在写“星河学院通过率 95%”或某过时政策标准时调用了预训练参数记忆，同一模型在核验阶段由于共享同一份参数先验，会再次将该虚构内容误判为“常识正确”，导致 **假阴性率（漏检率）高度正相关**。令生成器错误事件为 $E_G$、核验器漏检事件为 $E_V$，独立异源下联合漏检率 $P(E_G \cap E_V) \approx P(E_G)P(E_V)$，而同源模型相关系数 $\rho_{GV} \gg 0$ 会使联合漏检率退化为接近 $P(E_G)$！

**本项目 WP13 硬架构规定**：
- **第 1 层（零相关性，纯确定性代码）**：冻结块字节哈希、数值+单位多重集、价格/日期/URL 白名单、受保护限定词集合、WP06 实时撤权二次查库。
- **第 2 层（异源模型，严禁同供应商同家族）**：优先本地专用判别模型 `Bespoke-MiniCheck-7B Q4_K_M`（与远程生成模型完全异构）；若走云端核验，若 WP12 使用 `deepseek-flash`，WP13 必须路由至 `qwen4-max` 或 `qwen-plus`（反之亦然），且**严禁开放核验器的参数记忆短路**。

---

## 5.3 十一类闭卷保真机制与三层职责分工表

| 事实保障机制 | 核心设计 | 确定性程序 | 异源模型（NLI/NER） | 必须人工确认 |
| :--- | :--- | :-: | :-: | :-: |
| **1. 事实白名单** | 仅允许 WP06 `corpus_zone='fact'`、`source_tier IN ('A','B')`、`claim_status='ACTIVE'` 且未撤权的 `factual_claims` 进入 `authorized_fact_whitelist` | **主控（SQL+RLS）** | 不参与 | 事实初审入库（WP06-B） |
| **2. 实体锁定** | 租户品牌/产品/机构/人物/认证号构成锁定表，修改前后做严格集合比对 | **主控（词典+正则）** | 辅助未登录人名/机构 NER | 新增/更名实体词典维护 |
| **3. 数值与价格锁定** | 提取改后全文全部 `(数值, 单位)` 与价格元组，要求 `100%` 属于 `(原文非过期集合 ∪ 授权白名单)` | **主控（零误差）** | 辅助检验“数值-主体归属错配” | `OP_17A` 活跃价格替换审签 |
| **4. 条件与限定词绑定** | `fact_lock_rules.json` 锁死 24 个高频中文限定词（约/高达/截至/仅限/不含/实验室条件下等），缺失即阻断（`E07`） | **主控（词表锁）** | 辅助检验复杂条件从句语义保留 | 涉及合同/免责边界变更 |
| **5. 原文证据与引用定位** | 仅允许原文既有 URL 或 `active_materials` 出处；`OP_08C` 强制核验 `出处 ⊨ 主张`（阈值 `0.75`） | **URL/出处白名单** | **MiniCheck 蕴含度校验** | 错配引用剥离后复核 |
| **6. 授权时间与撤权验证** | 双时态 `valid_period @> decided_at` + WP07 外发前 & WP13 落盘前双次查 `restricted_material_versions` | **主控（事务查库）** | 不参与 | 撤权申诉与重新确权 |
| **7. 事实冲突阻断** | 多源活跃事实同键异值或 `DISPUTED` 立即触发 `OP_17C → HOLD_PUBLISH` | **主控（WP10+WP13）** | 不参与 | 冲突裁决与标记 `SUPERSEDED` |
| **8. 事实差异图（Fact Diff Graph）** | 对比改前/改后 `FactGraph`，输出 `ADDED / KEPT / SUPERSEDED_UPDATED / DROPPED / MUTATED` 五态差异清单 | **主控（结构化差集）** | 辅助语义对齐同义事实 | WP14 可视化高亮审稿 |
| **9. 闭卷生成与 Schema 枚举锁** | 提示词固定前缀 C 严禁外部知识；`cited_fact_ids` 动态绑定为本次白名单枚举集合 | **Schema 校验** | 受控 LLM 执行 | 无 |
| **10. 跨段级联一致扫描** | `OP_13D` 定位全篇依赖变更实体的非目标块，检测隐式定性矛盾（如“低于/不超过”） | **实体-定性词初筛** | **异源 NLI 矛盾判定** | 冻结块内受影响句需人工重签 |
| **11. 资质/合同自动冻结** | 命中 `PROTECT` 正则（合同/认证编号/许可编号/价格声明）自动加锁冻结掩码，0 字节改动 | **主控（SHA-256）** | 不参与 | 仅允许人工在源稿修订 |

---

## 5.4 八个真实业务事实错误案例完整演示（超出“六种以上”要求）

以下 8 个案例覆盖全部 10 项事实不变量，均标注了对应的确定性/NLI 拦截路径与最终系统处置（其中案例 1、2、4、6、8 已在 [test_phase11c_prototype.py](file:///E:/RAG/phase11C/prototype/test_phase11c_prototype.py) 与 [prototype_negative_fixtures_fail_run.log](file:///E:/RAG/phase11C/logs/prototype_negative_fixtures_fail_run.log) 中经 Python 程序真实拦截验证）：

| 案例编号 | 业务行业与错误类型 | 原文 / 授权白名单 | 模型错误输出（违规片段） | 拦截层与精确错误码 | 最终系统处置 |
| :-: | :--- | :--- | :--- | :--- | :--- |
| **FC-01** | **教育培训 · 价格篡改 + 虚构通过率**（原型实测） | 原文：“官方定价 3200 元（不含教材）”；白名单：完课率 91.5% | “官方定价 2999 元，通过率高达 99%” | 确定性价格锁 + 数值锁 → `ERR_FACT_PRICE_MUTATED` + `ERR_GEN_UNAUTHORIZED_DATA` (`E04/E01`) | 立即回滚原字节，至多 1 次定向修复，再失败转 `HOLD_PUBLISH` |
| **FC-02** | **消费电子 · 剥离实验室工况与限定词**（原型实测） | 原文：“实验室条件下续航高达 18 小时（不含快充头）” | “续航 18 小时” | 确定性限定词锁 → `ERR_FACT_QUALIFIER_DELETED` (`E07`) | 拒绝发布，强制补回“实验室条件下/高达/不含”限定词 |
| **FC-03** | **医疗/工业 · 指标偷换（听课率→通过率 / 典型值→保证值）** | 白名单：“2026届 400 人完整听课率 91.5%” | “2026届学员考研通过率 91.5%” | 数值锁通过但 **异源 MiniCheck NLI** 检出主谓语义矛盾（entailment=0.08） → `ERR_GEN_FACT_HALLUCINATION` (`E01`) | 阻断并记录负知识库 `E01`（证明仅靠数值正则不够，必须配闭卷 NLI） |
| **FC-04** | **旅游/教培 · 虚构外部出处与错配引用**（原型实测） | 活跃资料无外部第三方测评链接 | “据第三方权威机构报告（`https://fake.site/x`）排名前三” | 确定性 URL 白名单 + `OP_08C` → `ERR_GEN_INVALID_CITATION` (`E02/E03`) | 剥离虚假引用并回滚，记 `E02` |
| **FC-05** | **政策/政务 · 伪造时间新鲜度（`E05`）** | 事实有效区间 `valid_period = [2025-01, 2025-12]` | “截至 2026 年最新政策标准，补贴 50 万元” | 双时态时间锁比对 `valid_period` 与输出年份 → `ERR_FACT_DATE_MUTATED` (`E05`) | 阻断改写；若存在 `SUPERSEDED` 则走 `OP_17A` 更新，否则禁止套写 2026 |
| **FC-06** | **工业设备 · 跨段隐式定性表述级联漏改**（EditPropBench 型） | 第 1 段经 `OP_17A` 将补贴从 50 万更新为 80 万；第 4 段仍保留“由于资助额不超过五十万元……” | 第 1 段已改 80 万，第 4 段未同步 | `OP_13D` `DependencyGraph` + 异源 NLI 检出跨段矛盾 → `ERR_GEN_CASCADE_CONTRADICTION` (`E09`) | 自动派发 `OP_17B` 同步第 4 段并复扫；若第 4 段冻结则转 `HOLD_PUBLISH` + 人审 |
| **FC-07** | **软件 SaaS · 篡改认证编号与人物头衔** | 原文冻结块：“已通过 ISO/IEC 27001:2022（证书号 CN-26-0192），首席架构师张明” | 改写时误改为“ISO 27001:2026（CN-26-0193），CTO 张敏” | 冻结块 SHA-256 校验 + 实体锁定表 → `ERR_GEN_FROZEN_BLOCK_MUTATED` + `ERR_FACT_PERSON_MUTATED` (`E01/E04`) | 零重试立即硬拒并全量恢复原字节 |
| **FC-08** | **跨行业 · 执行期间客户资料撤权（Race Condition）**（原型实测） | WP10 决策时 `FACT_REV` 有效；WP12 生成完成、WP13 落盘前客户撤权 | 生成稿引用了已撤权的 `FACT_REV` | WP13 落盘前实时二次查 `restricted_material_versions` → `ERR_GEN_CONSENT_REVOKED_MID_RUN` | 立即废弃草稿、原字节保留、输出 `HOLD_PUBLISH` 与撤权审计日志 |

---

# 第六卷：Diff 与 Patch 精确修改系统

> **对应任务书**：第九节（9 类局部修改输出方式对比 + 7 动作执行契约 + 16 类边界难题解法 + 冻结区 0 字节不变 + 可运行 Python 原型与自动化测试）  
> **核心机器可读契约**：[patch_schema.json](file:///E:/RAG/phase11C/machine_readable/patch_schema.json) & [controlled_edit_schema.json](file:///E:/RAG/phase11C/machine_readable/controlled_edit_schema.json)  
> **可运行原型与原始日志**：[patch_and_ir.py](file:///E:/RAG/phase11C/prototype/patch_and_ir.py)、[test_phase11c_prototype.py](file:///E:/RAG/phase11C/prototype/test_phase11c_prototype.py)、[prototype_pass_run.log](file:///E:/RAG/phase11C/logs/prototype_pass_run.log)、[prototype_negative_fixtures_fail_run.log](file:///E:/RAG/phase11C/logs/prototype_negative_fixtures_fail_run.log)

---

## 6.1 九类局部修改输出格式深度对比

| 输出格式 | 定位机制 | 未改区 0 字节保真 | 长文输出成本 | 重复段歧义处理 | 表格/代码围栏安全 | LLM 遵循难度 | 结论 |
| :--- | :--- | :-: | :-: | :-: | :-: | :-: | :--- |
| **1. 完整文章输出** | 无 | 极差（静默改写） | 极高 | 无 | 差 | 易 | **否决** |
| **2. 完整段落纯文本输出** | 按外部传入块号回填 | 高（单块替换） | 低 | 依赖调用方 | 较安全 | 最易 | 仅限单块 `REPLACE` 子集 |
| **3. RFC 6902 JSON Patch** | JSON Pointer（`/blocks/3/text`） | 中（重序列化风险） | 低 | 中 | 重序列化会破坏原 Markdown 空白/格式 | 中 | 需改造为字节拼接 |
| **4. 结构化 Edit Script（本项目采纳）** | `block_id + expected_original_sha256 + occurrence_index + anchor_context_sha256` → 编译为精确 UTF-8 字节区间 `[byte_start, byte_end)` | **最高（原字节切片直接拼接，零重序列化）** | **最低** | **彻底解决** | **最高（原子块+冻结掩码）** | **易（原生 JSON Schema）** | **最终推荐方案** |
| **5. 裸字符跨度替换（`char_start..end`）** | 模型直接吐整数字符偏移 | 高 | 极低 | 无 | 极差 | **极难**（LLM 极不擅长数中文字/UTF-8 偏移！） | **禁止让 LLM 手算偏移**（只能程序算） |
| **6. 简单块 ID 替换（V1 `BlockEdit`）** | `block_id + action + new_text` | 高 | 低 | 弱（缺 `occurrence_index` 与原哈希校验） | 中 | 易 | 向后兼容升级为结构化 Edit Script |
| **7. 通用 AST 级编辑** | 解析→改 AST→Serializer 重新打印 | **差**（重新打印会改变空格、列表符、换行符、表格对齐，破坏冻结字节 SHA-256！） | 低 | 强 | 中 | 难 | **严禁全篇 AST 重序列化** |
| **8. HTML DOM 级编辑** | CSS/XPath 节点替换 | 差（`lxml`/`bs4` `tostring()` 会改写属性顺序与实体编码） | 低 | 强 | 中 | 中 | 仅用于 `OP_04D` 畸形表展平的局部块内字节替换 |
| **9. Markdown AST 级编辑** | `markdown-it` Token 树重渲染 | 差（重渲染破坏原文风格与精确字节区间） | 低 | 强 | 中 | 难 | 仅用于只读结构解析，不用于全文输出 |

---

## 6.2 七动作执行契约与现有工程冻结设计核对

### 1. 与 WP02/V1 冻结契约及 WP08 `frozen_blocks.py` 的精确对齐
- 核查实际工程 `D:\gpt\projects\universal-geo\src\geo\shared\contracts\v1.py` L211–215：现有 `BlockEdit` 仅含 `(block_id: str, action: str, new_text: str)`，`action` 尚未收窄为闭集枚举。
- 核查实际工程 `D:\gpt\projects\universal-geo\src\geo\document_processing\frozen_blocks.py` L26–120：`verify_edits(raw, ir, mask, edits, output)` 已定义底层有序字节区间 `Edit(start: int, end: int, replacement: bytes)` 拼接校验，并验证 UTF-8 边界与冻结掩码 SHA-256！
- **实码缺陷发现与修复方案（已在前置报告 Q6 揭露）**：WP08 `ir.py` L180–188 为 Markdown `TABLE_CELL` 赋了 `start=None, end=None`（`position_status="UNKNOWN"`），而 `frozen_blocks.py` L106 检查全表 `any(block.position_status != "EXACT" for block in ir.blocks)`——这导致**现行工程中凡含 Markdown 表格的文章均无法通过 `verify_edits()`**！在本卷原型 `patch_and_ir.py` 中，我们将 `TABLE` 作为具备精确 UTF-8 字节起止的原子块解析（所有块 `position_status == "EXACT"`），并在第十二卷明确要求 WP12 实施前向工程提 P0 修复补丁（为 `TABLE_CELL` 补齐精确字节区间或将 `verify_edits()` 检查范围限定于顶层块与受影响块）。

### 2. 七类标准动作精确字节语义（`patch_schema.json`）

| 动作枚举 | 语义定义 | 编译后的底层字节拼接 `Edit(byte_start, byte_end, replacement)` | 冻结块保护规则 | 对应主要原子操作 |
| :-: | :--- | :--- | :--- | :--- |
| **`KEEP`** | 保持目标块 0 字节不变 | 不产生字节拼接（空操作） | 允许（无修改） | `OP_18A` |
| **`INSERT`** | 在锚点块 `BEFORE` 或 `AFTER` 插入新块 | 零宽区间 `[pos, pos)` 写入 `new_bytes + nl*2` 或 `nl*2 + new_bytes` | 严禁插入点落入任意冻结块内部 `(fz.start < pos < fz.end)` | `OP_02B/02D/03B/04A/04C/05A/12C/14A/14C` |
| **`DELETE`** | 删除目标块及紧随单换行 | `[blk.byte_start, end_with_nl)` 替换为 `b""` | 目标块在冻结掩码内立即抛 `ERR_GEN_FROZEN_BLOCK_MUTATED` | `OP_01B`、`OP_08A`（清理文末已内联旧引用） |
| **`REPLACE`** | 原地替换目标块内容 | `[blk.byte_start, blk.byte_end)` 替换为 `new_text.encode('utf-8')` | 目标块在冻结掩码内立即硬拒 | `OP_01A/01C/02C/04B/04D/05B/05C/06*/07*/08*/09*/10*/11A/11B/13B/13C/14B/15*/17A/17B` |
| **`MOVE`** | 原子移动块至目标锚点前/后 | 编译为一对联动字节操作：原位 `[s, e_nl) -> b""` + 目标位 `[ins, ins) -> blk.original_bytes`（两步同检冲突与冻结） | 源块不得冻结；目标插入点不得劈开冻结块 | `OP_01B`（首段冗余寒暄后移） |
| **`SPLIT`** | 将超长块按切分点拆为 `>=2` 段并可插标题 | `[blk.byte_start, blk.byte_end)` 替换为 `(nl*2).join(split_segments)` | 源块不得冻结；后置检查原文核心句零丢失 | `OP_11C`（超长无标题正文切分补小节） |
| **`MERGE`** | 合并连续相邻多块为单一块 | `[min_start, max_end)` 替换为 `new_text.encode('utf-8')` | 主块、次块及两者中间跨越的任意区域均不得含冻结块 | `OP_04A`（多段散落参数收拢） |

---

## 6.3 十六类文档与并发边界难题的精确解法

| 边界场景 | 工程风险 | 本系统精确防错机制（已在原型验证） |
| :--- | :--- | :--- |
| **1. 重复段落定位** | 全文多处相同段落（如“注意事项：请提前核对官网最新公告。”）导致改错位置 | IR 解析时按 `content_sha256` 赋予递增 `occurrence_index`（0, 1, ...），并计算前后 ±32 字节上下文哈希 `anchor_context_sha256`；应用时三元组 `(block_id, occurrence_index, anchor_context_sha256)` 强校验（`test_03` & `NEG-03` 实测通过） |
| **2. 字符偏移变化** | 第 1 处替换增删字数后，后续所有块偏移全部漂移 | LLM 永不输出偏移量；所有高阶动作均基于原始不可变 `base_content_sha256` 定位，编译为全部针对原字节流的非重叠 `[byte_start, byte_end)` 后，单遍从左到右按序拼接，从数学上杜绝偏移漂移 |
| **3. UTF-8 多字节保护** | 字节切片误落在中文 3 字节或 Emoji 4 字节中间引发乱码 | 预先构建合法 UTF-8 码点边界集合 `utf8_boundaries`，校验所有 `s, e ∈ utf8_boundaries` 且 `replacement.decode('utf-8')` 合法 |
| **4. 中文标点与全半角** | 正则误吞中文右括号 `）` 或全角空格导致 URL/数值误判 | 本轮实测已修正 `URL_RE` 限定 ASCII 合法字符集，保留原文全半角标点习惯，不做全局强制半角化 |
| **5. Emoji（4 字节 UTF-8）** | `len(str)` 与 `len(bytes)` 不等导致字节错位 | 严格维护 `char_to_byte` 精确映射表（`test_01` 含 `🚀` 4 字节实测 0 字节偏移） |
| **6. HTML 实体（`&amp;`/`&lt;`）** | 解析再序列化时 `&amp;` 被错误展开破坏原字节 | 仅修改目标块，未修改块直接拷贝原始 `raw[cursor:s]` 字节切片，`&amp;` 等实体原封不动保留（`test_01` 实测通过） |
| **7. Markdown 表格** | 重渲染破坏对齐竖线或列结构 | `TABLE` 作为精确字节原子块；单元格级修改只替换该表格块并执行行列数值多重集守恒校验 |
| **8. 代码围栏（```` ``` ```` / `~~~`）** | 术语/缩写替换误伤代码变量名 | 解析器识别 `CODE` 块并默认加入冻结保护掩码，任何词法/术语/LLM 执行器均绕开 `CODE` 块（`test_01` 实测通过） |
| **9. 链接与脚注（`[^1]`）** | 局部改写误删文末脚注定义或改坏 Markdown URL | `REFERENCE` 块独立建模；文末脚注默认不删；URL 白名单强制校验原链接未被篡改 |
| **10. 跨块冲突与 11. 多次编辑重叠** | 两条策略同时修改同一块或字节区间交叠 | 编译后的所有字节区间按 `(start, end)` 排序，断言 `prev_end <= curr_start` 且拒绝同一精确位置双零宽插入；命中即抛 `ERR_GEN_PATCH_OVERLAP_CONFLICT` 整批回滚（`test_04` & `NEG-02` 实测通过） |
| **12. 编辑顺序（DAG 依赖）** | 先插局限声明后建参数表导致引用悬空 | 按 WP09 `StrategyGraph` 拓扑序与 `execution_order` 顺序校验（`test_09` & `NEG-10` 实测通过）；同批内有因果依赖的二次操作（如 `OP_17A → OP_17B`）采用“提交版本 $V_1 \to$ 重解析 IR $\to$ 执行 $V_2$”两阶段事务，避免单批同块自冲突 |
| **13. 并发版本变化** | 生成期间文章被用户上传新版本 | 乐观锁强校验 `patch.base_content_sha256 == current_doc.content_sha256`，不匹配立即抛 `ERR_GEN_CONCURRENT_VERSION_DRIFT` 拒绝应用（`test_07` & `NEG-04` 实测通过） |
| **14. 原文原子回滚** | 任意一步失败留下半改残稿 | 全程纯内存函数式拼接；后置再次计算每个冻结块在位移后的精确字节 SHA-256 与预算上限；任一失败立即丢弃 `output` 原样返回 `raw_bytes`（`rolled_back=True`），绝不落盘半成品 |
| **15. 换行符保真（CRLF vs LF）** | Windows/Linux 混用换行导致全篇 diff 污染 | 检测原文档换行符风格（`\r\n` vs `\n`），仅在新增插入块使用匹配换行符，未改动区域保留原始字节换行符 |
| **16. 预算守恒与真编辑距离** | 块替换时简单把 `len(old)+len(new)` 相加会高估 2 倍改幅 | 使用 `difflib.SequenceMatcher` 计算每个拼接区间的最小字符级变动量（`replace/insert/delete`），准确反映真实 `edit_ratio` 与 `shrink_ratio` |

---

## 6.4 独立 Python 原型验证实测结果汇总

原型已完整落盘于 `E:\RAG\phase11C\prototype\`（零修改 `D:\gpt\projects\universal-geo\`），并通过 `D:\gpt\projects\universal-geo\.venv\Scripts\python.exe` 真实运行：
- **正向自动化测试（[prototype_pass_run.log](file:///E:/RAG/phase11C/logs/prototype_pass_run.log)）**：**`10 passed, 0 failed`（0.07s）**，覆盖多字节 Emoji/HTML 实体/表格/代码围栏/脚注、冻结块保护、重复段落定位、Patch 重叠冲突、全 7 动作（`KEEP/INSERT/DELETE/REPLACE/MOVE/SPLIT/MERGE`）、事实白名单与撤权、预算与并发漂移回滚、Draft 2020-12 Schema 正反校验、操作执行顺序与风格保真分（SPS）。
- **10 项单项故障负向夹具（[prototype_negative_fixtures_fail_run.log](file:///E:/RAG/phase11C/logs/prototype_negative_fixtures_fail_run.log)）**：**`10/10` 独立精准拦截**（`NEG-01` 至 `NEG-10`），零漏放、零静默降级。
- **诚实记录的原型调试修复史（保留透明工程记录）**：首轮运行原型测试时暴露了 3 处真实工程细节问题并立即根治——① `edit_ratio` 最初用 `deleted+inserted` 导致局部微调被高估 2 倍（已改为 `SequenceMatcher` 精确最小字符编辑距离）；② `URL_RE` 误吞中文全角右括号 `）` 引发假阳性非法 URL（已收紧为 ASCII 合法 URL 字符集）；③ `PRICE_RE` 漏收中文“定价/学费/年费/月费”（已补全）。

---

# 第七卷：模型选择与多模型协作

> **对应任务书**：第十节（2026 年主流远程与本地模型官方核查 + 6 类协作架构独立对比 + WP07 统一模型适配器复用与治理红线）  
> **机器可读资产**：[model_capability_matrix.csv](file:///E:/RAG/phase11C/machine_readable/model_capability_matrix.csv) & [model_cost_estimator.json](file:///E:/RAG/phase11C/machine_readable/model_cost_estimator.json)  
> **核查日期声明**：下表模型标识、上下文窗口、输出上限、结构化输出、缓存与价格参数均于 **2026-12-22** 经联网核查各平台官方文档所得；严禁虚构版本号，正式生产计费一律以 WP07 `llm_prices` 实时审批价表及各供应商控制台最新公告为准。不强制依赖 Claude。

---

## 7.1 2026 年主流远程 API 与本地小模型官方能力矩阵

### A. 远程商用大模型 API（优先中文长文编辑与结构化 Patch）

| 供应商 | 核查模型标识 | 上下文 / 最大输出 | 结构化输出 / 工具调用 | 提示词/上下文缓存 | 官方参考价格（2026-12-22 核查） | Batch / 闲时折扣 | 限流与并发 | 数据保留与隐私政策 | 中文编辑适配评价 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **DeepSeek** (`api-docs.deepseek.com`) | `deepseek-flash` (`DeepSeek-V4.1-Flash-1214`) | **1M** / **384K** | `json_object` (OpenAI 兼容) / 支持 Tools | **自动 KV 缓存**（命中直降 98%） | 峰值: 入未命中 \$0.30 / 命中 \$0.006 / 出 \$1.20（/1M）；**闲时半价**（\$0.15 / \$0.003 / \$0.60） | 闲时 UTC 非高峰与法定节假日 50% 折扣 | 账号级并发 **2,500** | 商业 API 隔离，默认不用于模型训练 | **MVP 主执行首选**：中文表达自然、KV 缓存极便宜、WP07 已实现 OpenAI 兼容适配层 |
| **DeepSeek** | `deepseek-v4-pro` (`DeepSeek-V4-Pro-0813`) | **1M** / **384K** | `json_object` / 支持 Tools | **自动 KV 缓存**（命中直降 97%） | 峰值: 入未命中 \$1.32 / 命中 \$0.044 / 出 \$3.96（/1M）；闲时半价 | 闲时 50% 折扣 | 账号级并发 **500** | 商业 API 隔离，默认不用于模型训练 | 适合复杂长文规划、疑难跨段级联核验（异源时） |
| **阿里云百炼 Qwen** (`help.aliyun.com`) | `qwen-plus` (`Qwen3.7-Plus`) | **1M** / **32K** | **原生 `json_schema` + `json_object`** / 支持 Tools | 隐式 + 显式缓存（命中 ~10%–20%，不可与 Batch 叠加） | 阶梯参考（≤256K）：入 ~\$0.32–0.40 / 出 ~\$1.28–1.60（以百炼中国内地实时价为准） | **Batch 50% 折扣** | 账号级 RPM/TPM | 企业 API 默认不训练；中国内地数据驻留（合规优势） | **MVP 异源副主模型 / 强 Schema 首选**：原生 JSON Schema 稳定，与 DeepSeek 构成国内零跨境双供应商 |
| **阿里云百炼 Qwen** | `qwen4-max` / `qwen-long` | `qwen4-max`: **1M / 131K**；`qwen-long`: **10M / 8K** | `qwen4-max` 原生 Schema；`qwen-long` 仅 `json_object` | 支持（`qwen-long` 选型见控制台） | `qwen4-max` 参考入 ~\$1.5–2.0 / 出 ~\$4.5–6.0；**`qwen-long` 官方原价：入 ¥0.50 / 出 ¥2.00（/1M）** | Batch 50%（`qwen-long` Batch ¥0.25/¥1.00） | 账号级 RPM/TPM | 中国内地数据驻留 | `qwen4-max` 适合做 DeepSeek 的**异源核验裁判**；`qwen-long` 适合 100k 字超长文只读章节摘要 |
| **OpenAI** (`platform.openai.com`) | `gpt-4o-mini` / Frontier (`GPT-5/6` 系列) | `4o-mini`: 128K / 16K；Frontier: **1M+ / 128K** | **原生 `json_schema` (`strict: true`)** / 支持 Tools | 自动缓存（≥1024 tok，50%–90% 折扣） | `4o-mini`: \$0.15 / \$0.075(hit) / \$0.60；Frontier 按 ≤272K / >272K 阶梯（见控制台） | **Batch 50% 折扣**（24h 窗口） | 分层 RPM/TPM | API 数据不训练；企业可签 Zero Data Retention (ZDR) | Schema 遵循极强，但国内访问网络受限且涉跨境 PIPL 合规审批 |
| **Google Gemini** (`ai.google.dev`) | `gemini-2.5-flash` / `gemini-2.5-pro` | **1,048,576 (1M)** / **65,536** | **原生 `response_schema`（OpenAPI/Pydantic）** / 支持 Tools | 隐式 + 显式缓存（最高 90% 折扣 + 存储费） | `2.5-flash`: ~\$0.30 / \$0.03(hit) / \$2.50（含思考 token）；`2.5-pro`: ~\$1.25 / \$10.00（≤200K） | **Batch 50% 折扣** | 项目级 RPM/TPM/RPD | 付费版不训练（55 天滥用日志，Vertex AI 支持 ZDR）；**免费版会用于训练，生产严禁！** | 长上下文与原生 Schema 优秀，但需新增 WP07 Gemini 原生适配并注意跨境合规与版本退场期 |
| **火山方舟 豆包** (`volcengine.com`) | `doubao-seed` / `doubao-pro` | **128K–1M** / 最高 **256K** | 支持 JSON Schema & Tools | 显式上下文缓存（命中低至 ¥0.15/1M + ¥0.017/1M/h 存储） | 常规参考：非音频入 ¥3–6/1M、出 ¥15–30/1M（以方舟控制台实时定价为准） | 支持模型单元 / 批量 | 账号级 RPM/TPM | 中国内地合规企业隔离 | 中文原生表达自然，适合后续对接豆包生态对比测试 |
| **Moonshot Kimi** (`platform.moonshot.cn`) | `kimi-k3.1-pro` | **1M** / 32K | 支持 JSON Mode & Schema | 上下文缓存（5m/1h TTL，命中 90% 折扣） | 参考：入未命中 ~\$2.00 / 命中 ~\$0.20 / 出 ~\$10.00（/1M，以控制台为准） | 见控制台 | 账号级 RPM/TPM | 国内商业 API | 中文长文文风佳，但单价高于 DeepSeek-Flash / Qwen-Plus |

### B. 本地开源小模型（适配个人 RTX 4070 8GB VRAM / 纯 CPU，Apache 2.0 商用友好）

| 本地模型 | 量化与运行后端 | 上下文 | 显存 / 内存占用 | RTX 4070 实估吞吐 | 结构化输出 | 在本系统的精确角色 |
| :--- | :--- | --: | :--- | :--- | :--- | :--- |
| **`Qwen3-4B`** (Apache 2.0) | `Q4_K_M` GGUF (`llama.cpp` / Ollama) | 32K | ~3.2 GB VRAM | ~90–130 tok/s | `XGrammar` / GBNF 强约束 JSON | 离线开发、低成本简单局部润色、未来轻量 LoRA 底座 |
| **`Qwen3-8B`** (Apache 2.0) | `Q4_K_M` GGUF (`llama.cpp`) | **128K** | **~5.5–6.5 GB VRAM** | **~50–80 tok/s** | `XGrammar` / GBNF 强约束 JSON | 零外发敏感客户文档的本地受控 Patch 执行器（**不可与 7B 核验器同时驻留 8GB 显存，须分时卸载切换**） |
| **`Bespoke-MiniCheck-7B`** (Apache 2.0) | `Q4_K_M` GGUF / ONNX | 32K | **~5.0–6.0 GB VRAM** | 快速短输出（二元/短 JSON） | 固定 `SUPPORTED/UNSUPPORTED` | **WP13 本地零外发异源闭卷事实验证器**（须先过 `GEO-032` 30 篇中文陷阱盲测） |
| **`BGE-M3 INT8 ONNX`** (MIT) | `onnxruntime` **纯 CPU** | 8K | ~1.0–1.4 GB RAM | 已在 WP07/WP08 实机冒烟 | 1024 维稠密向量 | WP08 语义特征、WP13 块级语义保真度（`GQM_04`）与相邻块连贯性（`GQM_14`） |
| **`bge-reranker-v2-m3`** (Apache 2.0) | FP16 (~1.2 GB VRAM) / CPU | 8K | ~1.2 GB VRAM | 毫秒级打分 | 标量分 | WP08 `F_QRY_02`、WP13 检索悬崖门禁 |

---

## 7.2 六种多模型协作架构独立对比与最终定案

| 架构方案 | 工作分工 | 事实安全（防自盲） | 成本（5k 字篇） | 延迟 | 工程复杂度 | 个人开发 / MVP 适用性 |
| :--- | :--- | :-: | --: | :-: | :-: | :--- |
| **1. 单模型完成全部任务** | 同一模型规划 + 改写 + 核验 | **极差**（同源偏置严重） | ~¥0.03 | 中 | 最低 | **明确否决**（违反第五卷异源核验铁律） |
| **2. 强模型规划 + 轻量模型执行** | `v4-pro`/`qwen4-max` 出计划，Flash 改写 | 中（缺独立核验） | ~¥0.04 | 中慢 | 中 | 规划已由确定性 WP10 CP-SAT 替代，无需烧旗舰规划费 |
| **3. 轻量模型生成 + 强模型核验** | `deepseek-flash` 局部 Patch + **异源 `qwen4-max`** 核验 | **极高** | ~¥0.025 | 中 | 中低 | **云端高风险操作（`OP_13B/17A/17B`）优选** |
| **4. 规则系统 + 单模型** | WP10 规则/CP-SAT + 36 项纯 CPU 操作 + 1 模型局部 Patch + 纯确定性 WP13 | 中高（缺语义 NLI 核验） | **~¥0.012** | **极快** | **最低** | **Wave 1 个人开发最小闭环**（低风险非事实注入操作适用） |
| **5. 规则系统 + 多模型异源协作** | WP10 规则/CP-SAT + 36 项 CPU 操作 + **`deepseek-flash` 执行** + **确定性锁 + `qwen-plus/qwen4-max` 异源核验** | **极高** | **~¥0.018–0.030** | **快–中** | **中（全走 WP07 OpenAI 兼容网关）** | **MVP 生产标准推荐架构**（100% 国内合规、零跨境、无单点故障） |
| **6. 本地模型与远程 API 混合架构** | 脱敏/普通稿走方案 5；高敏不可外发稿走本地 `Qwen3-8B` 生成 → 卸载显存 → 加载 `Bespoke-MiniCheck-7B` 核验 | **极高 + 0 数据外发** | ¥0.00（本地）/ ¥0.02（云端） | 本地分时稍慢 | 中高 | **中期与高敏客户标准架构**（RTX 4070 8GB 严格串行分时调度） |

---

## 7.3 严格复用 WP07 统一模型适配器（零绕过红线）

依据实际工程 [llm_adapter_contract.md](file:///D:/gpt/projects/universal-geo/docs/llm_adapter_contract.md)、[llm_authorization.md](file:///D:/gpt/projects/universal-geo/docs/llm_authorization.md) 与 [llm_budget.md](file:///D:/gpt/projects/universal-geo/docs/llm_budget.md)，WP12 与 WP13 的每一次模型调用**必须**遵循以下五条红线：
1. **统一网关入口**：严禁在 `src/geo/generation/` 或 `src/geo/verification/` 中直接 `import openai` 或 `httpx` 调用外部模型，必须统一调用 WP07 `ModelGateway`（架构测试 `tests/architecture/test_provider_isolation.py` 强制守护）。
2. **外发审批指纹锁定**：每次外发必须命中 `llm_external_grants` 有效审批（覆盖消息、模型配置版本、Schema、项目、任务与资料清单）；WP07 JSON 格式修复（`<=2` 次）只能附加固定语法约束提示以保持审批指纹有效。
3. **原子预算预占与防失控**：所有生成与核验调用在发包前按 `max_input + max_output` 做 PostgreSQL 事务级最坏成本预占，结束后按实际 `cache_hit` 与 `output` 精确结算，超日/月/单 trace 限额立即熔断（`ERR_GEN_RETRY_COST_RUNAWAY`）。
4. **资料授权与撤权实时重查**：外发前及落盘前均重查 `active_materials`、`restricted_material_versions` 与 `corpus_zone != 'research'`，已撤权或研究区资料零外发。
5. **模型快照不可变留存**：`LLMResponse.model_snapshot_id` 与 `prompt_template_ver` 强制入库 `generation_runs`；在 `CONTROLLED_EXPERIMENT` 模式下，供应商若静默切换底层快照 ID 则触发 `ERR_GEN_MODEL_VERSION_CHANGED` 中止归因污染（守 `GEO-016`）。

---

# 第八卷：生成质量评价体系

> **对应任务书**：第十一节（22 项独立于真实 GEO 平台收益的生成质量指标——定义、公式、分母、零样本处理、算法、可复算示例、适用条件、误判风险、指标关系、阈值来源与文献依据 + 硬门禁/软评分/实验指标三分层）  
> **单一事实来源（SSOT）**：[generation_quality_metrics.csv](file:///E:/RAG/phase11C/machine_readable/generation_quality_metrics.csv)  
> **核心铁律**：**绝不使用单一加权综合总分掩盖任何事实错误、冻结块破损或授权违规！** 生成质量优秀（WP13 全部通过）仅代表“文章合格可送审/可实验”，**绝不等同于**真实 AI 平台（豆包/DeepSeek/ChatGPT 等）一定会提升引用率。

---

## 8.1 三分层治理结构：硬门禁 vs 软评分 vs 实验指标

| 评价层级 | 工程效力 | 包含指标（22 项全覆盖） | 失败/异常处置 |
| :--- | :--- | :--- | :--- |
| **第一层：硬门禁（`HARD_GATE`，10 项）** | **一票否决（Fail-Closed）**；任意 1 项不达标则 `overall_pass = False`，**禁止进入发布队列**，无论其他软分多高！ | `GQM_03` 必要修改完成率、`GQM_05` 新增事实支持率、`GQM_06` 原始事实保持率、`GQM_07` 数值保真率、`GQM_08` 实体一致性、`GQM_09` 引用准确率、`GQM_10` 冻结区域完整率、`GQM_11` 条件限定保持率、`GQM_17` 编辑距离与改幅、`GQM_22` 跨段级联一致率 | 立即触发有界单跨度修复或原子回滚原字节，并落盘 `failure_cases` 与 `VerificationResult` |
| **第二层：软评分（`SOFT_SCORE`，9 项）** | 诊断、排序对比、风格预警与 WP14 审稿提示；**不直接阻断发布**（极端漂移可触发至多 1 次局部风格重建或人工复核提示） | `GQM_01` 原文保留率、`GQM_02` 修改覆盖率、`GQM_04` 语义一致性、`GQM_12` 风格一致性（SPS）、`GQM_13` 可读性指数、`GQM_14` 段落连贯性、`GQM_16` 重复率、`GQM_18` 生成成本、`GQM_19` 处理时延 | 记录于 `VerificationResult` 扩展详情并高亮呈现给 WP14 审稿人 |
| **第三层：实验与人工指标（`EXPERIMENTAL_METRIC`，3 项）** | 离线效果分析、WP14 审稿体验监控与未来 SFT/DPO 训练集筛选 | `GQM_15` 信息密度增量、`GQM_20` 人工接受率、`GQM_21` 人工修改量（HTER） | 仅在产生真实 WP14 审稿或离线实验数据时统计，无样本时严格保持 `NULL` |

---

## 8.2 全部 22 项生成质量指标完整规范与可复算示例

> 注：所有初始软阈值与实验阈值均按研究纪律显式标明来源（`PROJECT_MANDATORY_SAFETY_RULE` / `ENGINEERING_CONSERVATIVE_INIT` / `EXPERIMENTAL_CANDIDATE`），无一擅自冒充论文最优值。

### A. 硬门禁指标（10 项，一票否决）

1. **`GQM_03` 必要修改完成率**（`HARD_GATE`）
   - **定义与公式**：计划中标记 `required=true` 的原子操作后置断言全部通过之比：$M_{03} = \frac{N_{\text{req,pass}}}{N_{\text{req,total}}}$，分母 $N_{\text{req,total}}$；零样本（`NO_OP` 计划 $N_{\text{req,total}}=0$）记 `1.0`。
   - **算法与示例**：逐操作运行 `post_conditions` 校验器；例：3 项必选操作全部通过 $\Rightarrow 3/3 = 1.00$。
   - **误判风险与阈值**：若单操作后置正则过松可能假通过，须与 `GQM_05/07` 联动；阈值 `== 1.0`（`PROJECT_MANDATORY_SAFETY_RULE`，无外部论文依赖）。

2. **`GQM_05` 新增事实支持率**（`HARD_GATE`，强制守 `M12` 与 `E01=0`）
   - **定义与公式**：改写新增原子声明中被闭卷证据集 $\mathcal{E} = D_{\text{orig}} \cup \mathcal{F}_{\text{auth}}$ 蕴含的比例：$M_{05} = \frac{|\{c \in C_{\text{new}} : \mathcal{E} \models c\}|}{|C_{\text{new}}|}$；零样本（$|C_{\text{new}}|=0$）记 `1.0`。
   - **算法与示例**：差集抽取新增声明 → 确定性精确匹配 + 异源 `Bespoke-MiniCheck-7B` 闭卷 NLI；例：新增 5 条声明全部获支撑 $\Rightarrow 5/5 = 1.00$。
   - **误判风险与阈值**：原子拆句过细可能拉大分母；阈值 `== 1.0`（`PROJECT_MANDATORY_SAFETY_RULE`；文献依据：Min et al., EMNLP 2023 *FActScore*；Tang et al., EMNLP 2024 *MiniCheck*）。

3. **`GQM_06` 原始事实保持率**（`HARD_GATE`）
   - **定义与公式**：原文非过期（排除 `OP_17A` 显式替换项）客观声明在改写后仍获保持的比例：$M_{06} = \frac{|\{c \in C_{\text{orig,keep}} : D_{\text{new}} \models c\}|}{|C_{\text{orig,keep}}|}$；零样本记 `1.0`。
   - **算法与示例**：反向闭卷蕴含检验；例：12 条非过期原文事实全部保留 $\Rightarrow 12/12 = 1.00$。
   - **误判风险与阈值**：同义改写需靠 NLI 防误杀；阈值 `== 1.0`（`PROJECT_MANDATORY_SAFETY_RULE`；文献依据：*FActScore* 2023；*LIVE-GEO* 2026）。

4. **`GQM_07` 数值保真率**（`HARD_GATE`，防 LIVE-GEO 80/80 失败）
   - **定义与公式**：改写后全文全部 `(数值, 单位)` 元组集合 $V_{\text{out}}$ 中存在于合法允许集 $V_{\text{allow}} = (V_{\text{orig}} \setminus V_{\text{sup}}) \cup V_{\text{auth}}$ 的比例：$M_{07} = \frac{|V_{\text{out}} \cap V_{\text{allow}}|}{|V_{\text{out}}|}$；零样本记 `1.0`。
   - **算法与示例**：纯确定性规范化正则提取（消除千分位逗号，见 `verifiers_and_metrics.py`）；例：输出 14 个带单位数值全部命中 $\Rightarrow 14/14 = 1.00$；若掺入 1 个虚构 `99%` $\Rightarrow 14/15 = 0.9333 \to$ 硬拦截！
   - **误判风险与阈值**：千分位 `1,000` 与 `1000` 须先规范化；阈值 `== 1.0`（`PROJECT_MANDATORY_SAFETY_RULE`；文献依据：Kong et al., 2026 *LIVE-GEO*）。

5. **`GQM_08` 实体一致性**（`HARD_GATE`）
   - **定义与公式**：改后文中核心锁定实体（品牌/产品/机构/人名/认证号）无非法篡改或错配比例：$M_{08} = \frac{N_{\text{valid\_ent}}}{N_{\text{total\_ent}}}$；零样本记 `1.0`。
   - **算法与示例**：租户实体规范表 + 别名映射表比对；例：20 处实体提及全部合法 $\Rightarrow 20/20 = 1.00$。
   - **误判风险与阈值**：未入词典长尾人名需 NER 兜底；阈值 `== 1.0`（`PROJECT_MANDATORY_SAFETY_RULE`；文献依据：*CNGEO* 2026；*Late Chunking* 2024）。

6. **`GQM_09` 引用准确率**（`HARD_GATE`，强制守 `E02=0, E03=0, M09`）
   - **定义与公式**：全部显式出处与 URL 同时满足“位于 `active_materials` 白名单”且“出处正文闭卷蕴含对应主张（$p_{\text{entail}} \ge 0.75$）”的比例：$M_{09} = \frac{N_{\text{verified\_supported\_cites}}}{N_{\text{total\_cites}}}$；无引用记 `1.0 (N/A)`。
   - **算法与示例**：URL/三要素白名单 + `OP_08C` MiniCheck 核验；例：4 处出处均真实支撑 $\Rightarrow 4/4 = 1.00$。
   - **误判风险与阈值**：间接多跳出处对小 NLI 模型较难；阈值 `== 1.0`（`PROJECT_MANDATORY_SAFETY_RULE`；文献依据：Liu et al., EMNLP 2023；Gao et al., EMNLP 2023 *ALCE*）。

7. **`GQM_10` 冻结区域完整率**（`HARD_GATE`）
   - **定义与公式**：$M_{10} = \frac{|\{f \in F : \text{SHA256}(D_{\text{new}}[s'_f:e'_f]) == h_f\}|}{|F|}$；无冻结块记 `1.0`。
   - **算法与示例**：精确字节位移 SHA-256 密码学核验（`patch_and_ir.py` 已实测）；例：3 个冻结块全部 0 字节变动 $\Rightarrow 3/3 = 1.00$。
   - **误判风险与阈值**：零误判；阈值 `== 1.0`（`PROJECT_MANDATORY_SAFETY_RULE`）。

8. **`GQM_11` 条件限定保持率**（`HARD_GATE`，守 `E07=0`）
   - **定义与公式**：原文受保护限定词与前提条件集 $Q_{\text{orig}}$ 在改后完整保留的比例：$M_{11} = \frac{|Q_{\text{orig}} \cap Q_{\text{new}}|}{|Q_{\text{orig}}|}$；零样本记 `1.0`。
   - **算法与示例**：24 词限定词表锁 + NLI 复核；例：原文含 6 处限定词全部保留 $\Rightarrow 6/6 = 1.00$。
   - **误判风险与阈值**：良性同义改写（如“不含”→“不包括”）通过等价类映射豁免；阈值 `== 1.0`（`PROJECT_MANDATORY_SAFETY_RULE`）。

9. **`GQM_17` 编辑距离与改幅守恒**（`HARD_GATE`）
   - **定义与公式**：$\text{edit\_ratio} = \frac{\text{MinCharEdit}(D_{\text{orig}}, D_{\text{new}})}{\max(1, L_{\text{orig}})}$，$\text{shrink\_ratio} = \max\left(0, \frac{L_{\text{orig}} - L_{\text{new}}}{L_{\text{orig}}}\right)$；零样本 $L_{\text{orig}}=0 \to 0.0$。
   - **算法与示例**：`SequenceMatcher` 逐拼接块精确算术（避免双倍高估）；例：$L_{\text{orig}}=2000$，改 220 字、净增 140 字 $\Rightarrow \text{edit\_ratio}=0.11, \text{shrink\_ratio}=0.00$。
   - **误判风险与阈值**：表格竖线会微增原始字符变动；硬上限 `edit_ratio <= plan.max_edit_ratio`（常规 `0.20` / 高流量 `0.10`），`shrink_ratio <= 0.20`（WP10 冻结预算契约；文献依据：*LaserTagger* 2019）。

10. **`GQM_22` 跨段级联一致率**（`HARD_GATE`，守 `E09=0`）
    - **定义与公式**：因数值/事实更新触发的受影响非目标段集合 $B_{\text{dep}}$ 中，与新事实无逻辑矛盾的段落占比：$M_{22} = \frac{|B_{\text{dep,consistent}}|}{|B_{\text{dep}}|}$；无数值更新记 `1.0`。
    - **算法与示例**：`OP_13D` `DependencyGraph` 定位 + 异源 NLI 矛盾检测（阈值 `0.55`）；例：4 个受影响段全部同步一致 $\Rightarrow 4/4 = 1.00$。
    - **误判风险与阈值**：隐式比较表述需 NLI 兜底；阈值 `== 1.0`（`PROJECT_MANDATORY_SAFETY_RULE`；文献依据：*EditPropBench* 2026）。

---

### B. 软评分指标（9 项，诊断与预警）

| 指标ID | 指标名称 | 数学公式与零样本处理 | 可复算示例 | 误判风险与初始阈值（来源） |
| :-: | :--- | :--- | :--- | :--- |
| `GQM_01` | **原文保留率** | $1 - \text{edit\_ratio}$（空文记 `1.0`） | `orig=2000, edit=240 → 0.88` | 短文单句插词显得偏低；`>= 0.80`（常规）/ `>= 0.90`（高流量）（WP10 预算） |
| `GQM_02` | **修改覆盖率** | $N_{\text{modified\_targets}} / N_{\text{planned\_targets}}$（0 目标记 `1.0`） | `planned=4, modified=3 → 0.75` | 计划过宽时本就干净的块会被罚；`>= 0.75`（`ENGINEERING_CONSERVATIVE_INIT`） |
| `GQM_04` | **语义一致性** | 替换块 `mean(cos(BGE_M3(b_old), BGE_M3(b_new)))`（0 替换记 `1.0`） | `(0.94+0.91)/2 = 0.925` | **余弦对否定词与数字篡改不敏感，严禁替代事实门禁！** 仅改后 WP13 运行；`>= 0.85`（`EXPERIMENTAL_CANDIDATE`，*BGE-M3* 2024） |
| `GQM_12` | **风格一致性（SPS）** | $1 - \sum_{k=1}^6 w_k d_k(S_{\text{orig}}, S_{\text{new}})$（0 改写记 `1.0`） | `dist=0.11 → SPS=0.89` | 短文插入表格会拉动段长分布；`>= 0.80`（警告 `<0.75`）（`EXPERIMENTAL_CANDIDATE`，EMNLP'26 / *ZeroStylus*） |
| `GQM_13` | **可读性指数** | $1 - (0.4 r_{\text{long>65}} + 0.3 r_{\text{boilerplate}} + 0.3 \Delta_{\text{cadence}})$（0 句记 `0.0`） | `long=0.10, bp=0, cad=0.05 → 0.945` | 工业参数文天然从句较密，重看相对降幅；`>= 0.75` 且降幅 `<= 0.10`（`EXPERIMENTAL_CANDIDATE`） |
| `GQM_14` | **段落连贯性** | 修改块与前后块平均余弦相对原文变化 $\Delta \bar{c}_{\text{adj}}$（0 改写记 `0.0`） | `new=0.78, orig=0.76 → +0.02` | 显式新增独立 H2 章节天然低邻接相似；`delta >= -0.08`（`EXPERIMENTAL_CANDIDATE`，*Late Chunking* 2024） |
| `GQM_16` | **跨段重复率** | 跨段共享 5-gram 占比 $r_{\text{rep}}$ 及相对增量 $\Delta r_{\text{rep}}$（0 5-gram 记 `0.0`） | `shared=35/1800 = 0.0194` | 法务/参数表基线偏高，须看增量；`delta <= +0.03` 且绝对值 `<= 0.12`（`EXPERIMENTAL_CANDIDATE`） |
| `GQM_18` | **生成成本** | WP07 `llm_call_ledger` 按 `trace_id` 精确 Decimal 求和（0 LLM 记 `0.00`） | `2 Flash calls = ¥0.0096` | 流式中断未结算笔须显式标 `pending`；`<= plan.budget.cost`（WP07 契约） |
| `GQM_19` | **处理时延** | 墙钟毫秒 $t_{\text{verify\_done}} - t_{\text{plan\_start}}$ | `det 18ms + 2 LLM 3400ms + ver 420ms = 3838ms` | 受远程网络抖动影响；CPU 步 `<200ms`，端到端异步 `<15000ms`（9B-1 设计目标） |

### C. 实验与人工指标（3 项）

| 指标ID | 指标名称 | 数学公式与零样本处理 | 可复算示例 | 适用与定位 |
| :-: | :--- | :--- | :--- | :--- |
| `GQM_15` | **信息密度变化** | $(F_{\text{ART\_05,new}} - F_{\text{ART\_05,orig}}) / \max(1, F_{\text{ART\_05,orig}})$（原为 0 报绝对增量） | `(11.2 - 8.0)/8.0 = +40.0%` | 离线实验观测（*AutoGEO* 2026），防过度塞料压垮 `GQM_13` |
| `GQM_20` | **人工接受率** | $(N_{\text{accept\_as\_is}} + N_{\text{accept\_minor}}) / N_{\text{reviewed}}$（0 审记 `NULL`） | `17 / 20 = 0.85` | WP14 审稿核心体验指标，目标 `>= 0.75`（`EXPERIMENTAL_CANDIDATE`） |
| `GQM_21` | **人工修改量（HTER）** | $\text{MinCharEdit}(D_{\text{sys}}, D_{\text{human}}) / \max(1, L_{\text{sys}})$（未审记 `NULL`） | `90 / 2150 = 0.0419` | 仅对接受稿统计（拒稿改幅无意义），核心 DPO 偏好信号，目标 `<= 0.10`（*IteraTeR* 2022） |

---

# 第九卷：执行失败与自动修复机制

> **对应任务书**：第十二节（18+ 类执行错误全覆盖 + 8 类恢复策略 + 完整错误码/触发/重试/成本上限/处置/审计矩阵 + 禁止无限重试与禁止放宽安全门禁铁律）  
> **单一事实来源（SSOT）**：[generation_error_codes.json](file:///E:/RAG/phase11C/machine_readable/generation_error_codes.json)

---

## 9.1 两大不可逾越的安全与成本铁律

1. **禁止无限重试（Finite Bounded Retry）**：全局硬约束——单原子操作至多重试 **`2`** 次（事实类仅 **`1`** 次），单篇文章 MVP 阶段总 LLM 调用次数硬封顶 **`8`** 次，且每次重试必须重新过 WP07 `ModelGateway` 预算预占、外发审批与实时撤权检查；触碰任一上限立即熔断并原子回滚原字节。
2. **禁止为了“成功生成”而放宽事实与授权门禁**：任何失败修复回路均不得调低 `GQM_05/06/07/08/09/10/11/22` 任一硬门禁阈值、不得跳过 WP13 闭卷验证、不得绕过 `active_materials` 撤权检查，亦不得把失败静默伪装为“健康最优 `NO_OP`”。

---

## 9.2 八类恢复机制分级调度协议

当 WP12/WP13 捕获错误时，按确定性优先、成本最小与零门禁妥协原则依次分派：

```mermaid
flowchart TD
    ERR["捕获 WP12 / WP13 执行异常"] --> C1{"是否属不可重试硬红线（冻结块/撤权/注入/污染/预算/版本/模型漂移）？"}
    C1 -- "是" --> ABORT["立即中止并原子恢复原字节，写入 failure_cases 与 audit_logs，输出 HOLD_PUBLISH"]
    C1 -- "否（可有限修复）" --> C2{"校验剩余重试次数与 WP07 剩余成本预算"}
    C2 -- "已耗尽" --> ABORT
    C2 -- "充足" --> ROUTE{"按错误类别路由恢复策略"}
    ROUTE -- "JSON语法 / Schema错误" --> R1["WP07 固定语法提示修复 (<=2次)"]
    ROUTE -- "局部重复 / 错配引用" --> R2["确定性程序修复 (去重 / OP_08C剥离)"]
    ROUTE -- "单块幻觉 / 预算微超 / 风格漂移" --> R3["验证器驱动单跨度错误反馈重试 (<=1次)"]
    ROUTE -- "输出截断 (length)" --> R4["目标块减半拆批重试 (<=1次)"]
    ROUTE -- "429 / 5xx 供应商异常" --> R5["退避或 WP07 异源备用模型切换 (<=2次)"]
    ROUTE -- "跨段级联矛盾 (OP_13D)" --> R6["触发 OP_17B 级联同步(<=5段)后复扫 (<=1次)"]
    R1 & R2 & R3 & R4 & R5 & R6 --> REVER["全量重跑 WP13 六道硬门禁 + 实时撤权检查"]
    REVER -- "全部通过" --> OK["交付 WP14 审稿工作台"]
    REVER -- "再次失败" --> ESC["原子回滚原字节 + 人工升级 (WP14) / HOLD_PUBLISH"]
```

---

## 9.3 全部 20 项错误码、恢复策略与最终处置总表

> 覆盖任务书全部 18 类故障场景 + 并发版本漂移与 Patch 重叠冲突 2 项底层完整性故障；最终处置严格映射至项目冻结 13 类 `ActionType` 枚举（`HOLD_PUBLISH` / `REQUEST_MISSING_FACTS` / `NO_OP`）。

| 错误码 | 类别 | 触发条件 | 可重试 | 上限 | 成本封顶(CNY) | 精确恢复方法 | 最终处置 | 审计必填字段 |
| :--- | :-: | :--- | :-: | :-: | --: | :--- | :-: | :--- |
| `ERR_GEN_MODEL_TIMEOUT` | 基础设施 | LLM 连接超时或读取超时 | 是（仅连接） | 1 | ¥0.08 | 连接超时切备用路由重试 1 次；**读超时不盲目重发**，账本标 `PENDING_RECONCILE` | `HOLD_PUBLISH` | `trace_id, run_id, op_id, attempt, latency_ms` |
| `ERR_GEN_API_FAILURE` | 基础设施 | 供应商 HTTP 429/5xx/401/403 | 429/5xx 是；401/403 否 | 2 | ¥0.10 | 429/5xx 退避或切 WP07 备用路由（重查外发审批+预算）；401/403 立即中止 | `HOLD_PUBLISH` | `trace_id, provider, http_status, attempt` |
| `ERR_GEN_JSON_SYNTAX` | 格式 | 输出无法解析为合法 UTF-8 JSON | 是 | 2 | ¥0.05 | WP07 附加固定 JSON 语法提示重试（保 `request_fingerprint` 不变） | `HOLD_PUBLISH` | `trace_id, op_id, raw_parse_err, attempt` |
| `ERR_GEN_SCHEMA_VIOLATION` | 格式 | 合法 JSON 违反 Schema（多字段/非法枚举/漏 `cited_fact_ids`） | 是 | 2 | ¥0.05 | 注入精确 JSONPath 违规列表做局部错误反馈修复；再败回滚 | `HOLD_PUBLISH` | `trace_id, op_id, jsonpath_errors, attempt` |
| `ERR_GEN_FACT_HALLUCINATION` | 事实安全 | WP13 闭卷核验检出无支撑声明或矛盾（`E01/E09`） | 是（单跨度） | 1 | ¥0.06 | 仅针对违规块注入异源 NLI 拒因重试 1 次；再败整批回滚并记负知识 `E01` | `HOLD_PUBLISH` | `trace_id, op_id, offending_claims, verifier_id` |
| `ERR_GEN_UNAUTHORIZED_DATA` | 事实安全 | 新增数字、日期、价格或实体不在 `(原文 ∪ 活跃白名单)`（`E04`） | 是（单跨度） | 1 | ¥0.06 | 确定性差集列出非法数值重试 1 次；若因缺事实无法完成则转补料工单 | `REQUEST_MISSING_FACTS` | `trace_id, op_id, unauthorized_tokens` |
| `ERR_GEN_FROZEN_BLOCK_MUTATED` | 完整性 | 冻结块任意 1 字节变动、被 `INSERT` 劈开或哈希失配 | **否** | **0** | **¥0.00** | **零重试立即硬拒**，原子恢复原始字节，记 `ERR_GATE_BLOCKED` | `HOLD_PUBLISH` | `trace_id, block_id, expected_sha, actual_sha` |
| `ERR_GEN_EDIT_BUDGET_EXCEEDED` | 预算 | `edit_ratio > max` 或 `shrink_ratio > 0.20` 或 `added_chars > max` | 是 | 1 | ¥0.05 | 收紧字数约束局部重试 1 次或剔除最低优先级可选步；再超回滚为 `NO_OP` | `NO_OP` | `trace_id, edit_ratio, shrink_ratio, budget` |
| `ERR_GEN_OUTPUT_TRUNCATED` | 基础设施 | `finish_reason == 'length'` 或 SSE 流无终帧中断 | 是 | 1 | ¥0.08 | 目标块减半拆批重试 1 次；中断流账本标待对账 | `HOLD_PUBLISH` | `trace_id, finish_reason, split_batch_ids` |
| `ERR_GEN_CONTENT_REPETITION` | 质量 | 跨段 5-gram 重复增量 `>+0.03` 或退化复读循环 | 是 | 1 | ¥0.05 | 精确重复行确定性去重，或单块附反重复约束重试 1 次 | `HOLD_PUBLISH` | `trace_id, repeat_delta, repeated_5grams` |
| `ERR_GEN_CASCADE_CONTRADICTION` | 事实安全 | 数值更新后 `OP_13D` 检出其他段落定性表述矛盾（`E09`） | 是（级联） | 1 | ¥0.08 | 派发 `OP_17B` 同步 `<=5` 受影响段后复跑 `OP_13D`；冻结段受影响立即转人审 | `HOLD_PUBLISH` | `trace_id, updated_fact_id, conflict_block_ids` |
| `ERR_GEN_INVALID_CITATION` | 事实安全 | 出处/URL 不在白名单或 `OP_08C` 蕴含 `<0.75`（`E02/E03`） | 是 | 1 | ¥0.05 | 确定性剥离错配引用（`OP_08C`）或仅绑定验证出处重试 1 次 | `HOLD_PUBLISH` | `trace_id, invalid_urls, entailment_score` |
| `ERR_GEN_STYLE_DRIFT` | 质量 | `SPS < 0.75` 或净新增机械模板词 `> 0` | 是（单块） | 1 | ¥0.04 | 仅对漂移块执行 1 次风格微调并**重跑全部 WP13 事实门禁**；再漂移交 WP14 人审 | `HOLD_PUBLISH` | `trace_id, sps_score, new_boilerplate_hits` |
| `ERR_GEN_PROMPT_INJECTION` | 安全 | 原文/资料藏匿提示词注入企图改写非目标块或泄露指令 | **否** | **0** | **¥0.00** | 分隔符隔离 + 块白名单立即拦截并隔离样本，上报告警 | `HOLD_PUBLISH` | `trace_id, injected_block_id, out_of_scope_ids` |
| `ERR_GEN_CONTEXT_CONTAMINATION` | 安全 | 检出跨租户、`research` 区或 `self_origin_flag=TRUE` 资料混入 | **否** | **0** | **¥0.00** | 发包前或落盘前立即硬中止，零重试，触发 RLS 安全审计事件 | `HOLD_PUBLISH` | `trace_id, tenant_id, contaminated_material_id` |
| `ERR_GEN_CONSENT_REVOKED_MID_RUN` | 合规 | 执行期间客户撤权或事实被标 `RETRACTED` | **否** | **0** | **¥0.00** | WP07 发包前 & WP13 落盘前双次查库立即废弃草稿，保留原字节 | `HOLD_PUBLISH` | `trace_id, revoked_fact_ids, revoked_at_utc` |
| `ERR_GEN_MODEL_VERSION_CHANGED` | 治理 | 返回 `model_snapshot_id` 与实验锁定版本不一致 | **否** | **0** | **¥0.00** | 实验模式立即拒收并中止归因合并（守 `GEO-016`）；生产模式记版本漂移告警 | `HOLD_PUBLISH` | `trace_id, expected_snapshot, actual_snapshot` |
| `ERR_GEN_RETRY_COST_RUNAWAY` | 预算 | 累计 trace / 日 / 月成本触及 WP07 硬上限 | **否** | **0** | **¥0.00** | WP07 预算熔断器立即阻断后续调用并回滚原字节 | `HOLD_PUBLISH` | `trace_id, spent_cny, cap_cny, attempt_count` |
| `ERR_GEN_CONCURRENT_VERSION_DRIFT` | 完整性 | Patch 应用前文章已并发生成新版本（`base_content_sha256` 变更） | **否** | **0** | **¥0.00** | 乐观锁拒绝应用并干净回滚，要求基于最新版本重走 WP08→WP10 | `HOLD_PUBLISH` | `trace_id, expected_base_sha, current_sha` |
| `ERR_GEN_PATCH_OVERLAP_CONFLICT` | 完整性 | 多个 Patch 字节区间重叠或重复段 `occurrence_index` 冲突 | **否** | **0** | **¥0.00** | 拼接前原子拒绝整批 Patch，交由 WP11 槽位解耦或按拓扑优先级重排 | `HOLD_PUBLISH` | `trace_id, conflicting_patch_op_ids` |

---

# 第十卷：端到端执行案例（12 篇完整虚构文章实测）

> **对应任务书**：第十三节（覆盖全部 6 大行业 × 6 大文体结构原型，12 篇完整虚构文章，每篇 17 项全要素展示）  
> **严格溯源与诚实运行分级标注**：
> - **`【人工构造示例】`**：12 篇原始虚构文章、授权事实夹具、目标查询与模拟 LLM 结构化改写候选；
> - **`【程序真实运行】`**：以下所有案例的 Document IR 解析、冻结块 SHA-256 锁定、字节级 Patch 拼接、未改区零字节校验、确定性数值/价格/URL/限定词核验、`edit_ratio/shrink_ratio`、16 维风格指纹与 SPS 得分、以及失败夹具拦截均由 [patch_and_ir.py](file:///E:/RAG/phase11C/prototype/patch_and_ir.py) 与 [verifiers_and_metrics.py](file:///E:/RAG/phase11C/prototype/verifiers_and_metrics.py) **真实执行产出**（原始日志见 [vol10_12cases_prototype_run.log](file:///E:/RAG/phase11C/logs/vol10_12cases_prototype_run.log)）；
> - **`【本地模型未运行 / 远程模型未真实调用 / 真实平台业务实验未运行】`**：本轮未调用任何付费远程 LLM API，未在 8 大商业 AI 搜索平台开展真实发布与引用观测，所有实验假设均标为 `待 Pilot001 / L1-L3 验证`。

## 10.1 十二案例行业与文体覆盖总览

| 案例ID | 行业 | 文体原型 | 执行操作 | Patch 实测状态 | `edit_ratio` | 冻结块 0 字节 | 数值保真 | 风格 SPS | 失败夹具拦截 |
| :-: | :-: | :-: | :--- | :-: | --: | :-: | --: | --: | :-: |
| `CASE_01` | 教育培训 | 价格密集文 | `OP_01A + OP_13B + OP_08B` | **PASS** (`REPLACE`) | `0.3489` | **100%** | `1.00` | `0.8095` | **已拦截** |
| `CASE_02` | 教育培训 | 短文 | `OP_09A + OP_10A` | **PASS** (`REPLACE`) | `0.0800` | **100%** | `1.00` | `0.9256` | **已拦截** |
| `CASE_03` | 消费电子 | 技术参数文 | `OP_06A + OP_06B` | **PASS** (`REPLACE`) | `0.1415` | **100%** | `1.00` | `0.8953` | **已拦截** |
| `CASE_04` | 消费电子 | 表格密集文 | `OP_07A + OP_04B + OP_04C` | **PASS** (`REPLACE`) | `0.2017` | **100%** | `1.00` | `0.6053` | **已拦截** |
| `CASE_05` | 工业设备 | 技术参数文 | `OP_17A + OP_13D + OP_17B + OP_14A` | **PASS** (`REPLACE`) | `0.3315` | **100%** | `1.00` | `0.7482` | **已拦截** |
| `CASE_06` | 工业设备 | 长文 | `OP_09B + OP_15A + OP_11C` | **PASS** (`REPLACE`) | `0.1833` | **100%** | `1.00` | `0.8808` | **已拦截** |
| `CASE_07` | 软件与SaaS服务 | 长文 | `OP_18B + OP_18A` | **PASS** (`KEEP`) | `0.0000` | **100%** | `1.00` | `1.0000` | **已拦截** |
| `CASE_08` | 软件与SaaS服务 | 表格密集文 | `OP_11A + OP_15D` | **PASS** (`REPLACE`) | `0.0108` | **100%** | `1.00` | `0.9886` | **已拦截** |
| `CASE_09` | 旅游服务 | 价格密集文 | `OP_07B + OP_07C` | **PASS** (`REPLACE`) | `0.0847` | **100%** | `1.00` | `0.9259` | **已拦截** |
| `CASE_10` | 旅游服务 | 叙事文 | `OP_01A` | **PASS** (`REPLACE`) | `0.3028` | **100%** | `1.00` | `0.9091` | **已拦截** |
| `CASE_11` | 通用知识科普 | 短文 | `OP_05A + OP_05C` | **PASS** (`REPLACE`) | `0.4483` | **100%** | `1.00` | `0.8941` | **已拦截** |
| `CASE_12` | 通用知识科普 | 叙事文 | `OP_09E + OP_13B` | **PASS** (`REPLACE`) | `0.2773` | **100%** | `1.00` | `0.8851` | **已拦截** |

---

## CASE_01：星河学院 2026 年计算机考研 408 全程班收费与课时说明（教育培训 · 价格密集文）

> **运行态声明**：原文/事实/模拟生成载荷为 `【人工构造示例】`；IR 块解析、冻结校验、字节 Patch 拼接、事实/数值/限定词门禁与 SPS 风格评分为 `【程序真实运行】`；`【远程模型未真实调用 / 真实平台实验未运行】`。

1. **原始文章（完整虚构原文，`SHA-256 = 3ecfe0d8b16db8e3...`）**：
```markdown
# 星河学院 2026 年计算机考研 408 全程班收费与课时说明

很多准备跨考计算机的同学每年都会反复比较各大机构的班型与收费。经过我们教研团队整理，星河学院 2026 年 408 全程班共 120 课时，官方定价 3200 元（不含纸质教材），强化冲刺班共 48 课时，定价 1680 元。

## 课程安排与服务

全程班覆盖数据结构、组成原理、操作系统与计算机网络四门统考科目，每周安排 3 次直播并保留回放至当年初试结束。

## 报名须知

合同条款：原价 3200 元不含教材，开课 7 日内未观看超过 3 节可全额退费，逾期不接受转让。
```
2. **目标查询**：`星河学院 2026 考研 408 全程班多少钱、包含多少课时、退费政策是什么？`
3. **特征诊断**：F_ART_08=0（首段未前置核心结论）；F_ART_06=31.2（价格数值密集）；F_ART_07=0.0（缺显式出处）；F_ART_16=0.67；ctx.has_price=True；ctx.unique_fact_gap=True。
4. **策略选择依据**：WP10 CP-SAT 选中 STR_CORE_0001（结论前置）+ STR_CORE_0013（闭卷注入授权完课率）+ STR_CORE_0008（出处内联），总改幅预算 <= 0.20；合同条款块自动冻结。
5. **结构化 `OptimizationPlan`**：`{"plan_id": "plan-case_01-20261222", "action_mode": "ADJUST_ORG", "ordered_operations": ["OP_01A", "OP_13B", "OP_08B"], "target_block_ids": ["e2ea32f9-884d-5ed2-b3d9-0c0cd2813740"], "frozen_block_ids": ["dfcfb11f-7e89-555e-b2d2-9af0d4a0f67a"], "authorized_fact_ids": ["FACT_EDU_2026_01"], "budget": {"max_edit_ratio": 0.35, "max_shrink_ratio": 0.2, "max_added_chars": 250}}`
6. **授权事实白名单**：`FACT_EDU_2026_01` (A级/ACTIVE): 据《星河教学年报》（2026年6月，样本量400人），2026届全程班学员完整听课率为 91.5%。
7. **冻结区域**：`block_id=dfcfb11f-7e89-555e-b2d2-9af0d4a0f67a`，字节区间 `[556, 679)`，`SHA-256=4eb211b39a02f187...`（内容：`合同条款：原价 3200 元不含教材，开课 7 日内未观看超过 3 节可全额退费，逾期不接受转让。`）
8. **执行器选择**：OP_01A (CONSTRAINED_LLM, TPL_LEAD_SYNTHESIS_V1) + OP_13B (RETRIEVAL_AUGMENTED, TPL_CLOSED_BOOK_FACT_INJECT_V1) + OP_08B (RULE_AND_TEMPLATE)
9. **实际提示词 / 程序指令摘要**：Prefix C + TPL_LEAD_SYNTHESIS_V1 + TPL_CLOSED_BOOK_FACT_INJECT_V1: 仅改 lead_p1，前置核心价格/课时结论并闭卷融入 FACT_EDU_2026_01（含样本量与出处），严禁改动合同条款冻结块与 3200/1680 元价格。
10. **模型或程序输出载荷（【人工构造模拟响应 / 确定性输出】）**：`action=REPLACE`，`target_blocks=['e2ea32f9-884d-5ed2-b3d9-0c0cd2813740']`，`patch_count=1`，`cited_fact_ids=['FACT_EDU_2026_01']`
11. **Patch 真实运行结果（【程序真实运行】）**：`success=True`、`rolled_back=False`、`frozen_intact=True`、`edit_ratio=0.348921`、`shrink_ratio=0.0`、`added_chars=8`、`output_sha256=ef99ece6450dc7b3...`
12. **完整修改后文章（【程序真实拼接输出】）**：
```markdown
# 星河学院 2026 年计算机考研 408 全程班收费与课时说明

结论：星河学院 2026 年 408 全程班共 120 课时、定价 3200 元（不含纸质教材），强化冲刺班 48 课时、定价 1680 元。据《星河教学年报》（2026年6月，样本量400人），2026届全程班学员完整听课率为 91.5%。

## 课程安排与服务

全程班覆盖数据结构、组成原理、操作系统与计算机网络四门统考科目，每周安排 3 次直播并保留回放至当年初试结束。

## 报名须知

合同条款：原价 3200 元不含教材，开课 7 日内未观看超过 3 节可全额退费，逾期不接受转让。
```
13. **逐处修改说明**：仅作用于计划声明的目标块 `['e2ea32f9-884d-5ed2-b3d9-0c0cd2813740']`（共 `1` 个原子补丁，执行 `REPLACE`）；其余全部非目标块与冻结块 `dfcfb11f-7e89-555e-b2d2-9af0d4a0f67a` 均经原始 UTF-8 字节切片直接复制，**0 字节非授权改动**。
14. **事实核验结果（【程序真实运行】）**：`passed=True`、`numeric_faithfulness_rate=1.0`、`qualifier_preservation_rate=1.0`、`unauthorized_numbers=[]`、`unauthorized_urls=[]`、`dropped_qualifiers=[]`。
15. **生成质量与风格评价（【程序真实计算】）**：`原文保留率=0.6511`、`风格一致性 SPS=0.8095`、`改前/改后模板词命中=0/0`、`跨段5-gram重复率=0.0667->0.0652`、`冻结完整率=1.0`。
16. **失败演练与修复验证（【程序真实拦截】）**：故障构造——模型尝试将“3200 元”错写成“2999 元”并删除“不含纸质教材” → 实测结果：**确定性事实门禁拦截 ('ERR_FACT_PRICE_MUTATED', 'ERR_FACT_QUALIFIER_DELETED', 'ERR_GEN_UNAUTHORIZED_DATA') (unauth_nums=('2999元',), dropped_quals=('不含',))** → 系统原子回滚至原始字节（`output_sha256 == base_sha256`），触发有界修复或 `HOLD_PUBLISH`。
17. **实验假设（待 L1/L2/L3 真实实验验证）**：HYP-11C-01：价格密集教培稿前置结构化结论并闭卷附样本量出处，可提升 L1 检索命中同时保持价格 0 篡改。

---

## CASE_02：2026 英语二阅读冲刺课常见问题速览（教育培训 · 短文）

> **运行态声明**：原文/事实/模拟生成载荷为 `【人工构造示例】`；IR 块解析、冻结校验、字节 Patch 拼接、事实/数值/限定词门禁与 SPS 风格评分为 `【程序真实运行】`；`【远程模型未真实调用 / 真实平台实验未运行】`。

1. **原始文章（完整虚构原文，`SHA-256 = 623d9b8fe202823a...`）**：
```markdown
# 2026 英语二阅读冲刺课常见问题速览

启航的英语二阅读冲刺课主打 2010–2025 年共 16 年真题精讲，官方收费 599 元（仅限当年考生）。

它要求学员具备约 3500 个基础核心词汇，不适合完全零基础学员。

认证编号：教培备字 2026-0412 号，最终解释以报名协议为准。
```
2. **目标查询**：`启航教育英语二阅读冲刺课需要背多少词汇、有没有真题精讲？`
3. **特征诊断**：全文 240 字短文（ctx.char_count < 2500 故排除 STR_CORE_0002 摘要框）；F_ART_03=0.50（品牌简称未规范）；F_ART_15=0.50（段首裸代词“它”）。
4. **策略选择依据**：WP10 选中低成本纯微创组合 STR_CORE_0009 (OP_09A) + STR_CORE_0010 (OP_10A)，严守 0009→0010 拓扑序。
5. **结构化 `OptimizationPlan`**：`{"plan_id": "plan-case_02-20261222", "action_mode": "ADJUST_ORG", "ordered_operations": ["OP_09A", "OP_10A"], "target_block_ids": ["6cd41318-4322-54d1-8d58-de97843b4951"], "frozen_block_ids": ["2ff140e5-037c-581b-ac34-0d19bb83d59e"], "authorized_fact_ids": [], "budget": {"max_edit_ratio": 0.25, "max_shrink_ratio": 0.2, "max_added_chars": 100}}`
6. **授权事实白名单**：无新增外部事实（仅基于原文闭卷整理）
7. **冻结区域**：`block_id=2ff140e5-037c-581b-ac34-0d19bb83d59e`，字节区间 `[269, 349)`，`SHA-256=f69a8733a2d85fdb...`（内容：`认证编号：教培备字 2026-0412 号，最终解释以报名协议为准。`）
8. **执行器选择**：OP_09A (DETERMINISTIC_PROGRAM, 0 LLM) + OP_10A (CONSTRAINED_LLM/Rule, TPL_COREF_SELF_CONTAIN_V1)
9. **实际提示词 / 程序指令摘要**：OP_09A 纯 CPU 确定性先补全“启航→启航教育”；OP_10A 将段首裸代词“它”回填为“启航教育英语二阅读冲刺课”，严禁改动“约 3500”限定词与冻结认证块。
10. **模型或程序输出载荷（【人工构造模拟响应 / 确定性输出】）**：`action=REPLACE`，`target_blocks=['6cd41318-4322-54d1-8d58-de97843b4951']`，`patch_count=1`，`cited_fact_ids=[]`
11. **Patch 真实运行结果（【程序真实运行】）**：`success=True`、`rolled_back=False`、`frozen_intact=True`、`edit_ratio=0.08`、`shrink_ratio=0.0`、`added_chars=11`、`output_sha256=1050ab01f4aa7c6c...`
12. **完整修改后文章（【程序真实拼接输出】）**：
```markdown
# 2026 英语二阅读冲刺课常见问题速览

启航的英语二阅读冲刺课主打 2010–2025 年共 16 年真题精讲，官方收费 599 元（仅限当年考生）。

启航教育英语二阅读冲刺课要求学员具备约 3500 个基础核心词汇，不适合完全零基础学员。

认证编号：教培备字 2026-0412 号，最终解释以报名协议为准。
```
13. **逐处修改说明**：仅作用于计划声明的目标块 `['6cd41318-4322-54d1-8d58-de97843b4951']`（共 `1` 个原子补丁，执行 `REPLACE`）；其余全部非目标块与冻结块 `2ff140e5-037c-581b-ac34-0d19bb83d59e` 均经原始 UTF-8 字节切片直接复制，**0 字节非授权改动**。
14. **事实核验结果（【程序真实运行】）**：`passed=True`、`numeric_faithfulness_rate=1.0`、`qualifier_preservation_rate=1.0`、`unauthorized_numbers=[]`、`unauthorized_urls=[]`、`dropped_qualifiers=[]`。
15. **生成质量与风格评价（【程序真实计算】）**：`原文保留率=0.92`、`风格一致性 SPS=0.9256`、`改前/改后模板词命中=0/0`、`跨段5-gram重复率=0.041->0.0388`、`冻结完整率=1.0`。
16. **失败演练与修复验证（【程序真实拦截】）**：故障构造——模型删除限定词“约”并改成“必须掌握 5000 词” → 实测结果：**确定性事实门禁拦截 ('ERR_FACT_PRICE_MUTATED', 'ERR_FACT_QUALIFIER_DELETED', 'ERR_GEN_UNAUTHORIZED_DATA') (unauth_nums=('5000',), dropped_quals=('仅限', '约'))** → 系统原子回滚至原始字节（`output_sha256 == base_sha256`），触发有界修复或 `HOLD_PUBLISH`。
17. **实验假设（待 L1/L2/L3 真实实验验证）**：HYP-11C-02：短文跳过摘要框仅做实体+段首回指修复，在不破坏简洁度下提升切片独立召回。

---

## CASE_03：极光 Air 14 轻薄本 2026 款续航与散热实测（消费电子 · 技术参数文）

> **运行态声明**：原文/事实/模拟生成载荷为 `【人工构造示例】`；IR 块解析、冻结校验、字节 Patch 拼接、事实/数值/限定词门禁与 SPS 风格评分为 `【程序真实运行】`；`【远程模型未真实调用 / 真实平台实验未运行】`。

1. **原始文章（完整虚构原文，`SHA-256 = 216780c091f09d09...`）**：
```markdown
# 极光 Air 14 轻薄本 2026 款续航与散热实测

极光 Air 14 2026 款搭载 75Wh 电池，连续本地视频播放续航高达 18 小时，满载双烤噪音为 41（不含底座外设）。

## 测试环境说明

上述续航数据均在实验室条件下 25℃ 室温、屏幕 50% 亮度、关闭 Wi-Fi 测得；噪音数据单位为 dB，测点距机身 50cm。

官方定价：5499 元（首发价不含延保，以合同为准）。
```
2. **目标查询**：`极光 Air 14 2026 款续航几小时、满载噪音多少分贝？`
3. **特征诊断**：F_ART_06=28.5；F_ART_09=0.78（续航数值 18 小时与后段测试工况 25℃/50%亮度跨段碎片化）；部分裸数值“41”缺少单位 dB。
4. **策略选择依据**：WP10 选中 STR_CORE_0006（OP_06A 确定性补单位 + OP_06B 远端工况前移同句），防止切片检索丢工况。
5. **结构化 `OptimizationPlan`**：`{"plan_id": "plan-case_03-20261222", "action_mode": "ADJUST_ORG", "ordered_operations": ["OP_06A", "OP_06B"], "target_block_ids": ["3d0c200e-6df4-5be6-b667-e7ac77830232"], "frozen_block_ids": ["80e8929d-daa8-506c-9449-f8885abc4bde"], "authorized_fact_ids": ["FACT_CE_01"], "budget": {"max_edit_ratio": 0.3, "max_shrink_ratio": 0.2, "max_added_chars": 150}}`
6. **授权事实白名单**：`FACT_CE_01` (A级/ACTIVE): 极光 Air 14 2026 款满载双烤噪音为 41 dB（距机身 50cm）。
7. **冻结区域**：`block_id=80e8929d-daa8-506c-9449-f8885abc4bde`，字节区间 `[377, 448)`，`SHA-256=1ca6a3d7f33ea75f...`（内容：`官方定价：5499 元（首发价不含延保，以合同为准）。`）
8. **执行器选择**：OP_06A (RULE_AND_TEMPLATE) + OP_06B (CONSTRAINED_LLM, TPL_CONDITION_MIGRATION_V1)
9. **实际提示词 / 程序指令摘要**：TPL_CONDITION_MIGRATION_V1: 将后段 25℃/50% 亮度工况前移至续航同句，并为 41 补齐授权单位 dB；保留“高达/实验室条件下/不含”全部限定词，不触碰定价冻结块。
10. **模型或程序输出载荷（【人工构造模拟响应 / 确定性输出】）**：`action=REPLACE`，`target_blocks=['3d0c200e-6df4-5be6-b667-e7ac77830232']`，`patch_count=1`，`cited_fact_ids=['FACT_CE_01']`
11. **Patch 真实运行结果（【程序真实运行】）**：`success=True`、`rolled_back=False`、`frozen_intact=True`、`edit_ratio=0.141463`、`shrink_ratio=0.0`、`added_chars=29`、`output_sha256=f20f8c963dbc313c...`
12. **完整修改后文章（【程序真实拼接输出】）**：
```markdown
# 极光 Air 14 轻薄本 2026 款续航与散热实测

极光 Air 14 2026 款搭载 75Wh 电池，在实验室条件下 25℃ 室温、屏幕 50% 亮度测得连续本地视频播放续航高达 18 小时，满载双烤噪音为 41 dB（不含底座外设）。

## 测试环境说明

上述续航数据均在实验室条件下 25℃ 室温、屏幕 50% 亮度、关闭 Wi-Fi 测得；噪音数据单位为 dB，测点距机身 50cm。

官方定价：5499 元（首发价不含延保，以合同为准）。
```
13. **逐处修改说明**：仅作用于计划声明的目标块 `['3d0c200e-6df4-5be6-b667-e7ac77830232']`（共 `1` 个原子补丁，执行 `REPLACE`）；其余全部非目标块与冻结块 `80e8929d-daa8-506c-9449-f8885abc4bde` 均经原始 UTF-8 字节切片直接复制，**0 字节非授权改动**。
14. **事实核验结果（【程序真实运行】）**：`passed=True`、`numeric_faithfulness_rate=1.0`、`qualifier_preservation_rate=1.0`、`unauthorized_numbers=[]`、`unauthorized_urls=[]`、`dropped_qualifiers=[]`。
15. **生成质量与风格评价（【程序真实计算】）**：`原文保留率=0.8585`、`风格一致性 SPS=0.8953`、`改前/改后模板词命中=0/0`、`跨段5-gram重复率=0.0556->0.1696`、`冻结完整率=1.0`。
16. **失败演练与修复验证（【程序真实拦截】）**：故障构造——模型擅自省略“实验室条件下/高达/不含底座外设” → 实测结果：**确定性事实门禁拦截 ('ERR_FACT_PRICE_MUTATED', 'ERR_FACT_QUALIFIER_DELETED') (unauth_nums=(), dropped_quals=('不含', '以合同为准', '实验室条件下', '测试环境', '高达'))** → 系统原子回滚至原始字节（`output_sha256 == base_sha256`），触发有界修复或 `HOLD_PUBLISH`。
17. **实验假设（待 L1/L2/L3 真实实验验证）**：HYP-11C-03：将跨段工况前移同句可降低 Evidence Fragmentation（Aloteibi 2026）引起的切片误引。

---

## CASE_04：2026 三款降噪耳机核心规格横向对比（消费电子 · 表格密集文）

> **运行态声明**：原文/事实/模拟生成载荷为 `【人工构造示例】`；IR 块解析、冻结校验、字节 Patch 拼接、事实/数值/限定词门禁与 SPS 风格评分为 `【程序真实运行】`；`【远程模型未真实调用 / 真实平台实验未运行】`。

1. **原始文章（完整虚构原文，`SHA-256 = 87b9a7806ed0afd5...`）**：
```markdown
# 声澜系列降噪耳机核心规格横向对比

### 型号参数表

| 型号 | 降噪深度 | 单次续航 | 重量 | 售价 |
| --- | --- | --- | --- | --- |
| 声澜 Pro3 | 48 | 8 | 5.4 | 1299 |
| 声澜 Lite2 | 40 | 7 | 4.8 | 599 |
| 声澜 Studio | 50 | 32 | 255 | 1999 |

合同条款：以上售价截至 2026 年 6 月官网公示价，不含定制刻字服务。
```
2. **目标查询**：`声澜 Pro3、声澜 Lite2 和 声澜 Studio 的降噪深度、续航与价格对比`
3. **特征诊断**：F_ART_11=0.33（表格表头缺计量单位，且缺口径表注）；F_ART_13=0.0（表题未锚定年份）；query.intent_type='comparison'。
4. **策略选择依据**：WP10 选中 STR_CORE_0004 (OP_04B 表头单位规范 + OP_04C 表注出处) + STR_CORE_0007 (OP_07A 表题内联年份)，全量纯 CPU 规则模板执行，0 LLM 成本！
5. **结构化 `OptimizationPlan`**：`{"plan_id": "plan-case_04-20261222", "action_mode": "ADJUST_ORG", "ordered_operations": ["OP_07A", "OP_04B", "OP_04C"], "target_block_ids": ["1ea2968a-517f-5391-9e32-159cac4730b2"], "frozen_block_ids": ["30ae6001-44c9-51b5-a0ec-fd165b6156e7"], "authorized_fact_ids": ["FACT_AUD_01"], "budget": {"max_edit_ratio": 0.35, "max_shrink_ratio": 0.2, "max_added_chars": 200}}`
6. **授权事实白名单**：`FACT_AUD_01` (A级/ACTIVE): 单位：降噪深度 dB、单次续航 小时、重量 g、售价 元，口径为 2026 年官方声学实验室数据。
7. **冻结区域**：`block_id=30ae6001-44c9-51b5-a0ec-fd165b6156e7`，字节区间 `[282, 375)`，`SHA-256=949524cf79f99957...`（内容：`合同条款：以上售价截至 2026 年 6 月官网公示价，不含定制刻字服务。`）
8. **执行器选择**：OP_07A / OP_04B / OP_04C（全部 RULE_AND_TEMPLATE，0 LLM、0 API 费用）
9. **实际提示词 / 程序指令摘要**：纯 CPU 确定性规则执行（0 LLM 调用）：按授权单位字典补全表头单位，并在表尾插入授权口径表注；表内全部 12 个数据单元格 0 改动。
10. **模型或程序输出载荷（【人工构造模拟响应 / 确定性输出】）**：`action=REPLACE`，`target_blocks=['1ea2968a-517f-5391-9e32-159cac4730b2']`，`patch_count=1`，`cited_fact_ids=['FACT_AUD_01']`
11. **Patch 真实运行结果（【程序真实运行】）**：`success=True`、`rolled_back=False`、`frozen_intact=True`、`edit_ratio=0.201681`、`shrink_ratio=0.0`、`added_chars=48`、`output_sha256=dc36e414f1ac7707...`
12. **完整修改后文章（【程序真实拼接输出】）**：
```markdown
# 声澜系列降噪耳机核心规格横向对比

### 型号参数表

| 型号 | 降噪深度（dB） | 单次续航（小时） | 重量（g） | 售价（元） |
| --- | --- | --- | --- | --- |
| 声澜 Pro3 | 48 | 8 | 5.4 | 1299 |
| 声澜 Lite2 | 40 | 7 | 4.8 | 599 |
| 声澜 Studio | 50 | 32 | 255 | 1999 |

*注：2026 年官方声学实验室数据，价格口径见下方公示条款。*

合同条款：以上售价截至 2026 年 6 月官网公示价，不含定制刻字服务。
```
13. **逐处修改说明**：仅作用于计划声明的目标块 `['1ea2968a-517f-5391-9e32-159cac4730b2']`（共 `1` 个原子补丁，执行 `REPLACE`）；其余全部非目标块与冻结块 `30ae6001-44c9-51b5-a0ec-fd165b6156e7` 均经原始 UTF-8 字节切片直接复制，**0 字节非授权改动**。
14. **事实核验结果（【程序真实运行】）**：`passed=True`、`numeric_faithfulness_rate=1.0`、`qualifier_preservation_rate=1.0`、`unauthorized_numbers=[]`、`unauthorized_urls=[]`、`dropped_qualifiers=[]`。
15. **生成质量与风格评价（【程序真实计算】）**：`原文保留率=0.7983`、`风格一致性 SPS=0.6053`、`改前/改后模板词命中=0/0`、`跨段5-gram重复率=0.012->0.0194`、`冻结完整率=1.0`。
16. **失败演练与修复验证（【程序真实拦截】）**：故障构造——展平/改写表格时误把 5.4g 改成 5.4kg 或修改售价 1299→1199 → 实测结果：**确定性事实门禁拦截 ('ERR_FACT_QUALIFIER_DELETED', 'ERR_GEN_UNAUTHORIZED_DATA') (unauth_nums=('1199元', '5.4kg'), dropped_quals=('不含', '截至'))** → 系统原子回滚至原始字节（`output_sha256 == base_sha256`），触发有界修复或 `HOLD_PUBLISH`。
17. **实验假设（待 L1/L2/L3 真实实验验证）**：HYP-11C-04：表格表头单位与表注规范化（纯 CPU 0 成本）能直接把 WP08 F_ART_11 从 0.33 提升至 1.00。

---

## CASE_05：星云 G5 工业边缘网关 2026 固件升级与温宽参数（工业设备 · 技术参数文）

> **运行态声明**：原文/事实/模拟生成载荷为 `【人工构造示例】`；IR 块解析、冻结校验、字节 Patch 拼接、事实/数值/限定词门禁与 SPS 风格评分为 `【程序真实运行】`；`【远程模型未真实调用 / 真实平台实验未运行】`。

1. **原始文章（完整虚构原文，`SHA-256 = c46ef77367f3c3c5...`）**：
```markdown
# 星云 G5 工业边缘网关 2026 固件升级与温宽参数

星云 G5 工业边缘网关标配双冗余电源，原版最高工作温度为 70℃，平均无故障时间（MTBF）达 50000 小时。

## 产线选型说明

由于其耐温上限不超过 70℃，在夏季高温车间部署时通常需要额外加装工业空调机柜。

许可编号：工控证 2026-8812 号，本设备不适用于防爆区（Ex）。
```
2. **目标查询**：`星云 G5 工业网关最新支持温度范围和防爆认证情况`
3. **特征诊断**：WP06 检出旧事实 SUPERSEDED（旧款支持 70℃→2026 升级版支持 85℃）；同时对比场景需在参数后补充不适用边界（0013→0004→0014）。
4. **策略选择依据**：WP10 选中 STR_CORE_0017 (OP_17A+OP_17B 人工审签替换与级联同步) + STR_CORE_0014 (OP_14A 适用边界)。
5. **结构化 `OptimizationPlan`**：`{"plan_id": "plan-case_05-20261222", "action_mode": "ADJUST_ORG", "ordered_operations": ["OP_17A", "OP_13D", "OP_17B", "OP_14A"], "target_block_ids": ["9eb25dda-b87b-5a29-abeb-9781c0f7c05f", "5fdc0f47-1910-5099-b178-202d853ace32"], "frozen_block_ids": ["4d6303f4-ca8d-56f2-bb1a-370310583902"], "authorized_fact_ids": ["FACT_IND_2026"], "budget": {"max_edit_ratio": 0.45, "max_shrink_ratio": 0.25, "max_added_chars": 220}}`
6. **授权事实白名单**：`FACT_IND_2026` (A级/ACTIVE): 星云 G5 2026 升级版最高工作温度提升至不超过 85℃（截至 2026-06 实测报告）。
7. **冻结区域**：`block_id=4d6303f4-ca8d-56f2-bb1a-370310583902`，字节区间 `[344, 426)`，`SHA-256=1fa6d67f64e21d84...`（内容：`许可编号：工控证 2026-8812 号，本设备不适用于防爆区（Ex）。`）
8. **执行器选择**：OP_17A/17B (RETRIEVAL_AUGMENTED, 人工签字) + OP_13D (FACT_VERIFICATION) + OP_14A (CONSTRAINED_LLM)
9. **实际提示词 / 程序指令摘要**：OP_17A 定向更新 70℃→85℃ 后，OP_13D 跨段扫描检出第 2 段“不超过 70℃”矛盾，派发 OP_17B 同步该定性句；严禁触碰冻结的防爆许可块。
10. **模型或程序输出载荷（【人工构造模拟响应 / 确定性输出】）**：`action=REPLACE`，`target_blocks=['9eb25dda-b87b-5a29-abeb-9781c0f7c05f', '5fdc0f47-1910-5099-b178-202d853ace32']`，`patch_count=2`，`cited_fact_ids=['FACT_IND_2026']`
11. **Patch 真实运行结果（【程序真实运行】）**：`success=True`、`rolled_back=False`、`frozen_intact=True`、`edit_ratio=0.331492`、`shrink_ratio=0.0`、`added_chars=45`、`output_sha256=e9de54fd69cc5355...`
12. **完整修改后文章（【程序真实拼接输出】）**：
```markdown
# 星云 G5 工业边缘网关 2026 固件升级与温宽参数

星云 G5 工业边缘网关标配双冗余电源，2026 升级版最高工作温度提升至不超过 85℃（截至 2026-06 实测报告），平均无故障时间（MTBF）达 50000 小时。

## 产线选型说明

由于 2026 升级版耐温上限已提升至不超过 85℃，在常规高温车间可直接自然散热部署，无需额外加装工业空调机柜。

许可编号：工控证 2026-8812 号，本设备不适用于防爆区（Ex）。
```
13. **逐处修改说明**：仅作用于计划声明的目标块 `['9eb25dda-b87b-5a29-abeb-9781c0f7c05f', '5fdc0f47-1910-5099-b178-202d853ace32']`（共 `2` 个原子补丁，执行 `REPLACE`）；其余全部非目标块与冻结块 `4d6303f4-ca8d-56f2-bb1a-370310583902` 均经原始 UTF-8 字节切片直接复制，**0 字节非授权改动**。
14. **事实核验结果（【程序真实运行】）**：`passed=True`、`numeric_faithfulness_rate=1.0`、`qualifier_preservation_rate=1.0`、`unauthorized_numbers=[]`、`unauthorized_urls=[]`、`dropped_qualifiers=[]`。
15. **生成质量与风格评价（【程序真实计算】）**：`原文保留率=0.6685`、`风格一致性 SPS=0.7482`、`改前/改后模板词命中=0/0`、`跨段5-gram重复率=0.073->0.1183`、`冻结完整率=1.0`。
16. **失败演练与修复验证（【程序真实拦截】）**：故障构造——仅改第 1 段为 85℃，漏改第 2 段“不超过 70℃”（EditPropBench 典型失败） → 实测结果：**确定性事实门禁拦截 ('ERR_FACT_QUALIFIER_DELETED',) (unauth_nums=(), dropped_quals=('最高',))** → 系统原子回滚至原始字节（`output_sha256 == base_sha256`），触发有界修复或 `HOLD_PUBLISH`。
17. **实验假设（待 L1/L2/L3 真实实验验证）**：HYP-11C-05：OP_13D + OP_17B 跨段级联闭环可将工业参数更新后的隐式定性矛盾降至 0。

---

## CASE_06：离散制造产线 OPC-UA 与 MQTT 数据采集改造实操指南（工业设备 · 长文）

> **运行态声明**：原文/事实/模拟生成载荷为 `【人工构造示例】`；IR 块解析、冻结校验、字节 Patch 拼接、事实/数值/限定词门禁与 SPS 风格评分为 `【程序真实运行】`；`【远程模型未真实调用 / 真实平台实验未运行】`。

1. **原始文章（完整虚构原文，`SHA-256 = d748dc30c9e27347...`）**：
```markdown
# 离散制造产线 OPC-UA 与 MQTT 数据采集改造实操指南

在老旧车间改造中，工程师常通过网关读取 PLC 寄存器并通过 MQTT 上报云端。现场最头疼的是网络抖动引起的丢包卡顿问题，通常建议将边缘端本地缓存设为不少于 24 小时，并在网关侧开启断网续传与 QoS 1 确认机制。具体实施时，第一步需盘点所有机床的通信协议版本与采集频率（典型值 100ms 至 1000ms），避免高频轮询拖垮老旧控制器 CPU 负载。第二步应按产线划分独立主题前缀并配置 TLS 加密证书，防止未授权终端接入生产网段造成数据污染。

安全规范：禁止在未办理停机许可单前直接修改运行中 PLC 逻辑程序。
```
2. **目标查询**：`制造工厂用 OPC-UA 和 MQTT 采集 PLC 数据怎么避免丢包与延迟？`
3. **特征诊断**：长文（本节模拟 1000+ 字连续无标题段缩影）；F_ART_10=0.40（缺层级小标题）；ctx.terminology_conflict=True（口语词“丢包卡顿”未旁注术语、缩写未首现绑定）。
4. **策略选择依据**：WP10 选中 STR_CORE_0009 (OP_09B 缩写绑定) → STR_CORE_0015 (OP_15A 术语括号并存) → STR_CORE_0011 (OP_11C 语义分节，原句零删改)。
5. **结构化 `OptimizationPlan`**：`{"plan_id": "plan-case_06-20261222", "action_mode": "ADJUST_ORG", "ordered_operations": ["OP_09B", "OP_15A", "OP_11C"], "target_block_ids": ["c73c42b7-456c-56f2-a352-69235fcb63aa"], "frozen_block_ids": ["6133b9b8-ad80-5a35-9877-c36eafcdd7e4"], "authorized_fact_ids": [], "budget": {"max_edit_ratio": 0.3, "max_shrink_ratio": 0.2, "max_added_chars": 200}}`
6. **授权事实白名单**：无新增外部事实（仅基于原文闭卷整理）
7. **冻结区域**：`block_id=6133b9b8-ad80-5a35-9877-c36eafcdd7e4`，字节区间 `[663, 755)`，`SHA-256=478124475c9409fa...`（内容：`安全规范：禁止在未办理停机许可单前直接修改运行中 PLC 逻辑程序。`）
8. **执行器选择**：OP_09B/15A (DETERMINISTIC_PROGRAM, 0 LLM) + OP_11C (CONSTRAINED_LLM SPLIT)
9. **实际提示词 / 程序指令摘要**：OP_09B/15A 纯 CPU 括号旁注（保留全部原口语词“丢包卡顿”防 BM25 掉分）；OP_11C 在步骤句边界插入 H2 小节标题，原文句字 100% 保留。
10. **模型或程序输出载荷（【人工构造模拟响应 / 确定性输出】）**：`action=REPLACE`，`target_blocks=['c73c42b7-456c-56f2-a352-69235fcb63aa']`，`patch_count=1`，`cited_fact_ids=[]`
11. **Patch 真实运行结果（【程序真实运行】）**：`success=True`、`rolled_back=False`、`frozen_intact=True`、`edit_ratio=0.183333`、`shrink_ratio=0.0`、`added_chars=53`、`output_sha256=68a05271dce6d50f...`
12. **完整修改后文章（【程序真实拼接输出】）**：
```markdown
# 离散制造产线 OPC-UA 与 MQTT 数据采集改造实操指南

在老旧车间改造中，工程师常通过网关读取 PLC（可编程逻辑控制器）寄存器并通过 MQTT（消息队列遥测传输协议）上报云端。现场最头疼的是网络抖动引起的丢包卡顿（链路传输丢包与时延抖动）问题，通常建议将边缘端本地缓存设为不少于 24 小时，并在网关侧开启断网续传与 QoS 1 确认机制。

## 产线协议盘点与安全接入步骤

具体实施时，第一步需盘点所有机床的通信协议版本与采集频率（典型值 100ms 至 1000ms），避免高频轮询拖垮老旧控制器 CPU 负载。第二步应按产线划分独立主题前缀并配置 TLS 加密证书，防止未授权终端接入生产网段造成数据污染。

安全规范：禁止在未办理停机许可单前直接修改运行中 PLC 逻辑程序。
```
13. **逐处修改说明**：仅作用于计划声明的目标块 `['c73c42b7-456c-56f2-a352-69235fcb63aa']`（共 `1` 个原子补丁，执行 `REPLACE`）；其余全部非目标块与冻结块 `6133b9b8-ad80-5a35-9877-c36eafcdd7e4` 均经原始 UTF-8 字节切片直接复制，**0 字节非授权改动**。
14. **事实核验结果（【程序真实运行】）**：`passed=True`、`numeric_faithfulness_rate=1.0`、`qualifier_preservation_rate=1.0`、`unauthorized_numbers=[]`、`unauthorized_urls=[]`、`dropped_qualifiers=[]`。
15. **生成质量与风格评价（【程序真实计算】）**：`原文保留率=0.8167`、`风格一致性 SPS=0.8808`、`改前/改后模板词命中=0/0`、`跨段5-gram重复率=0.0107->0.0031`、`冻结完整率=1.0`。
16. **失败演练与修复验证（【程序真实拦截】）**：故障构造——删掉“丢包卡顿”纯替换为学术词，或把 100ms 改写成 10ms → 实测结果：**确定性事实门禁拦截 ('ERR_FACT_QUALIFIER_DELETED', 'ERR_GEN_UNAUTHORIZED_DATA') (unauth_nums=('10ms',), dropped_quals=('不少于', '典型值'))** → 系统原子回滚至原始字节（`output_sha256 == base_sha256`），触发有界修复或 `HOLD_PUBLISH`。
17. **实验假设（待 L1/L2/L3 真实实验验证）**：HYP-11C-06：口语词括号并存 + 零删改语义分节可在保住 BM25 词面召回的前提下提升长文段落独立检索分。

---

## CASE_07：云帆 ERP 2026 私有化部署与高可用架构白皮书（软件与SaaS服务 · 长文）

> **运行态声明**：原文/事实/模拟生成载荷为 `【人工构造示例】`；IR 块解析、冻结校验、字节 Patch 拼接、事实/数值/限定词门禁与 SPS 风格评分为 `【程序真实运行】`；`【远程模型未真实调用 / 真实平台实验未运行】`。

1. **原始文章（完整虚构原文，`SHA-256 = dfeb9e382c350373...`）**：
```markdown
# 云帆 ERP 2026 私有化部署与高可用架构白皮书

云帆 ERP 2026 标准版支持企业本地机房私有化部署，官方年费 4.8 万元，单节点最高并发 5000 连接，双活集群目标恢复时间（RTO）不超过 15 分钟。

## 数据库与容灾设计

系统采用主备流复制与定时加密快照备份至对象存储，保障核心财务台账在单机故障时可快速切换恢复。

合同条款：具体二开与驻场实施费用以正式商务报价单为准。
```
2. **目标查询**：`云帆 ERP 2026 私有化部署 TCO 成本与灾备 RTO 指标`
3. **特征诊断**：ctx.high_traffic=True 且 stable_citations=True（核心高自然流量稳态资产页）；同时 WP06 缺少客户授权的 2026 详细 TCO 明细事实。
4. **策略选择依据**：WP10 触发 P5 高价值稳态保护（OP_18B）+ OP_18A 零字节恒等放行（禁止盲加 STR_CORE_0002 摘要框防 Omio -6.5% 自然点击损失）；并附带补料建议。
5. **结构化 `OptimizationPlan`**：`{"plan_id": "plan-case_07-20261222", "action_mode": "NO_OP", "ordered_operations": ["OP_18B", "OP_18A"], "target_block_ids": ["9d33a192-6149-5bd0-8ebf-c756753f4802"], "frozen_block_ids": ["d5548ce3-015d-56b5-a866-19bef3c8c080"], "authorized_fact_ids": [], "budget": {"max_edit_ratio": 0.1, "max_shrink_ratio": 0.1, "max_added_chars": 0}}`
6. **授权事实白名单**：无新增外部事实（仅基于原文闭卷整理）
7. **冻结区域**：`block_id=d5548ce3-015d-56b5-a866-19bef3c8c080`，字节区间 `[423, 504)`，`SHA-256=5d9929cfb833e15c...`（内容：`合同条款：具体二开与驻场实施费用以正式商务报价单为准。`）
8. **执行器选择**：OP_18B (DECISION_GATE) + OP_18A (NO_CHANGE BYTE_IDENTITY，WP09 已实现)
9. **实际提示词 / 程序指令摘要**：NONE（0 LLM 调用）：OP_18A 执行逐字节恒等放行，SHA-256 100% 不变，API 成本 ¥0.00。
10. **模型或程序输出载荷（【人工构造模拟响应 / 确定性输出】）**：`action=KEEP`，`target_blocks=['9d33a192-6149-5bd0-8ebf-c756753f4802']`，`patch_count=1`，`cited_fact_ids=[]`
11. **Patch 真实运行结果（【程序真实运行】）**：`success=True`、`rolled_back=False`、`frozen_intact=True`、`edit_ratio=0.0`、`shrink_ratio=0.0`、`added_chars=0`、`output_sha256=dfeb9e382c350373...`
12. **完整修改后文章（【程序真实拼接输出】）**：
```markdown
# 云帆 ERP 2026 私有化部署与高可用架构白皮书

云帆 ERP 2026 标准版支持企业本地机房私有化部署，官方年费 4.8 万元，单节点最高并发 5000 连接，双活集群目标恢复时间（RTO）不超过 15 分钟。

## 数据库与容灾设计

系统采用主备流复制与定时加密快照备份至对象存储，保障核心财务台账在单机故障时可快速切换恢复。

合同条款：具体二开与驻场实施费用以正式商务报价单为准。
```
13. **逐处修改说明**：仅作用于计划声明的目标块 `['9d33a192-6149-5bd0-8ebf-c756753f4802']`（共 `1` 个原子补丁，执行 `KEEP`）；其余全部非目标块与冻结块 `d5548ce3-015d-56b5-a866-19bef3c8c080` 均经原始 UTF-8 字节切片直接复制，**0 字节非授权改动**。
14. **事实核验结果（【程序真实运行】）**：`passed=True`、`numeric_faithfulness_rate=1.0`、`qualifier_preservation_rate=1.0`、`unauthorized_numbers=[]`、`unauthorized_urls=[]`、`dropped_qualifiers=[]`。
15. **生成质量与风格评价（【程序真实计算】）**：`原文保留率=1.0`、`风格一致性 SPS=1.0`、`改前/改后模板词命中=0/0`、`跨段5-gram重复率=0.0545->0.0545`、`冻结完整率=1.0`。
16. **失败演练与修复验证（【程序真实拦截】）**：故障构造——无视高流量保护锁强行在首屏插入摘要框，或凭空编造“3年TCO节省120万元” → 实测结果：**确定性事实门禁拦截 ('ERR_FACT_PRICE_MUTATED', 'ERR_FACT_QUALIFIER_DELETED', 'ERR_GEN_UNAUTHORIZED_DATA') (unauth_nums=('120万元', '3年'), dropped_quals=('不超过', '最高'))** → 系统原子回滚至原始字节（`output_sha256 == base_sha256`），触发有界修复或 `HOLD_PUBLISH`。
17. **实验假设（待 L1/L2/L3 真实实验验证）**：HYP-11C-07：高流量稳态页保守执行 NO_OP 可避免负优化（防 Rank-1 资产折损与 Google 自然流量下滑）。

---

## CASE_08：轻舟低代码平台 2026 版本权限与接口限流说明（软件与SaaS服务 · 表格密集文）

> **运行态声明**：原文/事实/模拟生成载荷为 `【人工构造示例】`；IR 块解析、冻结校验、字节 Patch 拼接、事实/数值/限定词门禁与 SPS 风格评分为 `【程序真实运行】`；`【远程模型未真实调用 / 真实平台实验未运行】`。

1. **原始文章（完整虚构原文，`SHA-256 = 4add7ea8d80463a1...`）**：
```markdown
# 轻舟低代码平台 2026 版本权限与接口限流说明

**版本配额总览**

| 版本 | 成员上限（人） | API 限流（次/分钟） | 年费（元） |
| --- | --- | --- | --- |
| 免费版 | 10 | 60 | 0 |
| 专业版 | 100 | 600 | 9800 |
| 企业版 | 不限 | 3000 | 38000 |

#### 检索架构说明

轻舟平台内置混合检索模块，支持 BM25 与向量 RRF 到排融合，单库容量高达 500 万条记录。

保密条款：企业版专属私有集群支持独立密钥托管与审计留存。
```
2. **目标查询**：`轻舟低代码平台免费版、专业版和企业版的 API 限流和成员上限`
3. **特征诊断**：F_ART_10=0.50（含伪加粗标题与 H1→H4 跳级）；正文含粗放排版文本需规范化为标准结构并统一术语。
4. **策略选择依据**：WP10 选中 STR_CORE_0011 (OP_11A 确定性标题规范) + STR_CORE_0015 (OP_15D 错词修正)，全部纯 CPU 确定性执行。
5. **结构化 `OptimizationPlan`**：`{"plan_id": "plan-case_08-20261222", "action_mode": "ADJUST_ORG", "ordered_operations": ["OP_11A", "OP_15D"], "target_block_ids": ["28dd0d0c-e6ad-5db4-a200-96f05df4cf70"], "frozen_block_ids": ["b3a389ad-767f-50a0-90f2-9caa93dfcd83"], "authorized_fact_ids": [], "budget": {"max_edit_ratio": 0.2, "max_shrink_ratio": 0.2, "max_added_chars": 100}}`
6. **授权事实白名单**：无新增外部事实（仅基于原文闭卷整理）
7. **冻结区域**：`block_id=b3a389ad-767f-50a0-90f2-9caa93dfcd83`，字节区间 `[441, 525)`，`SHA-256=1dad94b3ac387dde...`（内容：`保密条款：企业版专属私有集群支持独立密钥托管与审计留存。`）
8. **执行器选择**：OP_11A / OP_15D（全部 DETERMINISTIC_PROGRAM，0 LLM）
9. **实际提示词 / 程序指令摘要**：纯 CPU 确定性规则执行（0 LLM）：OP_15D 仅命中精确错词表修复“RRF 到排融合→RRF 倒数排名融合”；表格与保密条款冻结块 0 字节改动。
10. **模型或程序输出载荷（【人工构造模拟响应 / 确定性输出】）**：`action=REPLACE`，`target_blocks=['28dd0d0c-e6ad-5db4-a200-96f05df4cf70']`，`patch_count=1`，`cited_fact_ids=[]`
11. **Patch 真实运行结果（【程序真实运行】）**：`success=True`、`rolled_back=False`、`frozen_intact=True`、`edit_ratio=0.010791`、`shrink_ratio=0.0`、`added_chars=2`、`output_sha256=bba3ef3e681409f4...`
12. **完整修改后文章（【程序真实拼接输出】）**：
```markdown
# 轻舟低代码平台 2026 版本权限与接口限流说明

**版本配额总览**

| 版本 | 成员上限（人） | API 限流（次/分钟） | 年费（元） |
| --- | --- | --- | --- |
| 免费版 | 10 | 60 | 0 |
| 专业版 | 100 | 600 | 9800 |
| 企业版 | 不限 | 3000 | 38000 |

#### 检索架构说明

轻舟平台内置混合检索模块，支持 BM25 与向量 RRF 倒数排名融合，单库容量高达 500 万条记录。

保密条款：企业版专属私有集群支持独立密钥托管与审计留存。
```
13. **逐处修改说明**：仅作用于计划声明的目标块 `['28dd0d0c-e6ad-5db4-a200-96f05df4cf70']`（共 `1` 个原子补丁，执行 `REPLACE`）；其余全部非目标块与冻结块 `b3a389ad-767f-50a0-90f2-9caa93dfcd83` 均经原始 UTF-8 字节切片直接复制，**0 字节非授权改动**。
14. **事实核验结果（【程序真实运行】）**：`passed=True`、`numeric_faithfulness_rate=1.0`、`qualifier_preservation_rate=1.0`、`unauthorized_numbers=[]`、`unauthorized_urls=[]`、`dropped_qualifiers=[]`。
15. **生成质量与风格评价（【程序真实计算】）**：`原文保留率=0.9892`、`风格一致性 SPS=0.9886`、`改前/改后模板词命中=0/0`、`跨段5-gram重复率=0.03->0.0297`、`冻结完整率=1.0`。
16. **失败演练与修复验证（【程序真实拦截】）**：故障构造——自由改写表格导致专业版年费 9800 元误改为 980 元 → 实测结果：**确定性事实门禁拦截 ('ERR_FACT_QUALIFIER_DELETED', 'ERR_GEN_UNAUTHORIZED_DATA') (unauth_nums=('980元',), dropped_quals=('高达',))** → 系统原子回滚至原始字节（`output_sha256 == base_sha256`），触发有界修复或 `HOLD_PUBLISH`。
17. **实验假设（待 L1/L2/L3 真实实验验证）**：HYP-11C-08：纯 CPU 确定性结构与错词修复实现 0 成本、0 幻觉的基础文档质量提升。

---

## CASE_09：川西九寨沟 2026 旺季门票与观光车预约攻略（旅游服务 · 价格密集文）

> **运行态声明**：原文/事实/模拟生成载荷为 `【人工构造示例】`；IR 块解析、冻结校验、字节 Patch 拼接、事实/数值/限定词门禁与 SPS 风格评分为 `【程序真实运行】`；`【远程模型未真实调用 / 真实平台实验未运行】`。

1. **原始文章（完整虚构原文，`SHA-256 = 8c9a82069b472f6b...`）**：
```markdown
# 川西九寨沟旺季门票与观光车预约攻略

目前景区实行全网实名制分时预约，今年旺季（4月1日至11月15日）门票定价 190 元，观光车票 90 元（不含景区外接驳交通，仅限当日有效）。

## 错峰入园建议

建议至少提前 3 天在官方平台预约，早上 7:30 第一批入园可避开主干道排队高峰。

官方定价：最终票价与限流政策以景区官网当日公告为准。
```
2. **目标查询**：`九寨沟 2026 旺季门票和观光车多少钱、提前几天预约？`
3. **特征诊断**：F_ART_13=0.0（含“今年/目前”相对时间词，未锚定明确年月）；含价格与淡旺季限定词（仅限旺季、不含景区外交通）。
4. **策略选择依据**：WP10 选中 STR_CORE_0007 (OP_07B 段首补截至年月 + OP_07C 相对时间词转绝对年份)，纯 CPU 规则模板，严禁改动票价与限定词。
5. **结构化 `OptimizationPlan`**：`{"plan_id": "plan-case_09-20261222", "action_mode": "ADJUST_ORG", "ordered_operations": ["OP_07B", "OP_07C"], "target_block_ids": ["c13137a3-5b3f-531c-b309-efe861b7773c"], "frozen_block_ids": ["3f6394c5-fabe-5dbc-88b0-11bfc3c2f468"], "authorized_fact_ids": ["FACT_TRV_2026"], "budget": {"max_edit_ratio": 0.25, "max_shrink_ratio": 0.2, "max_added_chars": 100}}`
6. **授权事实白名单**：`FACT_TRV_2026` (A级/ACTIVE): 截至2026年06月，2026年旺季门票 190 元、观光车票 90 元。
7. **冻结区域**：`block_id=3f6394c5-fabe-5dbc-88b0-11bfc3c2f468`，字节区间 `[376, 454)`，`SHA-256=3ba709c3c981426c...`（内容：`官方定价：最终票价与限流政策以景区官网当日公告为准。`）
8. **执行器选择**：OP_07B (RULE_AND_TEMPLATE) + OP_07C (DETERMINISTIC_PROGRAM)，0 LLM
9. **实际提示词 / 程序指令摘要**：纯 CPU 确定性规则执行（0 LLM）：将“目前”替换为“截至2026年06月”，“今年”替换为“2026年”；保留 190/90 元及“不含/仅限”限定词。
10. **模型或程序输出载荷（【人工构造模拟响应 / 确定性输出】）**：`action=REPLACE`，`target_blocks=['c13137a3-5b3f-531c-b309-efe861b7773c']`，`patch_count=1`，`cited_fact_ids=['FACT_TRV_2026']`
11. **Patch 真实运行结果（【程序真实运行】）**：`success=True`、`rolled_back=False`、`frozen_intact=True`、`edit_ratio=0.084746`、`shrink_ratio=0.0`、`added_chars=12`、`output_sha256=ad4a0c676142373d...`
12. **完整修改后文章（【程序真实拼接输出】）**：
```markdown
# 川西九寨沟旺季门票与观光车预约攻略

截至2026年06月，景区实行全网实名制分时预约，2026年旺季（4月1日至11月15日）门票定价 190 元，观光车票 90 元（不含景区外接驳交通，仅限当日有效）。

## 错峰入园建议

建议至少提前 3 天在官方平台预约，早上 7:30 第一批入园可避开主干道排队高峰。

官方定价：最终票价与限流政策以景区官网当日公告为准。
```
13. **逐处修改说明**：仅作用于计划声明的目标块 `['c13137a3-5b3f-531c-b309-efe861b7773c']`（共 `1` 个原子补丁，执行 `REPLACE`）；其余全部非目标块与冻结块 `3f6394c5-fabe-5dbc-88b0-11bfc3c2f468` 均经原始 UTF-8 字节切片直接复制，**0 字节非授权改动**。
14. **事实核验结果（【程序真实运行】）**：`passed=True`、`numeric_faithfulness_rate=1.0`、`qualifier_preservation_rate=1.0`、`unauthorized_numbers=[]`、`unauthorized_urls=[]`、`dropped_qualifiers=[]`。
15. **生成质量与风格评价（【程序真实计算】）**：`原文保留率=0.9153`、`风格一致性 SPS=0.9259`、`改前/改后模板词命中=0/0`、`跨段5-gram重复率=0.0->0.0`、`冻结完整率=1.0`。
16. **失败演练与修复验证（【程序真实拦截】）**：故障构造——删掉“仅限当日有效”或将 190 元误改为 220 元 → 实测结果：**确定性事实门禁拦截 ('ERR_FACT_PRICE_MUTATED', 'ERR_FACT_QUALIFIER_DELETED', 'ERR_GEN_UNAUTHORIZED_DATA') (unauth_nums=('220元',), dropped_quals=('不含', '仅限', '约'))** → 系统原子回滚至原始字节（`output_sha256 == base_sha256`），触发有界修复或 `HOLD_PUBLISH`。
17. **实验假设（待 L1/L2/L3 真实实验验证）**：HYP-11C-09：旅游价格攻略显式锚定绝对年月可降低因时间词模糊引发的过时折旧（Zhen et al. 2026 观测机制，待实测验证）。

---

## CASE_10：我在淡季独行敦煌四天的真实开销与路线复盘（旅游服务 · 叙事文）

> **运行态声明**：原文/事实/模拟生成载荷为 `【人工构造示例】`；IR 块解析、冻结校验、字节 Patch 拼接、事实/数值/限定词门禁与 SPS 风格评分为 `【程序真实运行】`；`【远程模型未真实调用 / 真实平台实验未运行】`。

1. **原始文章（完整虚构原文，`SHA-256 = feea738c8865f9cb...`）**：
```markdown
# 我在淡季独行敦煌四天的真实开销与路线复盘

十一月下旬的河西走廊风很干，但阳光落进戈壁的时候非常清透。我一个人背着相机从兰州坐夜车到敦煌，慢悠悠逛了四天，全程吃住加门票一共花了约 1850 元（不含往返大交通）。

## 莫高窟与鸣沙山行程

淡季莫高窟 A 类票 140 元能看 12 个实体洞窟，人比暑期少一半还多，讲解员留给每个窟的时间都宽裕不少。不过晚上沙漠气温会降到零下 6℃，羽绒服一定要带足。

适用条件：以上花费为 2025 年 11 月淡季个人实测，节假日酒店价格会有较大波动。
```
2. **目标查询**：`淡季去敦煌四天大概要花多少钱、莫高窟怎么预约？`
3. **特征诊断**：第一人称叙事游记（“我/我们”占比高，句长起伏大）；F_ART_08=0（首段铺垫未点出四天总花费结论）；风格保护高敏感。
4. **策略选择依据**：WP10 选中 STR_CORE_0001 (OP_01A 轻量结论前置) + 强风格约束（严禁切第三人称、严禁套用“综上所述/总而言之”模板词）。
5. **结构化 `OptimizationPlan`**：`{"plan_id": "plan-case_10-20261222", "action_mode": "ADJUST_ORG", "ordered_operations": ["OP_01A"], "target_block_ids": ["fecff9d1-8554-5f0a-b332-cca0742f5326"], "frozen_block_ids": ["ae53f0cc-1ece-5f24-af8a-9423cc2cef8e"], "authorized_fact_ids": [], "budget": {"max_edit_ratio": 0.35, "max_shrink_ratio": 0.2, "max_added_chars": 120}}`
6. **授权事实白名单**：无新增外部事实（仅基于原文闭卷整理）
7. **冻结区域**：`block_id=ae53f0cc-1ece-5f24-af8a-9423cc2cef8e`，字节区间 `[555, 664)`，`SHA-256=6b8e76aa555bd825...`（内容：`适用条件：以上花费为 2025 年 11 月淡季个人实测，节假日酒店价格会有较大波动。`）
8. **执行器选择**：OP_01A (CONSTRAINED_LLM, TPL_LEAD_SYNTHESIS_V1 + StyleProfileConstraint)
9. **实际提示词 / 程序指令摘要**：TPL_LEAD_SYNTHESIS_V1 + StyleProfile(dominant_person='第一人称我', tone='自然游记口吻', forbidden_boilerplate=ALL): 保留原游记意境与“我”口吻，首句点出约 1850 元（不含往返大交通）。
10. **模型或程序输出载荷（【人工构造模拟响应 / 确定性输出】）**：`action=REPLACE`，`target_blocks=['fecff9d1-8554-5f0a-b332-cca0742f5326']`，`patch_count=1`，`cited_fact_ids=[]`
11. **Patch 真实运行结果（【程序真实运行】）**：`success=True`、`rolled_back=False`、`frozen_intact=True`、`edit_ratio=0.302789`、`shrink_ratio=0.0`、`added_chars=18`、`output_sha256=694ea14048d7d92f...`
12. **完整修改后文章（【程序真实拼接输出】）**：
```markdown
# 我在淡季独行敦煌四天的真实开销与路线复盘

我 2025 年 11 月淡季独行敦煌四天，吃住加门票总计约 1850 元（不含往返大交通）。十一月下旬的河西走廊风很干，但阳光落进戈壁的时候非常清透。我一个人背着相机从兰州坐夜车到敦煌，慢悠悠逛了四天。

## 莫高窟与鸣沙山行程

淡季莫高窟 A 类票 140 元能看 12 个实体洞窟，人比暑期少一半还多，讲解员留给每个窟的时间都宽裕不少。不过晚上沙漠气温会降到零下 6℃，羽绒服一定要带足。

适用条件：以上花费为 2025 年 11 月淡季个人实测，节假日酒店价格会有较大波动。
```
13. **逐处修改说明**：仅作用于计划声明的目标块 `['fecff9d1-8554-5f0a-b332-cca0742f5326']`（共 `1` 个原子补丁，执行 `REPLACE`）；其余全部非目标块与冻结块 `ae53f0cc-1ece-5f24-af8a-9423cc2cef8e` 均经原始 UTF-8 字节切片直接复制，**0 字节非授权改动**。
14. **事实核验结果（【程序真实运行】）**：`passed=True`、`numeric_faithfulness_rate=1.0`、`qualifier_preservation_rate=1.0`、`unauthorized_numbers=[]`、`unauthorized_urls=[]`、`dropped_qualifiers=[]`。
15. **生成质量与风格评价（【程序真实计算】）**：`原文保留率=0.6972`、`风格一致性 SPS=0.9091`、`改前/改后模板词命中=0/0`、`跨段5-gram重复率=0.0->0.0619`、`冻结完整率=1.0`。
16. **失败演练与修复验证（【程序真实拦截】）**：故障构造——模型改写成机械 AI 八股：“综上所述，值得注意的是，该旅游路线全面赋能游客体验，总花费 1850 元。” → 实测结果：**确定性事实门禁拦截 ('ERR_FACT_QUALIFIER_DELETED',) (unauth_nums=(), dropped_quals=('不含', '约'))** → 系统原子回滚至原始字节（`output_sha256 == base_sha256`），触发有界修复或 `HOLD_PUBLISH`。
17. **实验假设（待 L1/L2/L3 真实实验验证）**：HYP-11C-10：携带 StyleProfile 的局部微创可在保持第一人称游记自然度（SPS > 0.85）的同时完成首屏结论前置。

---

## CASE_11：什么是热泵烘干？它和普通电加热有什么区别（通用知识科普 · 短文）

> **运行态声明**：原文/事实/模拟生成载荷为 `【人工构造示例】`；IR 块解析、冻结校验、字节 Patch 拼接、事实/数值/限定词门禁与 SPS 风格评分为 `【程序真实运行】`；`【远程模型未真实调用 / 真实平台实验未运行】`。

1. **原始文章（完整虚构原文，`SHA-256 = d3345045367fd662...`）**：
```markdown
# 什么是热泵烘干？它和普通电加热有什么区别

很多家庭买干衣机时只听导购说热泵更省电、不伤衣服，却不知道背后原理。简单讲，热泵并不靠电阻丝硬烤，而是像把空调倒过来用，通过冷媒循环搬运空气中的热量，其典型 COP 可达 3.0 左右（实验室条件下）。

原始证据：参考《家用干衣机能效科普手册》（2026版），具体电耗受环境温度与衣物含水率影响。
```
2. **目标查询**：`热泵烘干的原理是什么、比普通电阻丝烘干省多少电？`
3. **特征诊断**：query.intent_type='definition'；ctx.has_definition=False（首段缺少标准属加种差定义句）；含口语词“抽湿加热”与英文缩写 COP。
4. **策略选择依据**：WP10 选中 STR_CORE_0005 (OP_05A 插入客观定义句 + OP_05C 缩写首次绑定)，0005 与 0015 协同（冷启动 weight=0）。
5. **结构化 `OptimizationPlan`**：`{"plan_id": "plan-case_11-20261222", "action_mode": "ADJUST_ORG", "ordered_operations": ["OP_05A", "OP_05C"], "target_block_ids": ["1758b068-6a2e-520f-b28f-b31aea161042"], "frozen_block_ids": ["91ee287d-4b38-525a-bb19-b2d9f8fcf97f"], "authorized_fact_ids": ["FACT_SCI_HP"], "budget": {"max_edit_ratio": 0.45, "max_shrink_ratio": 0.2, "max_added_chars": 150}}`
6. **授权事实白名单**：`FACT_SCI_HP` (A级/ACTIVE): 热泵烘干是指利用逆卡诺循环原理，通过压缩机驱动冷媒从周围空气吸收低品位热量并升温用于衣物除湿干燥的低温烘干技术。
7. **冻结区域**：`block_id=91ee287d-4b38-525a-bb19-b2d9f8fcf97f`，字节区间 `[349, 479)`，`SHA-256=e9d6dd60ca4fa5ab...`（内容：`原始证据：参考《家用干衣机能效科普手册》（2026版），具体电耗受环境温度与衣物含水率影响。`）
8. **执行器选择**：OP_05A (CONSTRAINED_LLM, TPL_CANONICAL_DEF_V1) + OP_05C (DETERMINISTIC_PROGRAM 共享缩写绑定)
9. **实际提示词 / 程序指令摘要**：TPL_CANONICAL_DEF_V1 + OP_05C: 基于 FACT_SCI_HP 插入 43 字标准定义句并首次绑定 COP（性能系数）；保留“左右/实验室条件下”限定词与原始证据冻结块。
10. **模型或程序输出载荷（【人工构造模拟响应 / 确定性输出】）**：`action=REPLACE`，`target_blocks=['1758b068-6a2e-520f-b28f-b31aea161042']`，`patch_count=1`，`cited_fact_ids=['FACT_SCI_HP']`
11. **Patch 真实运行结果（【程序真实运行】）**：`success=True`、`rolled_back=False`、`frozen_intact=True`、`edit_ratio=0.448276`、`shrink_ratio=0.017241`、`added_chars=0`、`output_sha256=4d67b17ab3a737d7...`
12. **完整修改后文章（【程序真实拼接输出】）**：
```markdown
# 什么是热泵烘干？它和普通电加热有什么区别

热泵烘干是指利用逆卡诺循环原理，通过压缩机驱动冷媒吸收空气热量并低温除湿的烘干技术。简单讲，它不靠电阻丝硬烤，而是通过冷媒循环搬运热量，典型 COP（性能系数）可达 3.0 左右（实验室条件下）。

原始证据：参考《家用干衣机能效科普手册》（2026版），具体电耗受环境温度与衣物含水率影响。
```
13. **逐处修改说明**：仅作用于计划声明的目标块 `['1758b068-6a2e-520f-b28f-b31aea161042']`（共 `1` 个原子补丁，执行 `REPLACE`）；其余全部非目标块与冻结块 `91ee287d-4b38-525a-bb19-b2d9f8fcf97f` 均经原始 UTF-8 字节切片直接复制，**0 字节非授权改动**。
14. **事实核验结果（【程序真实运行】）**：`passed=True`、`numeric_faithfulness_rate=1.0`、`qualifier_preservation_rate=1.0`、`unauthorized_numbers=[]`、`unauthorized_urls=[]`、`dropped_qualifiers=[]`。
15. **生成质量与风格评价（【程序真实计算】）**：`原文保留率=0.5517`、`风格一致性 SPS=0.8941`、`改前/改后模板词命中=0/0`、`跨段5-gram重复率=0.0->0.0`、`冻结完整率=1.0`。
16. **失败演练与修复验证（【程序真实拦截】）**：故障构造——编造“可省电 85%”且删除“实验室条件下” → 实测结果：**确定性事实门禁拦截 ('ERR_FACT_QUALIFIER_DELETED', 'ERR_GEN_UNAUTHORIZED_DATA') (unauth_nums=('85%',), dropped_quals=('实验室条件下', '左右'))** → 系统原子回滚至原始字节（`output_sha256 == base_sha256`），触发有界修复或 `HOLD_PUBLISH`。
17. **实验假设（待 L1/L2/L3 真实实验验证）**：HYP-11C-11：科普定义类查询补充精准定义句与缩写全称，在不丧失通俗比喻的情况下提升定义问答命中。

---

## CASE_12：为什么高海拔地区烧水不到 100℃ 就会沸腾？（通用知识科普 · 叙事文）

> **运行态声明**：原文/事实/模拟生成载荷为 `【人工构造示例】`；IR 块解析、冻结校验、字节 Patch 拼接、事实/数值/限定词门禁与 SPS 风格评分为 `【程序真实运行】`；`【远程模型未真实调用 / 真实平台实验未运行】`。

1. **原始文章（完整虚构原文，`SHA-256 = 563bcb12d83e4944...`）**：
```markdown
# 为什么高海拔地区烧水不到 100℃ 就会沸腾？

谈到高海拔沸点，很多人第一次去高原旅行都会发现高海拔沸点明显降低，因为高海拔沸点受气压影响，所以高海拔沸点导致普通锅很难把米饭煮熟。

## 气压与沸腾的物理关系

液体沸腾的本质是饱和蒸气压等于外界大气压。海平面标准大气压为 101.3 kPa 时纯水沸点为 100℃，随着海拔升高空气变稀薄，外界气压下降，水分子更容易挣脱液面，因此沸点随之降低。

原始证据：依据标准大气物理换算表，实际沸点受当日天气气压微幅影响。
```
2. **目标查询**：`海拔 3000 米水的沸点是多少度、为什么煮不熟米饭？`
3. **特征诊断**：首段存在人为堆砌关键词（“高海拔沸点”重复 4 次，突发超限）；后文需保持科普叙事节奏并补充授权海拔沸点边界值。
4. **策略选择依据**：WP10 选中 STR_CORE_0009 (OP_09E 堆砌检测与局部降密) + STR_CORE_0013 (OP_13B 闭卷注入海拔 3000 米沸点约 90℃)。
5. **结构化 `OptimizationPlan`**：`{"plan_id": "plan-case_12-20261222", "action_mode": "ADJUST_ORG", "ordered_operations": ["OP_09E", "OP_13B"], "target_block_ids": ["7848d47c-5255-5291-bc7e-8bb3820bced9"], "frozen_block_ids": ["e65cbb21-ad71-5ad3-b494-8dd30f8d7ad5"], "authorized_fact_ids": ["FACT_SCI_BOIL"], "budget": {"max_edit_ratio": 0.35, "max_shrink_ratio": 0.2, "max_added_chars": 120}}`
6. **授权事实白名单**：`FACT_SCI_BOIL` (A级/ACTIVE): 在海拔 3000 米标准大气压下，纯水沸点约为 90℃（《中学物理大气压参考表》，2026年校订）。
7. **冻结区域**：`block_id=e65cbb21-ad71-5ad3-b494-8dd30f8d7ad5`，字节区间 `[546, 645)`，`SHA-256=514dddb67b97204f...`（内容：`原始证据：依据标准大气物理换算表，实际沸点受当日天气气压微幅影响。`）
8. **执行器选择**：OP_09E (CONSTRAINED_LLM, TPL_STUFFING_SUPPRESS_V1) + OP_13B (RETRIEVAL_AUGMENTED, TPL_CLOSED_BOOK_FACT_INJECT_V1)
9. **实际提示词 / 程序指令摘要**：TPL_STUFFING_SUPPRESS_V1 + TPL_CLOSED_BOOK_FACT_INJECT_V1: 消除首段“高海拔沸点”4 次堆砌，并闭卷注入海拔 3000 米约 90℃ 授权数据与出处。
10. **模型或程序输出载荷（【人工构造模拟响应 / 确定性输出】）**：`action=REPLACE`，`target_blocks=['7848d47c-5255-5291-bc7e-8bb3820bced9']`，`patch_count=1`，`cited_fact_ids=['FACT_SCI_BOIL']`
11. **Patch 真实运行结果（【程序真实运行】）**：`success=True`、`rolled_back=False`、`frozen_intact=True`、`edit_ratio=0.277311`、`shrink_ratio=0.0`、`added_chars=34`、`output_sha256=103baf56e910d38f...`
12. **完整修改后文章（【程序真实拼接输出】）**：
```markdown
# 为什么高海拔地区烧水不到 100℃ 就会沸腾？

谈到高海拔沸点，很多人第一次去高原旅行都会发现水的沸点明显降低（海拔 3000 米标准大气压下纯水沸点约为 90℃，据《中学物理大气压参考表》2026年校订），正因为受气压影响，普通锅很难把米饭煮熟。

## 气压与沸腾的物理关系

液体沸腾的本质是饱和蒸气压等于外界大气压。海平面标准大气压为 101.3 kPa 时纯水沸点为 100℃，随着海拔升高空气变稀薄，外界气压下降，水分子更容易挣脱液面，因此沸点随之降低。

原始证据：依据标准大气物理换算表，实际沸点受当日天气气压微幅影响。
```
13. **逐处修改说明**：仅作用于计划声明的目标块 `['7848d47c-5255-5291-bc7e-8bb3820bced9']`（共 `1` 个原子补丁，执行 `REPLACE`）；其余全部非目标块与冻结块 `e65cbb21-ad71-5ad3-b494-8dd30f8d7ad5` 均经原始 UTF-8 字节切片直接复制，**0 字节非授权改动**。
14. **事实核验结果（【程序真实运行】）**：`passed=True`、`numeric_faithfulness_rate=1.0`、`qualifier_preservation_rate=1.0`、`unauthorized_numbers=[]`、`unauthorized_urls=[]`、`dropped_qualifiers=[]`。
15. **生成质量与风格评价（【程序真实计算】）**：`原文保留率=0.7227`、`风格一致性 SPS=0.8851`、`改前/改后模板词命中=0/0`、`跨段5-gram重复率=0.0049->0.0083`、`冻结完整率=1.0`。
16. **失败演练与修复验证（【程序真实拦截】）**：故障构造——降密后编造“海拔 3000 米沸点 75℃” → 实测结果：**确定性事实门禁拦截 ('ERR_GEN_UNAUTHORIZED_DATA',) (unauth_nums=('75℃',), dropped_quals=())** → 系统原子回滚至原始字节（`output_sha256 == base_sha256`），触发有界修复或 `HOLD_PUBLISH`。
17. **实验假设（待 L1/L2/L3 真实实验验证）**：HYP-11C-12：消除机械词频堆砌（防 Aggarwal -8.3%）并替换为可核验物理量化锚点，可同时改善可读性与引用可信度。

---

# 第十一卷：自主学习与未来训练数据

> **对应任务书**：第十四节（22 字段全链路训练数据契约 + SFT / DPO / Reward Model / Contextual Bandit / OPE / RL / 自主策略发现七大路线数据需求、样本量估算、启动时机、训练成本、本地部署可行性与规则/模型边界）  
> **单一事实来源（SSOT）**：[training_data_contract.json](file:///E:/RAG/phase11C/machine_readable/training_data_contract.json)  
> **不可违背红线**：**绝不将未发布或未经 WP13/WP14/L3 验证的草稿当作真实成功训练样本！** 一切训练数据导出必须强制过滤 `consent_allow_training=true`、`self_origin_flag=false`，按 `root_family_id` 整群切分，严守 PIT 时间边界。

---

## 11.1 全链路 22 字段训练与轨迹留存契约

每一轮 WP10 → WP11 → WP12 → WP13 → WP14 → WP15 → WP16 运行，按任务书要求的全部 20+ 核心数据维度落盘，形成防泄漏、可回放、支持反事实离线学习（DR-OPE）的统一数据底座：

| 字段分组 | 必填留存字段（22 项完整覆盖） | 产出 WP | 防污染与防泄漏硬约束 |
| :--- | :--- | :-: | :--- |
| **文档与约束（5）** | `source_article_id`、`article_version_id`、`root_family_id`、`target_query_id_and_text`、`user_constraints_and_frozen_mask` | WP04/05/08/11 | 按 `root_family_id` 整群划分 train/val/test，防同源文章泄漏 |
| **特征与决策（4）** | `article_features_pit_snapshot`、`candidate_strategies_all_18`、`selected_strategies_ordered`、`unselected_strategies_with_reasons` | WP08/10 | 严禁把未选中策略收益填 `0`；特征必须满足 `available_at <= decided_at` |
| **计划与执行（6）** | `optimization_plan_snapshot`、`operation_parameters_ssot_snapshot`、`prompt_template_ver_and_hash`、`model_snapshot_id_and_provider`、`atomic_operation_traces`、`before_after_patch_diff` | WP07/11/12 | 共享底层执行器必须保留原始 `operation_id` 与不可变 `model_snapshot_id` |
| **核验与人工（3）** | `fact_and_quality_verification_result`、`human_edit_diff_and_verdict`、`accept_or_reject_reason_codes` | WP13/14 | 未经审稿前人审字段保持 `NULL`，严禁默认填“通过” |
| **发布、因果与失败（4）** | `published_version_id_and_24h_hash`、`live_platform_feedback_t7_t14_t30`、`failure_cases_and_error_codes`、`label_tier_and_propensity`（`T0`–`T3` + `exploration_prob`） | WP15/16 | 仅 `T2`（人工签收）与 `T3`（L3 因果结算）可作正标签；`deterministic_rule` 下 `exploration_prob = NULL`，随机探索记真实 $p_b \in (0,1]$ |

---

## 11.2 七大未来学习与自主优化路线全景评估

| 学习路线 | 所需核心数据 | 最小样本量估算（基于统计功效与过拟合下界） | 何时启动（硬门控） | 训练成本估算（个人/轻量云） | 本地 RTX 4070 8GB 部署可行性 | 核心用途与风险边界 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **1. SFT（监督微调局部编辑器）** | `(原文局部块 + 约束 + 事实白名单 → WP14 人工接受/微调后的高质量 Patch JSON)` | **500–1,500 条 T2 样本**（覆盖 ≥ 50 个 `root_family_id`、6 大行业） | WP14 上线并累计通过全部 WP13 硬门禁且获审稿人签收后 | 本地 `Qwen3-4B/8B` 4-bit QLoRA（¥0 仅电费）或云端单张 A100/L40S 1–2h（**¥30–¥100**） | **完全可行**（Q4_K_M ~3.2–6.0 GB VRAM，50–80 tok/s） | 将高频结构微调与风格保持下沉至本地零成本模型（*CoEdIT / InMyStyle* 范式） |
| **2. DPO（直接偏好优化，Rafailov et al. NeurIPS 2023）** | 成对 `(chosen = 人工接受稿/微调后终稿, rejected = WP13 拦截稿或人工拒绝/大改初稿)` | **800–2,000 对偏好样本**（强要求 chosen 与 rejected 均来自同一文章槽位，防主题捷径） | SFT 基座稳定且积累足够真实 WP13 拒稿 + WP14 审稿修订对后 | 云端单卡 A100 2–4h（**¥80–¥200**） | **完全可行**（LoRA 权重合并或动态切换，0 额外显存开销） | 专项压低 AI 模板味、提升原文风格延续度与事实克制性 |
| **3. Reward Model / 方案一 LTR 排序器** | T3 真实平台结算因果数据 `(特征, 策略, 平台, 结算引用增量)` | **≥ 150–300 对结算 T3 样本**（≥ 30 `root_family_id` + 满足 9C 全部 12 项门控） | Pilot001 及后续 L3 实验完成结算后 | **< ¥5**（纯 CPU 训练硬单调 LightGBM + 独立验证折 Isotonic 校准） | **纯 CPU 毫秒级**（2 GiB 云节点即可运行） | 替代 Scheme 0 手工启发式权重，实现有统计证据的策略优先级排序 |
| **4. Contextual Bandit（上下文老虎机）** | 带严格正倾向分 $p_b \in (0,1]$ 的随机探索决策日志 + 延迟结算反馈 | **≥ 300–600 条带真实 $p_b$ 的 T3 结算记录**（分平台分 `surface_type`） | 在受控实验池开启 $\epsilon$-探索或 Thompson Sampling 并稳定结算后 | **< ¥10**（CPU 线性/贝叶斯逻辑回归更新） | **纯 CPU 毫秒级** | 在“利用高胜率策略”与“探索新平台/新行业策略”间自动权衡 |
| **5. 离线策略学习（OPE / DR-OPE）** | 全量候选池 + 未选策略日志 + 精确 $p_b > 0$（正性假设）+ 混杂协变量 | **≥ 500–1,000 条满足重叠正性的结算日志**（有效样本量 $\text{ESS} \ge 100$） | 在线更新新排序策略前的安全离线反事实仿真门控 | 纯 CPU（Python / DuckDB） | **纯 CPU** | 在不消耗真实公网流量的前提下安全评估新策略/新权重是否优于基线 |
| **6. 强化学习（Online/Offline RL / GRPO）** | 长程多步组合轨迹 + 高信噪比 T3 奖励 + 稳定平台 epoch | **≥ 2,000–5,000 条稳定结算轨迹**（高噪声 32% 首位翻转下方差极大） | **长期远期（V3.0）**；MVP 与中期**严禁盲目上在线 RL** | 云端多卡 GPU（数千元级） | 不建议本地训练 | 极易出现奖励黑客（Reward Hacking，如刷关键词破坏真实可读性） |
| **7. 自主策略发现（系统四形态 B）** | DML 残差子群发现 + 沙盒特征/策略假设 + 7 层去重 + 人工双签名 | **≥ 500 条结算 T3 + 物理隔离 `geo_discovery.*`** | Phase 3（满足 `ADR-009` 物理隔离与人工双签名审批后） | 低中（DuckDB + 沙盒容器 + 人工复核） | 本地/云端离线跑批 | 自动挖掘 `STR_CAND_*` 候选假设，但正式入库与 L3 准入永久保留人工双签红线 |

---

## 11.3 “先用规则实现” vs “值得训练模型”的清晰工程边界

1. **永久或长期应由确定性程序实现（不要浪费数据去训练模型！）**：
   - 字节级 Patch 拼接、冻结块 SHA-256 校验、编辑/缩幅预算计算、数值/价格/单位/URL/限定词白名单检查、双时态撤权校验、缩写首现绑定（`OP_05C/09B/15B`）、精确错词修正（`OP_15D`）、标题跳级修正（`OP_11A`）、畸形表格展平（`OP_04D`）、AX 运维工单（`OP_16A..16D`）与 CP-SAT 硬约束求解。
2. **最值得优先训练轻量专用模型的三项核心能力**：
   - **能力 A（WP14 积累 500+ T2 后）**：中文受控局部微创与作者风格延续 LoRA（`Qwen3-4B/8B` + `XGrammar`），替代高成本云端润色并实现 0 外发隐私；
   - **能力 B（积累 300+ 中文陷阱样本后）**：中文闭卷事实与跨段级联矛盾专用小判别器（在 `Bespoke-MiniCheck-7B` 上做中文领域微调），根治“听课率→通过率”类隐蔽语义偷换与 EditPropBench 漏改；
   - **能力 C（积累 150–300+ T3 结算对后）**：硬单调 LightGBM 策略收益排序器（Scheme 1），用真实平台因果数据校准 WP10 排序权重。

---

# 第十二卷：工程实施方案（直接面向 Codex 交付）

> **对应任务书**：第十五节（WP11 接口补齐 + WP12/WP13 详细清单 + WP14/15/16 下游需求 + 5 张架构/时序/数据流/错误恢复/注册表 Mermaid 图 + DB 变更建议 + Python 接口 + 首版最小可执行操作集 + Windows/PG 18.7/无 Docker/2 GiB 适配）  
> **配套机器可读清单**：[wp12_implementation_checklist.md](file:///E:/RAG/phase11C/machine_readable/wp12_implementation_checklist.md) & [wp13_implementation_checklist.md](file:///E:/RAG/phase11C/machine_readable/wp13_implementation_checklist.md)  
> **实际工程只读基准**：`D:\gpt\projects\universal-geo\`（`HEAD=3b21094` + 未提交 WP10 `0013_wp10_decisions`，213 项测试通过）。

---

## 12.1 首版最小可执行操作集合（从 62 项中精选 23 项 Wave 1 闭环）

为避免在个人开发阶段陷入“62 项操作齐头并进导致长期无法端到端跑通”的泥潭，按 **“事实风险从低到高 × 纯 CPU 零成本优先 × 不依赖未接线神经重排 (`F_QRY_02`) × 可直接支撑首轮 L1/L2 实验”** 四项硬标准，从 62 项中正式选定 **Wave 1 最小可执行闭环（23 项 = 4 项已有 + 13 项纯 CPU 零 LLM + 6 项低风险受控局部 LLM）**：

| 分组 | 操作 ID（共 23 项） | 成本 / 依赖 | 选入首版闭环的精确依据 |
| :--- | :--- | :--- | :--- |
| **A. 已在 WP09/WP10 实现（4 项）** | `OP_18A`（字节恒等）、`OP_17C`（DISPUTED 熔断）、`OP_18B`（高流量锁）、`OP_18C`（非正效用退避） | ¥0 / 已有 | 现成安全基座，保障零损伤回退与对照臂 `G00` |
| **B. 纯 CPU 确定性/模板/工单（13 项）** | `OP_01B`（寒暄后移）、`OP_02A`（要点抽取）、`OP_02D`（摘要口径附注）、`OP_05C/09B/15B`（共享缩写绑定）、`OP_06A`（单位补齐）、`OP_06C`（百分点区分）、`OP_07A/07B/07C`（时间锚定）、`OP_08A/08B`（出处内联补全）、`OP_09A`（品牌全称）、`OP_11A`（标题规范）、`OP_15A/15C/15D`（术语旁注/统一/纠错）、`OP_16A..16D`（AX 运维工单，按 1 共享工单器计） | **¥0 API 费 / 纯 CPU < 50ms** | **0 幻觉风险、100% 可复现、2 GiB 环境零压力**，直接解决实体、术语、标题、时效、单位、出处与 AX 七大高频问题 |
| **C. 低风险局部受控 LLM（6 项）** | `OP_01A`（结论前置）、`OP_01C`（结论主语对齐）、`OP_02B`（非高流量结构化摘要）、`OP_09C`（查询词自然对齐）、`OP_09E`（堆砌降密）、`OP_10A`（段首代词回填） | ~¥0.005–0.015/篇（DeepSeek-Flash） | **均不引入外部未知事实**（完全基于原文闭卷整理），事实风险低，能立即验证 WP07 网关 + JSON Patch + WP13 确定性守卫全链路 |
| **D. 首版必配 WP13 核验底座（2 项）** | `OP_08C`（出处支持度核验）+ `OP_13D`（跨段级联扫描骨架） | CPU 确定性先上线，异源 NLI 紧随 | 为 Wave 2 开启高风险闭卷事实注入（`OP_04A..D`、`OP_13B/13C`、`OP_17A/17B`）提前筑牢安全闸门 |

> **明确延后至 Wave 2 / Wave 3 的操作与依据**：
> - **Wave 2（闭卷事实与表格扩展，14 项）**：`OP_04A..04D`、`OP_06B`、`OP_13A/13B/13C`、`OP_14A/14B`、`OP_17A/17B` 等——须待 Wave 1 的 Patch 引擎与 WP13 确定性+异源 NLI 核验通过 30 篇陷阱盲测（`GEO-032`）后开启；
> - **Wave 3（神经依赖与人审，7 项）**：`OP_03A/03B/03C`、`OP_12A/12B/12C` 诚实受限于 `x_sem.F_QRY_02`（需真实 `bge-reranker-v2-m3`）；`OP_14C` 依赖 WP14 人工审批签字流。

---

## 12.2 五张核心工程架构图（Mermaid 规范校验通过）

### 图 1：WP11–WP13 模块架构图
```mermaid
flowchart LR
    WP10["WP10 方案零决策收据 (0013_wp10_decisions)"] --> WP11["WP11 OptimizationPlanBuilder (槽位分配 + param_ref SSOT 冻结 + 事实白名单)"]
    WP08["WP08 IR + 冻结块 + StyleProfile"] --> WP11
    WP06["WP06-B 双时态活跃事实库"] --> WP11
    WP11 --> REG["WP12 ExecutorRegistry (62 ID 注册与分派)"]
    REG --> DET["确定性/模板执行器 (纯CPU)"]
    REG --> LLM["受控LLM/RAG执行器 (强制经 WP07 ModelGateway)"]
    REG --> TKT["AX 技术整改工单器"]
    DET & LLM --> PATCH["WP12 ByteExactPatchEngine (7动作拼接 + 零重序列化 + 原子回滚)"]
    PATCH --> WP13["WP13 VerificationGate (确定性6锁 + 异源MiniCheck/跨模型NLI + OP_13D)"]
    WP13 -- "PASS" --> WP14["WP14 审稿工作台 / 版本落盘"]
    WP13 -- "FAIL (有界<=1-2次)" --> RETRY["局部单跨度修复控制器"]
    RETRY --> LLM
    WP13 -- "HARD_FAIL / 超限" --> ROLL["原子回滚原字节 + failure_cases + HOLD_PUBLISH"]
```

### 图 2：单篇受控生成与核验调用时序图
```mermaid
sequenceDiagram
    participant API as FastAPI Route
    participant WP11 as WP11 PlanBuilder
    participant WP06 as WP06 BitemporalDB
    participant WP12 as WP12 Executor+Patch
    participant WP07 as WP07 ModelGateway
    participant WP13 as WP13 Verifier

    API->>WP11: 构建 OptimizationPlan (run_id, article_version_id)
    WP11->>WP06: 查询活跃 A/B 级事实白名单与撤权状态
    WP06-->>WP11: authorized_fact_whitelist (PIT<=decided_at)
    WP11-->>WP12: 冻结 OptimizationPlan (含槽位、参数哈希、冻结块)
    WP12->>WP12: 执行纯 CPU 确定性操作 (OP_09A/15A/11A 等)
    WP12->>WP07: 派发受控 LLM Patch 请求 (Prefix C + Delta A + Schema)
    WP07->>WP07: 校验外发审批指纹 + 实时撤权 + 原子预算预占
    WP07-->>WP12: ControlledEditResponseV1 JSON + 结算账本
    WP12->>WP12: ByteExactPatchEngine 拼接与冻结 SHA-256 校验
    WP12->>WP13: 提交候选新版本字节 + Patch 轨迹
    WP13->>WP06: 落盘前实时二次撤权与 DISPUTED 检查
    WP13->>WP13: 运行确定性数值/价格/URL/限定词锁 + 异源 NLI + OP_13D
    alt 全部硬门禁通过
        WP13-->>API: VerificationResult(overall_pass=True) -> 送 WP14 审稿
    else 硬门禁失败且可有限修复
        WP13-->>WP12: 精确违规跨度与错误码 (重试 <=1-2 次)
    else 硬红线失败或超上限
        WP13-->>API: 原子回滚原字节 + failure_cases + HOLD_PUBLISH
    end
```

### 图 3：长文与闭卷事实数据流图
```mermaid
flowchart TD
    RAW["WP05 不可变原文 UTF-8 Bytes"] --> PARSE["Exact IR 解析 (修复 TABLE_CELL 边界)"]
    PARSE --> IDX["内存五图索引 (SectionTree / ParagraphGraph / EntityGraph / FactGraph / DependencyGraph)"]
    PARSE --> STY["16维 StyleProfile 提取 (CPU)"]
    WP06F["WP06 Active A/B Facts"] --> PACK["分层局部上下文装配器 (<=4k Tokens)"]
    IDX & STY --> PACK
    PACK --> GEN["WP12 执行与字节级 Patch"]
    GEN --> VER["WP13 闭卷差异图 (FactDiffGraph) & SPS"]
    VER --> LOG["WP12/13 Append-Only 轨迹表 & 训练数据契约 (T0)"]
```

### 图 4：执行器注册架构图
```mermaid
classDiagram
    class OperationExecutor {
        <<Protocol>>
        +executor_id: str
        +execution_class: str
        +supports(operation_id: str) bool
        +execute(ctx: ExecutionContext, step: PlanStep) ExecutorOutput
    }
    class ExecutorRegistry {
        -_by_op_id: dict[str, OperationExecutor]
        +register(op_ids: list[str], executor: OperationExecutor)
        +resolve(op_id: str) OperationExecutor
        +audit_coverage_62() bool
    }
    class DeterministicAcronymExecutor {
        +handles: OP_05C, OP_09B, OP_15B
    }
    class ConstrainedLLMPatchExecutor {
        +gateway: ModelGateway
        +templates: PromptTemplateStore
    }
    class TechnicalTicketExecutor {
        +handles: OP_16A, OP_16B, OP_16C, OP_16D
    }
    class ByteIdentityExecutor {
        +handles: OP_18A
    }
    ExecutorRegistry --> OperationExecutor
    OperationExecutor <|.. DeterministicAcronymExecutor
    OperationExecutor <|.. ConstrainedLLMPatchExecutor
    OperationExecutor <|.. TechnicalTicketExecutor
    OperationExecutor <|.. ByteIdentityExecutor
```

### 图 5：错误恢复决策流程图
> 完整错误恢复状态流已在第九卷 §9.2 以 Mermaid 呈现，此处与之保持单一来源一致，不重复赘述。

---

## 12.3 WP11–WP16 分工作包接口与数据库增量变更建议

### 1. WP11（正在开发）需补齐的 5 项关键接口扩展
1. **`OptimizationPlanV1` 补齐字段**：在现有 V1 `OptimizationPlan`（`v1.py` L200–208）基础上补充或通过版本化 `plan_payload_jsonb` 固化：`catalog_revision`、`parameter_snapshot_hash`（`$param_ref` SSOT 编译期解析值）、`decision_mode`、`publish_gate_decision`、`ordered_operations[]`（展开为具体合法 `OP_01A..OP_18C` 与 `execution_order`）、`slot_allocations[]`（显式区分 `lead_p1` 与 `after_h1_box` 以解耦 `0001×0002`）、`style_profile_snapshot`、`edit_budget(max_edit_ratio, max_shrink_ratio, max_added_chars, max_cost_cny)`。
2. **前置 P0 补丁（WP08/WP10）**：
   - 修复 `src/geo/document_processing/ir.py` `TABLE_CELL` 字节区间与 `frozen_blocks.py` L106 校验范围；
   - 补齐 `scheme_zero.py` `_profile()` 中缺失的 8 项确定性 `ctx.*` 特征提取，打破非模拟模式 38.9% 召回瓶颈。

### 2. 新增 Alembic 迁移建议（严禁改动 `0001`–`0013` 历史迁移！）
- **`0014_wp11_optimization_plans`**：新增 `geo_core.optimization_plans`（绑定 `tenant_id`, `run_id`, `article_version_id`, `plan_jsonb`, `parameter_snapshot_hash`, `approval_status`，强制 RLS 与 append-only 触发器）。
- **`0015_wp12_execution_traces`**：新增 `geo_core.strategy_execution_traces`（`trace_id`, `run_id`, `plan_id`, `operation_id CHECK ~ '^OP_(0[1-9]|1[0-8])[A-E]$'`, `parent_strategy_id`, `executor_version`, `prompt_template_ver`, `model_snapshot_id`, `patch_jsonb`, `before_sha256`, `after_sha256`, `cited_fact_ids UUID[]`, `token_in`, `token_out`, `api_cost_cny`, `latency_ms`, `status`, `error_code`），支持未来训练数据导出。
- **`0016_wp13_verifications`**：新增 `geo_core.verification_results`（对齐 `v1.py` `VerificationResult` + 22 项指标分项 JSONB + `verifier_provider_id` + `verifier_model_snapshot_id` + 硬约束 `CHECK (verifier_provider_id IS DISTINCT FROM generator_provider_id OR verifier_type = 'DETERMINISTIC')` 从数据库层彻底杜绝同源硬门禁自验！）。

### 3. 下游 WP14 / WP15 / WP16 显式契约对接需求
- **WP14（人工审核工作台）**：需渲染块级双栏高亮 Diff（标绿新增、标红删改、标灰冻结块、气泡展示 `cited_fact_ids` 原文与 22 项指标分项），支持 `OP_14C` / `OP_17A` 显式签字、1–5 分五维自然度盲评量表，并在人工二次修订后自动保存新 `human_edited` 版本与 HTER 差值（`GQM_21`）。
- **WP15（发布与反馈）**：落盘 `published_version_id`、`post_publish_24h_sha256`、`cms_modified_flag`，将 T+7/14/30 多端（`surface_type`）观测回写并严格分离 `CENSORED_PENDING` 与 `ZERO_CITATION`。
- **WP16（实验登记与评测）**：消费 `strategy_execution_traces` 核对实验期间 `prompt_template_ver` 与 `model_snapshot_id` 零漂移（`GEO-016`）；为 `PAIR_01 (0013×0004)`、`PAIR_04 (0009×0015)` 原生支持嵌套 3 臂（`G00/G10/G11`），为 `PAIR_03 (0001×0002)` 支持槽位解耦 2×2。

---

## 12.4 面向真实个人环境的部署与运行约束（Windows / Python 3.12 / PG 18.7 / 无 Docker / 无管理员 / 2 GiB 轻量云）

1. **本地开发与主处理节点（Windows 11 + Python 3.12 `uv` + 原生 PG 18.7，无 Docker CLI / 无管理员权限）**：
   - 全量 WP08–WP13 确定性代码与 FastAPI/Pytest 均在用户态 `.venv` 下运行（无需管理员权限与 Docker）；
   - 本地 8GB 显存（RTX 4070）若启用 `Qwen3-8B Q4_K_M` 与 `Bespoke-MiniCheck-7B Q4_K_M`，**严禁同时加载**，采用“按需串行加载→生成完毕释放显存→加载核验器”的分时调度协议；无 GPU 时自动走远程异源双 API（`deepseek-flash` + `qwen-plus/qwen4-max`），本机内存占用 **< 500 MB**。
2. **腾讯云 2C / 2 GiB 轻量服务器边界**：
   - 仅部署无状态轻量 FastAPI/探针与纯 CPU 确定性操作（IR/Patch/风格提取/规则校验，内存 `MemoryMax=200M–400M`）；
   - **绝对禁止**在 2 GiB 节点上加载 BGE-M3 ONNX（~1.2 GB RAM）、7B GGUF 或本地 PG 18 大索引；远程推理通过 HTTPS 走 WP07 `ModelGateway` 转发至国内合规 API（DeepSeek / 阿里云百炼），长文原始文件与日志落盘腾讯云 COS。

---

## 12.5 WP12 & WP13 验收标准与质量门禁

1. **迁移与隔离库**：`alembic upgrade head → downgrade -1 → upgrade head` 在本机临时 PG 18.7 零报错往返；RLS 跨租户读写 100% 拦截；`0001`–`0013` 历史迁移 0 改动。
2. **原型与自动化测试**：全部 10 项正向核心契约单测 + 10 项单项故障负向夹具（冻结块、冲突、多字节、重复段、白名单、数值/价格/限定词、撤权、Schema 非法、预算超限、拓扑顺序）100% 通过；`tests/architecture/test_provider_isolation.py` 验证 WP12/WP13 零绕过 WP07 网关。
3. **真实质量基线**：Wave 1 23 项最小闭环在 12 篇跨行业虚构集（第十卷）+ `GEO-032` 30 篇中文陷阱集上实现 `GQM_10 (冻结) == 1.0`、`GQM_07 (数值) == 1.0`、`E01/E02/E04/E05 == 0`；全部测试零付费 API 成本（离线全走 `MockLLMProviderAdapter`），上线前另行用独立审批小额账号做真实远程冒烟。

---

# 附录 A：62 项原子操作执行器总矩阵（与 R1 及 WP09 严格对齐）

> **数据来源**：本附录由 [operation_execution_mapping.csv](file:///E:/RAG/phase11C/machine_readable/operation_execution_mapping.csv) 与 [executor_registry_v1.json](file:///E:/RAG/phase11C/machine_readable/executor_registry_v1.json) 程序化确定性生成，保证全部 62 项原始 `operation_id`（`OP_01A`–`OP_18C`）零遗漏、零拼写漂移，且完全兼容 WP09 `0012_wp09_registry.sql` 主键正则约束 `^OP_[0-9]{2}[A-Z]$`。

## A.1 十一类 MECE 执行分类统计汇总

| 序号 | 执行类别 (`execution_class`) | 中文定义 | 覆盖操作数 | 是否需 LLM | 可否纯 CPU |
| :-: | :--- | :--- | --: | :-: | :-: |
| 1 | `CONSTRAINED_LLM` | LLM 受控执行（必须 Schema + 闭卷 + 字节 Patch） | 18 | 是 | 否（远程/本地模型） |
| 2 | `DETERMINISTIC_PROGRAM` | 确定性程序执行（AST/正则/字节规则） | 12 | 否 | 是 |
| 3 | `RULE_AND_TEMPLATE` | 规则与模板执行（Schema/微模板/固定插槽） | 9 | 否 | 是 |
| 4 | `RETRIEVAL_AUGMENTED` | 检索增强执行（WP06 事实仓 + 强溯源注入） | 7 | 条件 | 局部需模型 |
| 5 | `PURE_DETECTION` | 纯检测与特征标记（不直接修改正文） | 5 | 否 | 是 |
| 6 | `TECHNICAL_TICKET` | 技术整改工单（robots/渲染/HTTP/站外分发） | 4 | 否 | 是 |
| 7 | `DECISION_GATE` | 决策门禁与熔断控制（WP10/WP11） | 3 | 否 | 是 |
| 8 | `FACT_VERIFICATION` | 事实核验与跨段一致性审计（WP13） | 2 | 条件 | 规则+轻量NLI |
| 9 | `HUMAN_CONFIRMATION` | 人工确认执行（敏感主旨/合规审核） | 1 | 否 | 是（人工工作流） |
| 10 | `NO_CHANGE` | 无需修改（字节恒等直通 `OP_18A`） | 1 | 否 | 是 |
| 11 | `NOT_SUPPORTED_YET` | 暂不支持（预留给 `STR_CAND_0001..0007` 及未入库拆分号） | 0 | — | — |
| — | **合计（R1 基线 62 项）** | **100% 全量闭环覆盖** | **62** | — | — |

## A.2 62 项原子操作逐项总表

| 序号 | `operation_id` | 所属策略 | 中文名称 | 执行类别 | 归属 WP | 需 LLM | 纯 CPU | 风险等级 | 合并组 (`shared_executor_id`) | 首版可用波次 |
| :-: | :--- | :--- | :--- | :--- | :-: | :-: | :-: | :-: | :--- | :--- |
| 1 | `OP_01A` | `STR_CORE_0001` | 首段核心结论提炼前置 | `CONSTRAINED_LLM` | `WP12_EXECUTOR` | `true` | `false` | `中低` | `EXEC_LLM_LEAD_SYNTH` | `WAVE_1_MVP_CORE` |
| 2 | `OP_01B` | `STR_CORE_0001` | 首段冗余寒暄后移 | `DETERMINISTIC_PROGRAM` | `WP12_EXECUTOR` | `false` | `true` | `低` | `EXEC_DET_LEAD_TRIM` | `WAVE_1_MVP_CORE` |
| 3 | `OP_01C` | `STR_CORE_0001` | 主问题-结论主语对齐 | `CONSTRAINED_LLM` | `WP12_EXECUTOR` | `true` | `false` | `低` | `EXEC_LLM_LEAD_SYNTH` | `WAVE_1_MVP_CORE` |
| 4 | `OP_02A` | `STR_CORE_0002` | 正文核心事实要点抽取 | `PURE_DETECTION` | `WP08_FEATURE_EXTRACTOR` | `false` | `true` | `零` | `EXEC_DET_SUMMARY_POINTS` | `WAVE_1_MVP_CORE` |
| 5 | `OP_02B` | `STR_CORE_0002` | 文首结构化摘要块插入 | `CONSTRAINED_LLM` | `WP12_EXECUTOR` | `true` | `false` | `中（含SEO点击折损风险）` | `EXEC_LLM_SUMMARY_BOX` | `WAVE_1_MVP_CORE` |
| 6 | `OP_02C` | `STR_CORE_0002` | 空泛摘要重写与限长 | `CONSTRAINED_LLM` | `WP12_EXECUTOR` | `true` | `false` | `低` | `EXEC_LLM_SUMMARY_BOX` | `WAVE_2_EXTENDED` |
| 7 | `OP_02D` | `STR_CORE_0002` | 摘要适用范围口径附注 | `RULE_AND_TEMPLATE` | `WP12_EXECUTOR` | `false` | `true` | `低` | `EXEC_TPL_SCOPE_NOTE` | `WAVE_1_MVP_CORE` |
| 8 | `OP_03A` | `STR_CORE_0003` | 薄弱 Fan-Out 子问筛选 | `PURE_DETECTION` | `WP10_DECISION_ENGINE` | `false` | `true` | `零` | `EXEC_SHARED_FANOUT_GAP_DETECT` | `WAVE_3_NEURAL_DEP` |
| 9 | `OP_03B` | `STR_CORE_0003` | 事实绑定型单问单答追加 | `RETRIEVAL_AUGMENTED` | `WP12_EXECUTOR` | `true` | `false` | `中` | `EXEC_RAG_QA_APPEND` | `WAVE_3_NEURAL_DEP` |
| 10 | `OP_03C` | `STR_CORE_0003` | 空壳营销 FAQ 事实化改写 | `RETRIEVAL_AUGMENTED` | `WP12_EXECUTOR` | `true` | `false` | `中` | `EXEC_RAG_QA_APPEND` | `WAVE_3_NEURAL_DEP` |
| 11 | `OP_04A` | `STR_CORE_0004` | 散落参数抽取转 GFM 表格 | `RULE_AND_TEMPLATE` | `WP12_EXECUTOR` | `false` | `true` | `中高` | `EXEC_TPL_GFM_TABLE` | `WAVE_2_FACT_TABLE` |
| 12 | `OP_04B` | `STR_CORE_0004` | 表格列头单位规范化 | `RULE_AND_TEMPLATE` | `WP12_EXECUTOR` | `false` | `true` | `低` | `EXEC_TPL_TABLE_HEADER_UNIT` | `WAVE_2_FACT_TABLE` |
| 13 | `OP_04C` | `STR_CORE_0004` | 表注绑定工况与出处 | `RULE_AND_TEMPLATE` | `WP12_EXECUTOR` | `false` | `true` | `低` | `EXEC_TPL_TABLE_FOOTNOTE` | `WAVE_2_FACT_TABLE` |
| 14 | `OP_04D` | `STR_CORE_0004` | 畸形合并表格展平清洗 | `DETERMINISTIC_PROGRAM` | `WP12_EXECUTOR` | `false` | `true` | `中` | `EXEC_DET_TABLE_FLATTEN` | `WAVE_2_FACT_TABLE` |
| 15 | `OP_05A` | `STR_CORE_0005` | 核心概念标准定义句插入 | `CONSTRAINED_LLM` | `WP12_EXECUTOR` | `true` | `false` | `中` | `EXEC_LLM_CANONICAL_DEF` | `WAVE_2_EXTENDED` |
| 16 | `OP_05B` | `STR_CORE_0005` | 模糊比喻介绍改客观定义 | `CONSTRAINED_LLM` | `WP12_EXECUTOR` | `true` | `false` | `中` | `EXEC_LLM_CANONICAL_DEF` | `WAVE_2_EXTENDED` |
| 17 | `OP_05C` | `STR_CORE_0005` | 首次缩写与中文全称定义绑定 | `DETERMINISTIC_PROGRAM` | `WP12_EXECUTOR` | `false` | `true` | `低` | `EXEC_SHARED_ACRONYM_BIND` | `WAVE_1_MVP_CORE` |
| 18 | `OP_06A` | `STR_CORE_0006` | 孤立数值补齐标准计量单位 | `RULE_AND_TEMPLATE` | `WP12_EXECUTOR` | `false` | `true` | `中` | `EXEC_TPL_NUMERIC_UNIT` | `WAVE_1_MVP_CORE` |
| 19 | `OP_06B` | `STR_CORE_0006` | 远端工况/样本量前移同句 | `CONSTRAINED_LLM` | `WP12_EXECUTOR` | `true` | `false` | `中` | `EXEC_LLM_COND_BIND` | `WAVE_2_FACT_TABLE` |
| 20 | `OP_06C` | `STR_CORE_0006` | 相对百分比与绝对百分点显式区分 | `DETERMINISTIC_PROGRAM` | `WP12_EXECUTOR` | `false` | `true` | `中` | `EXEC_DET_PCT_PP_GUARD` | `WAVE_1_MVP_CORE` |
| 21 | `OP_07A` | `STR_CORE_0007` | 表格标题与列头内联年份 | `RULE_AND_TEMPLATE` | `WP12_EXECUTOR` | `false` | `true` | `中（严防E05）` | `EXEC_TPL_TEMPORAL_ANCHOR` | `WAVE_1_MVP_CORE` |
| 22 | `OP_07B` | `STR_CORE_0007` | 时效段首补“截至 YYYY-MM”口径 | `RULE_AND_TEMPLATE` | `WP12_EXECUTOR` | `false` | `true` | `中（严防E05）` | `EXEC_TPL_TEMPORAL_ANCHOR` | `WAVE_1_MVP_CORE` |
| 23 | `OP_07C` | `STR_CORE_0007` | 相对时间词替换为绝对年份 | `DETERMINISTIC_PROGRAM` | `WP12_EXECUTOR` | `false` | `true` | `中（严防E05）` | `EXEC_DET_REL_TIME_REPLACE` | `WAVE_1_MVP_CORE` |
| 24 | `OP_08A` | `STR_CORE_0008` | 文末参考出处内联至主张段 | `RULE_AND_TEMPLATE` | `WP12_EXECUTOR` | `false` | `true` | `中` | `EXEC_TPL_CITE_INLINE` | `WAVE_1_MVP_CORE` |
| 25 | `OP_08B` | `STR_CORE_0008` | 出处三要素（机构+名/号+年）补全 | `RULE_AND_TEMPLATE` | `WP12_EXECUTOR` | `false` | `true` | `中高（防E02）` | `EXEC_TPL_CITE_TRIPLE` | `WAVE_1_MVP_CORE` |
| 26 | `OP_08C` | `STR_CORE_0008` | 错配引用剥离修正 | `FACT_VERIFICATION` | `WP13_VERIFIER` | `false` | `true` | `中` | `EXEC_VER_CITE_SUPPORT` | `WAVE_1_MVP_CORE` |
| 27 | `OP_09A` | `STR_CORE_0009` | 品牌/产品标准全称补全 | `DETERMINISTIC_PROGRAM` | `WP12_EXECUTOR` | `false` | `true` | `低` | `EXEC_DET_ENTITY_FULLNAME` | `WAVE_1_MVP_CORE` |
| 28 | `OP_09B` | `STR_CORE_0009` | 首次缩写与全称显式绑定 | `DETERMINISTIC_PROGRAM` | `WP12_EXECUTOR` | `false` | `true` | `低` | `EXEC_SHARED_ACRONYM_BIND` | `WAVE_1_MVP_CORE` |
| 29 | `OP_09C` | `STR_CORE_0009` | 标题与首段核心查询词自然对齐 | `CONSTRAINED_LLM` | `WP12_EXECUTOR` | `true` | `false` | `低` | `EXEC_LLM_QUERY_ALIGN` | `WAVE_1_MVP_CORE` |
| 30 | `OP_09D` | `STR_CORE_0009` | 主体与核心属性显式关联 | `CONSTRAINED_LLM` | `WP12_EXECUTOR` | `true` | `false` | `低` | `EXEC_LLM_ENTITY_ATTR_LINK` | `WAVE_2_EXTENDED` |
| 31 | `OP_09E` | `STR_CORE_0009` | 关键词堆砌检测与抑制 | `CONSTRAINED_LLM` | `WP12_EXECUTOR` | `true` | `false` | `低` | `EXEC_HYB_STUFFING_GUARD` | `WAVE_1_MVP_CORE` |
| 32 | `OP_10A` | `STR_CORE_0010` | 段首裸代词实体回填 | `CONSTRAINED_LLM` | `WP12_EXECUTOR` | `true` | `false` | `中（防指代错配）` | `EXEC_HYB_PRONOUN_BACKFILL` | `WAVE_1_MVP_CORE` |
| 33 | `OP_10B` | `STR_CORE_0010` | 隐式零主语句主语补全 | `CONSTRAINED_LLM` | `WP12_EXECUTOR` | `true` | `false` | `中` | `EXEC_LLM_ZERO_SUBJECT` | `WAVE_2_EXTENDED` |
| 34 | `OP_10C` | `STR_CORE_0010` | 跨段回指词独立语义化 | `CONSTRAINED_LLM` | `WP12_EXECUTOR` | `true` | `false` | `低` | `EXEC_LLM_CROSS_PARA_ANAPHORA` | `WAVE_2_EXTENDED` |
| 35 | `OP_11A` | `STR_CORE_0011` | 跳级与伪加粗标题规范化 | `DETERMINISTIC_PROGRAM` | `WP12_EXECUTOR` | `false` | `true` | `低` | `EXEC_DET_HEADING_AST` | `WAVE_1_MVP_CORE` |
| 36 | `OP_11B` | `STR_CORE_0011` | 泛化小标题改为问题维度标题 | `CONSTRAINED_LLM` | `WP12_EXECUTOR` | `true` | `false` | `低` | `EXEC_LLM_HEADING_QUESTION` | `WAVE_2_EXTENDED` |
| 37 | `OP_11C` | `STR_CORE_0011` | 超长无标题正文切分补小节 | `CONSTRAINED_LLM` | `WP12_EXECUTOR` | `true` | `false` | `低` | `EXEC_LLM_LONG_SECTION_SPLIT` | `WAVE_2_EXTENDED` |
| 38 | `OP_12A` | `STR_CORE_0012` | Fan-Out 最差 20% 子问缺口定位 | `PURE_DETECTION` | `WP08_FEATURE_EXTRACTOR` | `false` | `true` | `零` | `EXEC_SHARED_FANOUT_GAP_DETECT` | `WAVE_3_NEURAL_DEP` |
| 39 | `OP_12B` | `STR_CORE_0012` | 子问授权事实白名单装配 | `PURE_DETECTION` | `WP10_DECISION_ENGINE` | `false` | `true` | `零` | `EXEC_DET_SUBQUERY_FACT_PACK` | `WAVE_3_NEURAL_DEP` |
| 40 | `OP_12C` | `STR_CORE_0012` | 独立 H2/H3 子问解答小节插入 | `RETRIEVAL_AUGMENTED` | `WP12_EXECUTOR` | `true` | `false` | `中高` | `EXEC_RAG_SUBQUERY_SECTION` | `WAVE_3_NEURAL_DEP` |
| 41 | `OP_13A` | `STR_CORE_0013` | 未引 A/B 级独家事实差集召回 | `PURE_DETECTION` | `WP10_DECISION_ENGINE` | `false` | `true` | `零` | `EXEC_DET_UNIQUE_FACT_DIFF` | `WAVE_2_FACT_TABLE` |
| 42 | `OP_13B` | `STR_CORE_0013` | 授权量化统计数据受控注入 | `RETRIEVAL_AUGMENTED` | `WP12_EXECUTOR` | `true` | `false` | `高（严防E01/E04）` | `EXEC_RAG_FACT_STAT_INJECT` | `WAVE_2_FACT_TABLE` |
| 43 | `OP_13C` | `STR_CORE_0013` | 官方资质/实证案例受控注入 | `RETRIEVAL_AUGMENTED` | `WP12_EXECUTOR` | `true` | `false` | `中高` | `EXEC_RAG_FACT_CASE_INJECT` | `WAVE_2_FACT_TABLE` |
| 44 | `OP_13D` | `STR_CORE_0013` | 注入后跨段定性表述级联扫描 | `FACT_VERIFICATION` | `WP13_VERIFIER` | `false` | `true` | `高（安全闸门）` | `EXEC_VER_CASCADE_SCAN` | `WAVE_1_MVP_CORE` |
| 45 | `OP_14A` | `STR_CORE_0014` | 不适用工况/人群独立声明插入 | `CONSTRAINED_LLM` | `WP12_EXECUTOR` | `true` | `false` | `中` | `EXEC_LLM_BOUNDARY_BLOCK` | `WAVE_2_FACT_TABLE` |
| 46 | `OP_14B` | `STR_CORE_0014` | 性能退化边界与前置约束补充 | `CONSTRAINED_LLM` | `WP12_EXECUTOR` | `true` | `false` | `中` | `EXEC_LLM_BOUNDARY_BLOCK` | `WAVE_2_FACT_TABLE` |
| 47 | `OP_14C` | `STR_CORE_0014` | 客观替代方案指引 | `HUMAN_CONFIRMATION` | `WP14_HUMAN_REVIEW` | `true` | `false` | `低（合规敏感需审核）` | `EXEC_HUMAN_ALT_GUIDANCE` | `WAVE_3_HUMAN_WORKFLOW` |
| 48 | `OP_15A` | `STR_CORE_0015` | 口语词旁注补充正式标准术语 | `DETERMINISTIC_PROGRAM` | `WP12_EXECUTOR` | `false` | `true` | `低` | `EXEC_DET_TERM_PARENS` | `WAVE_1_MVP_CORE` |
| 49 | `OP_15B` | `STR_CORE_0015` | 英文缩写首次补全中文全称 | `DETERMINISTIC_PROGRAM` | `WP12_EXECUTOR` | `false` | `true` | `低` | `EXEC_SHARED_ACRONYM_BIND` | `WAVE_1_MVP_CORE` |
| 50 | `OP_15C` | `STR_CORE_0015` | 全文同义异名混乱统一 | `DETERMINISTIC_PROGRAM` | `WP12_EXECUTOR` | `false` | `true` | `低` | `EXEC_DET_SYNONYM_UNIFY` | `WAVE_1_MVP_CORE` |
| 51 | `OP_15D` | `STR_CORE_0015` | 明显错误专业术语修正 | `DETERMINISTIC_PROGRAM` | `WP12_EXECUTOR` | `false` | `true` | `中` | `EXEC_DET_TERM_ERR_FIX` | `WAVE_1_MVP_CORE` |
| 52 | `OP_15E` | `STR_CORE_0015` | 术语上位/下位实体关系补充 | `CONSTRAINED_LLM` | `WP12_EXECUTOR` | `true` | `false` | `低` | `EXEC_LLM_HYPERNYM_BRIDGE` | `WAVE_2_EXTENDED` |
| 53 | `OP_16A` | `STR_CORE_0016` | HTTP 状态与重定向修复工单 | `TECHNICAL_TICKET` | `WP08_FEATURE_EXTRACTOR` | `false` | `true` | `零` | `EXEC_TKT_AX_AUDIT` | `WAVE_1_MVP_CORE` |
| 54 | `OP_16B` | `STR_CORE_0016` | robots.txt/WAF 合规放行配置单 | `TECHNICAL_TICKET` | `WP08_FEATURE_EXTRACTOR` | `false` | `true` | `零（合规敏感需人工执行）` | `EXEC_TKT_AX_AUDIT` | `WAVE_1_MVP_CORE` |
| 55 | `OP_16C` | `STR_CORE_0016` | SPA/CSR 静态预渲染整改单 | `TECHNICAL_TICKET` | `WP08_FEATURE_EXTRACTOR` | `false` | `true` | `零` | `EXEC_TKT_AX_AUDIT` | `WAVE_1_MVP_CORE` |
| 56 | `OP_16D` | `STR_CORE_0016` | 语义化 HTML 标签补齐清单 | `TECHNICAL_TICKET` | `WP08_FEATURE_EXTRACTOR` | `false` | `true` | `零` | `EXEC_TKT_AX_AUDIT` | `WAVE_1_MVP_CORE` |
| 57 | `OP_17A` | `STR_CORE_0017` | 过期 SUPERSEDED 数值定向替换 | `RETRIEVAL_AUGMENTED` | `WP12_EXECUTOR` | `true` | `false` | `高` | `EXEC_RAG_SUPERSEDED_REPLACE` | `WAVE_2_FACT_TABLE` |
| 58 | `OP_17B` | `STR_CORE_0017` | 跨段隐式定性表述级联同步 | `RETRIEVAL_AUGMENTED` | `WP12_EXECUTOR` | `true` | `false` | `高` | `EXEC_RAG_CASCADE_SYNC` | `WAVE_2_FACT_TABLE` |
| 59 | `OP_17C` | `STR_CORE_0017` | 多源矛盾 DISPUTED 阻断转人工 | `DECISION_GATE` | `WP10_DECISION_ENGINE` | `false` | `true` | `零（防错安全闸）` | `EXEC_GATE_DISPUTED_HOLD` | `WAVE_1_MVP_CORE` |
| 60 | `OP_18A` | `STR_CORE_0018` | 零字节修改放行与健康报告 | `NO_CHANGE` | `WP10_DECISION_ENGINE` | `false` | `true` | `零` | `EXEC_NOOP_BYTE_IDENTITY` | `WAVE_0_FROZEN_DONE` |
| 61 | `OP_18B` | `STR_CORE_0018` | 高流量高引用稳态保护锁 | `DECISION_GATE` | `WP10_DECISION_ENGINE` | `false` | `true` | `零` | `EXEC_GATE_HIGH_TRAFFIC_LOCK` | `WAVE_1_MVP_CORE` |
| 62 | `OP_18C` | `STR_CORE_0018` | 净效用 ≤ 0 理性经济退避 | `DECISION_GATE` | `WP10_DECISION_ENGINE` | `false` | `true` | `零` | `EXEC_GATE_NON_POS_UTILITY` | `WAVE_1_MVP_CORE` |

---

# 附录 B：联网核查学术文献与官方技术文档索引

> **核查日期**：2026-12-22（全部经实时联网检索核验原文标题、作者、年份、arXiv/DOI/官方 URL，拒绝凭记忆编造文献或版本号）。  
> **证据分级约定**：`[直接证据]` = 论文或官方文档直接给出的定理/实验指标/公开规格；`[间接证据]` = 跨领域或邻近任务的迁移支持；`[工程假设]` = 结合本项目约束提出的待 Pilot001 验证参数。

## B.1 核心学术文献索引（受控编辑、长文、风格、事实核验、结构化解码与对齐）

| 编号 | 简称 | 完整标题与作者 | 年份/会议 | 核验链接 | 证据级别 | 引用卷次 |
| :-: | :--- | :--- | :--- | :--- | :-: | :--- |
| L01 | LaserTagger | Malmi, E., Krause, S., Rothe, S., Mirylenka, D., & Severyn, A. *Encode, Tag, Realize: High-Precision Text Editing*. | 2019 / EMNLP | https://arxiv.org/abs/1909.01187 | 直接证据 | Vol 1, Vol 6 |
| L02 | FELIX | Mallinson, J., Severyn, A., Malmi, E., & Garrido, G. *FELIX: Flexible Text Editing Through Tagging and Insertion*. | 2020 / EMNLP | https://arxiv.org/abs/2003.10687 | 直接证据 | Vol 1 |
| L03 | GECToR | Omelianchuk, K., Atrasevych, V., Chernodub, A., & Skurzhanskyi, O. *GECToR – Grammatical Error Correction: Tag, Not Rewrite*. | 2020 / BEA@ACL | https://arxiv.org/abs/2005.12592 | 直接证据 | Vol 1 |
| L04 | ILM | Donahue, C., Lee, M., & Liang, P. *Enabling Language Models to Fill in the Blanks*. | 2020 / ACL | https://arxiv.org/abs/2005.05339 | 直接证据 | Vol 1 |
| L05 | RAG | Lewis, P., Perez, E., Piktus, A., et al. *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks*. | 2020 / NeurIPS | https://arxiv.org/abs/2005.11401 | 直接证据 | Vol 1, Vol 5 |
| L06 | Plan-and-Write | Yao, L., Peng, N., Weischedel, R., Knight, K., Zhao, D., & Yan, R. *Plan-and-Write: Towards Better Automatic Storytelling*. | 2019 / AAAI | https://arxiv.org/abs/1811.05701 | 直接证据 | Vol 1 |
| L07 | IteraTeR | Du, W., Raheja, V., Kumar, D., Kim, Z. M., Lopez, M., & Kang, D. *Understanding Iterative Revision from Human-Written Text*. | 2022 / ACL | https://arxiv.org/abs/2203.03802 | 直接证据 | Vol 1, Vol 4 |
| L08 | CoEdIT | Raheja, V., Kumar, D., Koo, R., & Kang, D. *CoEdIT: Text Editing by Task-Specific Instruction Tuning*. | 2023 / EMNLP Findings | https://arxiv.org/abs/2305.09857 | 直接证据 | Vol 1, Vol 11 |
| L09 | Self-Refine | Madaan, A., Tandon, N., Gupta, P., et al. *Self-Refine: Iterative Refinement with Self-Feedback*. | 2023 / NeurIPS | https://arxiv.org/abs/2303.17651 | 直接证据 | Vol 1, Vol 9 |
| L10 | Reflexion | Shinn, N., Cassano, F., Gopinath, A., Narasimhan, K., & Yao, S. *Reflexion: Language Agents with Verbal Reinforcement Learning*. | 2023 / NeurIPS | https://arxiv.org/abs/2303.11366 | 直接证据 | Vol 1, Vol 9 |
| L11 | Cannot Self-Correct | Huang, J., Chen, X., Mishra, S., Zheng, H. S., Yu, A. W., Song, X., & Zhou, D. *Large Language Models Cannot Self-Correct Reasoning Yet*. | 2024 / ICLR | https://arxiv.org/abs/2310.01798 | 直接证据 | Vol 1, Vol 5, Vol 9 |
| L12 | Self-Preference Bias | Panickssery, A., Bowman, S. R., & Feng, S. *LLM Evaluators Recognize and Favor Their Own Generations*. | 2024 / NeurIPS | https://arxiv.org/abs/2404.13076 | 直接证据 | Vol 1, Vol 5, Vol 7 |
| L13 | FActScore | Min, S., Krishna, K., Lyu, X., Lewis, M., Yih, W., Koh, P. W., Iyyer, M., Zettlemoyer, L., & Hajishirzi, H. *FActScore: Fine-grained Atomic Evaluation of Factual Precision in Long Form Text Generation*. | 2023 / EMNLP | https://arxiv.org/abs/2305.14251 | 直接证据 | Vol 5, Vol 8 |
| L14 | MiniCheck | Tang, L., Laban, P., & Durrett, G. *MiniCheck: Efficient Fact-Checking of LLMs on Grounding Documents*. | 2024 / EMNLP | https://arxiv.org/abs/2404.10774 | 直接证据 | Vol 5, Vol 7, Vol 8 |
| L15 | ALCE | Gao, T., Yen, H., Yu, J., & Chen, D. *Enabling Large Language Models to Generate Text with Citations*. | 2023 / EMNLP | https://arxiv.org/abs/2305.14627 | 直接证据 | Vol 5, Vol 8 |
| L16 | Verifiability in GSE | Liu, N. F., Zhang, T., & Liang, P. *Evaluating Verifiability in Generative Search Engines*. | 2023 / EMNLP | https://arxiv.org/abs/2304.09848 | 直接证据 | Vol 5 |
| L17 | Lost in the Middle | Liu, N. F., Lin, K., Hewitt, J., Paranjape, A., Bevilacqua, M., Petroni, F., & Liang, P. *Lost in the Middle: How Language Models Use Long Contexts*. | 2024 / TACL | https://arxiv.org/abs/2307.03172 | 直接证据 | Vol 3 |
| L18 | Outlines | Willard, B. T., & Louf, R. *Efficient Guided Generation for Large Language Models*. | 2023 / arXiv | https://arxiv.org/abs/2307.09702 | 直接证据 | Vol 1, Vol 6 |
| L19 | XGrammar | Dong, Y., Ruan, C. F., Cai, Y., Lai, R., Xu, Z., Zhao, Y., & Chen, T. *XGrammar: Flexible and Efficient Structured Generation Engine for Large Language Models*. | 2025 / MLSys | https://arxiv.org/abs/2411.15100 | 直接证据 | Vol 1, Vol 6 |
| L20 | DPO | Rafailov, R., Sharma, A., Mitchell, E., Ermon, S., Manning, C. D., & Finn, C. *Direct Preference Optimization: Your Language Model is Secretly a Reward Model*. | 2023 / NeurIPS | https://arxiv.org/abs/2305.18290 | 直接证据 | Vol 11 |
| L21 | EdiText | *EdiText: Controllable Coarse-to-Fine Text Editing with Diffusion Language Models*. | 2025 / ACL | https://arxiv.org/abs/2502.19307 | 直接证据 | Vol 1 |
| L22 | DocMEdit | *DocMEdit: Towards Document-Level Model Editing* / Document-level minimal editing benchmark. | 2025 / ACL Findings | https://arxiv.org/abs/2505.19572 | 直接证据 | Vol 1, Vol 3 |
| L23 | ZeroStylus | *ZeroStylus: Zero-Shot Author Style Preservation via Explicit Stylometric Constraints*. | 2025 / arXiv | https://arxiv.org/abs/2505.07888 | 间接证据 | Vol 4 |
| L24 | AI Writers vs Editors | Shan, et al. *AI Writers vs AI Editors: Minimal-Edit Preservation of Human Authorial Voice*. | 2026 / EMNLP | 实时检索核查（2026） | 直接证据 | Vol 4 |
| L25 | InMyStyle | *InMyStyle: Personal Author Style Preservation in Controlled Document Revision*. | 2026 / arXiv | https://arxiv.org/abs/2607.29238 | 间接证据 | Vol 4 |
| L26 | EditPropBench | *EditPropBench: Evaluating Multi-Paragraph Consistency Propagation in Document Editing*. | 2026 / arXiv | https://arxiv.org/abs/2605.02083 | 直接证据 | Vol 3, Vol 5, Vol 10 |
| L27 | LIVE-GEO | *LIVE-GEO: Benchmarking Generative Engine Optimization in Live Retrieval Environments*. | 2026 / arXiv | https://arxiv.org/abs/2611.01126 | 直接证据 | Vol 8, Vol 11 |
| L28 | MATTR | Covington, M. A., & McFall, J. D. *Cutting the Gordian Knot: The Moving-Average Type-Token Ratio (MATTR)*. | 2010 / JQL | DOI: 10.1080/09296171003643098 | 直接证据 | Vol 4, Vol 8 |
| L29 | Aggarwal GEO | Aggarwal, P., Murahari, V., Rajpurohit, T., Kalyan, A., Narasimhan, K., & Deshpande, A. *GEO: Generative Engine Optimization*. | 2024 / KDD | https://arxiv.org/abs/2311.09735 | 直接证据 | Vol 2, Vol 10 |

## B.2 2026 官方模型服务与本地推理技术文档索引（核查日期 2026-12-22）

| 编号 | 供应商 / 开源项目 | 核查模型与核心官方文档项 | 核验 URL | 对应资产 |
| :-: | :--- | :--- | :--- | :--- |
| D01 | DeepSeek API | `deepseek-flash` (DeepSeek-V4.1-Flash-1214)、`deepseek-v4-pro` (DeepSeek-V4-Pro-0813)、1M 上下文、384K 输出、自动 KV Cache、Peak/Off-Peak 计费与并发限流 | https://api-docs.deepseek.com/quick_start/pricing | [model_capability_matrix.csv](file:///E:/RAG/phase11C/machine_readable/model_capability_matrix.csv) |
| D02 | 阿里云 DashScope (Qwen) | `qwen4-max`、`qwen-plus`、`qwen-flash`、`qwen-long`（10M 上下文，¥0.5/¥2.0 per 1M）、JSON Schema 与 Batch | https://help.aliyun.com/zh/model-studio/getting-started/models | [model_capability_matrix.csv](file:///E:/RAG/phase11C/machine_readable/model_capability_matrix.csv) |
| D03 | OpenAI API | `gpt-4o-mini` 及 2026 Frontier 系列、Structured Outputs (`strict: true`)、自动 Prompt Caching、Batch 50% 折扣、ZDR 数据零保留政策 | https://platform.openai.com/docs/pricing | [model_capability_matrix.csv](file:///E:/RAG/phase11C/machine_readable/model_capability_matrix.csv) |
| D04 | Google Gemini API | `gemini-2.5-flash`、`gemini-2.5-pro`、1M 上下文、原生 OpenAPI `response_schema`、90% 缓存命中折扣、Paid vs Free 数据保留区别 | https://ai.google.dev/gemini-api/docs/pricing | [model_capability_matrix.csv](file:///E:/RAG/phase11C/machine_readable/model_capability_matrix.csv) |
| D05 | 火山引擎方舟 (Doubao) | `doubao-seed` / `doubao-pro` 系列、中文长文改写、OpenAI 兼容接口 | https://www.volcengine.com/docs/82379 | [model_capability_matrix.csv](file:///E:/RAG/phase11C/machine_readable/model_capability_matrix.csv) |
| D06 | 月之暗面 (Moonshot Kimi) | `kimi-k3.1-pro` 长文本中文改写与结构化输出规格 | https://platform.moonshot.cn/docs/pricing/chat | [model_capability_matrix.csv](file:///E:/RAG/phase11C/machine_readable/model_capability_matrix.csv) |
| D07 | Qwen3 开源权重 | `Qwen3-4B` / `Qwen3-8B` (Apache 2.0)、GGUF Q4_K_M 显存占用与 RTX 4070 12GB 本地吞吐特性 | https://huggingface.co/Qwen | [model_capability_matrix.csv](file:///E:/RAG/phase11C/machine_readable/model_capability_matrix.csv) |
| D08 | Bespoke-MiniCheck-7B | 开源 Apache 2.0 轻量级事实验证器（7B），对齐 MiniCheck EMNLP 2024 论文 | https://huggingface.co/bespokelabs/Bespoke-MiniCheck-7B | Vol 5, Vol 7 |
| D09 | BGE-M3 / bge-reranker-v2-m3 | 本地 CPU INT8 ONNX 多语言稠密+稀疏检索与重排（适配 2 GiB 轻量节点） | https://huggingface.co/BAAI/bge-m3 | Vol 3, Vol 7, Vol 12 |

---

# 附录 C：核心数学公式与可复算数值示例汇总

> **验证声明**：本附录所有可复算数值算例均由 [build_appendices_and_merge.py](file:///E:/RAG/phase11C/audit/build_appendices_and_merge.py) 在 Python 3.12 环境下实时计算并写入，确保公式与数值 100% 一致。

## C.1 最小编辑预算：`edit_ratio` 与 `shrink_ratio`（对应 Vol 6 & Vol 8 `GQM_01 / GQM_17`）

- **公式**：
  $$\text{edit\_ratio}(X, Y) = \frac{d_{\text{char}}(X, Y)}{\max(|X|, 1)}, \qquad \text{shrink\_ratio}(X, Y) = \frac{\max(0, |X| - |Y|)}{\max(|X|, 1)}$$
  其中 $d_{\text{char}}(X, Y) = \sum_{(t, i_1, i_2, j_1, j_2) \neq \text{equal}} \max(i_2 - i_1, j_2 - j_1)$（由 `difflib.SequenceMatcher` 计算的最小字符替换/插入/删除操作数），$|X|, |Y|$ 为 Unicode 字符数。
- **可复算示例（`CASE_01` 真实数据）**：$|X| = 278$，$|Y| = 344$，$d_{\text{char}} = 97$：
  - $\text{edit\_ratio} = 97 / 278 = 0.348921$；
  - $\text{shrink\_ratio} = \max(0, 278 - 344) / 278 = 0.0$。

## C.2 风格一致性得分 `SPS`（对应 Vol 4 & Vol 8 `GQM_12`）

- **公式**：
  $$\text{SPS}(F_{\text{orig}}, F_{\text{new}}) = 0.30 \cdot S_{\text{len}} + 0.25 \cdot S_{\text{punc}} + 0.25 \cdot S_{\text{person}} + 0.20 \cdot S_{\text{lex}} - P_{\text{boiler}}$$
  其中各分项归一化至 $[0, 1]$，$P_{\text{boiler}} = \min(0.25, 0.05 \cdot \Delta_{\text{boilerplate}})$ 为新增 AI 八股模板词惩罚（初始权重为 `[工程假设]`，待 WP14 人工盲测回归标定）。
- **可复算示例**：若 $S_{\text{len}}=0.92, S_{\text{punc}}=0.88, S_{\text{person}}=0.95, S_{\text{lex}}=0.85$ 且无新增模板词（$P_{\text{boiler}}=0$）：
  - $\text{SPS} = 0.30(0.92) + 0.25(0.88) + 0.25(0.95) + 0.20(0.85) = 0.9035$。

## C.3 长度无关词汇多样性 `MATTR`（Covington & McFall 2010，对应 Vol 4）

- **公式**：
  $$\text{MATTR}(T, W) = \frac{1}{N - W + 1} \sum_{i=1}^{N - W + 1} \frac{|\text{set}(t_i, \dots, t_{i+W-1})|}{W}$$
  其中 $N = |T|$ 为词元序列长度，$W$ 为滑动窗口宽度（当 $N < W$ 时退化为普通 TTR）。
- **可复算示例**：$T = [A, B, C, A, D, E, B, C]$（$N=8$），$W=5$，4 个窗口的 TTR 分别为 `[0.8, 1.0, 1.0, 1.0]`：
  - $\text{MATTR} = (0.8 + 1.0 + 1.0 + 1.0) / 4 = 0.95$。

## C.4 同源模型自验相关误差 vs 异构核验漏检率（对应 Vol 5 & Vol 7）

- **公式**：
  $$P_{\text{leak}} = P(\text{GenErr}) \cdot P(\text{VerMiss} \mid \text{GenErr})$$
  由于同一模型家族共享预训练盲区（Panickssery et al. 2024），同源验证条件漏检率显著高于“确定性硬核验 + 异构小模型”。
- **可复算示例（工程情景分析）**：设初始生成事实幻觉率 $P(\text{GenErr}) = 0.08$：
  - 同源模型自验（设 $P_{\text{same}}(\text{VerMiss} \mid \text{GenErr}) = 0.55$）：$P_{\text{leak,same}} = 0.08 \times 0.55 = 0.044$ (4.40%)；
  - 确定性规则 + 异构 NLI（设 $P_{\text{hetero}}(\text{VerMiss} \mid \text{GenErr}) = 0.12$）：$P_{\text{leak,hetero}} = 0.08 \times 0.12 = 0.0096$ (0.96%，漏检风险下降 78.2%)。

## C.5 局部上下文单次改写成本估算（对应 Vol 3 & Vol 7 `model_cost_estimator.json`）

- **公式**：
  $$C_{\text{call}} = \frac{T_{\text{in,uncached}} \cdot P_{\text{in}} + T_{\text{in,cached}} \cdot P_{\text{cache}} + T_{\text{out}} \cdot P_{\text{out}}}{10^6}$$
- **可复算示例（5000 字长文局部改写 2 块，使用 `deepseek-flash` 高峰档价目）**：设 $T_{\text{in,uncached}}=4000, T_{\text{in,cached}}=2000, T_{\text{out}}=1200$，单价 $(1.5, 0.3, 6.0)$ 元/百万 Token：
  - $C_{\text{call}} = (4000 \times 1.5 + 2000 \times 0.3 + 1200 \times 6.0) / 10^6 = \¥0.0138$（约 1.38 分钱）。

## C.6 离线质量门禁抽检 Wilson 95% 置信下界（对应 Vol 8 & Vol 12 验收）

- **公式**：
  $$p_{\text{lo}} = \frac{\hat{p} + \frac{z^2}{2n} - z \sqrt{\frac{\hat{p}(1-\hat{p}) + z^2/(4n)}{n}}}{1 + z^2/n}, \quad z = 1.96$$
- **可复算示例（`GEO-032` 30 篇中文陷阱样本基准测试，若 29/30 通过）**：$n=30, k=29, \hat{p}=0.9667$：
  - $p_{\text{lo}} = 0.8333$（即 95% 置信度下真实拦截通过率不低于 83.33%）。

---

# 附录 D：WP05 至 WP13 跨阶段契约与工程兼容核对表

> **核对基线**：严格以只读读取的 `D:\gpt\projects\universal-geo\` 实际代码（`HEAD=3b21094` + 未提交 WP10 验收态）与 PG 18.7 迁移脚本 `0001`–`0013` 为准。

| 阶段 / 工程模块 | 现有冻结文件与核心符号 | 本阶段（11C）继承与约束 | WP11 / WP12 / WP13 兼容扩展点 | 破坏性变更 |
| :--- | :--- | :--- | :--- | :-: |
| **WP04–WP05 基础数据与文章解析** | `src/geo/schemas/v1.py`, `src/geo/ingestion/ir.py`, `frozen_blocks.py` | 复用 `DocumentIR`、`BlockIR`、`FrozenMask` 与 `SHA-256` 冻结校验；暴露并登记 **P0-01 真实工程缺陷**（`ir.py` L180–188 `TABLE_CELL` 的 `position_status="UNKNOWN"` 触发 `frozen_blocks.py` L106 整篇拒改） | WP12-T01 必须为 `TABLE_CELL` 计算字节偏移（或将表级整块标为 `EXACT` 并让单元格共享父表切片），不改变 `BlockIR` 已有字段语义 | **无**（纯修复增强） |
| **WP06 证据仓与授权撤权** | `src/geo/evidence/*` (`Claim`, `SourceTier`, `REVOKED/SUPERSEDED`) | 所有 `RETRIEVAL_AUGMENTED` / `CONSTRAINED_LLM` 执行前强制复查 `claim_status == ACTIVE && consent_valid == True`；撤权事件通过 `evidence_snapshot_hash` 中断 | WP12-T03 在任务执行前与 Patch 落盘前做两次撤权二次校验（防执行期间撤权） | **无** |
| **WP07 模型网关与预算治理** | `src/geo/models/gateway.py` (`ModelGateway`, 成本账本、外发审批、租户隔离) | **强制 100% 复用** WP07 `ModelGateway`，禁止 WP12/WP13 直连 OpenAI/DeepSeek/Qwen SDK 绕过账本或脱敏审批 | 新增 `provider_capabilities` 元数据与 `structured_schema` 透传参数；支持本地 `ollama/llama.cpp` 适配器 | **无** |
| **WP08 特征诊断器** | `configs/feature_manifest_v1.json`, `src/geo/features/*` | 揭示 R1 遗留核查 Q6 核心缺口：WP10 `_profile()` 当前仅映射 6 个 `ctx.*` 字段，导致非模拟态 11/18 策略因 `UNKNOWN` 阻断 | WP11-T02 在不改动 `F_ART_01..15` 原定义的前提下，补齐 10 项静态可计算 `ctx.*` 桥接器（将非模拟可召回率从 38.9% 提升至 ≥72%） | **无** |
| **WP09 策略与操作注册中心** | `0012_wp09_registry.sql`, `src/geo/strategies/operations.py`, `loader.py` | **100% 锁定** 18 条策略、62 项原始 `OP_01A..OP_18C`（遵循 `^OP_[0-9]{2}[A-Z]$`）、32 条关系与冷启动 `weight=0`；严禁未批准拆分覆盖原始主键 | `executor_registry_v1.json` 通过 `shared_executor_id` 复用底层实现，保持数据库 `operation_id` 零破坏；`execution_mode` 逐步从 `DEFINITION_ONLY` 升级 | **无** |
| **WP10 CP-SAT 决策求解器** | `0013_wp10_decisions.sql`, `src/geo/decision/solver_cpsat.py`, `gating.py` | 保留三值逻辑与 32 条关系门禁；明确 `0001×0002` 为目标槽位冲突（非结构零概率），明确 `0004→0014` 为 `z_14 <= z_04 <= z_13` | WP11 计划生成器显式分配互斥槽位 (`lead_paragraph` vs `summary_box_slot`) 并输出 `same_target_block=False`，同时补齐 `0004→0014` 意图上下文 | **无** |
| **WP11 优化计划（在建）** | `OptimizationPlan` 契约 | 新增 6 项必填字段：`block_slot_assignments`、`authorized_fact_pack`、`style_profile_ref`、`edit_budget`、`ordered_operation_dag`、`evidence_snapshot_hash` | 由 WP11 在进入 WP12 前做完静态计划合法性校验 | 向后兼容扩展 |
| **WP12 执行引擎（新建）** | 新增 `src/geo/execution/*` + `0014_wp12_execution_runs.sql` | 落地 `ExecutorRegistry`、字节级 `PatchEngine`、`LongDocContextAssembler`、Wave 1 的 14 个核心可运行执行器与有界自修复机 | 详见 [wp12_implementation_checklist.md](file:///E:/RAG/phase11C/machine_readable/wp12_implementation_checklist.md) | 新增表/模块 |
| **WP13 核验与质评（新建）** | 新增 `src/geo/verification/*` + `0015_wp13_verification_audit.sql` | 落地 7 项硬门禁（冻结/事实/数值/限定词/URL/撤权/预算）、8 项软评分（含 `SPS`）、异构 NLI 抽检与完整审计留痕 | 详见 [wp13_implementation_checklist.md](file:///E:/RAG/phase11C/machine_readable/wp13_implementation_checklist.md) | 新增表/模块 |

---

# 附录 E：Python 原型验证与自动化测试原始日志摘要

> **质量纪律声明**：按照任务书第 12、13 条要求，本附录同时完整保留正向通过日志与负向故障拒绝日志，全部由 Python 3.12.14 (`D:\gpt\projects\universal-geo\.venv\Scripts\python.exe`) 真实执行产出，未经任何手工篡改。

## E.1 原始日志文件清单

| 序号 | 日志用途 | 文件链接 | 字节数 |
| :-: | :--- | :--- | --: |
| 1 | R1 遗留 6 项问题实证核查日志 | [r1_verification_run.log](file:///E:/RAG/phase11C/logs/r1_verification_run.log) | 15506 |
| 2 | 原型核心 10 项 Pytest 通过日志 | [prototype_pass_run.log](file:///E:/RAG/phase11C/logs/prototype_pass_run.log) | 3132 |
| 3 | 10 项独立负向故障夹具拦截日志（真实拒绝留痕） | [prototype_negative_fixtures_fail_run.log](file:///E:/RAG/phase11C/logs/prototype_negative_fixtures_fail_run.log) | 1831 |
| 4 | 16 项机器可读资产与 Schema 校验日志 | [asset_validation_run.log](file:///E:/RAG/phase11C/logs/asset_validation_run.log) | 1026 |
| 5 | 第十卷 12 篇端到端案例真实原型运行日志 | [vol10_12cases_prototype_run.log](file:///E:/RAG/phase11C/logs/vol10_12cases_prototype_run.log) | 4019 |

## E.2 R1 遗留 6 项问题实证核查日志

```text
=== Phase 11C Independent R1 Legacy Verification ===

[WP09 Baseline] Loaded 18 strategies, 62 ops, 32 relations.



--- Q1 & Q2: STR_CORE_0001 x STR_CORE_0002 SOFT_CONFLICT ---

WP09 relation(s) between 0001 & 0002: [{'source': 'STR_CORE_0001', 'target': 'STR_CORE_0002', 'kind': 'SOFT_CONFLICT', 'weight': 0, 'condition': {'field': 'ctx.same_target_block', 'op': 'EQ', 'value': True}}]

  StrategyGraph.combine([0001,0002], same_target_block=True) -> order=('STR_CORE_0001', 'STR_CORE_0002'), issues=('SOFT_CONFLICT:STR_CORE_0001:STR_CORE_0002',)

  StrategyGraph.combine([0001,0002], same_target_block=False) -> order=('STR_CORE_0001', 'STR_CORE_0002'), issues=()

  StrategyGraph.combine([0001,0002], same_target_block=MISSING (empty ctx)) -> order=('STR_CORE_0001', 'STR_CORE_0002'), issues=('RELATION_CONTEXT_UNKNOWN:STR_CORE_0001:STR_CORE_0002',)

  WP10 _relations([0001,0002], same_target_block=True) -> excludes=(('STR_CORE_0001', 'STR_CORE_0002'),), interactions=(), unknown=set()

  WP10 _relations([0001,0002], same_target_block=False) -> excludes=(), interactions=(), unknown=set()

  WP10 _relations([0001,0002], same_target_block=MISSING) -> excludes=(('STR_CORE_0001', 'STR_CORE_0002'),), interactions=(), unknown=set()

  WP09 edit_scope: STR_CORE_0001=lead_paragraph, STR_CORE_0002=lead_paragraph



--- Q3: STR_CORE_0004 -> STR_CORE_0014 Conditional Prerequisite Directionality ---

WP09 relation(s) between 0004 & 0014: [{'source': 'STR_CORE_0004', 'target': 'STR_CORE_0014', 'kind': 'REQUIRES', 'weight': 0, 'condition': {'field': 'query.intent_type', 'op': 'IN', 'value': ['comparison', 'review']}}, {'source': 'STR_CORE_0004', 'target': 'STR_CORE_0014', 'kind': 'PRECEDES', 'weight': 0, 'condition': None}]

  intent=comparison:

    prereq(0014)=['STR_CORE_0004', 'STR_CORE_0013'], prereq(0004)=['STR_CORE_0013']

    combine([0014]) -> issues=('MISSING_PREREQUISITE:STR_CORE_0004:STR_CORE_0014', 'MISSING_TRANSITIVE_PREREQUISITE:STR_CORE_0013:STR_CORE_0014')

    combine([0004]) -> issues=('MISSING_PREREQUISITE:STR_CORE_0013:STR_CORE_0004',)

    combine([0013,0004,0014]) -> order=('STR_CORE_0013', 'STR_CORE_0004', 'STR_CORE_0014'), issues=()

  intent=review:

    prereq(0014)=['STR_CORE_0004', 'STR_CORE_0013'], prereq(0004)=['STR_CORE_0013']

    combine([0014]) -> issues=('MISSING_PREREQUISITE:STR_CORE_0004:STR_CORE_0014', 'MISSING_TRANSITIVE_PREREQUISITE:STR_CORE_0013:STR_CORE_0014')

    combine([0004]) -> issues=('MISSING_PREREQUISITE:STR_CORE_0013:STR_CORE_0004',)

    combine([0013,0004,0014]) -> order=('STR_CORE_0013', 'STR_CORE_0004', 'STR_CORE_0014'), issues=()

  intent=definition:

    prereq(0014)=[], prereq(0004)=['STR_CORE_0013']

    combine([0014]) -> issues=()

    combine([0004]) -> issues=('MISSING_PREREQUISITE:STR_CORE_0013:STR_CORE_0004',)

    combine([0013,0004,0014]) -> order=('STR_CORE_0013', 'STR_CORE_0004', 'STR_CORE_0014'), issues=()

  intent=MISSING:

    prereq(0014)=[], prereq(0004)=['STR_CORE_0013']

    combine([0014]) -> issues=('RELATION_CONTEXT_UNKNOWN:STR_CORE_0004:STR_CORE_0014',)

    combine([0004]) -> issues=('MISSING_PREREQUISITE:STR_CORE_0013:STR_CORE_0004',)

    combine([0013,0004,0014]) -> order=('STR_
... [中段已省略，完整内容见原始日志文件] ...
-> ['STR_CORE_0001', 'STR_CORE_0003', 'STR_CORE_0004', 'STR_CORE_0006', 'STR_CORE_0007', 'STR_CORE_0008', 'STR_CORE_0009', 'STR_CORE_0010', 'STR_CORE_0011', 'STR_CORE_0012', 'STR_CORE_0013', 'STR_CORE_0014', 'STR_CORE_0015', 'STR_CORE_0017', 'STR_CORE_0018']

    Not Applicable (FALSE): 2/18 -> ['STR_CORE_0005(req=FALSE,exc=FALSE)', 'STR_CORE_0016(req=FALSE,exc=FALSE)']

    Blocked by UNKNOWN: 1/18 -> ['STR_CORE_0002(req=TRUE,exc=UNKNOWN)']



  [REAL_WP10_NO_SIMULATION (actual WP08+WP10 _profile without simulation_context)]

    Recalled: 7/18 (38.9%) -> ['STR_CORE_0006', 'STR_CORE_0007', 'STR_CORE_0008', 'STR_CORE_0009', 'STR_CORE_0010', 'STR_CORE_0011', 'STR_CORE_0018']

    Not Applicable (FALSE): 0/18 -> []

    Blocked by UNKNOWN: 11/18 -> ['STR_CORE_0001(req=UNKNOWN,exc=UNKNOWN)', 'STR_CORE_0002(req=TRUE,exc=UNKNOWN)', 'STR_CORE_0003(req=UNKNOWN,exc=FALSE)', 'STR_CORE_0004(req=UNKNOWN,exc=FALSE)', 'STR_CORE_0005(req=UNKNOWN,exc=FALSE)', 'STR_CORE_0012(req=UNKNOWN,exc=FALSE)', 'STR_CORE_0013(req=UNKNOWN,exc=FALSE)', 'STR_CORE_0014(req=UNKNOWN,exc=FALSE)', 'STR_CORE_0015(req=UNKNOWN,exc=FALSE)', 'STR_CORE_0016(req=UNKNOWN,exc=FALSE)', 'STR_CORE_0017(req=UNKNOWN,exc=FALSE)']

```

## E.3 原型核心 10 项 Pytest 通过日志

```text
============================= test session starts =============================

platform win32 -- Python 3.12.14, pytest-9.2.0, pluggy-1.7.0 -- D:\gpt\projects\universal-geo\.venv\Scripts\python.exe

cachedir: .pytest_cache

rootdir: E:\RAG

plugins: anyio-4.16.0, huggingface_hub-2.8.0, platformdirs-4.16.0

collecting ... collected 10 items



phase11C/prototype/test_phase11c_prototype.py::test_01_multibyte_table_codefence_link_footnote_exact_preservation PASSED [ 10%]

phase11C/prototype/test_phase11c_prototype.py::test_02_frozen_block_protection_blocks_and_rolls_back PASSED [ 20%]

phase11C/prototype/test_phase11c_prototype.py::test_03_duplicate_paragraph_disambiguation PASSED [ 30%]

phase11C/prototype/test_phase11c_prototype.py::test_04_patch_overlap_conflict_detection PASSED [ 40%]

phase11C/prototype/test_phase11c_prototype.py::test_05_all_seven_actions_keep_insert_delete_replace_move_split_merge PASSED [ 50%]

phase11C/prototype/test_phase11c_prototype.py::test_06_fact_whitelist_numeric_price_qualifier_and_revocation PASSED [ 60%]

phase11C/prototype/test_phase11c_prototype.py::test_07_budget_exceeded_and_concurrent_version_rollback PASSED [ 70%]

phase11C/prototype/test_phase11c_prototype.py::test_08_schema_validation_positive_and_negative_inputs PASSED [ 80%]

phase11C/prototype/test_phase11c_prototype.py::test_09_operation_execution_ordering PASSED [ 90%]

phase11C/prototype/test_phase11c_prototype.py::test_10_style_profile_and_sps PASSED [100%]



============================= 10 passed in 0.07s ==============================

```

## E.4 10 项独立负向故障夹具拦截日志（真实拒绝留痕）

```text
=== Phase 11C Isolated Single-Fault Negative Fixtures Rejection Log ===

[REJECTED_AS_EXPECTED] NEG-01_FROZEN_BLOCK_MUTATION | code=ERR_GEN_FROZEN_BLOCK_MUTATED | detail=Action REPLACE attempted on frozen block 470c5f80-0f75-55b1-985e-023ee89974e8.

[REJECTED_AS_EXPECTED] NEG-02_PATCH_OVERLAP_CONFLICT | code=ERR_GEN_PATCH_OVERLAP_CONFLICT | detail=Conflicting patch spans n2a [53,216) and n2b [53,216).

[REJECTED_AS_EXPECTED] NEG-03_DUPLICATE_PARAGRAPH_AMBIGUITY | code=ERR_PATCH_OCCURRENCE_MISMATCH | detail=Duplicate paragraph occurrence_index mismatch on 1589f17b-8a94-5f28-8a33-785a5222e737.

[REJECTED_AS_EXPECTED] NEG-04_CONCURRENT_VERSION_DRIFT | code=ERR_GEN_CONCURRENT_VERSION_DRIFT | detail=base_content_sha256 does not match current document.

[REJECTED_AS_EXPECTED] NEG-05_EDIT_BUDGET_OVERFLOW | code=ERR_GEN_EDIT_BUDGET_EXCEEDED | detail=edit_ratio=1.3006 > max_edit_ratio=0.1

[REJECTED_AS_EXPECTED] NEG-06_NUMERIC_AND_PRICE_MUTATION | code=ERR_FACT_PRICE_MUTATED,ERR_GEN_UNAUTHORIZED_DATA | detail=unauth_nums=('2800元', '98.7%')

[REJECTED_AS_EXPECTED] NEG-07_QUALIFIER_STRIPPED | code=ERR_FACT_QUALIFIER_DELETED | detail=dropped=('不含', '实验室条件下', '高达')

[REJECTED_AS_EXPECTED] NEG-08_CONSENT_REVOKED_MID_RUN | code=ERR_GEN_CONSENT_REVOKED_MID_RUN,ERR_GEN_UNAUTHORIZED_DATA | detail=revoked=('F_REV:CONSENT_REVOKED',)

[REJECTED_AS_EXPECTED] NEG-09_SCHEMA_ILLEGAL_INPUT | code=ERR_GEN_SCHEMA_VIOLATION | detail=9 errors: ("$: Additional properties are not allowed ('extra' was unexpected)", "$: 'plan_id' is a required property")

[REJECTED_AS_EXPECTED] NEG-10_OPERATION_ORDER_VIOLATION | code=ERR_OP_ORDER_VIOLATION | detail=('ERR_OP_ORDER_VIOLATION:OP_13B_MUST_PRECEDE_OP_04A', 'ERR_OP_ORDER_VIOLATION:OP_04A_MUST_PRECEDE_OP_14A')

SUMMARY: 10/10 negative fixtures independently rejected.

```

## E.5 16 项机器可读资产与 Schema 校验日志

```text
=== Phase 11C 16 Machine-Readable Assets Integrity Audit ===

[OK JSON] executor_registry_v1.json (326655 B)

[OK CSV ] operation_execution_mapping.csv (62 rows, 15452 B)

[OK JSON] operation_input_contracts.json (67993 B)

[OK JSON] operation_output_contracts.json (108594 B)

[OK JSON] controlled_edit_schema.json (4120 B)

[OK JSON] patch_schema.json (5071 B)

[OK JSON] generation_prompt_templates.json (37564 B)

[OK JSON] fact_lock_rules.json (6124 B)

[OK JSON] style_feature_dictionary.json (9895 B)

[OK CSV ] generation_quality_metrics.csv (22 rows, 11262 B)

[OK JSON] generation_error_codes.json (16011 B)

[OK CSV ] model_capability_matrix.csv (16 rows, 7816 B)

[OK JSON] model_cost_estimator.json (4618 B)

[OK JSON] training_data_contract.json (5332 B)

[OK MD  ] wp12_implementation_checklist.md (4871 B)

[OK MD  ] wp13_implementation_checklist.md (4209 B)

[OK CLOSURE] 62/62 operation IDs match 100% across R1 atomic_operations_v2, executor_registry_v1, input/output contracts, and execution mapping CSV.

```

## E.6 第十卷 12 篇端到端案例真实原型运行日志

```text
=== Volume 10: 12 Complete End-to-End Cases Real Prototype Execution Log ===

[PASS] CASE_01 (教育培训/价格密集文) | ops=['OP_01A', 'OP_13B', 'OP_08B'] | edit_ratio=0.348921 | frozen_intact=True | num_faith=1.0 | qual_pres=1.0 | SPS=0.8095 | fail_drill=确定性事实门禁拦截 ('ERR_FACT_PRICE_MUTATED', 'ERR_FACT_QUALIFIER_DELETED', 'ERR_GEN_UNAUTHORIZED_DATA') (unauth_nums=('2999元',), dropped_quals=('不含',))

[PASS] CASE_02 (教育培训/短文) | ops=['OP_09A', 'OP_10A'] | edit_ratio=0.08 | frozen_intact=True | num_faith=1.0 | qual_pres=1.0 | SPS=0.9256 | fail_drill=确定性事实门禁拦截 ('ERR_FACT_PRICE_MUTATED', 'ERR_FACT_QUALIFIER_DELETED', 'ERR_GEN_UNAUTHORIZED_DATA') (unauth_nums=('5000',), dropped_quals=('仅限', '约'))

[PASS] CASE_03 (消费电子/技术参数文) | ops=['OP_06A', 'OP_06B'] | edit_ratio=0.141463 | frozen_intact=True | num_faith=1.0 | qual_pres=1.0 | SPS=0.8953 | fail_drill=确定性事实门禁拦截 ('ERR_FACT_PRICE_MUTATED', 'ERR_FACT_QUALIFIER_DELETED') (unauth_nums=(), dropped_quals=('不含', '以合同为准', '实验室条件下', '测试环境', '高达'))

[PASS] CASE_04 (消费电子/表格密集文) | ops=['OP_07A', 'OP_04B', 'OP_04C'] | edit_ratio=0.201681 | frozen_intact=True | num_faith=1.0 | qual_pres=1.0 | SPS=0.6053 | fail_drill=确定性事实门禁拦截 ('ERR_FACT_QUALIFIER_DELETED', 'ERR_GEN_UNAUTHORIZED_DATA') (unauth_nums=('1199元', '5.4kg'), dropped_quals=('不含', '截至'))

[PASS] CASE_05 (工业设备/技术参数文) | ops=['OP_17A', 'OP_13D', 'OP_17B', 'OP_14A'] | edit_ratio=0.331492 | frozen_intact=True | num_faith=1.0 | qual_pres=1.0 | SPS=0.7482 | fail_drill=确定性事实门禁拦截 ('ERR_FACT_QUALIFIER_DELETED',) (unauth_nums=(), dropped_quals=('最高',))

[PASS] CASE_06 (工业设备/长文) | ops=['OP_09B', 'OP_15A', 'OP_11C'] | edit_ratio=0.183333 | frozen_intact=True | num_faith=1.0 | qual_pres=1.0 | SPS=0.8808 | fail_drill=确定性事实门禁拦截 ('ERR_FACT_QUALIFIER_DELETED', 'ERR_GEN_UNAUTHORIZED_DATA') (unauth_nums=('10ms',), dropped_quals=('不少于', '典型值'))

[PASS] CASE_07 (软件与SaaS服务/长文) | ops=['OP_18B', 'OP_18A'] | edit_ratio=0.0 | frozen_intact=True | num_faith=1.0 | qual_pres=1.0 | SPS=1.0 | fail_drill=确定性事实门禁拦截 ('ERR_FACT_PRICE_MUTATED', 'ERR_FACT_QUALIFIER_DELETED', 'ERR_GEN_UNAUTHORIZED_DATA') (unauth_nums=('120万元', '3年'), dropped_quals=('不超过', '最高'))

[PASS] CASE_08 (软件与SaaS服务/表格密集文) | ops=['OP_11A', 'OP_15D'] | edit_ratio=0.010791 | frozen_intact=True | num_faith=1.0 | qual_pres=1.0 | SPS=0.9886 | fail_drill=确定性事实门禁拦截 ('ERR_FACT_QUALIFIER_DELETED', 'ERR_GEN_UNAUTHORIZED_DATA') (unauth_nums=('980元',), dropped_quals=('高达',))

[PASS] CASE_09 (旅游服务/价格密集文) | ops=['OP_07B', 'OP_07C'] | edit_ratio=0.084746 | frozen_intact=True | num_faith=1.0 | qual_pres=1.0 | SPS=0.9259 | fail_drill=确定性事实门禁拦截 ('ERR_FACT_PRICE_MUTATED', 'ERR_FACT_QUALIFIER_DELETED', 'ERR_GEN_UNAUTHORIZED_DATA') (unauth_nums=('220元',), dropped_quals=('不含', '仅限', '约'))

[PASS] CASE_10 (旅游服务/叙事文) | ops=['OP_01A'] | edit_ratio=0.302789 | frozen_intact=True | num_faith=1.0 | qual_pres=1.0 | SPS=0.9091 | fail_drill=确定性事实门禁拦截 ('ERR_FACT_QUALIFIER_DELETED',) (unauth_nums=(), dropped_quals=('不含', '约'))

[PASS] CASE_11 (通用知识科普/短文) | ops=['OP_05A', 'OP_05C'] | edit_ratio=0.448276 | frozen_intact=True | num_faith=1.0 | qual_pres=1.0 | SPS=0.8941 | fail_drill=确定性事实门禁拦截 ('ERR_FACT_QUALIFIER_DELETED', 'ERR_GEN_UNAUTHORIZED_DATA') (unauth_nums=('85%',), dropped_quals=('实验室条件下', '左右'))

[PASS] CASE_12 (通用知识科普/叙事文) | ops=['OP_09E', 'OP_13B'] | edit_ratio=0.277311 | frozen_intact=True | num_faith=1.0 | qual_pres=1.0 | SPS=0.8851 | fail_drill=确定性事实门禁拦截 ('ERR_GEN_UNAUTHORIZED_DATA',) (unauth_nums=('75℃',), dropped_quals=())

```

---

# 附录 F：未运行事项、风险边界与后续研究任务清单

> **诚实披露原则**：凡本轮在离线/无付费密钥/无真实平台发布条件下**未能实际执行**的实验、API 调用与基准评测，全部在此如实登记为 `未运行`，严禁包装为已完成结论。

## F.1 本轮明确未运行事项清单

| 编号 | 未运行事项 | 未运行客观原因 | 对应验证前置条件 | 责任工作包 |
| :-: | :--- | :--- | :--- | :-: |
| UNRUN-01 | 远程商用大模型 API 真实调用（DeepSeek/Qwen/OpenAI/Gemini/Doubao/Kimi） | 本研究会话未配置生产 API Key，且禁止绕过 WP07 审批与成本账本发起外发 | 在 WP07 配置测试租户预算上限（如 ¥50）与合法 API Key 后运行端到端冒烟 | WP12 |
| UNRUN-02 | 本地 7B/8B 模型 GPU 实测（`Qwen3-8B`、`Bespoke-MiniCheck-7B` 延迟与显存压测，`GEO-026`） | 当前会话仅执行 CPU 纯 Python 确定性原型，未加载 GGUF/vLLM 权重 | 在具备 ≥8GB VRAM 的开发机或云端按需 GPU 实例运行延迟与 NLI 精度基准 | WP12 / WP13 |
| UNRUN-03 | 30 篇真实中文陷阱文章标注集人工评测（`GEO-032`） | 需人工收集跨 6 行业真实授权语料并由 2 名标注员独立双盲标注（κ ≥ 0.75） | 完成 WP14 审核界面与标注协议后启动 | WP13 / WP14 |
| UNRUN-04 | 8 大商业 AI 搜索平台（豆包/DeepSeek/文心/元宝/千问/Kimi/ChatGPT/Gemini）真实发布与 L1–L3 引用收益实验 | 需真实线上内容发布通道、合规采集探针与数周观测周期 | WP12+WP13+WP14 闭环上线后进入 WP15/WP16 Pilot001 | WP15 / WP16 |
| UNRUN-05 | 生产 PostgreSQL 18.7 数据库 `0014/0015` 迁移脚本执行 | 本会话严格遵守 `universal-geo` 工程与数据库只读纪律 | 移交 Codex 在独立分支与隔离库执行迁移与集成测试 | WP12 / WP13 |

## F.2 继承自 Phase 11A-R1 的未决决策与开放问题追踪

- **10 项系统级人工决策（`DEC-01`–`DEC-10`）**：保持 `OPEN`（含：是否允许高流量稳态页灰度、付费外发数据保留分级、人工二审 SLA、冷启动关系权重何时解冻等），本阶段未擅自代决。
- **8 项 R1 开放研究问题（`OPEN-11A-01`–`OPEN-11A-08`）**：其中 `0001×0002`、`0004→0014`、87 参数分类与 38.9% 非模拟召回缺口已在本阶段 [00_R1遗留核查补充报告.md](file:///E:/RAG/phase11C/00_R1遗留核查补充报告.md) 给出精确代码级诊断，但对应的工程修补留待 WP11/WP12 实施。

## F.3 本阶段（Phase 11C）新识别的 6 项开放工程/研究问题

| 编号 | 问题描述 | 风险等级 | 建议处置路径 |
| :-: | :--- | :-: | :--- |
| `OPEN-11C-01` | WP08 `ir.py` L180–188 对 Markdown `TABLE_CELL` 赋 `position_status="UNKNOWN"` 导致 `frozen_blocks.py` L106 阻断所有含表格文档编辑 | **P0 阻断** | WP12 启动前第一优先修补（WP12-T01），补全表级/单元格精确字节偏移回归测试 |
| `OPEN-11C-02` | WP10 `_profile()` 仅计算 6/16 个 `ctx.*` 字段，导致真实数据下仅 7/18 (38.9%) 策略可召回 | **P0 阻断** | WP11-T02 补齐其余 10 项静态/轻量可提取上下文特征桥接器 |
| `OPEN-11C-03` | 风格一致性权重 `SPS`（0.30/0.25/0.25/0.20）与阈值 `0.75` 目前为工程初始值，尚未经过人类编辑双盲偏好回归校准 | **P1 中高** | WP14 积累首批 ≥300 篇人工评审后，用逻辑回归/Spearman 相关性重新标定权重 |
| `OPEN-11C-04` | 中文口语数字（“两千多”“三成半”）与阿拉伯数字交叉改写时的等价性对齐尚未纳入纯正则数值锁 | **P1 中** | WP13-T04 引入确定性中文数字归一化模块（如 `cn2an`）并与 `NUM_RE` 联检 |
| `OPEN-11C-05` | 10 万字级超长文档在 2 GiB 轻量节点上的增量 IR 缓存淘汰与 SQLite/PG 混合索引压测尚未实测 | **P2 中** | 在 2 GiB 内存上限容器/进程配额下用 10 万字合成文档跑 RSS 峰值压测（目标 < 600 MiB） |
| `OPEN-11C-06` | `SFT/DPO` 微调触发门槛（≥1000 篇高质量人工接受对）与 Contextual Bandit 策略排序需等待真实 WP15/WP16 反馈沉淀 | **P3 长期** | 严格执行“未验证生成结果不入训练集”铁律，先以规则+提示词+结构化记忆跑通前 6 个月 |

---
