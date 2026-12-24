# Universal GEO 本地架构与数据流

本次以单机研究为边界。正式工程的接口、身份验证、数据库角色和 WP05 原始证据合同保留。工作台独立挂载 FastAPI 的研究路由，监听 127.0.0.1:8763。禁用跨源提交、模型凭据输入和正式发布。回环地址对本机其他进程可见，只适用于受信任的单用户环境。

```mermaid
flowchart TD
  UI["中文工作台 · 15 页"] --> API["geo.studio.api"]
  API --> V["项目、文章版本与本地证据"]
  V --> IR["WP08 文档结构与 20 项冻结特征"]
  IR --> S["18 条策略 · 62 个操作"]
  S --> P["12 种规划器 · 研究代理分"]
  P --> E["隔离执行与候选对照"]
  E --> Q["独立规则、证据与冻结范围核验"]
  Q --> H["人工复核记录 · 禁止发布"]
  API --> J["租约队列与任务事件"]
  J --> L["E0–E6 实验与观测导入"]
  L --> R["文章族统计与收益门控"]
  R --> T["漂移检查与工单"]
  J --> D["合成训练与隔离策略发现"]
  W["只读 HOTFIX 与 R1 留存回执"] --> A["账本、原稿与候选重建"]
  A --> Q
  A --> R
  A --> API
  B["WP07 价格与能力目录"] --> A
  B --> L
```

## 存储与失败恢复

- 工作台使用独立 PostgreSQL 18 集群，端口 55631，SSPI 绑定当前 Windows 用户。数据库 geo_offline 复用全部既有迁移，0026_studio 单独创建 geo_studio.records、jobs 和 events。研究事件不写 geo_core 的生产状态。项目版本键是空间、类型、名称、修订。并发追加同一版本会产生 409。
- 本地运行目录为 %LOCALAPPDATA%/UniversalGEO/Studio。objects 按项目和文件 SHA256 存原件。runs 保存预注册和逐任务结果。backups 保存项目逻辑备份，含原件，禁止分发。备份演练在同库临时表回读并对照，无法替代整库与整机灾备。
- 两个线程用 FOR UPDATE SKIP LOCKED 领取优先任务，租约 30 秒，心跳 8 秒。超时可重领，旧令牌不能写回。实验按已落盘单元恢复。其他原子任务会从头重试。暂停和取消不强行杀死正在计算的线程。每小时按项目入队一次生命周期检查，自动风险挂起与正式状态迁移分开。
- 模型选择按任务、能力、版本、过期时间与同计费单位比较。WP07 桥接要求单一匹配和单次尝试，仍走授权及账本。工作台不绑定付费路由。仅 CPU BGE-M3 采用现有本地权重，中文三分类 NLI 与神经重排仍待权重。
- 工作台预览保留用户原文。受约束模型结果、事实授权、正式审批与真实平台数据不能通过普通页面输入伪造。人工裁决留在本地。研究任务只能访问明确的离线入口。

## 主要代码

|能力|目录或文件|
|---|---|
|文档、特征与证据|src/geo/document_processing、features、studio/article.py|
|策略与漂移|src/geo/build_strategy、build_lifecycle|
|规划与评价|src/geo/build_planning|
|网关、回放与核验|src/geo/infrastructure/llm、studio/gateway.py、build_audit、build_verify|
|实验、观测与学习|src/geo/build_lab、studio/observe.py、build_learning|
|运行与工作台|src/geo/studio、migrations/versions/0026_studio.py、scripts/Geo-Database.ps1|

## BUILD-002 追加路径

工作台 flow.py 按项目与文章版本计算计划并绑定查询、冻结位置、授权事实摘要和局部停用状态。批准后逐轮调用原执行器并复核。反馈通过版本锁追加修订。research2 保存候选域，review2 保存隔离评审，lab2 共用任务租约与检查点，obs2 独立记录来源。dr2 从一致快照恢复至验证库并逐表比对。未改变 0026_studio。
