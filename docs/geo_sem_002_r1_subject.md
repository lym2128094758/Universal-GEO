# GEO-SEM-002-R1 主体契约

`Evidence.subject` 只表示具体原文事实的主体，`subject_binding` 标明句内归属或与标题和相邻介绍段的来源链，`subject_forms` 只保存有出处的查询形式。在结构列表归属不明时保持空值。文章出现的其他主体可用于发现冲突，不会继承同一清单。外部审批状态保持独立。

`Subquestion.query_subject_phrase`、`query_subject`、`subject_match` 独立于源事实。状态有 EXACT、APPROVED_ALIAS、CONTEXT_INHERITED、MISMATCH、NOT_IN_ARTICLE、AMBIGUOUS、OMITTED、UNRESOLVED_REFERENCE。通过可信调用参数传入批准别名，发生冲突时拒绝；真实案例未注入批准别名。可信上下文主体也必须实际存在于当前原文。文章只有一个可证主体、或没有可证命名主体且单一局部清单时，可以处理可验证的省略主语查询。

影子权限边界未变。结构查找先根据可审计的主体规则过滤，再寻找候选。对日期价格，在返回支持证据前过滤为同年，数值单位不兼容时保持 UNKNOWN。开放式是否问可由原文否定证据回答，针对同一主体的明确反向前提可判矛盾。尚无法归属的地点、型号、师资、并列共享属性、表格跨域、不同地区与条件价格、非规范别名，以及引用观点深层语义保持审慎判定。

复跑 `python scripts/run_sem002_r1.py --output <输出目录>`。固定读取本仓库已知本地 Git blob 对比前版本，优先在有 Git 历史的独立仓库内运行。支持评测是合成、固定候选集、非生成和非平台实验。开发与留出按文章/模板族隔离，未用留出集反向改动标签。
