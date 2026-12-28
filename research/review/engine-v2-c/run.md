# V2 复现

公开资料只支持汇总复算。用 Python 3.12 从仓库根目录运行 python -m scripts.engine_v2_audit 及 python -m scripts.engine_v2_baseline。不要开启 -O。浏览器演练需运行中的本机 PostgreSQL 18、pgvector、Node、Playwright 和 Chromium。不得在业务库注入测试身份。

## 本机有权环境

依赖按 uv.lock 配置，另在独立 PYTHONPATH 目录安装 scikit-learn 1.7.2、scipy 1.16.3、joblib 1.5.2、threadpoolctl 3.6.0。不能把研究包作为生产依赖。需要既有排除表和 CORE-002、V1、RD-004 资产，先将官方文件放到新的研究运行目录，保持历史只读。首次执行前检查脚本内输入路径、权限及剩余空间。所有子程序从工程根以 python -m scripts.模块名 运行。

1. engine_v2_prepare 输出根 运行目录。输出根是各 GEO 历史项目的共同上级，不是源码目录。运行目录位于输出根的 GEO-ENGINE-V2 子目录下。使用全新目录，勿覆盖旧锁。
2. engine_v2_pool 运行目录。第一次试跑在旧回放 U004 的前移补丁报 move drift，拒绝该补丁后另建 pool1。目前发布的是修复后的版本。engine_v2_width 运行目录 新表目录。
3. 绑定本地 GEO_MVP_SMALL_MODEL 后依次运行 engine_v2_search 运行目录 ordinary、choices、answers。逐族落盘；在一轮结束前停止需在运行目录新建 STOP。仅在同一输入、同一代码和同一缓存下恢复，先移走 STOP 并重跑当前步骤，核验 choices-lock 后才能答题。模型请求和正文不得分享。
4. engine_v2_panel 运行目录。需要已锁定的 BGE-M3 权重和本地测试数据库管理员连接。engine_v2_stats 运行目录 新表目录 重新从每个提示摘要、缓存回包及答案计算结果。
5. engine_v2_models 历史模型目录 新表目录；engine_v2_axes 输出根 新表目录；engine_v2_weak 输出根 新表目录；engine_v2_opportunity 运行目录 新表目录。历史模型目录为 V1 第二轮的 model-v2。engine_learning 历史模型目录 新回放目录。engine_v2_history 输出根 新表目录 用原始目录约定复核历史与面板。盘点表数量随本地副本增加而变动。

本地复验再次生成三份输入，逐字节相同。独立输出目录重算 scores、outcomes、paired、metrics、ranking、oof 表通过 SHA-256 比对。标准库另核对分母、配对检验、Holm、模型均值及族隔离。使用同一机器，不能代替第三方核验。
