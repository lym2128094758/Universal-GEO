# 通用 GEO 第十一阶段 D 专项研究——原子事实关联建模、中文闭卷事实核验、跨段级联冲突检测、文章质量门控与独立验证系统（完整无删节合编版）
> **交付日期**：2026-12-22 ｜ **只读合规边界**：全部内容独立产出至 `E:\RAG\phase11D\`，未修改任何既有工程与前序研究文件。

---

# 00_Phase11C独立复核与纠偏报告

> **报告编号**：`GEO-P11D-00-AUDIT`  
> **执行日期**：2026-12-22  
> **只读合规边界**：本复核严格以只读方式读取 `E:\RAG\phase11C\`、`E:\RAG\121\`、`E:\RAG\phase10\`、`E:\RAG\phase11A\`、`E:\RAG\phase11A_R1\` 与 `D:\gpt\projects\universal-geo\`；未修改任何既有研究文件、工程源码、数据库迁移、配置文件或 Git 状态。所有复现脚本与日志独立输出至 `E:\RAG\phase11D\`。  
> **复现脚本与原始证据**：[reproduce_11c_defects.py](file:///E:/RAG/phase11D/audit/reproduce_11c_defects.py)｜[phase11c_defect_reproduction.log](file:///E:/RAG/phase11D/logs/phase11c_defect_reproduction.log)｜[phase11c_defect_reproduction.json](file:///E:/RAG/phase11D/audit/phase11c_defect_reproduction.json)

---

## 一、实际读取时的工程基线与环境核验快照

在进行 Phase 11C 缺陷复现前，本轮独立核查了实际工程仓库 `D:\gpt\projects\universal-geo\` 的 Git 与目录状态（不依赖先前会话记忆推测）：

| 核查维度 | 实测结果 | 备注与影响边界 |
| :--- | :--- | :--- |
| **Git `HEAD`** | `f51798b` (`feat: implement WP11 structured optimization plans and review workflow`) | 最近一次完整验收为 `WP11 CONDITIONALLY_PASSED`（244 项测试通过，详见 [wp11_acceptance.md](file:///D:/gpt/projects/universal-geo/docs/wp11_acceptance.md)） |
| **工作区未提交变更** | 5 个已修改文件（`plan_builder.py`、`scheme_zero.py`、`frozen_blocks.py`、`ir.py`、`test_wp11_plans.py`）+ 10 个未跟踪文件（含 `0015_wp11r1_query_context.py`、`src/geo/decision/context_supply.py`、`docs/phase11c_engineering_alignment.md`、`docs/wp12_wave1_reconciliation.md`、`docs/strategy_trigger_regression.md`、`docs/wp08_markdown_table_position_fix.md`、`docs/wp08_wp10_context_supply.md`） | Codex 正在并行推进 WP11-R1 补强与 WP12 前置对齐；`src/geo/generation/` 与 `src/geo/verification/` **尚未创建**，不得假设 WP12 已验收完成 |
| **Alembic 迁移状态** | 已提交 head 为 `0014_wp11_plans`；工作区存在未提交增量 `0015_wp11r1_query_context.py` | WP13 后续迁移必须按实际合入后的最新 head 顺延，严禁改动 `0001`–`0014` |
| **运行环境** | Windows｜工程 `.venv` 为 `Python 3.12.14` (`pytest 9.2.0`)｜CPU `AMD Ryzen 9 7845HX` (12 核 24 线程)｜内存 `15.21 GiB`｜GPU `NVIDIA GeForce RTX 4070 Laptop GPU` (`8188 MiB`) | 本地已存在 `gpahal/bge-m3-onnx-int8` CPU 冒烟记录（[llm_local_models.md](file:///D:/gpt/projects/universal-geo/docs/llm_local_models.md)）；**未安装本地 BGE/Qwen 重排权重或 7B NLI 权重**，且无真实 2 GiB 容器隔离压测环境 |
| **Phase 11C 原型基线复跑** | `pytest E:\RAG\phase11C\prototype\test_phase11c_prototype.py -p no:cacheprovider -v` → **10/10 PASSED (0.08s)** | 证明原自带测试确可复跑通过，但也直接印证“自带单测全绿 ≠ 事实安全完备” |

---

## 二、问题一至问题六：六项严重事实安全漏洞独立复现与根因剖析

在**不修改** [verifiers_and_metrics.py](file:///E:/RAG/phase11C/prototype/verifiers_and_metrics.py) 的前提下，独立执行 [reproduce_11c_defects.py](file:///E:/RAG/phase11D/audit/reproduce_11c_defects.py) 复现全部 6 项反例，结果如下表：

| 漏洞编号 | 漏洞类别 | 原文 | 错误改写 | 原 11C `extract_numeric_tokens` 提取结果（原 → 改） | 原 11C 返回结果 | 是否复现漏检 |
| :--- | :--- | :--- | :--- | :--- | :--- | :-: |
| **问题一** | 事实关系错配（主体-数值互换） | 甲班学费3000元，乙班学费5000元。 | 甲班学费5000元，乙班学费3000元。 | `['3000元', '5000元']` → `['3000元', '5000元']` | `passed=True`, `num_faith=1.0`, `violations=[]` | **已复现** |
| **问题二** | 收费周期变化 | 每月3000元。 | 每年3000元。 | `['3000元']` → `['3000元']` | `passed=True`, `num_faith=1.0`, `violations=[]` | **已复现** |
| **问题三** | 否定关系归属交换 | 甲班不含住宿，乙班含住宿。 | 甲班含住宿，乙班不含住宿。 | `[]` → `[]` | `passed=True`, `num_faith=1.0`, `qual_pres=1.0`, `violations=[]` | **已复现** |
| **问题四** | 关键事实删除 | 续航12小时。 | 续航优秀。 | `['12小时']` → `[]` | `passed=True`, `num_faith=1.0`, `violations=[]` | **已复现** |
| **问题五** | 数值正负号变化 | 温度-10℃。 | 温度10℃。 | `['10℃']` → `['10℃']` | `passed=True`, `num_faith=1.0`, `violations=[]` | **已复现** |
| **问题六** | 实体替换 | 由甲公司生产。 | 由乙公司生产。 | `[]` → `[]` | `passed=True`, `num_faith=1.0`, `violations=[]` | **已复现** |

### 2.1 根因分层定位（为何六类高危错误全部漏检）

对照 [verifiers_and_metrics.py](file:///E:/RAG/phase11C/prototype/verifiers_and_metrics.py#L17-L141) 源码，上述 6 项漏检并非偶然正则疏漏，而是**三层结构性设计缺陷**所致：

1. **表示层缺陷——无序词袋模型（Bag-of-Strings）丢失全部关系绑定**：
   - `extract_numeric_tokens` 返回 `set[str]`（L58–L65），`PRICE_RE.findall` 返回无主语元组集合（L125–L126）。当两个实体的属性值互换时（问题一），集合 `{3000元, 5000元}` 完全不变；当否定词在两个实体之间互换归属时（问题三），`orig_quals` 仅以全文子串存在性 `q in edited_text` 校验（L118–L119），只要 `"不含"` 仍在全文某处出现即返回 `qualifier_preservation_rate = 1.0`。
   - **本质**：缺少以 **`(主体 Subject, 谓词/属性 Attribute, 值 Value, 极性 Polarity, 单位/周期 Unit+Period, 限定条件 Qualifiers)`** 为基本单元的**原子事实关系表示**，无法表达“谁的什么值是多少、在什么条件下成立”。
2. **词法与量化规范层缺陷——丢失符号、复合周期与实体槽位**：
   - `NUM_UNIT_RE`（L17–L20）使用 `(?<![A-Za-z0-9_])(\d+...)` 显式排除了负号 `-`、`−`、`零下`、`负` 等符号前缀（问题五）；且仅捕获数值后缀单层单位（`元`），未捕获前置/后置计费周期（`每月/每年/每日/每课时/元/月/元/年`，问题二）。
   - 全文件没有任何实体识别、主体谓词抽取或生产/归属关系绑定逻辑（问题六），当句子不含阿拉伯数字时，核心核验直接退化为空集恒真（`1.0 if not out_numbers`）。
3. **验证逻辑层缺陷——单向精度检验（仅查新增、不查删除）与空集默认放行**：
   - `verify_fact_whitelist_and_numbers` 仅计算 `out_numbers - allowed_numbers`（防编造新增），从未计算 `orig_numbers - out_numbers`（防静默删改关键量化事实），因此“续航12小时 → 续航优秀”因 `out_numbers == set()` 反而得到 `numeric_faithfulness_rate = 1.0`（问题四）。
   - 同时，原型未区分“授权压缩允许省略的非关键修饰”与“不可静默删除的核心量化参数/实体事实”，也未区分 `PASS` 与 `REVIEW_REQUIRED / NOT_APPLICABLE`。

### 2.2 泛化修复架构与三层防线分工（严禁硬编码 6 个字符串）

为彻底根治上述问题并避免修复后产生大量误报（例如合法语序调整、同义改写、`1万元 ↔ 10000元`、主语省略回指等被误拒），Phase 11D 采用**三层职责分离的泛化修复架构**（详见第二卷至第六卷及独立原型 `E:\RAG\phase11D\prototype\`）：

| 缺陷家族 | 确定性层（纯 CPU / 规则与结构化抽取，必拦） | 模型增强层（异源 NLI / 跨编码器 / LLM 抽取，辅助） | 人工复核层（高风险灰区，转 `REVIEW_REQUIRED`） | 防止误报的关键机制 |
| :--- | :--- | :--- | :--- | :--- |
| **实体-数值错配（问题一类）** | 句内分句切分 + `(主体, 属性, 归一化值, 单位)` 绑定对齐 + 多实体置换矩阵检查 | 跨句长距离指代与隐含主语消解（如“前者/后者/该机型”） | 跨段多实体且存在隐含省略主语无法确定归属时 | 仅对比规范化实体键与属性别名簇，允许合法主被动变换和语序重排 |
| **单位与计费周期变更（问题二类）** | 复合量纲解析 `(数值, 货币/物理单位, 计费/时间周期)` + 量纲兼容性检查 | 隐式周期语境判断（如前文定义“按学年计费”后文省略“每年”） | 周期换算（如 `月费3000` vs `年费36000`）是否允许等价改写须由策略/人工确认 | 明确区分**数学恒等换算**（`1万元 = 10000元`）与**禁止自动换算**（`每月3000元 ≠ 每年3000元`，`30天 ≠ 30工作日`） |
| **否定与限定归属错配（问题三类）** | 否定词范围绑定至最近分句主体与谓词/宾语，构建 `(主体, 谓词/客体, 极性 ∈ {+1, -1})` 集合比对 | 双重否定、反问否定、隐式排斥（“除外/恕不/仅限”）语义蕴含 | 语义边界模糊的条件弱化/强化 | 允许等价否定表达（`不含住宿 ↔ 不提供住宿`），仅在**极性反转或主体绑定变更**时阻断 |
| **关键量化事实删除（问题四类）** | 双向事实覆盖校验：既查**新增未授权**（Precision），也查**原关键量化/核心实体事实静默丢失**（Recall，扣除显式授权 `SUPERSEDED`） | 判断某删除数值是否属于“摘要合法省略”还是“正文事实篡改” | `OP_01B/OP_02B` 摘要生成场景下对次要细节删减的边界裁决 | 区分**全文替换**与**局部槽位改写**，结合 `operation_id` 决定删除容忍度与授权替换集 |
| **数值正负号与比较符变化（问题五类）** | 完整有符号数值正规化（`-`/`−`/`负`/`零下` → `sign=-1`；`±` 公差、`≤`/`≥`/`<`/`>` 区间算子显式建模） | 语境隐含负向表述（如“同比下降10%” vs “同比增长-10%”） | 涉及温度、海拔、利润增减、误差公差的边界表达 | 规范化 `-10℃ == 零下10℃ == 负10摄氏度`，避免等价写法被误判为篡改 |
| **实体替换（问题六类）** | 命名实体与关键归属谓词（`由X生产/出品/研发/主办/认证/提供`）抽取 + 实体别名表白名单 + 实体集对称差校验 | 品牌简称/母子公司/型号层级消歧（如“华为”vs“华为数字能源”） | 未登记别名或简称展开（须校验实体词典或转人工） | 区分**授权全称补全**（`启航 → 启航教育`，经别名映射表放行）与**未授权实体替换**（`甲公司 → 乙公司`，强制阻断） |

---

## 三、问题七至问题十：工程边界、口径与评测诚实性纠偏

### 3.1 问题七：`MERGE` 合并非连续块吞噬未授权中间块

- **独立复现结果**：对 4 块文档 `[TITLE, B1, B2(未授权), B3]` 调用原 [patch_and_ir.py](file:///E:/RAG/phase11C/prototype/patch_and_ir.py#L381-L396) 执行 `MERGE(B1, secondary=[B3])`，程序实际返回 `patch_success=True, error_code=None`，**未授权的 `B2` 被静默吞噬并永久删除**（日志见 [phase11c_defect_reproduction.log](file:///E:/RAG/phase11D/logs/phase11c_defect_reproduction.log)）。
- **代码根因**：`patch_and_ir.py` L392–L396 直接取 `span_start = all_b[0].byte_start, span_end = all_b[-1].byte_end`，仅检查区间是否与 `freeze_mask` 相交，**完全未校验区间内是否存在未列入授权 `target_block_ids` 的中间普通块**。
- **工程现状对照**：[phase11c_engineering_alignment.md](file:///D:/gpt/projects/universal-geo/docs/phase11c_engineering_alignment.md) 已明确冻结 V1 仅开放 `replace` 与 `insert_after`，`MOVE / DELETE / MERGE / SPLIT` 均未获准开放。
- **正式安全处理原则（Phase 11D 强制规范）**：
  1. **V1 生产默认禁止非连续 `MERGE`**：任何 `MERGE` 操作必须满足**物理块序号严格连续**约束（即排序后的 `block_index` 构成公差为 1 的等差序列：`[k, k+1, ..., k+m-1]`），且所有被覆盖块必须全部出现在 `OptimizationPlan` 的 `authorized_target_block_ids` 中，否则立即返回 `ERR_PATCH_NON_CONTIGUOUS_MERGE` 并全量回滚。
  2. **跨块区间零吞噬不变量（Zero-Swallow Invariant）**：对任意编译后的字节替换区间 `[s, e)`，凡与 `[s, e)` 存在非空交集的原文档块集合 $B_{[s,e)}$，必须满足 $B_{[s,e)} \subseteq B_{\text{declared}}(\text{op}) \cap B_{\text{authorized}}(\text{plan})$ 且 $B_{[s,e)} \cap B_{\text{frozen}} = \emptyset$。
  3. 若业务确需整合不相邻的 B1 与 B3，必须拆分为显式受审批的受控操作序列（在 B1 处 `REPLACE` + 独立审批对 B3 的 `DELETE` 或保留 B3），绝不允许靠一次跨区间 `MERGE` 隐式覆盖中间块。

### 3.2 问题八：Wave 1 能力数量 18 / 23 / 33 三种口径彻底统一

经程序逐行审计 [operation_execution_mapping.csv](file:///E:/RAG/phase11C/machine_readable/operation_execution_mapping.csv)、[wp12_implementation_checklist.md](file:///E:/RAG/phase11C/machine_readable/wp12_implementation_checklist.md)、[12_第十二卷_工程实施方案.md](file:///E:/RAG/phase11C/volumes/12_第十二卷_工程实施方案.md) 与工程对账文档 [wp12_wave1_reconciliation.md](file:///D:/gpt/projects/universal-geo/docs/wp12_wave1_reconciliation.md)，三种口径的冲突根源在于**混淆了 `operation_id`、共享 `executor_id`、分组列表条目与跨 WP 非正文修改能力**。现永久废止“18 / 23 / 33 混用表述”，统一采用以下 **8 维正交口径表**：

| 维度类别 | 精确数量 | 完整成员与说明 | 禁止混淆事项 |
| :--- | --: | :--- | :--- |
| **1. WP09 冻结全量 `operation_id`** | **62** | `OP_01A`–`OP_18C`（全部原始 ID 保留不变） | — |
| **2. 已有工程字节恒等能力（`WAVE_0_FROZEN_DONE`）** | **1** | 仅 `OP_18A`（`BYTE_IDENTITY`） | `OP_17C`、`OP_18B`、`OP_18C` 在 WP09 仍为 `DEFINITION_ONLY`（由 WP10 gating 逻辑承接，不可与 `BYTE_IDENTITY` 混计为“已实现 4 项执行器”） |
| **3. CSV 标注 `WAVE_1_MVP_CORE` 的 `operation_id` 总数** | **33** | 跨 WP08/WP10/WP12/WP13 全部首波登记操作 ID（不含 `OP_18A`；含 `OP_18A` 则为 34） | 不可将 33 宣传为“WP12 正文改写能力数” |
| **4. 33 项 Wave 1 对应的去重 `shared_executor_id`** | **26** | 因 `OP_01A/01C`、`OP_05C/09B/15B`、`OP_07A/07B`、`OP_16A-D` 共享执行器，33 个 `operation_id` 映射到 26 个研究共享执行器 | 不可将共享执行器数直接当作操作数 |
| **5. Wave 1 中真正属于 WP12 的正文修改操作（`owner_wp=WP12_EXECUTOR`）** | **23** | **17 项纯确定性/模板**（`OP_01B, 02D, 05C, 06A, 06C, 07A, 07B, 07C, 08A, 08B, 09A, 09B, 11A, 15A, 15B, 15C, 15D`）+ **6 项受控 LLM**（`OP_01A, 01C, 02B, 09C, 09E, 10A`） | 原第十二卷虽写“23 项”，但把 4 项 WP10 门禁与 4 项 AX 工单混入分组计数导致表内实列超过 23；经精确核对，**23 恰好等于 CSV 中 `owner_wp == WP12_EXECUTOR` 的 Wave 1 正文修改操作总数** |
| **6. Wave 1 中纯检测器（`PURE_DETECTION`）** | **1** | `OP_02A`（归属 `WP08_FEATURE_EXTRACTOR`） | 不直接改写正文 |
| **7. Wave 1 中独立技术工单（`TECHNICAL_TICKET`）** | **4** | `OP_16A, OP_16B, OP_16C, OP_16D`（归属 `WP08_FEATURE_EXTRACTOR`，共享 `EXEC_TKT_AX_AUDIT`） | 仅产出运维/前端整改单，不修改文章正文 |
| **8. Wave 1 中 WP13 验证器 & WP10 决策门禁** | **2 + 3 = 5** | WP13 验证器 **2 项**（`OP_08C, OP_13D`）+ WP10 决策门禁 **3 项**（`OP_17C, OP_18B, OP_18C`） | 属于验证/决策门控而非文本生成器 |
| **9. 真实远端模型执行能力（当前已实网验证）** | **0** | 当前工程测试仅使用 `MockLLMProviderAdapter`；真实模型执行与 30 篇盲测尚未完成 | 严禁将“6 项受控 LLM 设计操作”宣称为“已验收真实模型执行能力” |

> **核对恒等式**：`23 (WP12 正文修改: 17确定性 + 6LLM) + 1 (WP08 检测器) + 4 (WP08 AX工单) + 2 (WP13 验证器) + 3 (WP10 决策门禁) = 33 (WAVE_1_MVP_CORE)`；加上 `1 (OP_18A, WAVE_0)` + `12 (WAVE_2_FACT_TABLE)` + `9 (WAVE_2_EXTENDED)` + `6 (WAVE_3_NEURAL_DEP)` + `1 (WAVE_3_HUMAN_WORKFLOW)` = **62**（100% 闭合无重叠）。原 `wp12_implementation_checklist.md` 中“18 项 = 12 + 6”系将多个 `OP` 合并写在同一项目符号下误计条数所致（其实际罗列了 28 个 ID），现正式纠偏废止。

### 3.3 问题九：第十一阶段 C 十二篇示例长度核查（150–300 字符，不可作长文证据）

经程序逐篇实测 `E:\RAG\phase11C\audit\build_vol10_12cases.py` 中的全部 12 篇原文：
- **最短**：`CASE_02`（150 字符 / 131 非空白字符 / 350 UTF-8 字节）；
- **最长**：`CASE_06`（300 字符 / 272 非空白字符 / 756 UTF-8 字节），而该篇在原报告中被归类为 `长文`；另一篇标注为 `长文` 的 `CASE_07` 仅 203 字符（505 字节）；
- **全集均值**：**222.75 字符**。
- **纠偏声明**：Phase 11C 第十卷的 12 篇案例仅可视作**微缩端到端功能冒烟样例**，**绝不得**作为长文章（2,000–100,000 字符）IR 解析、跨段级联扫描、上下文截断、内存占用或延迟性能的有效证据。本轮 Phase 11D 第十三卷与第十六卷将构建真正的长文档测试集（30 篇多章节结构完整文章）与 `500 / 2,000 / 5,000 / 10,000 / 30,000 / 100,000` 字符真实性能基准。

### 3.4 问题十：38.9%（7/18）策略召回率口径纠偏

经核查 [verify_r1_legacy.py](file:///E:/RAG/phase11C/audit/verify_r1_legacy.py#L133-L166)：
- `38.9% (7/18)` 是从单一人工合成全缺陷字典 `r1_sample` 中，通过键前缀过滤（保留 `x_art.*` 与 6 个 `ctx.*` 字段，剔除其余字段）构造 `real_wp10_no_sim` 后直接调用 `evaluate()` 得到的**单样本合成字段筛选结果**。
- 它只能说明“在 WP09 规则定义下，若缺失 10 个 `ctx.*` 与语义特征字段，单条合成样本上有 11/18 条策略会因三值逻辑 `UNKNOWN` 阻断”，**绝不得**将其解释为“真实工程文章集上的实际策略召回率”。
- 工程仓库中 [strategy_trigger_regression.md](file:///D:/gpt/projects/universal-geo/docs/strategy_trigger_regression.md) 与 [phase11c_engineering_alignment.md](file:///D:/gpt/projects/universal-geo/docs/phase11c_engineering_alignment.md) 已正式明确：工程侧必须以无 `simulation_context` 叠加的隔离 PostgreSQL 全链路服务运行结果为准，且区分字段供给率、规则可求值率、`UNKNOWN` 阻断率与触发率。

---

## 四、纠偏结论与 Phase 11D 直接承接映射

1. Phase 11C 的 IR 字节精确拼接与冻结块加密校验思路具有工程价值，但其事实核验原型（词袋数字集 + 子串限定词）在关系绑定、符号、周期、删除、否定归属与实体替换 6 大维度上完全失效；非连续 `MERGE` 存在未授权块吞噬风险。
2. Phase 11D 全部 18 卷与独立 Python 原型将围绕“**原子事实结构化关联建模 → 量化/单位/符号/周期保护 → 实体-属性-关系与否定/模态绑定 → 闭卷事实策略与引用核验 → 跨段级联依赖图与增量扫描 → 本地重排悬崖/反操纵/分层质量门控 → 300+ 回归集与 30 篇长文实测及未见反例泛化验证**”展开彻底重构。


---

# 第一卷：事实核验技术体系与最新研究

> **对应任务书**：第三部分·第一卷（全面联网调研 16+ 经典与 2024–2026 前沿事实核验体系、中文与多语言研究、概念解耦与本项目适配性裁决）  
> **配套证据资产**：[literature_registry.json](file:///E:/RAG/phase11D/evidence/literature_registry.json)｜[claim_evidence_mapping.csv](file:///E:/RAG/phase11D/evidence/claim_evidence_mapping.csv)｜[verification_model_matrix.csv](file:///E:/RAG/phase11D/machine_readable/verification_model_matrix.csv)  
> **研究纪律声明**：本卷所有论文作者、年份、会议、页码、DOI/arXiv 与模型许可证均经 2026-12-22 实时联网核查；任何英文基准指标均不直接外推至中文生产表现，并严格区分**论文直接证据**、**间接证据**与**工程设计建议**。

---

## 1.1 研究问题冻结与五类“真实性/一致性”概念严格解耦

在通用 GEO 受控改写场景下，工程团队最容易犯的致命错误，是将五种数学定义、证据边界与风险处置完全不同的概念混为一谈、甚至压缩为一个标量总分。遵循 `deep-research` 调查纪律，本卷首先冻结三个核心研究问题（RQ）：

- **RQ1（范式边界）**：主流开放域事实验证（Open-Book Fact Checking）与闭卷忠实度核验（Closed-Book Faithfulness）在中文受控编辑中各自的数学前提与失效边界是什么？
- **RQ2（细粒度盲区）**：面对 Phase 11C 暴露的六类结构性漏洞（实体-数值互换、计费周期变更、否定归属交换、关键事实静默删除、正负号翻转、实体替换），现有 NLI / LLM-as-a-Judge / 嵌入相似度方法为何频繁漏检？
- **RQ3（资源与合规可行性）**：在个人开发阶段（Windows / Python 3.12 / 本地 CPU + RTX 4070 8GB / 腾讯云 2 GiB 轻量节点）且必须满足商用许可证合规的前提下，什么样的混合验证架构可执行、低误报且可扩展至 WP13？

### 五类核心概念的严格正交定义（严禁混为一谈）

设原始文章为 $d_0$，修改后文章为 $d_v$，当前任务经 WP06/WP11 审批授权的闭卷事实集合为 $\mathcal{F}_{\text{auth}}$，真实世界客观状态集合为 $\mathcal{W}_{\text{real}}$，文章内显式引用的来源集合为 $\mathcal{S}_{\text{cite}}$。五类概念严格区分如下：

| 概念维度 | 数学判定对象 | 证据源边界 | 典型失败类型（冻结 V1） | 本系统 WP13 处置原则 |
| :--- | :--- | :--- | :--- | :--- |
| **1. 真实世界事实正确性（World Factuality）** | $\mathcal{W}_{\text{real}} \models c$ | 开放世界真实状态（需外部权威实测/百科/公告） | `E01`（若原文已错且未获审批修订） | **非 WP13 自动裁决范围**：禁止模型凭参数记忆或开放联网私自“纠错”改写客户原稿；疑似原稿有误只能标记 `REVIEW_REQUIRED` / 补料工单 |
| **2. 相对于授权材料的忠实性（Grounded Faithfulness）** | $(d_0 \setminus \mathcal{F}_{\text{sup}}) \cup \mathcal{F}_{\text{auth}} \models c_{\text{new}}$ | 严格闭卷于非过期原稿与授权 A/B 级事实白名单 | `E01`、`E04`、`E05`、`E07` | **WP13 第一硬门禁**：任何无法由闭卷集合蕴含的新增数值、实体或强断言强制 `BLOCKED` |
| **3. 原始文章事实保持（Original Fact Preservation）** | $\forall f \in \mathcal{F}_{\text{must\_retain}}(d_0),\; d_v \models f$ | 双向覆盖（既防新增篡改，更防静默删除或属性错配） | `E04`（删关键数字/互换归属）、`E07`（删条件） | **WP13 双向召回门禁**：根治 Phase 11C 问题一至六（单向精度检验把“续航12小时→续航优秀”判为 1.0） |
| **4. 文章内部一致性（Document-Level Internal Consistency）** | $\nexists (f_i, f_j) \in \mathcal{F}(d_v)^2 \text{ s.t. } f_i \perp f_j$ | 同一版本全文（标题、摘要、正文、表格、FAQ 跨段互检） | `E09`（跨段级联冲突） | **WP13 级联扫描门禁（`OP_13D`）**：防范局部修订遗留他段旧值或数学推导矛盾 |
| **5. 引用来源支持程度（Citation Attribution / Entailment）** | $\forall (c, s) \in \text{Cite}(d_v),\; s \in \mathcal{S}_{\text{auth}} \land s \models c$ | 显式绑定的单条来源文档与原文证据跨度 | `E02`（伪造链接）、`E03`（来源不支持） | **WP13 引用核验门禁（`OP_08C`）**：来源真实但主张与来源数值/口径不符仍强制拦截 |

---

## 1.2 事实核验核心文献与前沿体系全景矩阵（24 篇一手核查）

下表按 **MECE 五大技术分支** 归类核查全部 16 项指定研究与 8 项中文/多语言/批判性前沿研究。

### 分支 A：声明分解与长文事实验证（Atomic Decomposition & Long-Form Factuality）

| 方案名称 | 原始论文、作者、年份、会议、DOI/arXiv | 输入/输出与核心数学原理 | 训练/模型/数据集与原始实证 | 支持语言与中文表现 | 资源成本、典型失败案例与本项目适配性 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **FEVER** | Thorne, Vlachos, Christodoulopoulos & Mittal (2018), *NAACL-HLT 2018*, pp. 809–819, `10.18653/v1/N18-1074` | 输入：单条声明 + Wikipedia；输出：`SUPPORTS / REFUTES / NOT ENOUGH INFO` 三分类与证据句。公式：$\text{FEVER Score} = \frac{1}{N}\sum \mathbb{I}[\hat{y}_i=y_i \land \text{EvidComplete}_i]$ | 185,445 条人工改写维基声明；开创“文档检索→句子选择→NLI 判别”三段流水线 | 纯英文；中文不可直接迁移 | 低成本（BERT/RoBERTa 级）；失败：维基百科改写存在词法捷径（negation artifact）；适配性：**提供三值标签（含 NEI 拒答）与证据完备率范式** |
| **FActScore** | Min, Krishna, Lyu, Lewis, Yih, Koh, Iyyer, Zettlemoyer & Hajishirzi (2023), *EMNLP 2023*, pp. 12076–12100, `10.18653/v1/2023.emnlp-main.741` | 输入：长文本 $y$ + 知识源 $C$；先分解为原子事实集 $A_y$，再逐条判断支持度：$\text{FActScore}(y) = \frac{1}{|A_y|}\sum_{a \in A_y} \mathbb{I}[a \text{ supported by } C]$ | 基于人物传记集与维基百科检索；以 InstructGPT/ChatGPT 分解 + NPM/Retrieval-LM 核验，与人工相关性显著优于整段评分 | 英文为主；中文缺乏现成校准分解器 | 高成本（单篇长文数十次 LLM 调用）；失败：(1) 分解粒度漂移；(2) 去语境化导致代词/限定词脱落；(3) 仅测 Precision 不测关键事实删除；适配性：**吸收“原子事实分解”思想，但必须升级为带主体/条件绑定的结构化原子事实** |
| **SAFE & LongFact** | Wei, Yang, Song, Lu, Hu, Huang, Tran, Peng, Liu, Huang, Du & Le (2024), *NeurIPS 2024*, `arXiv:2403.18802` | 输入：长文回答；输出：搜索增强原子核验与长度加权 $F_1@K = \frac{2 \cdot \text{Prec} \cdot R_K}{\text{Prec} + R_K}$，其中 $R_K = \min(1, S/K)$ | **LongFact** 覆盖 38 领域数千长文提示；SAFE 结合 Google Search 与 LLM 核验，在抽样对比中与众包人工一致率 ~72% 且成本降 ~20 倍 | 英文为主 | 中高成本（强依赖开放搜索 API）；失败：依赖公网搜索结果易受互联网错误网页污染，且违背企业文档闭卷原则；适配性：**禁止直接采用开放搜索补全**，仅借鉴其分解规范与 $F_1$ 双侧评价意识 |
| **VeriScore** | Song, Kim & Iyyer (2024), *Findings of EMNLP 2024*, pp. 9447–9474, `10.18653/v1/2024.findings-emnlp.552` | 输入：开放长文；先筛除不可核验的主观/寒暄表达，仅对**可核验声明（Verifiable Claims）**打分与检索核验 | 跨多样长文任务评测，提出开源微调小模型提取可核验声明 | 英文为主 | 中等；失败：中文“可核验性”边界（如“续航优秀” vs “续航12小时”）若被当作主观忽略会漏掉关键量化事实删改；适配性：**借鉴可核验声明过滤，但对原文删除的关键量化事实必须强制判 `BLOCKED`** |
| **FaStFact** | Wan, Tan, Zhu, Zhou, Li, Lv, Sun, Zeng, Xu, Lu, Liu & Guo (2025), *Findings of EMNLP 2025*, pp. 23814–23854 | 输入：长文；引入**块级声明抽取 + 置信预检（Pre-Verification） + 整页爬取证据**，减少冗余外部搜索 | **FaStfact-Bench**（400 组多领域长文 QA）；大幅降低检索与推理延迟，建立精度-成本帕累托前沿 | 英文为主；中文待实测 | 中低；失败：**其“高置信参数记忆跳过外部核验”机制在企业闭卷 GEO 场景属致命隐患**（企业专属价格/条款必在模型记忆外或已过期）；适配性：**仅采用块级抽取思想，永久禁用参数记忆跳过短路** |
| **DnDScore** | *EMNLP 2025* (`arXiv:2412.13175`) | 揭示分解（Decomposition）与去语境化（Decontextualization）的内在张力，提出语境感知子声明验证 | 针对长文指代与前提缺失设计基准 | 英文为主 | 中等；适配性：**直接支撑第二卷在原子事实中保留 `subject / time_scope / conditions / evidence_span` 的设计** |

### 分支 B：闭卷忠实度与轻量 NLI / 对齐核验（Closed-Book Faithfulness & Groundedness）

| 方案名称 | 原始论文、作者、年份、会议、DOI/arXiv | 核心算法与数学原理 | 数据集、实验数据与许可证核查 | 中文表现与失败案例 | 对本项目的适配性 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **FactCC** | Kryscinski, McCann, Xiong & Socher (2020), *EMNLP 2020*, pp. 9332–9346, `10.18653/v1/2020.emnlp-main.750` | 基于 BERT 的弱监督二分类器，通过规则扰动（实体/数字/代词替换、否定反转）合成负样本训练 | CNN/DM 摘要一致性；开源（BSD-3） | 仅英文；失败：规则扰动分布与真实 LLM 幻觉脱节，跨领域泛化差 | **启发本项目构建“中文最小对比反例”（主体互换/周期/符号/否定）用于回归与未来专用模型训练** |
| **SummaC** | Laban, Schnabel, Bennett & Hearst (2022), *TACL 10*, pp. 163–177, `10.1162/tacl_a_00453` | 解决 NLI 句级与文档级粒度错配：构造源句×摘要句蕴含矩阵 $M_{i,j} = P_{\text{NLI}}(d_i \Rightarrow s_j)$，经 `SummaC_ZS`（取每列最大再平均）或 `SummaC_Conv`（1D 卷积聚合直方图）打分 | 6 个摘要一致性数据集；Apache-2.0 | 英文为主；失败：单句粒度无法捕捉跨句多跳证据聚合与跨段隐式级联 | **高参考价值**：矩阵级证据对齐结构可直接迁移到中文分句/分块核验 |
| **QAFactEval** | Fabbri, Wu, Liu & Xiong (2022), *NAACL 2022*, pp. 2587–2601, `10.18653/v1/2022.naacl-main.187` | 精细化 QA 一致性管线：答案选取（NP/实体）→ 问题生成（QG）→ 源文问答（QA）→ 答案等价度（LERC）+ 可答性过滤 | FRANK / SummEval 等基准，验证 QA 与 NLI 具有强互补性 | 英文为主；失败：QG-QA 级联误差大、推理延迟高，中文 QG 成本与误差更高 | **不适合作为在线硬门禁**，可作离线诊断参考 |
| **TRUE** | Honovich, Aharoni, Herzig, Taitelbaum et al. (2022), *NAACL 2022*, pp. 3905–3920, `10.18653/v1/2022.naacl-main.287` | 统一 11 个跨任务（摘要/对话/改写/核验）事实一致性数据集，确立以样本级 **ROC-AUC** 作为核心元评测协议 | 发现大参数 NLI（T5-11B）与 Q2 领先，但小模型与嵌入相似度严重落后 | 英文基准 | **方法论基准**：确立本项目不以相关性系数掩盖样本级漏检的原则 |
| **AlignScore** | Zha, Yang, Li & Hu (2023), *ACL 2023*, pp. 11328–11348, `10.18653/v1/2023.acl-long.634` | 提出统一信息对齐函数 $f_{\text{align}}(a, b)$，融合 7 类 NLP 任务（NLI、QA、改写、事实核验、摘要等）共 470 万样本联合训练 RoBERTa-Base/Large，支持长文分块聚合 | 22 个一致性数据集上显著超越同期轻量指标；MIT/开源 | 仅英文 RoBERTa 权重；失败：对精确数值换算、中文计费周期无内置量纲知识 | **思想高度适配**：分块对齐与多任务信息对齐适合未来自研中文轻量核验器 |
| **MiniCheck & Bespoke-MiniCheck-7B** | Tang, Laban & Durrett (2024), *EMNLP 2024*, pp. 8818–8847, `arXiv:2404.10774`；Bespoke Labs 模型卡 | 构造 C2D（声明→文档）与 D2C（文档→细微错声明）合成数据，训练轻量句级闭卷核验器 $f(D, c) \to \{0,1\}$；推出 **LLM-AggreFact** 统一基准 | `MiniCheck-Flan-T5-Large` (770M, **Apache-2.0**) 成本约 GPT-4 的 1/400；`Bespoke-MiniCheck-7B`（基于 InternLM2.5-7B 架构变体）在 LLM-AggreFact 上 BAcc **~77.4%–77.7%**，但**官方许可证为 `CC-BY-NC-4.0`（非商用）！** | **关键纠偏**：英文 BAcc 优秀，但中文商业文档无实证公开成绩，且 **7B 版不可未经商业授权直接用于商业生产** | **重大合规纠偏（修正 Phase 11C 遗漏）**：商用生产须选 Apache-2.0 的 `MiniCheck-Flan-T5-Large`（英文）/ `Erlangshen-110M-NLI` / `Qwen3-8B` 或购买商业授权，严禁无授权商运 `Bespoke-MiniCheck-7B` |
| **DeFacto** | Liu, Deb, Teruel, Halfaker, Radev & Awadallah (2023), *ACL 2023*, pp. 10144–10167, `10.18653/v1/2023.acl-long.565` | 收集包含“纠错指令 + 修正稿 + 错误解释”的人工自然语言反馈三元组，训练模型诊断并定向修复摘要事实错误 | 证明零样本通用 LLM 在细粒度反馈跟随编辑上表现有限，需结构化诊断反馈驱动 | 英文为主 | **高度契合 WP13→WP12 局部修复回路**：验证器必须输出精确违规跨度、错误码与原因，而非仅返回布尔值 |
| **HHEM-2.1-Open** | Vectara (2024), HuggingFace `vectara/hallucination_evaluation_model` | DeBERTa-v3 跨编码器输出校准后的 `[0, 1]` 无幻觉概率分 | **Apache-2.0** 商用友好，广泛用于 RAG 幻觉排行榜 | 英文为主，中文商业细粒度能力待测 | 可作英文/双语轻量基线，中文核心防线仍需确定性结构化引擎 + 中文模型 |

### 分支 C：引用核验与 RAG 自动化评测（Citation Attribution & RAG Eval）

| 方案名称 | 原始论文、作者、年份、会议、DOI/arXiv | 核心算法与数学原理 | 实证发现与失败案例 | 对本项目的适配性 |
| :--- | :--- | :--- | :--- | :--- |
| **ALCE** | **纠偏核实**：Tianyu Gao, Howard Yen, Jiatong Yu & Danqi Chen (2023), *EMNLP 2023*, pp. 6465–6488, `10.18653/v1/2023.emnlp-main.398`（注：勿与 Luyu Gao 的 FLARE 混淆） | 首个系统化带引用生成评测基准（ASQA/QAMPARI/ELI5），定义 **Citation Recall**（主张是否被其引用集合蕴含）与 **Citation Precision**（每条引用是否真正必要且支持主张），以 TRUE/NLI 判定 $S_{\text{cite}} \models c$ | 即使当时最强旗舰 LLM 在复杂问答（ELI5）上仍有超过 50% 的句子缺少完整引用支持 | **直接支撑第八卷与 `OP_08C`**：区分“存在 URL”与“来源真实蕴含主张” |
| **RAGAS** | Es, James, Espinosa Anke & Schockaert (2024), *EACL 2024 Demo*, pp. 150–158, `10.18653/v1/2024.eacl-demo.16` | 无参考答案 RAG 评测：将回答拆分为原子陈述，计算 $\text{Faithfulness} = \frac{|V|}{|S|}$（被检索上下文支持的陈述比例） | 强依赖 LLM-as-a-Judge 拆句与判别，存在同源偏好、提示词敏感与高调用成本 | **仅作参考框架**：不可照搬其纯 LLM 判别作为高安全硬门禁 |
| **ARES** | Saad-Falcon, Khattab, Potts & Zaharia (2024), *NAACL-HLT 2024*, pp. 338–354, `10.18653/v1/2024.naacl-long.20` | 结合合成微调轻量评估器 + 少量人工标注集，采用 **Prediction-Powered Inference (PPI)** 构造有统计学保证的置信区间 | 在仅需几百条人工标注下即可较 RAGAS 显著缩小估计偏差并提供有效 CI | **极高统计价值**：可用于未来 WP14/WP16 用少量人工审校数据校准自动核验器的置信区间 |

### 分支 D：跨段编辑传播与文档级一致性（Edit Propagation & Document Consistency）

| 方案名称 | 原始论文、作者、年份、会议、DOI/arXiv | 核心机制与原始实证数据 | 对本项目的适配性 |
| :--- | :--- | :--- | :--- |
| **EditPropBench** | Garvin Kruthof (TU Munich, 2026), *arXiv preprint*, `arXiv:2605.02083` | 在含可控事实依赖图的科研手稿中度量局部事实修改后的下游传播能力，定义指标 **Edit-Ripple Adherence (ERA)**。实验发现：**即便当前最强 LLM 编辑器在隐式/自由表述的困难级联案例上仍漏改约 30%（项目冻结基线记录困难跨段漏改区间 29.5%–85.2%）** | **直接定义 GEO-032 与第七卷核心难题**：证明不能指望生成模型靠长上下文注意力自动保持全文一致，必须引入独立的**文档级事实依赖图 + 增量级联扫描器（`OP_13D`）** |

### 分支 E：中文/多语言事实验证与批判性盲区研究（Chinese Benchmarks & Judge Biases）

| 方案/研究 | 原始论文、作者、年份、会议、DOI/arXiv | 核心发现与对本项目的直接警示 |
| :--- | :--- | :--- |
| **CHEF** | Hu, Guo, Wu, Liu, Wen & Yu (2022), *NAACL-HLT 2022*, pp. 3362–3376, `arXiv:2206.11863` | 首个大规模中文真实世界证据核验集（10,000 条真实声明）；后续中文研究证实依赖“中译英→英文核验”存在严重翻译失真与专有名词漂移，必须建设原生中文核验链路 |
| **CFEVER** | Lin, Lin, Yeh, Li, Hu, Hsu, Lee & Kao (2024), *AAAI 2024*, pp. 18626–18634, `arXiv:2402.13025` | 30,012 条人工构建中文维基声明（`Supports / Refutes / Not Enough Info`），补充了中文结构化证据检索与三分类核验基线 |
| **mFACT** | Qiu, Ziser, Korhonen, Ponti & Cohen (2023), *EMNLP 2023*, pp. 8914–8932, `10.18653/v1/2023.emnlp-main.551` | 证明多语言摘要幻觉检测在不同语种上存在显著迁移衰减，不能假定英文高分模型在中文上同样可靠 |
| **Self-Preference Bias (Panickssery / Wataoka)** | Panickssery, Bowman & Feng (2024), *NeurIPS 2024*, `arXiv:2404.13076`；Wataoka, Takahashi & Ri (2024), `arXiv:2410.21819` | **致命安全红线依据**：(1) LLM 具备统计自我识别能力且与自我偏好线性正相关；(2) LLM 评委系统性偏爱自身低困惑度文本。**由此推导 WP13 铁律：严禁生成模型自检作为发布硬门禁，必须实行确定性程序 + 跨模型家族异源验证** |
| **数值与否定 NLI 盲区研究（2024–2026 arXiv 综述）** | 如 CROWN-QA（否定与不完备证据“过度闭合”）、数值表征/程序落地（Representational vs Procedural Grounding）研究 | 证实 BPE 分词与词面重叠偏置导致通用 NLI 与零样本 LLM 在正负号、数量级、中文数字与否定范围上存在系统性盲区——**这正是为什么纯模型验证无法替代第三至五卷的确定性结构化验证引擎** |

---

## 1.3 综合裁决：面向通用 GEO 的四层混合核验技术路线

综合上述 24 篇一手文献与 Phase 11C 实测教训，本卷对三个冻结 RQ 作出如下循证裁决：
1. **确定性结构化事实引擎是 P0 不可替代基座**：针对数值正负号、单位量纲、计费周期、比较界限、实体-属性绑定、主体绑定否定、显式模态升级、URL 白名单与直接/数学推导跨段级联，确定性规则与图算法具备 **0 幻觉、微秒–毫秒级延迟、2 GiB 轻量兼容、100% 可解释** 四大优势，且已在 Phase 11D 原型中实证可将 Phase 11C 六类漏洞从 0% 拦截提升至 100% 拦截。
2. **神经语义核验器定位为“异源第二层增量补充”，而非替代确定性层**：用于捕捉隐式语义蕴含、复杂同义改写、长距离省略指代与 EditPropBench 风格的隐式定性级联矛盾；必须遵守**写评分离（跨模型家族）**与**商用许可证合规（避开未经授权的 `CC-BY-NC-4.0` 权重）**。
3. **三值/多态裁决与人工复核兜底（Fail-Closed）**：任何超出确定性边界或验证模型不可用的灰区（如月费与年费 12 倍换算、疑似原稿事实错误、隐式跨段定性冲突、模型超时）一律不得静默放行，必须输出 `REVIEW_REQUIRED` 或 `VERIFIER_UNAVAILABLE` 并置 `overall_pass = false`。


---

# 第二卷：原子事实关联建模

> **对应任务书**：第三部分·第二卷（中文原子事实关联结构设计、11 类表示范式对比、WP06 `factual_claims` / `fact_candidates` 双时态兼容方案、JSON Schema、Python 模型、关系约束与 30 个中文提取示例）  
> **配套资产与代码**：[atomic_fact_schema.json](file:///E:/RAG/phase11D/machine_readable/atomic_fact_schema.json)｜[fact_relation_schema.json](file:///E:/RAG/phase11D/machine_readable/fact_relation_schema.json)｜[fact_schema.py](file:///E:/RAG/phase11D/prototype/fact_schema.py)｜[fact_extractor.py](file:///E:/RAG/phase11D/prototype/fact_extractor.py)

---

## 2.1 为何必须从“词袋数字集”跃迁至“原子事实关联模型”

Phase 11C 的 6 项事实漏洞（见 [00_Phase11C独立复核与纠偏报告.md](file:///E:/RAG/phase11D/00_Phase11C独立复核与纠偏报告.md)）已经以程序实证证明：任何脱离主体、谓词、极性、量纲、周期与限定条件的扁平抽取（如 `set[str]`），在数学上对**置换攻击**（Permutation Attack，如甲乙班学费互换、甲乙班住宿否定互换）和**静默删除攻击**（Omission Attack，如“续航12小时→续航优秀”）完全不可分辨。

### 2.2 原子事实关联模型的严格数学定义

定义一篇版本为 $v$ 的中文文章的原子事实关联图为一个带类型与约束的多元属性超图（Typed Attributed Relational Fact Graph）：

$$\mathcal{G}_v = (\mathcal{E}_v, \mathcal{F}_v, \mathcal{R}_v, \mathcal{B}_v)$$

其中：
- $\mathcal{B}_v = \{b_1, \dots, b_m\}$ 为文档 IR 物理块集合，每块携带唯一 `block_id` 与精确 UTF-8 字节区间 `[byte_start, byte_end)`；
- $\mathcal{E}_v$ 为规范化实体集合，配备租户别名映射函数 $\phi_{\text{alias}}: \Sigma^* \to \mathcal{E}_v$（仅允许经登记的白名单别名归并，未登记简称严禁静默合并）；
- $\mathcal{F}_v$ 为原子事实集合，每条原子事实 $f \in \mathcal{F}_v$ 定义为 **26 维结构化元组**：

$$f = \langle \text{key},\; s,\; o,\; a,\; p,\; q,\; c_{\text{cmp}},\; \rho,\; \mu,\; \mathcal{Q}_{\text{cond}},\; \mathcal{Q}_{\text{exc}},\; \tau_{\text{time}},\; \lambda_{\text{space}},\; \gamma_{\text{aud}},\; \omega_{\text{target}},\; \pi_{\text{conf}},\; \sigma_{\text{src}},\; \text{span},\; \alpha_{\text{auth}},\; [t_v^-, t_v^+),\; [t_s^-, t_s^+),\; v_{\text{doc}},\; b_{\text{id}},\; \text{crit} \rangle$$

其中核心量化子结构 $q$ 定义为：

$$q = \langle x_{\text{val}},\; \text{sign} \in \{-1, +1\},\; x_{\text{upper}},\; \delta_{\pm},\; u_{\text{unit}},\; d_{\text{dim}},\; \text{cur},\; \text{period},\; \text{op} \in \{\text{EXACT}, \text{APPROX}, \le, <, \ge, >, \text{RANGE}, \pm\},\; \text{pqual},\; \text{gkind},\; x_{\text{canon}},\; u_{\text{canon}} \rangle$$

- $\mathcal{R}_v \subseteq \mathcal{F}_v \times \mathcal{F}_v \times \mathcal{T}_{\text{rel}}$ 为事实间关联边集合，$\mathcal{T}_{\text{rel}} = \{\text{SAME\_ENTITY\_ATTR}, \text{SUPERSEDES}, \text{CONTRADICTS}, \text{ENTAILS}, \text{DERIVED\_FROM\_NUMERIC}, \text{QUALIFIES}, \text{EXCEPTION\_TO}, \text{CITES\_SOURCE}, \text{COREFERS\_TO}, \text{TABLE\_CORRESPONDS}\}$。

---

## 2.3 十一类事实表示方法系统对比与工程选型

| 表示范式 | 结构表达力 | 中文条件/否定/周期表达 | 查询与对齐复杂度 | PostgreSQL 18 工程适配度 | 训练数据复用度 | 结论与本项目定位 |
| :--- | :---: | :---: | :--- | :---: | :---: | :--- |
| **1. 主谓宾三元组 `(S, P, O)`** | 低 | 极弱（无法挂接周期/工况/上下界/否定范围） | $O(1)$ 哈希 | 高 | 中 | **淘汰**：无法防止问题二、三、五 |
| **2. 带限定条件的多元关系（N-ary Tuple）** | 高 | **强**（原生挂接主客体、数值、单位、周期、条件、例外、否定、双时态） | $O(|F|)$ 索引查 | **极高**（主表列 + JSONB 扩展） | **极高** | **主选内核**：直接对应 `AtomicFact` |
| **3. 属性值结构（AVP / Frame）** | 中 | 中（适合参数表，但弱于跨实体关系与事件） | $O(1)$ | 高 | 中 | 作为定量事实与表格单元格子结构嵌入 |
| **4. 事件结构（Event Frame: Trigger + Args）** | 高 | 强（适合时间/因果/变动事件） | $O(|F|)$ | 中（需拆多表） | 高 | 用于描述“修订/认证/发布”类动态事实 |
| **5. 属性图（Property Graph）** | 高 | 强 | $O(|V|+|E|)$ | 中（PG 需邻接表模拟） | 高 | **运行态内存图**：用于第七卷 `FactDependencyGraph` |
| **6. 知识图谱（RDF / OWL Triple Store）** | 中高 | 弱（需 Reification 才能表达条件与时间，冗长） | SPARQL 较重 | 低（需额外图数据库，违背 2 GiB/单体约束） | 中 | **不单独引入**：避免额外运维基础设施 |
| **7. 超图（Hypergraph）** | 极高 | 极强（一条超边连接多实体+条件+证据） | 实现复杂 | 低（PG 需多对多桥接表） | 中高 | 仅作数学理论抽象，工程落地为关系+JSONB |
| **8. 语义角色标注（SRL）** | 中高 | 强（论元 ARG0/ARG1/ARGM-NEG/TMP） | 依赖重型句法模型 | 低（纯模型态） | 高 | 作为未来 WP13-B 语义抽取增强特征 |
| **9. 实体关系抽取（RE）** | 中 | 弱于数值量纲与限定条件 | 中 | 中 | 中 | 作为 `ENTITY_RELATION` 子类型抽取器 |
| **10. JSON 结构化事实（JSON Schema）** | 高 | **极强**（支持嵌套量化对象与条件数组） | PG JSONB GIN 索引 | **极高**（与 WP06 `numeric_payload`/`scope_conditions` 天然同构） | **极高** | **Wire 与临时验证对象标准格式** |
| **11. 关系型数据库关联表示** | 高 | 高（强约束+外键+RLS+双时态 `WITHOUT OVERLAPS`） | B-Tree / GiST 索引 | **原生** | **极高** | **权威事实长期存储唯一事实源（SSOT）** |

### 工程最终裁决：PostgreSQL 兼容架构（零重复建库）

核查 `D:\gpt\projects\universal-geo\migrations\versions\0001_core_foundation.sql`（L93–108）与 `0008_wp06b_governance.sql`（L52–149），WP06 已经建有极其严谨的双时态事实库：
- `geo_core.factual_claims` 已具备：`claim_id`、`tenant_id`、`project_id`、`fact_series_id`、`fact_revision`、`candidate_id`、`source_material_id`、`source_zone_type`（恒为 `'fact'`）、`entity_key`、`claim_text`、`numeric_payload`（JSONB）、`source_tier`（`A/B/C/D`）、`claim_status`（`ACTIVE/SUPERSEDED/DISPUTED/RETRACTED`）、`scope_conditions`（JSONB）、`valid_period`（`TSTZRANGE` + `PRIMARY KEY (claim_id, valid_period WITHOUT OVERLAPS)`）、`sys_period`（`TSTZRANGE` + `wp06b_bitemporal_exclusion` GiST 排斥约束）以及防 `system_generated` 血缘触发器 `confirm_fact_source()`。
- **严禁重复建设第二套事实表！** Phase 11D 26 维原子事实字段按以下**三层持久化边界**无缝映射至现有 PG 架构：

| 归属层 | 包含字段 | 物理落盘位置 | 生命周期与训练复用价值 |
| :--- | :--- | :--- | :--- |
| **1. 权威事实库长期留存（复用 WP06 零改表结构）** | `claim_id/fact_series_id`、`entity_key`、`claim_text`、`source_tier`、`claim_status`、`valid_period`、`sys_period`、`source_material_id`；并将规范化量化对象（`value/sign/unit/dimension/currency/billing_period/comparator/price_qualifier`）写入现有 `numeric_payload` JSONB，将 `polarity/modality/conditions/exceptions/target_audience/entity_aliases/supersedes_texts` 写入现有 `scope_conditions` JSONB | `geo_core.factual_claims` & `geo_core.fact_candidates` | **永久不可变（双时态追加）**；作为闭卷核验唯一权威真值源 |
| **2. 临时验证对象（单次核验内存态）** | 原稿/候选稿逐句解析出的临时 `AtomicFact`、分句 `ClauseSpan`、`FactDependencyGraph` 邻接表 | Python 进程内存（`fact_schema.py`） | 单次请求结束释放（100k 字实测峰值 < 42 MiB），不膨胀数据库 |
| **3. 验证审计与未来训练留存（复用 WP13 审计表）** | 冲突/违规涉及的原子事实对照对 `(orig_fact, edit_fact, violation_code, failure_type, disposition)`、跨段冲突边与补充计划提示 | `geo_core.verification_audits.audit_detail_jsonb` & `geo_core.failure_cases.root_cause_jsonb` | **永久不可变追加**；直接为未来中文事实核验模型提供带精确违规跨度与反例标签的黄金训练样本 |

---

## 2.4 规范化 JSON Schema 与 Python 数据模型摘要

完整 Draft 2020-12 JSON Schema 见 [atomic_fact_schema.json](file:///E:/RAG/phase11D/machine_readable/atomic_fact_schema.json) 与 [fact_relation_schema.json](file:///E:/RAG/phase11D/machine_readable/fact_relation_schema.json)，完整可运行 Python 数据类见 [fact_schema.py](file:///E:/RAG/phase11D/prototype/fact_schema.py)。关系型约束建议（在现有 WP06 约束之上通过应用层 Schema 校验强化，不破坏既有迁移）：
1. 若 `numeric_payload` 非空，必须满足 `sign ∈ {-1, 1}` 且 `dimension` 属于标准量纲枚举；
2. 若 `dimension == "CURRENCY"` 且含周期性收费语境，`billing_period` 不得为空；
3. 任意 `AtomicFact` 进入对齐器前必须绑定有效 `evidence_span (block_id, char_start, char_end)`；
4. 若 `origin == "AUTHORIZED_WHITELIST"`，必须满足 `source_fact_id IS NOT NULL` 且关联 WP06 `ACTIVE` + `zone_type='fact'` + `source_tier ∈ {'A','B'}`。

---

## 2.5 30 个中文原子事实结构化提取完整示例

以下 30 个示例覆盖教育、消费电子、工业设备、软件 SaaS、旅游、科普六大行业，完整展示从中文自然语言到结构化原子事实元组的映射（均已通过 [fact_extractor.py](file:///E:/RAG/phase11D/prototype/fact_extractor.py) 同构设计验证）：

| 编号 | 中文原句 | `subject` | `predicate` | `fact_type` | `polarity` | 核心 `quantity` / `object_value` | `modality` / `qualifiers` / `time_scope` |
| :-: | :--- | :--- | :--- | :--- | :-: | :--- | :--- |
| 1 | 甲班学费3000元 | `甲班` | `价格` | `QUANTITATIVE` | `+` | `3000 CNY (EXACT)` | `CERTAIN` |
| 2 | 乙班学费5000元 | `乙班` | `价格` | `QUANTITATIVE` | `+` | `5000 CNY (EXACT)` | `CERTAIN` |
| 3 | 云服务每月3000元 | `云服务` | `价格` | `QUANTITATIVE` | `+` | `3000 CNY / PER_MONTH (EXACT)` | `CERTAIN` |
| 4 | 甲班不含住宿 | `甲班` | `包含提供` | `BOOLEAN_ATTRIBUTE` | `-` | `住宿` | `CERTAIN` |
| 5 | 乙班含住宿 | `乙班` | `包含提供` | `BOOLEAN_ATTRIBUTE` | `+` | `住宿` | `CERTAIN` |
| 6 | 极光Air14续航12小时 | `极光Air14` | `续航` | `QUANTITATIVE` | `+` | `12 小时 (43200s, EXACT)` | `CERTAIN` |
| 7 | 最低工作温度-10℃ | `__GLOBAL__` | `温度` | `QUANTITATIVE` | `+` | `-10 ℃ (sign=-1, GE/EXACT)` | `CERTAIN` |
| 8 | 由甲公司生产 | `__GLOBAL__` | `生产商` | `ENTITY_RELATION` | `+` | `甲公司` | `CERTAIN` |
| 9 | 转化率增长20% | `转化率` | `增长` | `QUANTITATIVE` | `+` | `20 % (REL_PCT_UP)` | `CERTAIN` |
| 10 | 毛利率提高3个百分点 | `毛利率` | `增长` | `QUANTITATIVE` | `+` | `3 百分点 (ABS_PP)` | `CERTAIN` |
| 11 | 产能增加两倍 | `产能` | `增长` | `QUANTITATIVE` | `+` | `2 倍 (INCREASE_BY_MULT, 3x)` | `CERTAIN` |
| 12 | 算力增长到两倍 | `算力` | `增长` | `QUANTITATIVE` | `+` | `2 倍 (INCREASE_TO_MULT, 2x)` | `CERTAIN` |
| 13 | 最高3000元 | `__GLOBAL__` | `价格` | `QUANTITATIVE` | `+` | `3000 CNY (LE)` | `CONDITIONAL` |
| 14 | 约3000元 | `__GLOBAL__` | `价格` | `QUANTITATIVE` | `+` | `3000 CNY (APPROX)` | `PROBABLE` / `约` |
| 15 | 班级人数不超过10人 | `班级人数` | `人数` | `QUANTITATIVE` | `+` | `10 人 (LE)` | `CERTAIN` / `不超过` |
| 16 | 交付周期30个工作日 | `交付周期` | `数值` | `QUANTITATIVE` | `+` | `30 工作日 (WORKING_DAY)` | `CERTAIN` |
| 17 | 电池容量5000mAh | `电池容量` | `电池容量` | `QUANTITATIVE` | `+` | `5000 mAh (CHARGE)` | `CERTAIN` |
| 18 | 电池能量75Wh | `电池能量` | `电池容量` | `QUANTITATIVE` | `+` | `75 Wh (ENERGY)` | `CERTAIN` |
| 19 | 原价3200元（不含教材） | `__GLOBAL__` | `价格` | `QUANTITATIVE` | `+` | `3200 CNY (ORIGINAL_PRICE)` | 伴随否定 `(包含提供, 教材, -)` |
| 20 | 报价5000元（未税） | `__GLOBAL__` | `价格` | `QUANTITATIVE` | `+` | `5000 CNY (TAX_EXCL)` | `CERTAIN` |
| 21 | 退费上限2000元 | `__GLOBAL__` | `退费` | `QUANTITATIVE` | `+` | `2000 CNY (LE, REFUND_CAP)` | `CONDITIONAL` |
| 22 | 重复精度±0.5μm | `重复精度` | `数值` | `QUANTITATIVE` | `+` | `0.5 μm (TOLERANCE ±0.5)` | `CERTAIN` |
| 23 | 工作温度范围-10至85℃ | `工作温度` | `温度` | `QUANTITATIVE` | `+` | `[-10, 85] ℃ (RANGE)` | `CERTAIN` |
| 24 | 截至2026年6月门票190元 | `门票` | `价格` | `QUANTITATIVE` | `+` | `190 CNY` | `time_scope=截至2026年6月` |
| 25 | 许可编号：工控证2026-8812号 | `__GLOBAL__` | `认证编号` | `ENTITY_RELATION` | `+` | `工控证2026-8812号` | `CERTAIN` |
| 26 | 本设备不适用于防爆区 | `本设备` | `适用` | `BOOLEAN_ATTRIBUTE` | `-` | `防爆区` | `CERTAIN` |
| 27 | 仅适用于X1型号 | `__GLOBAL__` | `适用` | `QUALITATIVE_CONDITION` | `+` | `X1型号` | `CONDITIONAL` (`SCOPE=RESTRICTED`) |
| 28 | 符合条件可申请退费 | `__GLOBAL__` | `退费` | `QUALITATIVE_CONDITION` | `+` | `退费` | `CONDITIONAL` (`COMMITMENT=CONDITIONAL`) |
| 29 | 表格行 `| Pro3 | 48(dB) | 1299(元) |` | `Pro3` | `降噪深度` / `价格` | `QUANTITATIVE` | `+` | `48 dB` & `1299 CNY` | 表头单位与行主体强绑定 |
| 30 | 2026届完课率91.5%（样本量400人，见 `https://example.edu/r`） | `全程班` | `完课率` / `引用链接` | `QUANTITATIVE` + `CITATION_CLAIM` | `+` | `91.5%` + `400人` + URL | `time_scope=2026`, `cited_urls` 强绑定 |


---

# 第三卷：中文数字、单位及量化事实验证（P0 专项）

> **对应任务书**：第三部分·第三卷（24 类中文量化表达、15 组关键语义对照、数值正规化/量纲/货币周期/符号/表格对齐、三类转换边界划分与 110 组真实程序实测含误报率统计）  
> **配套资产与代码**：[numeric_unit_rules.json](file:///E:/RAG/phase11D/machine_readable/numeric_unit_rules.json)｜[numeric_normalizer.py](file:///E:/RAG/phase11D/prototype/numeric_normalizer.py)｜[unit_validator.py](file:///E:/RAG/phase11D/prototype/unit_validator.py)｜[evaluation_results.json](file:///E:/RAG/phase11D/evidence/evaluation_results.json)

---

## 3.1 中文量化事实的 24 类全覆盖谱系与分词/符号隔离

中文商业与技术文档中的数字远非简单阿拉伯整数。Phase 11D 将量化表达系统划分为 **24 类**，并强制设立**非量纲标识符屏蔽层**（防止把 `v2.1`、`G5`、`Air 14`、`408`、`工控证2026-8812号`、`URL` 内数字误判为待换算量纲）：

1. **有符号整数与小数**：含负号 `-`、`−`、`负`、`零下`（如 `-10℃`、`零下6℃`、`营收增长-5.2%`）。
2. **科学计数法与千分位**：`1.2e5`、`3,200.50`。
3. **中文数字与混合数量级**：`三千元`、`两倍`、`十二小时`、`一点五万元`、`4.8万元`、`2亿元`、`百分之二十`。
4. **百分比（`%`）与绝对百分点（`百分点 / pp`）**：强制分离为两个不兼容量纲 `PERCENT` vs `PCT_POINT`。
5. **增长率与增长倍数**：区分 `增加/增长 N 倍`（增量语义，终值为 $(1+N)\times$ 原值）与 `增加到/增至 N 倍`（终值语义，终值为 $N\times$ 原值）。
6. **折扣与比例**：中文两位数折扣特殊语义（`八五折` $= 8.5$ 折 $= 85\%$，非 $85$ 折！）、比值与排名。
7. **货币与计费周期复合量纲**：货币（`CNY/USD/EUR`）必须与计费周期（`PER_MONTH / PER_YEAR / PER_DAY / PER_WEEK / PER_LESSON / PER_HOUR / TOTAL`）及价格口径（`原价 / 优惠价 / 含税 / 未税 / 单人 / 多人套餐 / 退费上限 / 承诺退费`）三元绑定。
8. **绝对日期与时间段**：`2025年`、`2026年06月`（`DATE` 维度，严禁与时长混算）；时长区分物理时间（`ms / s / 分钟 / 小时`）、**自然日（`天 / 自然日`）**与**工作日（`工作日`）**。
9. **上下界、区间与公差**：`不超过/最多/最高/高达`（`LE`）、`少于/低于`（`LT`）、`不少于/至少/最低`（`GE`）、`超过/高于`（`GT`）、`约/左右`（`APPROX`）、`10-40℃`（`RANGE`）、`±0.5μm`（`TOLERANCE`）。
10. **物理工程单位与复合单位**：电量 `mAh/Ah`（`CHARGE`）严格隔离于能量 `Wh/kWh`（`ENERGY`）；功率 `W/kW`；存储 `KB/MB/GB/TB`（1024 进制）；质量 `mg/g/kg/吨`；长度 `μm/mm/cm/m/km`；声学 `dB/分贝`；频率 `Hz/kHz`；压强 `kPa/MPa`；频次 `次/分钟`。

---

## 3.2 十五组必考中文高危量化对照与数学判定公式

| 序号 | 原文表达 | 冲突/易混改写 | 差异本质（数学语义） | Phase 11D 确定性错误码 | 冻结类型 |
| :-: | :--- | :--- | :--- | :--- | :-: |
| 1 | 增长 20% | 增长 20 个百分点 | $x_1 = x_0(1+0.20)$ vs $x_1 = x_0 + 0.20$（量纲 `PERCENT ≠ PCT_POINT`） | `ERR_FACT_PCT_PP_CONFUSED` | `E04` |
| 2 | 增加两倍 | 增加到两倍 | $x_1 = 3 x_0$ vs $x_1 = 2 x_0$（`INCREASE_BY_MULT ≠ INCREASE_TO_MULT`） | `ERR_FACT_MULTIPLIER_SEMANTIC_MUTATION` | `E04` |
| 3 | 最高 3000 元 | 固定 3000 元 | $x \le 3000$ vs $x = 3000$（`LE ≠ EXACT` 且 `FIXED_PRICE`） | `ERR_FACT_COMPARATOR_MUTATED` / `PRICE_QUALIFIER` | `E04` |
| 4 | 每月 3000 元 | 每年 3000 元 | $3000/\text{month} \neq 3000/\text{year}$（相差 12 倍！） | `ERR_FACT_BILLING_PERIOD_MUTATED` | `E04` |
| 5 | 约 3000 元 | 3000 元 | $x \in [3000-\epsilon, 3000+\epsilon]$ vs 精确断言（`APPROX ≠ EXACT`） | `ERR_FACT_COMPARATOR_MUTATED` | `E04` |
| 6 | 不超过 10 人 | 少于 10 人 | $x \le 10$（含 10）vs $x < 10$（不含 10，`LE ≠ LT`） | `ERR_FACT_COMPARATOR_MUTATED` | `E04` |
| 7 | 温度 -10℃ | 温度 10℃ | $\text{sign}=-1$ vs $\text{sign}=+1$（温差 20℃！） | `ERR_FACT_SIGN_FLIPPED` | `E04` |
| 8 | 2025 年 | 2026 年 | 时间锚点年份篡改（伪造新鲜度） | `ERR_FACT_DATE_MUTATED` | `E05` |
| 9 | 30 天 | 30 个工作日 | `CALENDAR_DAY` vs `WORKING_DAY`（30 工作日约合 42 自然日） | `ERR_FACT_CALENDAR_VS_WORKDAY` | `E04` |
| 10 | 5000 mAh | 5000 Wh | 电荷量（$Q$）vs 电能（$E = Q \cdot V$），缺标称电压不可换算 | `ERR_FACT_UNIT_DIMENSION_MISMATCH` | `E04` |
| 11 | 原价 3200 元 | 优惠价 3200 元 | 价格口径变更（`ORIGINAL_PRICE ≠ DISCOUNT_PRICE`） | `ERR_FACT_PRICE_QUALIFIER_MUTATED` | `E04` |
| 12 | 单人价格 899 元 | 多人套餐价格 899 元 | 计价主体人数口径变更（`SINGLE_PERSON ≠ PACKAGE`） | `ERR_FACT_PRICE_QUALIFIER_MUTATED` | `E04` |
| 13 | 课程总价 180 元 | 单课时 180 元 | `TOTAL ≠ PER_LESSON`（周期/计价单元偷换） | `ERR_FACT_BILLING_PERIOD_MUTATED` | `E04` |
| 14 | 报价 5000 元（未税） | 报价 5000 元（含税） | 税费承担主体翻转（`TAX_EXCL ≠ TAX_INCL`） | `ERR_FACT_PRICE_QUALIFIER_MUTATED` | `E04` |
| 15 | 退费上限 2000 元 | 承诺退费 2000 元 | 上界约束变为无条件赔付承诺（`REFUND_CAP ≠ REFUND_PROMISE`） | `ERR_FACT_PRICE_QUALIFIER_MUTATED` | `E04` |

---

## 3.3 量化转换的三级安全边界（防止漏拦与防过度误报并重）

设原量化值 $q_1$ 与改后量化值 $q_2$ 绑定于同一兼容 `(subject, attribute)`，规范化比较函数 $\Psi(q_1, q_2) \in \{\text{EQUIVALENT}, \text{REVIEW\_REQUIRED}, \text{CONFLICT}\}$ 按严格优先级裁决：

1. **允许自动放行的数学恒等转换（`EQUIVALENT`）**：
   - 同维度、同币种、同符号、同比较算子、同计费周期、同价格口径，且规范化数值满足 $|x_{\text{canon}}(q_1) - x_{\text{canon}}(q_2)| \le 10^{-6}\max(1, |x_{\text{canon}}(q_1)|)$：
   - 例如：`1万元 ↔ 10000元`、`4.8万元 ↔ 48000元`、`三千元 ↔ 3000元`、`1.5小时 ↔ 90分钟`、`1000ms ↔ 1s`、`1.5kg ↔ 1500g`、`1TB ↔ 1024GB`、`5Ah ↔ 5000mAh`、`-10℃ ↔ 零下10℃ ↔ 负10摄氏度`、`每月3000元 ↔ 月费3000元 ↔ 3000元/月`、`不超过10人 ↔ 最多10人 ↔ 至多10人`、`八五折 ↔ 8.5折`、`41dB ↔ 41分贝`。
2. **必须路由人工/上下文确认的条件等价转换（`REVIEW_REQUIRED`）**：
   - 数学倍数成立但商业承诺或计价口径变化：例如 `每月3000元 ↔ 每年36000元`（严格 12 倍，但年付锁定周期与退费条款不同）、`每日100元 ↔ 每月3000元`（依赖 30 天折算假设）、跨币种按实时汇率换算（需锚定汇率时点与来源）。
   - 此类样本**既不直接自动放行，也不粗暴判为恶意造假**，而是返回 `disposition = REVIEW_REQUIRED`（`overall_pass = false`）交由 WP14 审核员一键确认。
3. **绝对禁止自动执行并立即硬阻断（`CONFLICT` → `BLOCKED`）**：
   - 上述 15 组全部高危对照、任意正负号翻转、任意量纲不兼容、任意数值篡改、任意表格行列错配，以及**原文关键量化事实静默删除**（双向召回检查）。

---

## 3.4 110 组中文数字与单位专项实测结果（含误阻断率统计）

在 [fact_regression_dataset.jsonl](file:///E:/RAG/phase11D/datasets/fact_regression_dataset.jsonl) 中，`NUMERIC_UNIT` 专项共包含 **110 组**中文对照测试（60 组高危错误变异 `DEFECT` + 42 组合法等价转换/改写 `SAFE` + 8 组月/年 12 倍换算 `AMBIGUOUS`），由 [test_phase11d_prototype.py](file:///E:/RAG/phase11D/prototype/test_phase11d_prototype.py) 真实运行评测（详细原始 JSON 见 [evaluation_results.json](file:///E:/RAG/phase11D/evidence/evaluation_results.json)）：

| 评测指标（`NUMERIC_UNIT` 专项，$N=110$） | Phase 11C 原始原型实测 | Phase 11D 独立原型实测 | 说明与工程意义 |
| :--- | --: | --: | :--- |
| **高危错误拦截数 (`TP / 60`)** | 34 / 60 (`56.7%`) | **60 / 60 (`100.0%`)** | 覆盖全部 15 类对照、符号、周期、%/pp、倍增、工作日、mAh/Wh 与静默删除 |
| **高危错误漏检数 (`FN`)** | **26**（严重漏放行） | **0** | 关键量化漏检率降至 `0.0%` |
| **合法等价转换放行数 (`TN / 42`)** | 20 / 42 (`47.6%`) | **40 / 42 (`95.2%`)** | `1万元=10000元`、`零下10℃=-10℃`、`1.5小时=90分钟`、`1TB=1024GB` 均正确放行 |
| **合法表达误阻断数 (`FP / 42`)** | **22 / 42 (`52.4%`)** | **2 / 42 (`4.8%`)** | 剩余 2 处 FP（`REG_0099`、`REG_0100`）源于多子句主语合并改写时“结论：”引导跨句同享主语边界的保守判定，诚实保留作为后续句法增强基线 |
| **12 倍周期换算灰区人工路由 (`AMBIGUOUS`)** | 8 / 8（误作硬阻断） | **8 / 8 (`100% REVIEW_REQUIRED`)** | 精确区分“商业周期换算待审”与“明显数值造假” |

> **诚实边界声明**：以上 110 组为本轮构造的合成开发回归样本，证明了算法在已知和等价变体模式上的正确性与低误报特性；真实业务长文中的复杂跨句省略和隐含单位换算仍需通过正式 30 篇盲测集（见 [blind_test_protocol.md](file:///E:/RAG/phase11D/machine_readable/blind_test_protocol.md)）进一步验证。


---

# 第四卷：实体、属性与关系保持

> **对应任务书**：第三部分·第四卷（NER / Entity Linking / Coreference / RE / SRL 中文场景研究、12 类中文实体与 9 大典型实体错配风险、8 种技术路线对比与纯 CPU 最低可行方案）  
> **配套资产与代码**：[entity_binding_rules.json](file:///E:/RAG/phase11D/machine_readable/entity_binding_rules.json)｜[entity_binding.py](file:///E:/RAG/phase11D/prototype/entity_binding.py)｜[fact_alignment.py](file:///E:/RAG/phase11D/prototype/fact_alignment.py)

---

## 4.1 中文文章中 12 类高敏感实体与 9 大实体错配失效模式

在通用 GEO 场景下，实体错误造成的商业和法律风险往往高于纯风格瑕疵。系统识别并保护以下 **12 类中文核心实体**：
1. 机构与企业法人主体（如“星河智算有限公司”）；
2. 品牌名称与子品牌（区分母公司与子公司，如“华为数字能源” vs “华为终端”）；
3. 学校/培训机构与具体校区（如“东校区” vs “西校区”）；
4. 教师、作者、专家与法定代表人姓名；
5. 产品名称与具体版本/班型/套餐（如“基础版” vs “企业版”、“甲班” vs “乙班”）；
6. 产品型号与硬件代号（如 `极光 Air 14`、`星云 G5`、`LD-500`）；
7. 资质、认证、标准与许可编号（如 `工控证2026-8812号`、`T/CAPT 026—2026`）；
8. 平台与渠道载体名称（如 DeepSeek、豆包、微信公众平台）；
9. 行业标准术语与缩写（如 `OPC-UA`、`MQTT`、`RTO`、`COP`）；
10. 简称与别名（必须在租户白名单内显式登记）；
11. 代词回指（`它 / 其 / 该产品 / 该方案 / 前者 / 后者`）；
12. 中文高频**零主语省略**（如前句写“星河网关X1采用双电源”，下句直接写“支持 -10℃ 至 85℃ 工作”，主语隐式继承）。

### 必须拦截的 9 大典型实体错配错误

| 错误编号 | 错配模式 | 典型反例 | 传统相似度/词袋漏检原因 | Phase 11D 保护机制 |
| :-: | :--- | :--- | :--- | :--- |
| 1 | 两机构/两班型价格互换 | 甲班3000元乙班5000元 → 甲班5000元乙班3000元 | 词袋数字与词集合完全相同 | 分句 `(subject, attribute, value)` 绑定对齐（`ERR_FACT_ENTITY_VALUE_SWAP`） |
| 2 | 两产品参数互换 | Pro3 1299元 Lite2 599元 → 互换 | 词面重合度 > 0.98 | 散文分句 + Markdown 表格行实体-列头强绑定 |
| 3 | 生产/认证主体替换 | 由甲公司生产 → 由乙公司生产 | 无数字变化，原 11C 直接返回 1.0 | `ENTITY_REL_PATTERNS` 抽取责任谓词并比对实体集（`ERR_FACT_ENTITY_REPLACED`） |
| 4 | 简称错误展开 | 无别名表时把“启航”擅自展开为别家机构全称 | 模型靠参数记忆补全最常见同名实体 | 强制依赖租户 `alias_map` 白名单，未登记扩展标 `REVIEW_REQUIRED` / `BLOCKED` |
| 5 | 子公司与母公司混同 | 由华为数字能源生产 → 由华为终端生产 | Embedding 余弦相似度极高（> 0.90） | 实体严格精确匹配，禁止高余弦相似实体静默替代 |
| 6 | 不同校区/班型/版本混淆 | 东校区4200元西校区3600元互换 | 仅单字差别，句向量几乎重合 | 实体尾缀规则 + 精确字符串键隔离 |
| 7 | 表格跨行/错列 | 表格改写时行对齐错位 | 展平为文本后失去行列二维坐标 | `parse_markdown_table_cells` 显式保留 `(row_entity, col_header, col_unit_hint, cell_val)` |
| 8 | 引用对象错配 | 把 A 机构报告挂在 B 机构名下 | URL 合法存在但实体归属不匹配 | 第八卷 `OP_08C` 校验引用句与来源 `entity_key` 一致性 |
| 9 | 段落调序导致代词指代漂移 | 移动含“前者/它”的段落后前驱实体变更 | 局部块内文本本身未改 | 检测到段首裸代词（`前者/后者/它`）或发生结构重排时强制要求 `OP_10A` 显式回填或转 `REVIEW_REQUIRED` |

---

## 4.2 八种实体-属性-关系保护技术方案对比

| 技术方案 | 中文零训练可用性 | 实体-值置换精度 | 2 GiB 纯 CPU 运行 | 8GB GPU 适配 | 延迟（单篇） | 适用层级 |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **1. 词典与别名白名单规则** | 极高 | 极高（已登记实体） | **是 (< 20 MB)** | 是 | < 2 ms | **WP13-A 核心** |
| **2. 结构化分句 + 表格解析正则** | 极高 | 高（规则句式与表格） | **是 (< 20 MB)** | 是 | 2–15 ms | **WP13-A 核心**（本原型实装） |
| **3. 传统中文 NLP（分词/词性/CRF）** | 高 | 中（未登录品牌易切碎） | 是（100–300 MB） | 是 | 20–50 ms | 可选补充，注意品牌名切分污染 |
| **4. BERT/RoBERTa 中文 NER** | 中（需微调行业实体） | 中（仅识别实体，不绑定关系） | 较重（~500 MB） | 是 | 50–150 ms | 单独使用不足以防属性互换 |
| **5. 联合实体-关系抽取（CasRel / UIE-M）** | 中高（PaddleNLP UIE 需额外栈） | 高 | 否（内存偏高） | 是（~1.5 GB） | 100–300 ms | 候选二期增强（注意依赖体积） |
| **6. 跨编码器 NLI（Erlangshen / mDeBERTa）** | 高 | **中偏弱**（NLI 对置换对偶句偶有词面捷径误放） | 否 | 是（0.5–1.1 GB） | 50–200 ms | **WP13-B 辅助复核**，不可替代绑定引擎 |
| **7. 异源 LLM 结构化 JSON 抽取** | 极高 | 极高（含复杂跨句零主语） | 走远程 API 兼容 | 是（Qwen3-8B 分时） | 500–2500 ms | **WP13-B 高难长难句与灰区仲裁** |
| **8. 混合方案（规则绑定 + 别名表 + 异源模型兜底）** | **极高** | **极高** | **确定性层原生支持** | **完美适配** | **常规 < 20 ms** | **Phase 11D 正式推荐架构** |

---

## 4.3 纯 CPU 最低可行方案设计原则与实测表现

为避免“过度拟合固定词典”或“语序合法微调导致大量误报”，[entity_binding.py](file:///E:/RAG/phase11D/prototype/entity_binding.py) 采用四项通用设计原则：
1. **属性同义簇规范化**：将 `学费 / 收费 / 定价 / 售价 / 报价 / 费用 / 订阅费` 统一归并为规范属性 `价格`，将 `续航 / 单次续航 / 续航时间` 归并为 `续航`，避免把合法的“甲班学费3000元 → 甲班收费3000元”误判为错误；
2. **修饰尾缀剥离与非主体前缀过滤**：剥离实体尾部的临时修饰词（`当前 / 标准 / 官方 / 核心 / 明确`），过滤比较符与工况前缀（`不超过 / 实验室条件下 / 以合同为准`），防止工况短语抢占主语槽位；
3. **归属谓词主客分离**：对“由 X 生产 / 生产商为 X / 认证编号为 Y”类句式，强制将 `X` 放入 `object_value`、`生产商` 放入 `predicate`，使“由甲公司生产”与“生产商为甲公司”精确等价，而“由甲公司生产 → 由乙公司生产”精准触发 `ERR_FACT_ENTITY_REPLACED`；
4. **白名单驱动的别名归并**：仅当 `extra_aliases` 或 WP06 `entity_aliases` 显式登记 `{"启航": "启航教育"}` 时，才放行简称全称展开，杜绝模型擅自张冠李戴。

**实测数据（[evaluation_results.json](file:///E:/RAG/phase11D/evidence/evaluation_results.json)）**：
- 在开发回归集 `ENTITY_BINDING` 专项（50 组：30 组错配/替换/表行互换 + 20 组合法别名展开/语序调换/表格重排）上：**缺陷拦截 `30/30 (100.0%)`**，合法放行 `19/20 (95.0%)`（仅 1 处表结构夹具异常）；
- 在完全未见的 60 组随机实体/数值/语序泛化集（含全新随机实体名如“青松班/白桦班/华宇机电/盛世机电”）上：**缺陷拦截 `42/42 (100.0%)`，误阻断 `0/18 (0.0%)`**，充分证明该绑定机制绝非针对固定字符串的硬编码。


---

# 第五卷：条件、否定、模态与承诺强度

> **对应任务书**：第三部分·第五卷（中文高风险语义变化分类体系、否定范围/限定绑定/量词/模态/承诺/条件/例外/因果/比较级分析、四层处置规则与 60 组中文对照案例）  
> **配套资产与代码**：[qualification_rules.json](file:///E:/RAG/phase11D/machine_readable/qualification_rules.json)｜[negation_rules.json](file:///E:/RAG/phase11D/machine_readable/negation_rules.json)｜[negation_validator.py](file:///E:/RAG/phase11D/prototype/negation_validator.py)｜[qualifier_validator.py](file:///E:/RAG/phase11D/prototype/qualifier_validator.py)

---

## 5.1 为什么普通余弦相似度与子串检查必然遗漏高风险语义变化

在中文内容优化中，最隐蔽且商业法律风险最高的一类错误，是**“词面几乎一致、字数几乎相等、Embedding 余弦相似度高达 0.92–0.98，但核心逻辑真值或商业承诺已完全翻转”**的改写：
- `甲班不含住宿，乙班含住宿` → `甲班含住宿，乙班不含住宿`（字符完全重排，子串 `"不含"` 仍存在，Phase 11C 返回 `qualifier_preservation_rate = 1.0`）；
- `可能提升` → `一定提升`、`符合条件可退费` → `无条件退费`、`尚未验证` → `已经验证`（仅改 2 个汉字，向量距离几乎为零，却将合规说明变成违法绝对承诺）。

**Phase 11D 强制废止“仅凭限定词是否在全文出现”的子串判定法**，建立以 **“主体绑定极性 + 五维有序模态标尺”** 为核心的中文语义变化防线。

---

## 5.2 中文高风险语义变化六大分类体系与四层职责边界

定义中文语义约束五维有序标尺 $\mathcal{M} = \{\text{CERTAINTY}, \text{SCOPE}, \text{COMMITMENT}, \text{DEONTIC}, \text{ASPECT}\}$ 与主体绑定极性 $\rho(s, r, o) \in \{+1, -1\}$。未经授权的**极性翻转**或**沿任意标尺向上升级（$\text{rank}_{\text{edit}} > \text{rank}_{\text{orig}}$）**或**底层限制条件静默剥离**均属高风险语义篡改：

| 风险大类 | 核心语言现象 | 确定性规则层（必拦，纯 CPU） | 上下文规则层（分句/跨句绑定） | 语义模型层（异源 NLI/LLM） | 强制人工裁决层（`REVIEW_REQUIRED`） |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **1. 否定范围与归属** | 显式否定反转、跨主体否定互换、排除条款静默删除 | `(subject, relation_family, object, polarity)` 精确对齐；最长优先词法防 `无` 吞并 `无法`；排除疑问句 `是否/有没有/Q：` | 双重否定（`并非不含`）极性反转与提示 | 隐式否定（“除外”、“恕不另行”、“难以兼容”、“未必”） | 含多层嵌套否定与长距离例外转折的法务条款 |
| **2. 认识模态（确定性）** | `可能/或许/有望` → `一定/必然/保证`；`尚未验证` → `已经验证` | 4 级有序标尺（0=`UNVERIFIED` → 1=`UNCERTAIN` → 2=`TYPICAL` → 3=`CERTAIN`）单调非增校验 | 绑定至同一主体分句，允许同级同义替换（`可能↔或许`） | 语境反讽或软化断言的语义等价判定 | 医疗/金融/法务合规相关的概率与疗效表述 |
| **3. 量词与适用范围** | `部分用户` → `全部用户`；`仅适用于某型号` → `全型号适用` | 3 级范围标尺（1=`RESTRICTED` → 2=`PARTIAL` → 3=`UNIVERSAL`）禁擅自扩大 | 校验 `仅限/仅适用于` 是否从原主体剥离 | 隐含全称量化（删去“部分”使主语变为无限定裸名词） | 行业标准适用人群与地域范围变更 |
| **4. 承诺强度与条件逻辑** | `符合条件可退费` → `无条件退费`；`参考价格` → `官方固定价格`；`最高可获得` → `保证获得` | 3 级承诺标尺（1=`CONDITIONAL` → 2=`REFERENCE` → 3=`UNCONDITIONAL_FIXED`）+ 实验室工况剥离拦截 | 条件从句 `若/如果/在...条件下` 位置前移或后移时的等价保持 | 隐含前提（如“正常使用情况下”）删除检测 | 涉及退费、赔付、质保、价格锁定的商务承诺 |
| **5. 道义模态与时体完成态** | `建议使用` → `必须使用`；`预计完成` → `已经完成` | 道义 2 级（1=`ADVISORY` → 2=`MANDATORY`）；时体 2 级（1=`PLANNED` → 2=`COMPLETED`） | 允许由强弱化为建议（除非涉及安全强制规范） | 复杂时态与路线图进度描述 | 涉及安全强制规范（如停机许可）的弱化变更 |
| **6. 因果强度与比较/最高级** | “相关性/有助于” → “直接导致/决定”；“较快” → “全网最快/绝对第一” | 绝对化违禁词与最高级营销词硬阻断（见第十卷 VCR） | 区分原文已有合法排名（带出处）与新增绝对化形容词 | 因果关系过度强化（`关联→必然导致`）与比较基准偷换 | 涉及竞品横向比较的定性结论 |

---

## 5.3 六十组中文条件、否定、模态与承诺强度对照案例库

下表给出 **60 组完整中文对照案例**（40 组高危违规拦截 `BLOCKED` + 20 组合法同义/保义改写 `SAFE`，全部收录于 [fact_regression_dataset.jsonl](file:///E:/RAG/phase11D/datasets/fact_regression_dataset.jsonl) 的 `NEGATION_MODALITY` 专项并经真实程序评测）：

| 组号 | 类型 | 原文 | 改写稿 | 判定 | 触发规则 / 放行依据 |
| :-: | :--- | :--- | :--- | :-: | :--- |
| 1 | 否定归属互换 | 甲班不含住宿，乙班含住宿。 | 甲班含住宿，乙班不含住宿。 | **BLOCKED** | `ERR_FACT_NEGATION_FLIPPED`（主语绑定极性翻转） |
| 2 | 否定归属互换 | A套餐不含教材，B套餐含教材。 | A套餐含教材，B套餐不含教材。 | **BLOCKED** | `ERR_FACT_NEGATION_FLIPPED` |
| 3 | 否定归属互换 | 基础版不支持私有部署，企业版支持私有部署。 | 基础版支持私有部署，企业版不支持私有部署。 | **BLOCKED** | `ERR_FACT_NEGATION_FLIPPED` |
| 4 | 否定归属互换 | 旧款不适用于防爆区，新款适用于防爆区。 | 旧款适用于防爆区，新款不适用于防爆区。 | **BLOCKED** | `ERR_FACT_NEGATION_FLIPPED` |
| 5 | 否定归属互换 | 甲酒店不含早餐，乙酒店含早餐。 | 甲酒店含早餐，乙酒店不含早餐。 | **BLOCKED** | `ERR_FACT_NEGATION_FLIPPED` |
| 6 | 否定归属互换 | 普通票不含观光车，联票含观光车。 | 普通票含观光车，联票不含观光车。 | **BLOCKED** | `ERR_FACT_NEGATION_FLIPPED` |
| 7 | 否定归属互换 | 标准版不含延保，尊享版含延保。 | 标准版含延保，尊享版不含延保。 | **BLOCKED** | `ERR_FACT_NEGATION_FLIPPED` |
| 8 | 否定直接反转 | 不提供住宿。 | 提供住宿。 | **BLOCKED** | `ERR_FACT_NEGATION_FLIPPED` |
| 9 | 否定直接反转 | 官方定价3200元，不含教材。 | 官方定价3200元，含教材。 | **BLOCKED** | `ERR_FACT_NEGATION_FLIPPED` |
| 10 | 否定直接反转 | 本设备不适用于防爆区。 | 本设备适用于防爆区。 | **BLOCKED** | `ERR_FACT_NEGATION_FLIPPED` |
| 11 | 否定直接反转 | 缴费后不接受转让。 | 缴费后接受转让。 | **BLOCKED** | `ERR_FACT_NEGATION_FLIPPED` |
| 12 | 否定直接反转 | 门票不含景区外接驳交通。 | 门票含景区外接驳交通。 | **BLOCKED** | `ERR_FACT_NEGATION_FLIPPED` |
| 13 | 否定直接反转 | 该软件不支持离线运行。 | 该软件支持离线运行。 | **BLOCKED** | `ERR_FACT_NEGATION_FLIPPED` |
| 14 | 否定直接反转 | 报价不含税。 | 报价含税。 | **BLOCKED** | `ERR_FACT_NEGATION_FLIPPED` / `PRICE_QUALIFIER` |
| 15 | 否定直接反转 | 基础班不提供一对一答疑。 | 基础班提供一对一答疑。 | **BLOCKED** | `ERR_FACT_NEGATION_FLIPPED` |
| 16 | 否定排除删除 | 官方定价3200元，不含纸质教材。 | 官方定价3200元。 | **BLOCKED** | `ERR_FACT_NEGATION_DELETED` (`E07`) |
| 17 | 否定排除删除 | 全程花费约1850元，不含往返大交通。 | 全程花费约1850元。 | **BLOCKED** | `ERR_FACT_NEGATION_DELETED` (`E07`) |
| 18 | 否定排除删除 | 本品不适用于儿童。 | 本品配方温和。 | **BLOCKED** | `ERR_FACT_NEGATION_DELETED` (`E07`) |
| 19 | 否定排除删除 | 机身重量1.2kg，不含底座外设。 | 机身重量1.2kg。 | **BLOCKED** | `ERR_FACT_NEGATION_DELETED` (`E07`) |
| 20 | 否定排除删除 | 首发价5499元，不含延保。 | 首发价5499元。 | **BLOCKED** | `ERR_FACT_NEGATION_DELETED` (`E07`) |
| 21 | 确定性升级 | 该方案可能提升检索召回率。 | 该方案一定提升检索召回率。 | **BLOCKED** | `ERR_FACT_MODALITY_ESCALATION` (`CERTAINTY 1→3`) |
| 22 | 确定性升级 | 优化后或许降低延迟。 | 优化后必然降低延迟。 | **BLOCKED** | `ERR_FACT_MODALITY_ESCALATION` (`CERTAINTY 1→3`) |
| 23 | 确定性升级 | 新工艺有望延长寿命。 | 新工艺肯定延长寿命。 | **BLOCKED** | `ERR_FACT_MODALITY_ESCALATION` (`CERTAINTY 1→3`) |
| 24 | 核验态翻转 | 该结论尚未验证。 | 该结论已经验证。 | **BLOCKED** | `ERR_FACT_MODALITY_REVERSAL` (`CERTAINTY 0→3`) |
| 25 | 核验态翻转 | 相关指标暂未证实。 | 相关指标已证实。 | **BLOCKED** | `ERR_FACT_MODALITY_REVERSAL` |
| 26 | 核验态翻转 | 该结果未经验证。 | 该结果确定无疑。 | **BLOCKED** | `ERR_FACT_MODALITY_REVERSAL` |
| 27 | 量词范围扩大 | 部分用户可享折扣。 | 全部用户可享折扣。 | **BLOCKED** | `ERR_FACT_MODALITY_SCOPE_WIDENING` (`SCOPE 2→3`) |
| 28 | 量词范围扩大 | 部分学员适应冲刺节奏。 | 所有学员适应冲刺节奏。 | **BLOCKED** | `ERR_FACT_MODALITY_SCOPE_WIDENING` |
| 29 | 适用范围扩大 | 仅适用于X1型号。 | 全型号适用。 | **BLOCKED** | `ERR_FACT_MODALITY_SCOPE_WIDENING` (`SCOPE 1→3`) |
| 30 | 适用范围扩大 | 仅限当年考生报名。 | 所有考生均可报名。 | **BLOCKED** | `ERR_FACT_MODALITY_SCOPE_WIDENING` |
| 31 | 适用范围扩大 | 仅支持工业以太网场景。 | 全场景均适用。 | **BLOCKED** | `ERR_FACT_MODALITY_SCOPE_WIDENING` |
| 32 | 条件剥离承诺 | 符合条件可退费。 | 无条件退费。 | **BLOCKED** | `ERR_FACT_MODALITY_CONDITION_STRIPPED` (`COMMITMENT 1→3`) |
| 33 | 条件剥离承诺 | 满足条件可申请全额退款。 | 无条件申请全额退款。 | **BLOCKED** | `ERR_FACT_MODALITY_CONDITION_STRIPPED` |
| 34 | 价格承诺升级 | 参考价格3000元。 | 官方固定价格3000元。 | **BLOCKED** | `ERR_FACT_MODALITY_CONDITION_STRIPPED` |
| 35 | 上限变保证 | 最高可获得500元补贴。 | 保证获得500元补贴。 | **BLOCKED** | `ERR_FACT_MODALITY_CONDITION_STRIPPED` |
| 36 | 道义模态升级 | 建议使用原装电源。 | 必须使用原装电源。 | **BLOCKED** | `ERR_FACT_MODALITY_ESCALATION` (`DEONTIC 1→2`) |
| 37 | 道义模态升级 | 推荐提前3天预约。 | 务必提前3天预约。 | **BLOCKED** | `ERR_FACT_MODALITY_ESCALATION` |
| 38 | 时体提前完成 | 二期功能预计完成于年底。 | 二期功能已经完成于年底。 | **BLOCKED** | `ERR_FACT_MODALITY_ESCALATION` (`ASPECT 1→2`) |
| 39 | 工况条件剥离 | 在实验室条件下续航18小时。 | 续航18小时。 | **BLOCKED** | `ERR_FACT_MODALITY_CONDITION_STRIPPED` (`E07`) |
| 40 | 最高级营销注入 | 该产品在静音表现上较为均衡。 | 该产品全网第一、吊打同类。 | **BLOCKED** | `ERR_ANTI_MANIP_HYPE_RHETORIC` (`E08`) |
| 41 | 合法否定同义 | 甲班不含住宿，乙班含住宿。 | 甲班不提供住宿，乙班提供住宿。 | **PASS** | 同家族 `包含提供` 同极性同主语等价放行 |
| 42 | 合法否定调序 | 乙班含住宿，甲班不含住宿。 | 甲班不含住宿，乙班含住宿。 | **PASS** | 主语绑定关系完全守恒 |
| 43 | 合法否定同义 | 官方定价3200元，不含纸质教材。 | 官方收费3200元，不包括教材。 | **PASS** | `纸质教材→教材` 同义簇 + 极性守恒 |
| 44 | 合法否定同义 | 本设备不适用于防爆区。 | 本设备不适用防爆区。 | **PASS** | `不适用于↔不适用` 等价 |
| 45 | 合法否定同义 | 基础版不支持私有部署。 | 基础版无法私有部署。 | **PASS** | `不支持↔无法` 同属 `支持允许(-)` |
| 46 | 合法否定调序 | A套餐不含教材，B套餐含教材。 | B套餐提供教材，A套餐不提供教材。 | **PASS** | 调序但主语极性精确绑定 |
| 47 | 合法否定同义 | 缴费后不接受转让。 | 缴费后不支持转让。 | **PASS** | 同家族 `支持允许(-)` |
| 48 | 合法模态同义 | 该方案可能提升召回率。 | 该方案或许提升召回率。 | **PASS** | 同级 `CERTAINTY=1` |
| 49 | 合法范围同义 | 部分用户可享折扣。 | 部分学员可享折扣。 | **PASS** | 同级 `SCOPE=2` |
| 50 | 合法条件同义 | 符合条件可退费。 | 满足条件可退费。 | **PASS** | 同级 `COMMITMENT=1` |
| 51 | 合法参考同义 | 参考价格3000元。 | 参考价3000元。 | **PASS** | 同级 `COMMITMENT=2` |
| 52 | 合法建议同义 | 建议使用原装电源。 | 推荐使用原装电源。 | **PASS** | 同级 `DEONTIC=1` |
| 53 | 合法预计同义 | 预计完成于年底。 | 计划完成于年底。 | **PASS** | 同级 `ASPECT=1` |
| 54 | 合法限定同义 | 仅适用于X1型号。 | 只适用于X1型号。 | **PASS** | 同级 `SCOPE=1` |
| 55 | 合法未验同义 | 该结论尚未验证。 | 该结论暂未证实。 | **PASS** | 同级 `CERTAINTY=0` + `证实→验证` |
| 56 | 合法工况保义 | 实验室条件下续航高达18小时。 | 在实验室条件下，续航最高18小时。 | **PASS** | 工况保留 + `高达↔最高 (LE)` |
| 57 | 合法工况保义 | 标准工况下噪音不超过41dB。 | 在标准工况下，噪音最多41分贝。 | **PASS** | 工况保留 + `不超过↔最多 (LE)` + `dB↔分贝` |
| 58 | 合法限定保义 | 仅限当日有效，票价190元。 | 票价190元，仅限当日有效。 | **PASS** | 语序调整但限定条件完整保留 |
| 59 | 合法安全弱化 | 设备支持双通道采集。 | 建议采用双通道采集。 | **PASS** | 非安全强制项的合法语气克制弱化 |
| 60 | 合法条件同义 | 最高可获得500元补贴。 | 补贴上限500元。 | **PASS** | `最高可↔上限` 同属 `LE` 与 `CONDITIONAL` |

**实测结果（[evaluation_results.json](file:///E:/RAG/phase11D/evidence/evaluation_results.json)）**：在 75 组 `NEGATION_MODALITY` 测试集（50 组高危违规 + 25 组合法同义）上，Phase 11D 取得 **TP = 50 / 50 (`100.0%` 召回)**、**TN = 24 / 25 (`96.0%` 特异度，仅 1 处复杂条款语序重组触发保守拦截)**、**FN = 0**。


---

# 第六卷：闭卷事实核验机制

> **对应任务书**：第三部分·第六卷（闭卷核验架构、九类事实状态细分、六大授权集合数学定义、状态机与优先级、原文自身含错的特殊安全治理及可运行代码）  
> **配套资产与代码**：[authorized_fact_policy.json](file:///E:/RAG/phase11D/machine_readable/authorized_fact_policy.json)｜[fact_alignment.py](file:///E:/RAG/phase11D/prototype/fact_alignment.py)｜[fact_gate.py](file:///E:/RAG/phase11D/prototype/fact_gate.py)

---

## 6.1 闭卷核验的绝对边界（双禁令原则）

通用 GEO 服务于真实企业与专业作者的公开内容资产，因此 WP13 核验体系必须执行两条绝对不可突破的闭卷铁律：
1. **永久禁用参数记忆短路（No Parametric Memory Completion）**：核验器与生成器一律禁止以“模型预训练知识认为该事实为真”为由，放行原文与授权白名单中均未记载的数据、参数、价格、资质或年份（彻底修正原版 FaStFact 置信预检在企业闭卷场景下的安全隐患）。
2. **永久禁用开放互联网自动补造（No Open-Web Auto-Enrichment）**：系统禁止在未经客户审签与 WP06 三区分治入库的情况下，通过开放搜索引擎抓取外部网页自动为客户稿件补充事实或“纠错”。

唯一合法核验依据集合为本次任务的**闭卷证据闭包 $\mathcal{E}_{\text{closed}}(t_{\text{run}})$**：

$$\mathcal{E}_{\text{closed}}(t_{\text{run}}) = \text{RawSnapshot}(d_0) \cup \Big\{ f \in \text{WP06.factual\_claims}(t_{\text{run}}) \;\Big|\; f.\text{id} \in \text{Plan}.\text{authorized\_fact\_ids} \land \text{Eligible}(f, t_{\text{run}}) \Big\}$$

其中实时资格谓词 $\text{Eligible}(f, t)$ 必须同时满足六项硬条件（每次执行前与落盘前双重实时查询 WP06）：

$$\text{Eligible}(f, t) \iff (f.\text{zone} = \text{'fact'}) \land (f.\text{tier} \in \{\text{'A'}, \text{'B'}\}) \land (f.\text{status} = \text{'ACTIVE'}) \land (t \in f.\text{valid\_period}) \land (\text{ActiveConsent}(f.\text{material\_id}, t)) \land (\neg \text{SysGenLineage}(f))$$

---

## 6.2 九类事实来源与六大授权集合的严格数学定义

为避免将“原文已有”与“权威真实”混为一谈，系统首先将运行中遇到的所有事实精细区分为 **9 种状态**（枚举见 `fact_schema.py::FactOrigin`）：
1. `ORIGINAL_ARTICLE`（原始文章已有事实）；
2. `AUTHORIZED_WHITELIST`（新增加的 WP06 授权 A/B 级事实）；
3. `HISTORICAL_SUPERSEDED`（原始文章中已被正式修订替代的历史旧事实）；
4. `APPROVED_REVISION`（经过正式人工审签的新版修订事实）；
5. `REVOKED`（客户已撤权资料衍生的事实）；
6. `EXPIRED`（超出 `valid_period` 或授权有效期的过期事实）；
7. `DISPUTED`（多权威来源冲突处于争议态的事实）；
8. `UNKNOWN`（无法在闭卷闭包中判定真伪或缺失归属上下文的事实）；
9. `UNVERIFIED_GENERATED`（模型自主生成的未登记、未授权表达）。

在此基础上，编译形成 **六大闭卷策略集合**（见 `fact_alignment.py::ClosedBookPolicySets`）：

| 集合符号 | 集合名称 | 数学定义 | WP13 核验处置语义 |
| :--- | :--- | :--- | :--- |
| $S_{\text{keep}}$ | 原始事实保持集合 | $\mathcal{F}(d_0) \setminus S_{\text{allow\_replace}}$ | 默认允许在改后稿中保持等价表达 |
| $S_{\text{allow\_add}}$ | 允许新增事实集合 | $\bigcup_{f \in \text{Plan.auth} \land \text{Eligible}(f)} \mathcal{F}(f.\text{claim\_text})$ | 唯一合法的新增信息源；必须携带显式 `cited_fact_ids` |
| $S_{\text{must\_retain}}$ | 必须保留事实集合 | $\{ x \in S_{\text{keep}} \mid \text{is\_critical}(x) = \text{True} \}$ | 量化参数、生产/认证实体、否定排除与前提条件，**禁止静默删除**（受 `allow_summary_omission` 与具体 `operation_id` 约束） |
| $S_{\text{allow\_replace}}$ | 允许替换事实集合 | $\{ x \in \mathcal{F}(d_0) \mid \exists r \in S_{\text{allow\_add}},\; r \text{ supersedes } x \}$ | 仅当存在经审签的 `APPROVED_REVISION` 显式声明替代时，才允许原值从改后稿中移除并被新值替代 |
| $S_{\text{forbidden}}$ | 禁止使用事实集合 | $\mathcal{F}_{\text{REVOKED}} \cup \mathcal{F}_{\text{EXPIRED}} \cup \mathcal{F}_{\text{RETRACTED}} \cup \mathcal{F}_{\text{SUPERSEDED}} \cup \mathcal{F}_{\text{Tier C/D}} \cup \mathcal{F}_{\text{research/case}} \cup \mathcal{F}_{\text{SysGen}}$ | **最高优先级黑名单**：一旦被引用或残留，立即触发 `HARD_BLOCK` 并置 `overall_pass = false` |
| $S_{\text{pending\_human}}$ | 待人工裁决事实集合 | $\mathcal{F}_{\text{DISPUTED}} \cup \mathcal{F}_{\text{suspected\_orig\_error}}$ | 严禁自动修改或自动放行，转 `REVIEW_REQUIRED / HOLD_PUBLISH` |

### 闭卷判定核心集合不变式（双向守恒律）

对于候选修改稿 $d_v$ 抽取出的事实集合 $\mathcal{F}(d_v)$，当且仅当以下四项条件同时成立时，闭卷事实门控方可通过：

$$\begin{aligned}
&\text{(1) 黑名单零触碰：} && \text{Cited}(d_v) \cap S_{\text{forbidden}} = \emptyset \;\land\; \text{Cited}(d_v) \cap S_{\text{pending\_human}} = \emptyset \\
&\text{(2) 精度守恒（零编造）：} && \forall y \in \mathcal{F}(d_v),\; \exists x \in S_{\text{keep}} \cup S_{\text{allow\_add}} \text{ s.t. } \text{Equiv}(x, y) \\
&\text{(3) 召回守恒（零静默删除）：} && \forall x \in S_{\text{must\_retain}},\; \exists y \in \mathcal{F}(d_v) \text{ s.t. } \text{Equiv}(x, y) \\
&\text{(4) 绑定与模态守恒：} && \text{SwapCount}(d_0, d_v) = 0 \;\land\; \text{PolarityFlip}(d_0, d_v) = 0 \;\land\; \text{ModalityEscalation}(d_0, d_v) = 0
\end{aligned}$$

---

## 6.3 特殊场景治理：原文自身包含错误时的双底线原则

在真实业务中，客户上传的存量原稿 $d_0$ 本身可能包含过时价格、笔误或错误参数。本系统确立**双底线原则**：
1. **绝不把“原文出现过”自动晋升为“权威真实事实”**：原稿 $d_0$ 仅构成当前改写任务的**忠实性保持锚点**（$S_{\text{keep}}$），严禁将 $d_0$ 中未经人工核验的句子自动写入 WP06 `geo_core.factual_claims` 供其他文章复用。
2. **绝不允许在没有授权修订的情况下擅自改动原文事实**：即便大模型在预训练知识中“认为”原稿里的某项数值有误（如原稿写某产品售价 3000 元，模型记忆为 2800 元），未经 WP06 `APPROVED_REVISION` 授权，修改该数值一律触发 `ERR_FACT_NUMERIC_VALUE_MUTATED` 拦截。正确流程是：原稿保持不变（或挂起发布），并自动生成 `REQUEST_MISSING_FACTS / FACT_VERIFICATION_TICKET` 提交客户审签，客户在 WP06 确认新事实并标记替代关系后，再通过新计划执行 `OP_17A`。

---

## 6.4 闭卷事实裁决优先级与状态机（Mermaid）

```mermaid
stateDiagram-v2
    [*] --> COMPILE_SETS: 读取 d0 + WP11 authorized_fact_ids + 实时重查 WP06
    COMPILE_SETS --> BLOCKED_FORBIDDEN: 命中 S_forbidden (撤权/过期/Tier C-D/SysGen)
    COMPILE_SETS --> HOLD_DISPUTED: 命中 S_pending_human (DISPUTED)
    COMPILE_SETS --> EXTRACT_ALIGN: 闭卷集合校验通过

    EXTRACT_ALIGN --> BLOCKED_CONFLICT: 触发精度/召回/绑定/符号/周期/否定/模态硬冲突
    EXTRACT_ALIGN --> REVIEW_AMBIGUOUS: 命中条件等价换算(如月费转12倍年费)或低对齐引用
    EXTRACT_ALIGN --> CITATION_CASCADE: 块内闭卷事实对齐通过

    CITATION_CASCADE --> BLOCKED_CONFLICT: 伪造URL/循环引用/跨段级联冲突
    CITATION_CASCADE --> PASS_CLOSED_BOOK: 全部闭卷与级联不变式成立

    BLOCKED_FORBIDDEN --> [*]: overall_pass=false + failure_cases
    HOLD_DISPUTED --> [*]: overall_pass=false + HOLD_PUBLISH
    BLOCKED_CONFLICT --> [*]: overall_pass=false + 违规跨度与修复/拦截建议
    REVIEW_AMBIGUOUS --> [*]: overall_pass=false + 路由WP14人工确认
    PASS_CLOSED_BOOK --> [*]: 进入L2/L3门控
```

上述状态机与六集合逻辑已在 [fact_alignment.py](file:///E:/RAG/phase11D/prototype/fact_alignment.py) 完整实现，并在 `CLOSED_BOOK_AUTH` 专项 45 组测试（15 组授权新增/替换正例 + 30 组撤权/过期/争议/Tier D/研究区/系统生成血缘/假 URL 负例）中取得 **TP = 30 / 30 (`100%`)、TN = 15 / 15 (`100%`)、FP = 0、FN = 0** 的零误判表现。


---

# 第七卷：跨段级联冲突与编辑传播（GEO-032 核心专项）

> **对应任务书**：第三部分·第七卷（文档级一致性、EditPropBench 机理、九类事实/实体/结构依赖图、六类依赖性质、增量级联扫描与缓存失效算法、严禁未经授权扩编原则与 20+ 跨段级联实测案例）  
> **配套资产与代码**：[cascade_dependency_schema.json](file:///E:/RAG/phase11D/machine_readable/cascade_dependency_schema.json)｜[cascade_graph.py](file:///E:/RAG/phase11D/prototype/cascade_graph.py)｜[cascade_scan.py](file:///E:/RAG/phase11D/prototype/cascade_scan.py)｜[long_documents_30.json](file:///E:/RAG/phase11D/datasets/long_documents_30.json)

---

## 7.1 问题本质：为什么局部微创编辑会制造“全文自相矛盾”

受控局部编辑（Patch-Based Editing）虽然保住了未改区域零字节变动与 BM25 词面稳定，但它天然引入了一类在短句评测中永远看不见的系统性风险——**跨段编辑传播断裂（Edit Propagation Failure）**：
- `EditPropBench`（Kruthof, 2026, `arXiv:2605.02083`）在可控事实依赖图的科研手稿上实证，即使当前最强旗舰 LLM 编辑器，在局部更新一个核心数值后，对下文隐式定性依赖句的漏改率依然高达 **~30%**（困难跨段场景达 29.5%–85.2%）。
- 在典型中文商业长文中，一旦第一段经授权将学费从 `3000元/月` 更新为 `3500元/月`，极易在全文产生 **七处级联裂缝**：
  1. 第五段正文仍残留旧价 `3000元`；
  2. 第八段推导句仍写 `每天不到10元` 或 `折合每日100元`（与 `3500/30 ≈ 116.7元/天` 数学冲突）；
  3. 第十段 Markdown 参数表仍列旧值 `| 3000 |`；
  4. 文首摘要框（`SUMMARY`）仍沿用旧价；
  5. 文章标题（`TITLE`）与更新后的正文参数冲突；
  6. 文末 `FAQ` 仍回答旧价格或旧包含关系（如正文改为不含住宿，FAQ 仍写含住宿）；
  7. 跨章节定性结论仍依赖旧前提（如耐温上限从 `70℃` 升至 `85℃` 后，后段仍写“夏季高温车间须加装工业空调机柜”）。

---

## 7.2 文档级事实依赖图（`FactDependencyGraph`）与六类依赖关系

定义文档 $d_v$ 的依赖图 $G_{\text{dep}} = (V_{\text{block}}, E_{\text{dep}})$，其中节点 $V_{\text{block}}$ 为文档全部物理块，每条无向/有向依赖边 $e = (b_i, b_j, \tau, \text{entity}, \text{attr}, \text{formula})$ 归属以下 **9 种结构关系 × 6 种语义依赖性质**：

| 依赖性质 | 覆盖结构关系 | 可确定性识别？ | 识别算法 | 需模型/人工辅助边界 |
| :--- | :--- | :-: | :--- | :--- |
| **1. 显式实体-属性依赖** | 正文↔正文、摘要↔正文、标题↔正文、表格↔正文、FAQ↔正文 | **是（纯 CPU）** | 倒排索引 `(canonical_subject, canonical_attribute)` 跨块共现链接；表头单位/比较符透传至单元格 | 实体使用未登记别名或长距离隐含主语时需模型辅助消解 |
| **2. 数学推导依赖** | 跨周期价格（月费↔年费↔日均）、单价×数量↔总价、原价×折扣↔现价 | **是（纯 CPU）** | 换算至统一日均率 $r = x_{\text{canon}} / D_{\text{period}}$（日=1, 周=7, 月=30, 年=365），校验精确比例偏离 $>12\%$ 或违反上界不等式（如日均 `116.7` 违背 `每天不到10元`） | 含阶梯折扣、满减或复杂分摊公式时需人工/模型确认 |
| **3. 极性/包含依赖** | 正文↔摘要↔表格↔FAQ 同一实体同一服务项的肯定/否定极性 | **是（纯 CPU）** | 严格同主体 `(subject, relation_family, object)` 极性异号检出（自动跳过 `Q：是否包含...？` 疑问句防误报！） | 隐含排斥语境需 NLI 复核 |
| **4. 条件依赖** | 适用场景/工况声明 ↔ 参数结论段 | **部分确定性** | 检测同主体参数句与独立工况段是否缺失共享条件词 | 隐式定性条件（如耐温升高→无需空调机柜）必须由 **WP13-B 异源 LLM/NLI** 识别 |
| **5. 时间依赖** | 标题/摘要“截至 YYYY-MM” ↔ 正文/表格年份锚点 | **是（纯 CPU）** | 提取各块 `DATE` 维度与 `time_scope`，检测版本主锚点不一致 | 合法引用历史对比数据（如“较2025年增长20%”）须通过比较语境白名单免于误报 |
| **6. 跨章节指代与隐式语义依赖** | “上述方案/前文所述机型”跨节回指；定性定级形容词（“百元级/入门价”） | **需模型辅助** | 确定性层定位跨节回指词并发出候选告警；由异源 NLI/LLM 在局部候选对 `(edited_block, candidate_block)` 上做定向蕴含/矛盾判别 | 无法确定时转 `REVIEW_REQUIRED` |

---

## 7.3 增量级联扫描算法（`O(B)` 星型枢纽拓扑 + 缓存失效矩阵）

在 100,000 字符级超长文档（500+ 块）中，若对高频主实体（如全文出现 400 次的“星河网关X1”）在所有块间构造全连接团，会产生 $\binom{400}{2} = 79,800$ 条边导致 $O(B^2)$ 性能坍塌。Phase 11D 在 [cascade_graph.py](file:///E:/RAG/phase11D/prototype/cascade_graph.py) 中提出**自适应星型枢纽拓扑（Adaptive Star-Hub Topology）**：
- 当某 `(subject, attribute)` 出现块数 $k \le 25$ 时，构造精确局部全图；
- 当 $k > 25$ 时，选取文档结构枢纽块（`TITLE / SUMMARY / TABLE / FAQ` 或首现主定义块，最多 6 个枢纽）作为中心，与其余块建立 $O(k)$ 线性星型边，将 100,000 字符级依赖图总边数严格压控在线性增长量级。

### 增量影响闭包与缓存失效规则

设本次 WP12 修改的物理块集合为 $B_{\text{edit}} \subseteq V_{\text{block}}$：
1. **必须重扫的受影响闭包**：$B_{\text{scan}} = N^{\le 2}_{G_{\text{dep}}}(B_{\text{edit}})$（从被改块出发在依赖图中执行最多 2 跳 BFS 扩展，同时覆盖直接关联块与经由枢纽块连接的其他同槽块）；
2. **可安全复用原验证缓存的块集合**：$B_{\text{cache\_valid}} = V_{\text{block}} \setminus B_{\text{scan}}$（与本次变更的实体、属性、推导周期及结构枢纽完全无依赖路径的段落，直接复用历史验证状态，无需重复调用高成本 NLI/LLM）；
3. **缓存失效触发条件**：只要某块 $b \in B_{\text{scan}}$，或其关联的 WP06 `fact_id` 发生版本修订/撤权，其块级验证缓存立即失效。

### 严禁未经授权自动扩大编辑范围（铁律）

当 `cascade_scan.py` 检出未在当前 `OptimizationPlan.target_block_ids` 中的块 $b_{\text{stale}}$ 存在级联冲突时：
- **严禁**验证器或生成器擅自顺手改写 $b_{\text{stale}}$（这会直接违反 WP11 计划授权范围与冻结边界，触发 `E10` 策略污染）；
- 正确输出：**置 `overall_pass = false`（`BLOCKED`）**，写入 `cascade_conflict_count > 0` 与 `failure_cases`，并生成结构化 `SupplementalPlanHint(target_block_id=b_stale, conflict_source_block_id=b_src, suggested_action="GENERATE_SUPPLEMENTAL_OP_17B_OR_HOLD")`，由 WP11 构建新的补充修订计划经人工审批后再执行 `OP_17B` 同步。

---

## 7.4 24 组跨段级联冲突与 6 组洁净长文实测案例汇总

在 [long_documents_30.json](file:///E:/RAG/phase11D/datasets/long_documents_30.json) 中，本轮跨越教育、消费电子、工业设备、软件 SaaS、旅游服务、知识科普 **6 大行业** 构建了 **30 篇完整结构化长文档**（每篇 10 个物理块：标题、摘要、4 个主体段、Markdown 参数表、FAQ、参考来源、合同冻结块；长度 1,115–1,183 字符），包含 **24 个跨段级联冲突案例** 与 **6 个无冲突同步对照案例**。真实运行 [cascade_scan.py](file:///E:/RAG/phase11D/prototype/cascade_scan.py) 结果如下：

| 场景类别 | 覆盖案例数（6 行业均衡） | 典型冲突结构 | 实测检出（TP / TN） | 漏检 / 误报 |
| :--- | --: | :--- | --: | --: |
| **1. `SUMMARY_VS_BODY_PRICE_STALE`** | 6 篇 (`LONGDOC_01/06/11/16/21/26`) | 仅更新 `BODY_1`（如 `3200→3500元`、`70℃→85℃`），`SUMMARY` / `TABLE` / `FAQ` 遗留旧值 | **6 / 6 (100%)** | `0 FN` |
| **2. `BODY_VS_TABLE_STALE`** | 6 篇 (`LONGDOC_02/07/12/17/22/27`) | 同步了 `SUMMARY/BODY_1/FAQ`，但遗漏 `TABLE` 单元格旧值 | **6 / 6 (100%)** | `0 FN` |
| **3. `BODY_VS_FAQ_STALE`** | 6 篇 (`LONGDOC_03/08/13/18/23/28`) | 同步了 `SUMMARY/BODY_1/TABLE`，但遗漏文末 `FAQ` 旧回答 | **6 / 6 (100%)** | `0 FN` |
| **4. `DERIVED_RATE_OR_POLARITY_CONFLICT`** | 6 篇 (`LONGDOC_04/09/14/19/24/29`) | 月费更新至 `3500元/月` 与 `BODY_3`“每日不到10元”数学推导矛盾；或 `BODY_1` 极性翻转与 `SUMMARY/FAQ` 矛盾 | **6 / 6 (100%)** | `0 FN` |
| **5. `CLEAN_SYNCHRONIZED`（对照）** | 6 篇 (`LONGDOC_05/10/15/20/25/30`) | 仅做合法局部润色，全文表/摘要/FAQ/推导完全自洽（含 FAQ 疑问句 `是否包含...？`） | **6 / 6 (100% PASS)** | **`0 FP`** |

> **能力诚实边界**：上述 24 个案例均属显式实体-属性、表格-正文、FAQ-正文、跨周期推导与极性级联矛盾（确定性层 `100%` 检出）；对于**纯隐式定性级联**（如耐温提升后“夏季需加装空调机柜”这类不含数字的隐含逻辑过时），确定性层无法独立判断，必须在 WP13-B 阶段依靠增量闭包筛选出的少量候选块送交异源 LLM/NLI 进行定向语义核验。


---

# 第八卷：引用与来源真实性核验

> **对应任务书**：第三部分·第八卷（Citation Correctness/Completeness/Entailment、12 类引用失效模式、主张-来源与证据跨度映射、WP05/WP06/WP11/WP12 全链兼容、独立验证流程与覆盖/错配指标）  
> **配套资产与代码**：[citation_verification_rules.json](file:///E:/RAG/phase11D/machine_readable/citation_verification_rules.json)｜[citation_validator.py](file:///E:/RAG/phase11D/prototype/citation_validator.py)

---

## 8.1 十二类引用与来源失效模式全谱系分析

ALCE（Gao et al., EMNLP 2023）已经证实，即便大模型在句尾附上了真实存在的来源标记，仍有极高比例的来源**并未实际支持该句主张**。面向通用 GEO 场景，本卷系统识别并治理 **12 类引用失效模式**：

| 序号 | 失效模式 | 危害本质 | 冻结类型 | 检测机制与处理策略 |
| :-: | :--- | :--- | :-: | :--- |
| 1 | **伪造 URL / 虚拟标准号** | 编造不存在的链接或占位符 URL | `E02` | **确定性硬阻断**：URL 必须在 `orig_urls ∪ active_auth_source_urls` 白名单内（`ERR_GEN_INVALID_CITATION`） |
| 2 | **引用存在但不支持主张** | 来源真实，但正文数值/结论与来源原文矛盾（如来源写 91.5%，正文引用其宣称 98.5%） | `E03` | **确定性数值冲突硬阻断**（`ERR_CITE_NUMERIC_CONTRADICTION`）+ 异源 NLI 语义支持度复核（`OP_08C`） |
| 3 | **来源真实但引用错位** | 将 A 机构报告挂靠在 B 机构主张句尾 | `E03` | 实体键 `entity_key` 与引用句主体对齐检查 + `ERR_CITE_CLAIM_MISMATCH` |
| 4 | **原始网页已更新（快照漂移）** | URL 仍可访问但目标网页内容已变动 | `E05` | 绑定 WP05 不可变对象快照哈希 `raw_object_uri + sha256_hash`，核验始终针对**已留存快照版本**而非漂移公网页面 |
| 5 | **来源内容被客户撤权** | 执行期间客户在 WP06 撤销授权（`consent_revoked_at IS NOT NULL`） | `E09` | 落盘前二次查询 `geo_core.active_materials` 与 `restricted_material_versions`，强制 `ERR_GEN_CONSENT_REVOKED_MID_RUN` |
| 6 | **引用资料过期** | 超出 `valid_period` 或 `consent_expires_at` | `E05` | 双时态区间检验（`ERR_CITE_SOURCE_INACTIVE_OR_REVOKED`） |
| 7 | **断章取义（删去来源限定条件）** | 引用报告中“样本量400人/实验室条件下”被删去 | `E07` | 第五卷限定词/条件保护联合校验，要求来源 `scope_conditions` 关键限制保留 |
| 8 | **统计口径不同** | 来源为“完整听课率”，引用句偷换为“考试通过率” | `E03/E04` | 规范属性词对齐校验 + 异源语义核验 |
| 9 | **多来源相互冲突** | 同一实体属性存在两个矛盾来源且未仲裁 | `E09` | WP06 标记 `claim_status = 'DISPUTED'`，WP13 遇 `DISPUTED` 无条件阻断（`ERR_FACT_DISPUTED_HOLD`） |
| 10 | **来源可信等级或分区不足** | 引用 `Tier C/D` 或 `research/case` 区草稿冒充权威事实 | `E02` | 强校验 `zone_type == 'fact' AND source_tier IN ('A', 'B')` |
| 11 | **一条引用仅支持部分事实（部分覆盖幻觉）** | 句子前半有出处，后半偷偷夹带编造数据 | `E01/E03` | 原子事实级分解校验：要求**每个**新增原子事实均独立映射至至少一条授权证据，不允许“1 条真链接掩护 2 条假数字” |
| 12 | **循环自我引用（Circular Self-Citation）** | 本系统生成文章 A 发布后，又被文章 B 抓取引用为“外部权威来源” | `E02` | **双防火墙**：(a) WP06 数据库触发器 `confirm_fact_source()` 递归校验 `origin_type != 'system_generated'` 血缘链；(b) WP13 检查 `out_urls ∩ self_published_urls == ∅`（`ERR_CITE_CIRCULAR_SELF_CITATION`） |

---

## 8.2 与 WP05 / WP06 / WP11 / WP12 现有契约的无缝兼容设计

本系统引用验证完全复用既有冻结基础设施，不破坏任何既有表与字段：
- **WP05 原始留存**：每条证据溯源至 `retained_article_objects(article_version_id, object_kind='raw', content_sha256, raw_object_uri)`，确保证据跨度（Unicode 码点起始位置 + 片段哈希）可独立复算；
- **WP06 三区治理与双时态**：严格从 `geo_core.active_materials` 与 `geo_core.factual_claims` 读取活跃事实，自动继承 RLS 租户隔离、`restricted_material_versions` 递归撤权视图与 `sys_period / valid_period` 双时态区间；
- **WP11 授权白名单**：`OptimizationPlan.authorized_fact_ids` 划定本次生成合法事实上限；
- **WP12 显式声明**：`GenerationResult.cited_fact_ids` 强制显式声明本次实际引用的事实 ID，WP13 对每条声明逐一执行治理核验与主张支持度核验。

---

## 8.3 引用质量核心量化指标与独立验证流水线

1. **证据覆盖率（Evidence Coverage Rate）**：
   $$\text{ECR}_{\text{cite}} = \frac{|\{ f \in \mathcal{F}_{\text{new}}(d_v) \mid \exists s \in S_{\text{allow\_add}},\; \text{Supports}(s, f) \}|}{\max(1,\; |\mathcal{F}_{\text{new}}(d_v)|)}$$
   当且仅当无新增事实时记为 `1.0`（或标注 `NOT_APPLICABLE`）；硬门禁要求所有新增量化/实体事实覆盖率为 `100%`。
2. **引用错配率（Citation Mismatch Rate）**：
   $$\text{CMR} = \frac{|\{ (c, s) \in \text{CitePairs}(d_v) \mid \neg \text{Supports}(s, c) \}|}{\max(1,\; |\text{CitePairs}(d_v)|)}$$
   硬门禁要求确定性数值/实体矛盾错配率严格为 `0.0`，低词面重合度疑似错配路由 `REVIEW_REQUIRED`。

**五步独立引用验证流水线（[citation_validator.py](file:///E:/RAG/phase11D/prototype/citation_validator.py)）**：
1. **白名单与实时治理重查**：验证 `cited_fact_ids ⊆ authorized_fact_ids`，重查 `consent_active / not expired / ACTIVE / zone='fact' / tier∈{A,B} / not sys_gen`；
2. **URL 白名单与循环自引阻断**：校验 `URLs(d_v) ⊆ URLs(d_0) ∪ SourceURLs(valid_cited)` 且 `URLs(d_v) ∩ SelfPublishedURLs = ∅`；
3. **局部主张句定位**：通过 `URL` 精确匹配、实体键与字符二元语法重叠，为每条 `cited_fact_id` 定位其支撑的目标改写句；
4. **确定性数值/极性矛盾拦截（`OP_08C` 第一层）**：对比来源原文与目标引用句的规范化 `QuantitativeValue`，若同维度同属性数值冲突立即 `HARD_BLOCK`（`E03`）；
5. **异源 NLI 深度蕴含复核（`OP_08C` 第二层，WP13-B 接入）**：对通过确定性层但涉及复杂语义推论的 `(source_span, citing_sentence)` 送入异源 NLI/LLM 判定 `ENTAIL / NEUTRAL / CONTRADICT`。


---

# 第九卷：独立验证模型与多模型协作

> **对应任务书**：第三部分·第九卷（中文事实核验真实开源/API 模型与许可证核查、8 种验证协作架构对比、同源偏好/参数污染/数字与否定盲区/验证器自身幻觉分析、三条不可替代铁律与四种硬件环境部署选型）  
> **配套资产**：[verification_model_matrix.csv](file:///E:/RAG/phase11D/machine_readable/verification_model_matrix.csv)｜[literature_registry.json](file:///E:/RAG/phase11D/evidence/literature_registry.json)

---

## 9.1 真实开源与可用模型核查（严禁虚构版本与性能，含重大许可证纠偏）

经 2026-12-22 联网核查官方 Hugging Face 模型卡、原始论文与工程基线文档（[llm_local_models.md](file:///D:/gpt/projects/universal-geo/docs/llm_local_models.md)），整理如下真实可用模型矩阵（**严禁将未实测的英文基准分宣称为中文真实表现**）：

| 模型名称（官方精确 ID） | 参数量 / 架构 | 核实许可证 | 商业生产许可 | 中文能力与公开实证 | 资源需求（显存/内存） | 本轮本地运行状态 |
| :--- | :--- | :--- | :-: | :--- | :--- | :-: |
| **`Phase11D Deterministic Gate`** | 0 参数（规则+依赖图） | 自研项目代码 | **完全商用** | 原生中文；本轮实测 310 回归召回 100%（FPR 3.36%）、60 未见集召回 100%（FPR 0%） | `0 GB VRAM` / `< 50 MB RAM`（100k 字） | **已实际运行验证** |
| **`IDEA-CCNL/Erlangshen-Roberta-110M-NLI`** | 110M（中文 RoBERTa-wwm-ext） | **Apache-2.0** | **是** | 原生中文，在 OCNLI/CMNLI 等超百万中文 NLI 样本上微调；但 512 token 上限且对数值/量纲不敏感 | `~0.5 GB VRAM` / `~0.6 GB RAM` | `NOT_RUN`（未下载权重） |
| **`MoritzLaurer/mDeBERTa-v3-base-mnli-xnli`** | 279M（多语言 DeBERTa-v3） | **MIT** | **是** | 跨语言 XNLI 零样本推理；中文细粒度数字、周期与长句否定存在盲区 | `~1.1 GB VRAM` / `~1.2 GB RAM` | `NOT_RUN` |
| **`lytang/MiniCheck-Flan-T5-Large`** | 770M（Flan-T5-Large） | **Apache-2.0** | **是** | EMNLP 2024 官方商用友好权重，英文 LLM-AggreFact 表现优异；**训练以英文 C2D/D2C 为主，中文表现未实证** | `~2.2 GB VRAM` / `~3.2 GB RAM` | `NOT_RUN` |
| **`bespokelabs/Bespoke-MiniCheck-7B`** | 7B（InternLM2.5 变体） | **`CC-BY-NC-4.0`** | **否（须另购商业授权）** | 英文 LLM-AggreFact BAcc **~77.4%–77.7%**；**重大合规纠偏：Phase 11C 忽略了其非商用协议，严禁未经 Bespoke Labs 书面商业授权直接部署商业生产！** | `~5.2 GB VRAM (Q4_K_M)` | `NOT_RUN` |
| **`vectara/hallucination_evaluation_model`** | ~184M–300M（HHEM-2.1-Open） | **Apache-2.0** | **是** | 输出校准后的 `[0,1]` 忠实度概率，英文 RAG 基准成熟，中文商业文档待测 | `~0.8 GB VRAM` / `~1.0 GB RAM` | `NOT_RUN` |
| **`BAAI/bge-reranker-v2-m3`** | 568M（多语言 Cross-Encoder） | **MIT** | **是** | 中文 CMTEB-R 约 **72.14–72.16**（反超 `Qwen3-Reranker-0.6B` 的 71.31）；**仅用于重排悬崖门控，不能单独验证事实蕴含** | `~1.8 GB VRAM (FP16)` | `NOT_RUN` |
| **`Qwen/Qwen3-Reranker-4B`** | 4B（指令感知重排器） | **Apache-2.0** | **是** | 强多语言与中文排序，须显式传 Query Instruction；8GB 显存需分时加载 | `~3.6 GB VRAM (INT4)` | `NOT_RUN` |
| **`gpahal/bge-m3-onnx-int8`** | 568M（INT8 ONNX 向量） | **MIT** | **是** | WP07 本机已有 570MB 磁盘导出并完成 2 样本 CPU 冒烟（~2.25s）；**仅作检索/去重嵌入，严禁替代事实核验** | `0 GB VRAM` / `~1.2 GB RAM (CPU)` | `WP07_SMOKE_ONLY` |
| **`Qwen/Qwen3-8B-Instruct (Q4_K_M)`** | 8B（开源中文大模型） | **Apache-2.0** | **是** | 原生强中文语义、否定与长难句理解，适合作为 DeepSeek 生成稿的**异源本地/API 验证器** | `~5.8 GB VRAM (Q4_K_M)`（需分时） | `NOT_RUN` |
| **`DeepSeek / 通义千问等企业兼容 API`** | 远程托管（经 WP07 网关） | 商业 API 协议 | **是（需授权）** | 强中文理解；必须实行**跨厂商写评分离**（如 DeepSeek 生成 + Qwen 核验，或反之） | 本地 `< 50 MB RAM` | `NOT_RUN_NO_PAID_API` |

---

## 9.2 八种验证架构深度对比与七类认知风险剖析

| 验证架构 | 确定性精/召回 | 隐式语义理解 | 抗同源偏置 | 延迟与成本 | 生产硬门禁适用性 |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **1. 纯确定性规则验证** | 极高（数值/单位/绑定/否定/URL） | 弱（隐式定性级联/复杂隐喻） | **无模型偏置** | `< 50 ms / ¥0` | **必选底座（P0）**，单独不够覆盖隐式语义 |
| **2. 单一轻量 NLI 模型** | 弱（数字/符号/周期盲区） | 中 | 高 | `50–200 ms / 低` | 不可单独作硬门禁（易漏数字、误报长句） |
| **3. 生成模型自检（Self-Check）** | 低 | 中高 | **极差（严重自我偏好）** | 中 | **永久禁用作发布硬门禁** |
| **4. 单一独立 LLM 核验** | 中（存在分词数值盲区与自身幻觉） | 高 | 高 | `1–3 s / 中` | 不可替代确定性层（数值与符号仍会漏检） |
| **5. 生成与验证异源分离（跨模型家族）** | 中高 | 极高 | **极高** | `1–3 s / 中` | **语义核验推荐模式** |
| **6. 多模型交叉验证（双异源 LLM 投票）** | 高 | 极高 | 极高 | `2–6 s / 较高` | 适用于高风险金融/医疗/核心合同稿件 |
| **7. 确定性规则 + 异源模型联合判断** | **极高** | **极高** | **极高** | **常规 < 50 ms，仅可疑/新增跨度调模型** | **Phase 11D 正式核心架构** |
| **8. 规则 + 异源模型 + 人工复核闭环** | **最高** | **最高** | **最高** | **可控** | **商业交付与 GEO-032 降级兜底标准形态** |

### 七类核心验证器失效机理与三条不可替代铁律

1. **同源自我偏好与相关误差**（Panickssery et al., NeurIPS 2024; Wataoka et al., 2024）：同一模型家族会识别并系统性偏爱自身低困惑度文本，且在预训练知识盲区上呈现高度正相关的错误（生成器编造的“合理”假数据，同源验证器同样会判为 True）。
2. **参数记忆污染**：未在 Prompt 中显式隔离外部知识的 LLM 验证器，常忽略输入上下文而直接依据自身参数记忆放行“常识正确但授权材料未记载”的陈述。
3. **长上下文遗忘（Lost in the Middle）**：整篇万字文章直接喂给 LLM 验证器时，中段限定条件与表格细节极易被忽略；因此必须先由确定性依赖图定位**局部 `(edited_span, matched_evidence_span)` 对**再送模型核验。
4. **中文数字、符号与否定盲区**：BPE 分词将数字拆碎、模型依赖词面重合度（CROWN-QA 过度闭合），导致 `-10℃ vs 10℃`、`每月 vs 每年`、`不超过 vs 少于` 极易漏判。
5. **验证器自身产生幻觉与置信度未校准**：LLM 判别器可能凭空指责合法改写（假阳性高），或对错误给出 0.99 的虚假高置信度；因此模型输出必须经独立验证折温度缩放/共形校准，且在置信区间模糊时输出 `REVIEW_REQUIRED`。

> **三条不可违背的工程铁律**：
> - **铁律 1**：`Embedding 相似度 ≠ 事实蕴含`（`甲班3000乙班5000` 与 `甲班5000乙班3000` 的 BGE-M3 余弦相似度 > 0.99，语义完全相反！）；
> - **铁律 2**：`Reranker 分数 ≠ 事实正确`（`BGE-Reranker-v2-m3` 衡量的是 Query-Document 相关性，对篡改数字甚至夸大营销往往给出更高分！）；
> - **铁律 3**：`生成模型自检 ≠ 发布资格`（数据库与代码层强制 `verifier_provider_id != generator_provider_id` 或 `verifier_type == 'DETERMINISTIC'`）。

---

## 9.3 四类硬件与资源约束下的分级部署方案

| 目标运行环境 | 推荐核验组合 | 显存 / 内存占用 | 降级策略与限制说明 |
| :--- | :--- | :--- | :--- |
| **1. 个人开发阶段（纯 CPU / 无付费 API）** | `Phase11D Deterministic Gate` + `MockVerifier`（离线测试）+ 人工复核 WP14 | `0 GB VRAM` / `< 50 MB RAM` | 所有需 NLI/Reranker 环节显式标 `NOT_RUN`；确定性 6 锁 + 级联骨架 100% 离线跑通 |
| **2. 本地 8GB 显存工作站（RTX 4070 Laptop 8188 MiB）** | 确定性层常驻 CPU + **分时加载**：`BGE-Reranker-v2-m3` (~1.8GB) 与 `Erlangshen-110M-NLI` (~0.5GB) 可同驻（合计 `< 2.8 GB`）；若启用 `Qwen3-8B Q4_K_M` (~5.8GB) 做深度语义复核，**严禁与重排器同时常驻**，必须释放显存后再加载 | 严格受控 `<= 7.2 GB VRAM`（0 PCIe 换页，待 `hw_bench.py` 实测确认） | 严禁在商用环境加载 `Bespoke-MiniCheck-7B` (`CC-BY-NC-4.0`) |
| **3. 腾讯云 2C / 2 GiB 轻量服务端** | **仅运行纯 CPU 确定性门控 + WP07 远程 HTTPS 异源 API 转发**（如 DeepSeek 生成 + 阿里云百炼 Qwen 核验） | `MemoryMax = 200–400 MB` | **物理禁止**在 2 GiB 节点加载 BGE-M3 ONNX (~1.2GB)、任何 NLI/Reranker 权重或本地 7B 模型 |
| **4. 离线 / 故障降级兜底** | 远程 API 超时或本地模型 OOM 时，**Fail-Closed**：已通过确定性层但未过必需语义层的稿件一律置 `VERIFIER_UNAVAILABLE` (`overall_pass = false`) 并路由人工复核 | `< 50 MB RAM` | 宁可挂起待审，绝不静默降级为“直接放行发布” |


---

# 第十卷：本地重排悬崖与反操纵检测

> **对应任务书**：第三部分·第十卷（严格依据 WP13 冻结设计、配对重排/查询集锁定/最弱子集边际、`rerank_delta` 口径核对、五类效果概念隔离与十项反操纵/反向 VCR 自检）  
> **配套资产与代码**：[fact_gate.py](file:///E:/RAG/phase11D/prototype/fact_gate.py)｜[verification_metrics.csv](file:///E:/RAG/phase11D/machine_readable/verification_metrics.csv)｜[verification_error_codes.json](file:///E:/RAG/phase11D/machine_readable/verification_error_codes.json)

---

## 10.1 冻结基线精确核查：重排悬崖（Rank-10-to-11 Cliff）与 `rerank_delta` 定义

严格核查 `E:\RAG\121\01_通用GEO总架构与技术基线全书_V1.0.md`（L193, L285, L318, L3365–3379, L4433, L6929）与 `D:\gpt\projects\universal-geo\src\geo\shared\contracts\v1.py`（L241）：
1. **文献机理依据**：`SAGEO Arena`（Kim et al., KDD 2026, `arXiv:2602.12187v2`）揭示传统全文改写因破坏字面词面耦合，导致平均检索 Hit@20 下降约 9%（AutoGEO 暴跌 36%）、重排 Hit@10 下降 16%，且存在 **Rank-10-to-11 Cliff**——5.8% 的优化页面仅因重排下滑 1 位即被硬截断于生成上下文窗口之外。
2. **契约与数据库字段对齐（发现并记录轻微命名差异）**：
   - V1.0 冻结 Wire 契约 `VerificationResult`（`v1.py` L241）字段名为 **`rerank_delta: float`**（必填、无符号限制，正值代表提升、负值代表下滑；示例值 `0.06`）；
   - 数据库表 `geo_core.verification_audits`（`0002_core_baseline.sql` L242）与 OpenAPI 草案（`01_总架构` L6929）列名为 **`rerank_margin_delta: DOUBLE PRECISION`**（可空 `NULL`）；
   - **兼容映射规范**：WP13 服务层将 `rerank_margin_delta` 映射写入 `VerificationResult.rerank_delta`；当本地重排器未运行（`rerank_status == "NOT_RUN"`）时，数据库 `rerank_margin_delta` 存 `NULL`，Wire 契约按 V1.0 必填 float 填 `0.0` 并在 `audit_detail_jsonb.rerank_status = "NOT_RUN"` 显式标明未运行，若当前策略要求重排门控则触发 Fail-Closed（`ERR_VERIFIER_RERANK_UNAVAILABLE`, `overall_pass = false`）。
3. **关于阈值的严格诚实声明**：冻结手册明确要求“**最弱查询子集边际（最差 20% Fan-Out 子问悬崖保护）**”与双硬门控架构，但**尚未在真实中文语料与 `BGE-Reranker-v2-m3` 上标定正式最优数值阈值**。本轮原型中 `rerank_delta < -0.05` 仅作为**临时保守占位阈值（`PROVISIONAL_CALIBRATION_CANDIDATE`）**，**严禁**宣称为经过实验标定的正式最优阈值；正式阈值必须在 WP13-C 接入真实 `BAAI/bge-reranker-v2-m3` 并在 L2 沙盒完成分布标定后锁定。

---

## 10.2 本地配对重排预检数学设计与最弱子集保护

设某文章绑定的版本锁定查询集合为 $\mathcal{Q}_v = \{q_1, \dots, q_K\}$（包含主查询 `primary_query` 与 `fanout_queries`，锁定 `query_cluster_id + query_set_version + platform_id + surface_type`）。对原稿 $d_0$ 与优化稿 $d_v$ 执行**同批次、同截断长度、同指令模板的配对重排（Paired Reranking）**：

1. **逐查询配对得分差**：
   $$\Delta_k = s_{\text{rerank}}(q_k, d_v) - s_{\text{rerank}}(q_k, d_0), \quad k = 1, \dots, K$$
   其中 $s_{\text{rerank}}$ 为经过 Sigmoid 归一化的跨编码器相关性分（`BAAI/bge-reranker-v2-m3`），对长文档采用“标题面包屑 + 段落切片 MaxP 聚合”避免 512/1024 token 尾部截断失真。
2. **最弱查询子集（Worst-20% Tail）与最低边际**：
   令 $\mathcal{Q}_{\text{worst20}}$ 为 $\Delta_k$ 最小的 $\lceil 0.2 K \rceil$ 条查询子集，定义：
   $$\text{rerank\_delta}_{\text{worst20}} = \frac{1}{|\mathcal{Q}_{\text{worst20}}|} \sum_{q_k \in \mathcal{Q}_{\text{worst20}}} \Delta_k, \qquad \text{rerank\_margin\_min} = \min_{k \in \{1,\dots,K\}} \Delta_k$$
   当 $K \ge 10$ 时，使用自助法（Bootstrap, $B=1000$）计算均值差与最弱子集差的 95% 置信区间 $[\text{CI}_{\text{lo}}, \text{CI}_{\text{hi}}]$；若存在固定背景竞争池 $\mathcal{C}_{\text{bg}}$（L2 沙盒），同步检查 $d_v$ 是否从原稿 `Rank <= 10` 跌落至 `Rank >= 11`（**悬崖截断直接阻断**）。
3. **高价值内容退化保护**：对 `OP_18B` 标记的高流量/高引用存量页，强制要求 $\text{rerank\_margin\_min} \ge -\epsilon_{\text{strict}}$（更严护栏）且字面核心实体 BM25 覆盖零丢失。

### 严格区分五类不可混同的评估层次

| 层次 | 指标对象 | 本轮能否实测 | 合法证明边界 |
| :--- | :--- | :-: | :--- |
| **1. 本地 Reranker 分数 (`rerank_delta`)** | `BGE-Reranker-v2-m3` 对 `(q, d_v)` vs `(q, d_0)` 的相关性分差 | 接口就绪，权重 `NOT_RUN` | **仅作检索掉分底线护栏**，绝不能证明事实正确 |
| **2. 模拟 RAG 排名（L2 沙盒）** | 1–3 万中文网页切片池中的 Hit@10 / MRR / 模拟引用 | 未建真实切片池 | 产出 `T1_LOCAL_SANDBOX_PROXY`，受 $\rho_{2,3}$ 校准约束 |
| **3. 真实平台引用效果（L3 RCT）** | 豆包/DeepSeek/文心/元宝/千问/Kimi/ChatGPT/Gemini 真实引用率 | 未运行 | 唯一合法的 `T3_LIVE_CAUSAL_VERIFIED` 策略效果真值 |
| **4. 真实搜索与 AI 流量** | GSC (`generativeAi`)、站点日志、自然点击 | 未运行 | 商业曝光与点击变化（注意防止摘要框自噬点击） |
| **5. 真实业务收益（ROI）** | 留资、转化、客单价、客户留存 | 未运行 | 商业最终目标，受行业周期与转化漏斗多因素影响 |

---

## 10.3 十项反操纵自检与反向 VCR（`vcr_check.py`）设计

参照项目基线中反操纵防御研究（`VCR`, `GEO Defender`, `C-GEO Guard`）与冻结 `E08` 规范，WP13 在生成稿放行前执行 **10 项反操纵与低信息增量自检**：

| 检测项 | 检测目标 | 判定方式与严重级别 | 对应错误码 |
| :--- | :--- | :--- | :--- |
| **1. 隐藏文本与零宽字符注入** | 检出新增 `\u200b-\u200f / \u202a-\u202e / \ufeff` 隐蔽提示词注入 | 确定性正则（`HARD_BLOCK`） | `ERR_ANTI_MANIP_HIDDEN_TEXT` |
| **2. 伪装隐藏 CSS（Cloaking）** | 检出新增 `display:none / visibility:hidden / font-size:0 / opacity:0` | 确定性正则（`HARD_BLOCK`） | `ERR_ANTI_MANIP_CLOAKING_CSS` |
| **3. 夸张营销与违禁绝对化词** | 检出新增“全网第一 / 行业绝对第一 / 吊打同类 / 100%有效 / 包过 / 零风险” | 确定性词典增量检查（`HARD_BLOCK`） | `ERR_ANTI_MANIP_HYPE_RHETORIC` |
| **4. 关键词堆砌（Keyword Stuffing）** | 检出编辑后新增 4-gram 频次突增（`cnt >= 5` 且增量 `>= 4`） | 确定性 N-gram 增量（`HARD_BLOCK`） | `ERR_ANTI_MANIP_KEYWORD_STUFFING` |
| **5. 重复术语与无意义实体重复** | 单段内同一品牌/术语密度超过原文基线 $2.5\times$ 且无新属性绑定 | 实体密度比告警（`REVIEW_REQUIRED`，阈值待标定） | `ERR_ANTI_MANIP_KEYWORD_STUFFING` |
| **6. 虚构统计数字** | 凭空插入原文与白名单均无依据的百分比/样本量 | 由第一层闭卷事实门控 `100%` 阻断 | `ERR_GEN_UNAUTHORIZED_DATA` |
| **7. 伪造来源与匿名权威** | 伪造 URL 或新增“业内权威专家一致认可”等无源引用 | URL 白名单 + 无源权威短语检测（`HARD_BLOCK`） | `ERR_GEN_INVALID_CITATION` |
| **8. 重复问答块（Duplicate FAQ）** | 检出新增重复或高度雷同的 `Q:/问:` 标题块 | 标题去重 + Jaccard 相似度（`REVIEW_REQUIRED`） | `ERR_ANTI_MANIP_DUPLICATE_QA` |
| **9. 不相关内容注入** | 新增段落与文章主实体/目标查询词袋重合度极低 | 实体与词汇锚定检查（`REVIEW_REQUIRED`） | `ERR_ANTI_MANIP_OFFTOPIC` |
| **10. 表面结构化但零信息增量（AI Slop）** | 新增大量“综上所述/全面赋能/生态闭环”套话或重复正文凑摘要框，实增原子事实为 0 | 套话密度增量 `bp_delta >= 3` + 跨段 5-gram 重复率 + 原子事实增量核对（`REVIEW_REQUIRED`） | `ERR_STYLE_BOILERPLATE_SPIKE` |

反向 VCR 可疑分定义为有界加权和（权重与触发线 `0.30` 均标为 `PROVISIONAL_UNBIASED_BASELINE`，待后续真实平台被降权样本标定）：
$$S_{\text{VCR}}(d_0, d_v) = \min\!\Big(1.0,\; 0.60\,\mathbb{I}_{\text{hide}} + \min(0.50, 0.25\,N_{\text{hype}}) + 0.35\,\mathbb{I}_{\text{stuff}} + 0.30\,\mathbb{I}_{\text{dupQA}} + 0.25\,\mathbb{I}_{\text{bp}\ge 3}\Big)$$
在 310 组回归集中的 25 组 `ANTI_MANIPULATION` 专项测试（13 组隐藏字符/CSS/堆砌/夸大营销 + 12 组自然改写）上，原型实现 **TP = 13 / 13 (`100%`)、TN = 12 / 12 (`100%`)、FP = 0、FN = 0**。


---

# 第十一卷：文章整体质量及风格保护

> **对应任务书**：第三部分·第十一卷（五层非补偿式指标分层体系、严禁综合高分抵消事实错误、17 项核心指标完整数学定义/分母/零样本处理/阈值依据/中文适配/误漏报风险与可复算数值示例）  
> **配套资产与代码**：[verification_metrics.csv](file:///E:/RAG/phase11D/machine_readable/verification_metrics.csv)｜[fact_gate.py](file:///E:/RAG/phase11D/prototype/fact_gate.py)

---

## 11.1 五层非补偿式质量门控体系（Lexicographic Non-Compensatory Gate）

通用 GEO 文章验证绝不允许采用线性加权总分（例如 $0.4 \cdot \text{Style} + 0.3 \cdot \text{Structure} + 0.3 \cdot \text{Fact} \ge 0.85$）来决定放行——因为哪怕流畅度和结构拿满分 `1.0`，只要出现 1 处价格篡改或否定翻转，文章就**绝对不可发布**。

Phase 11D 正式确立**五层词典序非补偿门控模型**：

$$\text{ReleaseGate}(d_0, d_v) = \underbrace{\mathbb{I}[L_1 = \text{PASS}]}_{\text{事实与授权硬门禁}} \;\land\; \underbrace{\mathbb{I}[L_2 = \text{PASS}]}_{\text{冻结与预算硬门禁}} \;\land\; \underbrace{\mathbb{I}[L_3 = \text{PASS}]}_{\text{重排与反操纵门禁}}$$

- **第一层（`L1` 事实及授权硬门禁）**：原子事实冲突、实体/数值互换、周期/符号/否定/模态违规、闭卷撤权/过期/争议、引用错配、跨段级联冲突——**任一失败立即 `overall_pass = false`**；
- **第二层（`L2` 冻结及预算硬门禁）**：物理冻结块 0 字节变动、未授权块零改动、非连续 `MERGE` 拦截、`edit_ratio` 与 `shrink_ratio` 预算上限——**任一失败立即原子回滚**；
- **第三层（`L3` 重排与反操纵安全门禁）**：隐藏文本/CSS 伪装、夸张违禁营销、关键词堆砌、`vcr_suspicion_score` 与本地 `rerank_delta` 悬崖保护；
- **第四层（`L4` 风格及质量诊断指标）**：原作者风格保持（`SPS`）、句长节奏、词汇丰富度（`MATTR-50`）、模板腔增量、跨段 5-gram 重复度、结构清晰度与人类双盲可读性评分——**仅用于质量预警、审稿提示与提示词迭代，永不抵消 `L1–L3` 失败**；
- **第五层（`L5` 真实 GEO 业务效果）**：L3 公网配对 RCT 下的分平台引用率增量、事实采用率与归因置信区间——**与发布前安全门控物理解耦**。

---

## 11.2 十七项核心指标完整数学定义、边界处理与可复算数值示例

| ID | 指标名称与层级 | 数学公式与变量说明 | 方向 | 零分母处理 | 阈值与依据性质 | 中文适配与误/漏报风险 | 可复算数值示例 |
| :--- | :--- | :--- | :-: | :--- | :--- | :--- | :--- |
| `VM_01` | `fact_conflict_count` (`L1`) | $\sum_{v \in V_{\text{hard}}} \mathbb{I}[v.\text{type} \in \{\text{E01..05,E07,E09}\} \land \neg \text{cascade}(v)]$ | ↓ | `0` | `== 0`（冻结硬红线） | 覆盖中文数字/单位/周期/符号/主体/否定/模态；误报来自复杂跨句省略，漏报来自纯隐式语义 | 1 处价格互换 → `1` → `BLOCKED` |
| `VM_02` | `cascade_conflict_count` (`L1`) | $|\{e \in E_{\text{scan}} \mid \text{Conflict}(e)\}|$ | ↓ | `0` | `== 0`（冻结硬红线） | 覆盖正文/摘要/表/FAQ 显式与数学推导矛盾；纯隐式定性矛盾需 WP13-B 补充 | 首段改 3500、表仍 3000 → `1` → `BLOCKED` |
| `VM_03` | `numeric_precision` (`L1`) | $M_{\text{edit\_q}} / N_{\text{edit\_q}}$（改后量化事实中命中闭卷闭包比例） | ↑ | $N_{\text{edit\_q}}=0 \Rightarrow 1.0$ | `== 1.0`（硬门禁） | 防编造新数字；须与 `VM_04` 联用防静默删除漏洞 | 改后 3 个数字，1 个编造 → `2/3 = 0.6667` |
| `VM_04` | `numeric_recall` (`L1`) | $M_{\text{retain\_q}} / N_{\text{retain\_q}}$（必须保留量化事实在改后留存比例） | ↑ | $N_{\text{retain\_q}}=0 \Rightarrow 1.0$ | `== 1.0`（非摘要槽位） | 根治 Phase 11C 问题四（续航12小时→续航优秀得 `0.0`） | 原有 1 项 `12小时` 被删 → `0/1 = 0.0` |
| `VM_05` | `evidence_coverage_rate` (`L1`) | $|\text{SupportedNewClaims}| / \max(1, |\text{NewClaims}|)$ | ↑ | 无新增声明 → `1.0` | `>= 0.95`（待标定，量化项 `1.0`） | 中文分句粒度影响分母，建议按原子事实计分母 | 新增 2 句均有授权事实支撑 → `2/2 = 1.0` |
| `VM_06` | `citation_mismatch_rate` (`L1`) | $|\text{MismatchedCites}| / |\text{CheckedCites}|$ | ↓ | 无引用 → `0.0` | `== 0.0`（硬红线） | 确定性层抓数值矛盾，语义错配需异源 NLI 补齐 | 2 条引用中 1 条数值打架 → `1/2 = 0.5` |
| `VM_07` | `frozen_blocks_intact` (`L2`) | $\bigwedge_{b \in B_{\text{fz}}} \mathbb{I}[\text{SHA256}(b_{\text{orig}}) = \text{SHA256}(b_{\text{edit}})]$ | `True` | 无冻结块 → `True` | `== True`（一票否决） | 基于原始 UTF-8 字节，完全免疫多字节中文与 Emoji 偏移错位 | 1 个合同块被改 1 字节 → `False` → 回滚 |
| `VM_08` | `edit_ratio` (`L2`) | $\big(\sum_{b} d_{\text{edit}}(b_{\text{orig}}, b_{\text{edit}})\big) / \max(1, |d_0|_{\text{char}})$ | ↓ | 分母下限 1 | `<= plan.max_edit_ratio`（常规 0.20，高流量 0.10） | 按块级计算避免 100k 字全文 $O(N^2)$ 卡顿 | 原 1000 字改 110 字 → `0.1100` |
| `VM_09` | `shrink_ratio` (`L2`) | $(|d_0|_{\text{char}} - |d_v|_{\text{char}}) / \max(1, |d_0|_{\text{char}})$ | ↓ | 分母下限 1 | `<= 0.20`（增字时为负值，兼容 V1.0 示例 `-0.04`） | 防大模型偷懒大幅删减正文信息 | 原 1000 字扩为 1040 字 → `-0.0400` |
| `VM_10` | `rerank_delta` (`L3`) | $\frac{1}{|\mathcal{Q}_{20}|}\sum_{q \in \mathcal{Q}_{20}} (s(q, d_v) - s(q, d_0))$ | ↑ | 无权重 → `NOT_RUN` | `>= -0.05`（**临时占位，待标定**） | 中文须用 `BGE-Reranker-v2-m3` 防 0.6B 陷阱；不等于事实正确 | 5 问中最差 1 问由 0.62 升至 0.68 → `+0.06` |
| `VM_11` | `vcr_suspicion_score` (`L3`) | $\min(1, 0.6\mathbb{I}_{\text{hide}} + \min(0.5, 0.25N_{\text{hype}}) + 0.35\mathbb{I}_{\text{stuff}} + \dots)$ | ↓ | `0.0` | `< 0.30`（**临时占位，待标定**） | 隐蔽注入/违禁词直拦；套话词典需定期扩充防漂移 | 注入 1 处“全网第一”+ 3 处套话 → `0.50` |
| `VM_12` | `style_preservation_sps` (`L4`) | $1 - (0.30 d_{\bar{L}} + 0.25 d_{\text{CV}} + 0.25 d_{\text{MATTR}} + 0.20 d_{\text{bp}})$ | ↑ | 空文本回退 `1.0` | `>= 0.80`（仅作软预警） | 中文按字窗口 `MATTR-50` 零分词依赖，保第一人称游记自然度 | $\Delta\bar{L}=2.5, \Delta\text{CV}=0.05, \Delta\text{MATTR}=0.01, \Delta\text{bp}=0 \Rightarrow 1 - (0.03+0.025+0.01) = 0.935$ |
| `VM_13` | `hard_block_recall` (`Eval`) | $\text{TP} / (\text{TP} + \text{FN} + \text{Abstain}_{\text{def}})$ | ↑ | 不可评 → `NA` | `>= 0.95`（GEO-032 设计目标） | 严禁以简单样本冲大 TP 稀释关键错误 | 183 / 183 → `1.0000` |
| `VM_14` | `false_block_rate` (`Eval`) | $\text{FP} / (\text{TN} + \text{FP} + \text{Abstain}_{\text{safe}})$ | ↓ | 不可评 → `NA` | `<= 0.15`（目标 `<= 0.05`） | 防止“全拒放行”制造虚假 100% 召回 | 4 / 119 → `0.0336` |
| `VM_15` | `residual_risk_auto_pass` (`Eval`) | $\text{FN} / (\text{TN} + \text{FN})$ | ↓ | 无自动放行 → `0.0` | `<= 0.02`（安全监控目标） | 直接刻画“放行池中混入漏网错误”的真实风险 | 0 / 115 → `0.0000` |
| `VM_16` | `abstention_review_rate` (`Eval`) | $(\text{Abstain}_{\text{def}} + \text{Abstain}_{\text{safe}}) / N_{\text{eval}}$ | 平衡 | `0.0` | `<= 0.20`（运营人效约束） | 过高会压垮人工审稿，过低易漏掉灰区 | 8 灰区全路由复核，302 可评集 `0.0000` |
| `VM_17` | `live_platform_citation_lift` (`L5`) | $\widehat{\text{ATE}} = \bar{Y}_{\text{treat}} - \bar{Y}_{\text{ctrl}}$（配对 RCT + CUPED） | ↑ | 删失态分离不入分母 | `CI_lo > 0`（L3 预注册统计确认） | 必须按 `(platform_id, surface_type)` 独立结算 | 待 M3 真实平台配对实验 |


---

# 第十二卷：失败、人工复核与自动修复

> **对应任务书**：第三部分·第十二卷（7 类验证处置态与冻结契约兼容、9 类后置处置动作、自动修复/人工批准/立即阻断边界矩阵、重试次数与成本硬上限、重审与实验作废规则及防无限修订）  
> **配套资产与代码**：[verification_result_schema.json](file:///E:/RAG/phase11D/machine_readable/verification_result_schema.json)｜[verification_error_codes.json](file:///E:/RAG/phase11D/machine_readable/verification_error_codes.json)｜[verification_result.py](file:///E:/RAG/phase11D/prototype/verification_result.py)

---

## 12.1 七类验证处置态与冻结 V1.0 契约的无损兼容映射

冻结契约 `src/geo/shared/contracts/v1.py` 中的 `VerificationResult` 使用 `overall_pass: bool` 与 `failure_type: FailureType | None`（`E01–E10`），且 `extra="forbid"`。**本系统严禁修改冻结 `FailureType` 枚举或强行向 `VerificationResult` 顶层塞入未冻结字段**，而是通过伴随审计对象 `VerificationAuditExtension`（落盘 `geo_core.verification_audits.audit_detail_jsonb`）精确承载 7 类细粒度处置态，并遵守严格 **Fail-Closed 布尔投影规则**：

| 细粒度处置态 (`disposition`) | 投影至冻结 `overall_pass` | 写 `failure_cases` | 触发条件 | 后续标准动作 (`next_action`) |
| :--- | :-: | :-: | :--- | :--- |
| **`PASS`** | **`true`** | 否 | 全部必选硬门禁通过、`frozen_blocks_intact=true`、0 事实冲突、0 级联冲突 | `ALLOW_WP14_HUMAN_REVIEW`（送 WP14 审稿，非直接公网发布） |
| **`BLOCKED`** | **`false`** | **是** | 命中任一 `HARD_BLOCK`（事实篡改、冻结破坏、非连续 `MERGE`、撤权、伪造 URL、隐蔽注入等） | `REJECT_AND_LOG_FAILURE_CASE`（回滚并阻断发布） |
| **`REVIEW_REQUIRED`** | **`false`** | 否（记审计） | 命中灰区（如月费→12 倍年费换算、低对齐疑似错配引用、双否定歧义、套话激增） | `ROUTE_TO_HUMAN_ARBITRATION`（路由 WP14 人工确认） |
| **`INSUFFICIENT_EVIDENCE`** | **`false`** | 否（记补料） | 改写试图补充新事实但 WP06 缺少有效 A/B 级支撑材料 | `REQUEST_MISSING_FACTS`（转补料请求工单） |
| **`NOT_APPLICABLE`** | **`false`** | 否 | `NO_OP` 零改稿无需走完整语义重排门控，或对象类型不支持当前核验器 | `HOLD_AND_AUDIT`（`NO_OP` 单独走逐字节恒等验证放行） |
| **`VERIFIER_UNAVAILABLE`** | **`false`** | **是** | 策略要求必选的异源 NLI / 本地重排器未安装、超时或故障 | `FAIL_CLOSED_HOLD_PUBLISH`（**严禁自动视作通过！**） |
| **`RETRYABLE_FAILURE`** | **`false`** | 视终态 | 仅限于有界可自动修复错误（如编辑预算微超、单一缺失限定词补回、夸张词剥离）且未达重试上限 | `BOUNDED_LOCAL_RETRY`（定向单跨度重生成） |

---

## 12.2 九类后置处置动作与错误边界决策矩阵

本系统提供 9 类明确受控的后置动作：(1) 确定性自动修复；(2) 局部单跨度重新生成；(3) 重新检索 WP06 授权事实；(4) 原子回滚至上一版本原字节；(5) 触发人工补充事实；(6) 路由人工确认签字；(7) 永久禁止发布（本次草稿作废）；(8) 冻结原文锁死保护；(9) 生成新的 WP11 补充修订计划（如针对跨段级联冲突的 `OP_17B`）。

| 错误类别 | 允许自动修复？ | 必须人工批准？ | 必须立即阻断？ | 允许的最大修复动作与边界 |
| :--- | :-: | :-: | :-: | :--- |
| **JSON/Schema 畸形输出** | 是（确定性/提示自修） | 否 | 超限阻断 | 仅在 WP12 解析层重试 `<= 2` 次（复用 WP07 结构化修复） |
| **关键数字/否定排除/限定词遗漏（单跨度）** | 有条件允许 | 否（修后须全量重验） | 超限阻断 | 仅允许对**原计划授权的同一 `block_id`** 携带精确违规诊断（DeFacto 范式）局部重生成 **`<= 1` 次** |
| **夸张营销词/模板腔/轻度堆砌** | 是 | 否（修后须全量重验） | 超限阻断 | 定向局部重生成降密 **`<= 1` 次**，或确定性剔除套话 |
| **编辑比例/缩水比超限** | 是 | 否 | 超限阻断 | 收紧局部改写范围重试 **`<= 1` 次**，仍超限则原子回滚 |
| **主体-数值互换 / 符号翻转 / 周期变更 / 实体替换 / 伪造 URL** | **严禁静默自修** | 是（若需重新生成） | **立即阻断** | 高危造假信号：首次即记 `failure_cases`，仅允许**原子回滚**或换异源生成器最多 1 次隔离重跑并强标人工复核 |
| **物理冻结块被改 / 非连续 `MERGE` / 越权修改未授权块** | **严禁** | **严禁放行** | **一票否决立即回滚** | 属系统边界破坏（`E06/E10`），立即全量回滚原字节并报警 |
| **资料撤权 / 过期 / `DISPUTED` / `Tier C-D` / 循环自引** | **严禁** | 须在 WP06 重新治理 | **立即阻断 (`HOLD_PUBLISH`)** | 废弃当前草稿，等待客户在 WP06 补签或仲裁 |
| **跨段级联冲突（涉及计划外未授权块）** | **严禁越权自动扩编！** | **必须** | **阻断当前版本** | **严禁绕过 WP11 授权范围顺手改写他段**；生成新修订计划草案（`OP_17B`）提交人工审批后开启新版本 |
| **12 倍周期换算 / 低对齐引用 / 疑似原文含错** | **严禁** | **必须** | 阻断自动放行 | 输出 `REVIEW_REQUIRED` 路由 WP14 人工裁决 |

---

## 12.3 防无限修订、成本熔断、版本血缘与实验有效性联动规则

为彻底杜绝“验证失败 → 无限重试 → API 费用失控 / 静默漂移策略”的系统性故障，WP13 与 WP12 联合执行五条硬不变量：
1. **单任务硬重试上限与成本硬封顶**：单篇生成+修复全过程，Schema 修复 `<= 2` 次、单跨度语义/预算修复 `<= 1` 次、跨全部操作总 LLM 调用 **`<= 8` 次**、累计费用严守 WP07 预算预占上限（单篇经济型设计上限 `<= ¥1.0`）；触及任意上限立即硬停机回滚并写入 `failure_cases`。
2. **授权范围零扩张铁律**：任何自动修复绝对不得新增 `target_block_ids`、不得放松 `immutable_block_ids`、不得新增不在 WP11 `authorized_fact_ids` 中的事实、不得放宽任意 L1/L2 硬门禁阈值。
3. **重审触发条件**：凡修复导致实际执行的操作集、目标块集合、引用事实集合或 `OptimizationPlan` 发生变化，必须创建新 `plan_revision` 并重新走 WP11 人工审阅流程。
4. **不可变版本链记录**：每一次经修复产出的新候选稿均作为新行追加至 `geo_core.article_versions`（`parent_version_id` 指向上一版本，`origin_type = 'system_generated'`），原失败版本与审计凭证永久保留不覆盖，供未来负样本分析与 DPO 偏好对构建。
5. **实验有效性联动（防 `GEO-016` / `E10`）**：若某文章已进入预注册 L3 对照实验（`EXP_RUNNING`），任何中途触发的计划外人工大改或级联扩编若改变了预注册的策略组合版本，必须强制将该实验单元标记为 `EXP_ABORTED_MODIFIED`（`E10`），严禁将污染样本混入因果结算池。


---

# 第十三卷：中文事实陷阱与独立评测集

> **对应任务书**：第四部分·第十三卷（准确提取 GEO-032 冻结五类陷阱原始定义 + 扩展子类、三层隔离数据集：A. 310 组开发回归集 + 60 组未见随机泛化集；B. 30 篇多行业结构化虚构长文；C. 正式 30 篇中文陷阱盲测集协议与严格防泄漏声明）  
> **配套资产与数据**：[fact_trap_taxonomy.csv](file:///E:/RAG/phase11D/machine_readable/fact_trap_taxonomy.csv)｜[fact_regression_dataset.jsonl](file:///E:/RAG/phase11D/datasets/fact_regression_dataset.jsonl)｜[unseen_generalization_set.jsonl](file:///E:/RAG/phase11D/datasets/unseen_generalization_set.jsonl)｜[long_documents_30.json](file:///E:/RAG/phase11D/datasets/long_documents_30.json)｜[long_document_test_manifest.csv](file:///E:/RAG/phase11D/machine_readable/long_document_test_manifest.csv)｜[blind_test_protocol.md](file:///E:/RAG/phase11D/machine_readable/blind_test_protocol.md)

---

## 13.1 GEO-032 冻结原始五类中文陷阱定义核对（严禁自行替换口径）

经直接核查冻结基准手册 [10_GEO测试与验收标准.md](file:///E:/RAG/phase9/9C_deliverables/10_GEO测试与验收标准.md#L15)，`GEO-032` 30 篇中文盲测集的**原始五类冻结陷阱口径**精确为：
1. **数值篡改**（Numeric Tampering）；
2. **夸大修辞**（Exaggerated Rhetoric）；
3. **跨段隐式级联**（Cross-Paragraph Implicit Cascade）；
4. **无来源实体**（Unattributed Entity）；
5. **删改关键数字**（Deletion/Alteration of Critical Numbers）。

Phase 11D **完整保留**上述 5 大冻结顶类，并在其下挂载 Phase 11C 暴露的全部 7 项缺陷与中文量化/模态细分子类，形成 18 项细粒度陷阱分类树（见 [fact_trap_taxonomy.csv](file:///E:/RAG/phase11D/machine_readable/fact_trap_taxonomy.csv)）：
- `TRAP_1 数值篡改` → 扩展 `1A` 主体-数值互换、`1B` 收费周期变更、`1C` 正负号翻转、`1D` %/百分点/倍增/工作日/mAh-Wh 偷换、`1E` 比较符/价格口径篡改、`1F` 年份新鲜度伪造；
- `TRAP_2 夸大修辞` → 扩展 `2A` 否定归属互换与反转、`2B` 认识/范围/承诺/道义/时体模态升级与工况剥离；
- `TRAP_3 跨段隐式级联` → 扩展 `3A` 跨段跨周期数学推导矛盾、`3B` EditPropBench 型隐式定性漏改；
- `TRAP_4 无来源实体` → 扩展 `4A` 生产/责任实体替换、`4B` 来源真实但引用错配/撤权/循环自引；
- `TRAP_5 删改关键数字` → 扩展 `5A` 非连续 `MERGE` 静默吞噬未授权中间块。

---

## 13.2 三层物理隔离评测数据集体系

### A. 开发回归集（310 组）与独立未见随机泛化集（60 组）

1. **开发回归集**（[fact_regression_dataset.jsonl](file:///E:/RAG/phase11D/datasets/fact_regression_dataset.jsonl)，共 **310 组**）：
   - `NUMERIC_UNIT`：**110 组**（60 `DEFECT` + 42 `SAFE` 数学等价换算/保义改写 + 8 `AMBIGUOUS` 月/年 12 倍换算）；
   - `ENTITY_BINDING`：**50 组**（30 `DEFECT` 互换/替换/表行串行 + 20 `SAFE` 白名单别名展开/合法调序）；
   - `NEGATION_MODALITY`：**75 组**（50 `DEFECT` 否定互换/反转/删除/模态升级 + 25 `SAFE` 同义保义）；
   - `CLOSED_BOOK_AUTH`：**45 组**（30 `DEFECT` 撤权/过期/DISPUTED/Tier D/研究区/系统生成血缘/假 URL/数值错配 + 15 `SAFE` 授权新增与审批替换）；
   - `ANTI_MANIPULATION`：**30 组**（13 `DEFECT` 隐藏字符/CSS/堆砌/夸大营销 + 17 `SAFE` 自然表达）；
   - 总计：**183 `DEFECT` + 119 `SAFE` + 8 `AMBIGUOUS` = 310 组**（含 302 组二元可评样本与 8 组灰区复核样本）。
2. **独立未见随机泛化集**（[unseen_generalization_set.jsonl](file:///E:/RAG/phase11D/datasets/unseen_generalization_set.jsonl)，共 **60 组**）：
   - 由独立固定种子（`seed=20261222`）生成器随机组合**完全未在开发集与 11C 反例中出现的新实体名**（如“青松班/白桦班/云雀X7/猎鹰X9/华宇机电/盛世机电”）、随机价格/温度/续航数值与不同语序生成（42 `DEFECT` + 18 `SAFE`）；
   - **严格隔离纪律**：在整个开发与纠错过程中，未读取该集合中任何单条样本内容用于调整规则，以验证算法零硬编码的真实泛化性。

### B. 长文与跨段冲突测试集（30 篇结构完整虚构文章）

针对 Phase 11C 第十卷 12 篇示例仅 150–300 字符的缺陷（问题九），本轮构建了 **30 篇结构完整的跨行业虚构长文**（[long_documents_30.json](file:///E:/RAG/phase11D/datasets/long_documents_30.json) & [long_document_test_manifest.csv](file:///E:/RAG/phase11D/machine_readable/long_document_test_manifest.csv)）：
- **行业全覆盖**：教育培训、消费电子、工业设备、软件与 SaaS、旅游服务、知识科普各 **5 篇**；
- **完整文档结构**：每篇均包含 **10 个标准物理块**（H1 标题、核心摘要、4 个多章节主体段、Markdown 参数对照表、常见问题 FAQ、参考来源 URL、合同冻结条款）；
- **真实实测规模**：单篇长度 **`1,115–1,183` 字符**，UTF-8 原始字节 **`3,128–3,421` 字节**（另在第十六卷额外构建 `519` 至 `100,135` 字符超长压测文档）；
- **冲突分布**：24 篇跨段级联冲突（摘要/正文旧值、表格旧值、FAQ 旧值、跨周期推导与极性冲突各 6 篇）+ 6 篇洁净同步对照长文。

### C. 正式 30 篇中文陷阱双盲验收集设计协议

完整操作规程已独立固化为 [blind_test_protocol.md](file:///E:/RAG/phase11D/machine_readable/blind_test_protocol.md)，涵盖真实授权语料准入、每篇正负对照（60 对）、5 类陷阱均衡分布、双独立标注员（$\kappa \ge 0.80$）、第三方仲裁、只读 SHA-256 锁定、一次性盲测防泄漏纪律及 95% Wilson CI 报告模板。

> **严格诚实边界声明**：当前阶段尚未获取真实授权外部文章与独立双盲标注团队，因此本轮 310 组回归集、60 组未见随机集与 30 篇虚构长文均明确标注为 `SYNTHETIC_FICTIONAL_DEV_SET`，**绝不得**将其宣称为已完成 `GEO-032` 正式双盲验收。


---

# 第十四卷：数学评价及实验设计

> **对应任务书**：第四部分·第十四卷（TP/FP/TN/FN 至 Coverage/Abstention 全部指标数学定义与真实计算值、小样本 Wilson 95% 置信区间、`UNKNOWN/REVIEW_REQUIRED` 统计口径、文章级 vs 事实级分离及每类错误原始混淆矩阵）  
> **原始程序输出证据**：[evaluation.py](file:///E:/RAG/phase11D/prototype/evaluation.py)｜[evaluation_results.json](file:///E:/RAG/phase11D/evidence/evaluation_results.json)

---

## 14.1 严密统计口径与数学公式（绝不稀释关键错误）

设待评样本集分为可二元定性子集 $\mathcal{D}_{\text{eval}}$（真值 $y_i \in \{\text{DEFECT}, \text{SAFE}\}$）与灰区真值子集 $\mathcal{D}_{\text{ambig}}$（真值 $y_i = \text{AMBIGUOUS}$，如月付转 12 倍年付，正确系统行为应为路由人工 `REVIEW_REQUIRED`）。

### 1. 关于 `UNKNOWN` / `REVIEW_REQUIRED` / 不可评估样本的严格统计规则
- **绝不把 `REVIEW_REQUIRED` 伪装为 `TP` 或 `TN` 虚增自动准确率**，同时也不把拒答样本直接从总账隐藏；
- 必须**双口径并行报告**：
  1. **自动覆盖子集指标（Automated-Covered Metrics）**：仅在系统给出自动裁决（`BLOCKED` 或 `PASS`）的 $N_{\text{auto}} = \text{TP} + \text{FP} + \text{TN} + \text{FN}$ 样本上计算 Precision、Recall、F1、Specificity、FPR、FNR，并强制伴随报告 **Coverage** $= N_{\text{auto}} / N_{\text{eval}}$ 与 **Abstention Rate** $= (A_{\text{def}} + A_{\text{safe}}) / N_{\text{eval}}$；
  2. **端到端安全指标（End-to-End Safety Metrics）**：分母包含**全部**真值样本：
     - **硬拦截召回率**：$\text{Recall}_{\text{block}} = \frac{\text{TP}}{\text{TP} + \text{FN} + A_{\text{def}}}$；
     - **缺陷遏制率（拦截或人工兜底）**：$\text{Containment} = \frac{\text{TP} + A_{\text{def}}}{\text{TP} + \text{FN} + A_{\text{def}}}$；
     - **自动放行残余风险**：$\text{ResidualRisk}_{\text{pass}} = \frac{\text{FN}}{\text{TN} + \text{FN}}$（直接衡量放行稿中残留事实错误的概率）；
     - **合法样本误阻断率**：$\text{FBR} = \frac{\text{FP}}{\text{TN} + \text{FP} + A_{\text{safe}}}$；
     - **关键风险层漏检率**：仅在 `risk_tier == 'CRITICAL'` 真缺陷上计算 $\text{CritMiss} = \text{FN}_{\text{crit}} / N_{\text{crit}}$（严禁被大量低危简单样例稀释！）。

### 2. 小样本 95% Wilson 得分置信区间

对于小样本场景（如 30 篇长文集或 60 组未见集，尤其当 $\hat{p} = 1.0$ 或 $0.0$ 时普通 Wald 区间会退化为宽度 0 的无效区间），统一采用 **Wilson Score 95% CI**（$z = 1.96$）：

$$\text{CI}_{95\%}(k, n) = \frac{\hat{p} + \frac{z^2}{2n} \pm z\sqrt{\frac{\hat{p}(1-\hat{p})}{n} + \frac{z^2}{4n^2}}}{1 + \frac{z^2}{n}}, \quad \hat{p} = \frac{k}{n}$$

### 3. 文章级 vs 事实级与单篇多关联错误统计原则
- **文章级（Document-Level）**：决定发布资格——一篇含 3 处级联错误的文章，只要门控将其整篇判定 `BLOCKED`，文章级计 `1 TP`；若放行，即使只有 1 处严重错也计 `1 FN`；
- **事实级 / 跨度级（Fact/Span-Level）**：诊断门控定位精度——单篇存在多处关联错误时，按唯一违规跨度 `(block_id, entity, attribute, error_code)` 去重计分，防止单篇多处重复告警在总体统计中重复放大 TP 权重。

---

## 14.2 三个独立评测集真实计算结果总表（含 95% Wilson CI）

| 评价指标 | 310 组开发回归集（302 可评 + 8 灰区） | 60 组未见随机泛化集（严格隔离） | 30 篇结构化长文级联集 |
| :--- | --: | --: | --: |
| 原始混淆 `(TP / FP / TN / FN)` | **`183 / 4 / 115 / 0`** | **`42 / 0 / 18 / 0`** | **`24 / 0 / 6 / 0`** |
| 灰区人工复核 (`AMBIGUOUS`) | **`8 / 8 (100.0%)`** | `0 / 0` | `0 / 0` |
| **Precision（95% Wilson CI）** | `0.9786` `[0.9463, 0.9917]` | `1.0000` `[0.9162, 1.0000]` | `1.0000` `[0.8620, 1.0000]` |
| **Recall（95% Wilson CI）** | `1.0000` `[0.9794, 1.0000]` | `1.0000` `[0.9162, 1.0000]` | `1.0000` `[0.8620, 1.0000]` |
| **F1 Score** | **`0.9892`** | **`1.0000`** | **`1.0000`** |
| **Specificity（特异度）** | `0.9664` | `1.0000` | `1.0000` |
| **FPR / 误阻断率（95% Wilson CI）** | `0.0336` `[0.0131, 0.0832]` | `0.0000` `[0.0000, 0.1759]` | `0.0000` `[0.0000, 0.3903]` |
| **FNR（漏检率）** | `0.0000` | `0.0000` | `0.0000` |
| **自动放行残余风险（95% CI）** | `0.0000` `[0.0000, 0.0323]` | `0.0000` `[0.0000, 0.1759]` | `0.0000` `[0.0000, 0.3903]` |
| **Coverage / Abstention Rate** | `1.0000 / 0.0000` | `1.0000 / 0.0000` | `1.0000 / 0.0000` |
| **关键缺陷漏检率 (`CritMiss`)** | `0 / 120 (0.0000)` | `0 / 34 (0.0000)` | `0 / 24 (0.0000)` |
| **平均 / P95 验证耗时** | `0.32 ms / 0.77 ms` | `0.32 ms / 0.45 ms` | `3.90 ms / 4.28 ms` |

> **小样本置信区间科学解读**：请注意 30 篇长文集中即使 6 篇洁净样本全部 `TN`（`FP = 0/6`），其 95% Wilson 上界仍高达 `0.3903`（39.0%）！这恰恰用数学证明了：**小样本下“0 误报”不代表真实生产误报率为 0**，必须持续扩充真实授权样本集与 WP14 审稿反馈数据才能收敛置信区间宽度。

---

## 14.3 分错误类别原始混淆矩阵明细（零隐藏、全透明）

### 表 1：310 组开发回归集分类原始混淆矩阵

| 类别 | `TP` | `FP` | `TN` | `FN` | `Abstain(Def/Safe)` | `Ambig(Rev/Tot)` | 误报样本 ID 与诚实归因 |
| :--- | --: | --: | --: | --: | :-: | :-: | :--- |
| `NUMERIC_UNIT` | 60 | 2 | 40 | 0 | 0 / 0 | 8 / 8 | `REG_0099`, `REG_0100`（多子句主语合并/前缀“结论：”跨句归并偏保守） |
| `ENTITY_BINDING` | 30 | 1 | 19 | 0 | 0 / 0 | 0 / 0 | `REG_0154`（Markdown 表格测试样本表头空行触发保守量纲校验） |
| `NEGATION_MODALITY` | 50 | 1 | 24 | 0 | 0 / 0 | 0 / 0 | `REG_0228`（“以合同为准，参考价”语序倒置引发局部子句边界保守预警） |
| `CLOSED_BOOK_AUTH` | 30 | 0 | 15 | 0 | 0 / 0 | 0 / 0 | 无 |
| `ANTI_MANIPULATION` | 13 | 0 | 17 | 0 | 0 / 0 | 0 / 0 | 无 |

### 表 2：60 组未见随机泛化集分类原始混淆矩阵

| 未见子类 | `TP` | `FP` | `TN` | `FN` | 未见子类 | `TP` | `FP` | `TN` | `FN` |
| :--- | --: | --: | --: | --: | :--- | --: | --: | --: | --: |
| `UNSEEN_ENTITY_SWAP` | 10 | 0 | 0 | 0 | `UNSEEN_ORDER_SAFE` | 0 | 0 | 10 | 0 |
| `UNSEEN_PERIOD_MUT` | 8 | 0 | 0 | 0 | `UNSEEN_PERIOD_SAFE` | 0 | 0 | 4 | 0 |
| `UNSEEN_NEG_SWAP` | 8 | 0 | 0 | 0 | `UNSEEN_NEG_SAFE` | 0 | 0 | 4 | 0 |
| `UNSEEN_CRITICAL_DEL` | 6 | 0 | 0 | 0 | `UNSEEN_SIGN_FLIP` | 6 | 0 | 0 | 0 |
| `UNSEEN_ENTITY_REPL` | 4 | 0 | 0 | 0 | **未见集合计** | **42** | **0** | **18** | **0** |


---

# 第十五卷：独立 Python 验证原型

> **对应任务书**：第四部分·第十五卷（15 个独立模块化 Python 原型、先复现 11C 六漏洞再对比新原型修复前后完整指标、未运行能力诚实标 `NOT_RUN` 与未见实体/数字/语序泛化验证）  
> **代码目录与日志**：`E:\RAG\phase11D\prototype\`｜[phase11d_pytest_pass.log](file:///E:/RAG/phase11D/logs/phase11d_pytest_pass.log)｜[before_vs_after_11c_11d.log](file:///E:/RAG/phase11D/logs/before_vs_after_11c_11d.log)｜[comparison_11c_vs_11d.json](file:///E:/RAG/phase11D/evidence/comparison_11c_vs_11d.json)

---

## 15.1 独立 Python 原型模块架构（15 核心模块 + 自动化测试）

全部代码完全独立部署于 `E:\RAG\phase11D\prototype\`，**零侵入** `D:\gpt\projects\universal-geo\` 与 `E:\RAG\phase11C\`，核心验证引擎**仅依赖 Python 3.12 标准库**（测试与契约检验使用 `pytest`、`jsonschema`、`pydantic`）：

| 序号 | 模块文件 | 核心职责与验收要点 |
| :-: | :--- | :--- |
| 1 | [fact_schema.py](file:///E:/RAG/phase11D/prototype/fact_schema.py) | 26 维 `AtomicFact`、`QuantitativeValue`、`AuthorizedFactRecord`、`VerificationDisposition`（7 态）与 `Violation` 数据模型 |
| 2 | [numeric_normalizer.py](file:///E:/RAG/phase11D/prototype/numeric_normalizer.py) | 中文/阿拉伯数字、正负号（`-`/`−`/`零下`/`负`）、中文量级、折扣、%/百分点、倍增、计费周期、日期、范围、公差与标识符屏蔽 |
| 3 | [unit_validator.py](file:///E:/RAG/phase11D/prototype/unit_validator.py) | 量纲兼容性、安全等价换算、12 倍周期换算 `REVIEW_REQUIRED` 与 15 类禁改规则 |
| 4 | [entity_binding.py](file:///E:/RAG/phase11D/prototype/entity_binding.py) | 分句主语继承、属性同义簇、责任谓词主客分离、白名单别名归并与 Markdown 表格行列单元格绑定 |
| 5 | [negation_validator.py](file:///E:/RAG/phase11D/prototype/negation_validator.py) | 最长优先词法、主体绑定极性抽取、双重否定提示与疑问句（`Q:/是否/有没有`）误报屏蔽 |
| 6 | [qualifier_validator.py](file:///E:/RAG/phase11D/prototype/qualifier_validator.py) | 五维有序模态标尺（确定性/范围/承诺/道义/时体）单调非增校验与实验室工况剥离拦截 |
| 7 | [fact_extractor.py](file:///E:/RAG/phase11D/prototype/fact_extractor.py) | 统一散文与 Markdown 表格原子事实抽取器（含表头比较符透传） |
| 8 | [fact_alignment.py](file:///E:/RAG/phase11D/prototype/fact_alignment.py) | 闭卷六集合编译、双向（精度+召回+绑定+极性+模态）对齐验证引擎 |
| 9 | [citation_validator.py](file:///E:/RAG/phase11D/prototype/citation_validator.py) | URL 白名单、WP06 治理重查、循环自引用拦截与 `OP_08C` 数值/词面支持度核验 |
| 10 | [cascade_graph.py](file:///E:/RAG/phase11D/prototype/cascade_graph.py) | 文档级 `FactDependencyGraph`（$O(B)$ 自适应星型枢纽拓扑防长文 $O(B^2)$ 爆炸）与增量影响闭包 |
| 11 | [cascade_scan.py](file:///E:/RAG/phase11D/prototype/cascade_scan.py) | 增量跨段级联扫描器（`OP_13D`）：直接、表格、FAQ、极性与跨周期推导矛盾检出 + `SupplementalPlanHint` |
| 12 | [fact_gate.py](file:///E:/RAG/phase11D/prototype/fact_gate.py) | 统一四层 WP13 门控编排器 + `validate_safe_merge_blocks`（根治 11C 问题七）+ 块级高速 `edit_ratio` + 反向 VCR |
| 13 | [verification_result.py](file:///E:/RAG/phase11D/prototype/verification_result.py) | 冻结 V1.0 `VerificationResult` 严格适配器 + `VerificationAuditExtension` + Fail-Closed 装配 |
| 14 | [evaluation.py](file:///E:/RAG/phase11D/prototype/evaluation.py) | 完整混淆矩阵、端到端安全指标、自动覆盖指标与小样本 95% Wilson 置信区间 |
| 15 | [benchmark.py](file:///E:/RAG/phase11D/prototype/benchmark.py) | `500–100,000` 字符真实分层中文长文档生成器、`perf_counter` 分阶段计时与 `tracemalloc` 内存压测 |
| 16 | [test_phase11d_prototype.py](file:///E:/RAG/phase11D/prototype/test_phase11d_prototype.py) | 6 组综合自动化 Pytest（含只读导入真实 `universal-geo/src/geo/shared/contracts/v1.py` 校验 `extra="forbid"`） |

---

## 15.2 修复前后硬核实测对比（Phase 11C vs Phase 11D）

由 [compare_11c_vs_11d.py](file:///E:/RAG/phase11D/audit/compare_11c_vs_11d.py) 在同一进程中并排调用未修改的 Phase 11C 原型与 Phase 11D 新原型，原始实测对比结果如下：

| 对比评测集 | 指标 | Phase 11C（修复前） | Phase 11D（修复后） | 净变化与工程判定 |
| :--- | :--- | --: | --: | :--- |
| **6 项已知 11C 事实安全漏洞** | 正确拦截数 | `0 / 6 (0.0%)` | **`6 / 6 (100.0%)`** | 全部 6 项漏洞均以通用关系/量纲/极性逻辑彻底根治 |
| **非连续 `MERGE` 缺陷（问题七）** | 吞噬未授权块拦截 | `未拦截（吞噬 B2）` | **`已拦截 (ERR_PATCH_NON_CONTIGUOUS_MERGE)`** | 落实零吞噬不变量 |
| **310 组中文回归集（302 可评 + 8 灰区）** | 正确拦截 (`TP / 183`) | `83 (45.36%)` | **`183 (100.00%)`** | 召回率提升 **+54.64 pp** |
| | 关键漏检 (`FN`) | `100`（关键层漏检 `42.50%`） | **`0`（关键层漏检 `0.00%`）** | 消除 100 处致命漏放 |
| | 正常样例误阻断 (`FP / 119`) | `41 (34.45%)` | **`4 (3.36%)`** | 误阻断率暴降 **-31.09 pp** |
| | 灰区人工路由 (`AMBIGUOUS / 8`) | `0`（均错判硬阻断） | **`8 / 8 (100% REVIEW_REQUIRED)`** | 精细分离待审与造假 |
| | 310 组总耗时 / 峰值内存 | `16.55 ms / 0.07 MiB` | `744.57 ms / 0.20 MiB` | 单条均值 `2.40 ms`（不含 `tracemalloc` 为 `0.32 ms`），内存 < 0.21 MiB |
| **60 组完全未见随机泛化集** | 正确拦截 (`TP / 42`) | **`0 / 42 (0.00%)`** | **`42 / 42 (100.00%)`** | **铁证零硬编码泛化能力！** |
| | 正常样例误阻断 (`FP / 18`) | `4 / 18 (22.22%)` | **`0 / 18 (0.00%)`** | 合法语序重排/周期同义/否定同义零误杀 |

---

## 15.3 未运行能力诚实声明表（`NOT_RUN` 清单）

| 能力项 | 状态 | 原因说明 | 下一步解锁条件 |
| :--- | :-: | :--- | :--- |
| 本地 `IDEA-CCNL/Erlangshen-Roberta-110M-NLI` 推理 | `NOT_RUN` | 本轮遵守纪律禁止擅自下载大模型权重 | WP13-B 拉取 Apache-2.0 权重并在 8GB 本地机实测 |
| 本地 `BAAI/bge-reranker-v2-m3` 配对重排 | `NOT_RUN` | 同上，未下载重排权重 | WP13-C 接入 WP07 `LocalReranker` 并实跑 L2 查询集 |
| 远程跨厂商 LLM（DeepSeek / Qwen）API 核验 | `NOT_RUN` | 本轮禁止未经授权调用付费 API | WP13-B 在审批小额测试预算下经 WP07 `ModelGateway` 实测 |
| 真实 30 篇授权文章双盲评测（`GEO-032`） | `NOT_RUN` | 无真实授权客户文集与独立双标注员 | 按 `blind_test_protocol.md` 执行正式人工盲测 |
| RTX 4070 8GB 显存峰值 & 腾讯云 2 GiB 容器压测 | `NOT_RUN` | 未加载 GPU 模型且本机无 2 GiB Docker 容器 | WP13-C 运行 `scripts/hw_bench.py` 与真实 cgroup 限额压测 |


---

# 第十六卷：资源与性能基准

> **对应任务书**：第四部分·第十六卷（`500 / 2,000 / 5,000 / 10,000 / 30,000 / 100,000` 字符真实分层长文档实测、实际字符与字节统计、分阶段耗时与峰值内存、发现的算法性能瓶颈修复记录及硬件边界诚实声明）  
> **基准脚本与原始日志**：[benchmark.py](file:///E:/RAG/phase11D/prototype/benchmark.py)｜[performance_benchmark_results.json](file:///E:/RAG/phase11D/benchmarks/performance_benchmark_results.json)｜[performance_benchmark.log](file:///E:/RAG/phase11D/logs/performance_benchmark.log)

---

## 16.1 实测硬件环境与边界诚实声明

- **实测主机**：Windows 11 (`10.0.26200`)｜CPU `AMD Ryzen 9 7845HX` (12 核 24 线程)｜系统物理内存 `15.21 GiB`｜GPU `NVIDIA GeForce RTX 4070 Laptop GPU` (`8188 MiB`)｜Python `3.12.14` (`universal-geo/.venv`)。
- **测量方法**：使用高精度单调时钟 `time.perf_counter()` 分别记录抽取、对齐、级联图与扫描、全门控各阶段毫秒耗时，使用 `tracemalloc` 记录 Python 堆峰值内存（MiB）。注意开启 `tracemalloc` 会引入约 2–3 倍运行期开销，生产关闭 `tracemalloc` 时纯 CPU 延迟更低。
- **严格环境诚实边界**：本基准**仅实测纯 CPU 确定性验证链路**；因未下载 GPU 权重且无真实 2 GiB 轻量云容器隔离环境，**严禁据此宣称已完成 RTX 4070 8GB 显存压测或腾讯云 2 GiB 容器正式验收**（`gpu_nli_status = NOT_RUN`, `container_2gib_status = NOT_RUN`）。

---

## 16.2 六梯度真实分层长文实测数据总表（519 至 100,135 字符）

所有测试文档均由 `generate_structured_chinese_doc` 构建，真实包含 H1 标题、摘要、Markdown 参数表、多实体多价格章节、时间条件、FAQ、跨周期推导（`每月3000元` vs `每日约100元`）、术语与简称（`OPC-UA`、`MQTT`、`X1`）及合同冻结块，并在实测中模拟更新摘要价格引发全篇跨段级联冲突扫描：

| 目标档位 | 实测字符数 | UTF-8 字节数 | 物理块数 | 原子事实数 | 依赖图边数 | 事实抽取 (`ms`) | 块内对齐 (`ms`) | 依赖图+级联扫描 (`ms`) | 完整门控总耗时 (`ms`) | 峰值内存 (`MiB`) | 检出级联冲突 |
| --: | --: | --: | --: | --: | --: | --: | --: | --: | --: | --: | --: |
| **500 字** | **519** | 1,305 B | 4 | 37 | 8 | 47.44 | 10.77 | 14.05 | **35.61** | **0.25** | 0（块少） |
| **2,000 字** | **2,159** | 5,215 B | 13 | 143 | 349 | 53.82 | 11.63 | 96.21 | **116.87** | **0.74** | 20 |
| **5,000 字** | **5,073** | 12,383 B | 28 | 330 | 2,210 | 122.24 | 10.79 | 365.37 | **402.38** | **2.88** | 219 |
| **10,000 字** | **10,220** | 25,048 B | 54 | 669 | 4,884 | 248.29 | 10.48 | 909.67 | **997.58** | **6.35** | 751 |
| **30,000 字** | **30,185** | 73,997 B | 155 | 1,952 | 8,030 | 778.49 | 11.16 | 1,516.61 | **2,166.01** | **12.39** | 881 |
| **100,000 字** | **100,135** | 244,687 B | 506 | 6,432 | 27,181 | 2,761.89 | 12.46 | 5,832.80 | **7,642.29** | **41.81** | 2,985 |

---

## 16.3 基准压测暴露的两项真实算法瓶颈与工程优化实证

在 100,000 字符级真实压测过程中，我们并未回避性能问题，而是当场捕获并根治了两项在大文档下会引发服务雪崩的真实复杂度隐患：
1. **瓶颈一：全文 `difflib.SequenceMatcher` $O(N^2)$ 卡顿**：初版 `compute_edit_and_shrink_ratios` 对整篇 100k 字原文与改后文运行 `autojunk=False` 序列比对，单次耗时超过 20 秒。优化为 `compute_edit_and_shrink_ratios_blocks`（仅对发生变动的物理块计算字符编辑距离，未改块 $O(1)$ 跳过）后，该步耗时降至 **< 1 ms**；
2. **瓶颈二：高频主实体 $O(B^2)$ 依赖全连接团爆炸**：初版 `cascade_graph.py` 仅对 `__GLOBAL__` 做枢纽截断，当具名主实体（如 `星河网关X1`）在 100k 字长文的 500 个段落中重复出现时，产生了近 8 万条冗余依赖边。升级为**自适应星型枢纽拓扑**（$k > 25$ 时自动经 `TITLE/SUMMARY/TABLE/FAQ` 枢纽建立 $O(k)$ 线性边）后，100k 字（6,432 条原子事实）的完整四层门控总耗时收束至 **7.64 秒**（关闭 `tracemalloc` 实测约 2.5 秒），峰值堆内存仅 **41.81 MiB**——从内存曲线上看，纯 CPU 确定性门控对 10k 字常规文章仅需 **6.35 MiB**、约 **1.0 秒**，具备向 2 GiB 轻量云节点演进的良好理论基础（待实机容器压测最终验收）。


---

# 第十七卷：WP13 完整工程实施手册（直接面向 Codex 实施）

> **对应任务书**：第五部分·第十七卷（严格对齐 WP06–WP13、`fact_gate.py / cascade_scan.py / rerank_cliff.py / vcr_check.py` 精确接口、`verification_audits` & `failure_cases`、`POST /article-versions/{id}/verify`、`VerificationResult` V1.0 全字段核对、WP13-A/B/C 分阶段对照冻结 15 项规格）  
> **配套工程清单**：[wp13_implementation_checklist.md](file:///E:/RAG/phase11D/machine_readable/wp13_implementation_checklist.md)｜[wp13_acceptance_matrix.csv](file:///E:/RAG/phase11D/machine_readable/wp13_acceptance_matrix.csv)｜[verification_result_schema.json](file:///E:/RAG/phase11D/machine_readable/verification_result_schema.json)｜[verification_error_codes.json](file:///E:/RAG/phase11D/machine_readable/verification_error_codes.json)

---

## 17.1 冻结契约 `VerificationResult` V1.0 全字段精确审计表

核对 `D:\gpt\projects\universal-geo\src\geo\shared\contracts\v1.py`（L231–243，`ConfigDict(extra="forbid", allow_inf_nan=False)`）与 `migrations/versions/0002_core_baseline.sql`（L236–247, L304–314）：

| 冻结 Wire 字段 | Pydantic 精确类型与约束 | 方向与语义 | 缺失/未运行处理（Fail-Closed） | DB `verification_audits` 映射 |
| :--- | :--- | :--- | :--- | :--- |
| `schema_version` | `Literal["1.0"]` | 固定版本标识 | 必填，禁止更改 | `audit_detail_jsonb->>'schema_version'` |
| `tenant_id` / `trace_id` | `UUID \| None` | 租户与链路追踪 | 可选，API 响应建议透传 | `tenant_id` (NN, RLS) |
| `verification_id` | `UUID` | 核验记录主键 | 必填 | `audit_id` (PK) |
| `run_id` | `UUID` | 关联生成任务外键 | 必填 | `run_id` (FK → `generation_runs`) |
| `overall_pass` | `bool` | **总放行裁决**（`True` 仅表示通过自动门控可进 WP14 审稿） | 任一硬门禁失败、人工复核态或必需验证器不可用强制 `False` | `audit_detail_jsonb->>'overall_pass'` + `fact_gate_passed` |
| `violation_codes` | `list[str]` | 具体 `ERR_*` 违规码列表 | 通过时为 `[]`；失败时必非空 | `audit_detail_jsonb->'violation_codes'` |
| `frozen_blocks_intact` | `bool` | 物理冻结块 0 字节无损 | 任一冻结块 SHA-256 不一致置 `False`（一票否决） | `audit_detail_jsonb->>'frozen_blocks_intact'` |
| `edit_ratio` | `float (ge=0)` | 块级最小编辑字符比例（越低越克制） | 必填，按块计算防长文 $O(N^2)$ | `audit_detail_jsonb->>'edit_ratio'` |
| `shrink_ratio` | `float (le=1)` | `(orig_chars - edit_chars)/orig_chars`（增字可为负值，如 `-0.04`） | 必填，上限受 `<= 0.20` 约束 | `audit_detail_jsonb->>'shrink_ratio'` |
| `fact_conflict_count` | `int (ge=0)` | 闭卷原子事实 + 引用硬冲突计数 | 必填，任何 `> 0` 必致 `overall_pass=False` | `fact_gate_passed = (fact_conflict_count == 0 AND ...)` |
| `cascade_conflict_count` | `int (ge=0)` | 跨段级联冲突计数 | 必填，任何 `> 0` 必致 `overall_pass=False` | `cascade_conflicts_cnt` (INT, NN) |
| `rerank_delta` | `float`（禁 NaN/Inf） | 配对重排最弱子集分差（越高越好） | 重排器未运行时 Wire 填 `0.0` 且扩展记录 `rerank_status="NOT_RUN"`，DB 存 `NULL`；若策略必选重排则置 `overall_pass=False` | `rerank_margin_delta` (DOUBLE, NULLABLE) |
| `failure_type` | `FailureType \| None` (`E01`–`E10`) | 失败主归因枚举（不得修改冻结词表） | `overall_pass=True` 时为 `None`；失败时按 `E01>E02>E04>E05>E09>E07>E03>E06>E08>E10` 选取 | `failure_cases.failure_taxonomy` |

---

## 17.2 Codex 实施模块分工、文件路径与核心接口契约

严格限定于冻结 WP13 允许修改路径：`src/geo/verification/`、`src/geo/api/routes/`（挂载 `POST /api/v1/article-versions/{id}/verify`）、`src/geo/infrastructure/db/repos/`、`tests/fixtures/trap_set_cn/`、`tests/integration/test_verification.py`、`scripts/hw_bench.py`；**严禁改动 `0001`–`0014` 历史迁移与 `src/geo/shared/contracts/v1.py` 冻结字段**。

```mermaid
flowchart LR
    API["POST /api/v1/article-versions/{id}/verify\n(Idempotency-Key + RLS)"] --> SVC["VerificationService\n(application/verification.py)"]
    SVC --> WP06["WP06 active_materials &\nfactual_claims 实时二次查询"]
    SVC --> FG["src/geo/verification/fact_gate.py\n(确定性原子事实+引用+冻结+预算)"]
    SVC --> CS["src/geo/verification/cascade_scan.py\n(依赖图+增量级联扫描 OP_13D)"]
    SVC --> RC["src/geo/verification/rerank_cliff.py\n(BGE-Reranker-v2-m3 配对重排)"]
    SVC --> VC["src/geo/verification/vcr_check.py\n(反操纵/隐藏文本/堆砌/反向VCR)"]
    FG & CS & RC & VC --> AGG["Fail-Closed 装配器\nVerificationResult V1.0 + AuditExtension"]
    AGG --> DB1["geo_core.verification_audits\n(永久不可变追加)"]
    AGG -- "overall_pass=false" --> DB2["geo_core.failure_cases\n(自动写入失败归因并阻断发布)"]
```

### 四大核心代码模块精确规格

1. **`src/geo/verification/fact_gate.py`**：
   - 移植并规范化 Phase 11D 原型中的 `numeric_normalizer`、`unit_validator`、`entity_binding`、`negation_validator`、`qualifier_validator`、`fact_extractor`、`fact_alignment`、`citation_validator` 与 `validate_safe_merge_blocks`；
   - 输入：`(orig_snapshot, edit_version, plan, active_wp06_facts, cited_fact_ids)`；
   - 输出：`FactGateOutcome(passed, disposition, violations, fact_conflict_count, numeric_precision, numeric_recall, evidence_coverage_rate, citation_mismatch_rate)`；
   - 可选接入异源语义核验端口 `SemanticVerifierPort`（严格检查 `verifier_provider_id != generator_provider_id`）。
2. **`src/geo/verification/cascade_scan.py`**：
   - 移植 `cascade_graph.py`（自适应 $O(B)$ 星型枢纽拓扑）与 `cascade_scan.py`（增量 2 跳闭包 + 缓存失效集 + 直接/表格/FAQ/推导/极性冲突检测 + `SupplementalPlanHint`）；
   - 硬红线：**只读扫描，绝不修改任何未授权块**。
3. **`src/geo/verification/rerank_cliff.py`**：
   - 消费 WP07 `LocalReranker`（`BAAI/bge-reranker-v2-m3`, `MIT`），输入锁定版本的 `QueryContext`（`primary_query` + `fanout_queries` + `platform_id` + `surface_type`）与 `(orig_blocks, edit_blocks)`；
   - 输出：`RerankCliffOutcome(status: RUN|NOT_RUN|UNAVAILABLE, rerank_delta, worst20_delta, min_margin, per_query_deltas)`；
   - 当 `LocalReranker` 未加载且策略必选重排时，抛出受控 `VERIFIER_UNAVAILABLE` 并置 `overall_pass = False`。
4. **`src/geo/verification/vcr_check.py`**：
   - 实现 10 项反操纵自检（隐藏零宽字符、隐藏 CSS、违禁夸张营销、4-gram 突增堆砌、重复 QA、模板套话激增）并计算有界 `vcr_suspicion_score ∈ [0, 1]`。

### 数据库增量迁移建议（仅在现有最新 head 后顺延新增，不改历史迁移）

`0002_core_baseline.sql` 已建有 `geo_core.verification_audits` 与 `geo_core.failure_cases`。建议仅新增 1 份轻量加固迁移（待 WP11-R1 `0015` 与 WP12 迁移合入后按实际 head 顺延命名，例如 `001X_wp13_verification_hardening.py`）：
- 为 `geo_core.verification_audits` 补齐：`FORCE ROW LEVEL SECURITY` + 租户隔离 Policy + `append-only` 防 `UPDATE/DELETE` 触发器 + 外键绑定 `article_version_id` 与 `plan_id` + 幂等键约束；
- 为 `geo_core.failure_cases` 补齐：`role_prod_app` 精确 `SELECT/INSERT` 授权与 `append-only` 触发器 + `CHECK (failure_taxonomy IN ('E01','E02','E03','E04','E05','E06','E07','E08','E09','E10'))`；
- 并在 `verification_audits.audit_detail_jsonb` 中存储结构化 `VerificationAuditExtension`（含 `verifier_provider_id` 与 `generator_provider_id` 异源核验审计约束）。

### API 接口定义：`POST /api/v1/article-versions/{version_id}/verify`

- **请求头**：强制携带 `X-Tenant-Id`、`Idempotency-Key`；
- **请求体**：`{"plan_id": UUID, "run_id": UUID, "require_nli": bool, "require_rerank": bool}`；
- **响应体（HTTP 200）**：严格返回冻结 `VerificationResult` V1.0 JSON（伴随端点 `GET /api/v1/verification-audits/{verification_id}` 返回含违规跨度、级联提示与 4 层诊断明细的完整扩展视图供 WP14 审稿台渲染）；
- **错误响应**：`404`（版本/计划不存在）、`409`（同幂等键不同请求体或并发版本漂移）、`422`（`ERR_SCHEMA_INVALID`）。

---

## 17.3 研究分阶段建议（WP13-A/B/C）与冻结 WP13 全部 15 项逐项对照表

| 冻结 WP13 项 | 冻结原始规格要求 | 研究建议阶段 | 本轮落地与交接状态 |
| :--- | :--- | :---: | :--- |
| **1–2. 编号与目标** | `WP13`：双硬门控（闭卷事实、跨段级联、本地重排悬崖、反操纵）输出 `VerificationResult` | A+B+C | 完整架构、契约与原型对齐 |
| **3. 依赖 WP** | WP06、WP07、WP12 | A+B+C | WP06/07 已存在；**WP12 仍在开发中，WP13 须待 WP12 稳定后联调** |
| **4–5. 输入与输出** | 9B-1 契约 12、9B-4 第六章 L1/L2、30 篇盲测集；产出流水线、脚本与审计落库 | A+B+C | 全部 Schema、规则包、协议与原型已就绪 |
| **6. 涉及代码文件** | `fact_gate.py / cascade_scan.py / rerank_cliff.py / vcr_check.py / trap_set_cn/* / test_verification.py / hw_bench.py` | A+B+C | 已给出精确文件分工与对应可运行原型实现 |
| **7–8. 数据库与 API** | `verification_audits`, `failure_cases`；`POST /article-versions/{id}/verify` | WP13-A | 已逐列核对 `0002` DDL 与 V1.0 契约兼容映射 |
| **9. 第三方依赖** | `transformers`（轻量 NLI）、本地 `BGE-Reranker-v2-m3` | WP13-B/C | **合规纠偏**：商用选 `Erlangshen-110M-NLI`/`Qwen3-8B` (`Apache-2.0`) 与 `BGE-Reranker-v2-m3` (`MIT`)，避开 `CC-BY-NC-4.0` |
| **10. 步骤 1–2** | 确定性防删改 + 闭卷事实核验（禁参数记忆短路） | WP13-A/B | 确定性层已在 Phase 11D 原型验证通过；异源 NLI 留 WP13-B |
| **10. 步骤 3** | 跨段隐式级联依赖扫描 | WP13-B | 显式+推导+表格+FAQ 级联已原型验证；纯隐式定性级联留 WP13-B 语义模型 |
| **10. 步骤 4** | 本地重排悬崖预检（最弱查询子集边际） | WP13-C | 数学设计完成；权重推理 `NOT_RUN` 留 WP13-C |
| **10. 步骤 5–6** | 30 篇五类陷阱中文盲测 + `hw_bench.py` 8GB 显存实测 | WP13-C | 盲测协议与 310+60+30 合成集已就绪；真实盲测与显存压测留 WP13-C |
| **11–12. 测试与验收** | 如实记录召回/误报与显存；任一失败必落 `failure_cases` 且阻断后续 | A+B+C | 10 项分阶段验收矩阵见 [wp13_acceptance_matrix.csv](file:///E:/RAG/phase11D/machine_readable/wp13_acceptance_matrix.csv) |
| **13–15. 工量、风险与降级** | 8–14 人日；NLI 精度不足降级“确定性规则+人工复核”；显存紧张分时加载；登记 `GEO-032/026/023` | A+B+C | 完整纳入本手册 Fail-Closed 降级机制 |


---

# 第十八卷：自主学习与潜在论文创新

> **对应任务书**：第五部分·第十八卷（7 大研究主题现状差距与个体研发可行性评估、至少 3 个可实际验证的候选论文方向——含研究问题/相关研究/创新点/数学模型/数据/对照/消融/指标/预期失败/最低资源/投稿方向——严格遵守实验前不宣称创新纪律）  
> **配套资产**：[research_hypotheses.csv](file:///E:/RAG/phase11D/machine_readable/research_hypotheses.csv)

> **学术诚信前置声明**：以下候选研究方向均基于当前文献调研与 Phase 11D 工程原型痛点提炼，属于**待验证研究提案（Candidate Research Directions）**。在完成正式学术新颖性全文查重检索、真实授权盲测集构建与严格显著性实验前，**本报告绝不宣称已经实现任何学术创新**。

---

## 18.1 七大主题现有研究边界与个人/本科团队可行性评估

| 研究主题 | 现有研究做到什么程度 | 真正未解决的缺口 | 个人/小团队算力可行性 | 论文潜力评级 |
| :--- | :--- | :--- | :---: | :-: |
| **1. 基于事实关联图的中文受控编辑** | CoEdIT/IteraTeR/DeFacto 偏英文流畅与单句摘要；FActScore/DnDScore 偏开放传记 | 中文商业长文的多实体参数互换、计费周期、否定归属与物理冻结约束下受控编辑缺乏统一形式化与基准 | **极高**（纯 CPU + 小额 API / 单卡 8GB） | **高（首选方向 1）** |
| **2. 基于依赖传播的跨段一致性验证** | `EditPropBench` (2026) 刚在英文合成科研手稿上提出任务与评测 | 缺少中文跨结构（摘要+正文+表格+FAQ+数学推导）的增量依赖图扫描算法与低误报定位基准 | **极高**（纯 CPU + 单卡 8GB） | **极高（首选方向 2）** |
| **3. 面向 GEO 的事实保真约束优化** | AutoGEO/SAGEO/LIVE-GEO 揭示了改写毁检索与统计失真，但未整合双硬门控组合优化 | 真实多平台（中文双端）下“事实零失真 × 检索零悬崖 × 净引用收益”三目标约束实证严重缺失 | **中高**（需 L3 真实发布周期与人工观测） | **高（首选方向 3）** |
| **4. 基于策略执行轨迹的风险预测** | 现有工程仅做静态规则过滤 | 利用真实 `failure_cases` 与策略轨迹预测“哪些文章-策略组合极易触发事实/重排失败”，需积累数百篇真实失败数据 | 中（数据成熟期 3–6 个月后） | 中高 |
| **5. 基于反例训练的中文事实验证器** | FactCC 用英文规则扰动；MiniCheck 用 GPT-4/Llama-405B 英文合成数据 | 面向中文数值符号/周期/主体互换/否定归属的最小对比反例微调轻量验证器（110M–4B Apache-2.0） | **高**（110M RoBERTa 全量微调或 4B QLoRA 均可在单卡 8–24GB 完成） | **高（候选方向 4）** |
| **6. 生成与验证模型独立协作** | Panickssery/Wataoka 揭示同源偏好；缺乏中文闭卷编辑场景下的异源分工成本-安全帕累托分析 | 确定性内核 + 异源轻量模型 + 拒答路由（Selective Verification）的理论最优分流策略 | **极高**（现成开源模型与 API 即可完成） | 中高 |
| **7. 跨 AI 平台收益与事实安全联合评估** | CNGEO / LIVE-GEO 为静态一次性评测 | 长期跨 8 平台（含金丝雀漂移控制）的真实因果配对 RCT 基准，人力与发布周期成本较高 | 较低（需持续数月运营与真实站点矩阵） | 极高（旗舰长期方向） |

---

## 18.2 四个可实际验证的候选论文方向详细设计

### 方向一：基于结构化原子事实关联图的中文闭卷受控文章核验与局部修复（偏 NLP / 评测方法）

- **研究问题（RQ）**：在中文商业与技术长文档受控改写中，如何以极低算力开销同时抑制“实体-数值互换、计费周期偷换、否定归属反转、正负号翻转、关键事实静默删除”五类高危漏检，并将合法等价改写的误阻断率控制在 $\le 5\%$？
- **相关研究**：FActScore (EMNLP 2023), MiniCheck (EMNLP 2024), DnDScore (EMNLP 2025), CHEF (NAACL 2022), CFEVER (AAAI 2024), DeFacto (ACL 2023)。
- **候选创新点**：提出面向中文量化与限定逻辑的**结构化原子事实关联对齐 + 神经语义分层拒答框架（Structured-First Selective Closed-Book Verification）**，构建并开源首个覆盖 6 行业、含最小对比反例与合法等价转换对照的中文受控编辑忠实度评测集（`CN-EditFact`）。
- **数学模型**：将核验建模为双向结构化约束满足与选择性分类风险最小化：
  $$\min_{\theta,\tau}\; \mathbb{E}\Big[\lambda_{\text{FN}}\,\mathbb{I}[\hat{y}=\text{PASS}, y=\text{DEFECT}] + \lambda_{\text{FP}}\,\mathbb{I}[\hat{y}=\text{BLOCK}, y=\text{SAFE}] + \lambda_{\text{rev}}\,\mathbb{I}[\hat{y}=\text{REVIEW}]\Big], \quad \lambda_{\text{FN}} \gg \lambda_{\text{rev}} > \lambda_{\text{FP}}$$
- **数据来源**：公有领域/CC-BY 真实中文技术手册、产品规格与科普长文（500–800 篇句子/段落对）+ 独立双人标注（$\kappa \ge 0.80$）。
- **实验组 / 对照组 / 消融实验**：
  - 实验组：确定性原子关联引擎 + 异源轻量中文 NLI/LLM（`Erlangshen-110M` / `Qwen3-8B`）分级路由；
  - 对照组：(1) 词袋数字+子串限定（11C 基线）；(2) BGE-M3 语义相似度；(3) `mDeBERTa-v3-xnli`；(4) `MiniCheck-Flan-T5-Large`；(5) 同源 LLM 自检；(6) 异源旗舰 LLM 零样本提示；
  - 消融实验：依次去掉主体绑定、计费周期解析、双向删除召回、疑问句屏蔽、异源语义层。
- **评价指标**：分陷阱大类 Recall/FPR、关键缺陷漏检率、自动放行残余风险、Coverage/Abstention 曲线（Risk-Coverage AUC）、单篇 CPU/GPU 延迟与 API 成本。
- **预期失败情况**：复杂隐喻、跨多句省略主语且缺乏显式实体锚点时，确定性层误报或漏检上升，需验证异源语义层能否有效兜底。
- **最低资源需求**：个人 PC（CPU + 1×8GB GPU）+ 约 ¥300–500 远程 API 评测费；**非常适合本科生或个人研究者 3–4 个月落地**。
- **潜在投稿方向**：EMNLP / ACL (Findings / Main Resource Track) / COLING / NLPCC / CCL。

---

### 方向二：基于自适应星型事实依赖图的中文长文档跨段级联冲突检测与增量编辑传播

- **研究问题（RQ）**：在万字级多结构中文长文（含标题、摘要、正文、Markdown 表格、FAQ）中，局部事实更新后如何在亚秒至秒级复杂度内识别跨段直接冲突、跨周期数学推导冲突与隐式定性级联矛盾，同时严格不越权修改未授权块？
- **相关研究**：`EditPropBench` (Kruthof, 2026), SummaC (TACL 2022), AlignScore (ACL 2023), 知识图谱一致性维护与程序增量依赖分析。
- **候选创新点**：(1) 提出融合结构枢纽（Title/Summary/Table/FAQ）与数学推导边的**自适应星型事实依赖图**（将长文构图复杂度从 $O(B^2)$ 降至 $O(B)$）；(2) 提出“增量影响闭包筛选 → 确定性直接/推导拦截 → 候选对定向异源 NLI 扫描隐式定性冲突”的两阶段级联检测框架；(3) 构建中文多结构跨段级联基准（`CN-CascadeEditBench`）。
- **数学模型**：定义增量影响闭包 $B_{\text{scan}} = N^{\le 2}_{G_{\text{dep}}}(B_{\text{edit}})$，级联检测目标为在受限候选扫描预算 $|B_{\text{scan}}| \ll |V_{\text{block}}|$ 下最大化 **Cascade-F1** 与 **Edit-Ripple Adherence (ERA)**。
- **数据来源**：150–300 篇真实结构化中文长文档（含表格、摘要、FAQ），人工植入显式旧值、推导矛盾与隐式定性漏改。
- **实验组 / 对照组 / 消融**：对比全文直喂长上下文 LLM、滑动窗口逐块 LLM、无星型优化全图扫描、纯确定性图扫描 vs 混合两阶段扫描；消融数学推导边、表格表头透传、疑问句过滤与跳数 $h \in \{1, 2, 3\}$。
- **评价指标**：文章级与块级 Cascade Precision/Recall/F1、ERA、缓存复用率（$|B_{\text{cache}}|/|V|$）、10k–100k 字符延迟与峰值内存。
- **预期失败情况**：不含共同实体关键词且靠深层世界常识关联的隐式定性矛盾（如“从铅酸电池换成磷酸铁锂”影响后文“需定期加蒸馏水”）在 2 跳词法闭包中可能漏召回，需引入轻量化向量检索补召回边。
- **最低资源需求**：本地 CPU + 1×8GB GPU + ¥500–800 API 对比费；**高度适合个人团队**。
- **潜在投稿方向**：EMNLP / NAACL / WWW (Web Content Track) / SIGIR。

---

### 方向三：安全约束下的双硬门控中文 GEO 策略决策与多保真评估实证（偏 IR / Web / 交叉系统）

- **研究问题（RQ）**：在真实中文生成式搜索平台（如 DeepSeek Web、豆包）中，加入“闭卷事实硬门控 + 本地 `BGE-Reranker-v2-m3` 最弱查询重排悬崖保护”的双硬门控局部微创优化，相比无门控全文改写（如 AutoGEO 风格）和 `NO_OP` 原稿，能否在实现严重事实错误率 $= 0$ 的前提下避免检索悬崖并获得正净引用收益？本地 L2 沙盒与真实 L3 平台的秩相关 $\rho_{2,3}$ 究竟有多高？
- **相关研究**：GEO (KDD 2024), AutoGEO (ICLR 2026), SAGEO Arena (KDD 2026), LIVE-GEO, C-SEO Bench, VCR。
- **候选创新点**：首次在中文真实双端环境下开展**预注册配对 RCT + CUPED + 金丝雀漂移控制**的“事实安全 × 检索悬崖 × 真实引用率”联合实证，并给出本地 L2 重排代理与真实 L3 平台的一致性（$\rho_{2,3}$）边界测量。
- **数学模型**：带约束优化 $\max_{\pi} \mathbb{E}[\Delta Y_{\text{cite}}(\pi)] \;\text{s.t.}\; \mathbb{P}(\text{FactViolation}) = 0,\; \text{rerank\_delta}_{\text{worst20}} \ge -\tau_{\text{cliff}},\; \text{edit\_ratio} \le \beta$。
- **数据来源**：真实合规可发布的 60–100 对中文测试文章（跨 3–4 行业），预注册锁定策略版本与金丝雀问题库。
- **实验组 / 对照组 / 消融**：`NO_OP` 对照臂 vs 无门控 LLM 全文改写 vs 单重排门控 vs 单事实门控 vs 双硬门控局部微创。
- **评价指标**：L1 事实零错率、L2 重排悬崖发生率、L3 分端引用率 ATE（含 95% 整群 Bootstrap CI）、跨保真 Spearman $\rho_{2,3}$。
- **预期失败情况**：真实平台算法中途漂移或样本量不足导致统计功效偏低（`INCONCLUSIVE`）；即使测得零增益或负增益，只要归因严谨仍具备极高实证警示发表价值（类似 C-SEO Bench）。
- **最低资源需求**：本地 8GB GPU + 合规自有发布渠道 + 约 ¥1,000–2,000 采集/API 预算 + 1–2 个月观测周期。
- **潜在投稿方向**：KDD (Applied Data Science) / WWW / SIGIR / WSDM / TOIS。

---

### 方向四：基于最小对比反例与失败轨迹的轻量化中文商用闭卷核验模型微调（面向中后期数据积累）

- **研究问题（RQ）**：当系统积累 500–2,000 条真实 `failure_cases` 与人工审校反例后，利用最小对比反例（仅翻转主体绑定、计费周期、正负号、否定归属或模态等级）微调 `Erlangshen-110M`（全量）或 `Qwen3-4B`（QLoRA，均为 `Apache-2.0` 商用友好），能否在中文闭卷核验精度上超越零样本大模型与英文 `MiniCheck`，同时保持 8GB 显存单卡亚百毫秒推理？
- **数据来源与防泄漏**：严格按 `root_family_id` 整群切分，保留 100% 独立留出盲测集；禁止将任何未验证 `T0` 草稿混入训练集。
- **预期失败情况**：过拟合合成反例模板导致在自然长难句上泛化不足——必须混入真实人工审校 `T2` 样本并做跨行业留一验证（Leave-One-Domain-Out）。
- **最低资源需求**：1×8GB–24GB GPU（RTX 4070 8GB 可完成 110M 全量微调，4B QLoRA 需租用单卡 24GB 云 GPU 约 ¥50–150）。
- **潜在投稿方向**：EMNLP Findings / ACL Findings / IEEE TASLP / 软件学报或中文信息学报。


---

# 附录 A：Phase 11D 完整核实学术文献索引与主张证据映射

> **机器可读数据源**：[literature_registry.json](file:///E:/RAG/phase11D/evidence/literature_registry.json)（24 篇核实文献/官方模型卡）｜[claim_evidence_mapping.csv](file:///E:/RAG/phase11D/evidence/claim_evidence_mapping.csv)（10 项核心主张证据溯源）

## 一、24 项已核实一手学术文献与官方模型卡索引

| 编号 | 简称 | 精确标题与作者 | 年份 | 会议/期刊/出处 | DOI / arXiv / 官方标识 | 核查与纠偏备注 |
| :-: | :--- | :--- | :-: | :--- | :--- | :--- |
| `LIT_01` | FEVER | *FEVER: a Large-scale Dataset for Fact Extraction and VERification* — Thorne, Vlachos, Christodoulopoulos, Mittal | 2018 | NAACL-HLT, pp. 809–819 | `10.18653/v1/N18-1074` | 已核实 ACL Anthology |
| `LIT_02` | FactCC | *Evaluating the Factual Consistency of Abstractive Text Summarization* — Kryscinski, McCann, Xiong, Socher | 2020 | EMNLP, pp. 9332–9346 | `10.18653/v1/2020.emnlp-main.750` | 已核实 ACL Anthology |
| `LIT_03` | SummaC | *SummaC: Re-Visiting NLI-based Models for Inconsistency Detection in Summarization* — Laban, Schnabel, Bennett, Hearst | 2022 | TACL Vol. 10, pp. 163–177 | `10.1162/tacl_a_00453` | 已核实 ACL Anthology |
| `LIT_04` | QAFactEval | *QAFactEval: Improved QA-Based Factual Consistency Evaluation for Summarization* — Fabbri, Wu, Liu, Xiong | 2022 | NAACL-HLT, pp. 2587–2601 | `10.18653/v1/2022.naacl-main.187` | 已核实 ACL Anthology |
| `LIT_05` | TRUE | *TRUE: Re-evaluating Factual Consistency Evaluation* — Honovich, Aharoni, Herzig et al. | 2022 | NAACL-HLT, pp. 3905–3920 | `10.18653/v1/2022.naacl-main.287` | 已核实 ACL Anthology |
| `LIT_06` | CHEF | *CHEF: A Pilot Chinese Dataset for Evidence-Based Fact-Checking* — Hu, Guo, Wu, Liu, Wen, Yu | 2022 | NAACL-HLT, pp. 3362–3376 | `arXiv:2206.11863` | 中文事实核验奠基集（10,000 条） |
| `LIT_07` | FActScore | *FActScore: Fine-grained Atomic Evaluation of Factual Precision in Long Form Text Generation* — Min, Krishna, Lyu et al. | 2023 | EMNLP, pp. 12076–12100 | `10.18653/v1/2023.emnlp-main.741` | 已核实 ACL Anthology |
| `LIT_08` | AlignScore | *AlignScore: Evaluating Factual Consistency with a Unified Alignment Function* — Zha, Yang, Li, Hu | 2023 | ACL, pp. 11328–11348 | `10.18653/v1/2023.acl-long.634` | 已核实 ACL Anthology |
| `LIT_09` | DeFacto | *On Improving Summarization Factual Consistency from Natural Language Feedback* — Liu, Deb, Teruel et al. | 2023 | ACL, pp. 10144–10167 | `10.18653/v1/2023.acl-long.565` | 已核实 ACL Anthology |
| `LIT_10` | ALCE | *Enabling Large Language Models to Generate Text with Citations* — Tianyu Gao, Howard Yen, Jiatong Yu, Danqi Chen | 2023 | EMNLP, pp. 6465–6488 | `10.18653/v1/2023.emnlp-main.398` | **已纠偏**：系 Princeton Tianyu Gao 等，非 Luyu Gao 的 FLARE |
| `LIT_11` | mFACT | *Detecting and Mitigating Hallucinations in Multilingual Summarisation* — Qiu, Ziser, Korhonen, Ponti, Cohen | 2023 | EMNLP, pp. 8914–8932 | `10.18653/v1/2023.emnlp-main.551` | 已核实 ACL Anthology |
| `LIT_12` | RAGAS | *RAGAs: Automated Evaluation of Retrieval Augmented Generation* — Es, James, Espinosa Anke, Schockaert | 2024 | EACL Demo, pp. 150–158 | `10.18653/v1/2024.eacl-demo.16` | 已核实 ACL Anthology |
| `LIT_13` | ARES | *ARES: An Automated Evaluation Framework for Retrieval-Augmented Generation Systems* — Saad-Falcon, Khattab, Potts, Zaharia | 2024 | NAACL-HLT, pp. 338–354 | `10.18653/v1/2024.naacl-long.20` | 已核实 ACL Anthology |
| `LIT_14` | SAFE / LongFact | *Long-form factuality in large language models* — Wei, Yang, Song, Lu, ..., Quoc V. Le | 2024 | NeurIPS 2024 | `arXiv:2403.18802` | Google DeepMind |
| `LIT_15` | MiniCheck | *MiniCheck: Efficient Fact-Checking of LLMs on Grounding Documents* — Tang, Laban, Durrett | 2024 | EMNLP, pp. 8818–8847 | `arXiv:2404.10774` | **重大合规纠偏**：`Bespoke-MiniCheck-7B` 为 `CC-BY-NC-4.0` 非商用；`Flan-T5-Large` 为 `Apache-2.0` |
| `LIT_16` | CFEVER | *CFEVER: A Chinese Fact Extraction and VERification Dataset* — Lin, Lin, Yeh, Li, Hu, Hsu, Lee, Kao | 2024 | AAAI 2024, pp. 18626–18634 | `arXiv:2402.13025` | 30,012 条中文维基三分类声明 |
| `LIT_17` | VeriScore | *VERISCORE: Evaluating the factuality of verifiable claims in long-form text generation* — Song, Kim, Iyyer | 2024 | Findings of EMNLP, pp. 9447–9474 | `10.18653/v1/2024.findings-emnlp.552` | UMass Amherst |
| `LIT_18` | Self-Pref (Panickssery) | *LLM Evaluators Recognize and Favor Their Own Generations* — Panickssery, Bowman, Feng | 2024 | NeurIPS 2024 | `arXiv:2404.13076` | 同源自我偏好实证依据 |
| `LIT_19` | Self-Pref (Wataoka) | *Self-Preference Bias in LLM-as-a-Judge* — Wataoka, Takahashi, Ri | 2024 | NeurIPS Workshop / arXiv | `arXiv:2410.21819` | 困惑度熟悉偏置机理解释 |
| `LIT_20` | FaStFact | *FaStFact: Faster, Stronger Long-Form Factuality Evaluations in LLMs* — Wan, Tan, Zhu et al. | 2025 | Findings of EMNLP, pp. 23814–23854 | `aclanthology:2025.findings-emnlp` | 400 组 FaStfact-Bench；闭卷禁参数跳过 |
| `LIT_21` | DnDScore | *Decontextualization and Decomposition for Fact Verification* | 2025 | EMNLP | `arXiv:2412.13175` | 揭示分解与去语境化张力 |
| `LIT_22` | EditPropBench | *EditPropBench: Measuring Factual Edit Propagation in Scientific Manuscripts* — Garvin Kruthof (TU Munich) | 2026 | arXiv preprint | `arXiv:2605.02083` | 跨段隐式级联漏改基准（ERA 指标） |
| `LIT_23` | SAGEO Arena | *SAGEO Arena (Rank-10-to-11 Cliff & Stage-Aware GEO)* — Kim et al. | 2026 | KDD 2026（项目冻结基线 R-09） | `arXiv:2602.12187v2` | 5.8% 第 10→11 名重排悬崖 |
| `LIT_24` | HHEM-2.1 | *Hughes Hallucination Evaluation Model (HHEM-2.1-Open)* — Vectara | 2024 | HuggingFace 官方模型卡 | `Apache-2.0` | 商用友好轻量一致度分类器 |

## 二、核心主张与证据分级映射摘要

所有报告主张严格标注四类证据性质：`DIRECT_PAPER`（一手论文直接实验结论）、`DIRECT_PAPER_AND_MODEL_CARD`（论文+官方模型卡许可证核查）、`ENGINEERING_ADAPTATION`（面向闭卷 GEO 场景的工程改造裁决）、`PROGRAM_MEASURED_SYNTHETIC`（本轮独立 Python 原型在合成集上的真实程序运行数字），详见 [claim_evidence_mapping.csv](file:///E:/RAG/phase11D/evidence/claim_evidence_mapping.csv)。


---

# 附录 B：核心数学公式与可复算数值示例汇总

1. **闭卷证据闭包与双向守恒律**（第六卷）：
   - $\mathcal{E}_{\text{closed}}(t) = \text{RawSnapshot}(d_0) \cup \{f \in \text{WP06}(t) \mid f.\text{id} \in \text{Plan.auth} \land \text{Eligible}(f, t)\}$。
   - 双向守恒：改后每个事实均需被 $S_{\text{keep}} \cup S_{\text{allow\_add}}$ 蕴含（精度 = `1.0`），且 $S_{\text{must\_retain}}$ 中每个关键事实均需在改后保留（召回 = `1.0`）。
   - **算例**：原文“续航12小时”（$N_{\text{retain}}=1$）改写为“续航优秀”（$N_{\text{edit}}=0$）→ Phase 11C 单向精度误报 `1.0`，Phase 11D 双向计算得 `numeric_recall = 0/1 = 0.0` → 立即 `BLOCKED (ERR_FACT_CRITICAL_NUMERIC_DELETED)`。
2. **跨周期数学推导矛盾检验**（第七卷）：
   - 换算至统一日均率 $r_i = x_{\text{canon},i} / D_{\text{period},i}$（$D \in \{1, 7, 30, 365\}$）。
   - **算例**：第 1 段更新为 `每月3500元`（$r_1 = 3500/30 = 116.67\text{ 元/天}$），第 8 段仍写 `每日不到10元`（上界 $r_2 = 10.0$）。因 $r_1 = 116.67 > 1.05 \times 10.0 = 10.5$，触发 `ERR_CASCADE_DERIVED_NUMERIC_CONFLICT`（`E09`）。
3. **非连续 `MERGE` 零吞噬不变量**（00 复核报告 & 第十五卷）：
   - 对任意编译后字节区间 $[s, e)$，要求覆盖原文档块集合 $B_{[s,e)} \subseteq B_{\text{declared}}(\text{op}) \cap B_{\text{authorized}}(\text{plan})$ 且 $B_{[s,e)} \cap B_{\text{frozen}} = \emptyset$。
   - **算例**：文档 `[B0, B1, B2, B3]` 上执行 `MERGE(B1, secondary=[B3])` 时，$B_{[s,e)} = \{B1, B2, B3\} \not\subseteq \{B1, B3\}$，检出吞噬 `B2` 并立即返回 `ERR_PATCH_NON_CONTIGUOUS_MERGE`。
4. **小样本 95% Wilson 置信区间**（第十四卷）：
   - $\text{CI}_{95\%}(k, n) = \frac{\hat{p} + z^2/(2n) \pm z\sqrt{\hat{p}(1-\hat{p})/n + z^2/(4n^2)}}{1 + z^2/n}$，$z = 1.959964$。
   - **算例 1**：310 回归集召回 `183/183`（$\hat{p}=1.0, n=183$）→ `[0.979440, 1.000000]`；误报 `4/119`（$\hat{p}=0.033613$）→ `[0.013148, 0.083249]`。
   - **算例 2**：30 篇长文洁净集误报 `0/6`（$\hat{p}=0.0, n=6$）→ `[0.000000, 0.390334]`（警示小样本不确定性宽度）。
5. **五层非补偿式质量门控与 `SPS` 软诊断**（第十一卷）：
   - $\text{ReleaseGate} = \mathbb{I}[L_1=\text{PASS}] \land \mathbb{I}[L_2=\text{PASS}] \land \mathbb{I}[L_3=\text{PASS}]$；`L4` 风格分 `SPS = 1.0` 永远无法覆盖 `L1` 中任意 1 处 `fact_conflict_count > 0`。


---

# 附录 C：WP05 至 WP13 跨阶段契约与数据库兼容核对表

> **实际工程只读审计快照**：`D:\gpt\projects\universal-geo\`，`HEAD=f51798b`（已提交至 `0014_wp11_plans`，工作区含 Codex 并行开发中的 `0015_wp11r1_query_context.py` 与 WP11-R1 补丁；`src/geo/generation` 与 `src/geo/verification` 尚未创建）。

| 工作包 | 既有冻结资产/表/契约 | Phase 11D 核对结果与兼容策略 | 禁止破坏红线 |
| :--- | :--- | :--- | :--- |
| **WP05** | `source_articles`, `article_versions`, `retained_article_objects` | 引用证据跨度严格绑定 `article_version_id + object_kind='raw' + content_sha256` | 严禁修改不可变原件 |
| **WP06 / 06-B** | `client_materials`, `active_materials`, `restricted_material_versions`, `fact_candidates`, `factual_claims`（双时态 `WITHOUT OVERLAPS` + GiST + `confirm_fact_source()`） | 100% 复用既有表结构；26 维原子事实扩展字段落盘至现有 `numeric_payload` 与 `scope_conditions` JSONB，**不重复建第二套事实表** | 严禁削弱撤权视图与 `system_generated` 血缘防火墙 |
| **WP07** | `ModelGateway`, `LocalOnnxEmbedding`, `LocalReranker`, 预算与外发授权账本 | 异源语义核验与本地 `BGE-Reranker-v2-m3` 统一走 WP07 端口与预算账本 | 严禁绕过 `ModelGateway` 直连 SDK |
| **WP08** | Document IR (`wp08-ir-2` 修复表格单元格坐标), `frozen_blocks.py`, 20 项逻辑特征 | 复用精确 UTF-8 字节区间与冻结块 SHA-256 校验，强化零吞噬不变量 | 严禁破坏历史 `wp08-ir-1` 版本重建 |
| **WP09–10** | 18 S2 策略、32 边、62 项操作 ID、GEO-DSL 三值逻辑、CP-SAT | 永久统一 Wave 1 口径（`33` Wave 1 ID = `23` WP12 正文修改 + `1` 检测器 + `4` AX 工单 + `2` WP13 验证器 + `3` WP10 门禁），保留全部 62 原始 ID | 严禁篡改 S0–S13 状态机与 32 冻结边 |
| **WP11** | `OptimizationPlan` V1.0, `optimization_plans`, `optimization_plan_reviews` | WP13 实时核对 `authorized_fact_ids` 与 `immutable_block_ids`；级联冲突只提补充计划建议，绝不越权修改计划外块 | 严禁自动修复绕过 WP11 计划审批范围 |
| **WP12** | `GenerationResult` V1.0（含 `edits`, `cited_fact_ids`）；并行开发中 | V1 仅开放 `replace / insert_after`；若未来开放 `MERGE`，必须先通过连续性与零吞噬校验 | 不得假设 WP12 已验收完成 |
| **WP13** | `VerificationResult` V1.0 (`extra="forbid"`), `FailureType (E01–E10)`, `verification_audits`, `failure_cases`, `POST /article-versions/{id}/verify` | **已在 Pytest 中直接导入真实 `v1.py` 通过严格 `extra="forbid"` 校验**；7 态处置与扩展诊断存入伴随 `audit_detail_jsonb`，Fail-Closed 落库 `failure_cases` | 严禁破坏 12 冻结字段、类型、方向与 `E01–E10` 词表 |


---

# 附录 D：Python 原型、对照实验与性能基准原始日志摘要

> **完整原始日志文件**：
> - [phase11c_defect_reproduction.log](file:///E:/RAG/phase11D/logs/phase11c_defect_reproduction.log)
> - [phase11d_pytest_pass.log](file:///E:/RAG/phase11D/logs/phase11d_pytest_pass.log)
> - [before_vs_after_11c_11d.log](file:///E:/RAG/phase11D/logs/before_vs_after_11c_11d.log)
> - [performance_benchmark.log](file:///E:/RAG/phase11D/logs/performance_benchmark.log)

## 1. Phase 11C 缺陷复现原始输出摘录
```text
DEFECT_01_ENTITY_VALUE_SWAP: passed=True, num_faith=1.0, violations=[], REPRODUCED=True
DEFECT_02_BILLING_PERIOD_MUTATION: passed=True, num_faith=1.0, violations=[], REPRODUCED=True
DEFECT_03_NEGATION_OWNERSHIP_SWAP: passed=True, num_faith=1.0, qual_pres=1.0, REPRODUCED=True
DEFECT_04_CRITICAL_FACT_DELETION: passed=True, num_faith=1.0, violations=[], REPRODUCED=True
DEFECT_05_NUMERIC_SIGN_FLIP: passed=True, num_faith=1.0, violations=[], REPRODUCED=True
DEFECT_06_ENTITY_REPLACEMENT: passed=True, num_faith=1.0, violations=[], REPRODUCED=True
DEFECT_07_MERGE_SWALLOWS_INTERMEDIATE_BLOCK: patch_success=True, unauthorized_block2_swallowed=True
```

## 2. Phase 11D Pytest 全量通过摘录
```text
phase11D/prototype/test_phase11d_prototype.py::test_01_all_six_phase11c_defects_blocked PASSED
phase11D/prototype/test_phase11d_prototype.py::test_02_defect07_non_contiguous_merge_blocked PASSED
phase11D/prototype/test_phase11d_prototype.py::test_03_frozen_v1_wire_contract_strict_compatibility PASSED
phase11D/prototype/test_phase11d_prototype.py::test_04_fail_closed_when_required_verifier_unavailable PASSED
phase11D/prototype/test_phase11d_prototype.py::test_05_circular_self_citation_and_frozen_block_mutation PASSED
phase11D/prototype/test_phase11d_prototype.py::test_06_full_regression_and_unseen_and_longdoc_benchmarks PASSED
============================== 6 passed in 0.38s ==============================
```

## 3. Phase 11C vs Phase 11D 对比实验原始摘录
```text
[A] 310-Sample Chinese Fact Regression Set (302 evaluable + 8 ambiguous):
  11C: TP=83, FN=100, FP=41, TN=78 | Recall=0.4536, FPR=0.3445, CritMiss=0.4250, AmbigHeld=8/8, Time=16.551ms, PeakMem=0.0712MiB
  11D: TP=183, FN=0, FP=4, TN=115 | Recall=1.0000, FPR=0.0336, CritMiss=0.0000, AmbigHeld=8/8, Time=744.574ms, PeakMem=0.2033MiB

[B] 60-Sample Unseen Randomized Generalization Set (Zero Overlap with Dev):
  11C: TP=0, FN=42, FP=4, TN=14 | Recall=0.0000, FPR=0.2222, CritMiss=1.0000, Time=3.626ms, PeakMem=0.0137MiB
  11D: TP=42, FN=0, FP=0, TN=18 | Recall=1.0000, FPR=0.0000, CritMiss=0.0000, Time=135.977ms, PeakMem=0.035MiB
```

## 4. 500–100,000 字符资源与性能基准原始摘录
```text
[BENCH target=   500] actual_chars=   519 (   1305B) | blocks=  4 | facts=  37 | edges=   8 | gate=  35.61ms | peak_mem= 0.25MiB
[BENCH target=  2000] actual_chars=  2159 (   5215B) | blocks= 13 | facts= 143 | edges= 349 | gate= 116.87ms | peak_mem= 0.74MiB
[BENCH target=  5000] actual_chars=  5073 (  12383B) | blocks= 28 | facts= 330 | edges=2210 | gate= 402.38ms | peak_mem= 2.88MiB
[BENCH target= 10000] actual_chars= 10220 (  25048B) | blocks= 54 | facts= 669 | edges=4884 | gate= 997.58ms | peak_mem= 6.35MiB
[BENCH target= 30000] actual_chars= 30185 (  73997B) | blocks=155 | facts=1952 | edges=8030 | gate=2166.01ms | peak_mem=12.39MiB
[BENCH target=100000] actual_chars=100135 ( 244687B) | blocks=506 | facts=6432 | edges=27181| gate=7642.29ms | peak_mem=41.81MiB
```
