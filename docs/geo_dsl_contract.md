# GEO-DSL 版本与校验

V1.0 Schema 按 9B-3 §4.4 留存，5 个冻结实例可以按原样解析。新增种子显式使用 `geo_dsl_v1.1`，与策略定义自身的 `version` 分开。V1.1 支持递归 AND、OR、NOT 和 EQ、NE、LT、LE、GT、GE、IN、NOT_IN、BETWEEN。所有叶节点声明字段和类型匹配的比较值，逻辑组必须非空。V1.0 的非冻结体裁枚举示例在 L2 显式拒绝，WP09 使用独立的可信 `ctx.protected_genre` 判断保护体裁。原样本与新种子分别版本化。

核心契约含标识、机制与问题轴、适用与排除条件、事实门禁、图关系、执行原语、硬约束及静态模型属性。操作、候选参数、来源及作业验收条件通过目录元数据关联。提供的人工权重、阈值和预算记录来源及版本，当前用于条件测试或边界约束。研究证据和生命周期审批各自保存。

| 层级 | 检查和失败 |
| --- | --- |
| L1 | Draft 2020-12 Schema，必需字段、规范 ID、范围、递归结构、保护常量、额外字段。解析拒绝重复键、非有限数和混入的效果/审批字段 |
| L2 | 注册字段与类型、事实来源枚举、操作及父策略、边界、空集合、深度 12 和总谓词 128 |
| L3 | 有向前置和无向关系、重复、缺节点、环路径、依赖与冲突不可满足 |
| L4 | 定义的冻结、事实及 NO_OP 约束，运行时检验授权、PIT、版本、租户及平台、生命周期和执行器 |

| A | B | AND | OR |
| --- | --- | --- | --- |
| TRUE | TRUE | TRUE | TRUE |
| TRUE | FALSE | FALSE | TRUE |
| TRUE | UNKNOWN | UNKNOWN | TRUE |
| FALSE | TRUE | FALSE | TRUE |
| FALSE | FALSE | FALSE | FALSE |
| FALSE | UNKNOWN | FALSE | UNKNOWN |
| UNKNOWN | TRUE | UNKNOWN | TRUE |
| UNKNOWN | FALSE | FALSE | UNKNOWN |
| UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |

NOT 只将 TRUE 与 FALSE 互换，UNKNOWN 保持 UNKNOWN。未知必要条件与未知禁止条件均无法放行。实际零值、布尔 false、缺失、未观测、错误、模型不可用、不适用和撤权分别追踪。保留各叶节点的比较结果和版本作用域；读取层无权限分辨时返回无当前可读特征。

历史简写由目录查找映射到规范 ID，不进入新定义主键。若升级发现已有简写定义则停止并报告，需要先评审现有引用。版本冲突返回错误，加载器在维护事务中完成幂等验真。
