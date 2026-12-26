# BUILD-105 未见组离线验证

从 BUILD-098 的冻结 test 分组按行业选择编号 15 的常规页和编号 18 的表格页。十二篇正文来自六个行业，每篇九问。固定原件、展示扰动、竞争文章和每臂输入。在独立 PostgreSQL 运行八组对照，G05–G07 使用同一套本机 Qwen 版本和输出长度上限。核验以对应的冻结原稿和可信问题为准。

保留稿和独立核验通过候选分别评估。每视图用 BM25、BGE-M3+pgvector 和 RRF，覆盖三种切分和五种预算。主比较固定自然段切分、RRF 和 256 Token。按文章族取平均后配对估计，保留缺测，按同一分析中的七臂做 Holm 调整。分层结果用于探索差异。

## 复现

在已配置本机 PostgreSQL 及模型的工程根目录运行以下命令。输出目录留在本机。

```powershell
python -m scripts.run_panel105 <输出目录>
python -m scripts.retrieval_compare099 <输出目录>
python -m scripts.retrieval_compare099 <输出目录> --verified-candidate
python -m scripts.summarize_panel105 <输出目录>
```

## 独立人工核验

每项提供冻结源稿、问题和两份匿名稿。评审逐条核对主体、事实、数值、单位、日期、条件、否定、引用与遗漏，同时记录能否按原文定位。用“保留”“错误”“缺失”“无法判断”标注事实。文章层另选 A、B、同等或无法判断，并写出所依据的原文位置。两位评审在互相不可见的条件下记录，独立完成后再比对分歧与复审。对照编号密钥在本机单独保存。

本机模型回执、候选正文、评审对照稿与分配密钥均留在本机。人工裁决、真实平台结果、因果收益和实际结算分别留空。

BUILD-107 提供与冻结批次绑定的回执模板。使用评审编号分别填写 `reviewer_code`，独立完成后确认 `attested_independent`。每题填写 `preference`，可选 A、B、TIE、UNDETERMINED。分别给 A、B 保存事实安全裁决 SAFE、RISK 或 INSUFFICIENT_EVIDENCE。选择 A 或 B 时使用原文 Unicode 半开区间填写 `source_spans`。保留方法与分配密钥在评分之外。

```powershell
python -m scripts.score_panel107 <匿名批次.json> <回执模板.json>
python -m scripts.score_panel107 <匿名批次.json> <一致性汇总.json> --reviews <回执甲.json> <回执乙.json>
```

汇总只在两份回执都完整时计算一致性，记录分歧编号和缺失项。不同评审编号和独立声明用于批次核对。独立性由实际评审流程保障。合成夹具的结果单独登记，与人工标签分开。
