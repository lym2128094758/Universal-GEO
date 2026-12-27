# 卷 20：Universal GEO 第十三阶段专项研究 — 完整研究合编版

> 本卷汇总卷 00 至卷 19 全部核心研究内容及 15 项关键问题直答总表。


---

# 卷 00：Universal GEO 第十三阶段专项研究 — 总目录与研究完整性审计

## 1. 研究定位与基线锚点
本套研究报告与机读资产包面向 **Universal GEO**（`D:\gpt\projects\universal-geo`），聚焦实验框架复现、跨平台真实评测、策略因果归因、动态生命周期联动及自主学习基础设施设计。

经对全部附件与最新脱敏源码独立核验，当前工程真实基线锚定如下（明确纠正旧版 404 测试基线与 436 基线）：
- **最新工程基线**: `GEO-SEM-002-R1`（Commit `8046225dab814e514535b5d5e83b36bdbf0b9c26`，Alembic `0021_infra_sim_observations`，PostgreSQL 18.7，**442 项自动化测试全部通过**，保留历史 436 项并新增 6 项主体归属与对抗验证）。
- **实验基础设施基线**: `GEO-INFRA-001-R1`（Commit `3a5ae0a86ee5386ce7be5af2669c604800b7eb35`，420 项测试通过，含 `0020`/`0021` 隔离实验表与 9,000 轮基础配对模拟）。
- **冻结核心资产**: 18 条核心种子策略（`STR_CORE_0001`–`0018`）、62 项原子操作（`OP_01A`–`OP_18C`，其中当前仅 `OP_18A` 为 `BYTE_IDENTITY` 可执行，其余 61 项为 `DEFINITION_ONLY`）、32 条冻结关系、S0–S13 生命周期状态机、M01–M14 冻结指标、以及 `0013_wp10_decisions.sql` 中的 `decision_mechanism='deterministic_rule' AND exploration_prob IS NULL` 数据库硬契约。

## 2. 本轮独立联网核查的三项关键纠错
1. **GEO-16 论文真实存在且已完整核验**：旧审计包 `GEO-OSS-001` 将 GEO-16 标注为“未确认”，本轮通过独立联网检索确认其真实文献为 Kumar & Palkhouski (2025), *AI Answer Engine Citation Behavior: An Empirical Analysis of the GEO-16 Framework* (`arXiv:2509.10762`)，覆盖 70 问、16 行业、1,702 条引用（Brave/Google AIO/Perplexity），逻辑回归 Nagelkerke $R^2=0.743$。
2. **LIVE-GEO 官方开源仓库已核实**：旧审计包标注“未确认作者代码库”，本轮核实官方仓库为 `https://github.com/zack-kong/live-geo-bench`（Runze Kong 等，`arXiv:2611.01126`，含 Round 001 完整数据与重算脚本）。
3. **CNGEO 作者姓名与期刊页码勘误**：核对《软件学报》官方 HTML 全文（`https://www.jos.org.cn/jos/article/html/7771`，2026, 37(12): 4351-4376，DOI `10.13328/j.cnki.jos.007771`），第三作者准确姓名为 **李清昊**（旧 CSV 中“李庆昊”为笔误），通讯作者为范举（`<EMAIL>`）。

## 3. 交付物总目录（21 卷报告 + 24 项机读资产 + 5 项进度台账 + 2 张 SVG 图）
- **进度与控制台账（5 份）**：`MASTER_PROGRESS.md`, `TASK_MATRIX.csv`, `SOURCE_INDEX.csv`, `DECISIONS_PENDING.md`, `REPRODUCTION_LOG.md`
- **21 卷独立报告**：`reports/00_总目录与研究完整性审计.md` 至 `reports/20_完整研究合编版.md`
- **24 项机读资产**：`assets/` 下 9 个 JSON Schema/配置文件、7 个 CSV 矩阵/模板、8 个真实可运行 Python 模块（均已在离线环境真实执行并验收）
- **运行边界诚实声明**：本轮严格遵守 L0–L3 授权边界，零付费 API 调用、零上传客户原文、零自动发布、零绕过平台反爬；所有模拟数据均显式标记 `SIMULATED` 或 `OFFLINE_LOCAL`，绝不用 Mock 冒充真实平台效果。因当前云端环境未连接本地 Windows 目录 `E:\RAG\phase13\`，全部产物统一打包为可下载的 `Universal_GEO_Phase13_完整交付包.zip`。

---

# 卷 01：国内外 GEO 实验框架全面调查与核心论文逐篇核查

## 1. 全景文献谱系（2024–2026）
截至 2026 年 12 月，GEO（Generative Engine Optimization / GSEO / C-SEO / AEO）实证研究已从早期单点改写可见度（GEO, KDD 2024），演进为覆盖**中文固定来源对照（CNGEO 2026）**、**多采用者竞争负结果（C-SEO Bench, NeurIPS 2025）**、**检索-重排-生成三阶段归因（SAGEO Arena 2026）**、**指定 URL 在线真实网页评测（LIVE-GEO 2026）**、**规则抽取与效用权衡（AutoGEO, ICLR 2026）**、**引用失败诊断（AgentGEO 2026）**、**回答稳定性审计（Ask Again 2026）**、**中文八端真实引用审计（Zhen et al. 2026）**以及**抗失真防御基准（Counter-GEO-Bench, EMNLP 2026）**的完整科学体系。

## 2. 十六项核心研究核查总表（区分同行评审与预印本）
| 编号 | 简称 | 年份与发表状态 | 标识符与官方来源 | 实验范式与数据规模 | 可核验核心量化结论 | 证据等级 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| SRC01 | **CNGEO** | 2026 《软件学报》同行评审 | `10.13328/j.cnki.jos.007771` (`litonglab/CNGEO`) | E2 固定5源×5次重复；600问/6域/4中文平台/8策略 | 关键词强化+25.84%（内容贡献率中+27.17% vs 英-8.30%）；结构化摘要+18.79%；专业术语+13.48%（跨平台最稳）；位置1基线23.03%(+9.15%) vs 位置4基线14.71%(+14.17%) | PEER_REVIEWED |
| SRC02 | **GEO** | 2024 KDD 同行评审 | `arXiv:2311.09735` (`GEO-optim/GEO`) | E2 固定5源×5次；GEO-Bench 10k查询/9策略 | 统计/引文/引用类在英文语境提升显著；但代码存在零引用均匀化与编号0负索引两处实现缺陷 | PEER_REVIEWED |
| SRC03 | **C-SEO Bench** | 2025 NeurIPS D&B 同行评审 | `arXiv:2506.11097` (`parameterlab/c-seo-bench`) | E2 多任务/多域/多采用者；>1.9k查询/16k文档 | **关键负结果**：多采用者下多数改写收益趋近0甚至为负（零和拥挤）；传统SEO初排远强于单点改写 | PEER_REVIEWED |
| SRC04 | **AutoGEO** | 2026 ICLR 同行评审 | `arXiv:2510.11438` (`cxcscmu/AutoGEO`) | E2 规则抽取+SFT+GRPO；3数据集 | AutoGEO_API最高+50.99%，AutoGEO_Mini均+20.99%，同时保持GEU效用；但仓库为`MITNC-1.0`禁止入库 | PEER_REVIEWED |
| SRC05 | **SAGEO Arena** | 2026 arXiv 预印本 | `arXiv:2602.12187` (`happysnail06/SAGEO_Arena`) | E3 多字段BM25+RRF→重排→生成；2,700查询/9域 | 揭示检索阶段与生成阶段可能反向冲突；必须分阶段保留候选池与缺失状态 | PREPRINT |
| SRC06 | **AgentGEO** | 2026 arXiv 预印本 | `arXiv:2603.09296` (`zhihuat/AgentGEO_Code`) | E2/E3 诊断-修复循环；MIMIQ基准 | 提出4大类12小类引用失败分类树；证明泛化改写会伤害长尾内容，定向诊断更优 | PREPRINT |
| SRC07 | **LIVE-GEO** | 2026 arXiv 预印本 | `arXiv:2611.01126` (`zack-kong/live-geo-bench`) | E4 指定URL在线网页；18产品族/80虚构品牌/480商品 | ChatGPT对URL顺序极敏感（CORE从73.8%变93.8%）；JEV标出86/400数值失真（含全部80条统计添加） | PREPRINT |
| SRC08 | **GEO-16** | 2025 arXiv 预印本 | `arXiv:2509.10762` (无公开仓库) | 实证审计；70问/16行业/1,702引用(Brave/AIO/Perplexity) | Nagelkerke $R^2=0.743$；最高相关因子：元数据与时效$r=0.68$、语义HTML $r=0.65$、结构化数据$r=0.63$ | PREPRINT |
| SRC09 | **中文八端引用审计** | 2026 arXiv 预印本 | `arXiv:2607.15771` (Zhen et al.) | 实证审计；4中文平台×Web/App=8端；614问×3次=160,860引用 | App端与Web端引用来源集合存在系统性分化；时效相对重要度约4.5%（验证`surface_type`必须强制分桶） | PREPRINT |
| SRC10 | **Ask Again** | 2026 arXiv 预印本 | `arXiv:2611.30819` (Busch-Geertsema et al.) | 稳定性审计；60,000观测 | 同一条件两次回答首位不同概率32%；8次重复仅~50%识别相近领先者，25次仅60%；换引擎RBO惩罚0.18 | PREPRINT |
| SRC11 | **Counter-GEO-Bench** | 2026 EMNLP Main 同行评审 | `arXiv:2609.02316` (`counter-geo/counter-geo-bench`) | 防御基准；247人工核验查询；IP保真 vs ID失真 | 未防御管线失真攻击成功率55.7%；C-GEO Guard降ASR 47.6%且质量保持4.48 vs 4.49 | PEER_REVIEWED |
| SRC12 | **E-GEO** | 2025 arXiv 预印本 | `arXiv:2511.20867` (`psbagga17/E-GEO`) | E2 电商推荐排序 | 电商商品排序强依赖候选顺序与属性完整度 | PREPRINT |
| SRC13 | **MAGEO** | 2026 ACL Findings 同行评审 | `arXiv:2604.19516` (`Wu-beining/MAGEO`) | 多智能体+Skill Bank层级记忆 | 仅保留正增益片段，将触发保真/安全失败的策略打标隔离 | PEER_REVIEWED |
| SRC14 | **AgenticGEO** | 2026 arXiv 预印本 | `arXiv:2603.20213` (`AIcling/agentic_geo`) | MAP-Elites+协同演化Critic | 适合离线候选策略发现（系统四），不适合直接用于生产自动改稿 | PREPRINT |

## 3. 核心论文 42 维深度剖析摘要（以 CNGEO、GEO、C-SEO Bench、SAGEO Arena、LIVE-GEO 为代表）
- **控制质量与对照组**：CNGEO 与 GEO 均采用“同查询、固定 5 候选源、单目标位替换”的 E2 配对对照；LIVE-GEO 进一步冻结 ±0.2% 价格并采用虚构生僻品牌名消除先验品牌偏差；C-SEO Bench 引入 0%–100% 采用率网格揭示多方博弈衰减。
- **不可直接迁移到 Universal GEO 的结论**：
  1. 英文 GEO 的关键词策略负收益结论（-8.30%）不能直接用于中文（CNGEO 实证为 +27.17%），反之亦然；
  2. E2 固定候选池的相对提升幅度绝不能等同于 E5 真实互联网自然收录后的流量增益；
  3. LIVE-GEO 证实“统计数据添加”在无事实验证器约束时 80/80 全部触发数值失真告警，因此 Universal GEO 必须死守 `M12==1.0` 与 `E07==0` 闭卷双硬门禁。

---

# 卷 02：开源代码仓库深度审计与 L0–L3 真实复现报告

## 1. 源码审计与版本锁定（基于 GEO-OSS-001 快照 + 本轮独立复核）
本轮在隔离环境内完成 10 个核心仓库的源码级符号定位、许可证边界核查及 L0–L2 关键组件独立复现：
1. **CNGEO (`litonglab/CNGEO`, Commit `afa5604f`, MIT)**：
   - 关键路径：`00_build_query_file.py:29 main`、`03_rewrite_sources.py:210 load_prompts`、`05_generate_answers.py:357 build_source_rows` / `722 build_tasks`、`07_compute_visibility_metrics.py:155 parse_answer_metrics` / `622 bootstrap_confidence_intervals`。
   - 复现结果：600 问标准库转换 CLI 与问题簇分层 Bootstrap、指数句序位置加权均在 L2 级别验证通过；本轮在 `assets/citation_parser.py` 与 `assets/causal_estimators.py` 中独立重构并修正零引用分母口径。
2. **GEO (`GEO-optim/GEO`, Commit `c9e985f2`, Apache-2.0)**：
   - 关键路径：`src/run_geo.py:46 improve`、`src/utils.py:27 extract_citations_new` / `42 impression_wordpos_count_simple`。
   - **发现并修复的两处源码级缺陷**：(a) 当回答无任何引用时原函数返回均匀分数 `1/N`；(b) 当引用角标出现 `[0]` 时因 `idx - 1 = -1` 触发 Python 负索引误记入最后一条来源。已在 `citation_parser.py` 彻底修复并通过断言测试。
3. **SAGEO Arena (`happysnail06/SAGEO_Arena`, Commit `e88e2be0`, Zenodo CC BY 4.0)**：
   - 关键路径：`src/modules/retriever_bm25.py:301 weighted_rrf_fusion`、`src/evaluation/evaluate.py:28 run_evaluation_phase`、`src/evaluation/metrics.py:58/71`。
   - 复现结果：独立实现 `weighted_rrf_fusion` 及分阶段缺失隔离，规避了 Java Lucene 与 GPU 重排器对 2 GiB 低配服务器的硬件阻塞。
4. **AutoGEO (`cxcscmu/AutoGEO`, Commit `f858cb41`, `LicenseRef-MITNC-1.0`)**：
   - **合规红线**：自定义许可证包含特定对象排除与衍生流传约束，严格禁止源码、权重、规则和衍生数据进入 Universal GEO 正式仓库，仅参考其论文中的 GEO/GEU 帕累托效用理念。
5. **LIVE-GEO (`zack-kong/live-geo-bench`)**：
   - 本轮新核实官方仓库，确认其 `analysis/reproduce_tables.py --round round_001_2026-10 --check` 复现接口与 URL 顺序记录规范；已在 `experiment_runner.py` 实现拉丁方 `latin_square_orders` 位置反平衡调度器。

---

# 卷 03：Universal GEO 统一实验环境分级架构（E0–E6）

为防止将离线 Mock 或固定候选池提升误判为真实商业效果，Universal GEO 强制建立七级递进实验环境（配置锁定于 `assets/experiment_protocol_v1.json`）：

| 层级 | 环境名称 | 核心组件与成本 | 可支持的因果声明边界 | 严禁越界声明 |
| :---: | :--- | :--- | :--- | :--- |
| **E0** | 确定性规则与解析单测 | 纯 Python 单元测试（0 元） | 验证解析器、分配器、统计公式与 DB 契约无 Bug | 禁止宣称任何内容或平台效果 |
| **E1** | 合成语料与编辑保真核验 | WP08–WP13 闭卷门禁（0 元） | 验证 M12=1.0、零主体错绑、E07=0 数值保真 | 禁止推断检索或引用提升 |
| **E2** | 固定候选池反平衡对照 | 同问固定候选+拉丁方排序（0–100 元） | 验证“已进入上下文后”的生成采纳与引用偏好 | 禁止推断自然搜索收录或排名提升 |
| **E3** | 三阶段本地 RAG 归因 | WP06 BM25 + BGE-M3 ONNX + RRF + 重排（0–100 元） | 分解检索 Hit@K(E01)、重排 Delta(E02) 与生成引用 | 禁止等同商业闭源搜索引擎排序 |
| **E4** | 指定 URL 在线联网实测 | LIVE-GEO 范式：显式提供 URL + 顺序反平衡（50–500 元） | 验证真实引擎爬虫解析、页面阅读与多候选排序偏好 | 禁止推断自然收录与长尾发现能力 |
| **E5** | 真实平台自然发布实验 | 授权公网发布 + M02 收录监控 + 八大平台多端采集（100–2000 元） | 端到端真实收录→检索→生成因果效应估计 | 未收录样本严禁计 0 分负因果 |
| **E6** | 商业流量与转化闭环 | GSC/GA4/CRM 同站 DiD（500+ 元） | M13 自然流量与 M14 AI 引荐转化终极裁决 | 必须剔除季节性与品牌大促混杂 |

### 架构图（SVG 原文件见 `diagrams/architecture_e0_e6_closed_loop.svg`）
```mermaid
flowchart LR
  A["WP03-WP13 工程底座<br/>18策略/62操作/M12门禁"] --> B["E0-E3 本地离线验证<br/>BM25+BGE-M3+固定候选"]
  B --> C["E4-E5 八大平台真实评测<br/>分端采集+M01/M02隔离"]
  C --> D["因果归因引擎<br/>配对置换/簇Bootstrap/DiD/CUPED"]
  D --> E["12类漂移检测器<br/>S0-S13生命周期联动"]
  E --> F["反事实OPE与自主学习<br/>IPS/SNIPS/DR/Bandits"]
  F --> A
```

---

# 卷 04：跨平台适配与八大生成式搜索平台实验设计

基于 Zhen et al. (2026, `arXiv:2607.15771`) 发现的“同一平台 Web 端与 App 端引用来源存在系统性分化”，以及 Ask Again (`arXiv:2611.30819`) 发现的“切换引擎平均带来 0.18 RBO 惩罚”，Universal GEO 严禁将不同平台或不同终端的数据混合汇总，必须按 `(platform, surface_type, model_version)` 三元组强制分层。

详细能力表已固化为机读文件 `assets/platform_capabilities.csv`，核心适配要点如下：
1. **豆包 (Doubao)**：区分 `web`/`app`/`api_ark`；中文头条/抖音生态强偏好；Web/App 采用人工合规录制回填，严禁无授权自动化抓取。
2. **DeepSeek**：2026 年 10 月已开放官方独立 Search/Fetch API（$0.75/1,000 次成功请求），结合 `deepseek-v4-flash` 可在极低成本下开展 E2/E4 标准化实验。
3. **Kimi (Moonshot)**：长上下文优势明显，适合测试结构化长文与表格对比（`STR_CORE_0004`）；需区分 Web 联网与 API 固定上下文。
4. **文心一言 (Ernie)**：强绑定百度搜索生态，开展 E5 实验前必须先核验百度 `M02` 收录证据，否则触发 `HOLD_OBSERVATION`。
5. **腾讯元宝 (Yuanbao)**：深度绑定微信公众号与搜狗索引，实验归因必须同时启用 `M04`（官网精确 URL）与 `M05`（公众号同源镜像页）。
6. **通义千问 (Qwen)**：阿里云 DashScope `qwen-plus` 性价比极高（约 0.8/2.0 元每百万 token），支持 `enable_search` 显式开关记录，适合作为 Tier B/C 主力中文模型。
7. **ChatGPT Search**：LIVE-GEO 实证显示其对候选 URL 顺序极度敏感（73.8% vs 93.8%），E2/E4 实验必须强制执行拉丁方/对称反平衡。
8. **Gemini Search**：GEO-16 实证显示其高度偏好元数据与时效性（$r=0.68$）、语义 HTML（$r=0.65$）与结构化数据（$r=0.63$）；需严格区分 Google AI Overviews 与 Gemini 对话端。

---

# 卷 05：实验单位、随机化、对照组与 20 类因果推断方法全集

## 1. 随机化单位与泄漏隔离原则
- **默认随机化单位**：`article_family`（文章家族，含主站与同源镜像页），严禁按单条查询随机化导致同一篇文章同时进入对照组和实验组（SUTVA 违背）。
- **分组策略**：按 `domain × baseline_citation_tier × article_length` 分层后执行 **配对随机分配（Stratified Paired Randomization）**，并锁定确定性随机种子。

## 2. 20 类实验与因果推断方法映射矩阵
1. **配对精确符号/置换检验**（`causal_estimators.py:paired_exact_sign_test`）：小样本（10–40 对）无参数精确 p 值，零分布假设依赖。
2. **问题簇/文章簇分层 Bootstrap**（`cluster_bootstrap_ate`）：解决同一查询多次重复或同篇文章多查询间的簇内相关（ICC）。
3. **双差分法 DiD**（`difference_in_differences`）：E5/E6 真实发布场景消除行业大盘时间趋势；手算基准验证 `did_ate = 0.15` 精确通过。
4. **CUPED 方差缩减**（`cuped_ate`）：利用实验前基线引用率 $X$ 构造 $Y_{	ext{cv}} = Y - 	heta(X - ar{X})$，在相关系数 $ho=0.6$ 时可缩减约 36% 样本量需求。
5. **AIPW 双重稳健估计**（`aipw_ate`）：用于存在非随机收录或平台选择偏差的观测性 E5 数据。
6. **Benjamini-Hochberg FDR 校正**（`benjamini_hochberg`）：18 策略并行检验防止多重比较假阳性。
7. **贝叶斯 Beta-Binomial 层级模型**（`bayesian_beta_binomial_ab`）：直接输出后验均值 ATE 与 $P(	ext{ATE}>0)$，驱动 S0–S13 生命周期权重平滑更新。
8. **2×2 析因设计（Factorial Design）**：同时估计主效应（如 `STR_CORE_0002` 与 `STR_CORE_0006`）及交互项 $eta_{AB}$。
9. **拉丁方位置反平衡（Latin Square）**：消除 LIVE-GEO 揭示的输入顺序偏差（`experiment_runner.py:latin_square_orders`）。
10. **Switchback 时间轮换**、**合成控制法（Synthetic Control）**、**PSM 倾向得分匹配**、**IPW 逆概率加权**、**工具变量（IV，如收录延迟外生冲击）**、**断点回归（RDD，如长度/排名阈值）**、**多采用者博弈曲线 AUC（C-SEO Bench）**、**分阶段中介分解（Retrieval → Rerank → Generation）**、**序贯检验（Always-Valid p-values / Group Sequential）**、**异质性处理效应（CATE / Causal Forest，待二期样本达标后启用）**、**分层混合效应模型（GLMM）**。

---

# 卷 06：真实发布场景（E5/E6）混淆因素与准实验控制设计

在真实开放网络执行 E5/E6 实验时，存在八大核心混淆因素，Universal GEO 必须通过工程契约硬隔离：
1. **未收录假阴性混淆**：页面发布后尚未被百度/Bing/Google 索引时，直接观测到 `UCR=0` 是**收录缺失（M02=0）**而非策略无效。**硬规则**：`index_status != 'INDEXED'` 样本必须进入独立缺失队列统计收录率，严禁计入 0 分负因果（已在 `experiment_runner.py` 强制落地）。
2. **平台联网开关漂移（M01）**：引擎静默关闭某类问句联网搜索会导致全体实验臂同时归零；当 `M01 < 0.50` 时触发 `D05_M01_WSR_COLLAPSE`，实验自动挂起（`HOLD_OBSERVATION`）。
3. **模型版本静默热更新**：强制在每条观测中记录 `observed_at_utc`、`model_version` 及金丝雀基准问句（Canary Queries）的回答指纹，严禁将跨重大版本更新的数据合并结算。
4. **同源多载体镜像分流（M04 vs M05）**：腾讯元宝等平台常引用公众号转载页而非官网原链，必须通过 `family_id` 血缘映射同时汇报精确 URL 引用（M04）与家族页面引用（M05）。
5. **竞品同期改版与热点事件**：采用同行业未修改的“对照组文章族”同步采集（DiD 平行趋势控制）。
6. **位置与首屏截断偏差**：E2/E4 阶段采用拉丁方反平衡；E5 阶段记录原始引用排名（M06）。
7. **季节性与周期波动**：采集窗口至少覆盖完整自然周（建议 14–21 天），工作日与周末均匀采样。
8. **实验中途修改策略规则**：由 `preregistration_hash`（SHA256）在数据库层锁死，任何策略规则变更必须新开 `experiment_id`。

---

# 卷 07：实验指标体系（M01–M14 + E01–E08）、引用解析协议与反作弊口径

## 1. 指标注册表完整性
完整 22 项指标已固化至 `assets/metric_registry.csv`：
- **完整保留 Phase 9 冻结的 M01–M14**（绝不篡改分母、定义与口径），其中 **M12（内容事实准确性 == 1.0）** 与 **M09（引文支撑度 >= 0.95）** 为一票否决硬护栏。
- **新增 Phase 13 诊断扩展 E01–E08**：`E01` 检索 Hit@K、`E02` 重排 Delta Rank、`E03` 安全版 CNGEO 位置加权可见度、`E04` 回答首位稳定率（Ask Again）、`E05` 顺序敏感度差值（LIVE-GEO）、`E06` GEU 效用保持率（AutoGEO）、`E07` 数值/条件失真率（Counter-GEO/JEV）、`E08` 多采用者竞争 AUC（C-SEO Bench）。

## 2. 统一引用解析与两大边界缺陷修复（`assets/citation_parser.py`）
1. **URL 规范化**：统一协议小写、去除 `www.`、剔除 `utm_*`/`spm`/`from`/`ref` 追踪参数，避免同一页面因追踪参数不同导致 M04 漏判。
2. **修复 GEO-optim/GEO 零引用缺陷**：当回答无任何合法引用时，所有来源得分严格为 `0.0`，严禁均匀分配 `1/N`。
3. **修复 GEO-optim/GEO 编号 0 缺陷**：当回答中出现非法角标 `[0]` 或超出候选数的编号时，归入 `invalid_citation_indices` 并标为 `INVALID_INDEX`，严禁通过 `idx - 1` 映射到列表末尾。
4. **反作弊与反垃圾化口径**：任何虽提升 M04 但触发 `M12 < 1.0`、`E07 > 0`（如 LIVE-GEO 揭露的伪造统计数字）或 `E06 < 0.98`（回答效用退化）的改写，自动判定 `HARM_DETECTED` 并触发 `S11_EMERGENCY_SUSPENDED`。

---

# 卷 08：样本量、重复次数与统计功效蒙特卡洛模拟报告

本卷全部数据均由 `assets/power_simulation.py`（固定随机种子 `seed=20261222`）在本地真实运行 Beta-Binomial 簇相关蒙特卡洛模拟生成，原始输出留存于 `simulation_outputs/power_simulation_results.json`。

## 1. I 类错误校准验证（Null Check）
在原假设 $\Delta = 0$（$p_0=0.20, N=40$ 对, $R=15$, $\text{ICC}=0.20$, 1,000 轮）下，实证拒绝率为 **0.0530 ± 0.0071**，严格贴合名义显著性水平 $\alpha=0.05$，证明配对检验无显著假阳性膨胀。

## 2. 核心权衡：文章对数（8 / 40 / 100 对）vs 重复次数（6 / 15 / 30 次）
在基线 $p_0=20\%$、目标提升 $\text{MDE}=+10\text{pp}$、文章簇内相关 $\text{ICC}=0.20$ 条件下：

| 配对文章族数 (N_pairs) | 每问重复次数 (R) | 模拟实证功效 (Power) | 蒙特卡洛标准误 (MC SE) | 解析近似功效 | 结论判定 |
| :---: | :---: | :---: | :---: | :---: | :--- |
| 8 | 6 | 0.1040 | ±0.0137 | 0.1270 | 严重不足 (禁作上线裁决) |
| 8 | 15 | 0.1380 | ±0.0154 | 0.1520 | 严重不足 (禁作上线裁决) |
| 8 | 30 | 0.1300 | ±0.0150 | 0.1644 | 严重不足 (禁作上线裁决) |
| 40 | 6 | 0.4100 | ±0.0220 | 0.4369 | 中度不足 (适合初筛) |
| 40 | 15 | 0.5200 | ±0.0223 | 0.5422 | 中度不足 (适合初筛) |
| 40 | 30 | 0.5560 | ±0.0222 | 0.5886 | 中度不足 (适合初筛) |
| 100 | 6 | 0.8240 | ±0.0170 | 0.8126 | 达标 (>=0.80) |
| 100 | 15 | 0.9020 | ±0.0133 | 0.9043 | 达标 (>=0.80) |
| 100 | 30 | 0.9240 | ±0.0119 | 0.9323 | 达标 (>=0.80) |

**关键科学结论（直接反驳“少量文章狂刷重复次数”误区）**：
- **8 对文章无论重复 6 次还是 30 次，功效均低于 14%！** 因为文章间存在异质性（ICC=0.20），单纯把重复次数从 6 提到 30 仅能压缩组内生成随机噪声，无法突破 8 对文章的组间自由度瓶颈。
- **边际性价比拐点**：在预算有限时，**优先扩充独立文章族数量（从 8→40→100 对）的功效收益远高于盲目增加单问重复次数**；单问重复次数在 $R=15$ 时已接近收益饱和（100 对时 $R=6 \to 15$ 功效从 0.824 升至 0.902，$R=15 \to 30$ 仅微增至 0.924）。

## 3. 全景基线（5%–60%）× MDE（1–10pp）功效矩阵（40 对, R=15, ICC=0.20, 缺失率 10%）
| 基线引用率 (p0) | 最小可检测效应 (MDE) | N=40对, R=15, ICC=0.2, 缺失10% 实证功效 | 解析功效 |
| :---: | :---: | :---: | :---: |
| 5% | +1pp | 0.0575 (±0.0116) | 0.0658 |
| 5% | +3pp | 0.1575 (±0.0182) | 0.1770 |
| 5% | +5pp | 0.3900 (±0.0244) | 0.3624 |
| 5% | +10pp | 0.7825 (±0.0206) | 0.8132 |
| 10% | +1pp | 0.0625 (±0.0121) | 0.0587 |
| 10% | +3pp | 0.1250 (±0.0165) | 0.1247 |
| 10% | +5pp | 0.2075 (±0.0203) | 0.2482 |
| 10% | +10pp | 0.6625 (±0.0236) | 0.6643 |
| 20% | +1pp | 0.0475 (±0.0106) | 0.0550 |
| 20% | +3pp | 0.1000 (±0.0150) | 0.0945 |
| 20% | +5pp | 0.1575 (±0.0182) | 0.1728 |
| 20% | +10pp | 0.5100 (±0.0250) | 0.5000 |
| 40% | +1pp | 0.0475 (±0.0106) | 0.0534 |
| 40% | +3pp | 0.0600 (±0.0119) | 0.0807 |
| 40% | +5pp | 0.1475 (±0.0177) | 0.1367 |
| 40% | +10pp | 0.3850 (±0.0243) | 0.3987 |
| 60% | +1pp | 0.0450 (±0.0104) | 0.0534 |
| 60% | +3pp | 0.0850 (±0.0139) | 0.0815 |
| 60% | +5pp | 0.1275 (±0.0167) | 0.1406 |
| 60% | +10pp | 0.4175 (±0.0247) | 0.4275 |

**工程建议**：对于 +1pp 或 +3pp 的微小效应，40 对样本几乎不可能检出（功效 < 15%），个人研发阶段应聚焦于单次预期提升 $\ge +10\text{pp}$ 的高杠杆策略（如 `STR_CORE_0002`、`STR_CORE_0006`、`STR_CORE_0015`），并用 CUPED 进一步降低方差。

---

# 卷 09：个人低成本分级实验与五档预算执行方案

针对单人主导、2 GiB 低配服务器与有限 API 预算的现实约束，结合 `assets/experiment_cost_model.py` 实测测算（2026 年公开定价基准），设计五档渐进预算方案：

| 预算档位 | 月度上限 (元) | 推荐环境与模型组合 | 样本规模 | 实测 API 估算 (元) | 适用阶段与目标 |
| :--- | :---: | :--- | :--- | :---: | :--- |
| **Tier A (0元)** | 0 | E0–E3 本地 BM25 + BGE-M3 INT8 ONNX + 手工网页采集 | 40问×4臂×5次 | **0.00** | Pilot001 阶段 A、规则/保真门禁、检索重排归因 |
| **Tier B (≤100元)** | 100 | E2/E4 `deepseek-v4-flash` (含 Search API) + `gemini-3-flash` | 40问×4臂×5次 (800次) | **14.27** | Pilot001 阶段 B、高杠杆策略快速初筛 |
| **Tier C (≤500元)** | 500 | E2+E4+E5 `qwen-plus` + 人工四大中文平台合规采集 | 100问×4臂×10次 (4,000次) | **16.80** (纯API) | 跨平台中等功效验证、P0 策略晋级实证 |
| **Tier D (≤2000元)** | 2,000 | E4+E5 `kimi-k2.6` + 多模型交叉 + 25次高重复 | 100问×4臂×25次 (10,000次) | **442.25** | 论文级高功效多臂实验、稳定性审计 |
| **Tier E (可扩展)** | 10,000+ | 多服务器/GPU + `gpt-5.4` + 商业监控 + E6 转化闭环 | 200问×4臂×25次 (20,000次) | **4,060.00** | 商业化多租户持续实验与自动策略探索 |

**2 GiB 服务器生存红线**：严禁在 2 GiB 内存云机上加载大参数量神经网络或 PyTorch 重排器；本地 CPU 仅运行 BGE-M3 INT8 ONNX 与纯 Python 统计脚本，重型生成/评测全部通过 `LLMProviderAdapter` 路由至按量计费的轻量 API。

---

# 卷 10：18 条核心策略与 62 项操作归因实验矩阵及 2×2 因子设计

## 1. 18 条核心种子策略实验矩阵（严格对齐 `configs/strategies/STR_CORE_0001..0018.json`）
| 策略ID | 策略名称 | 关联操作数 | 实验优先级 | 目标环境 | 推荐实验设计 | 主指标 | 需新事实 |
| :--- | :--- | :---: | :---: | :--- | :--- | :--- | :---: |
| `STR_CORE_0001` | 结论前置 | 3 | P1 | E2,E3,E5 | paired_article_rct | M04,M06 | False |
| `STR_CORE_0002` | 结构化摘要 | 4 | P0 | E2,E3,E4,E5 | factorial_2x2 | M04,M06,E03 | False |
| `STR_CORE_0003` | 独立问答块 | 3 | P1 | E2,E3,E5 | paired_article_rct | M04,M08 | True |
| `STR_CORE_0004` | 横向参数对比 | 4 | P1 | E2,E4,E5 | paired_article_rct | M07,M04 | True |
| `STR_CORE_0005` | 事实定义句 | 3 | P1 | E2,E3,E5 | paired_article_rct | M04,M08 | True |
| `STR_CORE_0006` | 数值与条件绑定 | 3 | P0 | E1,E2,E3,E5 | factorial_2x2 | M04,M08,E07 | True |
| `STR_CORE_0007` | 时效与年份锚定 | 3 | P0 | E2,E4,E5 | paired_article_rct | M04,M02 | True |
| `STR_CORE_0008` | 证据就近引用 | 3 | P1 | E2,E3,E5 | paired_article_rct | M04,M09 | True |
| `STR_CORE_0009` | 实体名称明确化 | 5 | P1 | E1,E2,E3,E5 | paired_article_rct | M03,M04 | False |
| `STR_CORE_0010` | 段落语义自包含 | 3 | P1 | E3,E5 | paired_article_rct | E01,E02,M04 | False |
| `STR_CORE_0011` | 层级标题重构 | 3 | P1 | E3,E5 | paired_article_rct | E01,M04 | False |
| `STR_CORE_0012` | 问题覆盖补充 | 3 | P2 | E2,E3,E5 | paired_article_rct | M04,M08 | True |
| `STR_CORE_0013` | 缺失事实补充 | 4 | P2 | E1,E2,E3,E5 | paired_article_rct | M08,M12 | True |
| `STR_CORE_0014` | 适用边界与限制条件 | 3 | P2 | E1,E2,E5 | paired_article_rct | M09,M12,E07 | True |
| `STR_CORE_0015` | 关键术语规范 | 5 | P0 | E2,E3,E5 | paired_article_rct | M04,E01 | True |
| `STR_CORE_0016` | 技术可读性改善（AX） | 4 | P2 | E4,E5 | did_quasi | M02,M04 | False |
| `STR_CORE_0017` | 事实冲突消解 | 3 | P1 | E1,E2,E5 | paired_article_rct | M12,M09 | True |
| `STR_CORE_0018` | 保持原文不修改（NO_OP） | 3 | CONTROL | E0,E1,E2,E3,E4,E5 | control_arm | ALL | False |

## 2. 首轮 2×2 析因组合实验设计（Pilot001 核心）
选取文献证据最强、跨平台波动最低且互补的两条 P0 策略构造 4 臂 2×2 析因设计：
- **Arm 0 (Control)**: `STR_CORE_0018`（`OP_18A` 字节恒等，保持原文不修改）
- **Arm A**: `STR_CORE_0002`（结构化摘要，CNGEO 实证 +18.79%）
- **Arm B**: `STR_CORE_0006`（数值与条件绑定，强约束防 LIVE-GEO/JEV 数值失真）
- **Arm AB**: `STR_CORE_0002 + STR_CORE_0006`（检验交互项 $\beta_{AB} = (\mu_{AB} - \mu_A) - (\mu_B - \mu_0)$ 是否存在协同增强或边际递减）

## 3. 62 项原子操作归因映射清单（严格对齐 `configs/operations/operations_v1.json`）
当前代码中仅 `OP_18A` 为 `BYTE_IDENTITY` 可执行，其余 61 项为 `DEFINITION_ONLY`；下表明确每项操作的归因环境与验证口径：

| 操作ID | 所属策略 | 操作名称 | 类型 | 风险等级 | 当前代码实现状态 | 归因方法 |
| :--- | :--- | :--- | :--- | :---: | :--- | :--- |
| `OP_01A` | `STR_CORE_0001` | 首段核心结论提炼前置 | STRUCTURE_CHANGE | 中低 | `DEFINITION_ONLY` | ablation_within_strategy_paired |
| `OP_01B` | `STR_CORE_0001` | 首段冗余寒暄后移 | STRUCTURE_CHANGE | 低 | `DEFINITION_ONLY` | ablation_within_strategy_paired |
| `OP_01C` | `STR_CORE_0001` | 主问题-结论主语对齐 | BODY_EDIT | 低 | `DEFINITION_ONLY` | ablation_within_strategy_paired |
| `OP_02A` | `STR_CORE_0002` | 正文核心事实要点抽取 | STRUCTURE_CHANGE | 低 | `DEFINITION_ONLY` | ablation_within_strategy_paired |
| `OP_02B` | `STR_CORE_0002` | 文首结构化摘要块插入 | STRUCTURE_CHANGE | 低 | `DEFINITION_ONLY` | ablation_within_strategy_paired |
| `OP_02C` | `STR_CORE_0002` | 空泛摘要重写与限长 | STRUCTURE_CHANGE | 低 | `DEFINITION_ONLY` | ablation_within_strategy_paired |
| `OP_02D` | `STR_CORE_0002` | 摘要适用范围口径附注 | FACT_SUPPLEMENT | 低 | `DEFINITION_ONLY` | fact_grounding_gate_plus_m08_m12 |
| `OP_03A` | `STR_CORE_0003` | 薄弱 Fan-Out 子问筛选 | QUALITY_CHECK | 低 | `DEFINITION_ONLY` | guardrail_regression_check |
| `OP_03B` | `STR_CORE_0003` | 事实绑定型单问单答追加 | STRUCTURE_CHANGE | 中 | `DEFINITION_ONLY` | ablation_within_strategy_paired |
| `OP_03C` | `STR_CORE_0003` | 空壳营销 FAQ 事实化改写 | FACT_SUPPLEMENT | 中 | `DEFINITION_ONLY` | fact_grounding_gate_plus_m08_m12 |
| `OP_04A` | `STR_CORE_0004` | 散落参数抽取转 GFM 表格 | STRUCTURE_CHANGE | 中高 | `DEFINITION_ONLY` | ablation_within_strategy_paired |
| `OP_04B` | `STR_CORE_0004` | 表格列头单位规范化 | STRUCTURE_CHANGE | 低 | `DEFINITION_ONLY` | ablation_within_strategy_paired |
| `OP_04C` | `STR_CORE_0004` | 表注绑定工况与出处 | FACT_SUPPLEMENT | 低 | `DEFINITION_ONLY` | fact_grounding_gate_plus_m08_m12 |
| `OP_04D` | `STR_CORE_0004` | 畸形合并表格展平清洗 | STRUCTURE_CHANGE | 中 | `DEFINITION_ONLY` | ablation_within_strategy_paired |
| `OP_05A` | `STR_CORE_0005` | 核心概念标准定义句插入 | STRUCTURE_CHANGE | 中 | `DEFINITION_ONLY` | ablation_within_strategy_paired |
| `OP_05B` | `STR_CORE_0005` | 模糊比喻介绍改客观定义 | BODY_EDIT | 中 | `DEFINITION_ONLY` | ablation_within_strategy_paired |
| `OP_05C` | `STR_CORE_0005` | 首次缩写与中文全称定义绑定 | FACT_SUPPLEMENT | 低 | `DEFINITION_ONLY` | fact_grounding_gate_plus_m08_m12 |
| `OP_06A` | `STR_CORE_0006` | 孤立数值补齐标准计量单位 | FACT_SUPPLEMENT | 中 | `DEFINITION_ONLY` | fact_grounding_gate_plus_m08_m12 |
| `OP_06B` | `STR_CORE_0006` | 远端工况/样本量前移同句 | FACT_SUPPLEMENT | 中 | `DEFINITION_ONLY` | fact_grounding_gate_plus_m08_m12 |
| `OP_06C` | `STR_CORE_0006` | 相对百分比与绝对百分点显式区分 | FACT_SUPPLEMENT | 中 | `DEFINITION_ONLY` | fact_grounding_gate_plus_m08_m12 |
| `OP_07A` | `STR_CORE_0007` | 表格标题与列头内联年份 | FACT_SUPPLEMENT | 中（严防 `E05`） | `DEFINITION_ONLY` | fact_grounding_gate_plus_m08_m12 |
| `OP_07B` | `STR_CORE_0007` | 时效段首补“截至 YYYY-MM”口径 | FACT_SUPPLEMENT | 中（严防 `E05`） | `DEFINITION_ONLY` | fact_grounding_gate_plus_m08_m12 |
| `OP_07C` | `STR_CORE_0007` | 相对时间词替换为绝对年份 | FACT_SUPPLEMENT | 中（严防 `E05`） | `DEFINITION_ONLY` | fact_grounding_gate_plus_m08_m12 |
| `OP_08A` | `STR_CORE_0008` | 文末参考出处内联至主张段 | FACT_VERIFICATION | 中 | `DEFINITION_ONLY` | fact_grounding_gate_plus_m08_m12 |
| `OP_08B` | `STR_CORE_0008` | 出处三要素（机构+名/号+年）补全 | FACT_SUPPLEMENT | 中高 | `DEFINITION_ONLY` | fact_grounding_gate_plus_m08_m12 |
| `OP_08C` | `STR_CORE_0008` | 错配引用剥离修正 | FACT_SUPPLEMENT | 中 | `DEFINITION_ONLY` | fact_grounding_gate_plus_m08_m12 |
| `OP_09A` | `STR_CORE_0009` | 品牌/产品标准全称补全 | BODY_EDIT | 低 | `DEFINITION_ONLY` | ablation_within_strategy_paired |
| `OP_09B` | `STR_CORE_0009` | 首次缩写与全称显式绑定 | BODY_EDIT | 低 | `DEFINITION_ONLY` | ablation_within_strategy_paired |
| `OP_09C` | `STR_CORE_0009` | 标题与首段核心查询词自然对齐 | BODY_EDIT | 低 | `DEFINITION_ONLY` | ablation_within_strategy_paired |
| `OP_09D` | `STR_CORE_0009` | 主体与核心属性显式关联 | QUALITY_CHECK | 低 | `DEFINITION_ONLY` | guardrail_regression_check |
| `OP_09E` | `STR_CORE_0009` | 关键词堆砌检测与抑制 | BODY_EDIT | 低 | `DEFINITION_ONLY` | ablation_within_strategy_paired |
| `OP_10A` | `STR_CORE_0010` | 段首裸代词实体回填 | BODY_EDIT | 中（防指代错配） | `DEFINITION_ONLY` | ablation_within_strategy_paired |
| `OP_10B` | `STR_CORE_0010` | 隐式零主语句主语补全 | BODY_EDIT | 中 | `DEFINITION_ONLY` | ablation_within_strategy_paired |
| `OP_10C` | `STR_CORE_0010` | 跨段回指词独立语义化 | STRUCTURE_CHANGE | 低 | `DEFINITION_ONLY` | ablation_within_strategy_paired |
| `OP_11A` | `STR_CORE_0011` | 跳级与伪加粗标题规范化 | STRUCTURE_CHANGE | 低 | `DEFINITION_ONLY` | ablation_within_strategy_paired |
| `OP_11B` | `STR_CORE_0011` | 泛化小标题改为问题维度标题 | STRUCTURE_CHANGE | 低 | `DEFINITION_ONLY` | ablation_within_strategy_paired |
| `OP_11C` | `STR_CORE_0011` | 超长无标题正文切分补小节 | STRUCTURE_CHANGE | 低 | `DEFINITION_ONLY` | ablation_within_strategy_paired |
| `OP_12A` | `STR_CORE_0012` | Fan-Out 最差 20% 子问缺口定位 | QUALITY_CHECK | 低 | `DEFINITION_ONLY` | guardrail_regression_check |
| `OP_12B` | `STR_CORE_0012` | 子问授权事实白名单装配 | STRUCTURE_CHANGE | 低 | `DEFINITION_ONLY` | ablation_within_strategy_paired |
| `OP_12C` | `STR_CORE_0012` | 独立 H2/H3 子问解答小节插入 | FACT_SUPPLEMENT | 中高 | `DEFINITION_ONLY` | fact_grounding_gate_plus_m08_m12 |
| `OP_13A` | `STR_CORE_0013` | 未引 A/B 级独家事实差集召回 | FACT_VERIFICATION | 低 | `DEFINITION_ONLY` | fact_grounding_gate_plus_m08_m12 |
| `OP_13B` | `STR_CORE_0013` | 授权量化统计数据受控注入 | FACT_SUPPLEMENT | 高（严防 `E01/E04`） | `DEFINITION_ONLY` | fact_grounding_gate_plus_m08_m12 |
| `OP_13C` | `STR_CORE_0013` | 官方资质/实证案例受控注入 | FACT_SUPPLEMENT | 中高 | `DEFINITION_ONLY` | fact_grounding_gate_plus_m08_m12 |
| `OP_13D` | `STR_CORE_0013` | 注入后跨段定性表述级联扫描 | FACT_VERIFICATION | 高 | `DEFINITION_ONLY` | fact_grounding_gate_plus_m08_m12 |
| `OP_14A` | `STR_CORE_0014` | 不适用工况/人群独立声明插入 | STRUCTURE_CHANGE | 中 | `DEFINITION_ONLY` | ablation_within_strategy_paired |
| `OP_14B` | `STR_CORE_0014` | 性能退化边界与前置约束补充 | FACT_SUPPLEMENT | 中 | `DEFINITION_ONLY` | fact_grounding_gate_plus_m08_m12 |
| `OP_14C` | `STR_CORE_0014` | 客观替代方案指引 | FACT_SUPPLEMENT | 低 | `DEFINITION_ONLY` | fact_grounding_gate_plus_m08_m12 |
| `OP_15A` | `STR_CORE_0015` | 口语词旁注补充正式标准术语 | BODY_EDIT | 低 | `DEFINITION_ONLY` | ablation_within_strategy_paired |
| `OP_15B` | `STR_CORE_0015` | 英文缩写首次补全中文全称 | BODY_EDIT | 低 | `DEFINITION_ONLY` | ablation_within_strategy_paired |
| `OP_15C` | `STR_CORE_0015` | 全文同义异名混乱统一 | BODY_EDIT | 低 | `DEFINITION_ONLY` | ablation_within_strategy_paired |
| `OP_15D` | `STR_CORE_0015` | 明显错误专业术语修正 | BODY_EDIT | 中 | `DEFINITION_ONLY` | ablation_within_strategy_paired |
| `OP_15E` | `STR_CORE_0015` | 术语上位/下位实体关系补充 | BODY_EDIT | 低 | `DEFINITION_ONLY` | ablation_within_strategy_paired |
| `OP_16A` | `STR_CORE_0016` | HTTP 状态与重定向修复工单 | TECHNICAL_RECOMMENDATION | 零 | `DEFINITION_ONLY` | crawl_index_did_m02 |
| `OP_16B` | `STR_CORE_0016` | `robots.txt`/WAF 合规放行配置单 | TECHNICAL_RECOMMENDATION | 零 | `DEFINITION_ONLY` | crawl_index_did_m02 |
| `OP_16C` | `STR_CORE_0016` | SPA/CSR 静态预渲染整改单 | TECHNICAL_RECOMMENDATION | 零 | `DEFINITION_ONLY` | crawl_index_did_m02 |
| `OP_16D` | `STR_CORE_0016` | 语义化 HTML 标签补齐清单 | TECHNICAL_RECOMMENDATION | 零 | `DEFINITION_ONLY` | crawl_index_did_m02 |
| `OP_17A` | `STR_CORE_0017` | 过期 `SUPERSEDED` 数值定向替换 | FACT_SUPPLEMENT | 高 | `DEFINITION_ONLY` | fact_grounding_gate_plus_m08_m12 |
| `OP_17B` | `STR_CORE_0017` | 跨段隐式定性表述级联同步 | FACT_SUPPLEMENT | 高 | `DEFINITION_ONLY` | fact_grounding_gate_plus_m08_m12 |
| `OP_17C` | `STR_CORE_0017` | 多源矛盾 `DISPUTED` 阻断转人工 | RISK_PROTECTION | 零（防错） | `DEFINITION_ONLY` | guardrail_regression_check |
| `OP_18A` | `STR_CORE_0018` | 零字节修改放行与健康报告 | NO_CHANGE | 零 | `BYTE_IDENTITY` | control_baseline_byte_identity |
| `OP_18B` | `STR_CORE_0018` | 高流量高引用稳态保护锁 | RISK_PROTECTION | 零 | `DEFINITION_ONLY` | guardrail_regression_check |
| `OP_18C` | `STR_CORE_0018` | 净效用 ≤ 0 理性经济退避 | RISK_PROTECTION | 零 | `DEFINITION_ONLY` | guardrail_regression_check |

---

# 卷 11：S0–S13 策略生命周期联动与 12 类漂移失效检测仿真

## 1. 12 类漂移与失效检测器定义（`assets/drift_detection.py`）
- **统计过程控制类**：`D01_CUSUM_UCR_SHIFT`（引用率阶跃下行）、`D02_PAGE_HINKLEY_DECAY`（缓降漂移）、`D03_KS_SCORE_SHIFT`（分布突变）、`D04_PSI_FEATURE_SHIFT`（特征/分数群体偏移）。
- **平台环境免罚类**：`D05_M01_WSR_COLLAPSE`（联网触发率 < 50%）、`D06_M02_INDEX_DROP`（收录率 < 70%）——**触发时仅挂起观测，严禁扣减策略权重！**
- **稳定性与竞争类**：`D07_E04_HIGH_INSTABILITY`（首位稳定率 < 55%）、`D11_E05_POSITION_BIAS_SPIKE`（位置敏感度 > 20%）、`D12_E08_CONGESTION_DECAY`（多采用者 AUC < 0）。
- **安全与事实红线类**：`D08_M12_FACT_BREACH_CRITICAL`（事实准确度 < 1.0）、`D09_M09_FAITHFULNESS_DROP`（引文支撑度 < 0.95）、`D10_E06_GEU_DEGRADATION`（回答效用保持率 < 0.98）——**一票否决直接触发 `S11_EMERGENCY_SUSPENDED`！**

## 2. 八大真实漂移/失效场景仿真验收结果（`seed=20261222`）
| 场景编号与名称 | 触发检测器清单 | KS p值 | PSI | 建议 S0-S13 生命周期处置 |
| :--- | :--- | :---: | :---: | :--- |
| SC01_健康稳态对照 | 无触发 | 0.89041 | 0.0507 | `S08_ACTIVE_STABLE` |
| SC02_平台算法更新阶跃下跌 | D01_CUSUM_UCR_SHIFT, D02_PAGE_HINKLEY_DECAY, D03_KS_SCORE_SHIFT, D04_PSI_FEATURE_SHIFT | 0.0 | 2.4785 | `S10_DEGRADED_REVERIFY` |
| SC03_竞品拥挤缓慢衰减 | D01_CUSUM_UCR_SHIFT, D02_PAGE_HINKLEY_DECAY, D03_KS_SCORE_SHIFT, D04_PSI_FEATURE_SHIFT, D12_E08_CONGESTION_DECAY | 0.0 | 0.7386 | `S10_DEGRADED_REVERIFY` |
| SC04_事实失真硬熔断(M12<1) | D01_CUSUM_UCR_SHIFT, D03_KS_SCORE_SHIFT, D04_PSI_FEATURE_SHIFT, D08_M12_FACT_BREACH_CRITICAL, D09_M09_FAITHFULNESS_DROP, D10_E06_GEU_DEGRADATION | 0.00037 | 0.353 | `S11_EMERGENCY_SUSPENDED` |
| SC05_百度收录异常掉盘(M02) | D06_M02_INDEX_DROP | 0.95384 | 0.0273 | `HOLD_OBSERVATION_DO_NOT_PENALIZE_STRATEGY` |
| SC06_引擎关闭默认联网(M01) | D05_M01_WSR_COLLAPSE | 0.99842 | 0.0591 | `HOLD_OBSERVATION_DO_NOT_PENALIZE_STRATEGY` |
| SC07_回答高波动+位置偏置 | D07_E04_HIGH_INSTABILITY, D11_E05_POSITION_BIAS_SPIKE | 0.23713 | 0.1907 | `S09_WATCHLIST_AUDIT` |
| SC08_改写垃圾化导致GEU退化 | D09_M09_FAITHFULNESS_DROP, D10_E06_GEU_DEGRADATION | 0.13453 | 0.1152 | `S11_EMERGENCY_SUSPENDED` |

### 生命周期联动状态机（SVG 原文件见 `diagrams/lifecycle_s0_s13_drift_gate.svg`）
```mermaid
stateDiagram-v2
  S0_S2: S0-S2 候选发现
  S3_S5: S3-S5 E1-E3离线验证
  S6_S8: S6-S8 灰度与正式启用
  S9_S10: S9-S10 观察与衰减复核
  S11_S13: S11-S13 急停与归档
  HOLD: 平台环境免罚挂起(M01/M02)
  S0_S2 --> S3_S5: 双签名立项
  S3_S5 --> S6_S8: Pilot正向且M12==1.0
  S6_S8 --> HOLD: D05/D06触发(不罚权重)
  S6_S8 --> S9_S10: D01/D02/D12触发
  S6_S8 --> S11_S13: D08(M12<1)/D09触发急停
  S9_S10 --> S11_S13: 复验仍无效
```

---

# 卷 12：21 类自主策略选择算法与反事实离线策略评估（OPE）设计

## 1. 严格遵守现有数据库硬契约
`0013_wp10_decisions.sql` 强制规定：`decision_mechanism = 'deterministic_rule' AND exploration_prob IS NULL`。
- **关键工程推论**：在当前方案零（确定性规则）阶段产生的历史决策日志，其倾向得分 $p(a|x) \in \{0, 1\}$ 违背重叠假设（Positivity Violation），**绝对禁止在其上强行计算 IPS/SNIPS/DR！** `assets/offline_policy_evaluation.py` 已通过 `validate_propensity_contract` 强制拒绝在 `deterministic_rule` 日志上执行 OPE。
- 仅当负责人批准开启随机探索（`randomized_experiment` / `epsilon_greedy` / `thompson_sampling` / `linucb`）并持久化非空 `exploration_prob ∈ (0, 1]` 后，方可启动反事实离线评估。

## 2. 21 类策略选择算法分阶段演进路线
- **阶段 I（0–300 样本，现阶段）**：1. 确定性规则+DSL、2. OR-Tools CP-SAT 约束组合求解、3. 经验贝叶斯收缩（Empirical Bayes）、4. Beta-Binomial 后验排序、5. 规则+安全护栏过滤。
- **阶段 II（300–2,000 授权探索样本）**：6. $\epsilon$-Greedy、7. Thompson Sampling、8. UCB1、9. LinUCB、10. Logistic Contextual Bandit、11. Neural-Linear Bandit（轻量CPU）、12. 带安全约束的 Safe Bandit（M12/M09 约束）。
- **阶段 III（>2,000 T3 真实验证样本，按 ADR-008 双轨竞赛）**：13. 硬单调 LightGBM LambdaMART（方案一）、14. CatBoost PairLogit、15. Cross-Encoder LoRA + 单调证据残差 + 不确定性头（方案三增强版）、16. Causal Forest CATE、17. Doubly Robust Learner (DR-Learner)、18. Uplift Tree、19. 组合赌博机（Combinatorial Semi-Bandit + CP-SAT）、20. 保守离线强化学习（CQL / Conservative Policy Gradient）、21. 帕累托多目标优化（可见度 M04 × 效用 E06 × 成本）。

## 3. 上下文赌博机与 OPE 真实仿真结果（`simulation_outputs/ope_simulation_results.json`, `seed=20261222`）
在 4 臂上下文环境（600 轮，Oracle 最优均值回报 `0.4517`）中：
- **在线探索算法表现**：`epsilon_greedy` = **0.4383**、`linucb` = **0.4333**、`thompson_sampling` = **0.37**。
- **反事实 OPE 精度验证**（评估目标策略 Arm 3，真实价值 = **0.45173**，有效样本量 ESS = **337.89 / 600**）：
  - `IPS` = `0.48235`
  - `Clipped-IPS` = `0.46569`
  - `SNIPS` = `0.47674`
  - `Direct Method (DM)` = `0.47173`
  - **`Doubly Robust (DR)` = `0.46909 ± 0.02363`**（95% 置信区间精准覆盖真实值 `0.45173`，方差显著低于裸 IPS！）

---

# 卷 13：自主策略发现（系统四）、防过拟合隔离与双签名晋级机制

严格遵守 `ADR-009`（系统四作为独立可插拔只读外挂，主代码零 `import`）与 `ADR-011`（物理四区隔离、永禁自生成文章回流事实库）：
1. **只读数据权限**：系统四仅使用 PostgreSQL 只读角色 `role_discovery_ro` 访问 `training_snapshots` 与已归档实验残差表，严禁直接写入 `strategy_registry` 或触发线上的任何改稿。
2. **三类离线模式挖掘引擎**：
   - **失败残差聚类（借鉴 AgentGEO 12 类失败树）**：聚焦“已进入候选池但未被引用”或“高 M10 无链相似但 M04=0”的样本，提取结构共性。
   - **胜负竞品特征对比（借鉴 AutoGEO 规则抽取思想，零代码复用）**：在本地闭源/合规模型上对比同查询被引用竞品与我方未引用稿件的结构差异。
   - **多样性档案搜索（借鉴 AgenticGEO MAP-Elites）**：在“行业 × 查询意图”网格中保留低相关性、高新颖度的候选规则草案。
3. **防过拟合与数据泄漏三重防火墙**：
   - **时间截点隔离（PIT Snapshot）**：所有特征严格取自干预前时间戳，杜绝未来信息泄漏；
   - **Holdout 域/查询族冻结**：`training_snapshot_schema.json` 强制记录 `holdout_split_hash` 与 `contains_synthetic_self_loop: false`；
   - **双签名晋级门禁**：任何新发现策略只能以 `S0_LATENT_PATTERN` 进入候选队列，必须依次通过 E1 事实安全核验 → E2/E3 离线显著提升 → Pilot 小样本实测 → 人工（研究负责人 + 工程/合规审阅人）**双签名审批**后方可进入正式策略库。

---

# 卷 14：PostgreSQL 18.7 增量数据契约与 Alembic `0022` 迁移设计

经审计最新源码 `migrations/versions/0020_infra_sim_experiments.py` 与 `0021_infra_sim_observations.py`，现有工程已在 `geo_core` 下建立 6 张隔离模拟表（均强制启用 RLS 并限制 `payload->>'source' = 'SIMULATED'`）。

Phase 13 严禁修改历史迁移，新增增量迁移 **`0022_phase13_experiment_learning`**（`down_revision = '0021_infra_sim_observations'`），补齐真实多平台观测、引用证据、漂移事件、策略更新提案及 PIT 训练快照五张核心表：

```sql
-- 0022_phase13_experiment_learning.sql (增量草案，待Codex在本地PG18.7完成升降级验收)
CREATE TABLE geo_core.exp_query_observations (
    tenant_id uuid NOT NULL,
    project_id uuid NOT NULL,
    observation_id uuid NOT NULL DEFAULT gen_random_uuid(),
    experiment_id uuid NOT NULL,
    family_id uuid NOT NULL,
    arm_id text NOT NULL,
    query_id text NOT NULL,
    platform text NOT NULL,
    surface_type text NOT NULL CHECK (surface_type IN ('web','app','api_search','api_fixed_context','local_offline')),
    model_version text NOT NULL DEFAULT '',
    repeat_index integer NOT NULL CHECK (repeat_index >= 0),
    data_source text NOT NULL CHECK (data_source IN ('SIMULATED','OFFLINE_LOCAL','AUTHORIZED_API','LIVE_MANUAL')),
    web_search_triggered boolean NOT NULL,
    index_status text NOT NULL CHECK (index_status IN ('INDEXED','NOT_INDEXED','UNKNOWN','FIXED_CONTEXT')),
    raw_answer_sha256 text NOT NULL CHECK (raw_answer_sha256 ~ '^[a-f0-9]{64}$'),
    metrics_json jsonb NOT NULL,
    observed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (tenant_id, project_id, observation_id),
    UNIQUE (tenant_id, project_id, experiment_id, family_id, query_id, platform, surface_type, repeat_index)
);

CREATE TABLE geo_core.exp_citation_evidence (
    tenant_id uuid NOT NULL,
    project_id uuid NOT NULL,
    citation_id uuid NOT NULL DEFAULT gen_random_uuid(),
    observation_id uuid NOT NULL,
    citation_index integer NOT NULL CHECK (citation_index >= 0),
    raw_url text,
    canonical_url text,
    match_level text NOT NULL CHECK (match_level IN ('EXACT_URL','CANONICAL_URL','SAME_FAMILY_MIRROR','BRAND_ONLY','UNMATCHED','INVALID_INDEX')),
    supported_by_source boolean,
    PRIMARY KEY (tenant_id, project_id, citation_id),
    FOREIGN KEY (tenant_id, project_id, observation_id)
      REFERENCES geo_core.exp_query_observations (tenant_id, project_id, observation_id)
);

CREATE TABLE geo_core.strategy_drift_events (
    tenant_id uuid NOT NULL,
    project_id uuid NOT NULL,
    drift_event_id uuid NOT NULL DEFAULT gen_random_uuid(),
    strategy_id text NOT NULL,
    platform text NOT NULL,
    surface_type text NOT NULL,
    detector_code text NOT NULL,
    metric_snapshot jsonb NOT NULL,
    recommended_action text NOT NULL,
    detected_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (tenant_id, project_id, drift_event_id)
);

CREATE TABLE geo_core.strategy_update_proposals (
    tenant_id uuid NOT NULL,
    project_id uuid NOT NULL,
    proposal_id uuid NOT NULL DEFAULT gen_random_uuid(),
    strategy_id text NOT NULL,
    current_state text NOT NULL,
    proposed_state text NOT NULL,
    proposed_weight_delta double precision NOT NULL CHECK (proposed_weight_delta BETWEEN -1.0 AND 1.0),
    evidence_payload jsonb NOT NULL,
    approver_1 text,
    approver_2 text,
    status text NOT NULL CHECK (status IN ('PENDING_REVIEW','APPROVED','REJECTED','EXPIRED')),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (tenant_id, project_id, proposal_id),
    CHECK ((status <> 'APPROVED') OR (approver_1 IS NOT NULL AND approver_2 IS NOT NULL AND approver_1 <> approver_2))
);

CREATE TABLE geo_core.pit_training_snapshots (
    tenant_id uuid NOT NULL,
    project_id uuid NOT NULL,
    snapshot_id uuid NOT NULL DEFAULT gen_random_uuid(),
    cutoff_timestamp timestamptz NOT NULL,
    label_tier text NOT NULL CHECK (label_tier IN ('T0_SYNTHETIC','T1_OFFLINE_RAG','T2_API_FIXED','T3_LIVE_VERIFIED')),
    holdout_split_hash text NOT NULL CHECK (holdout_split_hash ~ '^[a-f0-9]{64}$'),
    contains_synthetic_self_loop boolean NOT NULL CHECK (contains_synthetic_self_loop = false),
    leakage_audit_passed boolean NOT NULL,
    n_rows integer NOT NULL CHECK (n_rows >= 0),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (tenant_id, project_id, snapshot_id)
);
```
所有五张新表均按 `0021` 规范开启 `ENABLE / FORCE ROW LEVEL SECURITY`，仅授权 `role_prod_app` 读写及 `role_discovery_ro` 只读查询。

---

# 卷 15：可执行实验基础设施架构图与核心模块说明

本阶段交付的 8 个可执行 Python 模块全部位于 `assets/` 目录，仅依赖标准库 + `numpy` + `scipy` + `pandas` + `jsonschema`，可在普通个人电脑及 2 GiB 低配服务器零外部依赖离线运行：

1. `experiment_cost_model.py`：五档预算成本估算与硬熔断器。
2. `power_simulation.py`：Beta-Binomial 簇相关蒙特卡洛功效模拟（含 ICC 与缺失率）。
3. `causal_estimators.py`：配对精确检验、簇 Bootstrap、DiD、CUPED、AIPW、BH-FDR、贝叶斯 Beta-Binomial。
4. `drift_detection.py`：12 类漂移/失效检测器与 S0–S13 自动处置映射（含 8 场景仿真）。
5. `offline_policy_evaluation.py`：IPS / Clipped-IPS / SNIPS / DM / DR 与上下文赌博机仿真（强校验 `deterministic_rule => exploration_prob IS NULL`）。
6. `citation_parser.py`：中英文角标解析、URL 规范化、修复 GEO 零引用与 0 索引缺陷、SAGEO Weighted RRF。
7. `experiment_runner.py`：预注册哈希锁死、分层配对分配、拉丁方反平衡、幂等去重、未收录隔离与字节级回放一致性（实测 `raw=202 -> dedup=200`，`unindexed_isolated=10`，`ATE=0.2444`，`p=0.0127`）。
8. `validate_all_assets.py`：20 项自动化验收引擎。

配套双架构图已生成并留存于：
- `diagrams/architecture_e0_e6_closed_loop.svg`
- `diagrams/lifecycle_s0_s13_drift_gate.svg`

---

# 卷 16：Pilot001 三阶段实操手册与标注模板指南

完整机读配置与模板见：`assets/pilot001_config.json`、`assets/pilot001_queries.csv`（40 问）、`assets/pilot001_observation_template.csv`、`assets/pilot001_annotation_template.csv`。

## 阶段 A：零成本离线验证（E1/E3，0 元，3 天）
1. 准备 20 个真实脱敏长文家族（覆盖 4 个行业），确保非短文（规避旧基线 400 条短文全 NO_OP 陷阱）。
2. 生成 2×2 析因实验 4 臂（Control / `STR_CORE_0002` / `STR_CORE_0006` / 组合），全部通过 WP13 闭卷事实门禁（`M12==1.0`、零主体错绑、`E07==0`）。
3. 在本地 BM25 + BGE-M3 INT8 ONNX 上运行 E3 检索评估，确认 Hit@5 无负向回退后进入阶段 B。

## 阶段 B：授权低成本 API 固定候选对照（E2，≤100 元，3 天）
1. 通过 `LLMProviderAdapter` 调用 `deepseek-v4-flash` / `qwen-plus` / `gemini-3-flash`（预计总花费 < 40 元）。
2. 每条问句固定 5 个候选源并按拉丁方顺序轮换（5 次重复），使用 `citation_parser.py` 自动计算 M04/M06/E03/E05。
3. 执行双盲人工标注（`pilot001_annotation_template.csv`），核验 M08（事实采纳）、M09（引文支撑度 ≥ 0.95）与 E06（GEU 效用）。

## 阶段 C：真实平台分端合规评测（E5，≤500 元，21 天）
1. 获客户授权后按配对分组发布实验稿与对照稿，每日追踪百度/Google/Bing 收录状态（M02）。
2. 仅在收录稳定后启动 14–21 天采集窗口，人工合规采集豆包/DeepSeek/Kimi/通义千问 Web 端（每问 10 次重复，留存原始回答文本与 SHA256），按模板导入 `exp_query_observations`。
3. 结案结算严格隔离 `NOT_INDEXED` 样本，使用配对精确检验 + 簇 Bootstrap + BH-FDR 给出晋级裁决。

---

# 卷 17：Codex 分阶段工程研发与验收实施清单

为确保 Codex 直接接手且不破坏现有 442 项通过测试，按 5 个里程碑推进：
- **M1（数据库迁移与契约绑定）**：将卷 14 的 `0022_phase13_experiment_learning` 落库至本地 PostgreSQL 18.7，验证升降级往返、RLS 多租户隔离、双签名 CHECK 约束及 `deterministic_rule => exploration_prob IS NULL` 回归不破。
- **M2（引用解析与运行器接入）**：将 `citation_parser.py`、`causal_estimators.py` 与 `drift_detection.py` 整合入 `src/geo/experiments/`，替代现有 `paper_adapters.py` 中的局部原型函数并补充 pytest 单元测试。
- **M3（操作执行器分批解冻）**：按优先级从 61 项 `DEFINITION_ONLY` 操作中优先实现 P0 策略（`STR_CORE_0002`、`STR_CORE_0006`、`STR_CORE_0007`、`STR_CORE_0015`）对应的受限 Patch 执行器，每实现一项即接入 WP13 闭卷事实门禁测试。
- **M4（Pilot001 端到端闭环）**：在真实本地 BGE-M3 + pgvector 环境下完成 Pilot001 阶段 A/B，产出首份真实 `OFFLINE_LOCAL` + `AUTHORIZED_API` 因果归因报告。
- **M5（OPE 与系统四准备）**：在积累 ≥300 条授权探索日志后启用 `offline_policy_evaluation.py` 离线评估模块，并按 `role_discovery_ro` 部署系统四只读发现管线。

---

# 卷 18：最新工程基线差异审计与风险闭环清单

严格区分八类状态，杜绝将 Mock 或接口定义误报为已上线能力：
| 能力模块 | 当前真实状态 | 证据来源 | 遗留缺口与闭环要求 |
| :--- | :--- | :--- | :--- |
| WP03–WP10 数据库/策略库/求解器 | **已在真实数据库验证** | `GEO-SEM-002-R1` (442 tests, PG 18.7) | 无阻塞；`0022` 为本阶段增量设计 |
| 主体事实归属与对抗集验证 | **已在真实数据库验证** | `GEO-SEM-002-R1` (50/50 拒错绑, 150 对抗通过) | 仅在研究接口消费，尚未接通正式五问执行链 |
| 62 项原子操作执行器 | **仅存在接口/定义 (61/62)** | `operations.py` (`OP_18A` 唯一 `BYTE_IDENTITY`) | 需在 Codex M3 阶段优先解冻 P0 操作 |
| E2/E3 实验运行器与四臂观测 | **仅通过 Mock** | `GEO-INFRA-001-R1` (`0021` 仅允许 `SIMULATED`) | 真实 BGE-M3/pgvector 与外部模型均 `NOT_RUN` |
| 12 类漂移检测与 OPE/Bandit 算法 | **已离线仿真验证 (L2/L3)** | 本阶段 `drift_detection.py` & `offline_policy_evaluation.py` | 待绑定至 PG `0022` 表 (`PENDING_ENGINEERING_BINDING`) |
| 真实八大平台采集与 E5/E6 转化 | **未实施 / 待授权** | `DECISIONS_PENDING.md` (D-01, D-02) | 需负责人批准 Pilot001 阶段 B/C 预算与合规采集 |

---

# 卷 19：后续学术论文方向与可发表实验设计路线

基于本轮对 2024–2026 顶会文献（KDD/NeurIPS/ICLR/EMNLP/ACL/软件学报）的空白审计，Universal GEO 可重点布局以下 3 个具备顶会发表潜力的原创研究方向：
1. **方向一（面向 SIGIR / KDD / WWW）**：*Faithfulness-Constrained Causal GEO across Chinese Multi-Surface Generative Engines*——利用本项目的闭卷双硬门禁（M12=1.0, E07=0）+ 分端（Web vs App）2×2 析因实验，正面解决 LIVE-GEO 揭露的“统计添加 100% 数值失真”与 C-SEO Bench 揭露的“多采用者零和衰减”两大痛点。
2. **方向二（面向 NeurIPS D&B / ACL）**：*Separating Indexing Missingness from Generative Attribution in Live-Web GEO*——提出针对未收录样本（M02）与联网开关漂移（M01）的主分层/双重稳健因果估计器，填补 E2 固定候选到 E5 开放网络归因的统计学鸿沟。
3. **方向三（面向 RecSys / KDD Applied Data Science）**：*Safe Off-Policy Strategy Learning under Deterministic-to-Stochastic Transition in GEO*——结合本项目的 `deterministic_rule => exploration_prob IS NULL` 工程演进约束，提出冷启动零探索到受控 Safe Contextual Bandit + 12 类漂移熔断的工业级自治架构。

---

# 附录：十五项核心关键问题直答总表

1. **当前工程真实测试基线是多少？** 最新为 `GEO-SEM-002-R1` 的 **442 项自动化测试通过**（Alembic `0021`，PG 18.7），取代旧版 404 与 436 基线。
2. **GEO-16 与 LIVE-GEO 是否真实存在？** 均真实存在且已核实原始论文与数据：GEO-16 为 `arXiv:2509.10762`（Kumar & Palkhouski, 2025）；LIVE-GEO 为 `arXiv:2611.01126`，官方仓库已核实为 `zack-kong/live-geo-bench`。
3. **中英文 GEO 策略结论能否直接互换？** 不能。CNGEO（《软件学报》2026）实证“关键词强化”在中文内容贡献率 +27.17%，而在英文 GEO 为 -8.30%。
4. **为什么不能用 E2 固定候选提升推断真实自然搜索流量？** C-SEO Bench 与 SAGEO Arena 证明检索初排远强于生成端单点改写，且 E2 不观测真实收录（M02）与多方竞争拥挤。
5. **为何单靠增加重复次数无法弥补文章样本量不足？** 本轮蒙特卡洛模拟实证（ICC=0.20, +10pp）：8 对文章即使重复 30 次功效仅 **0.130**，而 100 对文章仅需 6 次重复功效即达 **0.824**。
6. **单问重复多少次性价比最高？** 结合 Ask Again 波动规律与本轮模拟，E2 初筛建议 $R=5$，E5 常规推荐 $R=10\text{–}15$，高置信度论文级建议 $R=25$。
7. **未收录样本应如何处理？** 严禁记为 0 分负因果；必须隔离统计 M02 收录率，仅在双方已收录配对或经缺失机制调整后计算 M04/M05 因果效应。
8. **GEO 原仓库存在哪两处必须修复的指标 Bug？** (1) 零引用回答均匀赋分 `1/N`；(2) 非法角标 `[0]` 触发 Python `-1` 负索引记入末项。已在 `citation_parser.py` 彻底修复。
9. **为何现阶段不能在历史日志上运行 IPS/DR 离线评估？** 现有方案零遵循 `deterministic_rule => exploration_prob IS NULL`，缺乏正性重叠；必须待授权开启随机探索并记录非空 `exploration_prob` 后方可运行 OPE。
10. **AutoGEO 开源代码能否直接并入本项目？** 不能。其根许可为自定义 `LicenseRef-MITNC-1.0`，存在特定对象排除与衍生限制，只借鉴其 GEO/GEU 效用权衡思想。
11. **面对平台静默降权或关闭联网，如何防止误杀有效策略？** 由 `D05_M01_WSR_COLLAPSE` 与 `D06_M02_INDEX_DROP` 触发 `HOLD_OBSERVATION_DO_NOT_PENALIZE_STRATEGY`，暂停结算而不扣减策略权重。
12. **事实错误（M12 < 1.0）如何处置？** 一票否决，直接触发 `D08_M12_FACT_BREACH_CRITICAL` 并将策略置入 `S11_EMERGENCY_SUSPENDED`。
13. **个人低预算（≤100元）如何启动首轮验证？** 按 Pilot001 推进：阶段 A（0 元本地 BM25+BGE-M3）→ 阶段 B（`deepseek-v4-flash` + `qwen-plus` 约 15–40 元）→ 阶段 C（人工合规录制四大中文平台）。
14. **62 项操作当前有多少项可直接运行？** 仅 `OP_18A`（`BYTE_IDENTITY`）可执行，其余 61 项为 `DEFINITION_ONLY`，需在 Codex M3 阶段优先解冻 P0 策略操作。
15. **自主策略发现（系统四）如何防止过拟合与自循环污染？** 主代码零 import + PG 只读角色 `role_discovery_ro` + PIT 快照强制 `contains_synthetic_self_loop=false` + Holdout 哈希隔离 + S0 逐级验证与人工双签名晋级。
