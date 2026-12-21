# WP08 特征作用域

第九阶段 V1 特征 ID、逻辑形状和清单哈希继续适用。迁移 `0011_wp08_feature_scope` 在原值表保存租户、文章、版本、抽取版本、清单版本、特征时点、输入可用时点、物化时间、来源和作用域。无新逻辑表。

| 类型 | 作用域中专属标识 | 用途 |
| --- | --- | --- |
| ARTICLE | 无 | 预留文章级语义。快照仍必须绑定所观察到的文章版本 |
| ARTICLE_VERSION | 无 | 当前 16 项文章静态特征及 AX |
| QUERY | query_id、query_version | 平台无关主问题排序。若业务输入是查询簇，由后续调用方解析为冻结查询版本 |
| PLATFORM | platform_id、surface_type | 预留平台及使用端独立信号 |
| QUERY_PLATFORM | query_id、query_version、platform_id、surface_type | 受平台或使用端影响的查询结果 |
| STRATEGY_CONTEXT | strategy_id、strategy_version、platform_id、surface_type | F_EV_DIR，一条完整策略证据快照 |

所有类型共同绑定 project_id。模型相关特征须绑定 model_snapshot_id，语义向量特征还须绑定 embedding_space_id。计算配置及来源元数据与作用域一起参与标识。项目通过诊断所属文章的 portfolio_id 验证。租户、文章及版本通过列、复合外键和 RLS 约束。查询、策略和模型标识目前由可信内部写入者提供，外部 ID 解析和授权接线待完成。

`scope_key` 由 PostgreSQL 将规范 JSONB 转成文本生成，对同一受支持 PG 18 配置中结构相等的对象稳定。键和值可审计，必填作用域坐标不可缺。键不依赖 Python 进程状态。按租户、文章版本、特征 ID、抽取和清单版本、键及时点创建唯一索引。诊断内也按特征和作用域去重。

旧行继续使用旧唯一条件及已有诊断快照。迁移对未知历史不赋默认作用域、不补造 available_at。普通诊断可为文章版本写作用域，尚无受信查询版本或策略上下文的空值仅留在诊断与旧式行。任何历史回填须从可靠输入重建，并用 SHADOW_BACKFILL 标记来源；正式读取不包含这些数据。

正式读取先按具体计算来源、特征版本、文章版本、清单、作用域和 UTC 截点匹配。要求当前注册 ACTIVE、注册创建、as_of_ts、available_at 和 computed_at 均不晚于截点，并过滤当前被撤权的文章及可定位的事实证据。实验读取需由可信内部调用显式开启。当前注册状态采用现值门控，注册状态历史事件存档仍待实现。
