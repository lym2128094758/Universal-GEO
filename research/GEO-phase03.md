# 通用 GEO 第三阶段专项研究：跨领域核心算法、自动化优化框架与技术迁移

当系统已经掌握一批行之有效的文章优化原子方法（如标题与结构化元数据实体映射、首段结论前置、证据段落聚合、专业术语释义、参数表格化与事实增量融合等）时，“面对不同文章如何自动判断选用哪些方法、如何组合、按什么顺序执行以及何时停止优化”**在计算机科学、运筹优化与统计学中并非孤立的新问题，而是由四个可解耦且跨领域已有成熟理论的底层计算子问题耦合而成。第一，**“选什么”在数学上同构于个体级算法选择（Per-Instance Algorithm Selection） 与带预算约束的上下文多臂老虎机（Contextual Bandits with Knapsacks, CBwK）：系统提取文章的廉价诊断特征，依托离策略双重稳健评估（Doubly Robust OPE）复用历史日志，在单次调用预算内将文章路由至最匹配的方法配方，并在预期净收益为负时自动触发零改动的 `no-op` 退出动作。第二，“怎么组合”存在清晰的规模分界——当候选方法经聚类压缩至 $K \le 4\text{–}5$ 且最大步长 $L \le 2$ 时，含空序列的有序方案总数仅 17–26 种（非空 16–25 种），**小规模穷举搜索（Exhaustive Search）反而是零近似误差、最可靠的基线**；当 $K \ge 8$ 引发组合爆炸时，需先以约束规划（Constraint Programming, CP-SAT）剪除互斥与违背前置依赖的非法组合，再以二阶组合贝叶斯优化（Order-2 BOCS / COMBO）显式建模策略两两间的协同与拮抗交互。第三，“按什么顺序执行”**本质上同构于编译器优化中的**遍序问题（Compiler Phase-Ordering Problem） 与统计学中的**添加顺序实验设计（Order-of-Addition, OofA）**：离线通过伽罗瓦域构造的成分正交表（COA）与逻辑成对排序模型（Logistic PWO），可将全排列实验次数从 $K!$ 骤降至 $O(K(K-1))$；在线则可在偏序约束下执行有序/字符串子模贪心（Ordered / String Submodular Greedy），将单篇上限压至 $LK - L(L-1)/2$ 步，并在满足有序次模衰减假设时获得数学上证明的 $1/2$ 紧致近似比或实例级可计算下界 $\beta_2$。第四，“何时停止优化”是此前两轮 GEO 调研的根本理论盲区，需由反馈控制误改均衡判据（当错误引入率与修复率失衡时继续迭代必然产生负净收益）、共形风险控制双阈值早停（上阈值防止过度改写损伤排名、动态下阈值尽早止损难以挽救的页面） 与背包预算硬停机联合把关。

针对您在补充说明中重点关注的经典智能优化算法，本轮跨领域迁移审计给出审慎且具定量支撑的结论：GEO 研发需求天然属于带硬约束的多目标黑盒优化，但传统的连续群体智能与高种群演化算法均不适合直接在线优化单篇文章。粒子群优化（PSO）、差分进化（DE）与原生协方差矩阵自适应演化策略（CMA-ES）建立在连续欧氏向量空间平滑插值假设之上，在离散文本算子组合与顺序空间中缺乏语义拓扑对应，且经典基准配置常需 3,000–50,000 次目标评估；传统高种群遗传算法（GA）、蚁群算法（ACO）及演化多目标算法（NSGA-II、NSGA-III、MOEA/D）典型评估量在 2,000–50,000 次量级，在单次评价需调用外部大语言模型（LLM）或真实搜索引擎的黑盒环境下会造成灾难性的 API 费用与响应延迟。更合理的多目标决策路径是将事实准确性、合规红线与重排底线剥离为不可妥协的硬约束门控，而在 2–3 个核心冲突目标上采用低采样多目标/多信息源约束贝叶斯优化（qNEHVI、SCBO、MS-CMES） 或帕累托反思进化（GEPA / SPLICE）。同时，结合您实际的本地硬件（RTX 4070 Laptop 8GB 显存 + 16GB 内存 + Ryzen 9 7845HX）与腾讯云 CVM（2 核 2GB 共享）展开资源建模，发现第二阶段直接推荐的 FP16 版 `Qwen3-Reranker-4B` 理论占用约 9.70 GB 显存，将越过 8GB 物理红线并触发 NVIDIA CUDA Sysmem Fallback 导致 8–10 倍速降，本地环境必须切换为 `BGE-Reranker-v2-m3`（FP16 约 1.99 GB）或 INT4 量化版 `Qwen3-Reranker-4B`（约 3.62 GB）。本报告严格秉持中立开放原则，不默认复杂算法、Agent、神经网络或第二阶段五层架构优先，延续 `R-01`–`R-44` 编号并新增 `R-45`–`R-83` 跨领域资产，完整交付全部 20 项研究成果。

## 一、此前两轮研究遗漏分析、附件核验与编号修正映射

### 1.1 上传附件完整度审视与前置材料缺口

经完整审阅用户上传的第一阶段综合调研报告（覆盖 `R-01`–`R-31`） 与第二阶段深度核验与架构重构报告（覆盖 `R-01`–`R-44` 与 164 条来源记录），两份报告正文结构完整、脉络清晰，足以构成第三阶段跨领域技术迁移研究的可靠起点。然而，从可持续工程复现与个人科研归档库（`GEO-Research-Archive`）的要求审视，前两轮资产仍存在三类未落盘的实体缺失材料，须由后续 Codex 任务补齐而绝不在此假设已知：第一，`R-01`–`R-44` 对应的原始 PDF 全文与 15 个核心开源代码仓库（含 `MAGEO` Fidelity Gate 阈值 $\kappa$ 的源码实值、`AIcling/agentic_geo` 根目录 Apache-2.0 与 MIT 协议冲突原件及若干缺失 `LICENSE` 的仓库） 尚未实际下载至本地并逐行代码审计；第二，第二阶段检出的中国已授权及审中 GEO 发明专利（`R-43`）尚未调取完整独立权利要求书进行自由实施（FTO）法律比对；第三，前两轮均缺乏基于真实本地硬件（RTX 4070 Laptop 8GB + 16GB RAM）与外部模型 API 的实测延迟、显存峰值及 Token 账单。

### 1.2 前两轮编号对应偏差与硬件前提修正映射表

在交叉核查第二阶段报告的编号体系、专利链接与硬件推荐假设时，识别出四处明确的对应偏差或落地冲突。严格遵循“保留原编号、建立修正映射表”规范汇总如下：

| 原始编号 | 前两轮原记录状态 | 第三阶段复核发现的偏差与事实 | 修正映射与归档处理规范 |
| --- | --- | --- | --- |
| `R-43`（中国 GEO 专利 FTO 清单） | 第二阶段正文表格将已授权核心专利列为 `CN122414268B`（多策略编排与内容重构）与 `CN122471102B`（反事实推理不可或缺性评估），但文末来源 `[24]`、`[25]` 实际指向 `CN122693677B` 与 `CN122088674A | 复核 Google Patents 公开页面证实，`CN122693677B` 与 `CN122088674A` 实为另外两件独立专利（其页面引文/关联列表分别提及 2026-09-04 授权的 `CN122414268B` 与 2026-10-27 授权的 `CN122471102B`）；另据搜狐财经报道转引天眼查信息，`CN122471102B` 申请于 2026 年 4 月，关联主体含北京中传奥美地亚广告传媒 | 保留 `R-43` 为专利集总编号，在结构化索引中拆分为 `R-43a` (`CN122414268B`)、`R-43b` (`CN122471102B`)、`R-43c` (`CN122693677B`)、`R-43d` (`CN122088674A`) 及原列其余专利号，杜绝错链 |
| `R-27` / `R-28`（开源社区研究追踪库） | 第一阶段将 `R-27`（MAGEO 文献 Hub）与 `R-28`（Awesome-GEO / awesome-geo-zh / aiseo-audit）分立建档；第二阶段主索引表将其合并为单行 `R-27 / R-28 | 合并主键会破坏 `Personal-Research-RAG` 的原子主键索引与自动化引用解析 | 保留第一阶段原始编号，拆回独立条目 `R-27` 与 `R-28` |
| `R-41`（中文重排模型选型）与第二阶段硬件建议 | 第二阶段在未获知终端显存上限的情况下，主推本地部署 `Qwen3-Reranker-4B`（标注建议 16GB+ 显存） | 实际本地 GPU 为 RTX 4070 Laptop **8GB VRAM**（移动版非桌面 12GB）；理论模型显示 FP16 `Qwen3-Reranker-4B` 仅权重即约 8.00 GB、叠加激活与桌面 CUDA 达约 9.70 GB，会触发 NVIDIA CUDA Sysmem Fallback 导致 8–10 倍降速 | 在 `R-41` 卡片中增补 8GB 显存约束条款：默认本地基线优先 `BGE-Reranker-v2-m3`（FP16 约 1.99 GB）或 `Qwen3-Reranker-4B` INT4 量化版（约 3.62 GB） |
| `R-21`（GEPA）能力边界描述 | 前两轮仅将 GEPA 视为提示词进化优化器，未纳入其 2026 年 5 月发布的通用文本工件扩展 `optimize_anything`（`arXiv:2605.19633`）及竞品块冻结框架 `SPLICE | `optimize_anything` 将帕累托反思进化扩展至任意序列化文本工件，`SPLICE` 则原生引入物理不可变冻结块 $I_{\text{imm}}$ | 复用 `R-21` 归档 ICLR 2026 Oral 原文，新增 `R-72` 独立归档 `SPLICE` 与 `optimize_anything` |

   

### 1.3 前两轮在底层计算机科学与运筹优化维度上的六大结构性遗漏

前两轮研究虽然精准锁定了 GEO 垂直领域的实证反例（检索掉分、重排悬崖、中文双端割裂与答案高随机性），但在回答“脱离具体行业标签后，如何从数学与算法底层实现自动决策”时存在六大结构性盲区。第一，**缺少算子执行顺序依赖（Order-Dependence）的形式化建模**：前两轮仅触及 EMNLP 2026 *Beyond the Vacuum* 的无序二元开关组合（$\{0,1\}^{15}$），未对“先加事实再精简”与“先精简再加事实”这类非交换顺序效应建立模型，遗漏了高度同构的编译器遍序优化（Compiler Phase Ordering, `R-45`–`R-50`） 与统计学添加顺序实验设计（Order-of-Addition, `R-52`, `R-53`）。第二，**完全缺失形式化停止控制（Optimal Stopping & Risk Control）理论**：前两轮仅沿用“最大步数”或“连续 $k$ 轮无提升”的粗糙启发式停机，未引入 2026 年在 LLM 反馈控制均衡（`R-73`）、预修改条件可恢复性决策（`R-74`） 与共形风险双阈值早停（`R-75`） 上的突破，导致无法在数学上防止“把好文章改坏”与“死磕无望页面”。第三，**忽略局部编辑级联失效（Edit Cascade Propagation）隐蔽隐患**：前两轮高度推崇 5% 局部微创修改，却未纳入 2026 年 `EditPropBench`（`R-78`）的受控实证——在局部更新一个事实数值后，即使最强 LLM 编辑器也会漏改 29.5%–85.2% 的跨段落隐式定性依赖表述，造成全文内部逻辑自相矛盾。第四，**缺少弥合仿真代理与公网黑盒鸿沟的跨源与延迟去偏统计理论**：面对本地沙盒有偏差、公网收录延迟 7–30 天甚至缺失的现实，前两轮未引入多信息源约束贝叶斯优化（MS-CMES, `R-62`）、延迟反馈逆倾向加权对偶老虎机（LDB-DF / DLPP, `R-67`） 及离策略双重稳健评估（DR-OPE / DoubleML, `R-68`）。第五，**缺乏长文档证据布局与检索形式偏置的底层机制**：2026 年底的信息检索实证表明，将关联事实分散在文章不同位置会因果性地令完整证据召回率暴跌高达 0.471（`R-80`），而扭曲事实的低困惑度 LLM 改写反而更易获高稠密检索排名（`R-82`）。第六，**未在穷举、简单规则、启发式与群体智能之间划定基于样本效率的硬边界**，导致前期架构天然偏向较重的多智能体范式。

## 二、脱离 GEO 标签的独立数学与计算问题抽象

抛开“GEO”应用名称，我们面临的底层计算任务是：输入原始文档 $d_0$、带溯源与可信等级的真实事实资料库 $\mathcal{F}$、目标环境与发布约束 $c$，利用由 $K$ 个原子文本/结构变换方法构成的算子池 $\mathcal{O} = \{o_1, \dots, o_K\}$（可附带强度或位置参数 $\theta_k$），在内部机制不可观测、响应随机且存在延迟的外部检索-生成系统 $\mathcal{E}$ 中，输出事实准确、逻辑一致且具有高信息可发现性与采纳价值的文档 $d^*$，并随着历史样本累积不断改进决策策略。

### 2.1 各类候选计算抽象的成立性与失效边界判别

并非所有常见的计算问题形式都等价适用；盲目套用不成立的抽象会直接将研发引入歧途。下表给出严格的成立性诊断：

| 候选计算问题抽象 | 成立性判定 | 核心理由与适用范围边界 |
| --- | --- | --- |
| **约束多目标黑盒优化（Constrained Multi-Objective Black-Box Optimization）** | **高度成立（宏观目标层）** | 11 项候选指标彼此冲突且平台内部不可微不可见；事实准确性与合规红线是绝对硬约束，不得借加权总分折中 |
| **离散组合优化与排列/添加顺序优化（Combinatorial & Order-of-Addition Optimization）** | **高度成立（策略配置层）** | 从 $K$ 个方法中选子集并排顺序，策略两两间存在协同/拮抗交互且算子顺序不可交换 |
| **有限视野随机 MDP / 编译器遍序同构（Finite-Horizon Stochastic MDP / Phase Ordering）** | **高度成立（单篇序贯执行层）** | 文本状态随语义保真变换逐步演进 $d_{t+1} = o_t(d_t)$，与 LLVM IR 遍序优化高度同构；但因视野极短（$H \le 3\text{–}5$），不可照搬高采样深度 RL |
| **带背包预算与延迟反馈的上下文多臂老虎机（CBwK & Delayed-Feedback Bandits）** | **高度成立（跨文章在线路由层）** | 根据文章特征上下文 $x_t$ 在全局/单篇预算 $B$ 内选配方或 `no-op` 退出，并在延迟缺失的噪声反馈下无偏更新 |
| **风险受控最优停止与反馈控制（Risk-Controlled Stopping & Feedback Control）** | **高度成立（迭代终止层）** | 决定何时收手防过改写、何时止损无望页面，受误改动力学均衡与双阈值共形风险界支配 |
| **块结构约束下的可控最小文本编辑（Block-Structured Constrained Text Editing）** | **高度成立（内容执行层）** | 拆分冻结不可变块与可变块，执行局部编辑并验证跨段事实级联一致 |
| **离散优化 / 资源约束优化 / 基于反馈的迭代优化** | **部分成立（过于宽泛）** | 仅是上位数学分类，未刻画上下文异质性、非交换顺序效应与多源真值约束 |
| **条件文本生成（Conditional Text Generation）** | **部分成立（存在误导风险）** | 若退化为自由全文重写会破坏原有字面匹配并诱发检索暴跌与幻觉；仅在局部填充、证据重构或跨载体派生时适用 |
| **推荐与排序问题（Recommendation & Learning to Rank）** | **部分成立（仅刻画环境或版本选优）** | 创作者无法修改外部搜索引擎排序权重，仅能通过文档属性间接影响排名；直接适用场景是在自生成的多个改写版本间执行成对/列表排序选优 |
| **连续无约束全局优化（Continuous Unconstrained Optimization）** | **不成立（严禁误用）** | 算子组合与顺序为离散非欧空间，且杜撰事实的一票否决红线无法转化为光滑连续罚项 |
| **白盒平稳环境强化学习（White-Box Stationary RL）** | **不成立（严禁误用）** | 真实生成式搜索平台内部索引、重排参数、Query Fan-Out 与模型版本均不可知且持续漂移 |

   

### 2.2 六类核心有效计算抽象的严格形式化定义

所有数学建模均严格遵守真实信息边界：**绝不假设商业生成式搜索平台的内部参数、实时索引全集、重排打分公式或完整竞品池为已知**。同时，针对提示词中列举的 11 项冲突指标，本节采用**三层分层处理原则**而非人为压缩为单一综合分：将“内容事实准确性、原意核心条款不可变、安全合规与单篇计算/响应硬上限”设为不可违背的**硬约束**；将“检索与重排表现（含跨平台最差子集稳健性）、引用与事实采纳表现、修改幅度与可读性/信息完整性”保留为 2–3 维**独立帕累托优化目标**；其余运维指标作为预算约束与监控看板独立记录。

#### 抽象一：带硬约束与二阶交互的离散组合优化（Constrained Combinatorial Strategy Selection）

该抽象刻画“给定一组原子方法，如何挑选无冲突的子集组合”。数学定义为在满足互斥（$z_i + z_j \le 1$）、前置依赖（$z_b \le z_a$）与最大启用数（$\sum_k z_k \le L_{\max}$）的可行域 $\mathcal{C} \subseteq \{0, 1\}^K$ 上，求解带黑盒硬约束的向量最大化问题：

$$
\max_{\mathbf{z} \in \mathcal{C}} \; \mathbb{E}_{\xi}\!\left[\mathbf{F}\big(\mathcal{T}_{\mathbf{z}}(d_0, \mathcal{F}); \, \mathcal{E}, \xi\big)\right] \quad \text{s.t.} \quad g_m\big(\mathcal{T}_{\mathbf{z}}(d_0, \mathcal{F}), d_0, \mathcal{F}\big) \le 0, \;\; \forall m \in \{1, \dots, M_c\}
$$

此抽象中，**输入变量**为原稿 $d_0$、三区分治事实库 $\mathcal{F}$、目标环境配置 $c$ 与静态冲突图 $G_{\text{conflict}}$；**输出变量**为选定组合 $\mathbf{z}^*$ 及优化稿 $d^* = \mathcal{T}_{\mathbf{z}^*}(d_0, \mathcal{F})$；**决策变量**为二元开关向量 $\mathbf{z} \in \{0,1\}^K$（可扩展至含强度参数的混合向量）；**搜索空间**满集为 $2^K$，受深度 $L_{\max}$ 限制时为 $\sum_{l=0}^{L_{\max}} \binom{K}{l}$；**优化目标**为独立多维向量 $\mathbf{F} = (f_{\text{ret}}, f_{\text{cite/adopt}}, -f_{\text{edit/cost}})$；**约束条件**包括闭卷原子事实冲突数 $= 0$、冻结事实块字节无损、本地重排不跌破 Top-10 悬崖底线与预算上限；**可观测信息**包含文档全文、事实库、本地检索/重排分、静态结构指标及外部平台公开回答文本与可见引文；**不可观测信息**包含平台内部索引全貌、重排权重、竞品实时变动与未暴露的 Fan-Out 衍生词；**反馈来源**分为廉价本地代理与昂贵公网抽样；**适用算法**包括小规模穷举（$K \le 5$）、OR-Tools CP-SAT、Order-2 BOCS/PSR、COMBO、Bounce 与 SMAC3；**局限性**在于将组合视作无序集合，无法刻画算子先后顺序的非交换差异。

#### 抽象二：排列与添加顺序优化（Permutation & Order-of-Addition Optimization, OofA）

该抽象直接刻画“选定的优化方法按什么先后顺序执行最优”。设长度为 $L \le K$ 的无重复有序序列 $\boldsymbol{\pi} = (o_{\pi(1)}, \dots, o_{\pi(L)})$ 依次作用于文本 $d_l = o_{\pi(l)}(d_{l-1}, \mathcal{F})$。利用成对排序伪因子 $z_{ij}(\boldsymbol{\pi}) = \mathbb{I}[\text{pos}(o_i) < \text{pos}(o_j)]$ 构造顺序响应面模型，或利用 Kendall-$\tau$ 逆序距离 $d_\tau(\boldsymbol{\pi}, \boldsymbol{\pi}')$ 构造排列空间核函数：

$$
\text{logit}\big(p(\boldsymbol{\pi})\big) = \alpha_0 + \sum_{1 \le i < j \le K} \beta_{ij} z_{ij}(\boldsymbol{\pi}), \qquad K_{\text{Mal}}(\boldsymbol{\pi}, \boldsymbol{\pi}') = \exp\!\big(-l \cdot d_\tau(\boldsymbol{\pi}, \boldsymbol{\pi}')\big)
$$

其中，**输入/输出/可观测与不可观测信息及反馈来源**与抽象一同源，并额外观测每一步中间文档 $d_l$ 的文本差异与本地重排得分；**决策变量**为有序序列 $\boldsymbol{\pi} \in \mathcal{S}_{K, \le L}$ 或完整排列 $\boldsymbol{\pi} \in \mathbb{S}_K$；**搜索空间**在定长全排列下为 $K!$，在变长序列下为 $\sum_{l=0}^{L} \frac{K!}{(K-l)!}$（如 $K=10, L=3$ 含空序列共 821 种，$K=15$ 全排列高达 $1.31 \times 10^{12}$ 种）；**约束条件**增补前置偏序规则（如“事实增补”先于“精简润色”）；**适用算法**包括 D-最优 OofA 部分因子设计 / COA、Kendall-$\tau$ 反序 Foldover 设计、排列空间 BO（BOPS / LAW2ORDER / Merge Kernel） 及有序/字符串子模贪心；**局限性**在于全排列核原生假设所有 $K$ 个算子均参与，处理“既选子集又排顺序”的变长序列时需引入截断标记或采用“先选子集、再定顺序”的分层求解。

#### 抽象三：有限视野随机马尔可夫决策过程（Finite-Horizon Stochastic MDP / 编译器遍序同构）

借鉴编译器遍序优化框架 MOSAIC 与 MileStone，将单篇文章的多步渐进式修改抽象为有限视野随机 MDP $\mathcal{M} = (\mathcal{S}, \mathcal{A}, P, R, H)$：状态 $s_t = (d_t, \phi(d_t, \mathcal{F}), h_t, b_t)$ 编码当前文稿、本地诊断特征、已施加操作历史与剩余调用预算；动作 $a_t \in \mathcal{O} \cup \{\texttt{HALT}\}$ 为执行某个原子操作或主动停机；由于通用 LLM 生成具随机性，状态转移 $s_{t+1} \sim P(\cdot \mid s_t, a_t)$ 为随机转移；视野严格受限（$H \le 3\text{–}5$），奖励采用增量代理差分 $r_t = \tilde{U}(d_{t+1}) - \tilde{U}(d_t) - \lambda c(a_t)$，任何违反事实或重排硬约束的转移直接触发子进程式回滚与拒绝。此抽象的**决策变量**为动态状态反馈策略 $\pi(a_t \mid s_t)$；**搜索空间**为深度不超过 $H$ 的轨迹树 $O(K^H)$；**不可观测信息**为真实引擎的真实状态分布（严格来说公网闭环属 POMDP）；**适用算法**为有限预算 MCTS（AFlow / MOSAIC）、精英多样性束搜索（SPLICE） 与有序贪心；**局限性**在于单篇可承受步数极少，无法在线训练值函数，必须依赖廉价本地代理或离线先验。

#### 抽象四：多信息源约束与噪声多目标贝叶斯优化（Multi-Source Constrained & Noisy MOBO）

针对研发中同时存在**廉价有偏辅助源** $l=0$（本地混合检索、重排器与轻量事实核验器）和**昂贵稀疏目标源** $l=L$（在线大模型评估或真实公网抽样）的现实结构，结合 MS-CMES、qNEHVI 与 SCBO，将配置 $\mathbf{x}$ 在源 $l$ 下的多目标响应与黑盒约束分解为共享目标潜函数与源偏差高斯过程：

$$
u^{(l)}(\mathbf{x}) = u^{(L)}(\mathbf{x}) + \Delta^{(l)}(\mathbf{x}), \quad \Delta^{(L)}(\mathbf{x}) \equiv 0, \qquad \Sigma\big((l,\mathbf{x}), (l',\mathbf{x}')\big) = \Sigma_L(\mathbf{x},\mathbf{x}') + \delta(l,l')\Sigma_l(\mathbf{x},\mathbf{x}')
$$

在目标源硬约束 $c_m^{(L)}(\mathbf{x}) \le 0$ 满足的条件下，寻求 $M \in \{2, 3, 4\}$ 个独立目标的可行帕累托前沿 $P_{\text{feas}}(\mathcal{X})$，并按单位查询成本的可行超体积/最大熵信息增益联合选择下一轮待测配置与信息源 $(\mathbf{x}_t, l_t)$。该抽象的**输入**为候选离散/混合策略配置及各信息源成本 $\lambda(\mathbf{x}, l)$；**输出**为包含多个不同权衡点（如“微改保底版”与“强结构增补版”）的非支配帕累托候选集；**适用算法**为 BoTorch qNEHVI / qLogNEHVI、SCBO、MORBO 与 MS-CMES；**局限性**在于当帕累托目标维数 $M > 4$ 时超体积盒分解复杂度按 $(n+q)^M$ 增长，必须严格将非权衡底线剥离为硬约束。

#### 抽象五：带背包预算与延迟反馈的上下文多臂老虎机（CBwK & Delayed-Feedback Bandits）

面向跨文章、跨领域、跨平台的长期持续优化，每篇新文章 $t \in [T]$ 到达时观测其可提取上下文特征向量 $x_t \in \mathbb{R}^d$（篇幅、结构完整度、证据分散度、竞品覆盖缺口、目标平台标识）；动作空间 $\mathcal{A} = \{a_0, a_1, \dots, a_m\}$ 由离线筛出的 $m$ 套合法有序配方外加零成本零收益的 `no-op` 退出臂 $a_0$ 组成；选择动作 $a_t$ 消耗资源向量 $\mathbf{v}_t(a_t) \in [0,1]^{d_r}$（API 美元费用、Token 数、编辑幅度），并在随机延迟 $D_t$ 后（超出观察窗 $M$ 视为缺失）观测到有噪标量收益 $r_t$ 或与原稿的成对胜负偏好 $y_t = \mathbb{I}[d_{\text{opt}} \succ d_0]$。目标是在全局资源预算 $\sum_{t=1}^T \mathbf{v}_t(a_t) \le B\mathbf{1}$ 下最小化累积遗憾。此抽象中**可观测信息**为上下文 $x_t$、历史已到达且满足 $s + D_s \le t$ 的带探索概率记录 $(x_s, a_s, r_s, \mathbf{v}_s, p_s)$；**不可观测信息**为尚未到达的延迟结果及未选动作的反事实收益；**适用算法**为 LinUCB / Linear Thompson Sampling、Primal-Dual CBwK、延迟反馈 IPW 对偶老虎机 LDB-DF / DLPP 及双重稳健离策略评估 DR-OPE；**局限性**在于需要离线先收敛离散配方池，且平台热更新会违背平稳 i.i.d. 假设，需引入滑窗或指数遗忘。

#### 抽象六：风险受控最优停止与块结构可控编辑（Risk-Controlled Stopping & Block Editing）

综合 SPLICE、Conformal Thinking、ToolChain-CRC 与反馈控制均衡，将单篇文章表达为分块状态 $d = (v_1, \dots, v_m, \pi_{\text{doc}})$，其中不可变冻结块 $I_{\text{imm}}$（核心一手数据、资质证明、合规声明）满足 $|V_i| = 1$ 且在编辑图中物理不可达，仅可变块 $I_{\text{mut}}$ 允许局部操作。迭代过程中的停止规则 $\tau \in \{0, \dots, H\}$ 由三道可校准判据联合触发：

$$
\tau = \min\Big\{t \;\Big|\; \tilde{s}_t \ge \hat{\lambda}^+ \;\lor\; \tilde{s}_t < \psi_{\hat{c}}(t) \;\lor\; S_t^{\text{traj}} > \hat{\lambda}_{\text{risk}}\Big\}
$$

其中 $\hat{\lambda}^+$ 为“已足够好、防止过改写退化”的上阈值，$\psi_{\hat{c}}(t)$ 为“随步数递增的最低进步曲线、提前止损无望页面”的动态下阈值，$S_t^{\text{traj}} = 1 - \prod_{j=1}^t (1 - S_j)$ 为 Noisy-OR 全链路轨迹风险。此抽象的**输入**为分块原稿、冻结掩码及留出校准集；**输出**为停机终稿或安全回退指令；**适用算法**为 Conformal Thinking、ToolChain-CRC、Kotte 不可行性审计、ECR/EIR 均衡控制与 SPLICE；**局限性**在于分布无关的有限样本风险保证依赖校准集与测试集的可交换性（i.i.d.），平台发生分布漂移时需定期重新校准。

## 三、跨领域技术全景图与候选算法分类树

跳出 GEO 垂直文献，我们在计算机系统（编译器优化）、运筹与实验设计（OofA、CP-SAT、DOE）、机器学习理论（组合/排列/多目标/多源 BO、Bandits、OPE、Conformal Risk Control）、自动化代理工作流（AFlow、APO、Agentic Image Restoration）、自然语言处理（Localized Editing、Cascade Propagation、Grounded NLI）及信息检索（Evidence Fragmentation、Document Structure、Form Bias）八大底层学科中，构建了向通用文章自动优化的四维映射全景。

> Gemini 交互图表：Preview（见原报告）

### 3.1 八大跨领域同源技术版图核心洞察与隐蔽陷阱

本次跨领域探索发掘出四条前两轮完全未曾触及的高同构技术母体。首先是**编译器遍序优化（Compiler Phase Ordering, `R-45`–`R-50`）与智能体图像复原多算子调度（`R-51`）**。在 LLVM 编译器中，上百个语义保真变换 pass 存在复杂的交互与多目标权衡（执行速度、代码体积、能耗），不同输入程序需要不同的 pass 组合与执行顺序。2026 年的逐遍归因研究（`R-49`）揭示了三项极具工程迁移价值的规律：其一，测试的 112 个标准 pass 中有 58 个对全部测试内核均属“惰性无改动”，71.8% 的前缀产出与前驱完全相同的二进制，因此对中间状态做哈希校验即可免费跳过大量冗余评估；其二，绝大多数持续性能损耗集中在极少数核心位置，只对高影响位置做“局部聚焦修复（Focused Repair）”比全排列搜索小几个数量级；其三，Protean 编译器（`R-50`）采用子进程隔离执行每个配方，异常退出直接安全拒收。视觉领域的 `Derain-Agent`（`R-51`）则证明，在规划有序工具链 $[T^{(1)}, \dots, T^{(L)}]$ 的同时预测空间变化的**强度调制系数 $\lambda^{(\ell)}$**，能在不陷入高昂回溯搜索的情况下精准控制局部修复力度——映射到文章优化即为“算子序列 + 段落级修改幅度约束”。

其次是**统计学添加顺序实验设计（Order-of-Addition DOE, `R-52`, `R-53`）**。统计学在药物配伍与化学合成中专门研究组分添加先后顺序对输出的影响。2026 年 7 月 UCLA 团队首次将 OofA 迁移至 LLM 提示词元素重排（`R-52`），利用伽罗瓦域构造的 D-最优成分正交表（COA）将全排列测试从 $q!$ 压缩至 $O(q(q-1))$，拟合逻辑成对排序模型（Logistic PWO）后，将 `gpt-4.1` 的任务成功率从 11.67% 提升至 98.3%、`gemini-2.5-flash` 从 35% 提升至 100%。这为离线低成本标定 GEO 核心算子的黄金执行偏序提供了现成数学工具。

第三是**LLM 自动优化中的“防过拟合、块冻结与反馈停止控制”（`R-71`–`R-76`）**。除了理清 APO 家族（APE、OPRO、ProTeGi、EvoPrompt、DSPy/MIPROv2、TextGrad、GEPA、SPLICE）究竟优化提示词、最终文本还是执行流程的边界外，本轮捕获了三项颠覆直觉的受控实证：`REMO`（`R-71`）揭示无状态 TextGrad 在 GSM8K 上存在 27–29 个百分点的验证-测试过拟合断崖（验证集 90.0%–96.0%，测试集跌至 62.0%–69.0%）；`SPLICE`（`R-72`）通过物理不可变冻结块 $I_{\text{imm}}$ 字节级保住核心合同与事实条款，同时使完成 Token 数较 GEPA 减少 2.9 倍；`Self-Correction as Feedback Control`（`R-73`）与 `Conformal Thinking`（`R-75`）则证实无控多轮自反思会在 GPT-4o-mini（-6.2 个百分点）、GPT-5（-1.8 个百分点）与 Claude Sonnet 4（-1.2 个百分点）上引发性能下滑，必须引入误改均衡或双阈值共形校准的显式停机准则。

第四是**局部编辑级联失效与信息检索证据布局定律（`R-77`–`R-82`）**。`EditPropBench`（`R-78`）审计显示 37.2% 的学术数据集论文包含依赖具体数据的隐式定性表述，局部更新数值后即使最强 LLM 编辑器仍漏改 29.5%–85.2% 的非局部依赖句；`Information` 2026（`R-80`）在 3 个语料库（6,200 题）、7 个编码器（22M–335M）与 BM25 上开展受控实验，表明分散布局关联证据会因果性地令完整证据召回率 `Complete@B` 暴跌高达 0.471（安慰剂噪声底线仅 0.0051），且扩大编码器或加装交叉重排器均无法挽救；`arXiv:2612.24877`（`R-82`）进一步警示，扭曲事实的 LLM 改写往往困惑度更低、反而更易被稠密检索排前。

> Gemini 交互图表：Preview（见原报告）

这三组跨领域受控实证直接重塑了内容优化工程的三大底线。首先，局部微创绝不等于免检安全——任何修改数值或核心论断的局部操作之后，必须运行专门的跨段定性依赖扫描器；其次，离线自动进化系统必须摒弃无状态单轨梯度（原生 TextGrad），改用留出校验集、记忆反思或帕累托种群保护（GEPA / REMO / SPLICE）；第三，“把同一问题所需的关联证据邻近聚合至连续段落（Evidence Consolidation）”应被提升为核心结构优化原语，因为它对 BM25 与稠密检索同时产生正向因果增益，且不依赖虚夸修辞。

### 3.2 局部最小编辑 vs. 全文重新生成与中文长文检索处理条件

针对自然语言处理（5.6 节）与信息检索（5.7 节）中两项极易踩坑的实际工程决策，跨领域研究给出了清晰的适用边界。

在**局部最小编辑与全文重新生成的抉择**上，两者并非谁绝对替代谁，而是由文章的既有资产状态与修改密度共同决定。**局部最小编辑（块冻结 + 靶向补丁）占优的条件**包括：(1) 原文已在线上享有自然搜索排名与词面耦合，全文重写极易破坏字面匹配（如 SAGEO Arena 中 AutoGEO 全文改写令 BM25 检索 Hit@20 暴跌 36%）；(2) 文稿包含高密度合规条款、财务/实测数据或品牌声明，需依托 SPLICE 式冻结块保证字节级原封不动；(3) 诊断出的缺陷稀疏且局部（如仅缺首段结论、标题实体或一两处事实补充），此时局部编辑不仅保真度高，还可显著压缩生成 Token（CES 在 CoEdIT 稀疏编辑上平均输出 41.8 tokens，对比全文重生成的 56.0 tokens）。相反，**全文重新生成（基于闭卷事实锚点的结构化重构）更具优势的条件**在于：(1) 面临高密度多跨度变更或严重碎片化草稿——CES 实证指出局部编辑脚本在密集多跨度场景下表现骤降，`EditPropBench` 亦表明局部补丁极易漏改跨段隐式表述，当原稿逻辑松散、关联证据被割裂在相隔数千字的多个章节时（触发高达 0.471 的碎片化惩罚），以原稿与事实库作为闭卷真值源重新进行篇章规划（Discourse Planning）并重构输出（再经原子级事实验证门控），反而比打数十个零散补丁更连贯且少矛盾；(2) 跨载体形态重构（如将企业官网产品手册转为知乎问答或微信公众号解读以适配国内引擎生态割裂）；(3) 输入本身仅为未经整理的提纲或零散素材，不存在历史搜索排名的沉没成本。

在**中文分词、长文切片与跨段落信息依赖**上，信息检索领域的最新消融实验亦揭示出直接可落地的操作准则。对于检索端测试沙盒，SQLite FTS5（BM25 精确字面/中文分词匹配数字与型号）叠加 `BGE-M3` 稠密向量 RRF 融合再配 `BGE-Reranker-v2-m3` 重排，在 Web RAG 基准上不仅优于单一稀疏或稠密路线，还稳定超越了纯截图多模态视觉 RAG 管线。对于长文切片，`arXiv:2610.10170`（`R-81`）通过安慰剂对照消融证实：**按文档原生章节结构切分并附加标题面包屑路径前缀（`[Title › Section › Subsection]`）**，在真实上下文 Token 预算下稳定击败昂贵的 Anthropic 式 LLM 情境说明补充（Wikipedia-FA +0.022、QASPER +0.012 `covnDCG@10`），而朴素的两阶段章节路由因首阶段章节召回崩溃（QASPER 仅 0.17–0.20）显著劣于扁平搜索（-0.033 / -0.015）。针对跨段落信息依赖，虽然 Jina AI 的 `Late Chunking`（`R-81`）通过先整篇长编码再按切块池化免去了 LLM 摘要开销，但独立复现亦报告其在抽取式基准 CovidQA 上骤降 21 个 nDCG 点；因此站在内容创作者一侧，最治本的策略不是押注下游搜索引擎内部实现了 Late Chunking，而是在文档写作优化阶段直接消除切块后的孤立语义残缺——即将关联证据聚合至连续段落（`R-80`）、在每节首句显式复述核心实体全称以替代裸代词（如“它/该方案”），并构建清晰的多级标题面包屑层级。

### 3.3 候选算法层级分类树（含 LLM 自动优化对象辨析）

下表按“文章自动优化所处的六大问题层级”组织候选算法分类树，同时精确区分大语言模型自动优化技术（5.5 节）究竟作用于**提示词**、**最终文章文本**还是**程序/执行流程**，以及是否需要训练模型权重：

| 一级问题层级 | 二级算法家族 | 三级代表算法与开源实现 | 作用对象 | 是否需训练权重 |
| --- | --- | --- | --- | --- |
| **L1：离线规律筛选与空间压缩层** | 统计学实验设计（DOE / OofA） | 全因子、部分因子、Plackett-Burman、Definitive Screening、D-最优 OofA / COA + Logistic PWO (`R-52`, `R-53`) | 算子主效应、交互与黄金顺序 | 否 |
| L1 | 离散与排列黑盒贝叶斯优化 | Order-2 BOCS / PSR (`R-54`)、COMBO (`R-55`)、Bounce (`R-56`)、BOPS / LAW2ORDER / Merge Kernel (`R-57`) | 策略子集组合与有序排列配置 | 否（轻量代理拟合） |
| L1 | 自动算法配置（AC / CASH） | SMAC3 (`R-64`)、irace / irace-evo (`R-64`)、Optuna + BoTorch (`R-58`)、Hyperband (`R-65`) | 超参数、阈值与条件配方配置 | 否 |
| L1 | 约束编程与惰性剪枝 | Google OR-Tools CP-SAT (`R-59`)、编译器惰性算子哈希剪枝 (`R-49`) | 合法组合/偏序约束与冗余跳过 | 否 |
| **L2：在线按文动态路由与选择层** | 个体级算法选择、超启发式与元学习 | Rice AS / AutoFolio (`R-64`)、Selection Hyper-Heuristics (`R-64`)、PFNs4BO / Meta-Learning 先验热启动 (`R-58`) | 文章诊断特征 → 最佳配方映射 | 轻量表格 ML（RF/XGB/Ridge） |
| L2 | 上下文与背包资源约束老虎机 | LinUCB (`R-65`)、Linear Thompson Sampling (`R-65`)、CBwK (`R-66`)、LDB-DF / DLPP (`R-67`) | 在线按文选配方 + 预算控制 + `no-op` | 仅在线轻量矩阵更新 |
| L2 | 预执行可恢复性门控与排序选优 | Return-or-Revise (`R-74`)、RAG 置信自关闭路由 (`R-23`)、Learning to Rank (成对版本排序) | 预判“改还是不改”与多版本择优 | 免训练阈值或轻量分类器/LoRA |
| **L3：单篇序贯排序与工作流编排层** | 精确、贪心与邻域序列搜索 | 小规模穷举 (K≤5)、有序/字符串子模贪心 (`R-60`)、局部搜索 / 模拟退火 / 禁忌搜索 | 单篇文章内有序算子执行链 | 否 |
| L3 | 树搜索与自动工作流发现 | AFlow (MCTS over Code, `R-69`)、MOSAIC (Shared MCTS, `R-47`)、Flow (AOV 动态更新, `R-69`)、MaAS (`R-69`) | **优化执行流程与代码工作流图** | 否（MaAS 含轻量超网控制器） |
| L3 | 程序与启发式自动发现 | FunSearch、EoH、AlphaEvolve、CodeEvolve (`R-70`) | **优化离散启发式决策程序代码** | 否 |
| **L4：LLM 推理期优化与文章编辑执行层** | 自动提示词优化（APO） | APE、OPRO、ProTeGi、EvoPrompt、DSPy/MIPROv2、TextGrad 默认模式、REMO (`R-71`)、GEPA (`R-21`) | **优化提示词/多步程序指令** | 否（推理期迭代；DSPy 可选微调） |
| L4 | 任意文本工件与块冻结演化 | `optimize_anything` (`R-72`)、SPLICE (`R-72`)、Self-Refine / Reflexion (`R-71`) | **可直接优化最终文章本体或分块** | 否（推理期迭代） |
| L4 | 可控最小文本编辑与级联核查 | LaserTagger、CoEdIT、Causal Edit Serialization (`R-77`)、EditPropBench 级联检查 (`R-78`) | **直接优化文章局部 span/句子** | 专用小模型需训；块补丁免训 |
| L4 | 检索感知结构优化原语 | 证据段落聚合 (`R-80`)、结构切片+标题路径 (`R-81`)、Late Chunking (`R-81`)、Stage-Aware (`R-09`) | 文档篇章结构、元字段与信息密度 | 否 |
| **L5：多目标硬约束门控与停止控制层** | 多目标与多源约束黑盒优化 | qNEHVI / MORBO (`R-61`)、SCBO / SafeOpt / MS-CMES (`R-62`)、NSGA-II/III / MOEA/D (`R-63`) | 2–3 个冲突目标帕累托集与硬约束 | 否（GP 轻量推理） |
| L5 | 闭卷事实一致性与反操纵门控 | FaStFact (`R-24`)、MiniCheck (`R-79`)、ATOMICCHECK (`R-40`)、VCR / C-GEO Guard (`R-19`, `R-38`) | 原子声明真值核验与修辞操纵惩罚 | 可选 0.4B–0.8B 现成 NLI 权重 |
| L5 | 形式化早停与轨迹风险控制 | ECR/EIR 反馈均衡 (`R-73`)、Conformal Thinking (`R-75`)、ToolChain-CRC (`R-75`)、Track-and-Stop (`R-65`)、CoRefine (`R-76`) | **决策何时停止优化或无望止损** | 否（仅需留出校准集标定） |
| **L6：黑盒评估、因果归因与离策略学习层** | 离策略评估与双重机器学习 | Open Bandit Pipeline (DM/IPW/DR/SwitchDR, `R-68`)、DoubleML / EconML / DoWhy (`R-68`) | 无偏复用历史日志估计新策略收益与 CATE | 轻量 ML 干扰项模型（RF/Lasso） |
| L6 | 延迟多智能体纠错稳定性 | 接地拉普拉斯验证剂量黄金比例界 (`R-76`) | 约束延迟反馈下的多智能体振荡 | 否 |

## 四、新增跨领域核心论文、算法与开源工程索引（R-45 至 R-83）

### 4.1 本轮跨领域检索元记录

- **检索执行日期**：2026 年 12 月 17 日。
- **检索来源渠道**：arXiv、OpenReview、ACL Anthology、PMLR、JMLR、JAIR、AAAI OJS、ACM/IEEE/MDPI/Frontiers/Nature、Google Patents、GitHub、PyPI、Hugging Face 及官方文档。
- **核心检索关键词组**：(1) 遍序与多算子调度：`"CompilerGym" OR "phase-ordering" compiler optimization ML 2025 2026`、`"RestoreAgent" OR "AgenticIR" sequence ordering multi-operator pipeline`、`"string submodular" OR "sequence submodular" maximization ordering greedy`；(2) 实验设计与组合/排列 BO：`"Order-of-Addition" experiment "pairwise ordering" PWO`、`"Bayesian optimization" permutation Mallows Kendall`、`"BOCS" Baptista Poloczek OR "COMBO" Oh OR "Bounce" Papenmeier`、`"Fractional Factorial" OR "Plackett-Burman" OR "D-optimal"`、`"OR-Tools" "CP-SAT" precedence scheduling`；(3) 多目标与元启发式：`"qNEHVI" OR "qLogNEHVI" BoTorch`、`"Constrained Bayesian Optimization" "SCBO" OR "SafeOpt"`、`"NSGA-II" "NSGA-III" "MOEA/D" pymoo`、`"MAP-Elites" pyribs`、`"CMA-ES" "Differential Evolution" "PSO" "ACO" sample efficiency`；(4) 老虎机、配置、停止与因果：`"LinUCB" "Thompson Sampling"`、`"Bandits with Knapsacks"`、`"Delayed Feedback" contextual bandit`、`"Hyperband" "Best-Arm Identification"`、`"SMAC3" "irace" "AutoFolio" "Hyper-Heuristics"`、`"Off-Policy Evaluation" "Doubly Robust" "Open Bandit Pipeline" "DoubleML" "EconML"`、`"Conformal Thinking" "Anytime-Valid Conformal Risk Control"`、`"Self-Refine" stopping error dynamics "Return or Revise"`；(5) 工作流、APO、局部编辑、IR 与硬件：`"AFlow" "MaAS" "ADAS" workflow`、`"FunSearch" "AlphaEvolve" "EoH"`、`"TextGrad" "OPRO" "ProTeGi" "EvoPrompt" "DSPy" "SPLICE" "optimize_anything"`、`"CoEdIT" "LaserTagger" "Causal Edit Serialization" "EditPropBench" "MiniCheck"`、`"Late Chunking" "Evidence Fragmentation" "Form Bias" "Document Structure" dense retrieval`、`"Qwen3-Reranker-4B" "bge-reranker-v2-m3" 8GB RTX 4070 VRAM`。

### 4.2 新增研究资产总索引表（R-45 至 R-83）

本表严格延续前两轮编号 `R-01`–`R-44`（已存在研究直接复用原编号不重复建档），新增 39 项跨领域文献、算法与开源工程从 `R-45` 编至 `R-83`，并显性标注已核验的原始链接与证据状态。

| 编号 | 研究 / 算法 / 开源框架名称 | 作者与发表载体（年份） | 标识符 (arXiv / DOI) 与版本 | 原始论文 / PDF 与开源仓库链接 | 核心跨领域定位与核验状态 |
| --- | --- | --- | --- | --- | --- |
| `R-45` | CompilerGym | Cummins et al. / CGO 2022 (Distinguished Paper) | CGO 2022 | `https://github.com/facebookresearch/CompilerGym` (MIT；2026-05-27 官方归档只读) | 编译器遍序优化标准化环境；已核官方源码页 README |
| `R-46` | MileStone (Multi-Objective Phase Ordering) | Sadr & Alidoost Nia / arXiv 2026.05 | `arXiv:2605.23435` | `https://arxiv.org/pdf/2605.23435` | 多目标 MDP + GCN 代理 + RL 帕累托遍序；已核一手 PDF |
| `R-47` | MOSAIC (Shared MCTS Multi-LLM Compiler Search) | arXiv 2026.02 | `arXiv:2602.01935v3` | `https://arxiv.org/html/2602.01935v3` | 语义保真变换有限视野 MDP + 共享 MCTS 协调异构 LLM；已核 HTML 片段 |
| `R-48` | AutoPass (Evidence-Guided LLM Agents) | Li, Ren, Tang, Zheng, Wang / arXiv 2026.06 | `arXiv:2606.20373v1` | `https://arxiv.org/pdf/2606.20373` | 免训练证据驱动多步遍序选择、重排、调参与终止；已核一手 PDF |
| `R-49` | Per-Pass Attribution & Inert Pass Pruning | arXiv 2026.06 | `arXiv:2606.31238v2` | `https://arxiv.org/html/2606.31238v2` | 惰性算子哈希剪枝（58/112 无效）与局部聚焦修复；已核 HTML |
| `R-50` | Protean Compiler (Fine-Grain Agile Phase Ordering) | ACM TACO 2026 | `arXiv:2602.06142v3` | `https://arxiv.org/html/2602.06142v3` | 细粒度作用域优化 + IR2Score 代理 + 子进程容错隔离；已核 HTML |
| `R-51` | RestoreAgent / Derain-Agent / AIR Review | Chen et al. (NeurIPS 2024); Derain-Agent (2026.03); AIR Review (2026.09) | `arXiv:2603.11866v1`; `preprints.org/202609.1256` | `https://arxiv.org/html/2603.11866v1`; `https://www.preprints.org/manuscript/202609.1256` | 多退化图像复原算子排序 + 空间强度调制 $\lambda^{(\ell)}$ + 反思回滚；已核原文 |
| `R-52` | Order-of-Addition (OofA) Design for LLM Prompting | Ying, Vazquez, Xu (UCLA / Tec Monterrey) / arXiv 2026.07 | `arXiv:2607.05537v1` | `https://arxiv.org/pdf/2607.05537` | Logistic PWO 模型 + $\text{GF}(q)$ D-最优 COA 部分顺序设计；已核一手 PDF 全部公式与实测 |
| `R-53` | Space-Filling Foldover OofA Designs (Kendall-$\tau$) | Hui Shao et al. / arXiv 2026.05/06 | `arXiv:2605.27248v2`; DOI `10.48550/arXiv.2605.27248` | `https://arxiv.org/pdf/2605.27248` | 反序 Foldover OofA 设计 + Mallows 核 GP 代理；已核摘要与方法片段 |
| `R-54` | BOCS & Parametrized Submodular Relaxation (PSR) | Baptista & Poloczek (ICML 2018); Deshwal et al. (2020) | `arXiv:1806.08838v2`; `arXiv:2008.08177` | `https://arxiv.org/pdf/2008.08177`; `https://github.com/baptistar/BOCS`; 原文印 `github.com/aryandeshwal/Submodular Relaxation BOCS`（需核连字符） | 二阶稀疏二元回归 BO + 最小割近端梯度采集（替代 $O(n^6)$ SDP）；已核一手 PDF |
| `R-55` | COMBO (Graph Cartesian Product Combinatorial BO) | Oh, Tomczak, Gavves, Welling / NeurIPS 2019 | `arXiv:1902.00448v2` | `https://arxiv.org/pdf/1902.00448`; `https://github.com/QUVA-Lab/COMBO` | 笛卡尔积图扩散核（线性化 GFT 特征分解）+ 马蹄先验自动特征选择；已核一手 PDF |
| `R-56` | Bounce (High-Dim Combinatorial & Mixed BO) | Papenmeier, Nardi, Poloczek / NeurIPS 2023 | NeurIPS 2023 | `https://proceedings.neurips.cc/paper_files/paper/2023/file/05d2175de7ee637588d1b5ced8b15b32-Paper-Conference.pdf`; `https://github.com/LeoIV/bounce` | 嵌套随机子空间分桶 + 混合离散连续信赖域 BO；已核一手 PDF |
| `R-57` | BOPS / LAW2ORDER / Merge Kernel Permutation BO | Deshwal et al. (AAAI 2022); Oh et al. (NeurIPS 2022); Xie & Chen (2025/2026.06) | `arXiv:2112.01049`; DOI `10.1609/aaai.v36i6.20604`; `arXiv:2507.13263v4` | `https://arxiv.org/pdf/2507.13263`; `https://openreview.net/pdf?id=LODRFJr96v`; `https://ojs.aaai.org/index.php/AAAI/article/download/20604/20363` | 排列空间 Mallows 核、$O(n\log n)$ 归并排序核与 k-DPP 批采集；已核一手 PDF |
| `R-58` | BoTorch & Optuna (v5.1.0) | Balandat et al. (NeurIPS 2020); Akiba et al. (KDD 2019) | `arXiv:1910.06403`; `arXiv:1907.10902` | `https://github.com/meta-pytorch/botorch` (MIT); `https://github.com/optuna/optuna` (v5.1.0) | 工业级贝叶斯优化与超参框架（含 `BoTorchSampler` 与 OptunaHub BOCS）；已核仓库与文档 |
| `R-59` | Google OR-Tools CP-SAT | Google OR-Tools v9.15 | 官方开源工具 | `https://github.com/google/or-tools` | 精确混合约束规划+SAT求解器（互斥、蕴含、可选区间、DFA 序列约束）；已核文档 |
| `R-60` | Ordered & String Submodular Maximization | Kleinberg, Ryu, Tardos (2022); Li, Van Over, Chong, Pezeshki (2024); Shi et al. (2023) | `arXiv:2203.00233`; `arXiv:2404.06669`; `arXiv:2212.13725v2` | `https://arxiv.org/pdf/2203.00233`; `https://arxiv.org/pdf/2404.06669`; `https://arxiv.org/pdf/2212.13725` | 序列次模贪心 $1/2$ 紧致界、可计算曲率界 $\beta_1/\beta_2$ 与鲁棒序列贪心；已核三篇 PDF |
| `R-61` | qNEHVI / MORBO / qHAX-MO-Hedge (MOBO) | Daulton et al. (NeurIPS 2021; UAI 2022); Sheikh (NeurIPS 2026) | `arXiv:2109.10964`; `arXiv:2609.31940` | `https://arxiv.org/pdf/2109.10964`; `https://proceedings.neurips.cc/paper_files/paper/2021/file/11704817e347269b7254e744b5e22dac-Supplemental.pdf`; `https://github.com/h7ris/MOBO-qHAX-MOHedge` | 噪声多目标批超体积提升（CBD 多项式化）、协调局部信赖域与对冲组合；已核一手 PDF 与仓库 |
| `R-62` | SCBO / SafeOpt / Multi-Source Constrained BO (MS-CMES) | Eriksson & Poloczek (AISTATS 2021); Berkenkamp et al. (2017); Maathuis et al. (2026.07) | `arXiv:1509.01066v4`; `arXiv:2607.00865v1` | `https://proceedings.mlr.press/v130/eriksson21a/eriksson21a.pdf`; `https://arxiv.org/pdf/2607.00865` | 可行优先汤普森采样、安全集扩张与跨源误差 GP 成本感知约束 BO；已核一手 PDF |
| `R-63` | pymoo (NSGA-II/III, MOEA/D) & pyribs (MAP-Elites/QD) | Deb et al. (2002/2014); Zhang & Li (2007); Blank & Deb (2020); Tjanaka et al. (GECCO 2023) | DOI `10.1109/ACCESS.2020.2990567`; `arXiv:2303.00191`; DOI `10.1145/3583131.3590374` | `https://github.com/anyoptimization/pymoo`; `https://github.com/icaros-usc/pyribs`; `https://arxiv.org/pdf/2303.00191` | 经典多目标演化与质量多样性开源库（明确揭示连续空间与高评估预算限制）；已核一手 PDF 与文档 |
| `R-64` | Algorithm Selection (Rice / AutoFolio), SMAC3, irace(-evo) & Hyper-Heuristics | Rice (1976); Burke et al. (2013); Lindauer et al. (JAIR 2015; JMLR 2022); López-Ibáñez et al. (2016; 2025) | DOI `10.1613/jair.4726`; `arXiv:2109.09831v2`; DOI `10.1016/j.orp.2016.09.002`; DOI `10.1057/jors.2013.71` | `https://arxiv.org/pdf/2109.09831`; `https://ml.informatik.uni-freiburg.de/wp-content/uploads/papers/15-JAIR-Autofolio.pdf`; `https://github.com/automl/SMAC3` (BSD); `https://github.com/automl/AutoFolio` | 个体级算法选择（VBS vs SBS）、随机森林 CASH 代理、迭代竞速与 LLM 协同演化；已核一手 PDF 与仓库 |
| `R-65` | LinUCB, Track-and-Stop (BAI) & Hyperband | Li et al. (WWW 2010); Garivier & Kaufmann (COLT 2016); Li et al. (JMLR 2018) | `arXiv:1003.0146v2`; `arXiv:1602.04589v2`; JMLR 18:1–52 | `https://arxiv.org/pdf/1003.0146`; `https://arxiv.org/abs/1602.04589`; `https://jmlr.org/papers/volume18/16-558/16-558.pdf` | 线性上下文老虎机、固定置信度最优臂识别停止准则与多保真连续减半；已核一手 PDF |
| `R-66` | Bandits with Knapsacks (BwK & CBwK) | Badanidiyuru, Kleinberg, Slivkins (2013/2017); Agrawal, Devanur, Li (COLT 2016) | `arXiv:1305.2545`; `arXiv:1506.03374`; `arXiv:1507.06738v2` | `https://arxiv.org/pdf/1305.2545`; `https://proceedings.mlr.press/v49/agrawal16.pdf` | 全局资源预算约束下的上下文决策、`no-op` 动作与对数级策略空间 Oracle 调用；已核两篇 PDF |
| `R-67` | Delayed Feedback Bandits (LDB-DF / NDB-DF & DLPP) | Wang, Lu, Dai et al. (2026.05); Liu, Kang, Lee (ICLR 2026) | `arXiv:2605.26554v1`; `arXiv:2510.00309v2` | `https://arxiv.org/pdf/2605.26554`; `https://arxiv.org/pdf/2510.00309` | 延迟/缺失偏好反馈的 IPW 去偏对偶老虎机与无界延迟分阶段剪枝；已核两篇 PDF |
| `R-68` | Open Bandit Pipeline (OPE) & DoubleML / EconML / DoWhy | Saito et al. (NeurIPS 2021 D&B); Chernozhukov et al. (2018); Bach et al. (JMLR 2022) | `arXiv:2008.07146v5`; DOI `10.1111/ectj.12097` | `https://arxiv.org/pdf/2008.07146`; `https://github.com/st-tech/zr-obp`; `https://github.com/DoubleML/doubleml-for-py`; `https://github.com/microsoft/EconML`; `https://github.com/microsoft/dowhy` | 离策略 DM/IPW/DR 评估框架与双重机器学习因果归因；已核一手 PDF 与官方文档 |
| `R-69` | AFlow, Flow, MaAS & ADAS (Automated Workflow Search) | Zhang, Xiang et al. (ICLR 2025 Oral); Flow (ICLR 2025); MaAS (2025); ADAS (2025) | `arXiv:2410.10762v4`; `arXiv:2501.07834v2` | `https://arxiv.org/pdf/2410.10762`; `https://github.com/FoundationAgents/AFlow` (MIT); `https://github.com/tmllab/2025_ICLR_FLOW` | 代码表征工作流 MCTS 搜索（$P_{\text{mixed}}$）、模块化动态调整与按问超网路由；已核一手 PDF 与仓库 |
| `R-70` | LLM-Based Algorithm Discovery (FunSearch, EoH, AlphaEvolve, CodeEvolve) | Romera-Paredes et al. (Nature 2024); Liu et al. (ICML 2024); Novikov et al. (2025); CodeEvolve (2025/2026) | `arXiv:2510.14150v6` | `https://arxiv.org/html/2510.14150v6` | 冻结 LLM + 确定性评估器在函数/代码空间进化启发式规则；已核原文与综述 |
| `R-71` | APO Family, DSPy/MIPROv2, TextGrad & REMO | Ramnath et al. (EMNLP 2025); Khattab et al. (ICLR 2024); Yuksekgonul et al. (Nature 2025); Wu & Qu (2025.09) | `2025.emnlp-main.1681`; `arXiv:2310.03714`; `arXiv:2406.07496`; DOI `10.1038/s41586-025-08661-4`; `arXiv:2508.18749v1` | `https://aclanthology.org/2025.emnlp-main.1681.pdf`; `https://arxiv.org/pdf/2508.18749`; `https://github.com/stanfordnlp/dspy` (MIT); `https://github.com/zou-group/textgrad` | 5 维 APO 分类体系、编译式管线与 TextGrad 27–29 个百分点过拟合诊断；已核一手 PDF 与文档 |
| `R-72` | SPLICE & `optimize_anything` | Acharya et al. (AWS 2026); Agrawal et al. (2026.05) | `arXiv:2605.19633v1` | `https://cdn.amazon.science/3c/ad/b05bffc943949b0a80d5590cf3d9/scipub-approval152129-47540012-splice-structured-prompt-local-iterative-combinatorial-evolution.pdf`; `https://arxiv.org/html/2605.19633v1` | 不可变块冻结 + 段落级双梯度精英束搜索（SPLICE）与任意文本工件帕累托反思进化；已核一手 PDF 与 HTML |
| `R-73` | Self-Correction as Feedback Control (ECR/EIR & ASC) | Aofan Liu & Jingxiang Meng (PKU / UChicago) / arXiv 2026.05 | `arXiv:2604.22273v2` | `https://arxiv.org/html/2604.22273v2` | 马尔可夫错误动力学均衡定理、5 种退化模式与验证优先提示词干预；已核 HTML 主文与定理 |
| `R-74` | Return or Revise? (Conditional Recoverability) | Motlagh, Anderson, Gwinnup, Erdmann (AFRL) / arXiv 2026.09 | `arXiv:2609.30087` | `https://arxiv.org/pdf/2609.30087` | 成对修补/损害净收益 $\Delta_I(x)$ 预测、冻结特征 vs LoRA 容量边界及直接 RAG 对照；已核一手 PDF |
| `R-75` | Conformal Thinking, Anytime-Valid CRC, Feasibility Audit & ToolChain-CRC | Wang et al. (ICML 2026); Hultberg et al. (2026.11); Kotte (2026.06); Opoku & Banahene (2026.06) | `arXiv:2602.03814v2`; `arXiv:2602.04364v2`; `arXiv:2606.29054`; `arXiv:2606.18467v1` | `https://arxiv.org/pdf/2602.03814`; `https://github.com/rishi-more-2003/conformal-serve`; `https://arxiv.org/pdf/2606.29054`; `https://arxiv.org/pdf/2606.18467` | 双阈值风险控制早停（降本约 50%）、弃权不可行下界 $A_0$ 与轨迹级 Noisy-OR 超鞅警报；已核三篇一手 PDF |
| `R-76` | CoRefine & Delayed Verification Stability in Multi-Agent Loops | CoRefine (2026.02); Igor Itkin (2026.06/09) | `arXiv:2602.08948v1`; `arXiv:2606.27409` | `https://arxiv.org/html/2602.08948v1`; `https://arxiv.org/pdf/2606.27409` | 三动作早停控制器（HALT/RETHINK/ALTERNATIVE）与延迟验证增益过载黄金比例失稳界；已核一手 PDF |
| `R-77` | LaserTagger, CoEdIT & Causal Edit Serialization (CES) | Malmi et al. (EMNLP 2019); Raheja et al. (EMNLP 2023); Louis Robinson (2026.10) | `arXiv:1909.01187`; `arXiv:2305.09857`; `arXiv:2610.22820v1` | `https://arxiv.org/pdf/2610.22820`; `https://github.com/google-research/lasertagger` | 显式定位 5 原子编辑操作、保护边界 $EB$ 与字符脚本 0.0% 有效性陷阱；已核一手 PDF 与仓库 |
| `R-78` | EditPropBench (Factual Edit Cascade Propagation) | Garvin Kruthof (TUM) / arXiv 2026.05 | `arXiv:2605.02083` | `https://arxiv.org/pdf/2605.02083` | 局部编辑引发的非局部定性陈述陈旧基准，揭示 29.5%–85.2% 级联漏改率；已核一手 PDF |
| `R-79` | MiniCheck (Grounded Fact-Checking) | Tang, Laban, Durrett / EMNLP 2024 | `arXiv:2404.10774v2`; `2024.emnlp-main.499` | `https://aclanthology.org/2024.emnlp-main.499.pdf`; `https://github.com/Liyan06/MiniCheck` | 0.4B–0.8B 轻量级闭卷句子事实验证（400 倍降本、本地 8GB 显存轻松驻留）；已核一手 PDF 与仓库 |
| `R-80` | Evidence Fragmentation in Chunked Retrieval | Saad Aloteibi / *Information* Nov 2026 | DOI `10.3390/info17111129` | `https://www.mdpi.com/2078-2489/17/11/1129/pdf` | 3 语料库 7 编码器 + BM25 受控实验，证实证据分散因果降召回达 0.471；已核一手 PDF |
| `R-81` | Document Structure, Late Chunking & Compositional RAG (LASAGNA / Web RAG) | Günther et al. (2024/2025); Kuehlkamp et al. (2026.10); LASAGNA (2026.10); Web RAG (2026.10) | `arXiv:2409.04701v3`; `arXiv:2610.10170v1`; `arXiv:2610.29722v1`; `arXiv:2610.37080v1` | `https://arxiv.org/pdf/2610.10170`; `https://github.com/jina-ai/late-chunking`; `https://arxiv.org/html/2610.29722v1`; `https://arxiv.org/html/2610.37080v1` | 安慰剂对照证实结构切片+标题路径优于 LLM 上下文与两阶段路由、5K→200K 规模迁移与 BM25+Dense+BGE 重排优势；已核一手 PDF/HTML |
| `R-82` | Form Bias in Information Retrieval and RAG | arXiv 2026.12.15 | `arXiv:2612.24877v1` | `https://arxiv.org/html/2612.24877` | 检索-重排-生成全链路形式偏置：扭曲事实的低困惑度改写更易获高检索分；已核 HTML 片段 |
| `R-83` | Conservative Q-Learning (CQL, Offline RL Reference) | Kumar, Zhou, Tucker, Levine / NeurIPS 2020 | `arXiv:2006.04779v3` | `https://arxiv.org/html/2006.04779v3` | 离线强化学习保守价值界基线（用于界定小样本 GEO 阶段暂缓离线 RL 的数据门槛）；已核元信息 |

   

## 五、高价值可迁移核心算法深度技术解剖

本节精选 8 项跨领域迁移价值最高、且精准对应“选什么、怎么组合、排什么顺序、何时停止”的核心算法进行源码与原论文级解剖。每项均完整涵盖所要求的 19 项工程与数学要素，采用“通俗算例与核心公式正文 + 结构化工程规格表 + 精简可执行伪代码”形式呈现，对无法从原始文献核实之处一律显式标记“待验证”。

### 5.1 添加顺序部分因子实验设计与逻辑成对排序模型（OofA-COA & Logistic PWO）

假设我们拥有 $q = 5$ 个有效的文章优化原子方法（1：事实增量注入、2：证据段落聚合、3：首段结论前置、4：结构元数据映射、5：冗余词句精简），全排列共 $5! = 120$ 种。若逐一测试开销过大，OofA 通过伽罗瓦域 $\text{GF}(5)$ 的代数对称性仅挑出 $N = q(q-1) = 20$ 种“成分正交”的代表顺序——确保每个方法出现在第 1–5 位的次数严格相等，且任意两方法 $(i, j)$ 的先后配对完全均衡。跑完这 20 组离线实验后，用逻辑回归拟合全部 10 个成对顺序系数 $\beta_{ij}$：一旦测出 $\beta_{1,5} \gg 0$（事实注入须先于精简），即可固化为偏序硬约束，免去在线盲试顺序的巨额开销。

数学上，设独立重复试验 $N_r$ 次的成功次数服从 $Y \sim \text{Bin}(N_r, p)$，成对排序伪因子定义为 $z_{ij} = 1$（若算子 $i$ 排在 $j$ 之前），否则为 $0$，组件两水平版本参数为 $w_i \in \{-1, +1\}$。逻辑 PWO 模型及基于 $\text{GF}(q) = \{\omega_0, \dots, \omega_{q-1}\}$ 构造 $q-1$ 个基本拉丁阵 $L_k$ 的公式为：

$$
\text{logit}\big(p(\mathbf{z}, \mathbf{w})\big) = \alpha_0 + \sum_{1 \le i < j \le q} \beta_{ij} z_{ij} + \sum_{i=1}^{q} \gamma_i w_i, \qquad l_{ij}^{(k)} = \omega_i + \omega_k \omega_j \;\; (k = 1, \dots, q-1)
$$

纵向拼接 $L_1, \dots, L_{q-1}$ 即得 $(q^2-q) \times q$ 父矩阵 $C_1$（最小成分正交表 COA）；固定前两列置换其余 $q-2$ 列可扩展至所需行数 $N$，并按 D-最优准则 $\max \det(X^\top X)$ 置换列序得到最高效设计 $F_{N,q}$。其中 $\beta_{ij}$ 量化“方法 $i$ 先于方法 $j$”的对数几率边际贡献，完整含二阶交互模型共有 $(q^2-q+2)(q^2+3q+4)/8$ 项。

| 解剖维度 | 技术规格与核验细节 |
| --- | --- |
| **英文全称 / 中文名称** | Order-of-Addition Component Orthogonal Array & Logistic Pairwise-Ordering Model / 添加顺序成分正交部分因子设计与逻辑成对排序模型 |
| **所属领域 / 原始论文** | 统计学实验设计（DOE）；Duoduo Danny Ying, Alan R. Vazquez, Hongquan Xu (2026.07, `arXiv:2607.05537v1`，扩展 Stokes & Xu 2022 与 Van Nostrand 1995) |
| **输入 / 输出** | 输入算子集 $\{1,\dots,q\}$（非素数幂可补虚拟空算子）、运行预算 $N$ 与评估函数；输出 $N$ 组顺序矩阵 $F_{N,q}$、显著成对偏序规则及最优排列 $\boldsymbol{\pi}^*$ |
| **时间 / 空间复杂度** | 构造最小 COA 为 $\mathcal{O}(q^3)$ 时间与空间；PWO 主效应回归维数 $p = 1 + q(q-1)/2$，拟合为 $\mathcal{O}(Np^2 + p^3)$（CPU 毫秒级）；实际瓶颈在 $N$ 次评估 |
| **收敛条件 / 理论保证** | 静态一次性实验设计无迭代收敛过程；统计保证为 D-最优最小化参数估计协方差行列式，且 COA 保证成对主效应正交无混杂 |
| **数据与硬件需求** | 离线仅需 $N \approx q(q-1)$ 组顺序（$q=5$ 需 20 组、$q=10$ 需 90 组）；普通单核 CPU（含 2C/2GB CVM）即可运行 |
| **开源实现与实验表现** | 原论文附 R/Python 复现脚本（独立仓库链接待从补充材料核验）；在 16-run LLM 提示词排序上，`gpt-4.1` 成功率 11.67% → 98.3%，`gemini-2.5-flash` 35% → 100% |
| **失败条件与可替代算法** | 高阶三元/四元顺序耦合占主导时主效应模型欠拟合，且学得的是跨语料共性偏序而非单篇定制；替代算法：Kendall-$\tau$ Foldover + Mallows GP（`R-53`）、排列 BO（`R-57`）、小规模全排列穷举（$q \le 4$） |

   Python

```
def oofa_coa_order_screening(operators, eval_fn, N_runs):
    q = len(operators)  # 若非素数幂，补齐虚拟 no-op 算子至最近素数幂
    C1 = build_galois_parent_matrix(q)  # 构造 (q^2 - q) x q 最小成分正交表
    F_design = optimize_d_criterion(expand_rows(C1, N_runs))
    X_pwo, y_succ = [], []
    for order in F_design:
        score = eval_fn([operators[idx] for idx in order])
        X_pwo.append(encode_pairwise_order_features(order))  # 长度 q*(q-1)/2
        y_succ.append(score)
    beta_hat, p_vals = fit_pwo_regression(X_pwo, y_succ)
    precedence_rules = [(i, j) for (i, j), p in p_vals.items() if p < 0.05]
    return precedence_rules, solve_max_pwo_order(beta_hat)
```

### 5.2 二阶组合贝叶斯优化与参数化子模松弛（Order-2 BOCS & PSR / COMBO）

当有效策略库扩充至 $n = 15$ 个原子方法（$2^{15} = 32,768$ 种开关组合，EMNLP 2026 `R-33` 已用于竞争感知 GEO） 时，单策略线性叠加经常失效（如“极限精简”与“事实扩充”强烈拮抗）。BOCS 通过稀疏二阶贝叶斯线性模型同时估计单个策略主收益 $\alpha_j$ 与两两交互系数 $\alpha_{ij}$（正为协同、负为冲突），利用马蹄先验自动压缩无关交互项防过拟合，并在每轮按汤普森采样求解二进制二次规划（BQP），通常 30–50 次评估即可锁定高收益低冲突的策略子集。

核心公式定义在 $\mathcal{X} = \{0,1\}^n$ 上，参数 $\boldsymbol{\alpha}$ 赋予马蹄先验，带 $L_1$ 策略数量惩罚的采集优化写作：

$$
f_{\boldsymbol{\alpha}}(\mathbf{x}) = \alpha_0 + \sum_{j=1}^{n} \alpha_j x_j + \sum_{1 \le i < j \le n} \alpha_{ij} x_i x_j, \qquad \mathbf{x}_{t+1} = \arg\min_{\mathbf{x} \in \{0,1\}^n} \; \mathbf{x}^\top A(\tilde{\boldsymbol{\alpha}})\mathbf{x} + \mathbf{b}(\tilde{\boldsymbol{\alpha}})^\top \mathbf{x} + \lambda \|\mathbf{x}\|_1
$$

为克服原版半定规划（SDP）高达 $\mathcal{O}(n^6)$ 的计算瓶颈，PSR（`R-54`）引入带参数矩阵 $\Lambda$ 的参数化子模松弛，内层由多项式时间**最小图割**求解、外层对 $\Lambda$ 做 5–10 步近端梯度下降。若策略包含多分类/序数参数或强三阶交互，则可切换至 COMBO（`R-55`）：在子图笛卡尔积 $\mathcal{G} = \bigsquare_{i=1}^m G(C_i)$ 上通过图傅里叶变换定义 ARD 扩散核 $K = \bigotimes_{i=1}^m \exp(-\beta_i L(G_i))$，将拉普拉斯特征分解从 $\mathcal{O}((\prod |V_i|)^3)$ 降至线性子图和 $\mathcal{O}(\sum |V_i|^3)$。

| 解剖维度 | 技术规格与核验细节 |
| --- | --- |
| **英文全称 / 中文名称** | Bayesian Optimization of Combinatorial Structures with Parametrized Submodular Relaxation / 二阶组合贝叶斯优化与参数化子模松弛（及图笛卡尔积组合 BO `COMBO`） |
| **所属领域 / 原始论文** | 离散组合贝叶斯优化；Baptista & Poloczek (ICML 2018, `arXiv:1806.08838v2`)；Deshwal et al. (2020, `arXiv:2008.08177`)；Oh et al. (NeurIPS 2019, `arXiv:1902.00448v2`) |
| **输入 / 输出** | 输入策略数 $n$、初始点集 $\mathcal{D}_0$、策略数量惩罚 $\lambda$ 与预算 $T$；输出最优策略组合 $\mathbf{x}^*$ 与可解释的两两协同/拮抗矩阵 $\hat{A}$ |
| **时间 / 空间复杂度** | 二阶特征维数 $p = 1 + n + n(n-1)/2$（$n=15$ 时 $p=121$）；后验采样 $\mathcal{O}(p^2 T_{\text{obs}} + p^3)$；采集端 SDP 为 $\mathcal{O}(n^6)$、PSR 降为 5–10 次最小图割（$n \le 20$ 时亦可直接交 CP-SAT 毫秒求解） |
| **收敛条件 / 理论保证** | 原论文未对马蹄先验 BOCS-PSR 给出有限样本全局收敛速率定理（标记为待验证；仅具汤普森采样贝叶斯启发直觉） |
| **数据与硬件需求** | 初始采样 10–15 组 + 迭代 15–35 轮（共 30–50 次评估）；纯 CPU 毫秒至秒级开销，0 显存占用，完全适配笔记本与 2C/2GB CVM |
| **开源实现与实验表现** | `github.com/baptistar/BOCS`、OptunaHub BOCS Sampler、`github.com/QUVA-Lab/COMBO`、原文 PSR 仓库（需核连字符）；EMNLP 2026 `R-33` 实证二阶 BOCS 在 32,768 GEO 空间超越一阶线性代理（PAWC 31.02 vs 30.63） |
| **失败条件与可替代算法** | 忽略算子顺序；存在强三阶交互时二阶模型欠拟合（须换 COMBO）；高噪单次采样污染交互项；替代算法：COMBO（`R-55`）、Bounce（`R-56`，高维混合空间）、SMAC3（`R-64`） |

   Python

```
def bocs_psr_optimize(n_ops, eval_fn, init_X, init_y, T_budget, l1_penalty, conflict_rules):
    D_X, D_y = list(init_X), list(init_y)
    for _ in range(T_budget):
        alpha_tilde = sample_horseshoe_posterior(expand_order2(D_X), D_y)
        A, b = build_bqp_matrices(alpha_tilde, l1_penalty)
        x_next = solve_bqp_via_psr_or_cpsat(A, b, constraints=conflict_rules)
        D_X.append(x_next); D_y.append(eval_fn(x_next))
    return D_X[argmax(D_y)], extract_interaction_matrix(D_X, D_y)
```

### 5.3 有序/字符串子模贪心最大化与可计算曲率界（Ordered & String Submodular Maximization）

在单篇文章上依次施加多步优化往往呈现边际收益递减：首步补齐标题实体与核心缺失事实获益最大，次步聚合分散证据仍有正提升，第 3–4 步再微调措辞则增益迅速趋近于零。如果收益函数满足“有序次模性”，我们无需穷举 $P(10,3)=720$ 条三步序列，每步贪心追加当前边际代理提升最大且通过硬门控的算子即可：在 $K=10, L=3$ 时最多评估 $10+9+8 = 27$ 次（叠加早停通常仅 12–18 次），在数学上享有严格近似下界，且可在运行结束后直接算出当前解距离未知全局最优解的实例级下界证书 $\beta_2$。

数学上，Ordered Submodularity（有序次模性，Definition 1 of `R-60`）要求对任意序列 $s_1\dots s_k$、位置 $i$ 与替换算子 $\bar{s}_i$ 满足：

$$
f(s_1 \dots s_i) - f(s_1 \dots s_{i-1}) \ge f(s_1 \dots s_i \dots s_k) - f(s_1 \dots s_{i-1} \bar{s}_i s_{i+1} \dots s_k)
$$

String Submodularity（字符串次模性，Definition 4 of `R-60`）要求前缀单调（$A \preceq B \Rightarrow f(A) \le f(B)$）与前缀边际递减（$f(Aj)-f(A) \ge f(Bj)-f(B)$）。经典有序贪心在有序次模下已被证明达到紧致的 $1/2$ 近似比（Proposition 5 of `R-60`）；在更弱的前缀可行假设 A1 与最优轨迹边际递减假设 A2 下，Theorem 2 给出**无需获知最优解 $O_K$ 的直接可计算下界 $\beta_2$**：

$$
\frac{f(G_K)}{f(O_K)} \ge \beta_2 = \frac{f(G_K)}{\sum_{k=1}^{K} \max_{s \in \mathcal{S}(G_{k-1})} f(s)}
$$

| 解剖维度 | 技术规格与核验细节 |
| --- | --- |
| **英文全称 / 中文名称** | Ordered Submodular & String Submodular Maximization / 有序次模与字符串次模序列最大化 |
| **所属领域 / 原始论文** | 组合优化与近似算法；Kleinberg, Ryu, Tardos (2022, `arXiv:2203.00233`)；Li, Van Over, Chong, Pezeshki (2024, `arXiv:2404.06669`)；Shi et al. (2023, `arXiv:2212.13725v2`) |
| **输入 / 输出** | 输入初始文章 $d_0$、算子库 $\mathcal{O}$、互斥/偏序规则、最大深度 $L_{\max}$ 与早停增益阈值 $\epsilon_{\text{stop}}$；输出有序轨迹 $G_\tau$、终稿 $d_\tau$ 与逼近下界 $\beta_2$ |
| **时间 / 空间复杂度** | 最多 $L_{\max}K - L_{\max}(L_{\max}-1)/2$ 次算子执行与评估（$K=10, L_{\max}=3$ 至多 27 次）；空间 $\mathcal{O}(K)$ 存当前步候选文稿 |
| **收敛条件 / 理论保证** | $L_{\max}$ 步内必然终止；非负有序次模下严格证明具紧致 $1/2$ 近似比，满足 A1、A2 下证明 $f(G_K)/f(O_K) \ge \beta_2$；**违反边际递减（强超模互补）时上述理论界失效** |
| **数据与硬件需求** | 零历史训练数据（天然抗冷启动）；适配本地 8GB 笔记本与外部 API |
| **开源实现与实验表现** | 约 40 行纯 Python 即可独立实现；在 `R-60` 任务调度算例（$K=3, N=5$）中，$\beta_2 = 0.7816$ 显著紧于曲率界 $\beta_1 = 0.5893$ 与传统 $(1-e^{-1}) = 0.6321$ |
| **失败条件与可替代算法** | 遇到“单用无益、合用暴涨”的强互补算子组合时短视漏检（需先封装复合宏算子或改束搜索）；评估噪声高于单步真实收益时易追逐噪声；替代算法：精英束搜索（`R-72`）、有限步 MCTS（`R-47`）、小规模穷举（$K \le 4$） |

   Python

```
def constrained_ordered_greedy(d0, ops, proxy_eval, hard_gate, L_max, eps_stop):
    u0 = proxy_eval(d0)  # 归一化收益 f(S) = proxy_eval(d_S) - u0，满足 f(empty) = 0
    d_curr, seq, curr_gain = d0, [], 0.0
    single_cache = {op: max(0.0, proxy_eval(apply_operator(d0, op)) - u0) for op in ops}
    step_max_singles = []
    for _ in range(L_max):
        valid_ops = filter_by_constraints(ops, seq)
        best_delta, best_op, best_doc = 0.0, None, None
        for op in valid_ops:
            cand = apply_operator(d_curr, op)
            if not hard_gate(cand, d0):
                continue
            delta = (proxy_eval(cand) - u0) - curr_gain
            if delta > best_delta:
                best_delta, best_op, best_doc = delta, op, cand
        if best_op is None or best_delta < eps_stop:
            break
        seq.append(best_op); d_curr = best_doc; curr_gain += best_delta
        step_max_singles.append(max(single_cache[op] for op in valid_ops))
    beta_2 = curr_gain / max(sum(step_max_singles), 1e-6)  # 仅在满足 A1/A2 时为严格下界
    return d_curr, seq, min(1.0, beta_2)
```

### 5.4 上下文线性老虎机与背包约束上下文老虎机（LinUCB & CBwK）

若系统需在有限总预算下持续处理数百至数千篇异构文章，逐篇跑 20–30 步在线搜索将面临显著延迟与账单压力。此时可将离线筛选出的 6–10 套高胜率有序配方（外加一个零开销零收益的 `no-op` 退出臂）设为离散动作集 $\mathcal{A}$。每当新文章到达，系统提取其 $d$ 维可观测诊断特征向量 $x_t$（篇幅、结构完整度、证据分散度、本地重排初分、目标平台编码），LinUCB 瞬时给出各配方的“预测期望收益 + 探索置信红利”，单篇仅需 1 次编辑调用即可完成按文路由；当叠加总 API 经费或编辑字数额度约束时，CBwK 通过资源对偶价格把昂贵配方集中倾斜给高边际收益文章，并将无望或已足够好的文章自动路由至 `no-op` 臂。

在 Disjoint LinUCB（`R-65`）中，为每个动作臂 $a$ 维护 $d \times d$ 信息矩阵 $A_a$（初值 $I_d$）与响应向量 $b_a$（初值 $\mathbf{0}_d$），闭式参数估计、选臂与秩一增量更新为：

$$
\hat{\theta}_a = A_a^{-1} b_a, \qquad p_{t,a} = \hat{\theta}_a^\top x_{t,a} + \alpha \sqrt{x_{t,a}^\top A_a^{-1} x_{t,a}}, \qquad A_{a_t} \leftarrow A_{a_t} + x_{t,a_t} x_{t,a_t}^\top, \;\; b_{a_t} \leftarrow b_{a_t} + r_t x_{t,a_t}
$$

在引入全局资源预算 $\sum_{t=1}^T \mathbf{v}_t(a_t) \le B\mathbf{1}$ 与 `no-op` 臂的 CBwK（`R-66`）中，最优混合策略 benchmark 定义为 $P^* = \arg\max_{P \in \mathcal{C}(\Pi)} T R(P) \; \text{s.t.} \; T V(P) \le B\mathbf{1}$；算法用重要性采样构造无偏估计量 $\hat{r}_\tau(a) = \frac{r_\tau(a_\tau)}{p_\tau(a_\tau)}\mathbb{I}\{a_\tau=a\}$ 与 $\hat{\mathbf{v}}_\tau(a)$，在各轮次通过拉格朗日松弛调用 Arg Max Oracle 求解受限混合策略并平滑采样 $\tilde{Q}_\mu(a|x) = (1-K\mu)\tilde{Q}(a|x) + \mu$。

| 解剖维度 | 技术规格与核验细节 |
| --- | --- |
| **英文全称 / 中文名称** | Linear Upper Confidence Bound & Contextual Bandits with Knapsacks / 线性上下文上置信界算法与背包约束上下文多臂老虎机 |
| **所属领域 / 原始论文** | 在线序列决策与资源约束学习；Li, Chu, Langford, Schapire (WWW 2010, `arXiv:1003.0146v2`)；Badanidiyuru, Kleinberg, Slivkins (`arXiv:1305.2545`)；Agrawal, Devanur, Li (COLT 2016, `arXiv:1506.03374`) |
| **输入 / 输出** | 输入文章特征向量 $x_t \in \mathbb{R}^d$、配方臂集 $\mathcal{A}$（含 `no-op`）、剩余预算 $B_{\text{rem}}$；输出单次选定配方 $a_t$ 与采样探索概率 $p_t(a_t)$ |
| **时间 / 空间复杂度** | LinUCB 用 Sherman-Morrison 增量维护逆矩阵 $A_a^{-1}$ 仅需 $\mathcal{O}(Kd^2)$ 时间与空间（直接求逆为 $\mathcal{O}(Kd^3)$，原论文亦建议定期缓存 $A_a^{-1}$）；CBwK 需 $\tilde{\mathcal{O}}(d_r\sqrt{KT\ln |
| **收敛条件 / 理论保证** | 平稳 i.i.d. 与线性奖励下严格证明：LinUCB 遗憾 $\tilde{\mathcal{O}}(\sqrt{KdT})$（OFUL $\tilde{\mathcal{O}}(d\sqrt{T})$）；BwK 极小极大最优遗憾 $\tilde{\mathcal{O}}(\text{OPT}\sqrt{m/B} + \sqrt{m\cdot\text{OPT}})$；CBwK 高概率遗憾 $\mathcal{O}((\text{OPT}/B+1)\sqrt{KT\ln(d_r T |
| **数据与硬件需求** | 冷启动需约 $5K\text{–}10K$ 篇反馈或沙盒暖启动；内存占用不足 1MB、毫秒级延迟，**完全可直接部署于现有 2C/2GB 腾讯云 CVM** |
| **开源实现与实验表现** | Vowpal Wabbit、`github.com/st-tech/zr-obp 或 40 行 NumPy 实现；Yahoo! 3,300 万条新闻推荐日志与 20–40 维基准均验证其高效率 |
| **失败条件与可替代算法** | 非线性特征交互严重时欠拟合；平台漂移违背平稳假设（需加遗忘折扣因子）；未校正的长延迟反馈导致偏置；替代算法：Linear Thompson Sampling（批延迟更鲁棒）、AutoFolio 离线路由（`R-64`） |

   Python

```
class BudgetAwareLinUCB:
    def __init__(self, arms, d, alpha=0.5, lambda_cost=0.0):
        self.A_inv = {a: np.eye(d) for a in arms}
        self.b = {a: np.zeros(d) for a in arms}
        self.alpha, self.lambda_cost = alpha, lambda_cost  # 可按剩余预算比例动态更新对偶价格

    def select_arm(self, x, arm_costs, rem_budget):
        scores = {}
        for a, cost in arm_costs.items():
            if cost > rem_budget:
                continue
            theta = self.A_inv[a] @ self.b[a]
            ucb = float(theta @ x + self.alpha * np.sqrt(x @ self.A_inv[a] @ x))
            scores[a] = ucb - self.lambda_cost * cost
        chosen = max(scores, key=scores.get)
        return chosen, scores

    def update(self, a, x, reward):
        Ax = self.A_inv[a] @ x
        self.A_inv[a] -= np.outer(Ax, Ax) / (1.0 + float(x @ Ax))  # Sherman-Morrison O(d^2)
        self.b[a] += reward * x
```

### 5.5 延迟反馈逆倾向加权对偶老虎机与双重稳健离策略评估（LDB-DF & DR-OPE）

真实公网生成式搜索验证同时存在三大统计陷阱：一是平台版本漂移使绝对分数高度不稳定，但将优化稿与原稿并置进行成对胜负对决（Dueling）则稳定得多；二是公网抓取与引用归因常延迟 7–30 天甚至永久缺失，若直接将未到达反馈视作 0 分会系统性歧视“收录慢但后劲强”的策略；三是每次测试全新路由规则都重新在线试错成本过高。LDB-DF（`R-67`）采用 Bradley-Terry-Luce（BTL）成对偏好模型加逆倾向加权（IPW）消除延迟截断偏置，而 DR-OPE（`R-68`）则能零线上风险地利用历史带探索概率日志，离线无偏评估任意新路由策略的预期收益。

核心数学定义如下：在 LDB-DF 中，候选策略对 $(x_{t,1}, x_{t,2})$ 的偏好概率为 $P(x_{t,1} \succ x_{t,2}) = \mu(\theta^\top(\phi(x_{t,1}) - \phi(x_{t,2})))$，其中 $\mu(z)=(1+e^{-z})^{-1}$；设随机延迟为 $D_t$、等待窗口上限为 $M$、窗内到达概率 $\rho = P(D_t \le M)$，则时刻 $t$ 对历史第 $s$ 轮反馈的 IPW 校正权重与基于日志 $\mathcal{D} = \{(x_i, a_i, r_i)\}_{i=1}^n$ 的双重稳健离策略估计量（DR-OPE）分别为：

$$
\omega_{s,t} \triangleq \frac{\mathbb{I}\{D_s \le \min(M, t-s)\}}{\rho}, \qquad \hat{V}_{\text{DR}}(\pi_e; \mathcal{D}, \hat{q}) = \frac{1}{n} \sum_{i=1}^{n} \left[\hat{q}(x_i, \pi_e) + \frac{\pi_e(a_i \mid x_i)}{\pi_b(a_i \mid x_i)}\Big(r_i - \hat{q}(x_i, a_i)\Big)\right]
$$

若延迟无界或可能永久缺失（$\tau_t \in \mathbb{N}\cup\{\infty\}$），ICLR 2026 的 DLPP（`R-67`）进一步通过惰性缓存队列与分阶段等量观测剪枝保证置信半径不致过早塌缩。

| 解剖维度 | 技术规格与核验细节 |
| --- | --- |
| **英文全称 / 中文名称** | Linear/Neural Dueling Bandits with Delayed Feedback (LDB-DF) & Doubly Robust Off-Policy Evaluation (DR-OPE) / 延迟反馈逆倾向对偶老虎机与双重稳健离策略评估 |
| **所属领域 / 原始论文** | 延迟反馈在线偏好学习与因果离策略评估；Wang, Lu, Dai et al. (2026.05, `arXiv:2605.26554v1`)；Liu, Kang, Lee (ICLR 2026, `arXiv:2510.00309v2`)；Saito et al. (NeurIPS 2021 D&B, `arXiv:2008.07146v5`) |
| **输入 / 输出** | LDB-DF 输入特征对、观察窗 $M$ 与到达率 $\rho$，输出无偏偏好参数与待测臂对；DR-OPE 输入带记录探索概率 $p_b$ 的历史日志与候选新策略 $\pi_e$，输出离线价值估计与置信区间 |
| **时间 / 空间复杂度** | LDB-DF 每轮正则逻辑回归与置信椭球更新为 $\mathcal{O}(t d^2 + d^3)$（具体优化器迭代步数复杂度原文未单列，待验证）；DR-OPE 取决于轻量奖励回归拟合（$n \le 10^4$ 时 CPU 秒级） |
| **收敛条件 / 理论保证** | 已知 $\rho$ 与 BTL 模型下，Theorem 4.1 证明 LDB-DF 遗憾 $\tilde{\mathcal{O}}(\frac{M}{\rho\kappa_\mu} d\sqrt{T})$；DR-OPE 在覆盖假设（$\pi_b > 0$）下只要 $\hat{q}$ 或权重 $w$ 之一一致即具统计一致性与半参数有效性 |
| **数据与硬件需求** | **硬前提**：线上日志必须强制留存探索选择概率 $p_b(a_i \mid x_i) > 0$；纯 CPU 零显存开销，适配本地笔记本与 2C/2GB CVM |
| **开源实现与实验表现** | `github.com/st-tech/zr-obp`（含 DM/IPW/SNIPW/DR/SwitchDR/DRos/Cascade-DR）、`DoubleML`、`EconML；ZOZOTOWN 真实日志验证交叉拟合 SwitchDR/DRos 稳健平衡偏差与方差 |
| **失败条件与可替代算法** | 到达率 $\rho$ 跨网站权威度剧烈异质却当常数处理；新策略 $\pi_e$ 过度偏离历史 $\pi_b$ 致权重爆炸；多篇文章争同一词池违背无干扰假设；替代算法：DoubleML（`R-68`）、配对冻结快照随机 A/B（`R-34`） |

   Python

```
def evaluate_new_policy_dr_ope(logged_data, pi_e, clip_tau=10.0):
    # logged_data 仅纳入已完成等待窗或经 IPW 校正的记录 (x, a, r, p_b)
    dr_terms = []
    for train_idx, val_idx in k_fold_split(logged_data, K=5):
        q_hat = fit_ridge_or_rf_reward_model(logged_data[train_idx])
        for x, a, r, p_b in logged_data[val_idx]:
            dm_val = sum(pi_e(act, x) * q_hat.predict(x, act) for act in ALL_ARMS)
            w = min(pi_e(a, x) / max(p_b, 1e-3), clip_tau)  # Switch/裁剪防方差爆炸
            dr_terms.append(dm_val + w * (r - q_hat.predict(x, a)))
    return float(np.mean(dr_terms)), float(1.96 * np.std(dr_terms) / np.sqrt(len(dr_terms)))
```

### 5.6 多信息源约束贝叶斯优化与噪声超体积多目标优化（MS-CMES & qNEHVI / SCBO）

现实研发拥有一廉一贵两类反馈源：本地 8GB 显卡运行 `BGE-Reranker-v2-m3` 与 `MiniCheck` 边际货币费用近乎为零但存在分布偏差（辅助源 $l=0$），而调用真实商业 AI 搜索引擎重复采样十余次测引用率极其昂贵（目标源 $l=L$）。MS-CMES（`R-62`）通过联合高斯过程显式拟合辅助源相对真实源的偏差函数 $\Delta^{(l)}(\mathbf{x})$，按“单位查询成本的可行信息增益”自动决定下一轮查本地代理还是花预算查真实平台；同时，借助 qNEHVI（`R-61`）与 SCBO（`R-62`）可在不编造人为加权总分的前提下，在 2–3 个冲突目标上直接产出严格满足事实/重排硬约束的帕累托候选稿。

核心公式包含 MS-CMES 跨源协方差核、qNEHVI 缓存盒分解（CBD）批超体积提升与 SCBO 的 `bilog` 边界放大约束变换：

$$
\Sigma\big((l,\mathbf{x}), (l',\mathbf{x}')\big) = \Sigma_L(\mathbf{x},\mathbf{x}') + \delta(l,l')\Sigma_l(\mathbf{x},\mathbf{x}'), \qquad \hat{\alpha}_{\text{qNEHVI}}(X_{\text{cand}}) = \frac{1}{N} \sum_{t=1}^{N} \text{HVI}\!\left(\tilde{\mathbf{f}}_t(X_{\text{cand}}) \;\middle|\; \mathcal{P}_t\right)
$$

$$
\text{bilog}(y) = \text{sgn}(y)\ln(1 + |y|)
$$

SCBO 在信赖域内执行可行优先汤普森采样：若后验样本中存在满足全部约束 $c_\ell(\mathbf{x}) \le 0$ 的可行集 $\hat{F}$ 则从中最小化目标，否则优先最小化总违背量 $\sum_\ell \max\{\hat{c}_\ell(\mathbf{x}), 0\}$。

| 解剖维度 | 技术规格与核验细节 |
| --- | --- |
| **英文全称 / 中文名称** | Multi-Source Constrained Max-value Entropy Search (MS-CMES), Parallel Noisy Expected Hypervolume Improvement (qNEHVI) & Scalable Constrained BO (SCBO) |
| **所属领域 / 原始论文** | 多目标、约束与多保真贝叶斯优化；Daulton et al. (NeurIPS 2021; UAI 2022 MORBO)；Eriksson & Poloczek (AISTATS 2021)；Maathuis et al. (2026.07, `arXiv:2607.00865v1) |
| **输入 / 输出** | 输入候选配置空间、各信息源查询成本 $\lambda(\mathbf{x}, l)$、参考点 $\mathbf{r}$ 与历史观测；输出下一步待查 $(\mathbf{x}_t, l_t)$ 与可行帕累托前沿 $P_{\text{feas}}$ |
| **时间 / 空间复杂度** | qNEHVI 采用 CBD 将批采集时间由 IEP 指数级 $\mathcal{O}(N_{\text{opt}}NM n^M 2^q q)$ 降至多项式级 $\mathcal{O}(N_{\text{opt}}NM(n+q)^M q)$、空间 $\mathcal{O}(MN(n+q)^M)$；全局 GP 推理 $\mathcal{O}(n^3)$（MORBO 局部信赖域降至 $\mathcal{O}(n_T^3)$）；SCBO 原文未给出显式渐近界（待验证） |
| **收敛条件 / 理论保证** | qNEHVI 为一步贝叶斯最优，因期望随机超体积提升具归一化单调次模性，顺序贪心批选点享有标准次模贪心近似界；MS-CMES/SCBO 在离散文本配置上的全局收敛率待验证 |
| **数据与硬件需求** | 高样本效率（离线策略调优或高价值核心文稿约 20–80 次混合评估）；BoTorch 在本地 Ryzen 9 CPU 即可轻松运行，不占 8GB 显卡槽位 |
| **开源实现与实验表现** | `github.com/meta-pytorch/botorch` (MIT)、`github.com/h7ris/MOBO-qHAX-MOHedge` (NeurIPS 2026)、Optuna `BoTorchSampler；MS-CMES 在辅助源弱相关甚至零相关时仍不劣于单源 GP（击败 KOH 与 MTGP），SCBO 在 10–50 约束上大幅击败 cEI 与 CMA-ES |
| **失败条件与可替代算法** | 目标维数 $M > 4$ 时超体积分解变慢（须压缩目标维数或换 `qLogNParEGO` / `MO-Hedge）；应用于离散策略变量必须替换连续 RBF 核为离散/排列核；替代算法：MORBO（高维多目标）、SMAC3 多目标模式 |

   Python

```
def multi_source_constrained_mobo(candidates, eval_proxy, eval_real, budget_cost):
    D_proxy, D_real = init_evaluations(candidates, eval_proxy, eval_real)
    spent = 0.0
    while spent < budget_cost:
        gp_obj, gp_con = fit_multi_source_gp(D_proxy, D_real)  # 约束经 bilog 变换
        x_next, src = argmax_cost_weighted_qnehvi_feas(candidates, gp_obj, gp_con)
        if src == "proxy":
            y_v, c_v = eval_proxy(x_next); D_proxy.append((x_next, y_v, c_v)); spent += COST_PROXY
        else:
            y_v, c_v = eval_real(x_next); D_real.append((x_next, y_v, c_v)); spent += COST_REAL
    return extract_feasible_pareto_front(D_real)
```

### 5.7 反馈控制均衡判据与共形风险双阈值早停（ECR/EIR & Conformal Thinking / ToolChain-CRC）

这一组 2026 年控制理论与分布无关风险控制算法直接回答“**什么时候必须停止优化**”。第一，每轮文章修改既有概率修复缺陷（错误修复率 $\text{ECR}$），也有概率改坏原本正确的事实或检索词面（错误引入率 $\text{EIR}$）；一旦基础达标率已经较高，哪怕仅 2% 的改坏率也会让持续迭代的期望净收益跌破零。第二，单设“达标即停”的上阈值无法阻止系统在死胡同页面（如高域名壁垒的系统性排斥页）上空转耗尽预算，必须叠加随步数上升的**动态下阈值进度曲线**，连续不达进度立刻止损回退。第三，只监测终稿可读性会漏掉上游检索偏移或事实抽取失误，需通过 Noisy-OR 全链路轨迹风险与超鞅警报实现在线熔断。

核心公式涵盖马尔可夫净收益零点定理（Theorem 1 of `R-73`）、双阈值 Hoeffding UCB 校准（`R-75` Conformal Thinking）、弃权不可行下界（Corollary 2 of `R-75` `arXiv:2606.29054`）与轨迹风险分解（Proposition 1 of `R-75` ToolChain-CRC）：

$$
\text{NB}(k+1) = 0 \iff \frac{\text{ECR}(k)}{\text{EIR}(k)} = \frac{\text{Acc}(k)}{1 - \text{Acc}(k)}, \qquad \text{Risk}_{\text{UCB}}(V, s, \lambda) = \widehat{\text{Risk}}(V, s, \lambda) + \sqrt{\frac{\log(1/\delta)}{2n}} \le \varepsilon
$$

$$
\text{不可行边界：}\; \mu > \alpha + \beta(M - \alpha), \qquad S_i^{\text{traj}} = 1 - \prod_{j=1}^{T_i}(1 - S_{i,j}), \qquad \mathbb{E}[A R^{\text{traj}}] = \mathbb{E}[AV] + \mathbb{E}[A(1-V)U]
$$

| 解剖维度 | 技术规格与核验细节 |
| --- | --- |
| **英文全称 / 中文名称** | Markov Error-Dynamics Equilibrium, Conformal Thinking Dual-Threshold Stopping & ToolChain-CRC / 马尔可夫误改均衡控制、共形双阈值早停与工具链轨迹风险控制 |
| **所属领域 / 原始论文** | 反馈控制理论与共形风险控制；Liu & Meng (2026.05, `arXiv:2604.22273v2`)；Wang et al. (ICML 2026, `arXiv:2602.03814v2`)；Kotte (2026.06, `arXiv:2606.29054`)；Opoku & Banahene (2026.06, `arXiv:2606.18467v1`) |
| **输入 / 输出** | 离线输入 $n \ge 100$ 条留出校准轨迹与目标风险 $(\varepsilon^+, \varepsilon^-, \delta)$，输出标定阈值 $(\hat{\lambda}^+, \hat{c}, \hat{\lambda}_{\text{risk}})$；在线每步输出三值控制令：`ACCEPT_HALT` / `CONTINUE` / `ABORT_FALLBACK` |
| **时间 / 空间复杂度** | 离线网格标定 $\mathcal{O}( |
| **收敛条件 / 理论保证** | 校准集与测试集满足 i.i.d. 可交换时，严格证明有限样本分布无关高概率风险界 $P(R \le \varepsilon) \ge 1-\delta$，超鞅警报 $M_t \ge 1/\delta$ 由 Ville 不等式保证任意时刻误报率 $\le \delta$；分布漂移下退化为含 Wasserstein-1 距离的近似界 $\alpha + L\cdot W_1(P_t, P_{w,t})$ |
| **数据与硬件需求** | 需留出同分布校准集（建议 $n \ge 100\text{–}200$ 篇，样本过小会令 Hoeffding 裕度过宽致无法认证）；纯 CPU 微秒级运行 |
| **开源实现与实验表现** | `github.com/rishi-more-2003/conformal-serve[cite: 100]；`Conformal Thinking` 在混合难/不可解题集上削减约 50% Token；`R-73` Verify-First 干预将 GPT-4o-mini 的 EIR 压至 0%，扭转 -6.2 个百分点退化为 +0.2 个百分点（$p < 10^{-4}$） |
| **失败条件与可替代算法** | 代理置信度与真实效果脱节（忠实控制错误指标）；基线风险已超 Kotte 边界（`R-75` 在 31/44 基准上即不可认证）；替代算法：`Track-and-Stop` Chernoff 准则（`R-65`）、`CoRefine` 三动作早停（`R-76`）、`Return-or-Revise` 预门控（`R-74`） |

   Python

```
def calibrate_dual_thresholds(cal_trajs, eps_pos, eps_neg, delta=0.05):
    ucb_margin = math.sqrt(math.log(1.0 / delta) / (2.0 * len(cal_trajs)))
    lam_plus = min(l for l in LAM_GRID if emp_upper_risk(cal_trajs, l) + ucb_margin <= eps_pos)
    c_hat = max(c for c in C_GRID if emp_lower_risk(cal_trajs, lam_plus, c) + ucb_margin <= eps_neg)
    return lam_plus, c_hat

def online_stopping_controller(step_t, gain_trace, step_risks, lam_plus, c_hat, lam_risk, eir, ecr, acc):
    if (1.0 - math.prod(1.0 - r for r in step_risks)) > lam_risk:
        return "ABORT_FALLBACK"  # Noisy-OR 轨迹风险越界熔断
    if eir > 0 and (ecr / eir) <= (acc / max(1.0 - acc, 1e-6)):
        return "ACCEPT_HALT"     # 批级误改均衡判定继续改写净收益 <= 0
    if gain_trace[-1] >= lam_plus:
        return "ACCEPT_HALT"     # 上阈值达标收手
    if step_t >= 1 and gain_trace[-1] < c_hat * step_t:
        return "ABORT_FALLBACK"  # 动态下阈值进度不足，止损无望页面
    return "CONTINUE"
```

### 5.8 块结构不可变约束局部组合进化与自动工作流搜索（SPLICE & AFlow / GEPA）

在推理期离散文本与流程优化中，SPLICE（`R-72`）与 AFlow（`R-69`）分别代表“文章/指令块级可控进化”与“多步骤代码工作流搜索”两类最成熟的免训练范式。SPLICE 把文本显式表示为分块状态 $x = (v_1, \dots, v_m, \pi)$，将包含一手实证数据、法律红线与品牌事实的块锁死为不可变冻结块 $I_{\text{imm}}$（$|V_i|=1$，编辑图上物理不可达），仅对可变块 $I_{\text{mut}}$ 施加段落级双文本梯度（保留优点与修复缺陷），并以带长度惩罚与异谱系多样性槽位的精英束搜索防止坍缩。AFlow 则把多步处理管线表示为可执行 Python 代码图，用带混合软概率选择 $P_{\text{mixed}}(i)$ 的 MCTS 离线自动发现最佳节点组合、条件分支与审查重试结构。

核心公式分别为 SPLICE 冻结约束目标与 AFlow MCTS 节点混合选择概率：

$$
\max_{x=(v_1,\dots,v_m,\pi)} \; \widehat{U}(x; D_{\text{val}}) - \eta \cdot \text{LenRatio}(x, x_0) \quad \text{s.t.} \quad v_i \equiv v_i^{(0)}, \;\; \forall i \in I_{\text{imm}}
$$

$$
P_{\text{mixed}}(i) = \lambda \cdot \frac{1}{n} + (1 - \lambda) \cdot \frac{\exp\!\big(\alpha \cdot (s_i - s_{\max})\big)}{\sum_{j=1}^{n} \exp\!\big(\alpha \cdot (s_j - s_{\max})\big)} \quad (\text{默认 } \lambda=0.2, \alpha=0.4)
$$

| 解剖维度 | 技术规格与核验细节 |
| --- | --- |
| **英文全称 / 中文名称** | Structured Prompt Local Iterative Combinatorial Evolution (SPLICE) & Automated Agentic Workflow Generation (AFlow) / 块结构不可变约束局部组合进化与自动工作流 MCTS 搜索 |
| **所属领域 / 原始论文** | 离散自然语言优化与自动工作流搜索；Acharya et al. (AWS 2026, SPLICE)；Zhang, Xiang et al. (ICLR 2025 Oral, `arXiv:2410.10762v4`, AFlow)；Agrawal et al. (2026.05, `arXiv:2605.19633v1`, `optimize_anything`) |
| **输入 / 输出** | SPLICE 输入分块文稿/提示词、冻结掩码与评估器，输出高分且冻结块字节无损的精英束；AFlow 输入算子集 $O$、评估器 $G$ 与数据划分 $(D_V, D_T)$，输出最优 Python 工作流 $W^*$ |
| **时间 / 空间复杂度** | SPLICE 单轮 $\mathcal{O}(W \cdot |
| **收敛条件 / 理论保证** | SPLICE 在缓存确定性评分下保证束首得分单调不降；两者在一般自然语言空间上**均无全局最优收敛证明**（AFlow 采用 Top-$k$ 连续 $n$ 轮无改进早停） |
| **数据与硬件需求** | 零权重训练，纯 API + 本地校验运行；AFlow 离线搜索需控制验证集规模与总调用上限（ICLR 审稿人指出原论文未充分披露搜索期开销） |
| **开源实现与实验表现** | AFlow MIT 开源 `github.com/FoundationAgents/AFlow[cite: 90]；GEPA/`optimize_anything`MIT 开源`github.com/gepa-ai/gepa；SPLICE 官方仓库链接待核验。SPLICE 在 7 基准 4 胜 3 平，较 GEPA 减少 2.9 倍完成 Token；AFlow 胜手写工作流 5.7%，小模型以 GPT-4o 4.55% 美元推理成本击败 GPT-4o |
| **失败条件与可替代算法** | SPLICE 在 GPQA 上优化开销达 Best-of-10 的 12–41 倍而仅高 1.3 个百分点；AFlow 发现的工作流具模型依赖性；替代算法：GEPA 离线提示词进化（`R-21`）、Best-of-N + 本地重排过滤、OR-Tools CP-SAT 规则编排 |

   Python

```
def splice_block_article_opt(blocks, immutable_mask, eval_fn, steps=3, beam_w=2, k_edits=2):
    beam = [(blocks, eval_fn(blocks), "root")]
    for _ in range(steps):
        candidates = list(beam)  # 精英保留：束首不退化
        for state, _, lineage in beam:
            critiques = dual_section_critique(state, immutable_mask)
            for idx in range(len(state)):
                if immutable_mask[idx]:
                    continue  # 物理不可达：冻结核心事实块严禁触碰
                for var in propose_block_edits(state, idx, critiques[idx], k=k_edits):
                    new_state = state[:idx] + [var] + state[idx + 1:]
                    score = eval_fn(new_state) - ETA * length_ratio_penalty(new_state, blocks)
                    candidates.append((new_state, score, f"{lineage}->{idx}"))
        beam = select_elitist_with_diversity_slots(candidates, beam_w)
    return beam[0][0]
```

### 5.9 支撑组件速览：OR-Tools CP-SAT 精确约束求解与局部编辑邻域辅助

在上述八大核心算法之外，Google OR-Tools CP-SAT（`R-59`, v9.15）扮演了零 LLM 费用、毫秒级响应的底层可行性骨架：它原生支持互斥（`add_at_most_one`）、前置蕴含（`add_implication`）、有限状态机合法序列校验（`add_automaton`）及可选时间区间调度，既可充当 BOCS 的 BQP 采集求解器，又可在线瞬间裁除所有自相矛盾或违背 OofA 偏序的算子序列。而在无需拟合代理模型且本地零 API 费评估允许 30–100 步探索的离线沙盒中，带禁忌表的局部搜索（Tabu Search）与模拟退火（Simulated Annealing）可作为简洁的离散邻域爬山备选，但其样本效率仍逊于显式建模后验不确定性的 BOCS/COMBO。

## 六、技术迁移可行性审计与不适合迁移技术排除清单

跨领域迁移的核心纪律是：**绝不因为某算法在芯片布局、流体仿真或机器人控制中表现优异，便推定其在文章优化中有效**。本节按五级迁移成熟度完成 12 维深度审计，并保留详尽的负面排除分析与底层假设对照。

### 6.1 跨领域技术五级迁移可行性总表

| 迁移分级 | 技术与代表来源 | 原问题与数学本质 | 与 GEO 的本质共性与核心差异 | 迁移后失效假设与必需改造点 | 反馈需求与更简替代 |
| --- | --- | --- | --- | --- | --- |
| **一级：已有论文直接验证的 GEO 应用** | Order-2 BOCS (`R-33`, `R-54`)、MAP-Elites (`R-03`, `R-63`)、Dual-UCB (`R-06`, `R-65`)、GEPA (`R-21`) | 二元组合优化、多样性档案库、单篇老虎机选臂、帕累托反思进化 | 直接对应策略组合与指令演化；差异在于多数既有 GEO 论文局限于固定上下文窗口，跳过了真实检索重排关与公网延迟 | 平稳即时反馈与忽略顺序假设失效；改造点：前置事实与重排悬崖硬门控、注入 OofA 偏序与 IPW 延迟去偏 | 离线沙盒 30–100 篇或回流日志；更简替代：小规模穷举（$K \le 4$）或有序贪心 |
| **二级：已在高度相似任务中验证的技术** | OofA-COA + PWO (`R-52`)、SPLICE (`R-72`)、AFlow (`R-69`)、ECR/EIR 控制 (`R-73`)、Conformal Thinking (`R-75`)、Return-or-Revise (`R-74`)、证据聚合与结构切片 (`R-80`, `R-81`)、MiniCheck (`R-79`) | LLM 提示词排序、冻结条款局部进化、LLM 代码工作流 MCTS、迭代早停、RAG 检索与闭卷事实验证 | 均面向自然语言工件与 LLM/RAG 评估器，输入输出高度同构；差异在于 GEO 存在多平台黑盒噪声、跨端割裂及数周延迟 | 校准集严格 i.i.d. 与确定性真值标签假设在公网上削弱；改造点：采用多次重复抽样构建校准集并月度重校准，对 MiniCheck 补充中文事实对齐验证 | 离线 OofA 需 $q(q-1)$ 组；共形校准需 100–200 条轨迹；更简替代：固定 2 步上限 + Verify-First 提示词 |
| **三级：存在理论迁移依据但尚未在 GEO 实验的技术** | 编译器惰性剪枝/聚焦修复 (`R-49`)、有序/字符串子模贪心 (`R-60`)、CP-SAT (`R-59`)、CBwK (`R-66`)、LDB-DF (`R-67`)、MS-CMES (`R-62`)、qNEHVI/SCBO (`R-61`, `R-62`)、DR-OPE (`R-68`) | 程序 IR 遍序、预算受限在线决策、延迟对偶偏好、多源约束黑盒优化与离策略因果估计 | 决策变量（离散算子/配方/顺序）、硬约束（事实与预算）及双源观测完全同构；差异在于文本编辑状态转移具随机性且无确定二进制哈希 | 确定性等价哈希与强次模边际递减可能被强互补算子打破；改造点：以局部 diff + 嵌入余弦近似判重、强耦合算子打包为宏原语、强制保存 $p_b$ 日志 | CBwK / DR-OPE 需百篇探索日志；MS-CMES 需 15–30 组配对代理-实网点；更简替代：单代理阈值过滤 + Best-of-N |
| **四级：仅具启发意义的技术** | Derain-Agent 强度调制 (`R-51`)、FunSearch / AlphaEvolve (`R-70`)、AutoFolio (`R-64`)、Causal Edit Serialization (`R-77`)、延迟验证黄金比例界 (`R-76`) | 视觉退化强度控制、代码函数进化、SAT 元选择、指针编辑预训练、延迟共识稳定性 | 启发“段落级修改强度控制 $\lambda^{(\ell)}$”、“进化调度脚本而非文章本体”、“防范延迟多智能体高增益振荡”；底层表征不可直接复用 | CES 需从头改 RoPE 架构预训练且精确恢复率仅 5.27%；AutoFolio 依赖 Python 3.5 旧栈；改造点：仅复用思想，改用现代 JSON 块定位与 sklearn/SMAC3 | 概念借鉴无需直接迁移原代码 |
| **五级：不适合直接迁移的技术（负面排除）** | 原生 PSO、DE、CMA-ES、ACO、在线高种群 GA / NSGA-II / NSGA-III / MOEA/D、在线深度 RL、连续型 `pyribs`、无验证 Self-Refine、两阶段章节路由、盲目 LLM 切片上下文、AR-DSL 编辑脚本 | 连续工程仿真、百万步游戏控制、无真值单机反思、静态检索 | 与 GEO 的离散非交换空间、极低在线预算、高延迟噪声及硬事实红线存在本质冲突 | 详见 6.2 节逐项定量负面排除依据 | 见 6.2 节对应替代方案 |

   

### 6.2 不适合直接迁移的技术及定量负面排除依据

为了防止在工程原型阶段陷入高成本死胡同，特将 10 类**不适合直接用于在线文章优化**的算法及其定量排除理由明确归档（正面回应粒子群、蚁群、遗传、穷举与多目标等方向）：

第一，粒子群优化（PSO）、差分进化（DE）与原生 CMA-ES 面临“空间错配 + 预算崩盘”双重否决。三者原生设计于连续欧氏向量空间 $\mathbb{R}^d$，依靠速度向量惯性叠加、差分线性重组或高斯协方差采样寻优。在离散算子选择与排列空间中，“对两个文本编辑序列做线性加权插值”缺乏平滑语义拓扑，强行连续松弛取整会破坏排列代数结构。更重要的是样本效率：PSO/DE 典型种群为 30–100、迭代 100–500 轮，需 3,000–50,000 次目标评估；即使按极低 API 单价假设（每次编辑 0.002 美元 + 评估 0.001 美元）估算，单篇文章跑 3,000 次评估也需 9.00 美元（旗舰模型假设达 135 美元/篇），在工程上完全不可接受。其唯一残余价值仅限于零 API 费用的本地连续超参（如稀疏/稠密融合权重）离线微调，但在该场景下仍全面劣于 20–50 次收敛的 BoTorch 或 SMAC3。

第二，传统高种群遗传算法（GA）与演化多目标算法（NSGA-II、NSGA-III、MOEA/D）不适合直接在线优化文章。尽管 GEO 本身是典型的多目标优化问题，但经典演化多目标算法依赖 40–100 规模种群演化 50–500 代（2,000–50,000 次评估），在线调用 LLM 评估单篇费用高达 6–90 美元且耗时数小时，同时机械交叉操作在有序编辑序列上极易产生逻辑矛盾或事实断裂的无效子代。正确的多目标迁移解法是：用硬门控剥离事实与合规约束，仅在 2–3 个核心权衡目标上采用 30–50 次评估收敛的 `qNEHVI` / `SCBO` / `MS-CMES   ，或在离线指令层改用 LLM 语义反思驱动的 `GEPA`/`SPLICE。

第三，蚁群算法（ACO）被样本效率更高的统计实验设计与次模贪心全面替代。ACO 虽直观契合图路径排序，但需大批蚂蚁历经数百至数千次路径遍历以收敛信息素，且隐含静态局部边转移收益假设，难以刻画文本经前两步大幅改动后的远端状态依赖。相比之下，离线 `OofA-COA + PWO` 在 $q=10$ 时仅 90 次实验即可定量估计全部成对顺序效应，在线有序子模贪心上限仅 27 次，样本效率高出 1–2 个数量级。

**第四，当策略池扩至 $K \ge 8, L \ge 3$ 时的在线全量穷举搜索（Exhaustive Search）与低维以上网格搜索（Grid Search）均遭遇组合/维数灾难。**$K=10, L=3$ 时非空有序序列已达 820 种（经济 API 估算 2.46 美元/篇、旗舰 API 达 36.90 美元/篇），$K=15, L=3$ 飙升至 2,956 种；Grid Search 在超参超过 3 维时亦迅速劣于 Random Search 与 SMAC3。因此穷举必须严控在 $K \le 4\text{–}5, L \le 2$ 的小基线空间内。

第五，从零开始的在线深度强化学习（PPO / DQN）与小样本冷启动期强上离线 RL（CQL `R-83`）均不可行。在线深度 RL 需 $10^4\text{–}10^5$ 轮交互，面对公网数周反馈延迟与平台热更新无法收敛；CQL 等离线 RL 在前期仅积累数百篇高噪日志时值函数外推误差远大于岭回归 LinUCB + DR-OPE。

**第六，另外五项必须规避的跨领域工程暗礁**同样有明确实证支撑：(a) 原生 `pyribs`（`R-63`）仅支持固定长度连续向量 $\mathbb{R}^n$，不可直接强套离散文本序列；(b) 无外部真值校验的纯内在 `Self-Refine` 循环在 GPT-4o-mini、GPT-5 与 Claude Sonnet 4 上均造成 1.2–6.2 个百分点精度退化（`R-73`）；(c) 无状态单轨 `TextGrad` 在 GSM8K 上暴露 27–29 个百分点验证-测试过拟合断崖（`R-71`）；(d) 朴素两阶段章节路由与昂贵的 LLM 切片情境补充在真实 Token 预算下均输给零生成开销的“结构对齐切片 + 原生标题路径”（`R-81`）；(e) 基于字符数字偏移量的自回归编辑脚本（AR-DSL）在受控修复评测中可执行有效率竟为 0.0%（`R-77`），工业界局部编辑必须采用语义块 ID 或完整原句锚定。

### 6.3 各核心算法数学假设与适用边界横向对照矩阵

| 算法 / 框架 | 搜索空间结构 | 典型评估预算 | 噪声鲁棒性 | 延迟反馈处理 | 非平稳漂移容忍 | 硬约束原生支持 | 顺序依赖建模 | 冷启动能力 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **小规模穷举 ($K \le 4, L \le 2$)** | 有限离散/有序 | 10–26 次 | 中（需重复） | 无在线状态 | 强（无历史包袱） | 极强（直接过滤） | 完美 | 极强（零历史） |
| **OR-Tools CP-SAT (`R-59`)** | 混合整数/逻辑/序列 | 0 次黑盒调用 | 确定性 | N/A | 强（规则热改） | **核心强项** | 强（偏序/DFA） | 极强（先验规则） |
| **OofA-COA + PWO (`R-52`)** | 定长排列空间 | $q(q-1)$ 次（离线） | 强（逻辑回归） | 仅离线批处理 | 中（定期重跑） | 弱（外部剪枝） | **核心强项** | 强（无需预训） |
| **Order-2 BOCS / COMBO (`R-54`, `R-55`)** | $\{0,1\}^n$ / 离散图 | 30–80 次 | 强（贝叶斯后验） | 批更新缓解 | 弱（需重设先验） | 中（采集加约束） | 无（仅无序子集） | 中（需 10–15 初始点） |
| **排列 BO (BOPS / Merge, `R-57`)** | 排列群 $\mathbb{S}_n$ | 30–100 次 | 强（GP 噪声项） | 支持批采集 LAW | 弱 | 中 | **核心强项** | 中（需初始排列） |
| **有序/字符串子模贪心 (`R-60`)** | 变长有序序列 | $\le LK - \frac{L(L-1)}{2}$ | 弱–中（易追噪） | 仅适配即时代理 | 强（逐篇独立） | 极强（每步门控） | 强（前缀条件） | **极强（零历史）** |
| **LinUCB / CBwK (`R-65`, `R-66`)** | 有限配方臂 + 上下文 | **在线 1 次/篇** | 强（置信椭球） | 需搭 LDB-DF/DLPP | 中（加遗忘因子） | 强（背包资源） | 间接（配方内固化） | 弱（需沙盒暖启动） |
| **LDB-DF + DR-OPE (`R-67`, `R-68`)** | 偏好对 + 历史日志 | 复用历史日志 | **极强（成对比较）** | **核心强项（IPW）** | 中（滑窗权重） | 间接 | 间接 | 弱（需带 $p_b$ 日志） |
| **MS-CMES / qNEHVI / SCBO (`R-61`, `R-62`)** | 连续/混合（配离散核） | 20–80 次（多源省真查） | **极强（噪声超体积）** | 支持异步批评估 | 弱 | **极强（bilog/可行优先）** | 需配排列核 | 中（借助廉价源） |
| **Conformal Thinking / CRC (`R-75`)** | 轨迹阈值/停止规则 | 离线 100–200 校准 | **极强（分布无关）** | 支持 Anytime 超鞅 | 近似（Wasserstein 界） | **核心强项（风险上界）** | 轨迹级聚合 | 弱（需留出校准集） |
| **SPLICE / GEPA / AFlow (`R-21`, `R-69`, `R-72`)** | 分块文本 / 指令 / 代码图 | 离线百次；单篇 8–20 次 | 中（依赖验证重复） | 适合离线批进化 | 强（自然语言热修） | **SPLICE 字节级冻结** | AFlow 完整控制流 | 强（零权重训练） |
| **PSO / ACO / NSGA-II / Online RL** | 连续 / 高采样空间 | 2,000–50,000 次 | 极弱（高噪需重评） | 极差 | 极差 | 差（死刑罚低效） | 仅 ACO 具图路径直觉 | 极差（成本失控） |

   

## 七、技术选择空间组织、兼容/冲突关系与候选路线枚举

### 7.1 跨层算法替代、兼容、依赖与“伪优雅冲突”关系矩阵

为防止机械排列组合出华而不实的臃肿架构，下表清晰界定六大层级之间的替代、协同兼容、前置依赖与工程负价值组合关系：

| 关系类型 | 具体算法组合与层级映射 | 工程判据与决策说明 |
| --- | --- | --- |
| **同层互为替代（择一即可）** | (1) 离线组合：`Order-2 BOCS` $\leftrightarrow$ `COMBO` $\leftrightarrow$ `SMAC3`；(2) 离线顺序：`OofA-COA + PWO` $\leftrightarrow$ `Merge Kernel / LAW2ORDER`；(3) 在线单篇：`小规模穷举` $\leftrightarrow$ `有序子模贪心` $\leftrightarrow$ `SPLICE 束搜索`；(4) 跨文路由：`LinUCB / Linear TS` $\leftrightarrow$ `CBwK` $\leftrightarrow$ `AutoFolio`；(5) 本地核验：`MiniCheck` $\leftrightarrow$ 闭卷 `FaStFact` | 同一问题层内切勿同时运行两套机制；优先按当前样本量与 $K$ 规模选取最简单的一项 |
| **跨层黄金兼容栈（正交增效）** | 组合甲：`CP-SAT`（硬规则剪枝）+ `OofA-COA / Order-2 BOCS`（离线筛配方）+ `LinUCB/CBwK`（在线 $O(1)$ 路由）+ `Conformal Thinking`（双阈值停机）+ `DR-OPE`（离线复盘）；组合乙：`Stage-Aware + 证据聚合` + `SPLICE 冻结块局部编辑` + `EditPropBench 级联扫描` + `本地重排门控`；组合丙：`本地代理源 + 实网抽样源` $\to$ `MS-CMES` 多源约束 BO | 不同时间尺度（离线规则压缩 vs 在线单篇决策 vs 长周期延迟校准）严格解耦，既压低单篇账单又保留进化能力 |
| **严格前置依赖（缺一即失效）** | `DR-OPE` $\Leftarrow$ 在线路由必须强制记录探索概率 $p_b(a\|x) > 0$；`Conformal Thinking` $\Leftarrow$ 同分布留出校准集（$n \ge 100$）+ 通过 Kotte 不可行审计；`LinUCB / CBwK` $\Leftarrow$ 离线收敛出有限（6–12 套）高质量离散配方臂；`LDB-DF` $\Leftarrow$ 明确定义观察窗 $M$ 与到达率估计 $\hat{\rho}$ | 若工程尚未建立带随机探索概率的日志表，禁止强行上线 IPW/DR 离策略评估 |
| **理论成立但工程缺乏价值的冲突/伪优雅组合** | (1) 单篇在线叠加 MCTS + 多智能体辩论 + NSGA-II 演化（单篇调用破千、触发延迟反馈振荡）；(2) 在不足百条真实日志上训练神经对偶老虎机（NDB-DF）或离线 RL（CQL）（严重过拟合）；(3) 将全部 11 个指标同时送入超体积帕累托分解（11 维帕累托退化且盒分解复杂度爆炸）；(4) 用 `pyribs` 连续发射器强行编码离散文本顺序 | 在资源受限环境下必须第一时间剔除，避免陷入“为了算法而算法”的复杂性陷阱 |

   

### 7.2 穷举、简单规则、启发式与轻量模型的定量分界线

何时只需简单规则与通用大模型、何时穷举最具性价比、何时确需引入贝叶斯/老虎机/贪心搜索，取决于策略空间随 $K$ 与深度 $L$ 的组合增长曲线以及单篇 API 预算红线（精确组合计算数据引自）。

> Gemini 交互图表：Preview（见原报告）

上述精确数学曲线划定了四象限工程选型红线。当业务垂直度高、结构缺口明确且不涉及跨平台持续探索时，简单确定性规则 + 通用大模型（2–3 次调用）无需任何搜索算法，就极可能成为最稳健的高性价比方案。当算子池经合并后满足 $K \le 4\text{–}5$ 且 $L \le 2$（非空有序序列仅 16–25 种），**小规模穷举**比任何随机启发式都更可靠，并可充当衡量复杂算法逼近度的理论上限（Oracle）。当有效算子增至 $K = 8\text{–}20$ 且需跨中外多平台动态适配时，有序三步空间膨胀至 401–7,241 种，此时必须切换为“离线 OofA + Order-2 BOCS / CP-SAT 压缩空间 $\to$ 在线 LinUCB/CBwK 路由或子模贪心搜索 + 共形双阈值早停”。至于额外训练轻量专业模型，仅应在积累 500–2,000+ 篇高质量成对改写标注后，且冻结特征线性模型被实证触及表达瓶颈（参照 `R-74` 中冻结特征仅收窄 ≤ 13.5% Oracle 差距而 LoRA 收窄 35.9%–41.4% 的分水岭），或出于压低高并发本地核验延迟的刚需时，才考虑启动 0.4B–1.5B/7B 轻量微调。

### 7.3 开放视角下的九条候选端到端技术路线完整枚举

遵循不预设复杂算法、Agent、神经网络或第二阶段五层架构优先的原则，下表按复杂度递增完整枚举 **9 条差异化候选端到端技术路线**，作为后续公平对照实验的完整候选池：

| 路线编号与名称 | 核心决策与执行机制 | 所需组件栈 | 是否需 Agent / 权重训练 | 核心优势 | 核心风险与适用场景 |
| --- | --- | --- | --- | --- | --- |
| **Route 0：零优化基线（No-Op）** | 保持原文发布（仅修基本静态 HTML 可抓取性） | 无 | 均否 | 零成本、零改坏风险、100% 原意与事实保留 | 充当所有实验的绝对下界与安慰剂对照 |
| **Route 1：单次提示词通用大模型 + 事实核验** | 将原文、事实资料与最佳实践单次输入通用 LLM 改写，末尾接闭卷事实门控 | 1 次 LLM + 1 次 MiniCheck/FaStFact | 均否 | 工程极简、边际成本极低 | 易过度改写伤害既有检索匹配，缺乏跨平台适应性 |
| **Route 2：固定确定性规则管线（Stage-Aware + 证据聚合）** | 解析文档结构 $\to$ 镜像核心实体至标题/元字段 $\to$ 聚合分散证据块 + 首段结论前置 $\to$ 事实与重排双门控（不过则回退原文） | Python 规则 + 本地 BGE 重排 + 1–2 次局部 LLM | 均否（重排用现成权重） | 零检索掉分风险、高可解释性，极有潜力在同预算下胜出 | 无法按不同文章体裁与平台自动切换策略组合 |
| **Route 3：小规模受控穷举 + 本地代理选优（$K_{\text{sub}} \le 4, L \le 2$）** | 将方法聚类为 4 个正交宏操作，穷举全部 16 组非空有序组合，经本地重排+事实硬门控过滤后选帕累托最优 | 枚举脚本 + 本地 BGE/INT4 Qwen 重排 + MiniCheck | 均否 | 零近似误差、零超参、天然冷启动 | 算子扩展至 $K \ge 8$ 时组合爆炸不可扩展 |
| **Route 4：有序子模贪心 + 共形双阈值早停（单篇在线搜索）** | 单篇每步选边际代理增益最高且过硬门控的合法算子（CP-SAT 剪枝冲突），由双阈值共形控制器达标收手或无望止损，末步加级联一致性检查 | CP-SAT + 局部 LLM 编辑 + 本地重排/核验 + 共形校准器 | 均否 | 无需跨文历史即可驾驭 $K=10\text{–}15$ 算子，每篇上限可控在 ≤ 27 步（早停常 6–15 步） | 对强互补算子短视；单篇实时延迟高于 Route 2/5 |
| **Route 5：两时间尺度解耦路线（离线 OofA+BOCS 筛配方 $\to$ 在线 LinUCB/CBwK + DR-OPE）** | 离线用 OofA-COA 与 Order-2 BOCS 挖掘跨平台最优有序配方库（6–10 套 + `no-op`）；在线由 LinUCB/CBwK 按文章特征 $O(1)$ 次路由至最佳配方，公网延迟反馈经 IPW/DR-OPE 无偏更新 | OofA/BOCS + LinUCB/CBwK + OBP + 局部编辑与门控 | 均否（仅在线轻量矩阵更新） | **在线边际成本最低（单篇 1–2 次编辑）**、原生应对延迟与预算上限、支持历史复盘 | 冷启动需离线标定配方池；依赖诊断特征区分度 |
| **Route 6：多信息源约束贝叶斯优化（MS-CMES / qNEHVI-SCBO）** | 联合建模廉价本地代理源与昂贵真实平台源的误差 GP，按单位成本可行超体积信息增益动态采样，输出 2–3 份帕累托候选稿 | BoTorch + 离散/排列核 + 本地代理 + 抽样实网接口 | 均否（GP 轻量推理） | 科学弥合沙盒与实网偏差、无需编造加权总分、严格守住硬约束 | 适合离线调优或高商业价值核心单篇（20–50 次混合查询） |
| **Route 7：不可变块冻结局部组合进化（SPLICE / GEPA / AFlow）** | 离线用 GEPA/AFlow 进化系统指令与编排代码图；在线按 SPLICE 切分冻结事实块与可变块，执行 2–3 轮精英多样性束搜索 | DSPy/GEPA + AFlow + SPLICE 分块引擎 + 级联校验 | 均否（纯推理期进化） | 物理冻结核心事实杜绝篡改、反思样本效率高、输出更紧凑 | 单篇束搜索开销显著高于 Best-of-N，须经同预算检验 |
| **Route 8：轻量本地监督路由 / 可恢复性判别器（AutoFolio / 小模型 LoRA）** | 累积千篇级带“成对修补/损害”标注轨迹后，训练轻量 XGBoost/RF 或小模型 LoRA 预判“改还是不改”及最优配方 | scikit-learn / XGBoost 或轻量微调模型 | 是（轻量 ML 或小模型 LoRA） | 非线性特征交互下预测上限显著高于线性路由器 | 强依赖大规模标注日志且易受平台漂移影响（留作二期备选） |

   

## 八、有限硬件与 API 预算下的算法资源对照研究

### 8.1 本地主机与云服务器物理约束精确建模

严格锚定您现有的两台物理设备边界，可将计算负载与轻量控制清晰拆离，杜绝显存溢出与服务器过载风险：

- **本地主机（AMD Ryzen 9 7845HX + 16GB RAM + RTX 4070 Laptop 8GB VRAM + NVMe SSD）**：12 核 24 线程 CPU 充沛，足以毫秒至秒级运行 OR-Tools CP-SAT、BoTorch GP、SMAC3、SQLite FTS5 BM25 与并发外部 API 调度；**16GB 系统内存**在扣除 Windows 与常驻 IDE 后，留给 Python 进程及本地向量/全文索引的安全余量约为 7–8GB，故本地中文仿真语料库宜控制在 10,000–30,000 切片并采用磁盘映射的 SQLite FTS5 + 精确内积 FAISS；**RTX 4070 Laptop 物理显存仅 8GB**（移动版非桌面 12GB），在 Windows 桌面显示与 CUDA 上下文占据约 0.50–0.80 GB 后，**安全可用上限为 7.2–7.5 GB**——现代 NVIDIA 驱动默认开启 CUDA Sysmem Fallback，显存哪怕超限 600MB 也会静默经 PCIe 换页至 DDR5 内存，不报错却令速度骤降 **8–10 倍**。
- **腾讯云 CVM（2 核 CPU + 2GB 内存且承载既有业务）**：扣除系统与现有业务后，空闲内存安全上限预计仅 0.5–0.9 GB。因此**严禁在该 CVM 上加载任何神经网络、Embedding 模型或内存型向量库**；其合理职责是承载内存低于 150MB 的纯 Python 轻量守护进程——定时执行公网合规抽样、拉取 Google GSC API `generativeAi` 日志、运行 `LinUCB` 矩阵路由与 SQLite 账本记录。

下图展示基于显式精度参数假设（FP16 取 2.0 字节/参数、INT4/Q4_K_M 含元数据取 0.58 字节/参数、加短批激活/KV 缓存与 0.50 GB 桌面 CUDA 开销，属理论分析模型而非实测遥测）建立的 8GB 显存驻留边界（其中 `MiniCheck-Flan-T5-Large` 为 0.8B/780M 约 2.46 GB，而 `MiniCheck-DeBERTa-v3-Large` 为 0.4B 占用更低）。

> Gemini 交互图表：Preview（见原报告）

### 8.2 明确标注假设的算法样本效率、调用次数与单篇成本估算模型

由于尚未执行真实 API 压测，严禁编造实际运行时间与账单。以下采用显式参数化成本与墙钟时间估算模型：

$$
C_{\text{doc}} = N_{\text{edit}} \cdot c_{\text{edit}} + N_{\text{eval\_api}} \cdot c_{\text{eval}} + N_{\text{live}} \cdot c_{\text{live}}, \qquad T_{\text{wall}} \approx \frac{N_{\text{edit}} \cdot t_{\text{edit}} + N_{\text{eval\_api}} \cdot t_{\text{eval}}}{P_{\text{par}}} + N_{\text{proxy}} \cdot t_{\text{local}}
$$

其中 $N_{\text{edit}}$ 为外部 LLM 编辑次数，$N_{\text{eval\_api}}$ 为外部 LLM 校验/打分次数，$N_{\text{proxy}}$ 为本地 8GB GPU 零 API 费代理评估次数，$P_{\text{par}}$ 为并发度。为提供直观量级对照（仅作公式代入演示，非实测报价），假设中等长文单次编辑约 3,000 输入 + 2,000 输出 Token、单次校验约 2,000 输入 + 500 输出 Token，设**经济型 API 假设**（$c_{\text{edit}} = 0.002$ 美元、$c_{\text{eval}} = 0.001$ 美元）与**旗舰 API 假设**（$c_{\text{edit}} = 0.030$ 美元、$c_{\text{eval}} = 0.015$ 美元），在 $K=10, L_{\max}=3$ 下的对照如下：

| 候选算法 / 基线 | 离线/冷启动开销 | 单篇编辑 $N_{\text{edit}}$ | 外部评估 $N_{\text{eval\_api}}$ | 理论成本（美元，经济假设 / 旗舰假设） | 并行能力 $P_{\text{par}}$ | 训练与硬件适配 | 部署与维护难度 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `B0` 无优化 | 0 | 0 | 0 | 0.000 / 0.00 | 极高 | 0 | 极低 |
| `B1` 单次通用 LLM + 核验 | 0 | 1 | 1 | 0.003 / 0.045 | 极高（篇间并发） | 0 显存（仅 API） | 极低 |
| `B2` 固定规则 + 本地门控 | 0 | 2 | 1（本地 NLI 则 0） | 0.005 / 0.075 | 极高 | 本地 8GB（方案 A: 5.44 GB） | 低 |
| `A3` LinUCB / CBwK 路由 | 离线筛配方 + 50–100 篇暖启动 | **1（摊销后 $O(1)$）** | 1 | **0.003 / 0.045** | 极高（篇间并发） | 云端 2C/2GB CVM 即可托管 | 中（管日志与漂移） |
| `A2` 本地代理过滤 + Top-3 核验 | 低 | 10（或局部 4–6） | 3 | 0.023 / 0.345 | **高（10 路全并发）** | 本地 8GB（方案 A/B） | 低–中 |
| `B4` 小规模穷举 ($K=4, L \le 2$) | 0 | 16 | 16（本地代理可压至 3） | 0.048 / 0.720 | **高（全枚举并发）** | 本地 8GB | 极低 |
| `A1` 有序子模贪心 + 共形早停 | 校准 100 篇 | ≤ 27（早停常 12–18） | ≤ 27（本地代理压至 ≤ 3） | 0.081 / 1.215（纯 API 上限） | 中（步内并发，步间串行） | 本地 8GB + CP-SAT (CPU) | 中 |
| `A5` Order-2 BOCS / 排列 BO | 初始 10–15 点 | 30 | 30 | 0.090 / 1.350 | 中（批采样 $q=3\text{–}5$） | 纯 CPU（BoTorch/PSR） | 中 |
| `A4` OofA-COA 离线顺序筛选 | 一次性 90 次 ($q=10$) | 在线 1–2（固化顺序） | 在线 1 | 离线 0.27 / 4.05（全库摊销） | 极高（90 组全并发） | 纯 CPU | 低 |
| `A6` AgentGEO（第三方评测解读均值） | 需抓取竞品全文 | ~160 次总调用 | 含在 ~160 次内 | 第三方报道约 0.49 美元 (GPT-4.1-mini) | 低（多轮强串行诊断） | 0 GPU，需竞品抓取 | 中–高 |
| `B4b` 全量有序穷举 ($K=10, L \le 3$) | 0 | 820 | 820 | 2.460 / 36.90 | 极高 | 仅 API 成本不可行 | 低 |
| `A7` NSGA-II (Pop=40, Gen=50) | 0 | 2,000 | 2,000 | 6.000 / 90.00 | 代内高，代间串行 | 成本彻底不可行 | 高 |
| `A8` 原生 PSO (Swarm=30, Iter=100) | 0 | 3,000 | 3,000 | 9.000 / 135.00 | 代内高，代间串行 | 成本不可行 + 空间错配 | 高 |
| `A9` 在线深度 RL（从零训练） | 极高 | 50,000 | 50,000 | 150.00 / 2,250.00 | 低–中 | 需多卡集群，彻底不可行 | 极高 |

   

注：上表经济假设与旗舰假设成本均为参数化公式估算结果，非实测账单；当 `A1`、`A2`、`B4` 的中间打分全部卸载至本地 RTX 4070（`BGE-Reranker-v2-m3` + `MiniCheck`）零 API 费完成时，实际外部 API 费用可进一步削减，具体耗时与费用须以 Codex 实测日志为准。

## 九、可交给 Codex 执行的有限预算公平对照实验计划

本实验计划设立两条刚性铁律：其一，**同时开展“相同计算/API 调用预算”与“相同目标质量反测能耗”双维度比较**，绝不允许复杂框架靠堆砌 160 次调用碾压只调 1–2 次的简单基线；其二，**严格保持三层独立指标分离**，拒绝将检索、引用、采纳与事实性混编为一个主观加权总分。

### 9.1 九档复杂度梯度实验组与双维度对比设置

全部实验组强制共享同一底层通用 LLM API（固定温度 0.2 并记录随机种子）、同一闭卷原子事实核验红线（任何杜撰数字或事实冲突标记 `FACT_FAIL` 一票否决）与同一套 10 个标准化中文原子优化操作库 $\mathcal{O}_{10}$：

| 实验组 | 方法定位 | 同预算赛道（单篇上限 $B_{\text{call}} \le 12$ 次 LLM 编辑/反思调用） | 同质量赛道（达到同等目标表现时反测总调用与耗时） |
| --- | --- | --- | --- |
| `B0` | 无任何优化（原文） | 0 次调用 | 绝对基线锚点 |
| `B1` | 通用大模型直接优化（Single-Shot & Best-of-N） | 单次版（1 次）与 `Best-of-6` + 本地代理选优版（6 次） | 检验复杂搜索能否跑赢极简 `Best-of-N`（借鉴 SPLICE 强基线） |
| `B2` | 固定规则优化（Stage-Aware + 证据聚合 + 首段结论） | 固定 2–3 次局部调用 | 确立达成目标重排留存与采纳率的最低能耗基准 |
| `B3` | 随机策略组合与随机顺序选择 | 合法约束空间随机采 6–10 组 + 本地代理选优 | 检验智能搜索算法是否统计显著优于“随机试错 + 本地重排筛选” |
| `B4` | 小规模穷举（聚类后 $K_{\text{sub}}=4, L \le 2$） | 16 组非空全枚举（独立 $B_{\text{call}}=16$ 赛道对齐） | 提供小策略空间的全局最优上限参考（Oracle） |
| `B5` | 有序子模贪心 + CP-SAT 剪枝 + 共形双阈值早停 | 上限 12 次（$L \le 3$，中间步由本地代理过滤） | 记录早停节省比例与无望页面的下阈值止损率 |
| `B6` | 离线 OofA-COA + Order-2 BOCS $\to$ 在线 LinUCB / CBwK | 离线摊销单独记账；在线单篇仅 1–2 次调用（含 `no-op`） | 分别核算在线边际成本与含冷启动在内的盈亏平衡文章数 |
| `B7` | 现有代表性完整 GEO 框架（预算封顶版 AgentGEO / MAGEO Lite） | 强行将其迭代步数裁切至同预算 $B_{\text{call}} \le 12$（另设原版无裁切组记账） | 剥离“算法机理增益”与“暴力多轮调用红利” |
| `B8` | 块结构冻结局部进化（SPLICE 风格）+ 级联校验 | 束宽 $W=2$、冻结核心事实块、2 轮上限（$\le 12$ 次局部调用） | 重点对比事实零失真率、级联漏改率与输出 Token 压缩比 |

   

### 9.2 数据集隔离、三层解耦评价指标与统计检验规范

数据集与严格防泄漏划分。实验语料整合三部分：中文多领域开源基准 `CNGEO`（6 领域 600 题，MIT 协议）、自建 60–100 篇附带全新实测一手事实包的多行业中文文章（覆盖科技评测、硬件规格、企业技术文档、科普合规文本与政策解读，增量事实须为预训练语料不存在的新数据以杜绝参数记忆盲答），以及英文跨语种校验子集（`SAGEO-Arena` 与 `C-SEO Bench` 各分层抽样 100 题）。全量数据按“文章实体 + 主题簇”整群隔离为 **离线规则/配方挖掘集（40%）**、**共形校准与超参验证集（20%）** 与 **严格锁死盲测集（40%，定型前严禁任何提示词反思、特征筛选或调参接触测试集）**。

三层解耦评价指标体系。实验结果必须严格按三层独立报表输出，不合成为人工综合分：(1) **第一层（来源已提供条件下的受控采纳）**采用 Twin-Branch 协议并**强制随机化候选文档位置顺序**（消除最高达 20 个百分点的位置偏置），独立记录闭卷原子事实精确率与无依据新增数值数、级联陈旧声明漏改率（`EditPropBench` 范式）、显式引用率与位次、独有一手事实采纳度（Absorption）、编辑字符比及人工盲评可读性；(2) 第二层（受控混合检索与重排）在本地主机搭建 10,000–30,000 切片中文沙盒（SQLite FTS5 BM25 + `BGE-M3` 融合 + `BGE-Reranker-v2-m3` / INT4 `Qwen3-Reranker-4B`），为每篇文章生成 5–10 条不同抽象层级的代理 Fan-Out 改写提问，独立记录检索 Hit@20 与排名变化、重排 Hit@10 留存率与第 10→11 名悬崖滑落率、最差 20% 改写查询子集得分及反向 VCR 可疑修辞分；(3) 第三层（真实互联网发布跨平台效果，仅取前两层胜出的前 3 名轻量路线）在同权威度合法渠道配对发布原文与优化稿，遵循 `R-35`（*Ask Again*）统计功效标准对确定性问法重复 8–10 次、开放推荐类重复 15–25 次，于第 7、14、30 天拆分 Web 端与 App 端追踪 DeepSeek、豆包、Kimi、元宝及海外 Perplexity/ChatGPT（含 Google GSC API `generativeAi`）的抓取延迟、显式带链引用率与无链事实吸收率。

消融实验、显著性与失败案例归档。必设五组消融：去除 OofA 顺序约束（打乱算子序）、去除 CP-SAT 互斥表、去除共形动态下阈值、去除证据段落聚合原语与去除改后级联校验。统计检验统一采用 **2,000 次问题整群 Bootstrap 95% 置信区间**与 **Holm–Bonferroni 校正配对 Wilcoxon 符号秩检验**（$p < 0.05$），所有未触发搜索或零引用样本一律计 0 分纳入分母严禁剔除。所有触发 `FACT_FAIL`、检索跌超 3 位、跌出重排前 10 及早停误判的案例，自动全量记录至 `failures.jsonl`（含特征、序列、diff 与故障类别）供归因分析。

## 十、候选技术创新方向与系统查新记录

基于本轮跨领域迁移发现，以下凝练 **6 个有明确研究依据的候选创新方向**。严正申明：下列方向均属**待验证研究假设**，在完成全量一手文献补查及公平对照消融实验之前，不得直接宣称具有已证实的学术创新性。

### 10.1 六大候选研究创新方向逐项论证

#### Idea 1：添加顺序实验设计（OofA-PWO）与约束有序子模贪心结合的文章算子排序框架

该方向针对的核心问题是：当系统掌握 $K$ 个有效文章优化方法时，既有工作（如 EMNLP 2026 `R-33` 使用 Order-2 BOCS 优化 15 策略无序开关）均忽视了算子执行的先后顺序效应，而暴力搜索 $K!$ 排列在在线场景下完全不可行。现有研究依据来自编译器遍序优化（`R-45`–`R-50`）、`R-52`（2026.07，OofA-COA 应用于 LLM 提示词排序使成功率由 11.67% 升至 98.3%）以及 `R-60` 的有序次模贪心可计算曲率下界 $\beta_2$。尚未解决的问题在于如何在极低评估预算下，同时融合跨语料共性顺序规律与单篇文章动态状态。候选方法采用“离线 $\text{GF}(q)$ 成分正交表（$q(q-1)$ 次）拟合 PWO 逻辑回归抽取显著偏序 DAG 喂给 CP-SAT $\to$ 在线执行受偏序约束的有序贪心并实时输出逼近下界 $\beta_2$”，可能的创新点在于以多项式级样本成本联合解决“选哪些”与“按什么顺序”并附带实例级逼近证书。截至 2026 年 12 月 17 日，检索 `"generative engine optimization"` 与 `"order-of-addition" OR "phase ordering" OR "pairwise ordering"` 未见直接重合论文，最接近的已有研究是 `R-33`（无序二阶 GEO 组合）与 `R-52`（OofA 提示词重排）。验证实验可在 `CNGEO` 与本地混合检索沙盒上对照正序、逆序、随机序与 OofA+贪心；潜在失败原因在于若中文文章编辑算子间的实际顺序效应弱于单次 LLM 生成的随机方差，则 PWO 系数不显著（此时说明顺序不敏感，退回无序组合即可，本身亦具重要实证价值）。

#### Idea 2：融合误改均衡判据（ECR/EIR）与双阈值共形风险控制的文章迭代停止准则

现有 GEO 优化循环普遍缺少理论停止准则，导致高质量原文因过度润色遭遇检索跌落（`R-09   ）、不可恢复页面因反复重试耗尽 API 预算（`R-04）。研究依据建立在 `R-73`（2026.05 马尔可夫错误动力学均衡定理）、`R-75`（ICML 2026 `Conformal Thinking` 双阈值早停削减约 50% Token、`ToolChain-CRC` 轨迹级 Noisy-OR 风险与 Kotte 不可行性审计）以及 `R-74`（2026.09 预修改条件可恢复性）之上。尚未解决的问题是如何将原本面向数学推理 Token 截断的双阈值风险控制迁移至多步有噪文章编辑，同步防过改写与止损无望样本。候选方法在第 0 步引入预修改可恢复性门控，在迭代步中利用留出校准集标定“达标收手上阈值 $\hat{\lambda}^+$”与“动态进度止损下阈值 $\hat{c}$”并叠加轨迹风险熔断，可能的创新点在于将主观手调步数转化为可解释、分布无关的目标误停风险控制。截至 2026 年 12 月 17 日，检索 `"generative engine optimization"` 与 `"conformal" OR "optimal stopping"` 未发现将共形双阈值早停应用于文章迭代优化的文献，最接近已有工作为 `R-75`（LLM 推理早停）与 `R-23`（RAG 查询重写置信门控）。验证实验先做 Kotte 不可行域审计，再在同质量下对比固定步数、AgentGEO 早停与双阈值早停的 API 节省率；潜在失败原因在于若本地代理置信分与真实引擎增益相关性不足，会导致校准器过度弃权。

#### Idea 3：证据段落聚合（Evidence Consolidation）+ 块冻结防级联冲突的可控文档编辑流水线

针对“如何在提升检索可发现性的同时兼顾严格事实与上下文逻辑一致”，现有工作存在双向割裂：`R-80`（2026.11）证实分散布局关联证据会令完整证据召回暴跌 0.471，`R-81`（2026.10）证实结构切片+原生标题路径胜过 LLM 上下文补充，而 `R-78`（2026.05 `EditPropBench`）揭示局部事实更新会导致 29.5%–85.2% 跨段隐式定性表述陈旧失配，`R-72`（SPLICE）提供了物理冻结不可变块机制。既有 GEO 研究（如 `R-04`, `R-09`）均未把“主题关联证据邻近聚合”设为显式编辑原语，也未在局部修改后部署跨段定性依赖检查。候选方法将冻结核心事实块、证据邻近聚合、标题面包屑结构化与改后跨段隐式级联核验耦合为统一编辑原语，可能的创新点在于同时打通信息检索侧的“碎片化瓶颈”与文本编辑侧的“级联自相矛盾瓶颈”。截至 2026 年 12 月 17 日，查新未见将 `R-80` 证据聚合与 `R-78` 级联校验整合进 GEO 的公开论文，最接近工作为 `R-04`、`R-09`、`R-78` 与 `R-80`（工程落地上须比对国内专利 `R-43` 的权利要求边界）。验证实验测试“仅聚合证据不改措辞”的独立召回增益以及植入数值更新后的中文级联漏改检出率；潜在失败原因在于过度聚合分散背景可能破坏长文的叙事节奏与人类阅读流畅度。

#### Idea 4：弥合本地沙盒与真实黑盒偏差的多信息源约束贝叶斯策略优化（MS-CMES for GEO）

本地 8GB 显卡检索/重排沙盒几乎零成本但存在分布偏差，真实公网 AI 引擎准确却高昂且随机，现有研究仅在两极间择一（纯沙盒易过拟合、纯实网成本不可承受，`R-03` 虽训练 1.5B 代理 Critic 却未在真实闭源引擎验证跨源偏差校准）。研究依据来自 `R-62`（2026.07 `arXiv:2607.00865` MS-CMES），其通过共享目标 GP 加独立源偏差核 $\Sigma_L + \delta(l,l')\Sigma_l$ 在辅助源弱相关甚至无关时仍能稳健超越单源 BO。候选方法将离散/排列核嵌入 MS-CMES，将本地沙盒（源 0）、在线模拟 RAG（源 1）与真实联网抽样（目标源 2）纳入统一成本感知信息增益框架，可能的创新点在于免训练、带不确定性量化地动态权衡本地代理与真实引擎查询配比。查新未检出多信息源约束 BO 应用于 GEO 仿真-实网校准的公开研究，最接近工作为 `R-62` 与 `R-03`。验证实验可在 CNGEO 四大真实国产引擎（目标源）与本地 BGE 沙盒（辅助源）间做同真实预算对照；潜在失败原因在于公网数周延迟会拖慢序贯 BO 迭代，需改造为异步批采集。

#### Idea 5：面向长延迟与缺失反馈的 IPW 对偶老虎机 + 双重稳健离策略路由闭环

真实文章发布后反馈常延迟 7–30 天甚至缺失，且平台版本热更新导致绝对分剧烈漂移；现有 GEO 在线调度（如 `R-06` Agent2UCB）均基于单篇即时标量反馈假设，无法利用历史日志减少重复试错。研究依据为 `R-66`（CBwK 预算约束与 `no-op` 臂）、`R-67`（2026.05 LDB-DF 延迟 IPW 对偶老虎机与 ICLR 2026 DLPP）及 `R-68`（Open Bandit Pipeline 双重稳健 OPE）。候选方法在线运行带小探索概率的 `Budget-LDB-DF`（用“优化稿 vs 原稿”成对对决替代绝对分，用窗内到达率倒数做 IPW 去偏），并由交叉拟合 SwitchDR 在上线前离线评估候选新路由器，可能的创新点在于首次将预算约束、成对延迟去偏与历史日志离线复盘整合至跨文章 GEO 运营闭环。查新仅见中文社区博文泛谈上下文老虎机选关键词，未见完整延迟 IPW + DR-OPE 学术方案，最接近工作为 `R-06`、`R-67` 与 `R-68`。验证实验可在模拟 7–30 天延迟与 30% 缺失率的历史回放基准上对比朴素更新与 IPW/DR-OPE；潜在失败原因在于若不同站点域名权威差异导致到达率 $\rho$ 高度异质，常数 $\rho$ 假设会残留估计偏差。

#### Idea 6：形式偏置反制下的“事实增益 vs 检索困惑度”解耦与同预算极简基线祛魅研究

2026 年 12 月 15 日最新 IR 综述 `R-82` 揭示了一项令人警醒的机理：**扭曲事实的 LLM 改写往往困惑度更低，反而被稠密检索排得更前**；同时 `R-72`（SPLICE）发现极简 Best-of-10 仅耗 6% Token 即可逼近复杂束搜索。既有 GEO 文献普遍缺乏在**严格相同调用预算与闭卷原子事实零失真**双约束下，把极简规则、Best-of-N、小规模穷举、贪心/Bandit 与重型多智能体 GEO 放在同一起跑线的公平审计。候选方法直接依托第九节 B0–B8 实验架构，实证检验复杂多智能体框架是否存在非必要依赖，并在检索打分旁并置“事实增益 vs 低困惑度 AI 腔偏移”解耦指标（联动 `R-19` VCR 平台防御）。查新最接近 `R-82`、`R-09`、`R-10` 与 `R-15`，未见同等预算 + 事实零失真双约束下的跨领域算法公平横评；潜在失败在于若中文测试行业与平台覆盖不够广，结论泛化边界可能受限。

### 10.2 2024–2026 学术与开源查新记录总表

| 候选 Idea | 查新日期 | 核心查新检索词组合 | 最接近的已有研究/开源 | 查新结论（严守中立审慎） |
| --- | --- | --- | --- | --- |
| Idea 1 (OofA+有序贪心) | 2026-12-17 | `"generative engine optimization"` + `"order-of-addition" OR "phase ordering" OR "pairwise ordering"` | `R-33` (EMNLP 2026 无序 BOCS), `R-52` (OofA 提示词排序) | 未检出直接重合论文；属有跨领域依据的待验证迁移假设 |
| Idea 2 (共形双阈值早停) | 2026-12-17 | `"generative engine optimization"` + `"conformal" OR "optimal stopping"` | `R-75` (ICML 2026 Conformal Thinking / ToolChain-CRC), `R-73` | 未检出直接用于 GEO 迭代停机的公开论文；需实证代理相关性 |
| Idea 3 (证据聚合+级联校验) | 2026-12-17 | `"generative engine optimization"` + `"evidence fragmentation" OR "edit propagation" OR "cascade"` | `R-80` (碎片化), `R-78` (EditPropBench), `R-04` (AgentGEO) | 三项组件均在 2026 年独立发表，尚未见集成验证；需排查 `R-43` 专利边界 |
| Idea 4 (MS-CMES 仿真-实网) | 2026-12-17 | `"generative engine optimization"` + `"multi-source" OR "multi-fidelity" Bayesian optimization` | `R-62` (2026.07 MS-CMES), `R-03` (AgenticGEO Critic) | 未检出多源约束 BO 应用于 GEO；需适配公网延迟为异步批模式 |
| Idea 5 (延迟 IPW + DR-OPE) | 2026-12-17 | `"generative engine optimization"` + `"off-policy evaluation" OR "delayed feedback" OR "bandit with knapsacks"` | `R-66` (CBwK), `R-67` (LDB-DF), `R-68` (OBP), `R-06` (Agent2UCB) | 仅见中文社区博文泛谈上下文老虎机选关键词，未见完整延迟 IPW+OPE 方案 |
| Idea 6 (同预算公平基准+形式偏置) | 2026-12-17 | `"generative engine optimization"` + `"form bias" OR "equal budget" benchmark` | `R-82` (2026.12 Form Bias), `R-09` (SAGEO), `R-15` (Critical Survey) | 具备极强实证基准与工程祛魅价值，推荐作为 Codex 首轮验证产出 |

   

## 十一、私人科研 RAG 知识库资料规范、归档清单与 Codex 任务包

面向 `GEO-Research-Archive` 与 `Personal-Research-RAG` 双科研项目，本节提供七类证据分级协议、便于 Codex 批处理的结构化 JSONL Schema、四份可直接落盘的核心算法独立 Markdown 知识卡范本、原始资料完整下载清单及适配 8GB 本地硬件的四阶段技术验证任务。

### 11.1 七类证据分级规范与 `Personal-Research-RAG` 结构化索引协议

为严防智能体协作或 RAG 检索把 AI 综合分析与迁移推测当成一手实验证据，所有入库文档与切块必须显式标注如下 7 类互斥的 `evidence_type` 字段：

1. `primary_paper`（原始论文：顶会/期刊/arXiv 正文中的数学定义、算法流程与形式化证明）
2. `author_empirical_claim`（论文作者实验结论：原作者在特定假设下的基准结果，需附带固定上下文/样本量/显著性检验标记）
3. `official_source_code`（官方源码：经 Codex 本地检视的 GitHub 实现代码、默认超参与根目录 `LICENSE`）
4. `third_party_study`（第三方研究：独立复现、反证实验、开源精读审计或行业标准/专利记录）
5. `ai_analysis`（AI 分析：本报告的跨文献综合比较、VRAM 理论模型与参数化成本推演，严禁与 `primary_paper` 混权引用）
6. `transfer_speculation`（技术迁移推测：将编译器、DOE、Bandits、共形控制等外部算法映射至文章优化的改造设计）
7. `unverified_hypothesis`（待验证研究假设：尚未经本地硬件或对照实验确认的路线优劣判断与候选 Idea）

便于 Codex 自动化批量生成并导入 SQLite / 向量库的 JSONL 结构化来源索引模板如下（以 `R-52` 为范例，第四节 `R-45`–`R-83` 全部 39 项均按相同 Schema 落盘至 `archive/index/stage3_sources.jsonl`）：

JSON

```
{
  "research_id": "R-52",
  "title": "Order-of-Addition Experimental Design for LLM Prompting",
  "authors": ["Duoduo Danny Ying", "Alan R. Vazquez", "Hongquan Xu"],
  "year": 2026,
  "venue": "arXiv preprint (stat.AP)",
  "arxiv_id": "2607.05537",
  "version": "v1",
  "doi": "10.48550/arXiv.2607.05537",
  "pdf_url": "https://arxiv.org/pdf/2607.05537",
  "code_repo": "TBD_from_supplementary_materials",
  "license": "TBD",
  "domain_tag": ["DOE", "Order-of-Addition", "Permutation_Ordering"],
  "problem_layer": ["L1_Offline_Screening", "L3_Ordering"],
  "transfer_tier": "Tier_2_Highly_Similar_Task_Verified",
  "evidence_types_present": ["primary_paper", "author_empirical_claim", "transfer_speculation"],
  "search_date": "2026-12-17",
  "local_download_status": "pending_codex",
  "conflict_or_negative_notes": "Models corpus-level shared ordering; full interaction terms scale as O(q^4) if higher-order interactions dominate.",
  "open_questions": ["Verify statistical significance of pairwise order effects on Chinese GEO atomic operators."]
}
```

### 11.2 高价值核心算法独立 Markdown 知识文档范本

建议 Codex 在 `GEO-Research-Archive/knowledge_cards/` 下按以下统一 YAML Frontmatter + 证据隔离格式为高价值算法与论文批量生成独立 Markdown 知识卡，以下给出 4 份核心范本供直接落盘：

#### 独立文档范本 A：`knowledge_cards/ALG_R52_OofA_COA_PWO.md`

## doc_id: ALG-R52
research_id: R-52
algorithm_en: Order-of-Addition Component Orthogonal Array & Logistic Pairwise-Ordering Model
algorithm_zh: 添加顺序成分正交部分因子设计与逻辑成对排序模型
field: Statistical Experimental Design (DOE)
problem_layer: L1_Offline_Screening / L3_Ordering
transfer_tier: Tier_2_Highly_Similar_Task_Verified
requires_llm_training: false
hardware_tier: CPU_Only (Compatible with 2C/2GB CVM & Local Laptop)
evidence_boundary: Primary PDF verified for equations & LLM prompt ordering experiments; GEO article transfer is transfer_speculation.

# OofA-COA & Logistic PWO

## 1. 原始研究事实 [evidence_type: primary_paper, author_empirical_claim]

- 原始来源：Ying, Vazquez, Xu (2026), arXiv:2607.05537v1。
- 核心问题：当 q 个文本组件存在顺序依赖时，全排列需 q! 次昂贵 LLM 调用。
- 数学机理：在伽罗瓦域 GF(q) 上构造基本阵 L_k (l_ij = w_i + w_k*w_j)，拼接为 (q^2-q) x q 成分正交表（COA），按 D-最优准则置换列序；利用成对顺序伪因子 z_ij 拟合逻辑回归估计先后顺序效应。
- 作者实验结论：在 16-run 7–12 因子提示词排序任务中，gpt-4.1 成功率 11.67% -> 98.3%，gemini-2.5-flash 35% -> 100%。

## 2. GEO 技术迁移设计 [evidence_type: transfer_speculation, unverified_hypothesis]

- 映射关系：组件 q -> 原子文章优化方法；二项响应 Y -> 本地重排留存率或受控引用率。
- 预期收益：q=10 时以 90 组离线实验替代 3,628,800 全排列，提炼显著偏序喂给 OR-Tools CP-SAT。
- 负面边界与待验证：无法直接学习单篇特异动态顺序；若高阶三元顺序交互占主导则主效应 PWO 欠拟合（待验证）。

#### 独立文档范本 B：`knowledge_cards/ALG_R54_BOCS_PSR.md`

doc_id: ALG-R54
research_id: R-54
algorithm_en: Bayesian Optimization of Combinatorial Structures with Parametrized Submodular Relaxation
algorithm_zh: 二阶组合贝叶斯优化与参数化子模松弛
field: Combinatorial Black-Box Optimization
problem_layer: L1_Offline_Screening / L2_Combination
transfer_tier: Tier_1_Direct_GEO_Verified (Order-2 BOCS verified in R-33 EMNLP 2026)
requires_llm_training: false
hardware_tier: CPU_Only
repo_urls:

- https://github.com/baptistar/BOCS

# Order-2 BOCS & PSR

## 1. 原始研究事实 [evidence_type: primary_paper, author_empirical_claim]

- 原始来源：Baptista & Poloczek (ICML 2018, arXiv:1806.08838v2)；Deshwal et al. (2020, arXiv:2008.08177)。
- 数学机理：在 {0,1}^n 上拟合带马蹄先验的二阶稀疏线性回归，通过汤普森采样构造 BQP 采集函数；PSR 用最小图割 + 5–10 步近端梯度替代 O(n^6) SDP。
- 已有 GEO 实证：R-33 (EMNLP 2026) 在 15 策略（32,768 空间）竞争 GEO 基准上证实二阶 BOCS 优于一阶线性代理（PAWC 31.02 vs 30.63），并检出“精简”与“事实扩充”拮抗。

## 2. GEO 迁移改造与负面边界 [evidence_type: transfer_speculation]

- 改造点：采集端 BQP 交由 OR-Tools CP-SAT 求解可直接嵌入互斥与深度约束；不支持顺序建模，需与 OofA 联用。

#### 独立文档范本 C：`knowledge_cards/ALG_R66_R67_CBwK_LDBDF.md`

doc_id: ALG-R66-R67
research_id: [R-65, R-66, R-67, R-68]
algorithm_en: Contextual Bandits with Knapsacks, Delayed-Feedback IPW Dueling Bandits & Doubly Robust OPE
algorithm_zh: 背包上下文老虎机、延迟反馈逆倾向对偶老虎机与双重稳健离策略评估
field: Sequential Decision Making & Causal Inference
problem_layer: L2_Online_Routing / L6_Attribution_OPE
transfer_tier: Tier_3_Theoretical_Transfer_Ready_For_Experiment
requires_llm_training: false
hardware_tier: CPU_Only (Fits Tencent Cloud 2C/2GB CVM)
repo_urls:

- https://github.com/st-tech/zr-obp

# Budget-Aware Contextual Routing under Delayed Feedback

## 1. 原始研究事实 [evidence_type: primary_paper, author_empirical_claim]

- LinUCB (Li et al., WWW 2010, arXiv:1003.0146v2)：闭式岭回归 + 椭圆置信界，遗憾 O~(sqrt(KdT))。
- CBwK (Agrawal et al., COLT 2016, arXiv:1506.03374)：引入全局资源预算 B 与零开销 no-op 臂，AMO 调用随 ln(|Pi|) 缩放。
- LDB-DF (Wang et al., 2026, arXiv:2605.26554v1)：针对延迟窗口 M 内到达率 rho 的成对偏好反馈，采用 IPW 权重 w_{s,t} = I{D_s <= min(M, t-s)} / rho 实现无偏参数估计，遗憾 O~((M / (rho * kappa)) * d * sqrt(T))。
- DR-OPE (Saito et al., NeurIPS 2021, arXiv:2008.07146v5)：直接法回归叠加逆倾向加权残差校正，具备双重稳健性。

## 2. GEO 迁移硬约束 [evidence_type: transfer_speculation]

- 工程强约束：上线首日起必须记录每篇文章的探索选择概率 p_b(a|x) > 0；采用“优化稿 vs 原稿”成对比较对抗平台绝对分漂移。
- 失败边界：冷启动需沙盒暖启动；平台剧烈版本切换需加遗忘折扣因子。

#### 独立文档范本 D：`knowledge_cards/ALG_R73_R75_Stopping_Control.md`

doc_id: ALG-R73-R75
research_id: [R-73, R-74, R-75]
algorithm_en: Markov Error-Dynamics Equilibrium & Conformal Dual-Threshold Risk-Controlled Stopping
algorithm_zh: 反馈控制误改均衡判据与共形风险双阈值早停
field: Control Theory & Distribution-Free Statistical Risk Control
problem_layer: L5_Stopping_And_Risk_Control
transfer_tier: Tier_2_Highly_Similar_Task_Verified
requires_llm_training: false
hardware_tier: CPU_Only
repo_urls:

- https://github.com/rishi-more-2003/conformal-serve

# Formal Stopping Criteria for Iterative Article Optimization

## 1. 原始研究事实 [evidence_type: primary_paper, author_empirical_claim]

- 误改均衡定理 (R-73, arXiv:2604.22273v2)：净收益为零当且仅当 ECR(k)/EIR(k) = Acc(k)/(1-Acc(k))；无控自反思在 GPT-4o-mini (-6.2pp)、GPT-5 (-1.8pp)、Claude Sonnet 4 (-1.2pp) 上均退化；Verify-First 干预将 EIR 由 2% 压至 0%。
- Conformal Thinking (R-75, ICML 2026, arXiv:2602.03814v2)：用留出校准集与 Hoeffding UCB 同时标定上阈值 lambda+（防过优化）与动态下阈值 c（止损无望样本），混合集削减约 50% Token。
- 不可行下界 (R-75, arXiv:2606.29054)：基线风险 mu > alpha + beta*(M-alpha) 时数学上无解。
- 轨迹风险 (R-75, ToolChain-CRC, arXiv:2606.18467v1)：Noisy-OR 聚合全步风险与超鞅警报 M_t >= 1/delta。

## 2. GEO 迁移与失败条件 [evidence_type: transfer_speculation, unverified_hypothesis]

- 映射：系统性排斥页面由动态下阈值早退止损；已过重排前 10 且事实完备页面由上阈值收手防反噬。
- 失败条件：校准集不足（建议 n>=100）或代理分与真实引擎脱节时保证失效（待验证）。

### 11.3 原始资料完整下载与归档清单（R-01–R-44 续接 + R-45–R-83 新增）

因当前环境无法执行本地落盘下载，以下生成完整的 Codex 抓取与归档清单（所有落盘文件须生成带 SHA-256 校验码的 `manifest.jsonl`）：

| 归档批次 | 本地目标目录 | 涵盖研究编号与原始下载地址 | 优先级 | 归档与补提核验要求 |
| --- | --- | --- | --- | --- |
| `ARC-01`（前两轮 P0 补齐与修正） | `archive/papers/stage1_2_carryover/` & `archive/patents/` | `R-04` (`2603.09296`), `R-05` (`2604.19516`), `R-09` (`2602.12187`), `R-13` (CNGEO PDF), `R-30` (`T/CAPT 026-2026`), `R-32` (`2607.15771`), `R-43a–d` (`CN122414268B`, `CN122471102B`, `CN122693677B`, `CN122088674A`) | P0 | 拆解 4 件专利独立权利要求与申请人以彻底修正 `R-43` 映射偏差；核实 `MAGEO` 阈值 κ 与 `SAGEO` 原始数表 |
| `ARC-02`（顺序与组合核心论文） | `archive/papers/stage3_ordering_comb/` | `R-52` (`arxiv.org/pdf/2607.05537`), `R-53` (`arxiv.org/pdf/2605.27248`), `R-54` (`1806.08838`, `2008.08177`), `R-55` (`1902.00448`), `R-56` (NeurIPS 2023 Bounce PDF), `R-57` (`2112.01049`, `2507.13263`, OpenReview `LODRFJr96v`), `R-60` (`2203.00233`, `2404.06669`, `2212.13725`) | P0 | 提取 `R-52` 补充材料代码地址、`R-56` 混合 Matérn-5/2 核完整公式与 `R-57` Merge Kernel 源码线索 |
| `ARC-03`（停止控制、老虎机与因果） | `archive/papers/stage3_stopping_bandits/` | `R-65` (`1003.0146`, `1602.04589`, JMLR `16-558.pdf`), `R-66` (`1305.2545`, PMLR `agrawal16.pdf`), `R-67` (`2605.26554`, `2510.00309`), `R-68` (`2008.07146`), `R-73` (`2604.22273`), `R-74` (`2609.30087`), `R-75` (`2602.03814`, `2602.04364`, `2606.29054`, `2606.18467`), `R-76` (`2602.08948`, `2606.27409`) | P0 | 补提 `R-73` Verify-First 精确 Prompt、`R-75` 动态下阈值 c 解析函数与 `R-67` LDB-DF 算法 1 全文 |
| `ARC-04`（多目标/多源 BO、工作流与 APO） | `archive/papers/stage3_mobo_workflow/` | `R-61` (`2109.10964`, `2609.31940`, NeurIPS 2021 qNEHVI Supp), `R-62` (PMLR `eriksson21a.pdf`, `2607.00865`, `1509.01066`), `R-64` (`2109.09831`, JAIR AutoFolio PDF), `R-69` (`2410.10762`, `2501.07834`), `R-71` (EMNLP 2025 `1681.pdf`, `2508.18749`), `R-72` (AWS SPLICE PDF, `2605.19633`) | P1 | 核对 `R-62` MS-CMES 采集函数变分下界与 `R-72` SPLICE 长度正则系数 η 配置 |
| `ARC-05`（编辑级联、IR 碎片化与编译器） | `archive/papers/stage3_edit_ir_compiler/` | `R-46` (`2605.23435`), `R-47` (`2602.01935`), `R-48` (`2606.20373`), `R-49` (`2606.31238`), `R-50` (`2602.06142`), `R-51` (`2603.11866`), `R-77` (`2610.22820`, `1909.01187`), `R-78` (`2605.02083`), `R-79` (`2404.10774`), `R-80` (MDPI `info17111129`), `R-81` (`2409.04701`, `2610.10170`, `2610.29722`, `2610.37080`), `R-82` (`2612.24877`) | P1 | 核对 `R-80` 邻近耦合重排参数、`R-82` Table 1 形式偏置完整矩阵及 `R-47`/`R-49` 完整作者信息 |
| `ARC-06`（核心开源仓库克隆审计） | `repos/stage3_algorithms/` | `meta-pytorch/botorch`, `optuna/optuna`, `google/or-tools`, `automl/SMAC3`, `st-tech/zr-obp`, `FoundationAgents/AFlow`, `stanfordnlp/dspy`, `Liyan06/MiniCheck`, `rishi-more-2003/conformal-serve`, `baptistar/BOCS`, `QUVA-Lab/COMBO`, `LeoIV/bounce`, `h7ris/MOBO-qHAX-MOHedge`, `DoubleML/doubleml-for-py` | P0–P1 | 审计各仓库 `LICENSE` 及 Python 3.11/3.12 兼容性（独立 Conda/uv 虚拟环境隔离） |

### 11.4 移交 Codex 执行的四阶段技术验证任务

为确保每一阶段验证都在本地 **RTX 4070 Laptop 8GB + 16GB RAM** 与 **2C/2GB 腾讯云 CVM** 物理上限内安全可控地推进，Codex 应依次按如下四步执行：

1. **任务 T1（本地 8GB 显存基线实测与零溢出混合检索沙盒，0 API 费用，P0）**：在本地 RTX 4070 Laptop 8GB 上分别加载 `BGE-M3`（FP16）、`BGE-Reranker-v2-m3`（FP16）、`MiniCheck-DeBERTa-v3-Large`（0.4B）/`MiniCheck-Flan-T5-Large`（0.8B）与 INT4 量化版 `Qwen3-Reranker-4B`，调用 `nvidia-smi` 与 `torch.cuda.max_memory_allocated()` 实测真实峰值显存与单文档推理耗时，验证是否触发 PCIe Sysmem 换页并与第八节理论模型比对；同步以 SQLite FTS5 + FAISS `IndexFlatIP 构建 10,000 切片中文混合检索沙盒，严控总系统内存驻留低于 6GB。
2. **任务 T2（核心跨领域调度与停止模块零 API 费单元测试，P0）**：基于纯 Python、`ortools`、`botorch`、`optuna` 与 `zr-obp` 编写并单测 5 个轻量可插拔调度核：`oofa_coa.py`（$\text{GF}(q)$ COA 生成与 Logistic PWO 回归恢复隐藏顺序）、`bocs_cpsat.py`（Order-2 马蹄回归 + CP-SAT 互斥剪枝识别协同/冲突策略对）、`ordered_greedy.py`（受约束有序贪心与 $\beta_2$ 实时输出）、`budget_linucb_ope.py`（含 `no-op` 臂的预算 LinUCB + 延迟 IPW 对偶更新 + 交叉拟合 SwitchDR 回放）以及 `conformal_stop.py`（双阈值 $\hat{\lambda}^+, \hat{c}$ 校准与 Kotte 不可行域前置审计）。
3. **任务 T3（中文原子原语与三大跨领域陷阱微缩实证，低 API 预算，P1）**：抽取 30 篇 `CNGEO` 文档并自建 20 篇附带全新实测一手事实包的中文文章，实现 6–10 个原子编辑原语（结构映射、证据聚合、首段结论、表格化、事实增补、精简等），重点实测三项未知数：(a) 证据聚合与结构映射对本地混合检索+重排留存率的独立因果影响；(b) `MiniCheck` 与闭卷 `FaStFact` 在中文数值篡改与跨段级联陈旧句（`EditPropBench` 风格）上的召回率与误报率；(c) 在聚类后的 $K_{\text{sub}}=4, L \le 2$ 子集上跑完 16 组小规模穷举，首次实测中文 GEO 算子间是否真的存在统计显著的先后顺序效应（PWO 系数 $p$ 值）与二阶冲突。
4. **任务 T4（B0–B8 同预算公平擂台赛与云端极简监测探针，P1–P2）**：锁定单篇预算上限 $B_{\text{call}} \le 12$ 次经济型 LLM 调用，在留出盲测集上完整执行第九节 `B0`–`B8` 对照，输出三层独立指标表、2,000 次整群 Bootstrap 置信区间与 `failures.jsonl` 失败档案；同时在腾讯云 2C/2GB CVM 上仅部署内存低于 150MB 的纯 Python 定时探针，拉取公开实网抽样与海外 GSC API `generativeAi` 数据并写入带探索概率与延迟时间戳的 SQLite 日志。

## 十二、仍然存在的研究空白与后续专项调研建议

### 12.1 仍然存在的研究空白与未完成材料声明

秉持客观严谨的科研态度，显式声明本轮结束后仍悬而未决的五项核心研究空白及个别未完全读取的原始文献细节：第一，**中文细粒度原子事实验证与跨段级联检测的轻量开源能力仍是空白**——`MiniCheck`（`R-79`）、`FaStFact`（`R-24`）与 `EditPropBench`（`R-78`）均以英文基准为主，0.4B–0.8B 轻量本地模型在中文复杂量词、隐式定性表述（如“主流水准/小规模样本/显著增长”）级联冲突检测上的真实精度尚未实证，待 T3 检验。第二，**文章级 GEO 算子“顺序效应实际量级”缺乏实证锚定**——虽然 `R-52` 在 LLM 提示词上测出巨大顺序效应、编译器遍序存在强非交换性，但在中文长文局部编辑场景中，算子先后顺序引发的方差究竟是主导效应还是被 LLM 采样随机性淹没，尚无公开文献实证，须待 Codex 的 T3 小规模穷举实验给出答案。第三，**非平稳漂移叠加竞争者池内干扰（SUTVA 违背）下的在线学习理论空白**——当多家站点在相同检索词池同步启用自动优化时，传统延迟反馈老虎机（`R-67`）与离策略评估（`R-68`）的无偏假设均会受损。第四，**机器高可检索结构与人类深度阅读转化的联合量化标准缺失**——高证据聚合与结论前置利于 `Complete@B` 与模型摘引，但对深度叙事与品牌说服力的人类转化影响仍缺少跨体裁定量评测。第五，**部分原始论文截断细节待下载 PDF 终核**：受在线抓取权限所限，`R-47`（MOSAIC 完整 MCTS 选点式与延迟表）、`R-49`（`2606.31238` 完整作者与基准明细）、`R-53`（`2605.27248` Foldover 定理全文）、`R-56`（Bounce 混合 Matérn-5/2 核完整公式与复杂度）、`R-75`（`2602.03814` 动态下阈值 $c$ 解析函数及 `2602.04364` 超鞅证明）、`R-76`（CoRefine 开源状态）及 `R-82`（`2612.24877` Table 1 完整形式偏置分类表）均已列入 `ARC-02`–`ARC-05` 归档任务，待本地解析 PDF 后补齐入库。

### 12.2 第四阶段专项调研优先级建议

待 Codex 完成 T1–T3 首批本地硬件摸底与中文算子顺序效应微缩实证后，建议按以下四个高聚焦、低冗余的专项推进第四阶段调研：

1. **专项一：中文长文本细粒度事实一致性与跨段级联冲突检测专项**——系统排查 2025–2026 年适配 8GB 显存的中文 NLI/幻觉检测开源模型与事实图谱/三元组一致性校验器，直击 `EditPropBench` 揭示的 29.5%–85.2% 级联漏改隐患。
2. **专项二：中文混合检索分词、长文切片与实体指代消解专项实验**——在真实中文长文（3,000–15,000 字）上量化对比 BM25 分词器、`BGE-M3` 稀疏+稠密混合召回与“结构切片+证据聚合”在不同文本长度与改写强度下的召回拐点。
3. **专项三：中国 GEO 核心专利（`R-43a–d` 及同源 RAG 信源调控专利）独立权利要求 FTO 法律与技术规避分析**——在 Codex 下载 `CN122414268B`、`CN122471102B`、`CN122693677B`、`CN122309288B`、`CN121808703A` 全文后，逐条比对技术特征，确保最终收敛架构完全避开既有专利保护边界。
4. **专项四：共享检索池竞争干扰下的因果实验设计（Interference-Aware & Switchback Testing）**——迁移互联网搜索/推荐广告界用于解决池内竞争干扰与平台算法漂移的时间切换实验（Switchback Design）、聚类随机化与合成控制法（Synthetic Control），为第三层公网长期迭代建立经得起统计学拷问的因果归因底座。
