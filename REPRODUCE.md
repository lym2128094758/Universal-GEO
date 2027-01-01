# 独立复核

## [013 · 正文改稿与严格引用](research/review/core-research013/README.md)

在公开检出根目录运行 `python -I -S -B scripts/geo013_audit.py` 复核两批脱敏逐题评分、冲突、配对和调用去重。无需模型或受限原文。

## [012 · 跨句依赖与证据集合](research/review/core-research012/README.md)

运行 `python -I -S -B scripts/geo012_verify.py` 复核 011 原始分母、匿名依赖边、逐族配对、入窗和对抗统计。原文级核验的本机条件见审查报告。

## [011 · 训练修正与正文回放](research/review/core-research011/README.md)

运行 `python -I -S -B scripts/geo011_verify.py` 复核匿名账本和指标，运行 `python -m scripts.geo011_train` 重训五折。依赖版本和原件边界见审查报告。

## [010A · 来源标记与段落边界](research/review/core-research010a/README.md)

运行 `python -I -S -B scripts/geo010_verify.py`，仅使用标准库和匿名账本。

## [GEO-CORE-RESEARCH-009 R1](research/review/core-research009/README.md)

运行 `python -m scripts.geo009_reproduce` 核对冻结配置、配对及训练。独立标准库命令为 `python -I -S -B scripts/geo009_verify.py`。

## GEO-CORE-RESEARCH-007 · 公开数据复算

在工程根目录执行 `python -I -S -B scripts/geo007_verify.py`。此入口只使用标准库和仓库内的核验代码，重算匿名证据关系、空配对、虚构练习和测试汇总。原件身份只能在授权本机复查。参阅[版本、命令与资源记录](research/review/core-research007/verification.md)。

## BT005 · 独立统计复算

在 Python 3.12 下从项目顶层运行。第一条命令只使用标准库，核对问答、候选、风险、逐族配对和规范换行后的文件摘要。第二条命令复算六引擎观测。受限原文、模型与原始回答不能从公开包还原。

~~~powershell
$h = "research/review/core-breakthrough005"
python -m scripts.bt5_verify $h
python -m scripts.bt5_env_verify $h
~~~

[冻结协议](research/review/core-breakthrough005/protocol.json) · [统计口径](research/review/core-breakthrough005/stats-method.md) · [已知缺口](research/review/core-breakthrough005/05.md)

## GEO-CORE-BREAKTHROUGH-004

在仓库根目录使用 Python 3.12，按下文安装依赖。以下命令复核脱敏逐题、逐稿、回放收益与切片账本，不需要模型推理或外部 API。

~~~powershell
$h='research/review/core-breakthrough004'
python -m scripts.bt4_recount $h
python -m scripts.bt4_gain_verify $h
python -m scripts.bt4_slices_verify $h
python -m scripts.bt4_review_verify
~~~

预期检查 600 道原题，三组证明数为 3、1、4。历史 437 份提案无新合格稿。96 道事后复阅中 83 道疑似漏判，未做人类裁决。复算无法恢复受限原文和原始模型回执。[验收记录](research/review/core-breakthrough004/acceptance.json) · [适用范围](research/review/core-breakthrough004/04.md)

## GEO-CORE-BREAKTHROUGH-003 · V4-BT003.5

在仓库根目录按下文准备 Python 3.12、项目锁与研究依赖。运行以下 PowerShell 命令。公开包仅含脱敏数据，正文、权重、回执和私有数据库不在包中。

~~~powershell
$h='research/review/core-breakthrough003'
python scripts/geo_review.py check
python -m pytest -q tests/unit -k 'bt3 or scope_release'
python -m scripts.bt3_audit_verify $h
python -m scripts.bt3_recount "$h/v5"
python -m scripts.bt3_env_verify $h
python -m scripts.bt3_gain_verify $h
python -m scripts.bt3_gain_stats verify $h
python -m scripts.bt3_gain_policy verify $h
~~~

[全量验收](research/review/core-breakthrough003/16.md)

## 核心突破专项复现

按下文独立环境安装锁与 SciPy 等研究依赖，运行 `python -m pytest -q @((Get-ChildItem tests/unit/test_bt2_*.py).FullName)` 和 `python -m scripts.bt2_rank_verify public research/review/core-breakthrough002`。 [验收证据](research/review/core-breakthrough002/16.md)

## GEO-V4-FIX-001 公开复核

在 SHA 匹配的独立审查包中依照下文 SciPy 研究环境安装。运行 `python scripts/geo_review.py check`、`python -m pytest -q tests/unit -k fix001`。配对表与精确检验可用 `python -c "from pathlib import Path; from scripts.fix001_recount import summaries; print(summaries(Path('research/review/engine-v4-fix001'))[:2])"`。期望得到 11,063 个计分位置和 320 个比较。

工作台启动命令为 `./Start-GEO.ps1`。本地原始实验复算需要依法获准访问资料，并保留冻结软件、样本、请求和模型摘要。公开表可复算统计，原始授权材料与模型回执由本机保管。 [报告](research/review/engine-v4-fix001/14.md)

## 第四代联合验收

在解压后的仓库根目录用 Python 3.12 执行 `python -I -S scripts/v4_portable.py`，只用标准库即可复核首要终点。工作台在 Windows 运行 `./Start-GEO.ps1`。参照[实验输入与边界](research/review/engine-v4/07.md)和[浏览器验收](research/review/engine-v4/09.md)。公开包不含模型、原文和原始回执。

### 在独立环境复算统计

建议使用单独解压的审查包。项目锁定依赖足以运行作用域测试。独立统计程序另需 SciPy，学习实验还用到 scikit-learn。下面的 PowerShell 命令在该副本的虚拟环境内安装研究依赖，不影响工作台环境。已用 Python 3.12.14、NumPy 2.5.5 和本机 uv 缓存离线复验。若没有缓存，首次安装需访问包源。再次执行 uv sync 后需要重新补装研究包。

~~~powershell
uv sync --locked --extra local-models
$py = '.\.venv\Scripts\python.exe'
& $py -m pytest -q tests/unit/test_v4_scope.py
uv pip install --python $py --no-deps scipy==1.16.3 scikit-learn==1.7.2 joblib==1.5.2 threadpoolctl==3.6.0
uv pip check --python $py
& $py -m scripts.v4_recount research/review/engine-v4
$cases = (Get-ChildItem tests/unit -Filter 'test_*v4*.py').FullName
& $py -m pytest -q @cases
~~~

应可从脱敏表复算 15,167 个计分位置、700 个效应、2,355 个请求和 8,700 个文章版本位置。冻结主组首题 28 对 40。此步骤不发起模型请求，也不重做未获授权的数据采集。

仓库根目录用 Python 3.12 运行 `python scripts/geo_review.py check`，只需标准库。安装锁定依赖后用 `python scripts/geo_review.py stats` 比较 288 项原统计。详见[方法与口径](research/review/mvp001/16_reproduction_guide.md)和[程序](scripts/geo_review.py)。全模型重跑依赖授权输入、校验过的本机模型、PostgreSQL 和 pgvector。

## 工作台演练

在已准备好本机依赖的 Windows 隔离环境执行 [Start-GEO.ps1](Start-GEO.ps1)，结束用 [Stop-GEO.ps1](Stop-GEO.ps1)。参照[工作台说明](docs/mvp.md)，用 [W01](research/review/article-cases/W01.md) 原文与两问进入文章诊断、查询与证据图、生成候选与逐题对照。比较事实、策略和阻断项，确认仅分段后恢复版本。[浏览器步骤](tests/integration/studio_mvp_browser.py) · [截图](research/review/article-cases/README.md)。

[页面与样式](src/geo/studio/web) · [接口调用和差异](src/geo/studio/web/deep3.js) · [审核](src/geo/studio/web/review2.js) · [实验](src/geo/studio/web/lab2.js) · [后端](src/geo/studio/mvp_api.py)。核对 12 个 Web 文件，只有 deep3.js 需补版本。导出报告含正文，保留本机。
